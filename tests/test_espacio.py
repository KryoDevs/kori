"""Pruebas de espacios de trabajo."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import kori
import espacio


class PruebasEspacio(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='kori_espacio_')
        self.dir = Path(self.tmp.name)
        self.datos = patch.object(kori, 'DATA', self.dir / 'data')
        self.datos.start()
        kori.preparar_datos()
        self.carpeta = self.dir / 'proyecto'
        self.carpeta.mkdir()

    def tearDown(self):
        self.datos.stop()
        self.tmp.cleanup()

    def test_crear_y_listar(self):
        creado = espacio.crear(kori.DATA, 'Portafolio', str(self.carpeta), 'web personal')
        lista, activo = espacio.listar(kori.DATA)
        self.assertEqual([e['id'] for e in lista], [creado['id']])
        self.assertEqual(activo, creado['id'])   # el primero queda activo
        self.assertEqual(creado['carpeta'], str(self.carpeta.resolve()))

    def test_crear_validaciones(self):
        with self.assertRaises(espacio.ErrorEspacio):
            espacio.crear(kori.DATA, '')
        with self.assertRaises(espacio.ErrorEspacio):
            espacio.crear(kori.DATA, 'a' * (espacio.MAX_NOMBRE + 1))
        espacio.crear(kori.DATA, 'Uno')
        with self.assertRaises(espacio.ErrorEspacio):
            espacio.crear(kori.DATA, 'uno')   # duplicado, sin distinción de caja
        with self.assertRaises(espacio.ErrorEspacio):
            espacio.crear(kori.DATA, 'Con carpeta', str(self.dir / 'no-existe'))

    def test_fijar_y_contexto(self):
        espacio.crear(kori.DATA, 'Tesis', str(self.carpeta))
        espacio.fijar(kori.DATA, '')
        self.assertIsNone(espacio.activo(kori.DATA))
        espacio.fijar(kori.DATA, 'tesis')   # por nombre, sin distinción de caja
        ctx = espacio.contexto(kori.DATA, '')
        self.assertEqual(ctx['nombre'], 'Tesis')
        self.assertTrue(ctx['carpeta_existe'])
        with self.assertRaises(espacio.ErrorEspacio):
            espacio.contexto(kori.DATA, 'inexistente')

    def test_notas_y_conectores(self):
        e = espacio.crear(kori.DATA, 'Proyecto IA')
        espacio.guardar_notas(kori.DATA, e['id'], 'Contexto: pipeline RAG local')
        self.assertIn('RAG', espacio.contexto(kori.DATA, e['id'])['notas'])
        espacio.agregar_conector(kori.DATA, e['id'], 'spotify')
        espacio.agregar_conector(kori.DATA, e['id'], 'spotify')   # idempotente
        self.assertEqual(espacio.contexto(kori.DATA, e['id'])['conectores'], ['spotify'])
        espacio.quitar_conector(kori.DATA, e['id'], 'spotify')
        self.assertEqual(espacio.contexto(kori.DATA, e['id'])['conectores'], [])

    def test_notas_limite(self):
        e = espacio.crear(kori.DATA, 'Límite')
        with self.assertRaises(espacio.ErrorEspacio):
            espacio.guardar_notas(kori.DATA, e['id'], 'x' * (espacio.MAX_NOTAS + 1))

    def test_eliminar_limpia_activo(self):
        e = espacio.crear(kori.DATA, 'Temporal')
        espacio.eliminar(kori.DATA, e['id'])
        lista, activo = espacio.listar(kori.DATA)
        self.assertEqual(lista, [])
        self.assertEqual(activo, '')

    def test_archivo_corrupto_se_recupera(self):
        espacio.crear(kori.DATA, 'Sobrevive')
        (kori.DATA / 'espacios.json').write_text('{mal json', encoding='utf-8')
        lista, _ = espacio.listar(kori.DATA)
        self.assertEqual(lista, [])
        espacio.crear(kori.DATA, 'Nuevo')
        self.assertEqual([x['nombre'] for x in espacio.listar(kori.DATA)[0]], ['Nuevo'])


if __name__ == '__main__':
    unittest.main()
