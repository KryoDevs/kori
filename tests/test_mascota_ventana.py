"""Control de la mascota integrada, sin iniciar ventanas ni procesos."""
import unittest
from unittest.mock import MagicMock

from mascota_ventana import ApiMascota, ControlMascota


class ControlMascotaTests(unittest.TestCase):
    def setUp(self):
        self.principal = MagicMock()
        self.mascota = MagicMock()
        self.control = ControlMascota()
        self.control.configurar(self.principal, self.mascota)
        self.api = ApiMascota(self.control)

    def test_alternar_y_ocultar_actualiza_visibilidad(self):
        self.assertEqual(self.api.mascota_estado(), {'disponible': True, 'visible': True})
        self.assertFalse(self.api.mascota_alternar()['visible'])
        self.mascota.hide.assert_called_once()
        self.assertTrue(self.api.mascota_alternar()['visible'])
        self.mascota.show.assert_called_once()
        self.assertFalse(self.api.mascota_ocultar()['visible'])
        self.assertEqual(self.mascota.hide.call_count, 2)
        self.principal.evaluate_js.assert_called_once()
        self.assertIn('kori:mascota-nativa', self.principal.evaluate_js.call_args.args[0])

    def test_abrir_restaura_chat_y_cerrar_destruye_la_mascota(self):
        self.assertTrue(self.api.mascota_abrir_chat())
        self.principal.show.assert_called_once()
        self.principal.restore.assert_called_once()
        self.control.cerrar()
        self.control.cerrar()
        self.mascota.destroy.assert_called_once()
        self.assertEqual(self.api.mascota_estado(), {'disponible': False, 'visible': False})
        self.assertEqual(self.api.mascota_alternar(), {'disponible': False, 'visible': False})

    def test_solo_transmite_estados_admitidos(self):
        self.assertTrue(self.api.mascota_actualizar_estado('pensando'))
        self.assertIn('"pensando"', self.mascota.evaluate_js.call_args.args[0])
        self.mascota.evaluate_js.reset_mock()
        self.assertFalse(self.api.mascota_actualizar_estado('lista); alert(1)'))
        self.mascota.evaluate_js.assert_not_called()

    def test_control_resiste_ventanas_cerrandose(self):
        self.mascota.evaluate_js.side_effect = RuntimeError('cerrada')
        self.assertFalse(self.api.mascota_actualizar_estado('lista'))
        self.principal.evaluate_js.side_effect = RuntimeError('cerrada')
        self.assertFalse(self.api.mascota_ocultar()['visible'])
        self.mascota.destroy.side_effect = RuntimeError('cerrada')
        self.control.cerrar()


if __name__ == '__main__':
    unittest.main()
