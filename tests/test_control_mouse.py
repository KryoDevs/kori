"""Control de puntero simulado: estas pruebas no generan entrada física."""
import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
import time
import unittest
from unittest.mock import MagicMock, patch

import control_mouse
import kori
from errores import ErrorHerramienta


class MouseFalso:
    def __init__(self):
        self.rect = (-100, -50, 300, 200)
        self.botones = False
        self.movimientos = []

    def limites(self):
        return self.rect

    def botones_pulsados(self):
        return self.botones

    def mover(self, x, y):
        self.movimientos.append((x, y))


class ControlMouseTests(unittest.TestCase):
    def setUp(self):
        self.mouse = MouseFalso()
        self.control = control_mouse.ControlMouse(lambda: self.mouse, espera=0.05, vigencia=3)
        self.permitir = lambda: None

    def preparar(self, x=5, y=-5):
        return self.control.preparar(x, y, self.permitir)['id']

    def test_vista_previa_no_mueve_y_acepta_una_sola_aprobacion(self):
        token = self.preparar()
        self.assertEqual(self.mouse.movimientos, [])
        with self.assertRaises(ValueError):
            self.control.ejecutar(token, False, self.permitir)
        self.assertEqual(self.mouse.movimientos, [])
        resultado = self.control.ejecutar(token, True, self.permitir)
        self.assertEqual(resultado['estado'], 'movimiento_solicitado')
        self.assertEqual(self.mouse.movimientos, [(5, -5)])
        with self.assertRaises(ValueError):
            self.control.ejecutar(token, True, self.permitir)

    def test_rechaza_coordenadas_fuera_de_limites_y_tipos(self):
        for x, y in [(True, 0), (0.0, 0), ('0', 0), (200, 0), (-101, 0), (0, 150), (0, -51)]:
            with self.subTest(x=x, y=y), self.assertRaises(ValueError):
                self.preparar(x, y)
        self.assertEqual(self.mouse.movimientos, [])

    def test_parada_durante_espera_y_repeticion(self):
        self.control.espera = 2
        token = self.preparar()
        resultado = []
        hilo = threading.Thread(target=lambda: resultado.append(self.control.ejecutar(token, True, self.permitir)))
        hilo.start()
        limite = time.monotonic() + 2
        while self.control.plan['estado'] != 'esperando' and time.monotonic() < limite:
            time.sleep(0.001)
        self.assertFalse(self.control.cancelar('otro')['cancelado'])
        self.assertFalse(self.control.cancelar('á')['cancelado'])
        self.assertTrue(self.control.cancelar(token)['cancelado'])
        hilo.join(2)
        self.assertFalse(hilo.is_alive())
        self.assertEqual(resultado, [{'estado': 'cancelado'}])
        self.assertEqual(self.mouse.movimientos, [])
        self.assertFalse(self.control.cancelar(token)['cancelado'])
        self.preparar()

    def test_cambio_pantallas_botones_y_permisos_bloquea(self):
        for cambio in ('pantalla', 'boton', 'perfil'):
            token = self.preparar()
            if cambio == 'pantalla':
                self.mouse.rect = (0, 0, 400, 300)
            if cambio == 'boton':
                self.mouse.botones = True
            def permiso():
                if cambio == 'perfil':
                    raise ErrorHerramienta('Perfil cambiado')
            with self.subTest(cambio=cambio), self.assertRaises((ValueError, ErrorHerramienta)):
                self.control.ejecutar(token, True, permiso)
            self.assertEqual(self.mouse.movimientos, [])
            self.assertIsNone(self.control.plan)
            self.mouse.rect = (-100, -50, 300, 200)
            self.mouse.botones = False

    def test_revalida_perfil_despues_de_aprobacion(self):
        token = self.preparar()
        llamadas = []
        def permiso():
            llamadas.append(True)
            if len(llamadas) > 1:
                raise ErrorHerramienta('Perfil cambiado')
        with self.assertRaises(ErrorHerramienta):
            self.control.ejecutar(token, True, permiso)
        self.assertEqual(self.mouse.movimientos, [])
        self.assertIsNone(self.control.plan)

    def test_dos_aprobaciones_concurrentes_solo_una_se_ejecuta(self):
        self.control.espera = 0.2
        token = self.preparar()
        resultados = []
        def ejecutar():
            try:
                resultados.append(self.control.ejecutar(token, True, self.permitir)['estado'])
            except ValueError:
                resultados.append('rechazada')
        hilos = [threading.Thread(target=ejecutar) for _ in range(2)]
        for hilo in hilos:
            hilo.start()
        for hilo in hilos:
            hilo.join(2)
            self.assertFalse(hilo.is_alive())
        self.assertCountEqual(resultados, ['movimiento_solicitado', 'rechazada'])
        self.assertEqual(self.mouse.movimientos, [(5, -5)])

    def test_caduca_tambien_durante_la_espera(self):
        self.control.espera = 0.05
        self.control.vigencia = 0.01
        token = self.preparar()
        with self.assertRaisesRegex(ValueError, 'caducó'):
            self.control.ejecutar(token, True, self.permitir)
        self.assertEqual(self.mouse.movimientos, [])
        self.assertIsNone(self.control.plan)

    def test_vencimiento_y_una_sola_operacion(self):
        token = self.preparar()
        with self.assertRaises(ValueError):
            self.preparar()
        self.control.plan['limite'] = time.monotonic() - 1
        with self.assertRaisesRegex(ValueError, 'caducó'):
            self.control.ejecutar(token, True, self.permitir)
        self.preparar()
        self.control.cancelar_todos()
        self.assertIsNone(self.control.plan)
        self.assertEqual(self.mouse.movimientos, [])

    def test_http_requiere_token_y_confirmacion_y_es_de_un_solo_uso(self):
        servidor = ThreadingHTTPServer(('127.0.0.1', 0), kori.Manejador)
        hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
        hilo.start()
        url = f'http://127.0.0.1:{servidor.server_port}'
        def post(ruta, datos, autorizado=True):
            cabeceras = {'Content-Type': 'application/json'}
            if autorizado:
                cabeceras['X-Kori-Token'] = kori.TOKEN
            req = urllib.request.Request(url + ruta, data=json.dumps(datos).encode(), headers=cabeceras, method='POST')
            with urllib.request.urlopen(req, timeout=5) as respuesta:
                return json.load(respuesta)
        try:
            with patch.object(control_mouse, 'control', self.control), patch.object(kori, 'config', return_value={'permisos': 'desarrollo'}):
                with self.assertRaises(urllib.error.HTTPError) as error:
                    post('/api/puntero/preparar', {'x': 0, 'y': 0}, autorizado=False)
                self.assertEqual(error.exception.code, 403)
                plan = post('/api/puntero/preparar', {'x': 0, 'y': 0})
                with self.assertRaises(urllib.error.HTTPError) as error:
                    post('/api/puntero/ejecutar', {'id': plan['id'], 'confirmar': False})
                self.assertEqual(error.exception.code, 400)
                self.assertEqual(self.mouse.movimientos, [])
                self.assertEqual(post('/api/puntero/ejecutar', {'id': plan['id'], 'confirmar': True})['estado'], 'movimiento_solicitado')
                with self.assertRaises(urllib.error.HTTPError):
                    post('/api/puntero/ejecutar', {'id': plan['id'], 'confirmar': True})
                self.assertEqual(self.mouse.movimientos, [(0, 0)])
        finally:
            servidor.shutdown()
            servidor.server_close()
            hilo.join(timeout=3)

    def test_cliente_remoto_no_alcanza_control(self):
        manejador = MagicMock()
        manejador._acceso_remoto.return_value = True
        manejador._autorizado.return_value = True
        manejador.headers = {}
        manejador.path = '/api/puntero/preparar'
        manejador.client_address = ('198.51.100.10', 1234)
        manejador._cuerpo.return_value = {'x': 0, 'y': 0}
        with patch.object(control_mouse.control, 'preparar') as preparar:
            kori.Manejador.do_POST(manejador)
        preparar.assert_not_called()
        self.assertEqual(manejador._json.call_args.args[0], 400)

    def test_perfil_solo_lectura_no_prepara_ni_ejecuta(self):
        manejador = MagicMock()
        manejador._acceso_remoto.return_value = True
        manejador._autorizado.return_value = True
        manejador.headers = {}
        manejador.path = '/api/puntero/preparar'
        manejador.client_address = ('127.0.0.1', 1234)
        manejador._cuerpo.return_value = {'x': 0, 'y': 0}
        with patch.object(control_mouse, 'control', self.control), patch.object(kori, 'config', return_value={'permisos': 'lectura'}):
            kori.Manejador.do_POST(manejador)
        self.assertEqual(manejador._json.call_args.args[0], 400)
        self.assertIsNone(self.control.plan)
        self.assertEqual(self.mouse.movimientos, [])


if __name__ == '__main__':
    unittest.main()
