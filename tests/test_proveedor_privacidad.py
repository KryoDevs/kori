"""Las credenciales existentes no deben enviarse a otro proveedor por accidente."""
import unittest
from unittest.mock import MagicMock, patch
import kori


class PrivacidadProveedorTests(unittest.TestCase):
    def setUp(self):
        self.cfg = {'compatible': {'url': 'https://antiguo.example/v1', 'modelo': 'ejemplo', 'api_key': 'secreto'}}

    def test_diagnostico_no_reutiliza_clave_en_otra_url(self):
        with patch.object(kori, 'config', return_value=self.cfg), \
             patch.object(kori, 'api_key_compatible', return_value='secreto'), \
             patch.object(kori.diagnostico_ia, 'probar_compatible') as probar:
            kori.diagnosticar_proveedor('compatible', {'compatible_url': 'https://nuevo.example/v1'})
            self.assertEqual(probar.call_args.kwargs['clave'], '')
            kori.diagnosticar_proveedor('compatible', {'compatible_url': 'https://nuevo.example/v1', 'api_key_compatible': 'nueva'})
            self.assertEqual(probar.call_args.kwargs['clave'], 'nueva')
            kori.diagnosticar_proveedor('compatible', {'compatible_url': 'https://antiguo.example/v1/'})
            self.assertEqual(probar.call_args.kwargs['clave'], 'secreto')

    def test_guardar_otra_url_exige_nueva_clave_o_retirar_anterior(self):
        with patch.object(kori, 'leer_json', return_value=self.cfg), \
             patch.object(kori, 'api_key_compatible', return_value='secreto'), \
             patch.dict(kori.os.environ, {}, clear=True):
            for datos in ({'compatible_url': 'https://nuevo.example/v1'},
                          {'compatible_url': 'https://nuevo.example/v1', 'quitar_clave_compatible': True}):
                with self.subTest(datos=datos), self.assertRaisesRegex(kori.ErrorHerramienta, 'clave'):
                    kori.Manejador._guardar_config(MagicMock(), datos)

    def test_guardar_otra_url_con_clave_nueva(self):
        manejador = MagicMock()
        with patch.object(kori, 'leer_json', return_value=self.cfg), \
             patch.object(kori, 'api_key_compatible', return_value='secreto'), \
             patch.object(kori, 'guardar_json') as guardar, \
             patch.object(kori, 'auditar'), \
             patch.object(kori.taller, 'capacidades', return_value={'keyring': False}), \
             patch.dict(kori.os.environ, {}, clear=True):
            kori.Manejador._guardar_config(manejador, {'compatible_url': 'https://nuevo.example/v1',
                                                       'api_key_compatible': 'nueva',
                                                       'guardar_clave_compatible': False})
            datos = guardar.call_args.args[1]
            self.assertEqual(datos['compatible']['url'], 'https://nuevo.example/v1')
            self.assertEqual(datos['compatible']['api_key'], 'nueva')
            manejador._json.assert_called_once()

    def test_clave_entorno_impide_cambiar_url(self):
        with patch.object(kori, 'leer_json', return_value=self.cfg), \
             patch.object(kori, 'api_key_compatible', return_value='secreto'), \
             patch.dict(kori.os.environ, {'KORI_OPENAI_COMPAT_API_KEY': 'secreto'}):
            with self.assertRaisesRegex(kori.ErrorHerramienta, 'entorno'):
                kori.Manejador._guardar_config(MagicMock(), {'compatible_url': 'https://nuevo.example/v1', 'api_key_compatible': 'nueva'})


class ConfiguracionEfectosTests(unittest.TestCase):
    def setUp(self):
        self.cfg = {'compatible': {'url': 'https://antiguo.example/v1', 'modelo': 'ejemplo', 'api_key': ''}}

    def test_config_invalida_no_modifica_keyring_ni_detiene_conversacion(self):
        import sys
        keyring = MagicMock()
        conv = MagicMock()
        for datos in ({'api_key': 'nueva', 'guardar_clave_segura': True, 'idioma_respuesta': 'invalido'},
                      {'api_key_compatible': 'nueva', 'guardar_clave_compatible': True,
                       'proyecto_activo': 'inexistente'},
                      {'sin_internet': True, 'permisos': 'invalido'}):
            with self.subTest(datos=datos), patch.dict(sys.modules, {'keyring': keyring}), \
                 patch.object(kori, 'leer_json', return_value=self.cfg), \
                 patch.object(kori, 'proyectos', return_value=[]), \
                 patch.object(kori, 'CONV', conv), patch.object(kori, 'auditar') as auditar, \
                 patch.object(kori, 'guardar_json') as guardar:
                with self.assertRaises(kori.ErrorHerramienta):
                    kori.Manejador._guardar_config(MagicMock(), datos)
                keyring.set_password.assert_not_called()
                keyring.delete_password.assert_not_called()
                conv.detener.set.assert_not_called()
                auditar.assert_not_called()
                guardar.assert_not_called()

    def test_bitacora_fallida_no_modifica_keyring(self):
        import sys
        keyring = MagicMock()
        with patch.dict(sys.modules, {'keyring': keyring}), \
             patch.object(kori, 'leer_json', return_value=self.cfg), \
             patch.object(kori, 'auditar', side_effect=kori.ErrorHerramienta('fallo bitácora')), \
             patch.object(kori, 'guardar_json') as guardar:
            with self.assertRaises(kori.ErrorHerramienta):
                kori.Manejador._guardar_config(MagicMock(), {'api_key': 'nueva', 'guardar_clave_segura': True})
            keyring.set_password.assert_not_called()
            guardar.assert_not_called()

    def test_no_mezclar_url_y_clave_en_keyring(self):
        import sys
        keyring = MagicMock()
        with patch.dict(sys.modules, {'keyring': keyring}), \
             patch.object(kori, 'leer_json', return_value=self.cfg), \
             patch.object(kori, 'api_key_compatible', return_value=''), \
             patch.object(kori, 'auditar') as auditar, patch.object(kori, 'guardar_json') as guardar:
            with self.assertRaisesRegex(kori.ErrorHerramienta, 'guarda la URL sin clave'):
                kori.Manejador._guardar_config(MagicMock(), {'compatible_url': 'https://nuevo.example/v1',
                    'api_key_compatible': 'nueva', 'guardar_clave_compatible': True})
            keyring.set_password.assert_not_called()
            auditar.assert_not_called()
            guardar.assert_not_called()

    def test_cambio_proveedor_seguro_en_tres_pasos(self):
        import sys
        import tempfile
        from pathlib import Path
        claves = {'api-compatible': 'anterior'}
        keyring = MagicMock()
        keyring.get_password.side_effect = lambda servicio, usuario: claves.get(usuario)
        keyring.set_password.side_effect = lambda servicio, usuario, clave: claves.__setitem__(usuario, clave)
        keyring.delete_password.side_effect = lambda servicio, usuario: claves.pop(usuario, None)
        with tempfile.TemporaryDirectory() as carpeta, patch.object(kori, 'DATA', Path(carpeta)), \
             patch.dict(sys.modules, {'keyring': keyring}), patch.dict(kori.os.environ, {}, clear=True), \
             patch.object(kori.taller, 'capacidades', return_value={'keyring': True}), \
             patch.object(kori, 'auditar'):
            kori.guardar_json('config.json', self.cfg)
            manejador = MagicMock()
            kori.Manejador._guardar_config(manejador, {'api_key_compatible': '', 'quitar_clave_compatible': True})
            self.assertEqual(kori.api_key_compatible(), '')
            kori.Manejador._guardar_config(manejador, {'compatible_url': 'https://nuevo.example/v1'})
            self.assertEqual(kori.config()['compatible']['url'], 'https://nuevo.example/v1')
            kori.Manejador._guardar_config(manejador, {'api_key_compatible': 'nueva', 'guardar_clave_compatible': True})
            self.assertEqual(kori.api_key_compatible(), 'nueva')
            self.assertEqual(kori.config()['compatible']['api_key'], '')

    def test_configuraciones_api_se_serializan(self):
        import threading
        entro = threading.Event()
        liberar = threading.Event()
        segundo_entro = threading.Event()
        resultados = []
        def interior(_self, datos):
            if datos['id'] == 1:
                entro.set()
                if not liberar.wait(3):
                    raise TimeoutError('La prueba no liberó el bloqueo')
            else:
                segundo_entro.set()
            resultados.append(datos['id'])
        def ejecutar(numero):
            kori.Manejador._guardar_config(MagicMock(), {'id': numero})
        with patch.object(kori.Manejador, '_guardar_config_bajo_lock', new=interior):
            primero = threading.Thread(target=ejecutar, args=(1,))
            segundo = threading.Thread(target=ejecutar, args=(2,))
            primero.start()
            try:
                self.assertTrue(entro.wait(2))
                segundo.start()
                self.assertFalse(segundo_entro.wait(0.1))
            finally:
                liberar.set()
                primero.join(3)
                if segundo.ident:
                    segundo.join(3)
            self.assertFalse(primero.is_alive())
            self.assertFalse(segundo.is_alive())
            self.assertEqual(resultados, [1, 2])
