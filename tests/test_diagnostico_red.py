import unittest
from unittest.mock import patch
import redes


class DiagnosticoRedTests(unittest.TestCase):
    def test_windows_ejecuta_comandos_fijos(self):
        with patch.object(redes, 'ES_WINDOWS', True), patch.object(redes, '_ejecutar_fijo', return_value='resultado') as ejecutar:
            for modo in ('puertos_locales', 'rutas'):
                with self.subTest(modo=modo):
                    respuesta = redes.h_diagnosticar_red({'modo': modo, 'destino': 'no-incluir-este-valor'})
                    self.assertIn('resultado', respuesta)
                    args = ejecutar.call_args.args[0]
                    self.assertEqual(args[:4], ['powershell', '-NoProfile', '-NonInteractive', '-Command'])
                    self.assertNotIn('no-incluir-este-valor', args[-1])

    def test_linux_sin_shell_y_con_limite(self):
        with patch.object(redes, 'ES_WINDOWS', False), patch.object(redes.shutil, 'which', return_value='/usr/bin/programa'), \
             patch.object(redes, '_ejecutar_fijo', return_value='\n'.join(str(i) for i in range(60))) as ejecutar:
            puertos = redes.h_diagnosticar_red({'modo': 'puertos_locales'})
            self.assertEqual(ejecutar.call_args.args[0], ['ss', '-tulpn'])
            self.assertEqual(len(puertos.splitlines()), 36)
            rutas = redes.h_diagnosticar_red({'modo': 'rutas'})
            self.assertEqual(ejecutar.call_args.args[0], ['ip', 'route'])
            self.assertEqual(len(rutas.splitlines()), 31)

    def test_linux_alternativa_netstat(self):
        with patch.object(redes, 'ES_WINDOWS', False), patch.object(redes.shutil, 'which', return_value=None), \
             patch.object(redes, '_ejecutar_fijo', return_value='salida') as ejecutar:
            redes.h_diagnosticar_red({'modo': 'rutas'})
            self.assertEqual(ejecutar.call_args.args[0], ['netstat', '-rn'])
