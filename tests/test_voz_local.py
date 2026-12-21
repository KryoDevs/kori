"""Pruebas sintéticas: no se accede a micrófono ni se ejecuta Whisper."""
import base64
import io
import json
import subprocess
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import MagicMock, patch

import kori
import voz_local


def audio(frames=3200, frecuencia=16000):
    archivo = io.BytesIO()
    with wave.open(archivo, 'wb') as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(frecuencia)
        wav.writeframes(b'\0\0' * frames)
    return base64.b64encode(archivo.getvalue()).decode('ascii')


class VozLocalTests(unittest.TestCase):
    def test_validacion_antes_de_invocar_motor(self):
        with patch.object(voz_local.subprocess, 'run') as run:
            for dato, confirmar in [(audio(), False), ('???', True), (audio(100), True),
                                     (audio(frecuencia=8000), True), (audio(320001), True)]:
                with self.subTest(dato=dato[:20], confirmar=confirmar), self.assertRaises(ValueError):
                    voz_local.transcribir(dato, confirmar, '.')
            run.assert_not_called()

    def test_motor_simulado_y_temporales_eliminados(self):
        with tempfile.TemporaryDirectory() as data:
            modelo = Path(data) / 'whisper' / 'ggml-base.bin'
            modelo.parent.mkdir()
            modelo.write_bytes(b'modelo simulado')
            carpetas = []

            def motor(comando, **opciones):
                self.assertIn('es', comando)
                self.assertEqual(opciones['timeout'], 120)
                ruta = Path(comando[comando.index('-of') + 1])
                carpetas.append(ruta.parent)
                self.assertTrue((ruta.parent / 'audio.wav').is_file())
                ruta.with_suffix('.txt').write_text('hola ' + 'x' * 13000, encoding='utf-8')

            with patch.object(voz_local.shutil, 'which', return_value='whisper-cli'), \
                    patch.object(voz_local.subprocess, 'run', side_effect=motor):
                resultado = voz_local.transcribir(audio(), True, data)
            self.assertTrue(resultado['truncado'])
            self.assertEqual(len(resultado['texto']), 12000)
            self.assertFalse(carpetas[0].exists())

    def test_error_del_motor_libera_bloqueo(self):
        with tempfile.TemporaryDirectory() as data:
            modelo = Path(data) / 'whisper' / 'ggml-base.bin'
            modelo.parent.mkdir()
            modelo.write_bytes(b'modelo')
            with patch.object(voz_local.shutil, 'which', return_value='whisper-cli'), \
                    patch.object(voz_local.subprocess, 'run', side_effect=subprocess.TimeoutExpired('whisper', 120)):
                for _ in range(2):
                    with self.assertRaisesRegex(ValueError, 'Falló el dictado'):
                        voz_local.transcribir(audio(), True, data)

    def test_cliente_remoto_no_transcribe(self):
        manejador = MagicMock()
        manejador._acceso_remoto.return_value = True
        manejador._autorizado.return_value = True
        manejador.headers = {}
        manejador.path = '/api/voz-local/transcribir'
        manejador.client_address = ('198.51.100.10', 1234)
        manejador._cuerpo.return_value = {'datos': audio(), 'confirmar': True}
        with patch.object(voz_local, 'transcribir') as transcribir:
            kori.Manejador.do_POST(manejador)
        transcribir.assert_not_called()
        self.assertEqual(manejador._json.call_args.args[0], 400)

    def test_http_exige_token_y_confirmacion(self):
        servidor = ThreadingHTTPServer(('127.0.0.1', 0), kori.Manejador)
        hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
        hilo.start()
        url = f'http://127.0.0.1:{servidor.server_port}/api/voz-local/transcribir'
        try:
            with patch.object(voz_local.subprocess, 'run') as motor:
                for headers, confirmar, codigo in [({}, True, 403), ({'X-Kori-Token': kori.TOKEN}, False, 400)]:
                    req = urllib.request.Request(url, data=json.dumps({'datos': audio(), 'confirmar': confirmar}).encode(),
                        headers={'Content-Type': 'application/json', **headers}, method='POST')
                    with self.assertRaises(urllib.error.HTTPError) as error:
                        urllib.request.urlopen(req, timeout=5)
                    self.assertEqual(error.exception.code, codigo)
                motor.assert_not_called()
        finally:
            servidor.shutdown()
            servidor.server_close()
            hilo.join(timeout=3)

    def test_faltan_componentes(self):
        with tempfile.TemporaryDirectory() as data, patch.object(voz_local.shutil, 'which', return_value=None):
            self.assertFalse(voz_local.estado(data)['motor'])
            with self.assertRaisesRegex(ValueError, 'whisper-cli'):
                voz_local.transcribir(audio(), True, data)


if __name__ == '__main__':
    unittest.main()
