"""Descargas simuladas: no se conecta a Ollama ni se descargan modelos reales."""
import io
import threading
import unittest
from unittest.mock import MagicMock, patch

import kori


class HiloDiferido:
    def __init__(self, target, daemon):
        self.target = target
        self.daemon = daemon

    def start(self):
        pass


class DescargaModelosTests(unittest.TestCase):
    def setUp(self):
        with kori._lock_descarga:
            self.original = dict(kori.DESCARGA)
            kori.DESCARGA.update(activa=False, modelo='', estado='', completado=0, total=0, error='', cancelar=False)

    def tearDown(self):
        with kori._lock_descarga:
            kori.DESCARGA.clear()
            kori.DESCARGA.update(self.original)

    def test_reserva_antes_de_arrancar_y_cancelacion_temprana_no_se_pierde(self):
        hilos = []
        def nuevo_hilo(target, daemon):
            hilo = HiloDiferido(target, daemon)
            hilos.append(hilo)
            return hilo
        with patch.object(kori, 'config', return_value={'sin_internet': False}), \
                patch.object(kori.threading, 'Thread', side_effect=nuevo_hilo), \
                patch.object(kori, 'despertar_ollama') as despertar, \
                patch.object(kori.SIN_PROXY, 'open') as abrir:
            self.assertTrue(kori.descargar_modelo_nuevo('modelo-uno'))
            self.assertFalse(kori.descargar_modelo_nuevo('modelo-dos'))
            self.assertEqual(len(hilos), 1)
            self.assertEqual(kori.DESCARGA['modelo'], 'modelo-uno')
            self.assertTrue(kori.cancelar_descarga_modelo())
            self.assertEqual(kori.DESCARGA['estado'], 'cancelando')
            hilos[0].target()
        despertar.assert_not_called()
        abrir.assert_not_called()
        self.assertEqual(kori.DESCARGA['estado'], 'cancelada')
        self.assertFalse(kori.DESCARGA['activa'])
        self.assertFalse(kori.cancelar_descarga_modelo())

    def test_peticiones_concurrentes_reservan_una_sola_descarga(self):
        espera = threading.Barrier(9)
        resultados = []
        def pedir():
            espera.wait()
            resultados.append(kori.descargar_modelo_nuevo('modelo'))
        llamadores = [threading.Thread(target=pedir) for _ in range(8)]
        hilos = []
        def nuevo_hilo(target, daemon):
            hilo = HiloDiferido(target, daemon)
            hilos.append(hilo)
            return hilo
        with patch.object(kori, 'config', return_value={'sin_internet': False}), \
                patch.object(kori.threading, 'Thread', side_effect=nuevo_hilo):
            for hilo in llamadores:
                hilo.start()
            espera.wait(timeout=5)
            for hilo in llamadores:
                hilo.join(timeout=5)
                self.assertFalse(hilo.is_alive())
        self.assertEqual(resultados.count(True), 1)
        self.assertEqual(resultados.count(False), 7)
        self.assertEqual(len(hilos), 1)
        kori.cancelar_descarga_modelo()
        hilos[0].target()
        self.assertEqual(kori.DESCARGA['estado'], 'cancelada')

    def test_error_al_iniciar_hilo_no_deja_descarga_bloqueada(self):
        with patch.object(kori, 'config', return_value={'sin_internet': False}), \
                patch.object(kori.threading, 'Thread', side_effect=RuntimeError('dato-privado')):
            with self.assertRaises(kori.ErrorHerramienta) as error:
                kori.descargar_modelo_nuevo('modelo')
        self.assertNotIn('dato-privado', str(error.exception))
        self.assertFalse(kori.DESCARGA['activa'])
        self.assertEqual(kori.DESCARGA['estado'], 'error')

    def test_cancelacion_durante_stream_se_confirma_al_recibir_datos(self):
        hilos = []
        def nuevo_hilo(target, daemon):
            hilo = HiloDiferido(target, daemon)
            hilos.append(hilo)
            return hilo
        class Flujo(io.BytesIO):
            def __iter__(self):
                self_solicitada = kori.cancelar_descarga_modelo()
                if not self_solicitada:
                    raise AssertionError('La descarga debía estar activa')
                yield b'{"status":"success"}\n'
        cfg = {'sin_internet': False, 'local': {'url': 'http://127.0.0.1:11434'}}
        with patch.object(kori, 'config', return_value=cfg), \
                patch.object(kori.threading, 'Thread', side_effect=nuevo_hilo), \
                patch.object(kori, 'despertar_ollama'), \
                patch.object(kori.SIN_PROXY, 'open', return_value=Flujo()):
            self.assertTrue(kori.descargar_modelo_nuevo('modelo'))
            hilos[0].target()
        self.assertEqual(kori.DESCARGA['estado'], 'cancelada')
        self.assertFalse(kori.DESCARGA['activa'])

    def test_estado_del_servidor_no_invalida_cancelacion(self):
        hilos = []
        def nuevo_hilo(target, daemon):
            hilo = HiloDiferido(target, daemon)
            hilos.append(hilo)
            return hilo
        class Flujo(io.BytesIO):
            def __iter__(self):
                yield b'{"status":"error"}\n'
                if not kori.cancelar_descarga_modelo():
                    raise AssertionError('El estado remoto no debe impedir solicitar la parada')
                yield b'{"status":"success"}\n'
        cfg = {'sin_internet': False, 'local': {'url': 'http://127.0.0.1:11434'}}
        with patch.object(kori, 'config', return_value=cfg), \
                patch.object(kori.threading, 'Thread', side_effect=nuevo_hilo), \
                patch.object(kori, 'despertar_ollama'), \
                patch.object(kori.SIN_PROXY, 'open', return_value=Flujo()):
            self.assertTrue(kori.descargar_modelo_nuevo('modelo'))
            hilos[0].target()
        self.assertEqual(kori.DESCARGA['estado'], 'cancelada')
        self.assertFalse(kori.DESCARGA['activa'])

    def test_descarga_exitosa_y_cancelacion_tardia(self):
        hilos = []
        def nuevo_hilo(target, daemon):
            hilo = HiloDiferido(target, daemon)
            hilos.append(hilo)
            return hilo
        cfg = {'sin_internet': False, 'local': {'url': 'http://127.0.0.1:11434'}}
        with patch.object(kori, 'config', return_value=cfg), \
                patch.object(kori.threading, 'Thread', side_effect=nuevo_hilo), \
                patch.object(kori, 'despertar_ollama'), \
                patch.object(kori.SIN_PROXY, 'open', return_value=io.BytesIO(b'{"status":"success"}\n')):
            self.assertTrue(kori.descargar_modelo_nuevo('modelo'))
            hilos[0].target()
        self.assertEqual(kori.DESCARGA['estado'], 'listo')
        self.assertFalse(kori.DESCARGA['activa'])
        self.assertFalse(kori.cancelar_descarga_modelo())

    def test_activar_sin_internet_solicita_parada_a_descarga_activa(self):
        with kori._lock_descarga:
            kori.DESCARGA.update(activa=True, estado='descargando', modelo='modelo')
        manejador = MagicMock()
        with patch.object(kori, 'leer_json', return_value={}), \
                patch.object(kori, 'guardar_json'), patch.object(kori, 'auditar'), \
                patch.object(kori, 'CONV', None):
            kori.Manejador._guardar_config(manejador, {'sin_internet': True})
        self.assertTrue(kori.DESCARGA['cancelar'])
        self.assertEqual(kori.DESCARGA['estado'], 'cancelando')
        self.assertTrue(kori.DESCARGA['activa'])
        manejador._json.assert_called_once()

    def test_estado_ollama_no_contacta_servidor_remoto_sin_internet(self):
        for url, offline, debe_llamar in [('https://remoto.example.invalid', True, False),
                                          ('http://127.0.0.1:11434', True, True),
                                          ('https://remoto.example.invalid', False, True)]:
            cfg = {'sin_internet': offline, 'local': {'url': url, 'modelo': 'modelo'}}
            with self.subTest(url=url, offline=offline), \
                    patch.object(kori, 'config', return_value=cfg), \
                    patch.object(kori.SIN_PROXY, 'open', return_value=io.BytesIO(b'{"models": [{"name": "modelo"}]}')) as abrir:
                resultado = kori.estado_local()
                self.assertEqual(abrir.called, debe_llamar)
                self.assertEqual(resultado['ok'], debe_llamar)
                self.assertEqual(resultado['modelo_presente'], debe_llamar)

    def test_precarga_no_contacta_servidor_remoto_sin_internet(self):
        hilos = []
        def nuevo_hilo(target, daemon, **_kwargs):
            hilo = HiloDiferido(target, daemon)
            hilos.append(hilo)
            return hilo
        cfg = {'sin_internet': True, 'local': {'url': 'https://remoto.example.invalid', 'modelo': 'modelo'}}
        previo = dict(kori.CARGA)
        try:
            with patch.object(kori, 'config', return_value=cfg), \
                    patch.object(kori.threading, 'Thread', side_effect=nuevo_hilo), \
                    patch.object(kori, 'despertar_ollama'), \
                    patch.object(kori, 'estado_local', return_value={'ok': True, 'modelo_presente': True}), \
                    patch.object(kori, 'mantener', return_value='30m'), \
                    patch.object(kori, 'opciones_ollama', return_value={}), \
                    patch.object(kori.SIN_PROXY, 'open') as abrir:
                kori.precalentar(forzar=True)
                hilos[0].target()
                abrir.assert_not_called()
            self.assertEqual(kori.CARGA['estado'], 'error')
            self.assertIn('loopback', kori.CARGA['detalle'])
        finally:
            kori.CARGA.clear()
            kori.CARGA.update(previo)

    def test_liberar_modelo_respeta_modo_sin_internet(self):
        for url, offline, debe_llamar in [('https://remoto.example.invalid', True, False),
                                          ('http://127.0.0.1:11434', True, True),
                                          ('https://remoto.example.invalid', False, True)]:
            cfg = {'sin_internet': offline, 'local': {'url': url, 'modelo': 'modelo'}}
            with self.subTest(url=url, offline=offline), \
                    patch.object(kori, 'config', return_value=cfg), \
                    patch.object(kori.SIN_PROXY, 'open', return_value=io.BytesIO(b'{}')) as abrir:
                kori.descargar_modelo_local('modelo-viejo')
                self.assertEqual(abrir.called, debe_llamar)
                if debe_llamar:
                    req = abrir.call_args.args[0]
                    self.assertEqual(req.full_url, url + '/api/generate')
                    self.assertEqual(req.data, b'{"model": "modelo-viejo", "keep_alive": 0}')

    def test_api_rechaza_segunda_descarga_sin_iniciar_otra(self):
        manejador = MagicMock()
        manejador._acceso_remoto.return_value = True
        manejador._autorizado.return_value = True
        manejador.headers = {}
        manejador.path = '/api/modelos/descargar'
        manejador._cuerpo.return_value = {'nombre': 'modelo'}
        with patch.object(kori, 'descargar_modelo_nuevo', return_value=False) as descargar:
            kori.Manejador.do_POST(manejador)
        descargar.assert_called_once_with('modelo')
        self.assertEqual(manejador._json.call_args.args[0], 409)


if __name__ == '__main__':
    unittest.main()
