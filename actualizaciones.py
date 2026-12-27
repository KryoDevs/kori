#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Comprobación opcional de nuevas versiones contra GitHub Releases.

Es un aviso informativo, no un actualizador: nunca descarga ni instala nada.
Consulta api.github.com una vez por TTL en un hilo aparte para no bloquear
/api/estado; falla en silencio (devuelve disponible=None) sin red ni si
la persona desactivó la opción con verificar_actualizacion=false.
"""
from __future__ import annotations

import json
import os
import threading
import time
import urllib.request

from version import VERSION

REPO = "KryoDevs/kori"
TTL_S = 6 * 3600
_TIMEOUT = 2.5

_lock = threading.Lock()
_cache = {"ts": 0.0, "en_curso": False,
          "dato": {"disponible": None, "actual": VERSION, "ultima": "", "url": ""}}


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


def _consultar():
    req = urllib.request.Request(
        f"https://api.github.com/repos/{REPO}/releases/latest",
        headers={"User-Agent": "Kori-Actualizaciones/1.0", "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(req, timeout=_TIMEOUT) as resp:
            dato = json.loads(resp.read(20_000).decode("utf-8"))
    except Exception:
        return {"disponible": None, "actual": VERSION, "ultima": "", "url": ""}
    etiqueta = str(dato.get("tag_name") or "").strip()
    url = str(dato.get("html_url") or "")
    mayor = _comparar(VERSION, etiqueta)
    return {"disponible": mayor, "actual": VERSION, "ultima": etiqueta, "url": url}


def _hilo_actualizar():
    dato = _consultar()
    with _lock:
        _cache["ts"] = time.time()
        _cache["en_curso"] = False
        _cache["dato"] = dato


def estado(forzar=False):
    """Estado cacheado, sin bloquear el hilo que consulta; forzar consulta sincrónica."""
    if os.environ.get("KORI_SIN_ACTUALIZACIONES") == "1":
        return {"disponible": None, "actual": VERSION, "ultima": "", "url": ""}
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
