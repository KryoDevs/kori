"""Comprueba la conexión de ventanas de la app instalada sin abrir WebView2."""
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

try:
    import tkinter  # noqa: F401
except ImportError:
    desktop_web = None
else:
    import desktop_web


class Evento:
    def __init__(self):
        self.funciones = []

    def __iadd__(self, funcion):
        self.funciones.append(funcion)
        return self


@unittest.skipIf(desktop_web is None, 'Tk es una dependencia opcional de escritorio')
class VentanasIntegradasTests(unittest.TestCase):
    def test_ventana_principal_y_mascota_comparten_control_y_cierre(self):
        principal, mascota = MagicMock(), MagicMock()
        principal.events.closed = Evento()
        webview = types.ModuleType('webview')
        webview.settings = {}
        webview.create_window = MagicMock(side_effect=[principal, mascota])
        webview.start = MagicMock()
        puente = MagicMock(puerto=8765)
        with tempfile.TemporaryDirectory() as carpeta, \
                patch.dict(sys.modules, {'webview': webview}), \
                patch.object(desktop_web, '_instancia_unica', return_value=(None, False)), \
                patch.object(desktop_web, 'PuenteKori', return_value=puente), \
                patch.object(desktop_web.kori, 'ES_WINDOWS', True), \
                patch.object(desktop_web.kori, 'DATA', Path(carpeta)):
            desktop_web.main()
        self.assertEqual(webview.create_window.call_count, 2)
        principal_args, mascota_args = webview.create_window.call_args_list
        self.assertIs(principal_args.kwargs['js_api'], mascota_args.kwargs['js_api'])
        self.assertTrue(mascota_args.kwargs['frameless'])
        self.assertTrue(mascota_args.kwargs['on_top'])
        self.assertTrue(mascota_args.kwargs['transparent'])
        self.assertIn('/mascota-escritorio.html', mascota_args.args[1])
        self.assertEqual(len(principal.events.closed.funciones), 1)
        principal.events.closed.funciones[0]()
        mascota.destroy.assert_called_once()
        webview.start.assert_called_once()
        puente.cerrar.assert_called_once()


if __name__ == '__main__':
    unittest.main()
