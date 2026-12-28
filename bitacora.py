"""Bitácora local de eventos con cadena SHA-256 verificable.

No pretende ser un registro resistente a un administrador del PC: una persona con acceso
al archivo puede reescribirlo todo. Sí detecta ediciones, borrados o reordenamientos
accidentales/aislados y evita guardar claves o textos completos por defecto.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path

_LOCK = threading.RLock()
_REDACTAR = {"api_key", "clave", "password", "secret", "token", "authorization", "contenido", "texto",
             "texto_original", "texto_nuevo", "consulta", "prompt", "comando", "command", "evidencias", "brief"}
# Rotación del archivo activo: al superar este tamaño, el historial pasa a un
# archivo con fecha (verificable por sí solo) y la cadena continúa desde cero;
# la primera entrada nueva documenta el empalme (hash final de la cadena rotada).
# Evita que verificar(), que lee el archivo completo en cada registro, encarezca
# cada escritura con el paso del tiempo. Los archivos rotados se conservan todos.
_LIMITE_BYTES = 5 * 1024 * 1024


def _huella(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8", errors="replace")).hexdigest()


def _seguro(valor, clave=""):
    if isinstance(valor, dict):
        return {str(k): _seguro(v, str(k).lower()) for k, v in valor.items()}
    if isinstance(valor, (list, tuple)):
        return [_seguro(x) for x in valor[:100]]
    if isinstance(valor, str):
        if clave in _REDACTAR:
            return {"redactado": True, "caracteres": len(valor), "sha256": _huella(valor)}
        return valor[:500] + ("…" if len(valor) > 500 else "")
    if valor is None or isinstance(valor, (bool, int, float)):
        return valor
    return str(valor)[:500]


def _canonica(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def verificar(ruta):
    """Verifica la cadena completa. Devuelve estado y cantidad de registros válidos."""
    archivo = Path(ruta)
    if not archivo.exists():
        return {"valida": True, "eventos": 0, "ultimo_hash": "", "error": ""}
    previo = ""
    cantidad = 0
    try:
        with archivo.open("r", encoding="utf-8") as fh:
            for numero, linea in enumerate(fh, 1):
                if not linea.strip():
                    continue
                entrada = json.loads(linea)
                if not isinstance(entrada, dict):
                    raise ValueError(f"línea {numero}: registro no es un objeto")
                recibido = entrada.pop("hash", None)
                if entrada.get("previo") != previo:
                    raise ValueError(f"línea {numero}: enlace previo incorrecto")
                calculado = _huella(_canonica(entrada))
                if not isinstance(recibido, str) or not hmac.compare_digest(recibido, calculado):
                    raise ValueError(f"línea {numero}: huella no coincide")
                if entrada.get("secuencia") != cantidad + 1:
                    raise ValueError(f"línea {numero}: secuencia incorrecta")
                previo = recibido
                cantidad += 1
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        return {"valida": False, "eventos": cantidad, "ultimo_hash": previo, "error": str(exc)}
    return {"valida": True, "eventos": cantidad, "ultimo_hash": previo, "error": ""}


def registrar(ruta, accion, detalles=None):
    """Añade y sincroniza un evento; falla cerrado si la cadena existente está dañada."""
    archivo = Path(ruta)
    with _LOCK:
        estado = verificar(archivo)
        if not estado["valida"]:
            raise OSError("La bitácora no supera la verificación; no se registra ni ejecuta la acción.")
        rotacion = None
        if (archivo.exists() and archivo.stat().st_size >= _LIMITE_BYTES
                and estado["eventos"] > 0):
            destino = archivo.with_name(
                f"{archivo.stem}-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}{archivo.suffix}")
            os.replace(archivo, destino)
            rotacion = {"archivo": destino.name, "eventos": estado["eventos"],
                        "ultimo_hash_anterior": estado["ultimo_hash"]}
            estado = {"valida": True, "eventos": 0, "ultimo_hash": "", "error": ""}
        entrada = {
            "secuencia": estado["eventos"] + 1,
            "utc": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            "accion": str(accion)[:80],
            "detalles": _seguro(detalles or {}),
            "previo": estado["ultimo_hash"],
        }
        if rotacion:
            entrada["rotacion"] = rotacion
        huella = _huella(_canonica(entrada))
        linea = _canonica({**entrada, "hash": huella}) + "\n"
        archivo.parent.mkdir(parents=True, exist_ok=True)
        with archivo.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(linea)
            fh.flush()
            os.fsync(fh.fileno())
        return {**entrada, "hash": huella}


def limpiar(valor):
    """Devuelve una representación segura para mostrar sin guardar textos completos sensibles."""
    return _seguro(valor)


def recientes(ruta, limite=100):
    archivo = Path(ruta)
    if not archivo.exists():
        return []
    with archivo.open("r", encoding="utf-8") as fh:
        lineas = fh.readlines()[-max(1, min(int(limite), 500)):]
    salida = []
    for linea in lineas:
        try:
            salida.append(json.loads(linea))
        except json.JSONDecodeError:
            continue
    return salida
