# -*- coding: utf-8 -*-
"""Pruebas del motor de reglas deterministas del usuario (data/reglas.json)."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import reglas


class ValidarTests(unittest.TestCase):
    def test_lista_valida_se_renumera(self):
        limpias, errores = reglas.validar([
            {"cuando": "antes_de_comando", "patron": r"drop\s+table", "texto": "Eso borra una base"},
            {"cuando": "despues_de_comando", "patron": r"\.py", "texto": "Corre ruff"},
        ])
        self.assertEqual(errores, [])
        self.assertEqual([r["id"] for r in limpias], [1, 2])
        self.assertEqual(limpias[0]["cuando"], "antes_de_comando")

    def test_cuando_invalido_y_patron_invalido_se_omiten_con_aviso(self):
        limpias, errores = reglas.validar([
            {"cuando": "mientras_dormimos", "patron": "x"},
            {"cuando": "antes_de_comando", "patron": "(["},
            {"cuando": "antes_de_comando", "patron": "", "texto": "vacío"},
        ])
        self.assertEqual(limpias, [])
        self.assertEqual(len(errores), 3)

    def test_limites_de_tamano(self):
        _, errores = reglas.validar([{"cuando": "antes_de_comando", "patron": "x" * 201}])
        self.assertTrue(any("patrón" in e for e in errores))
        limpias, errores = reglas.validar([
            {"cuando": "antes_de_comando", "patron": str(i), "texto": ""}
            for i in range(reglas.MAXIMO_REGLAS + 5)
        ])
        self.assertEqual(len(limpias), reglas.MAXIMO_REGLAS)
        self.assertTrue(any("reglas" in e for e in errores))


class MotorTests(unittest.TestCase):
    def setUp(self):
        self.carpeta = Path(tempfile.mkdtemp(prefix="kori_reglas_"))

    def test_agregar_quitar_y_persistencia(self):
        nuevas, errores = reglas.agregar(self.carpeta, "antes_de_comando", r"rm\s+-rf", "Nunca borres así")
        self.assertEqual(errores, [])
        self.assertEqual(len(nuevas), 1)
        self.assertEqual(reglas.leer(self.carpeta)[0]["patron"], r"rm\s+-rf")
        restantes, errores = reglas.quitar(self.carpeta, 1)
        self.assertEqual(errores, [])
        self.assertEqual(restantes, [])
        _, errores = reglas.quitar(self.carpeta, 99)
        self.assertTrue(any("99" in e for e in errores))

    def test_agregar_invalido_no_guarda_nada(self):
        previas, errores = reglas.agregar(self.carpeta, "antes_de_comando", "([", "")
        self.assertEqual(previas, [])
        self.assertEqual(len(errores), 1)
        self.assertEqual(reglas.leer(self.carpeta), [])

    def test_limite_de_reglas(self):
        for i in range(reglas.MAXIMO_REGLAS):
            reglas.agregar(self.carpeta, "antes_de_comando", f"regla{i:02d}", "")
        _, errores = reglas.agregar(self.carpeta, "antes_de_comando", "extra", "")
        self.assertTrue(any("20 reglas" in e for e in errores))

    def test_bloqueo_antes_y_recordatorio_despues(self):
        reglas.agregar(self.carpeta, "antes_de_comando", r"drop\s+table", "Eso borra una base")
        reglas.agregar(self.carpeta, "despues_de_comando", r"\.py$", "Corre ruff")
        bloqueado, razones = reglas.antes_de_comando(self.carpeta, "echo 'DROP TABLE usuarios;'")
        self.assertTrue(bloqueado)
        self.assertIn("borra", razones[0])
        bloqueado, _ = reglas.antes_de_comando(self.carpeta, "ls -la")
        self.assertFalse(bloqueado)
        avisos = reglas.despues_de_comando(self.carpeta, "python main.py")
        self.assertEqual(avisos, ["Corre ruff"])
        self.assertEqual(reglas.despues_de_comando(self.carpeta, "python main.js"), [])

    def test_sin_carpeta_nunca_lanza(self):
        bloqueado, razones = reglas.antes_de_comando(self.carpeta / "nada", "rm -rf /")
        self.assertFalse(bloqueado)
        self.assertEqual(razones, [])
        self.assertEqual(reglas.despues_de_comando(self.carpeta / "nada", "cualquier cosa"), [])

    def test_archivo_dañado_no_bloquea_nada(self):
        (self.carpeta / "reglas.json").write_text("{ esto no es json", encoding="utf-8")
        bloqueado, _ = reglas.antes_de_comando(self.carpeta, "cualquier comando")
        self.assertFalse(bloqueado)
        self.assertEqual(reglas.leer(self.carpeta), [])


if __name__ == "__main__":
    unittest.main()
