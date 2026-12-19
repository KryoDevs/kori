"""Transporte para APIs compatibles con OpenAI Chat Completions.

El módulo no administra configuración ni credenciales: recibe esos valores desde
Kori y devuelve el mismo formato de llamadas de herramienta que el orquestador.
"""
from __future__ import annotations

import ipaddress
import json
import urllib.error
import urllib.parse
import urllib.request


class ErrorProveedor(RuntimeError):
    """Error legible durante la validación, solicitud o lectura de la API."""


def url_es_loopback(valor: str) -> bool:
    """Indica si una URL válida apunta a localhost o a una dirección IP de loopback."""
    url = normalizar_base_url(valor)
    hostname = urllib.parse.urlsplit(url).hostname or ""
    try:
        return hostname.lower() == "localhost" or ipaddress.ip_address(hostname).is_loopback
    except ValueError:
        return hostname.lower() == "localhost"


def normalizar_base_url(valor: str, sin_internet: bool = False) -> str:
    url = str(valor or "").strip().rstrip("/")
    if not url or any(ord(c) < 32 or c.isspace() for c in url):
        raise ErrorProveedor("La URL base del proveedor compatible no es válida.")
    try:
        partes = urllib.parse.urlsplit(url)
        puerto = partes.port
        hostname = partes.hostname or ""
    except (ValueError, TypeError, AttributeError):
        raise ErrorProveedor("La URL base del proveedor compatible no es válida.") from None

    try:
        loopback = hostname.lower() == "localhost" or ipaddress.ip_address(hostname).is_loopback
    except ValueError:
        loopback = hostname.lower() == "localhost"

    if (partes.scheme not in {"http", "https"} or not partes.hostname or partes.username or partes.password
            or partes.query or partes.fragment):
        raise ErrorProveedor("Usa una URL HTTP(S) válida, sin credenciales, parámetros ni fragmentos.")
    ruta_decodificada = urllib.parse.unquote(partes.path)
    if ruta_decodificada and any(p in {".", ".."} for p in ruta_decodificada.split("/")):
        raise ErrorProveedor("La ruta de la URL base no puede contener segmentos relativos.")
    if partes.scheme == "http" and not loopback:
        raise ErrorProveedor("Las URL remotas deben usar HTTPS; HTTP solo se permite en localhost.")
    if sin_internet and not loopback:
        raise ErrorProveedor("Modo sin internet: el proveedor compatible debe estar en localhost.")
    if puerto is not None and not 1 <= puerto <= 65535:
        raise ErrorProveedor("El puerto de la URL base debe estar entre 1 y 65535.")
    return url


def mensajes_chat(sistema: str, mensajes: list[dict]) -> list[dict]:
    salida = [{"role": "system", "content": str(sistema)}]
    for mensaje in mensajes:
        rol = mensaje.get("role")
        if rol == "user":
            salida.append({"role": "user", "content": str(mensaje.get("content") or "")})
        elif rol == "assistant":
            elemento = {"role": "assistant", "content": str(mensaje.get("content") or "")}
            llamadas = []
            for llamada in mensaje.get("tool_calls") or []:
                llamadas.append({
                    "id": str(llamada.get("id") or ""),
                    "type": "function",
                    "function": {"name": str(llamada.get("name") or ""),
                                 "arguments": json.dumps(llamada.get("args") or {}, ensure_ascii=False)},
                })
            if llamadas:
                elemento["tool_calls"] = llamadas
            salida.append(elemento)
        elif rol == "tool":
            item = {"role": "tool", "content": str(mensaje.get("content") or ""),
                    "tool_call_id": str(mensaje.get("tool_call_id") or "")}
            if mensaje.get("name"):
                item["name"] = str(mensaje["name"])
            salida.append(item)
    return salida


def _mensaje_error(crudo: bytes) -> str:
    texto = crudo.decode("utf-8", errors="replace")[:2000]
    try:
        dato = json.loads(texto)
        error = dato.get("error") if isinstance(dato, dict) else None
        if isinstance(error, dict):
            return str(error.get("message") or error.get("type") or texto)[:1000]
        if isinstance(error, str):
            return error[:1000]
    except (ValueError, TypeError):
        pass
    return texto or "respuesta vacía"


def chat_completions(*, base_url: str, clave: str, modelo: str, mensajes: list[dict],
                     herramientas: list[dict], emitir, cancelado, abrir, sin_internet: bool = False,
                     timeout: int = 300) -> tuple[str, list[dict], dict]:
    """Consume un stream SSE y convierte tool_calls a la forma interna de Kori."""
    base = normalizar_base_url(base_url, sin_internet=sin_internet)
    ruta = base if base.endswith("/chat/completions") else base + "/chat/completions"
    cuerpo = {"model": str(modelo), "messages": mensajes, "stream": True}
    if herramientas:
        cuerpo["tools"] = herramientas
        cuerpo["tool_choice"] = "auto"
    encabezados = {"Content-Type": "application/json", "Accept": "text/event-stream"}
    if clave:
        encabezados["Authorization"] = "Bearer " + clave
    solicitud = urllib.request.Request(ruta, data=json.dumps(cuerpo, ensure_ascii=False).encode("utf-8"),
                                       headers=encabezados, method="POST")
    try:
        respuesta = abrir(solicitud, timeout=timeout)
    except urllib.error.HTTPError as exc:
        raise ErrorProveedor(f"La API compatible respondió HTTP {exc.code}: {_mensaje_error(exc.read(16_000))}") from exc
    except (urllib.error.URLError, OSError) as exc:
        raise ErrorProveedor(f"No pude conectar con el proveedor compatible: {exc}") from exc

    fragmentos = []
    llamadas = {}
    uso = {}
    total_bytes = 0
    with respuesta:
        for linea in respuesta:
            if cancelado():
                break
            total_bytes += len(linea)
            if len(linea) > 1_000_000 or total_bytes > 16_000_000:
                raise ErrorProveedor("El stream de la API superó el límite de 16 MB.")
            if not linea.startswith(b"data:"):
                continue
            dato = linea[5:].strip()
            if not dato or dato == b"[DONE]":
                if dato == b"[DONE]":
                    break
                continue
            try:
                evento = json.loads(dato)
            except (ValueError, UnicodeError) as exc:
                raise ErrorProveedor("El proveedor compatible envió un evento SSE con JSON inválido.") from exc
            if not isinstance(evento, dict):
                raise ErrorProveedor("El proveedor compatible envió un evento SSE con formato inesperado.")
            if evento.get("error"):
                raise ErrorProveedor(_mensaje_error(json.dumps(evento).encode("utf-8")))
            if isinstance(evento.get("usage"), dict):
                uso = evento["usage"]
            opciones = evento.get("choices") or []
            if not opciones or not isinstance(opciones[0], dict):
                continue
            delta = opciones[0].get("delta") or {}
            if not isinstance(delta, dict):
                continue
            texto = delta.get("content")
            if isinstance(texto, list):
                texto = "".join(str(p.get("text") or "") for p in texto if isinstance(p, dict))
            if isinstance(texto, str) and texto:
                fragmentos.append(texto)
                emitir({"t": "tok", "v": texto})
            for parte in delta.get("tool_calls") or []:
                if not isinstance(parte, dict):
                    continue
                indice = parte.get("index", 0)
                if isinstance(indice, bool) or not isinstance(indice, int) or indice < 0 or indice >= 64:
                    raise ErrorProveedor("El proveedor envió un índice de herramienta no válido.")
                llamada = llamadas.setdefault(indice, {"id": "", "name": "", "arguments": ""})
                if parte.get("id"):
                    llamada["id"] = str(parte["id"])[:256]
                funcion = parte.get("function") or {}
                if not isinstance(funcion, dict):
                    raise ErrorProveedor("El proveedor envió una función de herramienta no válida.")
                if funcion.get("name"):
                    llamada["name"] += str(funcion["name"])
                    if len(llamada["name"]) > 2000:
                        raise ErrorProveedor("El nombre de la herramienta superó el límite permitido.")
                if funcion.get("arguments"):
                    llamada["arguments"] += str(funcion["arguments"])
                if len(llamada["arguments"]) > 100_000:
                    raise ErrorProveedor("Los argumentos de la herramienta superaron el límite permitido.")

    resultado = []
    for indice in sorted(llamadas):
        llamada = llamadas[indice]
        try:
            argumentos = json.loads(llamada["arguments"] or "{}")
        except ValueError as exc:
            raise ErrorProveedor("El proveedor devolvió argumentos JSON inválidos para una herramienta.") from exc
        if not isinstance(argumentos, dict):
            raise ErrorProveedor("Los argumentos de la herramienta deben ser un objeto JSON.")
        nombre = llamada["name"].strip()
        if not nombre:
            raise ErrorProveedor("El proveedor devolvió una llamada de herramienta sin nombre.")
        resultado.append({"id": llamada["id"] or "tc_api_" + str(indice), "name": nombre, "args": argumentos})
    if not cancelado() and not fragmentos and not resultado:
        raise ErrorProveedor("El proveedor cerró el stream sin devolver texto ni llamadas a herramientas.")
    return "".join(fragmentos), resultado, uso
