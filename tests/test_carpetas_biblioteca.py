"""Importación de carpetas: rutas como etiquetas, sin escritura ni ejecución."""
import base64
import tempfile
import unittest
from pathlib import Path

import taller


class CarpetasBibliotecaTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.t = taller.Taller(self.tmp.name)

    def subir(self, nombre, ruta, contenido):
        return self.t.accion({'accion': 'adjuntar_archivo', 'nombre': nombre,
                              'ruta_relativa': ruta,
                              'datos': base64.b64encode(contenido).decode('ascii')})

    def test_importar_codigo_y_buscar_con_ruta(self):
        r = self.subir('router.py', 'Proyecto/src/router.py', b'def autenticacion():\n    return 42\n')
        self.assertEqual(r['nombre'], 'Proyecto/src/router.py')
        resultados = self.t.accion({'accion': 'buscar_archivos', 'consulta': 'autenticacion'})['resultados']
        self.assertTrue(any(x['archivo'] == 'Proyecto/src/router.py' for x in resultados))
        self.assertFalse((Path(self.tmp.name) / 'Proyecto').exists())
        contexto, _, _ = self.t.contexto_chat([r['id']])
        self.assertIn('autenticacion', contexto)

    def test_rutas_maliciosas_y_binarios_rechazados(self):
        for ruta in ('../router.py', '/router.py', 'C:/router.py', 'x/../router.py', 'x/otro.py', 'x\\router.py'):
            with self.subTest(ruta=ruta), self.assertRaises(ValueError):
                self.subir('router.py', ruta, b'contenido')
        with self.assertRaises(ValueError):
            self.subir('app.exe', 'proyecto/app.exe', b'MZ fake')
        self.assertEqual(self.t.accion({'accion': 'listar_archivos'})['total'], 0)

    def test_rutas_distinguen_nombres_iguales(self):
        a = self.subir('nota.txt', 'uno/nota.txt', b'contenido alfa')
        b = self.subir('nota.txt', 'dos/nota.txt', b'contenido beta')
        self.assertNotEqual(a['nombre'], b['nombre'])
        self.assertNotEqual(a['id'], b['id'])


if __name__ == '__main__':
    unittest.main()
