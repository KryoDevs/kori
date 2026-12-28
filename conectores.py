#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Conectores locales de Kori para servicios externos, empezando por Spotify.

El transporte es la biblioteca estándar: no se agregan dependencias. El flujo
Spotify es Authorization Code + PKCE sin client secret: Kori genera la URL de
autorización, el navegador redirige a una URL de retorno fija
(http://127.0.0.1:8788/callback) que no necesita estar escuchando — la persona
copia la URL completa de la barra de direcciones y Kori canjea el código.
El token de refresco vive en el almacén del sistema cuando hay keyring y, si
no, en data/conectores/spotify.json (archivo local del usuario).

Este módulo no decide políticas: las aprobaciones las aplica politica_permisos.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import almacen

AUTORIZAR = "https://accounts.spotify.com/authorize"
TOKEN = "https://accounts.spotify.com/api/token"
API = "https://api.spotify.com/v1"
REDIRECCION_PUERTO = 8788
REDIRECCION_URI = f"http://127.0.0.1:{REDIRECCION_PUERTO}/callback"
ALCANCE = "user-read-playback-state user-modify-playback-state"
CONECTORES = {"spotify": {"nombre": "Spotify", "tipo": "música y control de reproducción"}}
_TIMEOUT = 15

_RE_CLIENTE = re.compile(r"^[0-9a-zA-Z-]{16,64}$")
_RE_CODIGO = re.compile(r"^[A-Za-z0-9._~-]{8,256}$")


class ErrorConector(ValueError):
    """Error legible para el usuario desde un conector."""


_PAGINA_OK = ("<!doctype html><html lang=\"es\"><head><meta charset=\"utf-8\"><title>Kori</title></head>"
              "<body style=\"font-family:system-ui,sans-serif;background:#f3efe9;color:#1e1a18;padding:32px\">"
              "<h1>Kori</h1><p><strong>Spotify conectado.</strong> Puedes cerrar esta ventana y volver a la terminal.</p>"
              "</body></html>")
_PAGINA_PERDIDA = ("<!doctype html><html lang=\"es\"><head><meta charset=\"utf-8\"><title>Kori</title></head>"
                   "<body style=\"font-family:system-ui,sans-serif;background:#f3efe9;color:#1e1a18;padding:32px\">"
                   "<h1>Kori</h1><p>Esta dirección no es la página de retorno de Spotify.</p></body></html>")


# ---------------------------------------------------------------- almacen
def _ruta(datos):
    return Path(datos) / "conectores" / "spotify.json"


def _leer(datos):
    valor = almacen.leer_json(_ruta(datos), {})
    return valor if isinstance(valor, dict) else {}


def _guardar(datos, estructura):
    almacen.guardar_json(_ruta(datos), estructura)
    return estructura


def _clave_segura(datos, campo):
    """Prefiere el almacén del sistema; data/conectores es el respaldo local."""
    try:
        import keyring
        valor = keyring.get_password("kori", f"spotify-{campo}")
        if valor:
            return valor
    except Exception:
        pass
    return str(_leer(datos).get(campo) or "")


def _clave_guardar(datos, campo, valor):
    guardado = False
    try:
        import keyring
        keyring.set_password("kori", f"spotify-{campo}", valor)
        guardado = True
    except Exception:
        guardado = False
    estructura = _leer(datos)
    if not guardado:
        estructura[campo] = valor
        _guardar(datos, estructura)
    else:
        estructura.pop(campo, None)
        _guardar(datos, estructura)
    return guardado


def guardar_cliente(datos, cliente_id):
    cliente_id = str(cliente_id or "").strip()
    if not _RE_CLIENTE.fullmatch(cliente_id):
        raise ErrorConector("El Client ID de Spotify no tiene el formato esperado (16-64 caracteres alfanuméricos).")
    estructura = _leer(datos)
    estructura["cliente_id"] = cliente_id
    _guardar(datos, estructura)
    return cliente_id


def cliente_id(datos):
    return str(_leer(datos).get("cliente_id") or "")


# ---------------------------------------------------------------- transporte
def _http_json(url, *, metodo="GET", token=None, cuerpo=None, formulario=None):
    cabeceras = {"User-Agent": "Kori-Conectores/1.0"}
    datos_envio = None
    if formulario is not None:
        datos_envio = urllib.parse.urlencode(formulario).encode("utf-8")
        cabeceras["Content-Type"] = "application/x-www-form-urlencoded"
    elif cuerpo is not None:
        datos_envio = json.dumps(cuerpo, ensure_ascii=False).encode("utf-8")
        cabeceras["Content-Type"] = "application/json"
    if token:
        cabeceras["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=datos_envio, headers=cabeceras, method=metodo)
    try:
        with urllib.request.urlopen(req, timeout=_TIMEOUT) as resp:
            bruto = resp.read(300_000)
            codigo = resp.status
    except urllib.error.HTTPError as e:
        detalle = ""
        try:
            detalle = e.read(2_000).decode("utf-8", "replace")
        except OSError:
            pass
        raise ErrorConector(f"Spotify respondió HTTP {e.code}: {detalle[:300] or 'sin detalle'}") from None
    except (urllib.error.URLError, OSError) as e:
        raise ErrorConector(f"No se pudo conectar con Spotify ({type(e).__name__}).") from e
    if not bruto:
        return {}, codigo
    try:
        return json.loads(bruto.decode("utf-8")), codigo
    except (ValueError, UnicodeError):
        raise ErrorConector("Spotify devolvió una respuesta ilegible.") from None


# ---------------------------------------------------------------- flujo PKCE
def _pkce():
    verificador = base64.urlsafe_b64encode(secrets.token_bytes(64)).rstrip(b"=").decode("ascii")
    reto = base64.urlsafe_b64encode(hashlib.sha256(verificador.encode("ascii")).digest()).rstrip(b"=").decode("ascii")
    return verificador, reto


def iniciar_conexion(datos):
    """Genera la URL de autorización y guarda el estado PKCE pendiente."""
    cliente = cliente_id(datos)
    if not cliente:
        raise ErrorConector(
            "Falta el Client ID de Spotify. Crea una app en developer.spotify.com/dashboard, "
            f"agrega como Redirect URI exactamente {REDIRECCION_URI} y guarda el Client ID con la "
            "acción 'cliente' o 'conectar'.")
    verificador, reto = _pkce()
    estado = secrets.token_urlsafe(24)
    estructura = _leer(datos)
    estructura["pendiente"] = {"estado": estado, "verificador": verificador, "creado": time.time()}
    _guardar(datos, estructura)
    params = urllib.parse.urlencode({
        "client_id": cliente, "response_type": "code", "redirect_uri": REDIRECCION_URI,
        "scope": ALCANCE, "state": estado, "code_challenge_method": "S256", "code_challenge": reto,
    })
    return f"{AUTORIZAR}?{params}"


def completar_conexion(datos, url_respuesta):
    """Canjea el código de la URL de retorno copiada por la persona usuaria."""
    pendiente = _leer(datos).get("pendiente") or {}
    if not isinstance(pendiente, dict) or not pendiente.get("estado") or not pendiente.get("verificador"):
        raise ErrorConector("No hay una conexión iniciada; pide primero la URL de autorización (acción 'conectar').")
    if time.time() - float(pendiente.get("creado") or 0) > 600:
        raise ErrorConector("La solicitud de autorización caducó (10 minutos); inicia la conexión de nuevo.")
    partes = urllib.parse.urlsplit(str(url_respuesta or "").strip())
    consulta = urllib.parse.parse_qs(partes.query)
    if "error" in consulta:
        raise ErrorConector(f"Spotify devolvió un error de autorización: {consulta['error'][0]}")
    codigo = (consulta.get("code") or [""])[0]
    estado = (consulta.get("state") or [""])[0]
    if not _RE_CODIGO.fullmatch(codigo) or not secrets.compare_digest(estado, str(pendiente["estado"])):
        raise ErrorConector("La URL de retorno no trae un código y estado válidos; copia la URL completa tras autorizar.")
    cliente = cliente_id(datos)
    respuesta, _ = _http_json(TOKEN, metodo="POST", formulario={
        "grant_type": "authorization_code", "code": codigo, "redirect_uri": REDIRECCION_URI,
        "client_id": cliente, "code_verifier": str(pendiente["verificador"]),
    })
    if not respuesta.get("access_token") or not respuesta.get("refresh_token"):
        raise ErrorConector("Spotify no devolvió los tokens esperados; revisa que el Redirect URI coincida exactamente.")
    estructura = _leer(datos)
    estructura.pop("pendiente", None)
    _guardar(datos, estructura)
    _clave_guardar(datos, "refresh_token", str(respuesta["refresh_token"]))
    _clave_guardar(datos, "access_token", str(respuesta["access_token"]))
    estructura = _leer(datos)
    estructura["vence"] = time.time() + int(respuesta.get("expires_in") or 3600)
    estructura["alcance"] = str(respuesta.get("scope") or ALCANCE)
    _guardar(datos, estructura)
    return {"conectado": True, "vence_en": int(respuesta.get("expires_in") or 3600)}


def _pagina_respuesta(sock, texto, codigo):
    cuerpo = texto.encode("utf-8")
    motivo = "OK" if codigo == 200 else "Not Found"
    sock.sendall(f"HTTP/1.1 {codigo} {motivo}\r\nContent-Type: text/html; charset=utf-8\r\n"
                 f"Content-Length: {len(cuerpo)}\r\nConnection: close\r\n\r\n".encode("ascii") + cuerpo)


def _bind_host():
    """Host de escucha del retorno de Spotify. 127.0.0.1 en uso normal; con
    KORI_SPOTIFY_BIND=0.0.0.0 el proxy de Docker puede entregar el callback."""
    return (os.environ.get("KORI_SPOTIFY_BIND") or "127.0.0.1").strip() or "127.0.0.1"


def escuchar_respuesta(datos, segundos=180, url_autorizacion=None, abrir_navegador=None):
    """Flujo rápido de conexión: espera la redirección de Spotify en 127.0.0.1:8788 y canjea.

    Pensado para la CLI: abre el navegador con la URL de autorización, queda a la
    espera en el puerto de retorno y cuando Spotify redirige con el código hace el
    canje al instante, sin copiar nada a mano. Si el puerto está ocupado o nadie
    llega a tiempo, no queda nada a medias: se puede repetir o usar la acción
    'canjear' con la URL copiada manualmente.
    """
    import socket
    import webbrowser
    url = url_autorizacion or iniciar_conexion(datos)
    servidor = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        # Permitir reintentos inmediatos sin chocar con TIME_WAIT de intentos previos.
        # En Windows, SO_REUSEADDR permite secuestrar el puerto: se usa exclusivo.
        if os.name == "nt":
            if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                servidor.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            servidor.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        servidor.bind((_bind_host(), REDIRECCION_PUERTO))
        servidor.listen(3)
        servidor.settimeout(segundos)
    except OSError as e:
        servidor.close()
        raise ErrorConector("El puerto 8788 está ocupado por otro programa u otra instancia de Kori. "
                            "Usa el flujo manual: abre la URL de autorización, copia la dirección de "
                            f"retorno y canjéala ({e}).") from e
    url_retorno = None
    try:
        if abrir_navegador is None:
            abrir_navegador = webbrowser.open
        if abrir_navegador:
            try:
                abrir_navegador(url)
            except Exception:
                pass   # sin navegador: la URL impresa sirve para el flujo manual
        while True:
            try:
                conexion, _ = servidor.accept()
            except socket.timeout:
                raise ErrorConector("Tiempo agotado: no llegó la redirección a http://127.0.0.1:8788/callback. "
                                    "Vuelve a intentarlo, o abre la URL, copia la dirección de retorno y "
                                    "usa la acción 'canjear'.") from None
            with conexion:
                conexion.settimeout(10)
                bruto = b""
                try:
                    while b"\r\n\r\n" not in bruto and len(bruto) < 8192:
                        pedazo = conexion.recv(4096)
                        if not pedazo:
                            break
                        bruto += pedazo
                except OSError:
                    continue
                linea = bruto.split(b"\r\n", 1)[0].decode("latin-1", "replace")
                partes = linea.split(" ")
                destino = partes[1] if len(partes) >= 2 else ""
                trae_codigo = "?" in destino and "code=" in destino.split("?", 1)[1]
                if destino.startswith("/callback") and trae_codigo:
                    try:
                        _pagina_respuesta(conexion, _PAGINA_OK, 200)
                    except OSError:
                        pass   # el código ya fue capturado; el canje sigue igual
                    url_retorno = "http://127.0.0.1" + destino
                    break
                try:
                    _pagina_respuesta(conexion, _PAGINA_PERDIDA, 404)
                except OSError:
                    continue
    finally:
        servidor.close()
    return completar_conexion(datos, url_retorno)


def desconectar(datos):
    estructura = _leer(datos)
    estructura.pop("vence", None)
    estructura.pop("alcance", None)
    _guardar(datos, estructura)
    try:
        import keyring
        for campo in ("access_token", "refresh_token"):
            keyring.delete_password("kori", f"spotify-{campo}")
    except Exception:
        pass
    return True


def _token_actual(datos):
    estructura = _leer(datos)
    token = str(_leer(datos).get("access_token") or "") or str(_clave_segura(datos, "access_token") or "")
    vence = float(estructura.get("vence") or 0)
    if token and time.time() < vence - 30:
        return token
    refresco = str(_clave_segura(datos, "refresh_token") or "")
    if not refresco:
        raise ErrorConector("Spotify no está conectado: inicia la conexión con la acción 'conectar'.")
    cliente = cliente_id(datos)
    respuesta, _ = _http_json(TOKEN, metodo="POST", formulario={
        "grant_type": "refresh_token", "refresh_token": refresco, "client_id": cliente,
    })
    if not respuesta.get("access_token"):
        raise ErrorConector("Spotify no renovó la sesión; vuelve a conectar.")
    token = str(respuesta["access_token"])
    _clave_guardar(datos, "access_token", token)
    estructura = _leer(datos)
    estructura["vence"] = time.time() + int(respuesta.get("expires_in") or 3600)
    if respuesta.get("refresh_token"):
        _clave_guardar(datos, "refresh_token", str(respuesta["refresh_token"]))
    _guardar(datos, estructura)
    return token


def estado(datos):
    estructura = _leer(datos)
    conectado = bool(_clave_segura(datos, "refresh_token"))
    token = str(_clave_segura(datos, "access_token") or "")
    vence = float(estructura.get("vence") or 0)
    return {"conectado": conectado, "cliente_id_registrado": bool(cliente_id(datos)),
            "sesion_valida": bool(conectado and token and time.time() < vence - 30),
            "vence_en_s": max(0, int(vence - time.time())) if vence else None,
            "alcance": str(estructura.get("alcance") or ""),
            "redirect_uri": REDIRECCION_URI}


# ---------------------------------------------------------------- acciones
def _reproducir(datos, metodo, ruta, cuerpo=None):
    token = _token_actual(datos)
    _, codigo = _http_json(API + ruta, metodo=metodo, token=token, cuerpo=cuerpo)
    return codigo


def _dispositivos(datos):
    token = _token_actual(datos)
    respuesta, _ = _http_json(API + "/me/player/devices", token=token)
    return [(d.get("name") or "Dispositivo", d.get("type") or "", bool(d.get("is_active")))
            for d in respuesta.get("devices") or []][:8]


def _reproduccion(datos):
    token = _token_actual(datos)
    respuesta, codigo = _http_json(API + "/me/player", token=token)
    if codigo == 204 or not respuesta:
        dispositivos = _dispositivos(datos)
        if not dispositivos:
            raise ErrorConector("No hay una reproducción activa ni dispositivos Spotify abiertos.")
        lista = ", ".join(f"{n} ({t}{' · activo' if a else ''})" for n, t, a in dispositivos)
        raise ErrorConector(f"Sin reproducción activa. Dispositivos disponibles: {lista}.")
    item = ((respuesta.get("item") or {}) if isinstance(respuesta.get("item"), dict) else {})
    artistas = ", ".join(a.get("name") or "" for a in item.get("artists") or [] if isinstance(a, dict))
    return {
        "reproduciendo": bool(respuesta.get("is_playing")),
        "cancion": str(item.get("name") or ""),
        "artistas": artistas,
        "album": str((item.get("album") or {}).get("name") or "") if isinstance(item.get("album"), dict) else "",
        "avance_s": respuesta.get("progress_ms") // 1000 if respuesta.get("progress_ms") else 0,
        "duracion_s": item.get("duration_ms", 0) // 1000,
        "dispositivo": str((respuesta.get("device") or {}).get("name") or "") if isinstance(respuesta.get("device"), dict) else "",
        "aleatorio": respuesta.get("shuffle_state"),
        "uri": str(item.get("uri") or ""),
        "portada": ((((item.get("album") or {}).get("images") or [{}])[0].get("url")) or "") if isinstance(item.get("album"), dict) else "",
    }


def _buscar(datos, consulta):
    consulta = str(consulta or "").strip()
    if not consulta or len(consulta) > 200:
        raise ErrorConector("Escribe una búsqueda de hasta 200 caracteres.")
    token = _token_actual(datos)
    respuesta, _ = _http_json(API + "/search?" + urllib.parse.urlencode(
        {"q": consulta, "type": "track", "limit": 5}), token=token)
    pistas = []
    for p in ((respuesta.get("tracks") or {}).get("items") or [])[:5]:
        if not isinstance(p, dict):
            continue
        pistas.append({
            "cancion": str(p.get("name") or ""),
            "artistas": ", ".join(a.get("name") or "" for a in p.get("artists") or [] if isinstance(a, dict)),
            "album": str((p.get("album") or {}).get("name") or "") if isinstance(p.get("album"), dict) else "",
            "uri": str(p.get("uri") or ""),
        })
    return pistas


def spotify_accion(datos, args):
    """Punto de entrada de la herramienta spotify_control y de la CLI."""
    accion = str((args or {}).get("accion") or "estado").strip().lower()
    if accion == "estado":
        est = estado(datos)
        estado_txt = "conectado" if est["conectado"] else "sin conectar"
        detalle = "" if est["conectado"] else (
            "Crea una app en developer.spotify.com/dashboard con Redirect URI " + est["redirect_uri"]
            + ", guarda el Client ID (acción 'cliente') y luego usa la acción 'conectar'.")
        return (f"Spotify: {estado_txt}."
                + (f" Sesión válida {est['vence_en_s']} s más." if est["sesion_valida"] else "")
                + (" " + detalle if detalle else ""))
    if accion == "cliente":
        cliente = guardar_cliente(datos, args.get("cliente_id") or args.get("id"))
        return f"Client ID de Spotify registrado ({len(cliente)} caracteres). Ahora usa la acción 'conectar'."
    if accion == "conectar":
        url = iniciar_conexion(datos)
        return ("Abre esta URL, autoriza y copia la URL completa a la que te devuelve Spotify "
                f"(empieza por {REDIRECCION_URI}); luego usa la acción 'canjear' con esa URL:\n{url}")
    if accion == "canjear":
        resultado = completar_conexion(datos, args.get("url") or args.get("respuesta") or "")
        return f"Spotify conectado ({resultado['vence_en_s']} s de sesión inicial). Prueba 'actual' o 'play'."
    if accion == "desconectar":
        desconectar(datos)
        return "Spotify desconectado; se borraron las sesiones guardadas."
    if accion == "actual":
        r = _reproduccion(datos)
        return (f"{'Reproduciendo' if r['reproduciendo'] else 'En pausa'}: {r['cancion']} — {r['artistas']} "
                f"[{r['album']}] ({r['avance_s']}/{r['duracion_s']} s) en {r['dispositivo']}.")
    if accion == "cola":
        token = _token_actual(datos)
        respuesta, _ = _http_json(API + "/me/player/queue?limit=10", token=token)
        pistas = [p for p in respuesta.get("queue") or [] if isinstance(p, dict)][:10]
        if not pistas:
            return "La cola está vacía."
        return "\n".join(f"- {p.get('name')}: " + ", ".join(a.get("name") or "" for a in p.get("artists") or [])
                         for p in pistas)
    if accion == "buscar":
        pistas = _buscar(datos, args.get("consulta") or "")
        if not pistas:
            return "Sin resultados."
        return "\n".join(f"- {p['cancion']} — {p['artistas']} [{p['album']}] ({p['uri']})" for p in pistas)
    if accion in {"play", "pausa", "siguiente", "anterior"}:
        metodo = "PUT"
        ruta = {"play": "/me/player/play", "pausa": "/me/player/pause",
                "siguiente": "/me/player/next", "anterior": "/me/player/previous"}[accion]
        cuerpo = None
        uri = str(args.get("uri") or "").strip()
        if accion == "play" and uri:
            if not uri.startswith("spotify:"):
                raise ErrorConector("El URI de la pista debe empezar por 'spotify:' (lo entrega la acción 'buscar').")
            cuerpo = {"uris": [uri]}
        try:
            _reproducir(datos, metodo, ruta, cuerpo)
        except ErrorConector as e:
            if "403" in str(e):
                raise ErrorConector("Spotify rechazó el control (HTTP 403): revisa que la app tenga el alcance "
                                    "user-modify-playback-state y que exista un dispositivo activo.") from None
            raise
        return {"play": "Reproducción iniciada." if not uri else "Reproducción iniciada con la pista indicada.",
                "pausa": "Reproducción en pausa.",
                "siguiente": "Pasó a la siguiente pista.",
                "anterior": "Volvió a la pista anterior."}[accion]
    if accion == "encolar":
        uri = str(args.get("uri") or "").strip()
        if not uri or not uri.startswith("spotify:"):
            raise ErrorConector("Para encolar necesitas el URI de una pista (lo entrega la acción 'buscar').")
        _reproducir(datos, "POST", "/me/player/queue?" + urllib.parse.urlencode({"uri": uri}))
        return "Pista agregada a la cola."
    raise ErrorConector(f"Acción de Spotify desconocida: {accion}.")


# --------------------------------------------------------------- especificación
# Fuente única de la herramienta: catálogo, política y etiquetas derivan de aquí (M1).
ESPEC = {
    "descripcion": (
        "Conector de Spotify: 'estado', 'actual', 'cola' y 'buscar' son lecturas; 'play' (con uri opcional de "
        "spotify:), 'pausa', 'siguiente', 'anterior' y 'encolar' controlan la reproducción y piden aprobación. "
        "Para conectar: 'cliente' registra el Client ID, 'conectar' devuelve la URL de autorización y "
        "'canjear' recibe la URL de retorno copiada del navegador. Si no está conectado, explica esos pasos "
        "en vez de reintentar."
    ),
    "esquema": {
        "type": "object",
        "properties": {
            "accion": {"type": "string", "enum": ["estado", "cliente", "conectar", "canjear", "desconectar",
                                                  "actual", "cola", "buscar", "play", "pausa", "siguiente",
                                                  "anterior", "encolar"]},
            "cliente_id": {"type": "string"},
            "url": {"type": "string"},
            "consulta": {"type": "string"},
            "uri": {"type": "string"},
        },
        "required": ["accion"],
    },
    "lecturas": frozenset({"estado", "actual", "cola", "buscar"}),
    "sin_internet": True,   # todo el conector queda bloqueado en modo Sin internet
    "titulos": {
        "play": "Kori quiere controlar la reproducción de Spotify",
        "pausa": "Kori quiere pausar la reproducción de Spotify",
        "siguiente": "Kori quiere pasar a la siguiente canción de Spotify",
        "anterior": "Kori quiere volver a la canción anterior de Spotify",
        "encolar": "Kori quiere encolar una canción en Spotify",
        "cliente": "Kori quiere registrar el Client ID de Spotify",
        "conectar": "Kori quiere iniciar la conexión con Spotify",
        "canjear": "Kori quiere completar la conexión con Spotify",
        "desconectar": "Kori quiere desconectar Spotify",
    },
    "verbos": {
        "play": "Reproducir",
        "pausa": "Pausar",
        "siguiente": "Siguiente",
        "anterior": "Anterior",
        "encolar": "Encolar",
        "cliente": "Guardar Client ID",
        "conectar": "Conectar",
        "canjear": "Completar conexión",
        "desconectar": "Desconectar",
    },
}
