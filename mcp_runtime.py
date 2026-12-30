"""Gestión de servidores MCP declarados (M4 paso 2): sesión, estado y llamadas.

No importa a kori: la integración al catálogo (registrar/quitar herramientas)
y la auditoría llegan como callbacks inyectados. Un servidor declarado en
data/mcp_servidores.json es un proceso hijo por stdio (ClienteMCP) o una
URL http(s) remota (ClienteMCPHTTP, Streamable HTTP); se enumera con
tools/list y se llama con tools/call; si el JSON está dañado no bloquea
el arranque: solo se anota.
"""

import json
import re
import threading
import urllib.parse
from pathlib import Path

from mcp_cliente import ClienteMCP, ClienteMCPHTTP, ErrorMCP, validar_url_remota

_LIMITE_TEXTO = 20_000


def validar_config(datos):
    """Normaliza y valida el JSON de servidores; devuelve (config, errores).

    Forma: {"nombre": {"comando": "…", "argumentos": [...], "entorno": {...},
    "timeout": 30}}. Las entradas inválidas se reportan y se omiten: nunca
    revientan el arranque ni bloquean a los demás servidores.
    """
    config, errores = {}, []
    if datos is None:
        return config, errores
    if not isinstance(datos, dict):
        return config, ["mcp_servidores.json debe ser un objeto {nombre: {comando: …}}."]
    for nombre, entrada in datos.items():
        nombre = str(nombre or "").strip()
        if not nombre or not re.fullmatch(r"[A-Za-z0-9._-]{1,64}", nombre):
            errores.append(f"Servidor con nombre inválido omitido: {nombre!r}.")
            continue
        if not isinstance(entrada, dict):
            errores.append(f"Servidor '{nombre}' omitido: la entrada debe ser un objeto.")
            continue
        url_cruda = str(entrada.get("url") or "").strip()
        if url_cruda:
            config[nombre], fallo = _validar_remoto(nombre, entrada, url_cruda)
            if fallo:
                errores.append(fallo)
                config.pop(nombre, None)
            continue
        if not isinstance(entrada.get("comando"), str) or not entrada["comando"].strip():
            errores.append(f"Servidor '{nombre}' sin 'comando' (stdio) ni 'url' (remoto): omitido.")
            continue
        argumentos = entrada.get("argumentos") or []
        entorno = entrada.get("entorno") or {}
        if not isinstance(argumentos, list) or not all(isinstance(a, str) for a in argumentos):
            errores.append(f"Servidor '{nombre}': 'argumentos' debe ser una lista de cadenas; omitido.")
            continue
        if not isinstance(entorno, dict) or not all(isinstance(k, str) and isinstance(v, str)
                                                    for k, v in entorno.items()):
            errores.append(f"Servidor '{nombre}': 'entorno' debe ser un objeto de cadenas; omitido.")
            continue
        try:
            timeout = float(entrada.get("timeout") or 30.0)
        except (TypeError, ValueError):
            timeout = 30.0
        config[nombre] = {"comando": entrada["comando"].strip(),
                          "argumentos": [str(a) for a in argumentos],
                          "entorno": {str(k): str(v) for k, v in entorno.items()},
                          "timeout": min(max(timeout, 2.0), 300.0)}
    return config, errores


def _validar_remoto(nombre, entrada, url):
    """Valida un servidor remoto Streamable HTTP. Devuelve (config, error)."""
    partes = urllib.parse.urlparse(url)
    if partes.scheme not in ("http", "https") or not partes.hostname:
        return {}, f"Servidor '{nombre}': 'url' debe ser http(s) con host."
    if partes.username or partes.password:
        return {}, f"Servidor '{nombre}': la 'url' no puede incluir usuario ni contraseña."
    encabezados_crudos = entrada.get("encabezados") or {}
    if not isinstance(encabezados_crudos, dict) or not all(
            isinstance(k, str) and isinstance(v, str) for k, v in encabezados_crudos.items()):
        return {}, f"Servidor '{nombre}': 'encabezados' debe ser un objeto de cadenas."
    try:
        validar_url_remota(url, encabezados_crudos)
    except ErrorMCP as e:
        return {}, f"Servidor '{nombre}': {e}"
    except Exception:
        return {}, f"Servidor '{nombre}': encabezados inválidos."
    try:
        timeout = float(entrada.get("timeout") or 30.0)
    except (TypeError, ValueError):
        timeout = 30.0
    return {"comando": "", "argumentos": [], "entorno": {}, "url": url,
            "encabezados": {str(k): str(v) for k, v in encabezados_crudos.items()},
            "timeout": min(max(timeout, 2.0), 300.0)}, ""


def leer_servidores(carpeta):
    """Lee y valida data/mcp_servidores.json; dañado o ausente → sin servidores."""
    ruta = Path(carpeta) / "mcp_servidores.json"
    if not ruta.exists():
        return {}, []
    try:
        datos = json.loads(ruta.read_text("utf-8"))
    except (OSError, ValueError) as e:
        return {}, [f"mcp_servidores.json no se pudo leer ({e.__class__.__name__}); sin servidores MCP."]
    return validar_config(datos)


def nombre_herramienta(servidor, herramienta):
    """Identificador de catálogo: mcp_<servidor>_<herramienta>, solo [a-z0-9_]."""
    crudo = f"mcp_{servidor}_{herramienta}".lower()
    return re.sub(r"[^a-z0-9_]+", "_", crudo).strip("_")[:120]


class GestorMCP:
    """Sesiones por servidor y estado consultable; mutaciones serializadas."""

    def __init__(self, carpeta_datos, *, registrar=None, quitar=None, auditar=None):
        self._carpeta = Path(carpeta_datos)
        self._registrar = registrar
        self._quitar = quitar
        self._auditar = auditar
        self._lock = threading.RLock()
        self._sesiones = {}
        self._errores = {}
        self._herramientas = {}
        self._config, self._errores_config = leer_servidores(self._carpeta)

    # ---------------------------------------------------------------- config
    def recargar_config(self):
        with self._lock:
            self._config, self._errores_config = leer_servidores(self._carpeta)
            return self._config

    def servidores_configurados(self):
        with self._lock:
            return dict(self._config)

    # ---------------------------------------------------------------- estado
    def estado(self):
        with self._lock:
            lista = []
            for nombre, cfg in self._config.items():
                sesion = self._sesiones.get(nombre)
                lista.append({
                    "nombre": nombre, "comando": cfg["comando"], "url": cfg.get("url", ""),
                    "argumentos": cfg["argumentos"],
                    "conectado": bool(sesion and sesion.vivo()),
                    "error": self._errores.get(nombre, ""),
                    "herramientas": [{"nombre": t["name"], "descripcion": t.get("description", "")}
                                     for t in self._herramientas.get(nombre, [])],
                })
            return {"servidores": lista,
                    "avisos": list(self._errores_config),
                    "herramientas": sum(len(v) for v in self._herramientas.values())}

    # ---------------------------------------------------------------- sesiones
    def conectar(self, nombre):
        """Conecta un servidor y registra sus herramientas vía el callback."""
        with self._lock:
            cfg = self._config.get(nombre)
            if not cfg:
                raise ErrorMCP(f"Servidor MCP '{nombre}' no está declarado en mcp_servidores.json.")
            self.desconectar(nombre)
            try:
                if cfg.get("url"):
                    cliente = ClienteMCPHTTP(cfg["url"], encabezados=cfg["encabezados"],
                                             timeout=cfg["timeout"])
                else:
                    cliente = ClienteMCP(cfg["comando"], cfg["argumentos"], entorno=cfg["entorno"] or None,
                                         timeout=cfg["timeout"])
                herramientas = cliente.listar_herramientas()
            except ErrorMCP as e:
                self._errores[nombre] = str(e)
                self._auditar_y(nombre, "mcp_conectar", {"error": str(e)[:200]})
                raise
            self._sesiones[nombre] = cliente
            self._herramientas[nombre] = herramientas
            self._errores.pop(nombre, None)
            if self._registrar:
                self._registrar(nombre, cfg, herramientas)
            self._auditar_y(nombre, "mcp_conectar",
                            {"herramientas": [t["name"] for t in herramientas]})
            return herramientas

    def desconectar(self, nombre):
        with self._lock:
            sesion = self._sesiones.pop(nombre, None)
            herramientas = self._herramientas.pop(nombre, None)
            if self._quitar and herramientas is not None:
                self._quitar(nombre)
            if sesion:
                sesion.cerrar()
                self._auditar_y(nombre, "mcp_desconectar", {})

    def llamar(self, servidor, herramienta, argumentos):
        """Llama una herramienta del servidor; el resultado es DATOS y se trunca."""
        with self._lock:
            sesion = self._sesiones.get(servidor)
            if not sesion or not sesion.vivo():
                raise ErrorMCP(f"El servidor MCP '{servidor}' no está conectado.")
        texto = sesion.llamar(herramienta, argumentos)
        self._auditar_y(servidor, "mcp_llamada",
                        {"herramienta": herramienta, "argumentos": argumentos,
                         "respuesta_largo": len(texto)})
        if len(texto) > _LIMITE_TEXTO:
            return texto[:_LIMITE_TEXTO] + "\n[Respuesta MCP truncada a 20.000 caracteres; pide partes específicas si necesitas más.]"
        return texto

    def cerrar_todo(self):
        with self._lock:
            for nombre in list(self._sesiones):
                self.desconectar(nombre)

    def _auditar_y(self, servidor, accion, detalles):
        if self._auditar:
            try:
                self._auditar(accion, {"servidor": servidor, **detalles})
            except Exception:
                pass  # la bitácora nunca debe impedir gestionar sesiones
