"""OCR local y acotado de una captura seleccionada explícitamente por el usuario."""
from __future__ import annotations

import base64
import binascii
import struct
import threading

import taller

MAX_IMAGEN = 1_000_000
MAX_LADO = 1600
MAX_TEXTO = 12_000
_PNG = b'\x89PNG\r\n\x1a\n'
_lock = threading.Lock()


def extraer(datos, confirmar):
    """Recibe PNG base64; Tesseract usa temporales que se borran al finalizar."""
    if confirmar is not True:
        raise ValueError('Confirma la lectura local de la captura.')
    if not isinstance(datos, str) or len(datos) > ((MAX_IMAGEN + 2) // 3) * 4:
        raise ValueError('La captura supera el límite de 1 MB.')
    try:
        imagen = base64.b64decode(datos, validate=True)
    except (binascii.Error, ValueError):
        raise ValueError('La captura no tiene una codificación base64 válida.') from None
    if len(imagen) > MAX_IMAGEN:
        raise ValueError('La captura supera el límite de 1 MB.')
    if len(imagen) < 33 or imagen[:8] != _PNG or imagen[8:16] != b'\x00\x00\x00\rIHDR':
        raise ValueError('La captura debe ser una imagen PNG válida.')
    ancho, alto = struct.unpack('>II', imagen[16:24])
    if not (1 <= ancho <= MAX_LADO and 1 <= alto <= MAX_LADO):
        raise ValueError('La captura supera las dimensiones admitidas de 1600 × 1600.')
    if not _lock.acquire(blocking=False):
        raise ValueError('Ya hay una lectura de pantalla en curso.')
    try:
        try:
            paginas = taller.extraer('captura.png', imagen, limite=MAX_IMAGEN)
        except OSError:
            raise ValueError('No se pudo completar el OCR local; comprueba Tesseract y la carpeta temporal.') from None
        contenido = '\n'.join(str(p.get('texto') or '') for p in paginas).strip()
        return {'texto': contenido[:MAX_TEXTO], 'truncado': len(contenido) > MAX_TEXTO}
    finally:
        _lock.release()
