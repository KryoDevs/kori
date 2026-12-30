# -*- coding: utf-8 -*-
"""La prueba de Kori: confianza verificable y el diario de tu día.

Reúne en un informe de solo lectura lo que Kori ya hacía y nadie veía:
- la cadena SHA-256 de la bitácora (bitacora.verificar) y sus agregados
  (bitacora.resumen: permisos rechazados, errores, auto-aprobaciones),
- el estado real del sandbox (ejecutor.estado, con su sonda activa),
- los resúmenes diarios escritos al apagar en data/dias/*.md.

No escribe, no borra, no descifra las redacciones de la bitácora y no
envía nada fuera del equipo. Jamás lanza: la cara visible de la confianza
debe estar de pie, así que un informe degradado responde con avisos, no
con un error.
"""
from __future__ import annotations

import re
import time
from pathlib import Path

import bitacora
import ejecutor
import version

_LIMITE_DIAS = 30
_LIMITE_CARACTERES = 20000
_RE_EVENTOS = re.compile(r"Eventos en la bitácora:\s*(\d+)")


def diario(carpeta, limite=_LIMITE_DIAS):
    """Lista los días escritos por resumen_diario, el más nuevo primero.

    Solo lectura y acotado: máximo `limite` ficheros y 20 000 caracteres
    por día. Los ficheros ilegibles se reportan en avisos sin tumbar la
    lista: un día dañado no borra los demás.
    """
    informe = {"dias": [], "avisos": []}
    try:
        ficheros = sorted(Path(carpeta).glob("dias/*.md"), reverse=True)[:max(0, int(limite))]
    except (OSError, TypeError, ValueError) as e:
        informe["avisos"].append(f"no se pudo listar el diario ({type(e).__name__})")
        return informe
    for archivo in ficheros:
        entrada = {"fecha": archivo.stem, "archivo": archivo.name, "eventos": None, "contenido": ""}
        try:
            texto = archivo.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            informe["avisos"].append(f"{archivo.name}: ilegible, se omite")
            continue
        if len(texto) > _LIMITE_CARACTERES:
            texto = texto[:_LIMITE_CARACTERES] + "\n…(truncado a 20 000 caracteres)"
        entrada["contenido"] = texto
        coincidencia = _RE_EVENTOS.search(texto)
        if coincidencia:
            try:
                entrada["eventos"] = int(coincidencia.group(1))
            except ValueError:
                pass
        informe["dias"].append(entrada)
    return informe


def informe(ruta_bitacora=None, carpeta=None):
    """La prueba completa: verificación, agregados, sandbox y diario.

    Todo opcional y honesto: si falta la bitácora o la carpeta de datos,
    el informe lo dice en `avisos` en lugar de fallar. El sandbox llega
    tal cual lo declara ejecutor.estado, incluida su nota de límites.
    """
    avisos = []
    verificacion = {"valida": True, "eventos": 0, "ultimo_hash": "", "error": ""}
    resumen = {}
    if ruta_bitacora:
        try:
            verificacion = bitacora.verificar(ruta_bitacora)
        except Exception as e:
            avisos.append(f"verificación no disponible ({type(e).__name__})")
        try:
            resumen = bitacora.resumen(ruta_bitacora)
        except Exception as e:
            avisos.append(f"agregados no disponibles ({type(e).__name__})")
    else:
        avisos.append("sin ruta de bitácora: la prueba sale sin cadena")
    sandbox = {}
    try:
        sandbox = ejecutor.estado()
    except Exception as e:
        avisos.append(f"estado del sandbox no disponible ({type(e).__name__})")
    dias = []
    if carpeta:
        parte = diario(carpeta)
        dias = parte.get("dias") or []
        avisos.extend(parte.get("avisos") or [])
    else:
        avisos.append("sin carpeta de datos: el diario sale vacío")
    return {"version": version.VERSION, "generado": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "verificacion": verificacion, "resumen": resumen, "sandbox": sandbox,
            "diario": {"dias": dias, "total": len(dias)}, "avisos": avisos}
