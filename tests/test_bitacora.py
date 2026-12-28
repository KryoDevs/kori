import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import bitacora


class TestBitacora(unittest.TestCase):
    def test_rotacion_por_tamano_mantiene_cadenas_y_empalme(self):
        with tempfile.TemporaryDirectory() as temporal:
            ruta = Path(temporal) / "bitacora.jsonl"
            bitacora.registrar(ruta, "primero", {"n": 1})
            bitacora.registrar(ruta, "segundo", {"n": 2})
            # Umbral igual al tamaño actual: el siguiente registro rota.
            with patch.object(bitacora, "_LIMITE_BYTES", ruta.stat().st_size):
                tercera = bitacora.registrar(ruta, "tercero", {"n": 3})
            rotados = list(Path(temporal).glob("bitacora-*.jsonl"))
            self.assertEqual(len(rotados), 1)
            viejo = bitacora.verificar(rotados[0])
            self.assertTrue(viejo["valida"])
            self.assertEqual(viejo["eventos"], 2)
            nuevo = bitacora.verificar(ruta)
            self.assertTrue(nuevo["valida"])
            self.assertEqual(nuevo["eventos"], 1)
            ultimo = bitacora.recientes(ruta, 1)[0]
            self.assertEqual(ultimo["secuencia"], 1)
            self.assertEqual(ultimo["hash"], tercera["hash"])
            self.assertEqual(ultimo["rotacion"]["archivo"], rotados[0].name)
            self.assertEqual(ultimo["rotacion"]["eventos"], 2)
            self.assertEqual(ultimo["rotacion"]["ultimo_hash_anterior"], viejo["ultimo_hash"])
            # La rotación no rompió el registro posterior.
            bitacora.registrar(ruta, "cuarto", {"n": 4})
            self.assertTrue(bitacora.verificar(ruta)["valida"])
            self.assertEqual(bitacora.verificar(ruta)["eventos"], 2)

    def test_resumen_agrega_activa_rotadas_rechazos_y_danados(self):
        with tempfile.TemporaryDirectory() as temporal:
            ruta = Path(temporal) / "bitacora.jsonl"
            bitacora.registrar(ruta, "herramienta_solicitada", {"herramienta": "leer_archivo"})
            bitacora.registrar(ruta, "permiso_decision", {"decision": "no"})
            with patch.object(bitacora, "_LIMITE_BYTES", ruta.stat().st_size):
                bitacora.registrar(ruta, "tercero", {})
            bitacora.registrar(ruta, "error_diagnostico", {})
            bitacora.registrar(ruta, "auto_aprobada", {})
            bitacora.registrar(ruta, "auto_aprobada", {})
            # Un archivo rotado dañado a mano se reporta sin romper el resumen.
            (Path(temporal) / "bitacora-20990101T000000.jsonl").write_text("{" + "x" * 40, encoding="utf-8")
            resumen = bitacora.resumen(ruta)
        self.assertEqual(resumen["total"], 6)
        self.assertEqual(resumen["rechazos"], 1)
        self.assertEqual(resumen["errores"], 1)
        self.assertEqual(resumen["auto_aprobadas"], 2)
        self.assertEqual(resumen["por_accion"]["auto_aprobada"], 2)
        self.assertTrue(resumen["archivos"][0].startswith("bitacora-"), "la rotación más vieja va primero")
        self.assertEqual(resumen["archivos"][-1], "bitacora.jsonl", "la activa va al final")
        self.assertIn("bitacora-20990101T000000.jsonl", resumen["danados"])
        self.assertTrue(resumen["primera"] and resumen["ultima"])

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
