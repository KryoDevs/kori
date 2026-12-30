# -*- coding: utf-8 -*-
"""Resumen diario de Kori: al apagar, deja el día escrito desde la bitácora.

Genera `data/dias/<fecha>.md` con el conteo de eventos por acción de la
bitácora verificable (bitacora.resumen agrega el fichero activo Y sus
rotaciones).
Idempotente: se regenera en cada apagado del día. Jamás lanza — el apagado
siempre gana.
"""
from __future__ import annotations

import time
from pathlib import Path

import bitacora


def generar(carpeta, ruta_bitacora, hoy=None):
    """Escribe el resumen del día y devuelve su ruta. Tolerante: nunca lanza."""
    informe = {"archivo": None, "acciones": 0, "eventos": 0, "avisos": []}
    fecha = str(hoy or time.strftime("%Y-%m-%d"))
    try:
        resumen = bitacora.resumen(ruta_bitacora) if ruta_bitacora else {}
        por_accion = resumen.get("por_accion") or {} if isinstance(resumen, dict) else {}
    except Exception as e:
        por_accion = {}
        informe["avisos"].append(f"bitácora ilegible ({type(e).__name__}): el resumen sale sin actividad")
    lineas = [f"# Kori · {fecha}", "",
              f"Eventos en la bitácora: {sum(int(v) for v in por_accion.values())}", "",
              "## Actividad por acción", ""]
    for accion, cantidad in sorted(por_accion.items(), key=lambda kv: -int(kv[1]))[:12]:
        lineas.append(f"- {accion}: {cantidad}")
    if not por_accion:
        lineas.append("- (sin eventos en el fichero de bitácora vigente)")
    lineas += ["", "Derivado de la bitácora verificable de Kori; se regenera al apagar.",
               "Las acciones del chat, el sandbox y los conectores quedan auditadas allí."]
    try:
        carpeta_dias = Path(carpeta) / "dias"
        carpeta_dias.mkdir(parents=True, exist_ok=True)
        archivo = carpeta_dias / f"{fecha}.md"
        archivo.write_text("\n".join(lineas) + "\n", encoding="utf-8")
        informe["archivo"] = str(archivo)
        informe["acciones"] = len(por_accion)
        informe["eventos"] = sum(int(v) for v in por_accion.values())
    except OSError as e:
        informe["avisos"].append(f"no se pudo escribir el resumen: {e}")
    return informe
