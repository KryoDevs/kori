"""Persistencia local y acotada para conversaciones anteriores de Kori.

El chat activo sigue en chat.json por compatibilidad. Las conversaciones cerradas se
archivan en data/conversaciones/<id>.json; el índice solo guarda metadatos locales.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

MAX_CONVERSACIONES = 30
MAX_MENSAJES = 200
MAX_TITULO = 80
_RE_ID = re.compile(r"^[0-9a-f]{32}$")


def _ahora():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _id_valido(ident):
    return isinstance(ident, str) and bool(_RE_ID.fullmatch(ident))


def asegurar_ids_mensajes(mensajes):
    """Asigna IDs únicos a mensajes de usuario para editar turnos con seguridad."""
    cambio = False
    vistos = set()
    for mensaje in mensajes:
        if mensaje.get("role") != "user":
            continue
        ident = mensaje.get("id")
        if not isinstance(ident, str) or not _RE_ID.fullmatch(ident) or ident in vistos:
            ident = uuid.uuid4().hex
            while ident in vistos:
                ident = uuid.uuid4().hex
            mensaje["id"] = ident
            cambio = True
        vistos.add(ident)
    return cambio


def _limpiar_mensajes(valor):
    if not isinstance(valor, list):
        return []
    mensajes = [m for m in valor[-MAX_MENSAJES:] if isinstance(m, dict)]
    asegurar_ids_mensajes(mensajes)
    return mensajes


def _ruta_indice(datos):
    return Path(datos) / "conversaciones.json"


def _ruta_conversacion(datos, ident):
    if not _id_valido(ident):
        raise ValueError("El identificador de conversación no es válido.")
    return Path(datos) / "conversaciones" / f"{ident}.json"


def _guardar_atomico(ruta, contenido):
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=ruta.parent, prefix=ruta.name + ".", suffix=".tmp", delete=False
        ) as archivo:
            temporal = Path(archivo.name)
            archivo.write(contenido)
            archivo.flush()
            os.fsync(archivo.fileno())
        os.replace(temporal, ruta)
    finally:
        if temporal is not None:
            try:
                temporal.unlink()
            except OSError:
                pass


def _leer_indice(datos):
    try:
        valor = json.loads(_ruta_indice(datos).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        valor = {}
    if not isinstance(valor, dict):
        valor = {}
    items = []
    vistos = set()
    for item in valor.get("conversaciones", []) if isinstance(valor.get("conversaciones"), list) else []:
        if not isinstance(item, dict) or not _id_valido(item.get("id")) or item["id"] in vistos:
            continue
        titulo = " ".join(str(item.get("titulo") or "").split())[:MAX_TITULO]
        try:
            cantidad = int(item.get("cantidad") or 0)
        except (TypeError, ValueError, OverflowError):
            cantidad = 0
        items.append(
            {
                "id": item["id"],
                "titulo": titulo or "Conversación nueva",
                "creada": str(item.get("creada") or ""),
                "actualizada": str(item.get("actualizada") or ""),
                "cantidad": max(0, min(cantidad, MAX_MENSAJES)),
                "manual": bool(item.get("manual")),
            }
        )
        vistos.add(item["id"])
    activa = valor.get("activa") if _id_valido(valor.get("activa")) else ""
    return {"version": 1, "activa": activa, "conversaciones": items}


def _escribir_indice(datos, indice):
    payload = json.dumps(indice, ensure_ascii=False, indent=2).encode("utf-8")
    _guardar_atomico(_ruta_indice(datos), payload)


def _titulo_automatico(mensajes):
    primero = next((m for m in mensajes if m.get("role") == "user" and str(m.get("content") or "").strip()), None)
    if not primero:
        return "Conversación nueva"
    titulo = " ".join(str(primero.get("content") or "").split())
    return titulo if len(titulo) <= MAX_TITULO else titulo[: MAX_TITULO - 1].rstrip() + "…"


def _actualizar_indice(datos, ident, mensajes, titulo=None, manual=None):
    indice = _leer_indice(datos)
    actual = next((x for x in indice["conversaciones"] if x["id"] == ident), None)
    creado = actual["creada"] if actual and actual["creada"] else _ahora()
    mensajes = _limpiar_mensajes(mensajes)
    if actual:
        es_manual = actual["manual"] if manual is None else bool(manual)
        nombre = (
            (str(titulo).strip() if titulo is not None else actual["titulo"])
            if es_manual
            else _titulo_automatico(mensajes)
        )
    else:
        es_manual = bool(manual)
        nombre = str(titulo).strip() if titulo is not None else _titulo_automatico(mensajes)
    nombre = " ".join(nombre.split())[:MAX_TITULO] or _titulo_automatico(mensajes)
    registro = {
        "id": ident,
        "titulo": nombre,
        "creada": creado,
        "actualizada": _ahora(),
        "cantidad": len(mensajes),
        "manual": es_manual,
    }
    indice["conversaciones"] = [x for x in indice["conversaciones"] if x["id"] != ident]
    indice["conversaciones"].append(registro)
    indice["activa"] = ident
    _limitar(datos, indice, ident)
    _escribir_indice(datos, indice)
    return indice


def _limitar(datos, indice, mantener):
    indice["conversaciones"].sort(key=lambda x: (x.get("actualizada") or "", x.get("creada") or ""), reverse=True)
    while len(indice["conversaciones"]) > MAX_CONVERSACIONES:
        victima = next((x for x in reversed(indice["conversaciones"]) if x["id"] != mantener), None)
        if victima is None:
            break
        indice["conversaciones"].remove(victima)
        try:
            _ruta_conversacion(datos, victima["id"]).unlink()
        except FileNotFoundError:
            pass


def iniciar(datos, mensajes):
    """Migra el chat.json existente al índice sin perder su contenido."""
    mensajes = _limpiar_mensajes(mensajes)
    indice = _leer_indice(datos)
    ident = indice["activa"]
    if not ident:
        ident = uuid.uuid4().hex
        if not mensajes:
            # Guardar el ID de la pestaña aunque no haya mensajes; no aparece en el historial visible.
            _actualizar_indice(datos, ident, mensajes)
            return ident, mensajes
    elif not mensajes:
        archivo = _ruta_conversacion(datos, ident)
        try:
            valor = json.loads(archivo.read_text(encoding="utf-8"))
            mensajes = _limpiar_mensajes(valor)
        except (OSError, ValueError):
            pass
    _actualizar_indice(datos, ident, mensajes)
    return ident, mensajes


def guardar_activa(datos, ident, mensajes):
    if not _id_valido(ident):
        raise ValueError("El identificador de conversación no es válido.")
    return _actualizar_indice(datos, ident, mensajes)


def archivar(datos, ident, mensajes):
    """Guarda una copia recuperable antes de cambiar o iniciar conversación."""
    mensajes = _limpiar_mensajes(mensajes)
    if mensajes:
        payload = json.dumps(mensajes, ensure_ascii=False, indent=2).encode("utf-8")
        _guardar_atomico(_ruta_conversacion(datos, ident), payload)
    else:
        try:
            _ruta_conversacion(datos, ident).unlink()
        except FileNotFoundError:
            pass
    return _actualizar_indice(datos, ident, mensajes)


def listar(datos, activa=None):
    indice = _leer_indice(datos)
    if activa is None:
        activa = indice["activa"]
    items = [dict(x, activa=x["id"] == activa) for x in indice["conversaciones"] if x["cantidad"] > 0]
    items.sort(key=lambda x: (x["id"] == activa, x.get("actualizada") or "", x.get("creada") or ""), reverse=True)
    return items


def ids_conversaciones(datos):
    """IDs del índice, incluidos chats vacíos que pueden conservar un borrador de pestaña."""
    return [item["id"] for item in _leer_indice(datos)["conversaciones"]]


def contiene(datos, ident):
    """Indica si el ID existe en el índice, incluso si todavía está vacío."""
    if not _id_valido(ident):
        return False
    return ident in ids_conversaciones(datos)


def cargar(datos, ident):
    if not _id_valido(ident):
        raise ValueError("El identificador de conversación no es válido.")
    item = next((x for x in _leer_indice(datos)["conversaciones"] if x["id"] == ident), None)
    if not item:
        raise ValueError("No existe esa conversación.")
    if item["cantidad"] <= 0:
        return []
    try:
        ruta = _ruta_conversacion(datos, ident)
        valor = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise ValueError("No se pudo leer el registro local de esa conversación.") from e
    mensajes = _limpiar_mensajes(valor)
    if not mensajes:
        raise ValueError("El registro de esa conversación está vacío o dañado.")
    if asegurar_ids_mensajes(mensajes):
        _guardar_atomico(ruta, json.dumps(mensajes, ensure_ascii=False, indent=2).encode("utf-8"))
    return mensajes


def renombrar(datos, ident, titulo):
    titulo = " ".join(str(titulo or "").split())
    if not titulo or len(titulo) > MAX_TITULO or any(ord(c) < 32 for c in titulo):
        raise ValueError(f"El nombre debe tener entre 1 y {MAX_TITULO} caracteres.")
    indice = _leer_indice(datos)
    item = next((x for x in indice["conversaciones"] if x["id"] == ident), None)
    if not item or item["cantidad"] <= 0:
        raise ValueError("No existe esa conversación.")
    item["titulo"] = titulo
    item["manual"] = True
    item["actualizada"] = _ahora()
    indice["conversaciones"].sort(key=lambda x: (x.get("actualizada") or "", x.get("creada") or ""), reverse=True)
    _escribir_indice(datos, indice)
    return item


def eliminar(datos, ident, activa=None):
    if not _id_valido(ident):
        raise ValueError("El identificador de conversación no es válido.")
    indice = _leer_indice(datos)
    if activa is None:
        activa = indice["activa"]
    if ident == activa:
        raise ValueError("Primero abre otra conversación o crea una nueva antes de eliminar la activa.")
    antes = len(indice["conversaciones"])
    indice["conversaciones"] = [x for x in indice["conversaciones"] if x["id"] != ident]
    if len(indice["conversaciones"]) == antes:
        raise ValueError("No existe esa conversación.")
    try:
        _ruta_conversacion(datos, ident).unlink()
    except FileNotFoundError:
        pass
    _escribir_indice(datos, indice)
    return True
