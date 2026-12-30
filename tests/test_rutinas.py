# -*- coding: utf-8 -*-
"""Pruebas de las rutinas programadas y de su disparo en los avisos proactivos."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import kori
import rutinas


class ValidarTests(unittest.TestCase):
    def test_rutina_valida_con_dias(self):
        limpias, errores = rutinas.validar([
            {"nombre": "Pausa de ojos", "hora": "11:00", "texto": "Mira lejos 20 s", "dias": ["L", "V"]},
        ])
        self.assertEqual(errores, [])
        self.assertEqual(limpias[0]["id"], 1)
        self.assertEqual(limpias[0]["dias"], ["L", "V"])

    def test_campos_invalidos_se_omiten_con_aviso(self):
        _, errores = rutinas.validar([
            {"nombre": "", "hora": "11:00", "texto": "x"},
            {"nombre": "A", "hora": "25:00", "texto": "x"},
            {"nombre": "B", "hora": "11:00", "texto": ""},
            {"nombre": "C", "hora": "11:00", "texto": "x", "dias": ["Q"]},
        ])
        self.assertEqual(len(errores), 4)

    def test_limite_de_rutinas(self):
        _, errores = rutinas.validar([
            {"nombre": f"r{i}", "hora": "08:00", "texto": "x"} for i in range(rutinas.MAXIMO_RUTINAS + 3)
        ])
        self.assertTrue(any("rutinas" in e for e in errores))


class MotorTests(unittest.TestCase):
    def setUp(self):
        self.carpeta = Path(tempfile.mkdtemp(prefix="kori_rutinas_"))

    def test_agregar_quitar_y_persistencia(self):
        nuevas, errores = rutinas.agregar(self.carpeta, "Pausa", "11:00", "Estira", ["L"])
        self.assertEqual(errores, [])
        self.assertEqual(len(nuevas), 1)
        self.assertEqual(rutinas.leer(self.carpeta)[0]["hora"], "11:00")
        restantes, _ = rutinas.quitar(self.carpeta, 1)
        self.assertEqual(restantes, [])
        _, errores = rutinas.quitar(self.carpeta, 7)
        self.assertTrue(any("7" in e for e in errores))

    def test_agregar_invalido_no_guarda(self):
        _, errores = rutinas.agregar(self.carpeta, "Mala", "9:00", "")  # hora sin cero y texto vacío
        self.assertEqual(len(errores), 1)
        self.assertEqual(rutinas.leer(self.carpeta), [])

    def test_debido_compensa_arranque_tardio_y_marca_una_vez(self):
        rutinas.agregar(self.carpeta, "Pausa", "09:00", "Estira")
        antes = rutinas.debido(self.carpeta, "2026-12-27", "08:59", "D")
        self.assertEqual(antes, [])
        disparadas = rutinas.debido(self.carpeta, "2026-12-27", "09:00", "D")
        self.assertEqual(len(disparadas), 1)
        rutinas.marcar(self.carpeta, disparadas[0]["id"], "2026-12-27")
        self.assertEqual(rutinas.debido(self.carpeta, "2026-12-27", "12:00", "D"), [])

    def test_debido_respeta_dias_y_letra(self):
        rutinas.agregar(self.carpeta, "Solo lunes", "09:00", "Estira", ["L"])
        self.assertEqual(rutinas.debido(self.carpeta, "2026-12-27", "10:00", "D"), [])
        self.assertEqual(len(rutinas.debido(self.carpeta, "2026-12-28", "10:00", "L")), 1)

    def test_archivo_dañado_no_lanza_y_no_dispara(self):
        (self.carpeta / "automatizaciones.json").write_text("{ roto", encoding="utf-8")
        self.assertEqual(rutinas.debido(self.carpeta, "2026-12-27", "23:59", "D"), [])
        self.assertEqual(rutinas.leer(self.carpeta), [])

    def test_letra_de(self):
        self.assertEqual([rutinas.letra_de(i) for i in range(7)], list("LMXJVSD"))
        self.assertEqual(rutinas.letra_de(9), "")


class IntegracionAvisosTests(unittest.TestCase):
    def setUp(self):
        self.carpeta = Path(tempfile.mkdtemp(prefix="kori_rutinas_avi_"))
        kori._AVISOS_CACHE["lista"] = []
        kori._AVISOS_CACHE["momento"] = 0.0

    def test_rutina_al_sonar_entra_en_avisos_y_no_repite(self):
        # hora 00:00: siempre debido, sin importar la hora real del test.
        rutinas.agregar(self.carpeta, "Pausa", "00:00", "Estira la espalda")
        (self.carpeta / "bitacora.jsonl").write_text("", encoding="utf-8")
        with patch("kori.DATA", self.carpeta), patch("kori.ruta_bitacora", return_value=self.carpeta / "bitacora.jsonl"):
            hoy = kori.time.strftime("%Y-%m-%d")
            avisos = kori.avisos_proactivos(fuerza=True)
            ids = [a["id"] for a in avisos]
            self.assertIn(f"rutina_1_{hoy}", ids)
            texto = next(a["texto"] for a in avisos if a["id"] == f"rutina_1_{hoy}")
            self.assertIn("Pausa", texto)
            self.assertIn("Estira", texto)
            repetidos = kori.avisos_proactivos(fuerza=True)
            self.assertNotIn(f"rutina_1_{hoy}", [a["id"] for a in repetidos])


if __name__ == "__main__":
    unittest.main()
