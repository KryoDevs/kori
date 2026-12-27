"""Pruebas del verificador y del actualizador (sin red)."""
import io
import os
import tempfile
import unittest
import zipfile
from pathlib import Path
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


def _zip_paquete(nombres):
    bufer = io.BytesIO()
    with zipfile.ZipFile(bufer, 'w') as paquete:
        for nombre, contenido in nombres.items():
            paquete.writestr(nombre, contenido)
    return bufer.getvalue()


CONSULTA_FALSA = {'disponible': True, 'actual': actualizaciones.VERSION, 'ultima': 'v9.9.9', 'url': ''}


class PruebasActualizador(unittest.TestCase):
    def setUp(self):
        self.datos = Path(tempfile.mkdtemp(prefix='kori_act_datos_'))
        self.app = Path(tempfile.mkdtemp(prefix='kori_act_app_'))
        actualizaciones._desc.update(estado='inactivo', fase='', version='', bytes=0,
                                     total=0, error='', listo=False, ts=0.0)

    def tearDown(self):
        import shutil
        shutil.rmtree(self.datos, ignore_errors=True)
        shutil.rmtree(self.app, ignore_errors=True)

    def test_url_zip_valida_etiquetas(self):
        self.assertTrue(actualizaciones._url_zip('v1.0.6').endswith('/tags/v1.0.6'))
        self.assertTrue(actualizaciones._url_zip('1.0.6').endswith('/tags/v1.0.6'))
        for mala in ('v1..2', '../../etc/passwd', 'v1.0.6 extra', '', 'main'):
            with self.assertRaises(actualizaciones.ErrorActualizacion):
                actualizaciones._url_zip(mala)

    def test_descargar_deja_etapa_y_registro(self):
        paquete = _zip_paquete({'kori-9.9.9/kori.py': "VERSION = '9.9.9'\n",
                                'kori-9.9.9/static/app.js': '// nueva\n',
                                'kori-9.9.9/data/no_tocar.txt': 'x' * 200})
        with patch.object(actualizaciones, '_consultar', return_value=dict(CONSULTA_FALSA)):
            registro = actualizaciones.descargar(self.datos, descargador=lambda url: iter([paquete]))
        self.assertEqual(registro['a'], 'v9.9.9')
        self.assertEqual(registro['estado'], 'lista')
        etapa = self.datos / 'actualizaciones' / 'version-9.9.9'
        self.assertTrue((etapa / 'kori-9.9.9' / 'kori.py').is_file())
        self.assertFalse((self.datos / 'actualizaciones' / 'paquete.zip.part').exists())
        self.assertTrue(actualizaciones.descarga_estado()['listo'])
        listada = actualizaciones.descarga_listada(self.datos)
        self.assertEqual(listada['a'], 'v9.9.9')
        self.assertIn('sha256', registro)

    def test_extraer_acepta_ruta_en_texto(self):
        paquete = _zip_paquete({'kori-9.9.9/kori.py': "VERSION = '9.9.9'\n"})
        destino = self.datos / 'extraido-texto'
        actualizaciones._extraer_zip_seguro(io.BytesIO(paquete), str(destino))
        self.assertTrue((destino / 'kori-9.9.9' / 'kori.py').is_file())

    def test_descargar_sin_releases(self):
        with patch.object(actualizaciones, '_consultar', return_value={
                'disponible': None, 'actual': actualizaciones.VERSION, 'ultima': '', 'url': ''}):
            with self.assertRaises(actualizaciones.ErrorActualizacion) as ctx:
                actualizaciones.descargar(self.datos, descargador=lambda url: iter([b'x']))
        self.assertIn('No hay ninguna versión publicada', str(ctx.exception))
        self.assertEqual(actualizaciones.descarga_estado()['estado'], 'error')

    def test_zip_con_ruta_peligrosa_no_se_desempaqueta(self):
        paquete = _zip_paquete({'kori-9.9.9/kori.py': 'ok\n', '../malo.txt': 'travesura\n'})
        with patch.object(actualizaciones, '_consultar', return_value=dict(CONSULTA_FALSA)):
            with self.assertRaises(actualizaciones.ErrorActualizacion):
                actualizaciones.descargar(self.datos, descargador=lambda url: iter([paquete]))
        self.assertFalse((self.datos.parent / 'malo.txt').exists())
        self.assertFalse((self.datos / 'actualizaciones' / 'version-9.9.9').exists())

    def test_descargar_apagado_por_entorno(self):
        with patch.dict('os.environ', {'KORI_SIN_ACTUALIZACIONES': '1'}):
            with self.assertRaises(actualizaciones.ErrorActualizacion):
                actualizaciones.descargar_en_hilo(self.datos)
            with self.assertRaises(actualizaciones.ErrorActualizacion):
                actualizaciones.aplicar(self.datos)

    def test_descargar_en_hilo_no_duplica(self):
        lanzados = []
        def falso_hilo(*_a):
            lanzados.append(1)
        with patch.object(actualizaciones, '_descarga_hilo', side_effect=falso_hilo):
            actualizaciones.descargar_en_hilo(self.datos, 'v9.9.9')
            segunda = actualizaciones.descargar_en_hilo(self.datos, 'v9.9.9')
        self.assertEqual(lanzados.count(1), 1)
        self.assertEqual(segunda['estado'], 'en_curso')

    def test_copiar_paquete_exclusiones_y_respaldo(self):
        app = self.app
        (app / 'kori.py').write_text('VIEJO\n', encoding='utf-8')
        (app / 'static').mkdir()
        (app / 'static' / 'app.js').write_text('// viejo\n', encoding='utf-8')
        (app / 'data').mkdir()
        (app / 'data' / 'misdatos.json').write_text('{}', encoding='utf-8')
        etapa = self.datos / 'etapa'
        paquete = etapa / 'kori-9.9.9'
        for rel, texto in {'kori.py': 'NUEVO\n', 'static/app.js': '// nuevo\n',
                           'nueva.py': 'x\n', 'data/secreto.txt': 'no\n',
                           'node_modules/x.js': 'no\n', '.git/HEAD': 'no\n',
                           '__pycache__/a.pyc': 'no\n'}.items():
            ruta = paquete / rel
            ruta.parent.mkdir(parents=True, exist_ok=True)
            ruta.write_text(texto, encoding='utf-8')
        resultado = actualizaciones.copiar_paquete(etapa, app)
        self.assertEqual(len(resultado['reemplazados']), 2)
        self.assertEqual((app / 'kori.py').read_text('utf-8'), 'NUEVO\n')
        self.assertEqual((app / 'static' / 'app.js').read_text('utf-8'), '// nuevo\n')
        self.assertTrue((app / 'nueva.py').is_file())
        self.assertEqual((app / 'data' / 'misdatos.json').read_text('utf-8'), '{}')
        for ajeno in ('node_modules', '.git', '__pycache__', 'data/secreto.txt'):
            self.assertFalse((app / ajeno).exists(), ajeno)
        self.assertEqual((app / 'data' / 'actualizaciones' / 'respaldo' / 'kori.py').read_text('utf-8'), 'VIEJO\n')

    def test_deshacer_respaldo_restaura(self):
        app = self.app
        (app / 'kori.py').write_text('VIEJO\n', encoding='utf-8')
        etapa = self.datos / 'etapa' / 'paquete'
        etapa.mkdir(parents=True)
        (etapa / 'kori.py').write_text('NUEVO\n', encoding='utf-8')
        actualizaciones.copiar_paquete(etapa, app)
        resultado = actualizaciones.deshacer_respaldo(app)
        self.assertGreaterEqual(resultado['restaurados'], 1)
        self.assertEqual((app / 'kori.py').read_text('utf-8'), 'VIEJO\n')

    def test_aplicar_requiere_descarga_listada(self):
        with self.assertRaises(actualizaciones.ErrorActualizacion):
            actualizaciones.aplicar(self.datos)

    def test_aplicar_rechaza_version_antigua(self):
        registro = {'de': actualizaciones.VERSION, 'a': 'v0.9.0', 'estado': 'lista'}
        actualizaciones._guardar_registro(self.datos, registro)
        with self.assertRaises(actualizaciones.ErrorActualizacion) as ctx:
            actualizaciones.aplicar(self.datos)
        self.assertIn('no es más nueva', str(ctx.exception))

    def test_aplicar_lanza_proceso_desacoplado(self):
        etapa = self.datos / 'actualizaciones' / 'version-9.9.9' / 'kori-9.9.9'
        etapa.mkdir(parents=True)
        (etapa / 'kori.py').write_text('V = 9.9.9\n', encoding='utf-8')
        actualizaciones._guardar_registro(self.datos, {
            'de': actualizaciones.VERSION, 'a': 'v9.9.9', 'estado': 'lista'})
        with patch.object(actualizaciones.subprocess, 'Popen') as falso:
            resultado = actualizaciones.aplicar(self.datos, pid=1234)
        self.assertTrue(resultado['iniciado'])
        self.assertEqual(resultado['version'], 'v9.9.9')
        comando = falso.call_args[0][0]
        self.assertIn('aplicar', comando)
        self.assertIn('1234', comando)
        self.assertEqual(actualizaciones.descarga_listada(self.datos)['estado'], 'aplicando')

    def test_pid_vivo(self):
        if os.name == 'nt':
            self.skipTest('verificación por tasklist solo se prueba en POSIX')
        self.assertTrue(actualizaciones._pid_vivo(os.getpid()))
        self.assertFalse(actualizaciones._pid_vivo(99999999))
        self.assertFalse(actualizaciones._pid_vivo(0))


if __name__ == '__main__':
    unittest.main()
