# -*- coding: utf-8 -*-
"""Autocuidado de Kori: detecta y repara problemas comunes SIN intervención.

Se ejecuta al arrancar (pase_rapido) y está consultable por HTTP. Reglas:

1. **Aislar, no borrar**: un fichero de datos dañado se mueve a
   `<fichero>.corrupto-<fecha>` como evidencia y se recrea uno limpio con el
   contenido por defecto; la bitácora dañada se mueve a
   `bitacora-corrupta-<fecha>.jsonl` y la cadena reinicia sana.
2. **Nunca revienta**: cualquier fallo del propio autocuidado se convierte en
   un aviso del informe; el arranque sigue.
3. **Declarar lo que no puede arreglar**: espacio de disco bajo o respaldos
   acumulados se informan (el segundo se purga desde kori.py con su propia
   lógica y su bitácora).

Las reparaciones quedan en la bitácora (`autocuidado`) y en /api/autocuidado.
"""
from __future__ import annotations

import json
import shutil
import time
from pathlib import Path

import bitacora

# JSONs de datos que el autocuidado vigila: dañado → aislar + recrear.
_VIGILADOS = {"config.json": {}, "mcp_servidores.json": {}, "respaldos/indice.json": []}
_MINIMO_GB_LIBRES = 1.0


def _aislar(fichero: Path):
    marca = time.strftime("%Y%m%d-%H%M%S")
    destino = fichero.with_name(f"{fichero.name}.corrupto-{marca}")
    try:
        shutil.move(str(fichero), str(destino))
        return destino.name
    except OSError:
        return None


def _vigilar_json(carpeta: Path, relativo: str, vacio, informe):
    fichero = carpeta / relativo
    if not fichero.exists():
        return
    crudo = fichero.read_bytes()
    try:
        json.loads(crudo.decode("utf-8"))
        return  # sano: no se toca
    except (UnicodeDecodeError, ValueError):
        pass
    try:
        json.loads(crudo.decode("utf-8-sig"))  # un editor de Windows puede añadir BOM
        fichero.write_bytes(crudo.decode("utf-8-sig").encode("utf-8"))
        informe["reparaciones"].append(
            f"{relativo} tenia marca de orden de bytes (BOM) de un editor de Windows: "
            "se reescribio en UTF-8 limpio sin perder contenido")
        return
    except (UnicodeDecodeError, ValueError):
        pass
    aislado = _aislar(fichero)
    if not aislado:
        informe["avisos"].append(f"no se pudo aislar el JSON dañado {relativo}")
        return
    try:
        fichero.parent.mkdir(parents=True, exist_ok=True)
        fichero.write_text(json.dumps(vacio, ensure_ascii=False), encoding="utf-8")
        informe["reparaciones"].append(
            f"{relativo} estaba dañado: se guardó como {aislado} y se recreó vacío")
    except OSError as e:
        informe["avisos"].append(f"no se pudo recrear {relativo}: {e}")


def _vigilar_conectores(carpeta: Path, informe):
    conectores = carpeta / "conectores"
    if not conectores.is_dir():
        return
    for fichero in sorted(conectores.glob("*.json")):
        try:
            json.loads(fichero.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            aislado = _aislar(fichero)
            if aislado:
                informe["reparaciones"].append(
                    f"conectores/{fichero.name} estaba dañado: se guardó como {aislado}; "
                    "vuelve a conectar ese servicio cuando quieras")


def _vigilar_bitacora(ruta_bitacora, informe):
    if not ruta_bitacora:
        return
    estado = bitacora.verificar(ruta_bitacora)
    if estado.get("valida"):
        return
    aislado = _aislar(Path(ruta_bitacora))
    if aislado:
        informe["reparaciones"].append(
            f"la bitácora no pasaba la verificación ({estado.get('error') or 'cadena dañada'}): "
            f"se guardó como {aislado} y la cadena reinicia limpia; los eventos anteriores "
            "conservan su evidencia en el fichero aislado")
    else:
        informe["avisos"].append("la bitácora está dañada y no se pudo aislar: no se registrarán "
                                 "eventos hasta resolverlo a mano")


def _vigilar_espacio(carpeta: Path, informe):
    try:
        libres = shutil.disk_usage(carpeta).free
    except OSError:
        return
    gb = libres / 1_000_000_000
    if gb < _MINIMO_GB_LIBRES:
        informe["avisos"].append(f"quedan {gb:.1f} GB libres en el disco de tus datos: "
                                 "el autocuidado no borra nada por ti, libera espacio")


def pase_rapido(carpeta, ruta_bitacora=None):
    """Inspecciona y repara lo común. Devuelve un informe; nunca lanza."""
    informe = {"reparaciones": [], "avisos": [], "sano": True}
    carpeta = Path(carpeta)
    try:
        if carpeta.is_dir():
            for relativo, vacio in _VIGILADOS.items():
                _vigilar_json(carpeta, relativo, vacio, informe)
            _vigilar_conectores(carpeta, informe)
            _vigilar_bitacora(ruta_bitacora, informe)
            _vigilar_espacio(carpeta, informe)
    except Exception as e:  # el autocuidado jamás impide el arranque
        informe["avisos"].append(f"el propio pase de autocuidado falló: {type(e).__name__}")
    informe["sano"] = not informe["reparaciones"] and not informe["avisos"]
    return informe
