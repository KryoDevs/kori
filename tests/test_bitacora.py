import json
import tempfile
import unittest
from pathlib import Path

import bitacora


class TestBitacora(unittest.TestCase):
    def test_cadena_verificable_y_redaccion_de_datos(self):
        with tempfile.TemporaryDirectory() as temporal:
            ruta = Path(temporal) / "bitacora.jsonl"
            bitacora.registrar(ruta, "solicitud", {"consulta": "mi dato privado", "herramienta": "leer_archivo"})
            bitacora.registrar(ruta, "permiso", {"decision": "no"})
            verificacion = bitacora.verificar(ruta)
            self.assertTrue(verificacion["valida"])
            self.assertEqual(verificacion["eventos"], 2)
            contenido = ruta.read_text(encoding="utf-8")
            self.assertNotIn("mi dato privado", contenido)
            self.assertIn("sha256", contenido)
            self.assertEqual(bitacora.recientes(ruta, 1)[0]["accion"], "permiso")

    def test_detecta_modificacion_y_falla_cerrado_al_agregar(self):
        with tempfile.TemporaryDirectory() as temporal:
            ruta = Path(temporal) / "bitacora.jsonl"
            bitacora.registrar(ruta, "inicio", {})
            registro = json.loads(ruta.read_text(encoding="utf-8"))
            registro["accion"] = "alterado"
            ruta.write_text(json.dumps(registro) + "\n", encoding="utf-8")
            estado = bitacora.verificar(ruta)
            self.assertFalse(estado["valida"])
            with self.assertRaises(OSError):
                bitacora.registrar(ruta, "nuevo", {})


if __name__ == "__main__":
    unittest.main()
