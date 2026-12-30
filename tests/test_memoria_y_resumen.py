# -*- coding: utf-8 -*-
"""Pruebas de la memoria híbrida y del resumen diario."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import memoria
import resumen_diario


class TestMemoriaHibrida(unittest.TestCase):
    def setUp(self):
        self.fuentes = [
            ("Memoria permanente", None, [(1, "la clave del router es admin"), (2, "cumple de Nicolas el 14 de marzo")]),
            ("Notas de portafolio", None, [(1, "portafolio usa tailwind y github pages")]),
        ]

    def test_fts_encuentra_por_palabra(self):
        texto = memoria.buscar("clave router", self.fuentes)
        self.assertIn("clave del router", texto)

    def test_sin_coincidencias_declara_y_sin_consulta_da_todo(self):
        self.assertIn("No hay recuerdos", memoria.buscar("zebra-imposible", self.fuentes))
        todo = memoria.buscar("", self.fuentes)
        self.assertIn("cumple de Nicolas", todo)
        self.assertIn("portafolio", todo)

    def test_rrf_fusiona_dos_patas(self):
        # pata semántica fake: alto en "cumple", bajo en lo demás
        vectores = {1: [1.0, 0.0], 2: [0.9, 0.1], 3: [0.2, 0.8], 4: [0.0, 1.0]}
        def semantico(texto):
            if "cumple" in texto or "portafolio" in texto:
                return vectores[2 if "cumple" in texto else 4]
            return vectores[1]
        texto = memoria.buscar("cumple", self.fuentes, semantico=semantico)
        lineas = texto.splitlines()
        self.assertIn("cumple de Nicolas", texto)
        # ambas patas votan por "cumple": queda primero del bloque
        self.assertEqual(lineas[1], "cumple de Nicolas el 14 de marzo")

    def test_pata_semantica_caida_se_declara_sin_reventar(self):
        def semantico(_t):
            return None  # el modelo no responde
        texto = memoria.buscar("cumple", self.fuentes, semantico=semantico)
        self.assertIn("cumple de Nicolas", texto, "la pata de palabras sigue trabajando")
        self.assertIn("semántica no está disponible", texto)

    def test_consulta_con_sintaxis_rara_no_explota_fts(self):
        raro = memoria.buscar('"comillas (y paréntesis) OR NEAR"', self.fuentes)
        self.assertTrue(isinstance(raro, str))

    def test_fuentes_vacias(self):
        self.assertIn("Aun no hay recuerdos", memoria.buscar("", []))
        self.assertIn("No hay recuerdos", memoria.buscar("algo", []))


class TestResumenDiario(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="kori_resumen_"))
        import bitacora
        self.bitacora = bitacora
        self.ruta = self.tmp / "bitacora.jsonl"
        bitacora.registrar(self.ruta, "ejecutar_comando", {})
        bitacora.registrar(self.ruta, "ejecutar_comando", {})
        bitacora.registrar(self.ruta, "spotify_pausa", {})

    def test_genera_archivo_con_actividad_ordenada(self):
        informe = resumen_diario.generar(self.tmp, self.ruta, hoy="2026-12-29")
        self.assertTrue(informe["archivo"])
        contenido = Path(informe["archivo"]).read_text(encoding="utf-8")
        self.assertIn("# Kori · 2026-12-29", contenido)
        self.assertIn("- ejecutar_comando: 2", contenido)
        self.assertIn("- spotify_pausa: 1", contenido)
        self.assertLess(contenido.index("ejecutar_comando"), contenido.index("spotify_pausa"),
                        "la actividad más frecuente va primero")

    def test_regenera_idempotente(self):
        primero = resumen_diario.generar(self.tmp, self.ruta, hoy="2026-12-29")
        segundo = resumen_diario.generar(self.tmp, self.ruta, hoy="2026-12-29")
        self.assertEqual(primero["archivo"], segundo["archivo"])

    def test_bitacora_ilegible_no_reventa(self):
        ruta = self.tmp / "rota.jsonl"
        ruta.write_text('{"no": "valida"}\n', encoding="utf-8")
        informe = resumen_diario.generar(self.tmp, ruta, hoy="2026-12-29")
        self.assertTrue(informe["archivo"], "el resumen se escribe igual")
        Path(informe["archivo"]).read_text(encoding="utf-8").endswith("\n")

    def test_carpeta_imposible_da_aviso_sin_lanzar(self):
        informe = resumen_diario.generar(self.tmp / "no", None, hoy="x")
        self.assertIn("avisos", informe)


if __name__ == "__main__":
    unittest.main()
