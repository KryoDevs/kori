"""Dictado optativo usando whisper.cpp y un modelo ya instalado, sin descargas."""
from __future__ import annotations

import base64
import binascii
import io
import shutil
import subprocess
import tempfile
import threading
import wave
from pathlib import Path

MAX_AUDIO = 650_000
MAX_TEXTO = 12_000
_lock = threading.Lock()


def estado(data):
    modelo = Path(data) / 'whisper' / 'ggml-base.bin'
    try:
        disponible = modelo.is_file() and modelo.stat().st_size > 0
    except OSError:
        disponible = False
    return {'motor': bool(shutil.which('whisper-cli')), 'modelo': disponible,
            'ruta_modelo': str(modelo), 'idioma': 'es'}


def transcribir(datos, confirmar, data):
    if confirmar is not True:
        raise ValueError('Confirma la transcripción local del audio.')
    if not isinstance(datos, str) or len(datos) > ((MAX_AUDIO + 2) // 3) * 4:
        raise ValueError('El audio supera el límite permitido.')
    try:
        audio = base64.b64decode(datos, validate=True)
    except (binascii.Error, ValueError):
        raise ValueError('El audio no tiene una codificación válida.') from None
    if len(audio) > MAX_AUDIO:
        raise ValueError('El audio supera el límite permitido.')
    try:
        with wave.open(io.BytesIO(audio), 'rb') as wav:
            if (wav.getnchannels() != 1 or wav.getsampwidth() != 2 or wav.getframerate() != 16000
                    or wav.getcomptype() != 'NONE' or not 1600 <= wav.getnframes() <= 320_000):
                raise ValueError('Se requiere audio PCM mono de 16 kHz entre 0,1 y 20 segundos.')
            if len(wav.readframes(wav.getnframes())) != wav.getnframes() * 2:
                raise ValueError('El audio está incompleto.')
    except (wave.Error, EOFError):
        raise ValueError('El audio debe ser un archivo WAV válido.') from None
    motor = shutil.which('whisper-cli')
    modelo = Path(data) / 'whisper' / 'ggml-base.bin'
    if not motor:
        raise ValueError('Falta whisper-cli en PATH. Consulta la guía de dictado local.')
    if not modelo.is_file() or modelo.stat().st_size == 0:
        raise ValueError('Falta el modelo multilingüe ggml-base.bin en la carpeta whisper de datos de Kori.')
    if not _lock.acquire(blocking=False):
        raise ValueError('Ya hay una transcripción local en curso.')
    try:
        with tempfile.TemporaryDirectory(prefix='kori_dictado_') as directorio:
            carpeta = Path(directorio)
            entrada = carpeta / 'audio.wav'
            salida = carpeta / 'transcripcion'
            entrada.write_bytes(audio)
            try:
                subprocess.run([motor, '-m', str(modelo), '-f', str(entrada), '-l', 'es', '-nt', '-np',
                                '-otxt', '-of', str(salida)], check=True, timeout=120,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                archivo = salida.with_suffix('.txt')
                if not archivo.is_file() or archivo.stat().st_size > 100_000:
                    raise ValueError('El motor no produjo una transcripción válida.')
                texto = archivo.read_text(encoding='utf-8').strip()
            except (OSError, subprocess.SubprocessError, UnicodeError):
                raise ValueError('Falló el dictado local. Comprueba whisper-cli y el modelo multilingüe.') from None
            return {'texto': texto[:MAX_TEXTO], 'truncado': len(texto) > MAX_TEXTO}
    finally:
        _lock.release()
