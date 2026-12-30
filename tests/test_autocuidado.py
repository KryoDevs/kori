# -*- coding: utf-8 -*-
"""Pruebas del autocuidado: repara lo común sin intervención y sin reventar."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import autocuidado
import bitacora


class TestAutocuidado(unittest.TestCase):
    def setUp(self):
        self.carpeta = Path(tempfile.mkdtemp(prefix="kori_auto_"))

    def test_carpeta_sana_no_reporta_nada(self):
        informe = autocuidado.pase_rapido(self.carpeta)
        self.assertTrue(informe["sano"])
        self.assertEqual(informe["reparaciones"], [])

    def test_json_danado_se_aisla_y_se_recrea(self):
        fichero = self.carpeta / "config.json"
        fichero.write_text("{ roto", encoding="utf-8")
        informe = autocuidado.pase_rapido(self.carpeta)
        self.assertFalse(informe["sano"])
        self.assertEqual(len(informe["reparaciones"]), 1)
        self.assertIn("config.json", informe["reparaciones"][0])
        self.assertEqual(fichero.read_text(encoding="utf-8"), "{}")
        aislados = list(self.carpeta.glob("config.json.corrupto-*"))
        self.assertEqual(len(aislados), 1, "la evidencia del fichero dañado se conserva")
        self.assertIn("{ roto", aislados[0].read_text(encoding="utf-8"))

    def test_json_sano_no_se_toca(self):
        fichero = self.carpeta / "mcp_servidores.json"
        fichero.write_text('{"srv": {"comando": "x"}}', encoding="utf-8")
        informe = autocuidado.pase_rapido(self.carpeta)
        self.assertTrue(informe["sano"])
        self.assertEqual(fichero.read_text(encoding="utf-8"), '{"srv": {"comando": "x"}}')

    def test_bom_de_windows_se_reescribe_sin_perder_contenido(self):
        import json as _json
        fichero = self.carpeta / "config.json"
        fichero.write_bytes(b"\xef\xbb\xbf" + _json.dumps({"usuario": "Kryo"}).encode())
        informe = autocuidado.pase_rapido(self.carpeta)
        self.assertFalse(list(self.carpeta.glob("*.corrupto-*")), "un BOM no es corrupción")
        self.assertEqual(_json.loads(fichero.read_text(encoding="utf-8")), {"usuario": "Kryo"})
        self.assertTrue(any("BOM" in r for r in informe["reparaciones"]))

    def test_conector_danado_se_aisla_sin_recrear_credenciales(self):
        fichero = self.carpeta / "conectores" / "spotify.json"
        fichero.parent.mkdir()
        fichero.write_text("[", encoding="utf-8")
        informe = autocuidado.pase_rapido(self.carpeta)
        self.assertFalse(fichero.exists(), "una credencial dañada NO se recrea vacía")
        self.assertTrue(any("spotify.json" in r for r in informe["reparaciones"]))

    def test_bitacora_danada_se_aisla_y_reinicia(self):
        ruta = self.carpeta / "bitacora.jsonl"
        ruta.write_text('{"no": "es-cadena-valida"}\n', encoding="utf-8")
        self.assertFalse(bitacora.verificar(ruta)["valida"])
        informe = autocuidado.pase_rapido(self.carpeta, ruta)
        self.assertTrue(any("bitácora" in r for r in informe["reparaciones"]))
        self.assertFalse(ruta.exists(), "la cadena dañada se retira")
        self.assertTrue(bitacora.verificar(ruta)["valida"], "la siguiente cadena arranca sana")

    def test_bitacora_sana_se_deja_en_paz(self):
        ruta = self.carpeta / "bitacora.jsonl"
        bitacora.registrar(ruta, "prueba", {"k": 1})
        self.assertTrue(bitacora.verificar(ruta)["valida"])
        informe = autocuidado.pase_rapido(self.carpeta, ruta)
        self.assertTrue(informe["sano"])
        self.assertTrue(ruta.exists())

    def test_disco_lleno_se_declara_sin_borrar_nada(self):
        from unittest.mock import patch
        with patch("autocuidado.shutil.disk_usage") as uso:
            uso.return_value.free = 400_000_000  # 0,4 GB
            informe = autocuidado.pase_rapido(self.carpeta)
        self.assertTrue(any("GB libres" in a for a in informe["avisos"]),
                        "el aviso se declara; el autocuidado no borra por ti")

    def test_nunca_reventa_con_carpeta_imposible(self):
        informe = autocuidado.pase_rapido(self.carpeta / "no-existe")
        self.assertIn("sano", informe)


if __name__ == "__main__":
    unittest.main()
