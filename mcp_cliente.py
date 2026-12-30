"""Clientes MCP: JSON-RPC 2.0 sobre stdio (subproceso) y sobre HTTP (remoto).

Solo biblioteca estándar. Un servidor MCP declarado usa uno de dos
transportes: un proceso hijo por stdio (ClienteMCP, NDJSON, candado y
timeout que mata al hijo colgado) o una URL http(s) con el transporte
Streamable HTTP (ClienteMCPHTTP): POST de JSON-RPC, respuesta JSON o
SSE, sesión por encabezado Mcp-Session-Id.

PoC de M4 (ver M4_MCP_DISENO.md). Un servidor MCP declarado = un proceso hijo;
el ciclo de vida lo maneja esta clase: apretón de manos `initialize`,
`tools/list`, `tools/call` y apagado ordenado. Mensajes NDJSON (uno por línea),
lectura por hilo con candado, timeout por petición que mata al hijo colgado
(un servidor muerto no puede dejar un turno de Kori colgado).

Seguridad: el comando se lanza como lista sin shell; las respuestas del
servidor son DATOS y quien integra decide cómo tratarlas (nunca instrucciones).
"""

import json
import os
import re
import subprocess
import threading
import urllib.error
import urllib.parse
import urllib.request
from collections import deque

from version import VERSION as VERSION_PRODUCTO

VERSION_PROTOCOLO = "2024-11-05"
_VERSION_HTTP = "2025-06-18"


class ErrorMCP(Exception):
    """Fallo del servidor MCP (murió, respuesta inválida o error JSON-RPC)."""


class TiempoAgotado(ErrorMCP):
    """El servidor no respondió dentro del plazo; el proceso se mata."""


class ClienteMCP:
    """Sesión con un servidor MCP por stdio. Usar como recurso (`with`) o cerrar."""

    def __init__(self, comando, argumentos=(), entorno=None, cwd=None, timeout=30.0):
        self.timeout = timeout
        self._cond = threading.Condition()
        self._respuestas = {}
        self._terminado = False
        self._siguiente_id = 0
        self._candado_escritura = threading.Lock()
        self.stderr_reciente = deque(maxlen=20)
        try:
            self._proceso = subprocess.Popen(
                [comando, *argumentos], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, env=self._ambiente(entorno), cwd=cwd, shell=False,
                encoding="utf-8", errors="replace")
        except OSError as e:
            raise ErrorMCP(f"No se pudo iniciar el servidor MCP '{comando}': {e}") from e
        self._hilo_lectura = threading.Thread(target=self._leer, daemon=True)
        self._hilo_lectura.start()
        self._hilo_stderr = threading.Thread(target=self._leer_stderr, daemon=True)
        self._hilo_stderr.start()
        self.servidor = self._inicializar()

    # ---------------------------------------------------------------- interno
    @staticmethod
    def _ambiente(entorno):
        """Fusiona el ambiente declarado con el heredado: el hijo necesita el SO
        (USERPROFILE/HOME, PATH) además de las variables del servidor."""
        base = dict(os.environ)
        if entorno:
            base.update({str(k): str(v) for k, v in entorno.items()})
        return base

    def _leer(self):
        try:
            for linea in self._proceso.stdout:
                linea = linea.strip()
                if not linea:
                    continue
                try:
                    mensaje = json.loads(linea)  # el pipe ya entrega texto UTF-8
                except (ValueError, UnicodeError):
                    continue  # línea no-JSON: se descarta (el stderr guarda el contexto)
                if isinstance(mensaje, dict) and "id" in mensaje:
                    with self._cond:
                        self._respuestas[mensaje["id"]] = mensaje
                        self._cond.notify_all()
        finally:
            with self._cond:
                self._terminado = True
                self._cond.notify_all()

    def _leer_stderr(self):
        try:
            for linea in self._proceso.stderr:
                self.stderr_reciente.append(linea.decode("utf-8", "replace").rstrip())
        except (OSError, ValueError):
            pass

    def _pedir(self, metodo, params):
        with self._candado_escritura:
            self._siguiente_id += 1
            ident = self._siguiente_id
            linea = json.dumps({"jsonrpc": "2.0", "id": ident, "method": metodo,
                                "params": params or {}}, ensure_ascii=False,
                               separators=(",", ":")) + "\n"
            try:
                self._proceso.stdin.write(linea)  # stdin ya es texto UTF-8
                self._proceso.stdin.flush()
            except OSError as e:
                raise ErrorMCP(f"El servidor MCP no acepta mensajes: {e}") from e
        plazo = self.timeout
        with self._cond:
            # Condition.wait() libera el lock mientras espera: así el hilo
            # lector puede guardar la respuesta y notificar (un Event no
            # libera nada y provocaría un interbloqueo con el lector).
            if ident not in self._respuestas and not self._terminado:
                self._cond.wait(plazo)
            if ident in self._respuestas:
                mensaje = self._respuestas.pop(ident)
            elif self._terminado:
                raise ErrorMCP(f"El servidor MCP terminó antes de responder a '{metodo}'. "
                               + " | ".join(list(self.stderr_reciente)[-3:]))
            else:
                self._matar()
                raise TiempoAgotado(f"El servidor MCP no respondió a '{metodo}' en {plazo:g} s; proceso detenido.")
        if "error" in mensaje:
            e = mensaje["error"]
            raise ErrorMCP(f"El servidor rechazó '{metodo}': {e.get('message') or e}")
        return mensaje.get("result", {})

    def _matar(self):
        p = self._proceso
        try:
            p.stdin.close()
        except OSError:
            pass
        try:
            p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            p.terminate()
            try:
                p.wait(timeout=2)
            except subprocess.TimeoutExpired:
                p.kill()

    def _inicializar(self):
        resultado = self._pedir("initialize", {
            "protocolVersion": VERSION_PROTOCOLO,
            "capabilities": {"tools": {}},
            "clientInfo": {"name": "kori", "version": VERSION_PRODUCTO},
        })
        self._notificar("notifications/initialized", {})
        return resultado

    def _notificar(self, metodo, params):
        with self._candado_escritura:
            linea = json.dumps({"jsonrpc": "2.0", "method": metodo, "params": params or {}},
                               ensure_ascii=False, separators=(",", ":")) + "\n"
            try:
                self._proceso.stdin.write(linea)  # stdin ya es texto UTF-8
                self._proceso.stdin.flush()
            except OSError:
                pass

    # ---------------------------------------------------------------- API
    @property
    def nombre_servidor(self):
        return (self.servidor.get("serverInfo") or {}).get("name", "")

    @property
    def version_protocolo(self):
        return self.servidor.get("protocolVersion", "")

    def listar_herramientas(self):
        resultado = self._pedir("tools/list", {})
        return [t for t in resultado.get("tools", []) if isinstance(t, dict) and t.get("name")]

    def llamar(self, nombre, argumentos=None):
        resultado = self._pedir("tools/call", {"name": nombre, "arguments": argumentos or {}})
        texto = "\n".join(c.get("text", "") for c in resultado.get("content", [])
                          if isinstance(c, dict) and c.get("type") == "text")
        if resultado.get("isError"):
            raise ErrorMCP(texto or f"La herramienta '{nombre}' reportó un error sin detalle.")
        return texto

    def vivo(self):
        return self._proceso.poll() is None

    def cerrar(self):
        if self._proceso.poll() is None:
            self._matar()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.cerrar()
        return False


def validar_url_remota(url, encabezados=None):
    """Valida URL http(s) y encabezados SIN contactar al servidor.

    Devuelve (url_limpia, encabezados_normalizados) o lanza ErrorMCP.
    La usan ClienteMCPHTTP y la validación de configuración: declarar un
    servidor remoto nunca debe provocar una conexión de red por sorpresa.
    """
    partes = urllib.parse.urlparse(str(url or "").strip())
    if partes.scheme not in ("http", "https") or not partes.hostname:
        raise ErrorMCP("La URL del servidor MCP debe ser http(s) con host.")
    if partes.username or partes.password:
        raise ErrorMCP("La URL del servidor MCP no puede incluir usuario ni contraseña.")
    normalizados = {}
    for clave, valor in (encabezados or {}).items():
        clave = str(clave).strip()
        valor = str(valor).strip()
        if not re.fullmatch(r"[A-Za-z0-9-]{1,64}", clave) or "\r" in valor or "\n" in valor:
            raise ErrorMCP(f"Encabezado HTTP inválido: {clave[:40]!r}.")
        normalizados[clave] = valor
    return str(url).strip(), normalizados


class ClienteMCPHTTP:
    """Sesión MCP remota con transporte Streamable HTTP (solo stdlib).

    Sin proceso hijo: cada llamada es un POST JSON-RPC. La sesión llega
    en el encabezado Mcp-Session-Id del initialize y se reenvía en cada
    petición. Acepta respuesta application/json o text/event-stream.
    Honestidad: los encabezados (incluida una clave de autorización) se
    guardan en data/mcp_servidores.json, como todo lo demás del equipo;
    quien lea el PC los lee. Los mensajes de error jamás incluyen los
    encabezados configurados ni echo de la petición.
    """

    def __init__(self, url, encabezados=None, timeout=30.0):
        self.url, self._extra = validar_url_remota(url, encabezados)
        self.timeout = min(max(float(timeout or 30.0), 2.0), 300.0)
        self._id = 0
        self._sesion = ""
        self.servidor = {}
        self._inicializar()

    # ------------------------------------------------------------- transporte
    def _pedir(self, metodo, params, notificar=False):
        cuerpo = {"jsonrpc": "2.0", "method": metodo, "params": params or {}}
        if not notificar:
            self._id += 1
            cuerpo["id"] = self._id
        encabezados = {"Content-Type": "application/json",
                       "Accept": "application/json, text/event-stream",
                       "MCP-Protocol-Version": _VERSION_HTTP}
        if self._sesion:
            encabezados["Mcp-Session-Id"] = self._sesion
        encabezados.update(self._extra)
        peticion = urllib.request.Request(self.url, method="POST",
                                          data=json.dumps(cuerpo, ensure_ascii=False).encode("utf-8"),
                                          headers=encabezados)
        try:
            with urllib.request.urlopen(peticion, timeout=self.timeout) as respuesta:
                if notificar:
                    return None
                self._sesion = respuesta.headers.get("Mcp-Session-Id") or self._sesion
                tipo = (respuesta.headers.get("Content-Type") or "").lower()
                bruto = respuesta.read(4_000_000).decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            detalle = ""
            try:
                detalle = e.read(300).decode("utf-8", "replace")
            except Exception:
                pass
            raise ErrorMCP(f"El servidor MCP respondió HTTP {e.code}. {detalle[:200]}") from None
        except (urllib.error.URLError, OSError, ValueError) as e:
            raise ErrorMCP(f"No se pudo contactar el servidor MCP ({type(e).__name__}): "
                           f"{str(e)[:160]}") from None
        if "text/event-stream" in tipo:
            return self._de_sse(bruto, cuerpo.get("id"))
        return self._resultado(json.loads(bruto) if bruto.strip() else {})

    def _de_sse(self, bruto, esperado):
        """Extrae el mensaje JSON-RPC del flujo SSE que responde a `esperado`."""
        for evento in re.split(r"\n\n+", bruto):
            lineas = [ln[5:].strip() for ln in evento.splitlines()
                      if ln.lower().startswith("data:")]
            if not lineas:
                continue
            try:
                mensaje = json.loads("\n".join(lineas))
            except ValueError:
                continue
            if isinstance(mensaje, dict) and (mensaje.get("id") == esperado
                                              or "result" in mensaje or "error" in mensaje):
                return self._resultado(mensaje)
        raise ErrorMCP("El flujo SSE del servidor MCP terminó sin respuesta útil.")

    @staticmethod
    def _resultado(mensaje):
        if not isinstance(mensaje, dict):
            raise ErrorMCP("Respuesta MCP malformada (no es un objeto).")
        if "error" in mensaje:
            fallo = mensaje.get("error") or {}
            raise ErrorMCP(str(fallo.get("message") or "error del servidor MCP")[:300])
        if "result" not in mensaje:
            raise ErrorMCP("Respuesta MCP sin result ni error.")
        return mensaje["result"]

    # ------------------------------------------------------------- protocolo
    def _inicializar(self):
        resultado = self._pedir("initialize", {
            "protocolVersion": _VERSION_HTTP, "capabilities": {},
            "clientInfo": {"name": "Kori", "version": VERSION_PRODUCTO}})
        if not isinstance(resultado, dict):
            raise ErrorMCP("El servidor MCP no devolvió un initialize válido.")
        self.servidor = resultado
        try:
            self._pedir("notifications/initialized", {}, notificar=True)
        except ErrorMCP:
            pass  # algunos servidores responden distinto a la notificación; la sesión ya vive

    @property
    def nombre_servidor(self):
        return (self.servidor.get("serverInfo") or {}).get("name", "")

    @property
    def version_protocolo(self):
        return self.servidor.get("protocolVersion", "")

    def listar_herramientas(self):
        resultado = self._pedir("tools/list", {})
        return [t for t in resultado.get("tools", []) if isinstance(t, dict) and t.get("name")]

    def llamar(self, nombre, argumentos=None):
        resultado = self._pedir("tools/call", {"name": nombre, "arguments": argumentos or {}})
        texto = "\n".join(c.get("text", "") for c in resultado.get("content", [])
                          if isinstance(c, dict) and c.get("type") == "text")
        if resultado.get("isError"):
            raise ErrorMCP(texto or f"La herramienta '{nombre}' reportó un error sin detalle.")
        return texto

    def vivo(self):
        return True  # sin proceso: la conexión vive mientras la sesión sea válida

    def cerrar(self):
        """Cierra la sesión con DELETE (best-effort, 2 s); nunca lanza."""
        if not self._sesion:
            return
        try:
            peticion = urllib.request.Request(self.url, method="DELETE",
                                              headers={"Mcp-Session-Id": self._sesion, **self._extra})
            with urllib.request.urlopen(peticion, timeout=2.0):
                pass
        except Exception:
            pass  # el servidor puede ya haber soltado la sesión
        self._sesion = ""

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.cerrar()
        return False
