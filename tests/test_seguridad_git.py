"""Regresiones de Git con repositorios temporales, sin ejecutar proyectos del usuario."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import kori
import politica_permisos
from errores import ErrorHerramienta


class SeguridadGitTests(unittest.TestCase):
    def test_politica_requiere_confirmacion_y_bloquea_perfiles_y_sin_internet(self):
        self.assertTrue(kori.necesita_confirmacion('estado_git', {'detalle': 'resumen'}))
        for perfil, sin_internet in [('lectura', False), ('documentos', False), ('desarrollo', True)]:
            with self.subTest(perfil=perfil, sin_internet=sin_internet), self.assertRaises(ErrorHerramienta):
                politica_permisos.validar('estado_git', {}, perfil=perfil, sin_internet=sin_internet,
                                          catalogo=kori.HERRAMIENTAS, confirmables=kori.REQUIEREN_CONFIRMACION,
                                          cambian_tareas=kori.CAMBIAN_TAREAS)
        politica_permisos.validar('estado_git', {}, perfil='desarrollo', sin_internet=False,
                                  catalogo=kori.HERRAMIENTAS, confirmables=kori.REQUIEREN_CONFIRMACION,
                                  cambian_tareas=kori.CAMBIAN_TAREAS)
        with patch.object(kori, '_flujo_actual', return_value={'fase': 'plan'}), self.assertRaisesRegex(ErrorHerramienta, 'fuera del flujo'):
            kori.validar_flujo_herramienta('estado_git', {})

    def test_vista_previa_y_sello_quedan_vinculados_a_carpeta(self):
        with tempfile.TemporaryDirectory() as d:
            ruta_a, ruta_b = Path(d) / 'a', Path(d) / 'b'
            ruta_a.mkdir()
            ruta_b.mkdir()
            proyecto = {'id': 'prueba', 'nombre': 'Proyecto'}
            datos_a, datos_b = (proyecto, ruta_a, ruta_a), (proyecto, ruta_b, ruta_b)
            with patch.object(kori, 'ruta_en_proyecto', side_effect=[datos_a, datos_a, datos_b]):
                vista = kori.detalle_confirmacion('estado_git', {})
                sello_a = kori.sello_aprobacion('estado_git', {})
                sello_b = kori.sello_aprobacion('estado_git', {})
            self.assertEqual(vista['carpeta'], str(ruta_a))
            self.assertIn('filtros', vista['aviso'])
            self.assertNotEqual(sello_a, sello_b)

    def test_invocacion_restringe_opciones_y_entorno_heredado(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as carpeta:
            base = Path(carpeta)
            (base / '.git').mkdir()
            (base / 'ejemplo.txt').write_text('ejemplo', encoding='utf-8')
            proyecto = {'id': 'p', 'nombre': 'Prueba'}
            with patch.object(kori, 'ruta_en_proyecto', side_effect=lambda _p, r: (proyecto, base, base / r)), \
                    patch.object(kori.shutil, 'which', return_value='git'), \
                    patch.dict(os.environ, {'GIT_DIR': 'otra-ruta', 'GIT_CONFIG_COUNT': '1'}), \
                    patch.object(kori.subprocess, 'run', return_value=SimpleNamespace(returncode=0, stdout=b'', stderr=b'')) as ejecutar:
                kori.h_estado_git({'detalle': 'diff', 'archivo': 'ejemplo.txt'})
            args, opciones = ejecutar.call_args
            self.assertIn('--literal-pathspecs', args[0])
            self.assertIn('core.fsmonitor=false', args[0])
            self.assertIn('--no-ext-diff', args[0])
            self.assertIn('--no-textconv', args[0])
            self.assertNotIn('GIT_DIR', opciones['env'])
            self.assertNotIn('GIT_CONFIG_COUNT', opciones['env'])
            self.assertEqual(opciones['env']['GIT_CONFIG_GLOBAL'], os.devnull)
            self.assertEqual(opciones['env']['GIT_CONFIG_NOSYSTEM'], '1')

    def test_diff_exige_archivo_y_bloquea_rutas_sensibles(self):
        with tempfile.TemporaryDirectory() as carpeta:
            base = Path(carpeta)
            (base / '.git').mkdir()
            (base / '.env').write_text('secreto', encoding='utf-8')
            (base / '.privado').mkdir()
            (base / '.privado' / 'datos.txt').write_text('secreto', encoding='utf-8')
            proyecto = {'id': 'p', 'nombre': 'Prueba'}
            with patch.object(kori, 'ruta_en_proyecto', side_effect=lambda _p, r: (proyecto, base, base / r)), \
                    patch.object(kori.shutil, 'which', return_value='git'), \
                    patch.object(kori.subprocess, 'run') as ejecutar:
                for args in ({'detalle': 'diff'}, {'detalle': 'diff', 'archivo': '.env'},
                             {'detalle': 'diff', 'archivo': '.privado/datos.txt'},
                             {'detalle': 'diff', 'archivo': '.privado'}):
                    with self.subTest(args=args), self.assertRaises(kori.ErrorHerramienta):
                        kori.h_estado_git(args)
                ejecutar.assert_not_called()

    def test_errores_git_no_se_presentan_como_resultados_validos_ni_filtran_stderr(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as carpeta:
            base = Path(carpeta)
            (base / '.git').mkdir()
            (base / 'ejemplo.txt').write_text('ejemplo', encoding='utf-8')
            proyecto = {'id': 'p', 'nombre': 'Prueba'}
            fallo = SimpleNamespace(returncode=128, stdout=b'', stderr=b'credencial-ficticia')
            with patch.object(kori, 'ruta_en_proyecto', side_effect=lambda _p, r: (proyecto, base, base / r)), \
                    patch.object(kori.shutil, 'which', return_value='git'), \
                    patch.object(kori.subprocess, 'run', return_value=fallo):
                for args in ({'detalle': 'resumen'}, {'detalle': 'diff', 'archivo': 'ejemplo.txt'},
                             {'detalle': 'ramas'}):
                    with self.subTest(args=args), self.assertRaises(ErrorHerramienta) as error:
                        kori.h_estado_git(args)
                    self.assertNotIn('credencial-ficticia', str(error.exception))
                historial = kori.h_estado_git({'detalle': 'log'})
                self.assertIn('no verificado', historial)
                self.assertNotIn('credencial-ficticia', historial)

    def test_timeout_git_no_muestra_detalles_de_la_excepcion(self):
        with tempfile.TemporaryDirectory() as carpeta:
            base = Path(carpeta)
            (base / '.git').mkdir()
            proyecto = {'id': 'p', 'nombre': 'Prueba'}
            with patch.object(kori, 'ruta_en_proyecto', return_value=(proyecto, base, base)), \
                    patch.object(kori.shutil, 'which', return_value='git'), \
                    patch.object(kori.subprocess, 'run', side_effect=subprocess.TimeoutExpired('secreto-ficticio', 20)):
                with self.assertRaises(ErrorHerramienta) as error:
                    kori.h_estado_git({'detalle': 'resumen'})
                self.assertNotIn('secreto-ficticio', str(error.exception))
                self.assertIn('No se pudo completar', str(error.exception))

    @unittest.skipUnless(shutil.which('git') and os.name != 'nt', 'Requiere Git y nombres POSIX')
    def test_diff_trata_nombre_pathspec_como_literal_sin_exponer_otros_archivos(self):
        with tempfile.TemporaryDirectory(prefix='kori_git_literal_') as carpeta:
            base = Path(carpeta)
            entorno = {k: v for k, v in os.environ.items() if not k.upper().startswith('GIT_')}
            entorno.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT='0')
            def git(*args):
                subprocess.run([shutil.which('git'), '-C', carpeta, *args], env=entorno, check=True,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            git('init', '-q')
            git('config', 'user.name', 'Prueba')
            git('config', 'user.email', 'prueba@example.invalid')
            nombre = ':(glob)**'
            (base / nombre).write_text('original\n', encoding='utf-8')
            (base / '.env').write_text('original\n', encoding='utf-8')
            git('add', '--all')
            git('commit', '-qm', 'inicio temporal')
            (base / nombre).write_text('cambio-autorizado\n', encoding='utf-8')
            (base / '.env').write_text('secreto-ficticio\n', encoding='utf-8')
            sin_literal = subprocess.run([shutil.which('git'), '-C', carpeta, 'diff', '--no-ext-diff',
                                          '--no-textconv', '--', nombre], env=entorno, check=True,
                                         stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            self.assertIn(b'secreto-ficticio', sin_literal.stdout)
            proyecto = {'id': 'p', 'nombre': 'Prueba'}
            with patch.object(kori, 'ruta_en_proyecto', side_effect=lambda _p, r: (proyecto, base, base / r)):
                diff = kori.h_estado_git({'detalle': 'diff', 'archivo': nombre})
            self.assertIn('cambio-autorizado', diff)
            self.assertNotIn('secreto-ficticio', diff)
            self.assertNotIn('.env', diff)

    @unittest.skipUnless(shutil.which('git'), 'Requiere Git instalado')
    def test_git_real_consulta_repo_temporal_en_plataformas_soportadas(self):
        with tempfile.TemporaryDirectory(prefix='kori_git_basico_') as carpeta:
            base = Path(carpeta)
            entorno = {k: v for k, v in os.environ.items() if not k.upper().startswith('GIT_')}
            entorno.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT='0')
            def git(*args):
                subprocess.run([shutil.which('git'), '-C', carpeta, *args], env=entorno, check=True,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            git('init', '-q')
            git('config', 'user.name', 'Prueba')
            git('config', 'user.email', 'prueba@example.invalid')
            (base / 'ejemplo.txt').write_text('antes\n', encoding='utf-8')
            git('add', 'ejemplo.txt')
            git('commit', '-qm', 'inicio temporal')
            git('remote', 'add', 'origin', 'https://usuario:clave@example.invalid/proyecto')
            (base / 'ejemplo.txt').write_text('despues modificado\n', encoding='utf-8')
            proyecto = {'id': 'p', 'nombre': 'Prueba'}
            with patch.object(kori, 'ruta_en_proyecto', side_effect=lambda _p, r: (proyecto, base, base / r)):
                salida = kori.h_estado_git({'detalle': 'resumen'})
                diff = kori.h_estado_git({'detalle': 'diff', 'archivo': 'ejemplo.txt'})
                ramas = kori.h_estado_git({'detalle': 'ramas'})
            self.assertIn('origin', ramas)
            self.assertNotIn('clave', ramas)
            self.assertNotIn('example.invalid', ramas)
            self.assertIn('ejemplo.txt', salida)
            self.assertIn('inicio temporal', salida)
            self.assertIn('+despues modificado', diff)

    @unittest.skipUnless(shutil.which('git'), 'Requiere Git instalado')
    def test_repositorio_sin_commits_informa_historial_no_verificado(self):
        with tempfile.TemporaryDirectory(prefix='kori_git_vacio_') as carpeta:
            base = Path(carpeta)
            entorno = {k: v for k, v in os.environ.items() if not k.upper().startswith('GIT_')}
            entorno.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT='0')
            subprocess.run([shutil.which('git'), '-C', carpeta, 'init', '-q'], env=entorno, check=True,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            proyecto = {'id': 'p', 'nombre': 'Prueba'}
            with patch.object(kori, 'ruta_en_proyecto', return_value=(proyecto, base, base)):
                resumen = kori.h_estado_git({'detalle': 'resumen'})
                historial = kori.h_estado_git({'detalle': 'log'})
            self.assertIn('Estado y rama', resumen)
            self.assertIn('historial no disponible o sin commits; no verificado', resumen)
            self.assertIn('historial no disponible o sin commits; no verificado', historial)

    @unittest.skipUnless(shutil.which('git') and os.name != 'nt', 'Requiere Git y script de prueba POSIX')
    def test_no_ejecuta_fsmonitor_ni_diff_externo_en_repo_temporal(self):
        with tempfile.TemporaryDirectory(prefix='kori_git_prueba_') as carpeta:
            base = Path(carpeta)
            entorno = {**os.environ, 'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': os.devnull}
            def git(*args):
                return subprocess.run(['git', '-C', carpeta, *args], env=entorno, check=True,
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            git('init', '-q')
            git('config', 'user.name', 'Prueba')
            git('config', 'user.email', 'prueba@example.invalid')
            archivo = base / 'documento.txt'
            archivo.write_text('original\n', encoding='utf-8')
            git('add', 'documento.txt')
            git('commit', '-qm', 'inicio')
            archivo.write_text('contenido modificado\n', encoding='utf-8')
            marcador = base / 'marcador'
            script = base / 'programa_sintetico.sh'
            script.write_text(f'#!/bin/sh\nprintf ejecutado > "{marcador}"\nexit 0\n', encoding='utf-8')
            script.chmod(0o755)
            git('config', 'core.fsmonitor', str(script))
            git('config', 'diff.external', str(script))
            proyecto = {'id': 'p', 'nombre': 'Prueba'}
            with patch.object(kori, 'ruta_en_proyecto', side_effect=lambda _p, r: (proyecto, base, base / r)), \
                    patch.dict(os.environ, {'GIT_EXTERNAL_DIFF': str(script), 'GIT_DIR': '/ruta-invalida'}):
                salida = kori.h_estado_git({'detalle': 'resumen'})
                diff = kori.h_estado_git({'detalle': 'diff', 'archivo': 'documento.txt'})
            self.assertFalse(marcador.exists(), 'no se ejecutaron los programas sintéticos del repositorio')
            self.assertIn('documento.txt', salida)
            self.assertIn('+contenido modificado', diff)


if __name__ == '__main__':
    unittest.main()
