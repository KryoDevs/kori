"""M3 paso 1: la configuración vive en configuracion.py y kori la reexporta.

El contrato del split strangler: `import kori` sigue exponiendo CONFIG_BASE,
mezclar y preferencias_respuesta (tests y scripts externos dependen de esos
nombres), pero los objetos son los mismos del módulo puro, no copias.
"""

import unittest

import configuracion
import kori


class TestConfiguracion(unittest.TestCase):
    def test_kori_reexporta_los_mismos_objetos(self):
        self.assertIs(kori.CONFIG_BASE, configuracion.CONFIG_BASE)
        self.assertIs(kori.mezclar, configuracion.mezclar)
        self.assertIs(kori.preferencias_respuesta, configuracion.preferencias_respuesta)
        self.assertIs(kori.IDIOMAS_RESPUESTA, configuracion.IDIOMAS_RESPUESTA)
        self.assertIs(kori.DETALLES_RESPUESTA, configuracion.DETALLES_RESPUESTA)

    def test_mezclar_fusiona_recursivo_y_conserva_defectos(self):
        base = {"a": 1, "nube": {"api_key": "", "modelo": "x"}}
        out = configuracion.mezclar(base, {"nube": {"api_key": "k"}, "otra": True})
        self.assertEqual(out, {"a": 1, "nube": {"api_key": "k", "modelo": "x"}, "otra": True})
        self.assertEqual(base["nube"]["api_key"], "", "mezclar no muta la base")

    def test_preferencias_defecto_ante_valores_invalidos(self):
        self.assertEqual(configuracion.preferencias_respuesta({}), ("es", "normal"))
        self.assertEqual(configuracion.preferencias_respuesta({"idioma_respuesta": "fr",
                                                               "detalle_respuesta": "infinito"}),
                         ("es", "normal"))
        self.assertEqual(configuracion.preferencias_respuesta({"idioma_respuesta": "en",
                                                               "detalle_respuesta": "breve"}),
                         ("en", "breve"))

    def test_config_base_aplica_config_del_usuario(self):
        kori.guardar_json("config.json", {"puerto": 9999, "obsidian": {"vault": "C:/v"}})
        try:
            cfg = kori.config()
            self.assertEqual(cfg["puerto"], 9999)
            self.assertEqual(cfg["obsidian"], {"vault": "C:/v"})
            self.assertEqual(cfg["permisos"], "desarrollo", "la base completa sobrevive la fusión")
        finally:
            kori.guardar_json("config.json", dict(kori.CONFIG_BASE))


if __name__ == "__main__":
    unittest.main()
