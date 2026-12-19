"""Redacción acotada de errores de proveedores que pueden reflejar una clave."""
from __future__ import annotations

import json
import re


_BEARER = re.compile(r'(?i)(authorization\s*:\s*bearer\s+)[^\s"\']+')


def ocultar_clave(texto, clave: str = "", limite: int = 1000) -> str:
    """Oculta la clave conocida antes de recortar. No detecta todos los secretos posibles."""
    valor = str(texto or "")
    if clave:
        valor = valor.replace(clave, "[clave oculta]")
    valor = _BEARER.sub(r'\1[oculta]', valor)
    valor = re.sub(r'(?i)(sk-ant-)[A-Za-z0-9_-]{12,}', r'\1[oculta]', valor)
    return valor.strip()[:limite] or "respuesta vacía"


def mensaje_proveedor(texto: str, clave: str = "", limite: int = 1000) -> str:
    """Extrae el error JSON antes de redactar para cubrir escapes Unicode."""
    try:
        dato = json.loads(texto)
        error = dato.get("error") if isinstance(dato, dict) else None
        if isinstance(error, dict):
            texto = str(error.get("message") or error.get("type") or texto)
        elif isinstance(error, str):
            texto = error
    except (ValueError, TypeError):
        pass
    return ocultar_clave(texto, clave, limite)
