"""Capa única de datos JSON locales: lectura tolerante y escritura atómica con fsync.

Reemplaza las copias _leer/_guardar que vivían repetidas en varios módulos.
La escritura pasa por seguridad.atomico (archivo temporal + fsync + os.replace),
con reintentos acotados ante bloqueos momentáneos del archivo en Windows.
Corrupto → defecto: la lectura nunca revienta por un JSON dañado; quien llama
decide el valor de respaldo y, si el dato es crítico, valida más arriba.
No importa a kori: los módulos de dominio dependen solo de este módulo y de
seguridad.
"""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path

import seguridad

_lock = threading.RLock()
INTENTOS = 5
PAUSA_S = 0.05


def leer_json(ruta, defecto):
    """Devuelve el JSON del archivo o `defecto` si falta o está corrupto."""
    try:
        return json.loads(Path(ruta).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return defecto


def guardar_json(ruta, valor):
    """Escribe JSON de forma atómica y sincronizada a disco; reintenta ante bloqueos."""
    ruta = Path(ruta)
    crudo = json.dumps(valor, ensure_ascii=False, indent=2).encode("utf-8")
    with _lock:
        ultimo = None
        for intento in range(INTENTOS):
            try:
                seguridad.atomico(ruta, crudo)
                return ruta
            except PermissionError as e:   # Windows: el archivo estaba abierto
                ultimo = e
                time.sleep(PAUSA_S * (intento + 1))
        raise ultimo
