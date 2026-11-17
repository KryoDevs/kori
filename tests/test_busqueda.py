import base64
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import busqueda
import evaluar_busqueda
import taller


class TestBusqueda(unittest.TestCase):
    def setUp(self):
        self.temporal = tempfile.TemporaryDirectory(prefix="kori_busqueda_test_")
        self.taller = taller.Taller(Path(self.temporal.name))
        self.trabajo = self.taller.accion({"accion": "crear", "nombre": "Prueba de búsqueda"})["id"]

    def tearDown(self):
        self.temporal.cleanup()

    def importar(self, nombre, texto):
        datos = base64.b64encode(texto.encode("utf-8")).decode("ascii")
        self.taller.accion({"accion": "importar", "trabajo": self.trabajo, "nombre": nombre, "datos": datos})

    def buscar(self, consulta):
        return self.taller.accion({"accion": "buscar", "trabajo": self.trabajo, "consulta": consulta})["resultados"]

    def test_terminos_eliminan_ruido_y_normalizan_acentos(self):
        self.assertEqual(
            busqueda.terminos("¿Qué diferencia hay entre fibra óptica y radio?"),
            ("diferencia", "fibra", "optica", "radio"),
        )
        self.assertEqual(busqueda.terminos("2 VLAN 2"), ("2", "vlan"))
        with self.assertRaisesRegex(ValueError, "término útil"):
            busqueda.buscar(None, "trabajo", "¿Qué hay de la y el?")

    def test_rankea_cobertura_y_conserva_linea_y_pagina(self):
        self.importar("manual.txt", "Trunk y VLAN.\nEl enlace trunk transporta la VLAN por el estándar 802.1Q.")
        with closing(self.taller.conectar()) as conexion:
            trabajo = self.trabajo
            resultado = busqueda.buscar(conexion, trabajo, "¿Qué transporta el trunk de la VLAN?")["resultados"]
        self.assertEqual(resultado[0]["linea"], 2)
        self.assertEqual(resultado[0]["cobertura"], 1.0)
        self.assertIn("802.1Q", resultado[0]["extracto"])
        self.assertEqual(resultado[0]["pagina"], None)

    def test_coincidencia_de_palabra_completa_y_acentos(self):
        self.importar("redes.txt", "Las redes de campus tienen varios nodos.\nLa pérdida de señal óptica fue de 3 dB.")
        self.importar("red.txt", "La red local está aislada.")
        self.assertEqual({r["archivo"] for r in self.buscar("red")}, {"red.txt"})
        resultado = self.buscar("perdida senal optica")[0]
        self.assertEqual(resultado["archivo"], "redes.txt")
        self.assertEqual(resultado["linea"], 2)
        self.assertEqual(resultado["coincidencias"], 3)

    def test_fallback_lexico_cuando_no_hay_fts5(self):
        class Cursor:
            def fetchall(self):
                return [{"id": "fuente1", "nombre": "fibra.txt", "pagina": 4,
                         "texto": "La pérdida de señal medida fue estable."}]

        class ConexionSinFTS:
            def execute(self, sql, params):
                if "MATCH" in sql:
                    raise sqlite3.OperationalError("no such table: fuentes_fts")
                self.sql = sql
                self.params = params
                return Cursor()

        conexion = ConexionSinFTS()
        resultado = busqueda.buscar(conexion, "expediente", "pérdida señal")["resultados"][0]
        self.assertEqual(conexion.params, ("expediente",))
        self.assertEqual(resultado["archivo"], "fibra.txt")
        self.assertEqual(resultado["pagina"], 4)
        self.assertEqual(resultado["coincidencias"], 2)

    def test_diagnostico_ocr_distingue_tesseract_sin_idioma_espanol(self):
        with patch("taller.shutil.which", side_effect=lambda nombre: "tesseract" if nombre == "tesseract" else None), patch(
                "taller.subprocess.run",
                return_value=SimpleNamespace(stdout="List of available languages in tessdata directory:\neng\n")):
            capacidades = taller.capacidades()
        self.assertTrue(capacidades["ocr"])
        self.assertFalse(capacidades["ocr_es"])
        with patch("taller.shutil.which", side_effect=lambda nombre: "tesseract" if nombre == "tesseract" else None), patch(
                "taller.subprocess.run",
                return_value=SimpleNamespace(stdout="List of available languages in tessdata directory:\neng\nspa\n")):
            capacidades = taller.capacidades()
        self.assertTrue(capacidades["ocr_es"])

    def test_benchmark_sintetico_reproducible_y_mide_parafrasis(self):
        resultado = evaluar_busqueda.ejecutar()
        self.assertEqual(resultado["fuentes_sinteticas"], 6)
        self.assertEqual(resultado["consultas"], 6)
        self.assertIn(resultado["mecanismo"], {"FTS5", "fallback léxico"})
        parafrasis = next(x for x in resultado["resultados"] if x["id"] == "parafrasis-semántica")
        self.assertIsNone(parafrasis["rango_esperado"])
        self.assertGreaterEqual(resultado["hit_at_1"], 0.8)
        corpus = json.loads(evaluar_busqueda.RUTA_CASOS.read_text(encoding="utf-8"))
        self.assertEqual(evaluar_busqueda.validar(corpus), (6, 6))


if __name__ == "__main__":
    unittest.main()
