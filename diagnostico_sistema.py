"""Resumen local de solo lectura, sin rutas, nombres de usuario ni procesos."""
from __future__ import annotations

import os
import platform
import shutil
from pathlib import Path


def resumen(consultar_ram):
    """Consultar métricas instantáneas; una medición fallida no oculta las demás."""
    datos = {"sistema": None, "procesadores_logicos": None, "memoria": None, "disco_usuario": None}
    errores = []
    try:
        datos["sistema"] = {"nombre": platform.system() or "Desconocido", "version": platform.release() or "Desconocida"}
    except (OSError, ValueError):
        errores.append("No se pudo leer la versión del sistema.")
    try:
        datos["procesadores_logicos"] = os.cpu_count()
    except (OSError, ValueError):
        errores.append("No se pudo leer el número de procesadores.")
    try:
        ram = consultar_ram()
        if ram and ram[1] > 0:
            datos["memoria"] = {"total_bytes": int(ram[1]), "disponible_bytes": int(ram[0]),
                                "porcentaje_usado": int(ram[2])}
        else:
            errores.append("No se pudo leer la memoria disponible.")
    except (OSError, ValueError, TypeError, IndexError, OverflowError):
        errores.append("No se pudo leer la memoria disponible.")
    try:
        disco = shutil.disk_usage(Path.home())
        if disco.total > 0:
            datos["disco_usuario"] = {"total_bytes": int(disco.total), "libre_bytes": int(disco.free),
                                      "porcentaje_usado": round(100 * disco.used / disco.total)}
        else:
            errores.append("No se pudo leer el espacio del volumen del usuario.")
    except (OSError, ValueError, RuntimeError):
        errores.append("No se pudo leer el espacio del volumen del usuario.")
    return {"datos": datos, "avisos": errores,
            "limites": "Lectura instantánea del volumen del usuario; no revisa archivos, procesos ni causas de lentitud."}
