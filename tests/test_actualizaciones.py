"""Pruebas del verificador de actualizaciones (sin red)."""
import unittest
from unittest.mock import patch

import actualizaciones


class PruebasActualizaciones(unittest.TestCase):
    def setUp(self):
        # Cada prueba parte de una caché limpia y sin hilo de fondo.
        actualizaciones._cache.update(ts=0.0, en_curso=False,
                                      dato={"disponible": None, "actual": actualizaciones.VERSION,
                                            "ultima": "", "url": ""})

    def tearDown(self):
        actualizaciones._cache.update(ts=0.0, en_curso=False)

    def test_comparador_versiones(self):
        self.assertIs(actualizaciones._comparar('1.0.5', '1.0.6'), True)
        self.assertIs(actualizaciones._comparar('1.1.0', '1.0.9'), False)
        self.assertIsNone(actualizaciones._comparar('1.0.5', '1.0.5'))
        self.assertIsNone(actualizaciones._comparar('1.0.5', 'v?'))
        self.assertIs(actualizaciones._comparar('1.0', '1.0.1'), True)
        self.assertIs(actualizaciones._comparar('1.0.5', '2.0'), True)

    def test_consulta_red_parsea_version(self):
        with patch.object(actualizaciones, '_consultar', return_value={
                'disponible': True, 'actual': '1.0.5', 'ultima': 'v1.1.0', 'url': 'https://github.com/x'}):
            estado = actualizaciones.estado(forzar=True)
        self.assertIs(estado['disponible'], True)
        self.assertEqual(estado['ultima'], 'v1.1.0')

    def test_sin_red_devuelve_neutro(self):
        with patch.object(actualizaciones, '_consultar', return_value={
                'disponible': None, 'actual': actualizaciones.VERSION, 'ultima': '', 'url': ''}):
            estado = actualizaciones.estado(forzar=True)
        self.assertIsNone(estado['disponible'])
        self.assertEqual(estado['ultima'], '')

    def test_cache_no_vuelve_a_consultar(self):
        consultas = []
        def falso():
            consultas.append(1)
            return {'disponible': False, 'actual': actualizaciones.VERSION, 'ultima': 'v1.0.5', 'url': ''}
        with patch.object(actualizaciones, '_consultar', side_effect=falso):
            actualizaciones.estado(forzar=True)
            primera = actualizaciones.estado()   # caché fresca: no lanza hilo nuevo
        self.assertEqual(len(consultas), 1)
        self.assertIs(primera['disponible'], False)

    def test_apagado_por_entorno(self):
        with patch.dict('os.environ', {'KORI_SIN_ACTUALIZACIONES': '1'}), \
             patch.object(actualizaciones, '_consultar') as falso:
            estado = actualizaciones.estado(forzar=True)
            falso.assert_not_called()
        self.assertIsNone(estado['disponible'])

    def test_estado_api_devuelve_campos_completos(self):
        estado = actualizaciones.estado()
        self.assertEqual(set(estado), {'disponible', 'actual', 'ultima', 'url'})


if __name__ == '__main__':
    unittest.main()
