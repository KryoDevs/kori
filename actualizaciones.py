#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Comprobación y actualización de versiones contra GitHub Releases.

La consulta de versiones es informativa y automática (una vez por TTL en un
hilo aparte). La actualización en cambio nunca es automática: solo cuando la
persona la pide desde Ajustes se descarga el paquete oficial de la versión
desde codeload.github.com, se verifica (ZIP, tamaño, rutas seguras, presencia
de kori.py) y queda lista para aplicar. Aplicarla cierra Kori, reemplaza el
código conservando un respaldo de lo reemplazado y vuelve a abrirlo; los datos
en data/ y las credenciales no se tocan. La consulta falla en silencio
(devuelve disponible=None) sin red o si la persona la desactivó con
verificar_actualizacion=false; KORI_SIN_ACTUALIZACIONES=1 apaga ambas cosas.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

from version import VERSION

REPO = "KryoDevs/kori"
TTL_S = 6 * 3600
_TIMEOUT = 2.5

_lock = threading.Lock()
_cache = {"ts": 0.0, "en_curso": False,
          "dato": {"disponible": None, "actual": VERSION, "ultima": "", "url": "", "instalador": ""}}


def _es_congelado():
    """True si corre como ejecutable compilado (Kori.exe) y no como código."""
    return bool(getattr(sys, "frozen", False))


def _es_windows():
    return os.name == "nt"


def _parsear(version):
    try:
        return tuple(int(p) for p in str(version).lstrip("vV ").split("."))
    except (ValueError, AttributeError):
        return None


def _comparar(a, b):
    pa, pb = _parsear(a), _parsear(b)
    if pa is None or pb is None:
        return None
    largo = max(len(pa), len(pb))
    pa += (0,) * (largo - len(pa))
    pb += (0,) * (largo - len(pb))
    if pb > pa:
        return True
    if pb < pa:
        return False
    return None


def _elegir_instalador(activos):
    """Elige el instalador .exe publicado como asset de la release, si lo hay."""
    for activo in activos:
        nombre = str(activo.get("name") or "")
        bajo = nombre.lower()
        if bajo.startswith("kori") and bajo.endswith(".exe"):
            return {"nombre": nombre,
                    "url": str(activo.get("browser_download_url") or ""),
                    "tamano": int(activo.get("size") or 0),
                    "digest": str(activo.get("digest") or "")}
    return ""


def _consultar():
    req = urllib.request.Request(
        f"https://api.github.com/repos/{REPO}/releases/latest",
        headers={"User-Agent": "Kori-Actualizaciones/1.0", "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(req, timeout=_TIMEOUT) as resp:
            dato = json.loads(resp.read(20_000).decode("utf-8"))
    except Exception:
        return {"disponible": None, "actual": VERSION, "ultima": "", "url": "", "instalador": ""}
    etiqueta = str(dato.get("tag_name") or "").strip()
    url = str(dato.get("html_url") or "")
    mayor = _comparar(VERSION, etiqueta)
    return {"disponible": mayor, "actual": VERSION, "ultima": etiqueta, "url": url,
            "instalador": _elegir_instalador(dato.get("assets") or [])}


def _hilo_actualizar():
    dato = _consultar()
    with _lock:
        _cache["ts"] = time.time()
        _cache["en_curso"] = False
        _cache["dato"] = dato


def estado(forzar=False):
    """Estado cacheado, sin bloquear el hilo que consulta; forzar consulta sincrónica."""
    if os.environ.get("KORI_SIN_ACTUALIZACIONES") == "1":
        return {"disponible": None, "actual": VERSION, "ultima": "", "url": "", "instalador": ""}
    if forzar:
        dato = _consultar()
        with _lock:
            _cache["ts"] = time.time()
            _cache["dato"] = dato
            return dict(dato)
    ahora = time.time()
    with _lock:
        vencido = ahora - _cache["ts"] > TTL_S
        if vencido and not _cache["en_curso"]:
            _cache["en_curso"] = True
            threading.Thread(target=_hilo_actualizar, daemon=True, name="kori-actualizaciones").start()
        return dict(_cache["dato"])


# --------------------------------------------------------------- actualizador

class ErrorActualizacion(ValueError):
    """Error legible para el usuario desde el actualizador."""


ETIQUETA_RE = re.compile(r"^v?\d+(?:\.\d+){0,3}$")
MAX_ZIP_BYTES = 200 * 1024 * 1024
MAX_DESEMPAQUETADO = 500 * 1024 * 1024
MAX_ARCHIVOS = 20_000
CARPETAS_EXCLUIDAS = {"data", ".git", ".hg", ".svn", "node_modules", "__pycache__",
                      ".venv", "venv", ".arena", ".cache", ".mypy_cache",
                      ".pytest_cache", ".ruff_cache", ".tox"}
NOMBRE_DIR = "actualizaciones"

_desc = {"estado": "inactivo", "fase": "", "version": "", "bytes": 0, "total": 0,
         "error": "", "listo": False, "ts": 0.0}
_desc_lock = threading.Lock()


def _raiz_app():
    return Path(__file__).resolve().parent


def _dir_descargas(ruta_datos):
    return Path(ruta_datos) / NOMBRE_DIR


def _leer_registro(ruta_datos):
    try:
        return json.loads((_dir_descargas(ruta_datos) / "registro.json").read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def _guardar_registro(ruta_datos, registro):
    carpeta = _dir_descargas(ruta_datos)
    carpeta.mkdir(parents=True, exist_ok=True)
    temporal = carpeta / "registro.json.part"
    temporal.write_text(json.dumps(registro, ensure_ascii=False, indent=2), "utf-8")
    os.replace(temporal, carpeta / "registro.json")


def _fijar_desc(**campos):
    with _desc_lock:
        campos["ts"] = time.time()
        _desc.update(campos)
        return dict(_desc)


def descarga_estado():
    with _desc_lock:
        return dict(_desc)


def descarga_listada(ruta_datos):
    """Descarga según el registro en disco (sobrevive a un reinicio y a la aplicación)."""
    registro = _leer_registro(ruta_datos)
    if registro.get("estado") not in ("lista", "aplicando", "aplicada") or not registro.get("a"):
        return {}
    if registro.get("tipo") == "instalador":
        instalador = _dir_descargas(ruta_datos) / str(registro.get("archivo") or "")
        if not instalador.is_file():
            return {}
        return {k: registro[k] for k in ("de", "a", "bytes", "cuando", "estado", "tipo", "archivo") if k in registro}
    etapa = _dir_descargas(ruta_datos) / f"version-{str(registro['a']).lstrip('vV ')}"
    if _raiz_paquete(etapa) is None:
        return {}
    return {k: registro[k] for k in ("de", "a", "bytes", "cuando", "estado") if k in registro}


def _url_zip(etiqueta):
    etiqueta = str(etiqueta or "").strip()
    if not ETIQUETA_RE.match(etiqueta):
        raise ErrorActualizacion(f"Versión no reconocida ({etiqueta!r}); se esperaba una etiqueta como v1.0.6.")
    numero = etiqueta.lstrip("vV ")
    return f"https://codeload.github.com/{REPO}/zip/refs/tags/v{numero}"


def _flujo_url(url, tamano=65536):
    req = urllib.request.Request(url, headers={"User-Agent": "Kori-Actualizaciones/1.0"})
    with urllib.request.urlopen(req, timeout=30) as respuesta:  # noqa: S310 - URL propia de GitHub
        cabecera = respuesta.headers.get("Content-Length") or ""
        if cabecera.isdigit():
            _fijar_desc(total=int(cabecera))
        while True:
            bloque = respuesta.read(tamano)
            if not bloque:
                break
            with _desc_lock:
                _desc["bytes"] += len(bloque)
            yield bloque


def _extraer_zip_seguro(ruta_zip, destino):
    destino = Path(destino)
    try:
        paquete = zipfile.ZipFile(ruta_zip)
    except zipfile.BadZipFile as e:
        raise ErrorActualizacion(f"El paquete descargado no es un ZIP válido ({e}).") from e
    with paquete:
        lista = paquete.infolist()
        if len(lista) > MAX_ARCHIVOS:
            raise ErrorActualizacion("El paquete tiene demasiados archivos; por seguridad no se desempaqueta.")
        if sum(i.file_size for i in lista) > MAX_DESEMPAQUETADO:
            raise ErrorActualizacion("El paquete es demasiado grande; por seguridad no se desempaqueta.")
        raiz = destino.resolve()
        destino.mkdir(parents=True, exist_ok=True)
        for info in lista:
            nombre = info.filename
            if info.is_dir():
                continue
            partes = PurePosixPath(nombre.replace("\\", "/")).parts
            if (not partes or nombre.startswith(("/", "\\")) or ".." in partes
                    or re.match(r"^[A-Za-z]:", nombre) or partes[0] == "/"):
                raise ErrorActualizacion(f"El paquete contiene una ruta no segura ({nombre}); no se desempaqueta.")
            final = (destino / "/".join(partes)).resolve()
            if raiz not in final.parents:
                raise ErrorActualizacion(f"El paquete intenta escribir fuera de la carpeta ({nombre}); bloqueado.")
            paquete.extract(info, destino)


def _raiz_paquete(etapa):
    etapa = Path(etapa)
    if (etapa / "kori.py").is_file():
        return etapa
    for hijo in etapa.iterdir():
        if hijo.is_dir() and (hijo / "kori.py").is_file():
            return hijo
    return None


def descargar(ruta_datos, version="", consultador=None, descargador=None, instalador=None):
    """Descarga sincrónica: el instalador oficial si corre como Kori.exe, el código si no."""
    if os.environ.get("KORI_SIN_ACTUALIZACIONES") == "1":
        raise ErrorActualizacion("El actualizador está apagado con KORI_SIN_ACTUALIZACIONES=1.")
    _fijar_desc(estado="en_curso", fase="consultando", version=str(version or ""),
                bytes=0, total=0, error="", listo=False)
    consultador = consultador or _consultar
    descargador = descargador or _flujo_url
    carpeta = _dir_descargas(ruta_datos)
    parte = carpeta / "paquete.zip.part"
    etapa = ""
    try:
        info = consultador()
        etiqueta = str(version or info.get("ultima") or "").strip()
        if not etiqueta:
            raise ErrorActualizacion("No hay ninguna versión publicada en GitHub Releases todavía; "
                                     "publica una etiqueta vX.Y.Z y vuelve a intentar.")
        quiere_instalador = (_es_congelado() if instalador is None else bool(instalador))
        if quiere_instalador:
            _fijar_desc(fase="descargando", version=etiqueta)
            return _descargar_instalador(ruta_datos, etiqueta, info, descargador)
        url = _url_zip(etiqueta)
        _fijar_desc(fase="descargando", version=etiqueta)
        etapa = carpeta / f"version-{etiqueta.lstrip('vV ')}"
        sha = hashlib.sha256()
        total = 0
        carpeta.mkdir(parents=True, exist_ok=True)
        with parte.open("wb") as destino:
            for bloque in descargador(url):
                total += len(bloque)
                if total > MAX_ZIP_BYTES:
                    raise ErrorActualizacion("El paquete supera el límite de descarga; no se toca nada.")
                destino.write(bloque)
                sha.update(bloque)
        if total < 100:
            raise ErrorActualizacion("La descarga llegó vacía o ilegible; no se toca nada.")
        _fijar_desc(fase="verificando", bytes=total)
        try:
            _extraer_zip_seguro(parte, etapa)
            if _raiz_paquete(etapa) is None:
                raise ErrorActualizacion("El paquete descargado no contiene kori.py; no se toca nada.")
        except Exception:
            shutil.rmtree(etapa, ignore_errors=True)
            raise
    except ErrorActualizacion as e:
        _fijar_desc(estado="error", fase="", error=str(e), listo=False)
        raise
    except Exception as e:  # red cortada, disco lleno: queda visible en el estado
        _fijar_desc(estado="error", fase="", error=f"Fallo inesperado durante la descarga: {e}", listo=False)
        raise ErrorActualizacion(f"Fallo inesperado durante la descarga: {e}") from e
    finally:
        parte.unlink(missing_ok=True)
    registro = {"de": VERSION, "a": etiqueta, "sha256": sha.hexdigest(), "bytes": total,
                "cuando": time.strftime("%Y-%m-%dT%H:%M:%S"), "estado": "lista"}
    _guardar_registro(ruta_datos, registro)
    _fijar_desc(estado="lista", fase="verificada", version=etiqueta, bytes=total, total=total,
                error="", listo=True)
    return dict(registro)


def _descargar_instalador(ruta_datos, etiqueta, info, descargador):
    """Descarga el instalador .exe de la release, verificado contra lo publicado."""
    activo = info.get("instalador") or {}
    if not activo.get("url"):
        raise ErrorActualizacion(
            f"La versión {etiqueta} no trae instalador publicado en Releases. Bájalo desde la página "
            "de releases (enlace arriba), o usa la versión de código (iniciar_kori.bat), que sí se "
            "actualiza sola.")
    url = str(activo["url"])
    partes = urllib.parse.urlsplit(url)
    if partes.scheme != "https" or partes.netloc != "github.com" or "/releases/download/" not in partes.path:
        raise ErrorActualizacion("La URL del instalador no es una descarga oficial de GitHub Releases; bloqueada.")
    nombre = Path(partes.path).name or "Kori-Setup.exe"
    carpeta = _dir_descargas(ruta_datos)
    carpeta.mkdir(parents=True, exist_ok=True)
    final = carpeta / f"instalador-{etiqueta.lstrip('vV ')}-{nombre}"
    temporal = final.with_suffix(final.suffix + ".part")
    sha = hashlib.sha256()
    total = 0
    try:
        with temporal.open("wb") as destino:
            for bloque in descargador(url):
                total += len(bloque)
                if total > MAX_ZIP_BYTES:
                    raise ErrorActualizacion("El instalador supera el límite de descarga; no se ejecuta nada.")
                destino.write(bloque)
                sha.update(bloque)
        digest = str(activo.get("digest") or "")
        if digest.startswith("sha256:"):
            if sha.hexdigest() != digest.split(":", 1)[1]:
                raise ErrorActualizacion("El SHA-256 del instalador no coincide con el publicado por GitHub; no se ejecuta nada.")
        elif activo.get("tamano") and total != int(activo["tamano"]):
            raise ErrorActualizacion("El tamaño del instalador no coincide con el publicado; no se ejecuta nada.")
        os.replace(temporal, final)
    finally:
        temporal.unlink(missing_ok=True)
    registro = {"tipo": "instalador", "de": VERSION, "a": etiqueta, "asset": nombre,
                "archivo": final.name, "sha256": sha.hexdigest(), "bytes": total,
                "cuando": time.strftime("%Y-%m-%dT%H:%M:%S"), "estado": "lista"}
    _guardar_registro(ruta_datos, registro)
    _fijar_desc(estado="lista", fase="verificada", version=etiqueta, bytes=total, total=total,
                error="", listo=True)
    return dict(registro)


_ESPERAR_INSTALADOR_PS1 = (
    "param([int]$Proceso, [string]$Instalador)\n"
    "for ($i = 0; $i -lt 900; $i++) {\n"
    "  if (-not (Get-Process -Id $Proceso -ErrorAction SilentlyContinue)) { break }\n"
    "  Start-Sleep -Seconds 1\n"
    "}\n"
    "Start-Sleep -Seconds 2\n"
    "Start-Process -FilePath $Instalador\n"
)


def _aplicar_instalador(ruta_datos, registro, pid=0):
    if not _es_windows():
        raise ErrorActualizacion("El instalador es un programa de Windows: ejecútalo a mano desde data/actualizaciones.")
    carpeta = _dir_descargas(ruta_datos)
    instalador = carpeta / str(registro.get("archivo") or "")
    if not instalador.is_file():
        raise ErrorActualizacion("El instalador descargado ya no está; vuelve a «Actualizar» en Ajustes.")
    espera = carpeta / "esperar-instalador.ps1"
    espera.write_text(_ESPERAR_INSTALADOR_PS1, encoding="utf-8-sig")  # BOM: PowerShell 5.1 lo requiere
    comando = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
               "-File", str(espera), str(int(pid or 0)), str(instalador)]
    subprocess.Popen(comando, cwd=str(carpeta), stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, **_banderas_desacoplado())
    registro["estado"] = "aplicada"
    registro["aplicada_cuando"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    _guardar_registro(ruta_datos, registro)
    _fijar_desc(estado="inactivo", fase="", version=registro["a"], listo=False)
    return {"iniciado": True, "tipo": "instalador", "version": registro["a"],
            "mensaje": f"Kori se cerrará y se abrirá el instalador oficial de {registro['a']}; "
                       "termina el asistente y Kori quedará actualizada. Tus datos y credenciales no se tocan."}


def descargar_en_hilo(ruta_datos, version=""):
    if os.environ.get("KORI_SIN_ACTUALIZACIONES") == "1":
        raise ErrorActualizacion("El actualizador está apagado con KORI_SIN_ACTUALIZACIONES=1.")
    with _desc_lock:
        if _desc["estado"] == "en_curso":
            return dict(_desc)   # ya hay una descarga en marcha: no lanzar otra
        _desc.update(estado="en_curso", fase="consultando", version=str(version or ""),
                     bytes=0, total=0, error="", listo=False, ts=time.time())
    threading.Thread(target=_descarga_hilo, args=(ruta_datos, version),
                     daemon=True, name="kori-descarga-actualizacion").start()
    return descarga_estado()


def _descarga_hilo(ruta_datos, version):
    try:
        descargar(ruta_datos, version)
    except Exception as e:  # el estado ya quedó en "error"; por si acaso:
        _fijar_desc(estado="error", fase="", error=str(e), listo=False)


def _banderas_desacoplado():
    if os.name == "nt":
        return {"creationflags": (getattr(subprocess, "DETACHED_PROCESS", 0)
                                  | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
                                  | getattr(subprocess, "CREATE_NO_WINDOW", 0))}
    return {"start_new_session": True}


def aplicar(ruta_datos, pid=0):
    """Prepara el proceso desacoplado que espera el cierre, copia y relanza."""
    if os.environ.get("KORI_SIN_ACTUALIZACIONES") == "1":
        raise ErrorActualizacion("El actualizador está apagado con KORI_SIN_ACTUALIZACIONES=1.")
    registro = _leer_registro(ruta_datos)
    if registro.get("estado") not in ("lista", "aplicando") or not registro.get("a"):
        raise ErrorActualizacion("No hay ninguna descarga verificada para aplicar; primero «Actualizar» en Ajustes.")
    if registro.get("tipo") == "instalador":
        return _aplicar_instalador(ruta_datos, registro, pid)
    if _comparar(VERSION, registro["a"]) is False:
        raise ErrorActualizacion(f"La descarga ({registro['a']}) no es más nueva que tu versión ({VERSION}); "
                                 "borra la carpeta data/actualizaciones si quieres reinstalarla.")
    app = _raiz_app()
    if not (app / "kori.py").is_file():
        raise ErrorActualizacion("Esta instalación no es una carpeta de código de Kori (falta kori.py); "
                                 "usa el instalador o el paquete de la release para actualizar.")
    etapa = _dir_descargas(ruta_datos) / f"version-{str(registro['a']).lstrip('vV ')}"
    if _raiz_paquete(etapa) is None:
        raise ErrorActualizacion("La carpeta de la descarga ya no está; vuelve a «Actualizar» en Ajustes.")
    registro["estado"] = "aplicando"
    _guardar_registro(ruta_datos, registro)
    comando = [sys.executable, str(Path(__file__).resolve()), "aplicar", str(etapa), str(app)]
    if pid:
        comando += ["--pid", str(pid)]
    subprocess.Popen(comando, cwd=str(app), stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, **_banderas_desacoplado())
    _fijar_desc(estado="aplicando", fase="reiniciando", version=registro["a"], listo=False)
    return {"iniciado": True, "version": registro["a"],
            "mensaje": "Kori se cerrará en unos segundos, aplicará la versión y volverá a abrirse; "
                       "guarda lo que tengas a mano."}


def copiar_paquete(paquete, app):
    """Copia el código nuevo sobre la instalación: lo reemplazado pasa al respaldo."""
    paquete, app = Path(paquete), Path(app).resolve()
    origen = _raiz_paquete(paquete)
    if origen is None:
        raise ErrorActualizacion("El paquete a aplicar no contiene kori.py.")
    respaldo = app / "data" / NOMBRE_DIR / "respaldo"
    reemplazados, nuevos = [], []
    for ruta in sorted(origen.rglob("*")):
        if not ruta.is_file():
            continue
        rel = ruta.relative_to(origen)
        if any(parte in CARPETAS_EXCLUIDAS for parte in rel.parts):
            continue
        destino = app / rel
        destino.parent.mkdir(parents=True, exist_ok=True)
        if destino.exists():
            previo = respaldo / rel
            previo.parent.mkdir(parents=True, exist_ok=True)
            if previo.exists():
                previo.unlink()
            shutil.move(str(destino), str(previo))
            reemplazados.append(str(rel))
        shutil.copy2(ruta, destino)
        nuevos.append(str(rel))
    return {"reemplazados": reemplazados, "nuevos": nuevos, "respaldo": str(respaldo)}


def deshacer_respaldo(app):
    """Restaura los archivos que la última aplicación reemplazó (los nuevos quedan)."""
    app = Path(app).resolve()
    respaldo = app / "data" / NOMBRE_DIR / "respaldo"
    if not respaldo.is_dir():
        raise ErrorActualizacion("No hay respaldo para deshacer.")
    restaurados = 0
    for ruta in sorted(respaldo.rglob("*")):
        if not ruta.is_file():
            continue
        rel = ruta.relative_to(respaldo)
        if any(parte in CARPETAS_EXCLUIDAS for parte in rel.parts):
            continue
        destino = app / rel
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ruta, destino)
        restaurados += 1
    return {"restaurados": restaurados}


def _pid_vivo(pid):
    if pid <= 0:
        return False
    if os.name == "nt":
        try:
            hecho = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"],
                                   capture_output=True, text=True, timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            return False
        return bool(re.search(rf"\s{pid}\s", hecho.stdout or ""))
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _esperar_salida(pid, segundos=900):
    vencido = time.time() + segundos
    while _pid_vivo(pid):
        if time.time() > vencido:
            raise ErrorActualizacion("Kori no se cerró a tiempo; no se tocó nada. "
                                     "Cierra Kori y ejecuta: python actualizaciones.py aplicar <paquete> <carpeta>")
        time.sleep(1.0)
    time.sleep(1.0)   # margen para que el proceso libere sus archivos


def _relanzar(app):
    if os.name == "nt":
        bat = app / "iniciar_kori.bat"
        if bat.is_file():
            os.startfile(str(bat))  # noqa: S606 - ruta local verificada
            return
    subprocess.Popen([sys.executable, str(app / "kori.py")], cwd=str(app),
                     **_banderas_desacoplado())


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Aplicar o deshacer una actualización de Kori (uso interno).")
    subcomandos = parser.add_subparsers(dest="comando", required=True)
    aplicar_p = subcomandos.add_parser("aplicar", help="espera el cierre de Kori, copia el paquete y lo relanza")
    aplicar_p.add_argument("paquete")
    aplicar_p.add_argument("app")
    aplicar_p.add_argument("--pid", type=int, default=0)
    aplicar_p.add_argument("--esperar", type=int, default=900)
    deshacer_p = subcomandos.add_parser("deshacer", help="restaura los archivos del respaldo")
    deshacer_p.add_argument("app")
    argumentos = parser.parse_args()
    try:
        if argumentos.comando == "aplicar":
            _esperar_salida(argumentos.pid, argumentos.esperar)
            resultado = copiar_paquete(argumentos.paquete, argumentos.app)
            try:
                registro = json.loads((Path(argumentos.app) / "data" / NOMBRE_DIR / "registro.json").read_text("utf-8"))
                registro["estado"] = "aplicada"
                registro["aplicada_cuando"] = time.strftime("%Y-%m-%dT%H:%M:%S")
                _guardar_registro(Path(argumentos.app) / "data", registro)
            except (OSError, ValueError):
                pass
            _relanzar(Path(argumentos.app).resolve())
            print(json.dumps(resultado, ensure_ascii=False))
        else:
            print(json.dumps(deshacer_respaldo(argumentos.app), ensure_ascii=False))
    except ErrorActualizacion as e:
        print(f"[Kori] No se pudo completar: {e}", file=sys.stderr)
        raise SystemExit(1)
