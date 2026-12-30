# -*- coding: utf-8 -*-
"""Pruebas de los avisos proactivos de Kori (lo que notó y cuenta sola).

Aisladas: se parchean la ruta de bitácora, la carpeta de datos, el gestor
MCP y el informe de autocuidado; nada toca data/ del repositorio.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import bitacora
import kori


class AvisosProactivosTests(unittest.TestCase):
    def setUp(self):
        self.carpeta = Path(tempfile.mkdtemp(prefix="kori_avisos_"))
        self.ruta = self.carpeta / "bitacora.jsonl"
        kori._AVISOS_CACHE["lista"] = []
        kori._AVISOS_CACHE["momento"] = 0.0

    def _escribir_eventos(self, cantidad=2):
        for i in range(cantidad):
            bitacora.registrar(self.ruta, f"evento_{i}", {"n": i})

    def _avisos(self):
        with patch("kori.ruta_bitacora", return_value=self.ruta), \
                patch("kori.DATA", self.carpeta):
            return kori.avisos_proactivos(fuerza=True)

    def test_sin_nada_que_decir_responde_vacio(self):
        self._escribir_eventos()
        self.assertEqual(self._avisos(), [])

    def test_cadena_manipulada_genera_aviso_grave(self):
        self._escribir_eventos(3)
        lineas = self.ruta.read_text(encoding="utf-8").splitlines()
        registro = json.loads(lineas[0])
        registro["accion"] = "editado_a_escondidas"
        lineas[0] = json.dumps(registro, ensure_ascii=False)
        self.ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")
        avisos = self._avisos()
        self.assertEqual(len(avisos), 1)
        self.assertEqual(avisos[0]["id"], "cadena_rota")
        self.assertEqual(avisos[0]["nivel"], "grave")
        self.assertIn("rota", avisos[0]["texto"])

    def test_diario_de_ayer_firmado_genera_aviso_info(self):
        self._escribir_eventos()
        (self.carpeta / "dias").mkdir()
        ayer = kori.time.strftime("%Y-%m-%d", kori.time.localtime(kori.time.time() - 86400))
        (self.carpeta / "dias" / f"{ayer}.md").write_text("# Kori", encoding="utf-8")
        avisos = self._avisos()
        self.assertEqual(len(avisos), 1)
        self.assertEqual(avisos[0]["id"], f"diario_firmado_{ayer}")
        self.assertEqual(avisos[0]["nivel"], "info")

    def test_mcp_con_error_y_autocuidado_con_reparaciones(self):
        self._escribir_eventos()
        class GestorFalso:
            def estado(self):
                return {"servidores": [{"nombre": "correos", "error": "se murió"},
                                       {"nombre": "calendario", "error": ""}],
                        "avisos": [], "herramientas": 0}
        with patch("kori.gestor_mcp", GestorFalso()), \
                patch("kori.autocuidado_informe", return_value={"reparaciones": ["config.json"], "avisos": []}):
            avisos = self._avisos()
        ids = {a["id"] for a in avisos}
        self.assertIn("mcp_error", ids)
        self.assertIn("autocuidado", ids)
        texto_mcp = next(a["texto"] for a in avisos if a["id"] == "mcp_error")
        self.assertIn("correos", texto_mcp)
        self.assertNotIn("calendario", texto_mcp)  # sin error no se menciona

    def test_bitacora_que_lanza_no_tumba_el_sondeo(self):
        def explotar(ruta=None):
            raise OSError("disco triste")
        with patch("kori.ruta_bitacora", side_effect=explotar), patch("kori.DATA", self.carpeta):
            avisos = kori.avisos_proactivos(fuerza=True)
        self.assertIsInstance(avisos, list)

    def test_cache_sin_fuerza_devuelve_lo_ultimo(self):
        self._escribir_eventos()
        primeros = self._avisos()
        with patch("kori.ruta_bitacora", side_effect=OSError("otro mundo")), patch("kori.DATA", self.carpeta):
            repetidos = kori.avisos_proactivos()  # sin fuerza: caché vigente
        self.assertEqual(repetidos, primeros)


if __name__ == "__main__":
    unittest.main()
