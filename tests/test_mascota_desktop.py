"""Pruebas de visibilidad de la mascota nativa sin abrir ventanas Tk."""
import unittest
from unittest.mock import MagicMock, patch

try:
    import tkinter  # noqa: F401
    import PIL  # noqa: F401
except ImportError:
    MascotaKori = None
else:
    from desktop import MascotaKori


@unittest.skipIf(MascotaKori is None, 'Tk y Pillow son dependencias opcionales de escritorio')
class VisibilidadMascotaTests(unittest.TestCase):
    def setUp(self):
        self.app = MascotaKori.__new__(MascotaKori)
        self.app.pet = MagicMock()
        self.app.pet.winfo_x.return_value = 123
        self.app.pet.winfo_y.return_value = 456
        self.app.mascota_visible = True
        self.app.boton_mascota = MagicMock()
        self.app.abrir_chat = MagicMock()
        self.app._programar_animacion = MagicMock()

    @patch('desktop.kori.guardar_json')
    def test_ocultar_y_mostrar_conserva_posicion(self, guardar):
        self.app.alternar_visibilidad_mascota()
        self.app.abrir_chat.assert_called_once()
        self.app.pet.withdraw.assert_called_once()
        self.app._programar_animacion.assert_called_with(0)
        guardar.assert_called_with('mascota_escritorio.json', {'x': 123, 'y': 456, 'visible': False})
        self.app.alternar_visibilidad_mascota()
        self.app.pet.deiconify.assert_called_once()
        self.app._programar_animacion.assert_called_with(80)
        guardar.assert_called_with('mascota_escritorio.json', {'x': 123, 'y': 456, 'visible': True})

    def test_pausar_animacion_no_despierta_mascota_en_descanso(self):
        self.app.animacion_pausada = False
        self.app.descanso_manual = True
        self.app.pet_icono = MagicMock()
        self.app._imagen_sueno = object()
        self.app._imagen_pet = object()
        self.app._posicion_pet_base = 0.5
        self.app.alternar_animacion()
        self.app.pet_icono.configure.assert_called_once_with(image=self.app._imagen_sueno)
        self.app.pet_icono.place_configure.assert_called_once_with(rely=0.5)
        self.app._programar_animacion.assert_called_with(0)

    def test_cerrar_chat_sin_mascota_no_deja_proceso_invisible(self):
        self.app.mascota_visible = False
        self.app.salir = MagicMock()
        self.app.ventana_chat = MagicMock()
        self.app._cerrar_chat()
        self.app.salir.assert_called_once()
        self.app.ventana_chat.withdraw.assert_not_called()


if __name__ == '__main__':
    unittest.main()
