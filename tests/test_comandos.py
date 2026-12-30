# -*- coding: utf-8 -*-
"""Pruebas de los comandos locales del chat: procesar() y sus formatos."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import comandos


class ProcesarTests(unittest.TestCase):
    def setUp(self):
        self.fuentes = {"ayuda": lambda _a: comandos.AYUDA,
                        "prueba": lambda _a: "Cadena íntegra: 3 evento(s)",
                        "diario": lambda a: f"contenido de {a or 'hoy'}",
                        "rota": lambda _a: (_ for _ in ()).throw(RuntimeError("diaco"))}

    def test_sin_barra_no_es_comando(self):
        self.assertEqual(comandos.procesar("hola Kori", self.fuentes), ("", ""))

    def test_ayuda_y_comando_con_argumento(self):
        nombre, respuesta = comandos.procesar("/ayuda", self.fuentes)
        self.assertEqual(nombre, "ayuda")
        self.assertIn("/diario", respuesta)
        nombre, respuesta = comandos.procesar("/diario 2026-12-26", self.fuentes)
        self.assertEqual((nombre, respuesta), ("diario", "contenido de 2026-12-26"))

    def test_insensible_a_mayusculas_y_espacios(self):
        self.assertEqual(comandos.procesar("  /PRUEBA  ", self.fuentes)[0], "prueba")

    def test_desconocido_lista_los_validos(self):
        nombre, respuesta = comandos.procesar("/deploy", self.fuentes)
        self.assertEqual(nombre, "")
        self.assertIn("/ayuda", respuesta)
        self.assertIn("/prueba", respuesta)

    def test_fuente_que_lanza_responde_con_aviso_sin_detalles(self):
        nombre, respuesta = comandos.procesar("/prueba", {"prueba": self.fuentes["rota"]})
        self.assertEqual(nombre, "")
        self.assertIn("/prueba", respuesta)
        self.assertIn("RuntimeError", respuesta)
        self.assertNotIn("diaco", respuesta)  # el detalle interno no sale al chat

    def test_respuesta_se_trunca(self):
        _, respuesta = comandos.procesar("/prueba", {"prueba": lambda _a: "x" * 99999})
        self.assertLessEqual(len(respuesta), comandos.MAXIMO_RESPUESTA)

    def test_texto_demasiado_largo_se_corta(self):
        self.assertEqual(comandos.procesar("/prueba " + "a" * 200, self.fuentes)[0], "prueba")


class FormatoTests(unittest.TestCase):
    def test_estado(self):
        texto = comandos.formato_estado({"version": "1.0.10", "cerebro": "local", "sin_internet": True,
                                         "permisos": "desarrollo", "modelo_local": "qwen3",
                                         "proyecto": "Kori", "herramientas": 30, "mcp_herramientas": 4,
                                         "ocupado": False})
        self.assertIn("sin internet", texto)
        self.assertIn("qwen3", texto)
        self.assertIn("Kori", texto)
        self.assertIn("libre", texto)

    def test_prueba_valida_y_rota(self):
        valida = comandos.formato_prueba({"verificacion": {"valida": True, "eventos": 7, "ultimo_hash": "ab" * 32},
                                          "resumen": {"rechazos": 2, "errores": 1}, "sandbox": {"plataforma": "linux",
                                                                                                "landlock_aplica": True},
                                          "diario": {"total": 3}})
        self.assertIn("Cadena íntegra: 7 evento(s)", valida)
        self.assertIn("Huella más reciente", valida)
        self.assertIn("2 permiso(s) rechazado(s)", valida)
        self.assertIn("Landlock verificado", valida)
        self.assertIn("3 día(s)", valida)
        rota = comandos.formato_prueba({"verificacion": {"valida": False, "eventos": 2, "error": "huella no coincide"},
                                        "resumen": {}, "sandbox": {}, "diario": {"total": 0}})
        self.assertIn("ROTA", rota)
        self.assertIn("huella no coincide", rota)

    def test_diario_sin_dias_con_fecha_y_truncado(self):
        self.assertIn("al apagar", comandos.formato_diario([]))
        self.assertIn("AAAA-MM-DD", comandos.formato_diario([{"fecha": "x"}], "12/26"))
        self.assertIn("No hay día escrito", comandos.formato_diario([{"fecha": "2026-12-26", "contenido": "c"}], "2026-01-01"))
        self.assertEqual(comandos.formato_diario([{"fecha": "2026-12-26", "contenido": "# Kori"}], "2026-12-26"), "# Kori")
        largo = comandos.formato_diario([{"fecha": "x", "contenido": "a" * 3000}])
        self.assertIn("truncado", largo)

    def test_reglas_rutinas_avisos_skills(self):
        self.assertIn("Sin reglas todavía", comandos.formato_reglas([]))
        con_regla = comandos.formato_reglas([{"id": 1, "cuando": "antes_de_comando", "patron": "rm -rf", "texto": "No"}])
        self.assertIn("⛔", con_regla)
        self.assertIn("Sin rutinas", comandos.formato_rutinas([]))
        con_rutina = comandos.formato_rutinas([{"id": 1, "hora": "11:00", "nombre": "Pausa", "texto": "Estira", "dias": []}])
        self.assertIn("todos los días", con_rutina)
        self.assertIn("solo avisan", con_rutina)
        self.assertIn("todo en silencio", comandos.formato_avisos([]))
        con_avisos = comandos.formato_avisos([{"nivel": "grave", "texto": "Cadena rota"}])
        self.assertIn("⚠", con_avisos)
        self.assertIn("Sin skills", comandos.formato_skills([]))
        con_skills = comandos.formato_skills([{"nombre": "cisco", "descripcion": "Redes", "activa": False}])
        self.assertIn("○", con_skills)


if __name__ == "__main__":
    unittest.main()
