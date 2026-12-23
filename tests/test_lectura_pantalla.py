"""Capturas sintéticas: no se accede a la pantalla real ni a la red."""
import base64
import json
import struct
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from unittest.mock import MagicMock, patch

import kori
import lectura_pantalla


def png(ancho=640, alto=480):
    return b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR' + struct.pack('>II', ancho, alto) + b'\x08\x02\x00\x00\x00' + b'1234'


def codificar(datos):
    return base64.b64encode(datos).decode('ascii')


class LecturaPantallaTests(unittest.TestCase):
    def test_confirmacion_y_limites_se_comprueban_antes_de_ocr(self):
        entradas = [(codificar(png()), False), ('**no-base64**', True), (codificar(b'no png'), True),
                    (codificar(png(1601, 1)), True), (codificar(png(0, 1)), True),
                    (codificar(png() + b'x' * lectura_pantalla.MAX_IMAGEN), True)]
        with patch.object(lectura_pantalla.taller, 'extraer') as extraer:
            for dato, confirmar in entradas:
                with self.subTest(dato=dato[:20], confirmar=confirmar), self.assertRaises(ValueError):
                    lectura_pantalla.extraer(dato, confirmar)
            extraer.assert_not_called()

    def test_texto_acotado_y_no_se_guarda_en_biblioteca(self):
        with patch.object(lectura_pantalla.taller, 'extraer', return_value=[{'texto': 'x' * 13000}]) as ocr:
            with patch.object(kori, 'guardar_json') as guardar:
                resultado = lectura_pantalla.extraer(codificar(png()), True)
            guardar.assert_not_called()
        self.assertEqual(len(resultado['texto']), 12000)
        self.assertTrue(resultado['truncado'])
        self.assertEqual(ocr.call_args.args[0], 'captura.png')
        self.assertEqual(ocr.call_args.kwargs['limite'], 1_000_000)

    def test_ocr_no_disponible_y_errores_liberan_bloqueo(self):
        for error in (ValueError('Instala Tesseract'), OSError('ruta temporal privada')):
            with self.subTest(error=error), patch.object(lectura_pantalla.taller, 'extraer', side_effect=error):
                for _ in range(2):
                    with self.assertRaises(ValueError) as causa:
                        lectura_pantalla.extraer(codificar(png()), True)
                    self.assertNotIn('ruta temporal privada', str(causa.exception))

    def test_solo_una_solicitud_activa(self):
        self.assertTrue(lectura_pantalla._lock.acquire(blocking=False))
        try:
            with self.assertRaisesRegex(ValueError, 'en curso'):
                lectura_pantalla.extraer(codificar(png()), True)
        finally:
            lectura_pantalla._lock.release()

    def test_solicitud_desde_ip_remota_no_llega_a_ocr(self):
        manejador = MagicMock()
        manejador._acceso_remoto.return_value = True
        manejador._autorizado.return_value = True
        manejador.headers = {}
        manejador.path = '/api/pantalla/ocr'
        manejador.client_address = ('198.51.100.10', 1234)
        manejador._cuerpo.return_value = {'datos': codificar(png()), 'confirmar': True}
        with patch.object(lectura_pantalla, 'extraer') as extraer:
            kori.Manejador.do_POST(manejador)
        extraer.assert_not_called()
        self.assertEqual(manejador._json.call_args.args[0], 400)
        self.assertIn('local', manejador._json.call_args.args[1]['error'])

    def test_http_exige_token_y_confirmacion(self):
        srv = ThreadingHTTPServer(('127.0.0.1', 0), kori.Manejador)
        hilo = threading.Thread(target=srv.serve_forever, daemon=True)
        hilo.start()
        url = f'http://127.0.0.1:{srv.server_port}/api/pantalla/ocr'
        try:
            with patch.object(lectura_pantalla.taller, 'extraer') as ocr:
                for headers, confirmar, codigo in [({}, True, 403), ({'X-Kori-Token': kori.TOKEN}, False, 400)]:
                    req = urllib.request.Request(url, data=json.dumps({'datos': codificar(png()), 'confirmar': confirmar}).encode(),
                        headers={'Content-Type': 'application/json', **headers}, method='POST')
                    with self.assertRaises(urllib.error.HTTPError) as error:
                        urllib.request.urlopen(req, timeout=5)
                    self.assertEqual(error.exception.code, codigo)
                ocr.assert_not_called()
        finally:
            srv.shutdown()
            srv.server_close()
            hilo.join(timeout=3)


if __name__ == '__main__':
    unittest.main()
