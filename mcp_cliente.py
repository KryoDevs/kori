"""Cliente MCP por stdio: JSON-RPC 2.0 sobre subproceso, solo biblioteca estándar.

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
import subprocess
import threading
from collections import deque

from version import VERSION as VERSION_PRODUCTO

VERSION_PROTOCOLO = "2024-11-05"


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
