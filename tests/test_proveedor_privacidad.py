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
