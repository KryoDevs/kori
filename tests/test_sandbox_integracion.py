# -*- coding: utf-8 -*-
"""Pruebas de la integración del sandbox (M5 paso 2): clasificación → ejecutor.

El ejecutor en sí tiene su suite (tests/test_ejecutor.py); aquí se prueba el
pegamento: nivel sugerido por comando, salida honesta de h_ejecutar_comando,
_ps_fijo, evento sandbox_aplicado y el estado expuesto a la interfaz.
"""
import json
import sys
import unittest
import urllib.request
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import kori
from riesgos_comandos import nivel_sugerido


class TestNivelSugerido(unittest.TestCase):
    def test_riesgos_conocidos_van_a_recursos(self):
        self.assertEqual(nivel_sugerido("rm -rf /tmp/x"), "recursos")
        self.assertEqual(nivel_sugerido("curl https://ejemplo.com"), "recursos")
        self.assertEqual(nivel_sugerido("git push origin main"), "recursos")

    def test_lecturas_puras_a_solo_lectura(self):
        self.assertEqual(nivel_sugerido("git status"), "solo_lectura")
        self.assertEqual(nivel_sugerido("git log --oneline | head -5"), "solo_lectura")
        self.assertEqual(nivel_sugerido("ls -la"), "solo_lectura")
        self.assertEqual(nivel_sugerido("Get-Process | Select-String chrome"), "solo_lectura")

    def test_construccion_que_puede_escribir_a_recursos(self):
        for comando in ("echo hola > f.txt", "cat a | tee b", "echo a;b", "sudo apt install x",
                        "cat $(ls)", "git status && git commit -m x"):
            self.assertEqual(nivel_sugerido(comando), "recursos", comando)

    def test_mutacion_git_en_proyecto_a_workspace(self):
        self.assertEqual(nivel_sugerido("git commit -m mensaje", proyecto="/proyecto"), "workspace")
        self.assertEqual(nivel_sugerido("git add .", proyecto="/proyecto"), "workspace")
        self.assertEqual(nivel_sugerido("git commit -m mensaje"), "recursos",
                         "sin carpeta de proyecto no hay workspace")

    def test_comando_desconocido_a_recursos(self):
        self.assertEqual(nivel_sugerido("npm install"), "recursos")
        self.assertEqual(nivel_sugerido("python3 -c 'print(1)'"), "recursos")


class TestEjecutarComandoSandboxeado(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        kori.preparar_datos()
        if kori.CONV is None:
            kori.CONV = kori.Conversacion()

    def test_salida_con_linea_de_aislamiento_honesta(self):
        texto = kori.h_ejecutar_comando({"comando": "echo hola-sandbox"})
        self.assertIn("hola-sandbox", texto)
        self.assertIn("Aislamiento:", texto)
        nivel = texto.split("Aislamiento: ")[1].split(" ")[0]
        self.assertIn(nivel, ("solo_lectura", "recursos"),
                      "Linux con Landlock da solo_lectura; Windows degrada a recursos")
        self.assertIn("Codigo de salida: 0", texto)

    def test_comando_con_riesgos_corre_en_recursos(self):
        with self.assertRaises(kori.ErrorHerramienta) as ctx:
            kori.h_ejecutar_comando({"comando": "echo x && rm nada.txt"})
        self.assertIn("Aislamiento: recursos", str(ctx.exception))

    def test_timeout_mapea_a_mensaje_de_arbol(self):
        resultado = {"codigo": 124, "salida": "", "error": "", "fallo": "",
                     "nivel_solicitado": "recursos", "nivel_aplicado": "recursos",
                     "garantias": [], "avisos": [], "detuvo_arbol": True}
        with patch.object(kori.ejecutor, "ejecutar", return_value=resultado) as llamada:
            with self.assertRaises(kori.ErrorHerramienta) as ctx:
                kori.h_ejecutar_comando({"comando": "echo x"})
        self.assertIn("TODO el árbol", str(ctx.exception))
        self.assertIn("sin huérfanos", str(ctx.exception))
        self.assertEqual(llamada.call_args.kwargs["timeout"], 120)

    def test_degradacion_declarada_en_la_salida(self):
        with patch.object(kori.ejecutor, "_landlock_abi", return_value=0):
            texto = kori.h_ejecutar_comando({"comando": "echo degradado"})
        self.assertIn("Aislamiento: recursos", texto, "sin Landlock se degrada a recursos")
        self.assertIn("se pidió solo_lectura", texto, "la degradación se declara, no se oculta")

    def test_evento_sandbox_aplicado_en_bitacora(self):
        eventos = []
        with patch.object(kori, "auditar", side_effect=lambda a, d=None: eventos.append((a, d))):
            kori.h_ejecutar_comando({"comando": "echo bitacora"})
        self.assertEqual(eventos[0][0], "sandbox_aplicado")
        self.assertIn("nivel_aplicado", eventos[0][1])
        self.assertIn("detuvo_arbol", eventos[0][1])

    def test_nivel_sugerido_recibe_la_carpeta_del_proyecto(self):
        with patch.object(kori.ejecutor, "ejecutar", return_value={
                "codigo": 0, "salida": "x", "error": "", "fallo": "",
                "nivel_solicitado": "workspace", "nivel_aplicado": "workspace",
                "garantias": [], "avisos": [], "detuvo_arbol": False}) as llamada:
            kori.h_ejecutar_comando({"comando": "git add .", "proyecto": ""})
        self.assertEqual(llamada.call_args.kwargs["nivel"], "recursos",
                         "sin proyecto activo un git add no puede ser workspace")


class TestPsFijoSandboxeado(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        kori.preparar_datos()

    def test_diagnostico_fijo_sigue_devolviendo_datos(self):
        self.assertIn("prueba-diagnostico", kori._ps_fijo("echo prueba-diagnostico"))


class TestCapacidadesConSandbox(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        kori.preparar_datos()
        if kori.CONV is None:
            kori.CONV = kori.Conversacion()

    def test_api_capacidades_declara_el_sandbox(self):
        srv = kori.ThreadingHTTPServer(("127.0.0.1", 0), kori.Manejador)
        try:
            import threading
            hilo = threading.Thread(target=srv.serve_forever, daemon=True)
            hilo.start()
            url = f"http://127.0.0.1:{srv.server_address[1]}/api/capacidades"
            req = urllib.request.Request(url, headers={"X-Kori-Token": kori.TOKEN})
            datos = json.loads(urllib.request.urlopen(req, timeout=10).read().decode("utf-8"))
            self.assertIn("sandbox", datos)
            self.assertIn(datos["sandbox"]["nivel_maximo"], ("recursos", "solo_lectura"))
            self.assertTrue(datos["sandbox"]["nota"])
        finally:
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
