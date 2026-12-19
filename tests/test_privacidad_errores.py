"""Errores simulados: no enviar ni copiar la clave reflejada por un proveedor."""
import io
import json
import unittest
import urllib.error
from unittest.mock import patch

import adaptadores_ia
import diagnostico_ia
import kori
import privacidad_errores


class PrivacidadErroresTests(unittest.TestCase):
    clave = 'clávé-secreta-123'

    def error_http(self, req, timeout):
        cuerpo = json.dumps({'error': {'message': 'Rechazada: ' + self.clave}}).encode()
        raise urllib.error.HTTPError(req.full_url, 403, 'Forbidden', {}, io.BytesIO(cuerpo))

    def test_json_unicode_y_truncamiento(self):
        cuerpo = json.dumps({'error': {'message': self.clave + ' ' + 'x' * 2000}})
        resultado = privacidad_errores.mensaje_proveedor(cuerpo, self.clave)
        self.assertNotIn(self.clave, resultado)
        self.assertIn('[clave oculta]', resultado)
        self.assertLessEqual(len(resultado), 1000)

    def test_error_http_y_stream_compatible(self):
        evento = {'error': {'message': 'Rechazada: ' + self.clave}}
        def stream(req, timeout):
            return io.BytesIO(('data: ' + json.dumps(evento) + '\n\n').encode())
        for abrir in (self.error_http, stream):
            with self.subTest(abrir=abrir), self.assertRaises(adaptadores_ia.ErrorProveedor) as error:
                adaptadores_ia.chat_completions(base_url='https://example.com/v1', clave=self.clave,
                    modelo='modelo', mensajes=[], herramientas=[], emitir=lambda _: None,
                    cancelado=lambda: False, abrir=abrir)
            self.assertNotIn(self.clave, str(error.exception))
            self.assertIn('[clave oculta]', str(error.exception))

    def test_diagnostico_http_y_conexion(self):
        def conexion(req, timeout):
            raise urllib.error.URLError('rechazo: ' + self.clave)
        for abrir in (self.error_http, conexion):
            resultado = diagnostico_ia.probar_compatible(base_url='https://example.com/v1',
                modelo='modelo', clave=self.clave, sin_internet=False, abrir=abrir)
            self.assertNotIn(self.clave, resultado['detalle'])
            self.assertIn('[clave oculta]', resultado['detalle'])

    def test_anthropic_http_y_stream(self):
        evento = {'type': 'error', 'error': {'message': 'Rechazada: ' + self.clave}}
        def stream(req, timeout):
            return io.BytesIO(('data: ' + json.dumps(evento) + '\n\n').encode())
        cfg = {'sin_internet': False, 'nube': {'modelo': 'modelo', 'buscar_web': False}}
        with patch.object(kori, 'config', return_value=cfg), patch.object(kori, 'api_key_nube', return_value=self.clave):
            for abrir in (self.error_http, stream):
                with self.subTest(abrir=abrir), patch.object(kori.SIN_PROXY, 'open', side_effect=abrir):
                    with self.assertRaises(kori.ErrorModelo) as error:
                        kori.modelo_nube('', [], lambda _: None, lambda: False, habilitar_herramientas=False)
                    self.assertNotIn(self.clave, str(error.exception))
                    self.assertIn('[clave oculta]', str(error.exception))


if __name__ == '__main__':
    unittest.main()
