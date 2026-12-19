import unittest
from unittest.mock import patch
import diagnostico_sistema
import kori


class DiagnosticoSistemaTests(unittest.TestCase):
    def test_resumen_solo_datos_acotados(self):
        resultado = diagnostico_sistema.resumen(lambda: (2**30, 4 * 2**30, 75))
        self.assertEqual(resultado['datos']['memoria']['porcentaje_usado'], 75)
        self.assertIsNotNone(resultado['datos']['disco_usuario'])
        self.assertNotIn('ruta', str(resultado).lower())
        self.assertNotIn('usuario', resultado['datos']['sistema'])
        self.assertIn('no revisa archivos', resultado['limites'])

    def test_error_parcial_no_revela_rutas(self):
        with patch('diagnostico_sistema.shutil.disk_usage', side_effect=OSError('/ruta/privada')):
            resultado = diagnostico_sistema.resumen(lambda: None)
        self.assertIsNone(resultado['datos']['memoria'])
        self.assertIsNone(resultado['datos']['disco_usuario'])
        self.assertEqual(len(resultado['avisos']), 2)
        self.assertNotIn('/ruta/privada', str(resultado))


class ReconocimientoPruebasFlujoTests(unittest.TestCase):
    def test_comandos_reconocidos(self):
        for cmd in ('pytest -q', 'python -m pytest -q', 'python -m compileall -q src',
                    'python -m unittest discover -s tests -v', 'npm test',
                    'pnpm run test', 'dotnet test', 'go test ./...', 'ruff check .'):
            with self.subTest(cmd=cmd):
                self.assertTrue(kori._es_comando_prueba(cmd))

    def test_no_reconocer_comandos_compuestos_o_menciones(self):
        for cmd in ('echo pytest', 'rm -rf carpeta; pytest', 'pytest && echo mal',
                    'pytest | otro', 'pytest > salida', 'pytest `comando`',
                    'pytest $(comando)', 'pytest\necho malo', 'pytest;echo malo',
                    'pytest-malicioso', 'npm test:otro', 'python -m unittest && echo malo'):
            with self.subTest(cmd=cmd):
                self.assertFalse(kori._es_comando_prueba(cmd))
