# -*- coding: utf-8 -*-
"""Pruebas de La prueba de Kori: confianza verificable y diario de días.

Aisladas en carpetas temporales: no tocan data/ del repositorio.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import bitacora
import confianza


class DiarioTests(unittest.TestCase):
    def setUp(self):
        self.carpeta = Path(tempfile.mkdtemp(prefix="kori_confianza_"))
        self.dias = self.carpeta / "dias"
        self.dias.mkdir()

    def _escribir(self, fecha, eventos=5, extra=""):
        (self.dias / f"{fecha}.md").write_text(
            f"# Kori · {fecha}\n\nEventos en la bitácora: {eventos}\n{extra}", encoding="utf-8")

    def test_orden_descendente_y_contenido(self):
        self._escribir("2026-12-25")
        self._escribir("2026-12-26", eventos=9)
        informe = confianza.diario(self.carpeta)
        self.assertEqual([d["fecha"] for d in informe["dias"]], ["2026-12-26", "2026-12-25"])
        self.assertEqual(informe["dias"][0]["eventos"], 9)
        self.assertIn("# Kori · 2026-12-26", informe["dias"][0]["contenido"])
        self.assertEqual(informe["avisos"], [])

    def test_carpeta_inexistente_da_lista_vacia_sin_lanzar(self):
        informe = confianza.diario(self.carpeta / "no_existe")
        self.assertEqual(informe["dias"], [])
        self.assertEqual(informe["avisos"], [])

    def test_limite_de_dias(self):
        for i in range(35):
            self._escribir(f"2026-01-{i + 1:02d}")
        informe = confianza.diario(self.carpeta)
        self.assertEqual(len(informe["dias"]), 30)
        self.assertEqual(informe["dias"][0]["fecha"], "2026-01-35")

    def test_fichero_ilegible_avisa_sin_perder_los_demas(self):
        self._escribir("2026-12-24")
        (self.dias / "2026-12-23.md").write_bytes(b"\xff\xfe\x00no es utf-8")
        informe = confianza.diario(self.carpeta)
        self.assertEqual([d["fecha"] for d in informe["dias"]], ["2026-12-24"])
        self.assertTrue(any("2026-12-23" in a for a in informe["avisos"]))


class InformeTests(unittest.TestCase):
    def setUp(self):
        self.carpeta = Path(tempfile.mkdtemp(prefix="kori_confianza_"))
        self.ruta = self.carpeta / "bitacora.jsonl"

    def test_informe_con_bitacora_real_y_diario(self):
        for accion in ("chat_respuesta", "comando_ejecutado", "comando_ejecutado"):
            bitacora.registrar(self.ruta, accion, {"detalle": "prueba"})
        (self.carpeta / "dias").mkdir()
        (self.carpeta / "dias" / "2026-12-26.md").write_text(
            "# Kori · 2026-12-26\n\nEventos en la bitácora: 3\n", encoding="utf-8")
        informe = confianza.informe(self.ruta, self.carpeta)
        self.assertTrue(informe["verificacion"]["valida"])
        self.assertEqual(informe["verificacion"]["eventos"], 3)
        self.assertEqual(informe["resumen"]["total"], 3)
        self.assertEqual(informe["resumen"]["por_accion"].get("comando_ejecutado"), 2)
        self.assertTrue(informe["sandbox"].get("plataforma"))
        self.assertEqual(informe["diario"]["total"], 1)
        self.assertEqual(informe["diario"]["dias"][0]["eventos"], 3)
        self.assertTrue(informe["version"])
        self.assertTrue(informe["generado"])
        self.assertEqual(informe["avisos"], [])

    def test_cadena_manipulada_se_detecta(self):
        for i in range(3):
            bitacora.registrar(self.ruta, "evento_%d" % i)
        lineas = self.ruta.read_text(encoding="utf-8").splitlines()
        registro = json.loads(lineas[1])
        registro["accion"] = "evento_editado"
        lineas[1] = json.dumps(registro, ensure_ascii=False)
        self.ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")
        informe = confianza.informe(self.ruta, self.carpeta)
        self.assertFalse(informe["verificacion"]["valida"])
        self.assertTrue(informe["verificacion"]["error"])
        self.assertEqual(informe["verificacion"]["eventos"], 1)

    def test_informe_sin_nada_responde_con_avisos_y_no_lanza(self):
        informe = confianza.informe(None, None)
        self.assertEqual(informe["verificacion"]["eventos"], 0)
        self.assertEqual(informe["diario"]["dias"], [])
        self.assertTrue(informe["avisos"])
        self.assertIn("sin ruta de bitácora", " ".join(informe["avisos"]))
        self.assertIn("sin carpeta de datos", " ".join(informe["avisos"]))
        # Una carpeta que no existe tampoco lanza: solo responde vacía.
        vacio = confianza.informe(None, self.carpeta / "sin_datos")
        self.assertEqual(vacio["diario"]["dias"], [])

    def test_bitacora_en_ruta_inexistente_no_lanza(self):
        informe = confianza.informe(self.carpeta / "fantasma.jsonl", self.carpeta)
        self.assertTrue(informe["verificacion"]["valida"])  # sin fichero: cadena vacía válida
        self.assertEqual(informe["verificacion"]["eventos"], 0)


if __name__ == "__main__":
    unittest.main()
