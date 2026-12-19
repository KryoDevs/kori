"""Prueba real optativa simulada: sin red, historial ni herramientas."""
import io
import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer
import unittest
import urllib.error
from unittest.mock import patch

import kori


class ProbarGeneracionTests(unittest.TestCase):
    def setUp(self):
        self.cfg = {'sin_internet': False, 'compatible': {'url': 'https://antiguo.example/v1',
                    'modelo': 'modelo', 'api_key': 'guardada'}}
        self.datos = {'confirmar': True, 'compatible_url': 'https://nuevo.example/v1',
                      'compatible_modelo': 'nuevo', 'api_key_compatible': 'nueva'}

    def test_stream_limitado_y_confirmado_no_usa_historial_ni_herramientas(self):
        peticiones = []
        def abrir(req, timeout):
            peticiones.append((req.full_url, req.get_header('Authorization'), json.loads(req.data), timeout))
            return io.BytesIO(b'data: {"choices":[{"delta":{"content":"Hola"}}]}\n\ndata: [DONE]\n\n')
        with patch.object(kori, 'config', return_value=self.cfg), \
             patch.object(kori, 'api_key_compatible', return_value='guardada'), \
             patch.object(kori.SIN_PROXY, 'open', side_effect=abrir):
            r = kori.probar_generacion_compatible(self.datos)
        self.assertTrue(r['ok'])
        url, auth, body, timeout = peticiones[0]
        self.assertEqual(url, 'https://nuevo.example/v1/chat/completions')
        self.assertEqual(auth, 'Bearer nueva')
        self.assertEqual(body['messages'], [{'role': 'user', 'content': 'Responde solo: Hola'}])
        self.assertNotIn('tools', body)
        self.assertEqual(body['max_tokens'], 32)
        self.assertEqual(timeout, 30)
        self.assertNotIn('Hola', r['detalle'])

    def test_bloqueos_y_clave_no_reutilizada(self):
        with patch.object(kori, 'config', return_value=self.cfg), \
             patch.object(kori, 'api_key_compatible', return_value='guardada'), \
             patch.object(kori.SIN_PROXY, 'open') as abrir:
            with self.assertRaisesRegex(kori.ErrorHerramienta, 'Confirma'):
                kori.probar_generacion_compatible({**self.datos, 'confirmar': False})
            self.cfg['sin_internet'] = True
            with self.assertRaisesRegex(kori.ErrorHerramienta, 'internet'):
                kori.probar_generacion_compatible(self.datos)
            abrir.assert_not_called()
        with patch.object(kori, 'config', return_value={**self.cfg, 'sin_internet': False}), \
             patch.object(kori, 'api_key_compatible', return_value='guardada'), \
             patch.object(kori.SIN_PROXY, 'open', return_value=io.BytesIO(
                 b'data: {"choices":[{"delta":{"content":"Hola"}}]}\n\n')) as abrir:
            kori.probar_generacion_compatible({k: v for k, v in self.datos.items() if k != 'api_key_compatible'})
            self.assertIsNone(abrir.call_args.args[0].get_header('Authorization'))

    def test_error_http_oculta_clave_y_libera_bloqueo(self):
        def abrir(req, timeout):
            raise urllib.error.HTTPError(req.full_url, 401, 'Unauthorized', {},
                                         io.BytesIO(b'{"error":{"message":"nueva"}}'))
        with patch.object(kori, 'config', return_value=self.cfg), patch.object(kori.SIN_PROXY, 'open', side_effect=abrir):
            for _ in range(2):
                with self.assertRaises(kori.ErrorHerramienta) as error:
                    kori.probar_generacion_compatible(self.datos)
                self.assertNotIn('nueva', str(error.exception))
                self.assertIn('401', str(error.exception))

    def test_ruta_http_exige_token_y_confirmacion(self):
        servidor = ThreadingHTTPServer(('127.0.0.1', 0), kori.Manejador)
        hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
        hilo.start()
        url = f'http://127.0.0.1:{servidor.server_port}/api/proveedores/probar-generacion'
        try:
            with patch.object(kori.SIN_PROXY, 'open') as abrir:
                for headers, payload in [({}, self.datos),
                        ({'X-Kori-Token': kori.TOKEN}, {**self.datos, 'confirmar': False})]:
                    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                                 headers={'Content-Type': 'application/json', **headers})
                    with self.assertRaises(urllib.error.HTTPError) as error:
                        urllib.request.urlopen(req, timeout=5)
                    self.assertIn(error.exception.code, (400, 403))
                abrir.assert_not_called()
        finally:
            servidor.shutdown()
            servidor.server_close()
            hilo.join(timeout=3)

    def test_peticion_simultanea_se_rechaza(self):
        self.assertTrue(kori._lock_prueba_generacion.acquire(blocking=False))
        try:
            with patch.object(kori, 'config', return_value=self.cfg):
                with self.assertRaisesRegex(kori.ErrorHerramienta, 'en curso'):
                    kori.probar_generacion_compatible(self.datos)
        finally:
            kori._lock_prueba_generacion.release()


if __name__ == '__main__':
    unittest.main()
