"""Diagnóstico de catálogos sin solicitudes reales ni inferencia."""
import io
import json
import unittest
import urllib.error

import diagnostico_ia


class DiagnosticoIATests(unittest.TestCase):
    def abrir_catalogo(self, dato):
        def abrir(req, timeout):
            self.solicitudes.append((req.full_url, req.get_method(), req.get_header('Authorization'), timeout))
            return io.BytesIO(json.dumps(dato).encode())
        return abrir

    def setUp(self):
        self.solicitudes = []

    def compatible(self, dato, modelo='openrouter/free', base='https://openrouter.ai/api/v1', clave='clave'):
        return diagnostico_ia.probar_compatible(base_url=base, modelo=modelo, clave=clave,
                                                 sin_internet=False, abrir=self.abrir_catalogo(dato))

    def test_encuentra_router_tras_los_primeros_200(self):
        catalogo = {'data': [{'id': f'modelo/{n}'} for n in range(350)] + [{'id': 'openrouter/free'}]}
        resultado = self.compatible(catalogo)
        self.assertTrue(resultado['ok'])
        self.assertTrue(resultado['modelo_disponible'])
        self.assertIn('openrouter/free', resultado['modelos'])
        self.assertLessEqual(len(resultado['modelos']), 200)
        self.assertIn('no verifica la clave', resultado['detalle'])
        self.assertEqual(self.solicitudes, [('https://openrouter.ai/api/v1/models', 'GET', 'Bearer clave', 8)])

    def test_router_ausente_muestra_advertencia_sin_afirmar_disponibilidad(self):
        resultado = self.compatible({'data': [{'id': 'modelo/otro'}]})
        self.assertTrue(resultado['conectado'])
        self.assertFalse(resultado['ok'])
        self.assertIsNone(resultado['modelo_disponible'])
        self.assertTrue(resultado['advertencia'])
        self.assertIn('no se han comprobado', resultado['detalle'].lower())
        self.assertNotIn('openrouter/free', resultado['modelos'])

    def test_otro_proveedor_u_otro_modelo_no_obtiene_excepcion(self):
        for modelo, base in [('openrouter/free', 'https://openrouter.ai.example/v1'),
                             ('openrouter/free', 'https://openrouter.ai/otra'),
                             ('modelo/inexistente', 'https://openrouter.ai/api/v1')]:
            with self.subTest(modelo=modelo, base=base):
                resultado = self.compatible({'data': []}, modelo=modelo, base=base)
                self.assertFalse(resultado['ok'])
                self.assertIs(resultado['modelo_disponible'], False)
                self.assertNotIn('advertencia', resultado)

    def test_errores_de_conexion_y_catalogo_malformado_no_se_ocultan(self):
        def rechazar(req, timeout):
            raise urllib.error.HTTPError(req.full_url, 401, 'Unauthorized', {}, io.BytesIO(b'{"error":"clave"}'))
        resultado = diagnostico_ia.probar_compatible(base_url='https://openrouter.ai/api/v1',
                      modelo='openrouter/free', clave='clave', sin_internet=False, abrir=rechazar)
        self.assertFalse(resultado['conectado'])
        self.assertIn('HTTP 401', resultado['detalle'])
        self.assertNotIn('advertencia', resultado)
        invalido = self.compatible({'data': 'incorrecto'})
        self.assertFalse(invalido['ok'])
        self.assertNotIn('advertencia', invalido)

    def test_modelos_locales_y_anthropic_tambien_buscan_en_catalogo_completo(self):
        locales = {'models': [{'name': f'local{n}'} for n in range(300)] + [{'name': 'qwen:latest'}]}
        local = diagnostico_ia.probar_ollama(url='http://localhost:11434', modelo='qwen', sin_internet=True,
                                             abrir=self.abrir_catalogo(locales))
        self.assertTrue(local['modelo_disponible'])
        nube = {'data': [{'id': f'claude-{n}'} for n in range(300)] + [{'id': 'claude-final'}]}
        resultado = diagnostico_ia.probar_anthropic(modelo='claude-final', clave='clave', sin_internet=False,
                                                    abrir=self.abrir_catalogo(nube))
        self.assertTrue(resultado['modelo_disponible'])
        self.assertLessEqual(len(resultado['modelos']), 200)

    def test_openrouter_sin_clave_advertencia_y_lista_gratuitos_primero(self):
        catalogo = {'data': [{'id': f'pago/{n}'} for n in range(300)] +
                    [{'id': 'ejemplo/modelo:free'}, {'id': 'openrouter/free'}]}
        resultado = self.compatible(catalogo, clave='')
        self.assertFalse(resultado['ok'])
        self.assertTrue(resultado['advertencia'])
        self.assertIn('falta una API key', resultado['detalle'])
        self.assertIn('ejemplo/modelo:free', resultado['modelos'])
        self.assertLessEqual(len(resultado['modelos']), 200)
        self.assertFalse(resultado['clave_enviada'])

    def test_catalogo_local_no_exige_clave(self):
        resultado = self.compatible({'data': [{'id': 'local'}]}, modelo='local',
                                    base='http://localhost:1234/v1', clave='')
        self.assertTrue(resultado['ok'])
        self.assertFalse(resultado['clave_enviada'])

    def test_limite_de_respuesta_y_sin_internet_siguen_en_vigor(self):
        resultado = self.compatible({'data': [{'id': 'x' * 1000}] * 5100})
        self.assertFalse(resultado['ok'])
        self.assertIn('límite de 5 MB', resultado['detalle'])
        bloqueado = diagnostico_ia.probar_compatible(base_url='https://openrouter.ai/api/v1',
                     modelo='openrouter/free', clave='clave', sin_internet=True, abrir=self.abrir_catalogo({}))
        self.assertFalse(bloqueado['conectado'])
        self.assertIn('sin internet', bloqueado['detalle'].lower())
        self.assertEqual(len(self.solicitudes), 1)


if __name__ == '__main__':
    unittest.main()
