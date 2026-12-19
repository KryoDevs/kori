"""Sondeos de conectividad de proveedores: no envían prompts ni guardan claves."""
from __future__ import annotations

import ipaddress
import json
import urllib.error
import urllib.parse
import urllib.request

import adaptadores_ia
import privacidad_errores


_LIMITE_RESPUESTA = 5_000_000
_TIMEOUT = 8


def _loopback(host: str) -> bool:
    host = (host or "").lower().strip("[]")
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def _mensaje_error(texto: str, clave: str) -> str:
    return privacidad_errores.mensaje_proveedor(texto, clave, limite=700)


def _leer_json(abrir, solicitud, clave: str):
    try:
        with abrir(solicitud, timeout=_TIMEOUT) as respuesta:
            codigo = int(getattr(respuesta, "status", 200))
            crudo = respuesta.read(_LIMITE_RESPUESTA + 1)
    except urllib.error.HTTPError as exc:
        detalle = _mensaje_error(exc.read(16_000).decode("utf-8", "replace"), clave)
        if exc.code in {401, 403}:
            detalle = f"El proveedor rechazó la clave o los permisos (HTTP {exc.code}): {detalle}"
        elif exc.code == 404:
            detalle = f"El proveedor no ofrece su catálogo de modelos en esta ruta (HTTP 404): {detalle}"
        elif exc.code == 429:
            detalle = "El proveedor limitó temporalmente las solicitudes (HTTP 429)."
        else:
            detalle = f"El proveedor respondió HTTP {exc.code}: {detalle}"
        return False, exc.code, None, detalle
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        motivo = getattr(exc, "reason", exc)
        if isinstance(exc, TimeoutError) or isinstance(motivo, TimeoutError):
            return False, 0, None, f"El proveedor tardó más de {_TIMEOUT} segundos en responder."
        detalle = privacidad_errores.ocultar_clave(motivo, clave, limite=400)
        return False, 0, None, f"No pude conectar con el proveedor: {detalle}"

    if len(crudo) > _LIMITE_RESPUESTA:
        return False, codigo, None, "El catálogo del proveedor superó el límite de 5 MB."
    try:
        dato = json.loads(crudo.decode("utf-8"))
    except (ValueError, UnicodeError):
        return True, codigo, None, "El servidor responde, pero su catálogo no devolvió JSON válido."
    if not isinstance(dato, dict):
        return True, codigo, None, "El servidor responde, pero devolvió un catálogo con formato inesperado."
    return True, codigo, dato, ""


def _modelos(dato: dict, campo: str = "data", *, modelo: str = "", ollama: bool = False,
             gratuitos_primero: bool = False) -> list[str] | None:
    """Examina todo el catálogo, pero limita la lista devuelta a la interfaz."""
    lista = dato.get(campo)
    if not isinstance(lista, list):
        return None
    modelos = []
    encontrados = set()
    encontrado = ""
    if gratuitos_primero:
        lista = sorted(lista, key=lambda item: 0 if isinstance(item, dict) and
                       str(item.get("id") or "").endswith(":free") else 1)
    for item in lista:
        if not isinstance(item, dict):
            continue
        nombre = str(item.get("id") or item.get("name") or "")
        if not nombre or len(nombre) > 200 or any(ord(c) < 32 for c in nombre):
            continue
        if len(modelos) < 200 and nombre not in encontrados:
            modelos.append(nombre)
            encontrados.add(nombre)
        if modelo and (nombre == modelo or (ollama and (
                nombre == modelo + ":latest" or nombre.split(":", 1)[0] == modelo))):
            encontrado = nombre
    if encontrado and encontrado not in modelos:
        modelos[-1:] = [encontrado]  # Mantener el máximo de 200 sin perder la coincidencia.
    return modelos


def _resultado(proveedor: str, modelo: str, conectado: bool, modelos: list[str] | None, detalle: str):
    disponible = None if modelos is None or not modelo else modelo in modelos
    if conectado and disponible is False:
        detalle = f"El proveedor responde, pero el modelo configurado «{modelo}» no aparece en su catálogo."
    elif conectado and disponible is True:
        detalle = f"Conexión correcta. El modelo «{modelo}» está disponible."
    elif conectado and not detalle:
        detalle = "El proveedor responde. No publicó un catálogo de modelos para validar el nombre configurado."
    return {
        "ok": conectado and modelos is not None and disponible is not False,
        "conectado": conectado,
        "proveedor": proveedor,
        "modelo": modelo,
        "modelo_disponible": disponible,
        "modelos": modelos or [],
        "detalle": detalle,
    }


def probar_ollama(*, url: str, modelo: str, sin_internet: bool, abrir):
    try:
        partes = urllib.parse.urlsplit(str(url or "").strip())
        host = partes.hostname or ""
        if (partes.scheme not in {"http", "https"} or not host or partes.username or partes.password
                or partes.query or partes.fragment):
            raise ValueError("La URL configurada para Ollama no es válida.")
        if sin_internet and not _loopback(host):
            raise ValueError("Modo Sin internet: Ollama debe estar en localhost.")
        if partes.scheme == "http" and not _loopback(host):
            raise ValueError("Un servidor Ollama remoto debe usar HTTPS.")
        destino = str(url).rstrip("/") + "/api/tags"
        solicitud = urllib.request.Request(destino, headers={"Accept": "application/json"})
        conectado, _codigo, dato, detalle = _leer_json(abrir, solicitud, "")
        if not conectado:
            if "conectar" in detalle.lower() or "segundos" in detalle.lower():
                detalle += " Comprueba que Ollama esté iniciado en localhost; Kori también intenta abrirlo al arrancar."
            return _resultado("local", modelo, False, None, detalle)
        if dato is None:
            return _resultado("local", modelo, True, None, detalle)
        modelos = _modelos(dato, "models", modelo=modelo, ollama=True)
        if modelos is None:
            return _resultado("local", modelo, True, None, "Ollama responde, pero no devolvió el catálogo esperado.")
        if modelo and any(nombre == modelo or nombre == modelo + ":latest"
                          or nombre.split(":", 1)[0] == modelo for nombre in modelos):
            modelos = list(dict.fromkeys([modelo, *modelos]))
        return _resultado("local", modelo, True, modelos, "")
    except (ValueError, TypeError) as exc:
        return _resultado("local", modelo, False, None, str(exc))


def probar_compatible(*, base_url: str, modelo: str, clave: str, sin_internet: bool, abrir):
    try:
        base = adaptadores_ia.normalizar_base_url(base_url, sin_internet=sin_internet)
    except adaptadores_ia.ErrorProveedor as exc:
        return _resultado("compatible", modelo, False, None, str(exc))
    ruta = base if base.endswith("/models") else base + "/models"
    encabezados = {"Accept": "application/json"}
    if clave:
        encabezados["Authorization"] = "Bearer " + clave
    solicitud = urllib.request.Request(ruta, headers=encabezados)
    conectado, _codigo, dato, detalle = _leer_json(abrir, solicitud, clave)
    if not conectado or dato is None:
        return _resultado("compatible", modelo, conectado, None, detalle)
    partes = urllib.parse.urlsplit(base)
    es_catalogo_openrouter = (partes.scheme == "https" and partes.hostname == "openrouter.ai"
                               and partes.port in {None, 443} and partes.path.rstrip("/") == "/api/v1")
    modelos = _modelos(dato, modelo=modelo, gratuitos_primero=es_catalogo_openrouter)
    # Evitar reflejar una clave en la lista si un proveedor devuelve datos anómalos.
    if clave and modelos is not None:
        modelos = [m for m in modelos if clave not in m]
    resultado = _resultado("compatible", modelo, True, modelos, "")
    es_openrouter = (partes.scheme == "https" and partes.hostname == "openrouter.ai"
                     and partes.port in {None, 443} and partes.path.rstrip("/") in {"/api/v1", "/api/v1/models"})
    if modelos is not None and modelo == "openrouter/free" and es_openrouter and resultado["modelo_disponible"] is False:
        # Es un router documentado; su ausencia en el catálogo no prueba que sea inválido.
        resultado.update(
            modelo_disponible=None, advertencia=True,
            detalle=("OpenRouter responde. «openrouter/free» es su router gratuito, pero no aparece en este catálogo. "
                     "No se han comprobado la clave, la cuota ni la disponibilidad: envía un mensaje de prueba si lo deseas."),
        )
    elif resultado["modelo_disponible"] is True:
        resultado["detalle"] = (f"El proveedor responde y «{modelo}» aparece en el catálogo. "
                                "Esta comprobación no verifica la clave, cuota ni disponibilidad para generar respuestas.")
    if not clave and partes.hostname in {"openrouter.ai", "api.groq.com", "generativelanguage.googleapis.com"}:
        resultado.update(ok=False, advertencia=True,
                         detalle="El catálogo responde, pero falta una API key de este proveedor para generar respuestas. Crea una clave e introdúcela en Ajustes.")
    resultado["clave_enviada"] = bool(clave)
    return resultado


def probar_anthropic(*, modelo: str, clave: str, sin_internet: bool, abrir):
    if sin_internet:
        return _resultado("nube", modelo, False, None, "Modo Sin internet: la API de Anthropic está bloqueada.")
    if not clave:
        return _resultado("nube", modelo, False, None, "No hay una API key de Anthropic configurada.")
    destino = "https://api.anthropic.com/v1/models"
    encabezados = {"Accept": "application/json", "x-api-key": clave,
                   "anthropic-version": "2023-06-01"}
    solicitud = urllib.request.Request(destino, headers=encabezados)
    conectado, _codigo, dato, detalle = _leer_json(abrir, solicitud, clave)
    if not conectado or dato is None:
        return _resultado("nube", modelo, conectado, None, detalle)
    return _resultado("nube", modelo, True, _modelos(dato, modelo=modelo), "")
