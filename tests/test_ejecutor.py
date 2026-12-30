# -*- coding: utf-8 -*-
"""Pruebas del ejecutor sandboxeado (M5 paso 1, ver M5_SANDBOX_DISENO.md).

Corre en Linux (Landlock real) y en Windows real (Job Object vía ctypes):
las pruebas por plataforma se saltan solas. No hace ninguna llamada de red.
"""
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import ejecutor

ES_WINDOWS = ejecutor.ES_WINDOWS
ES_LINUX = ejecutor._ES_LINUX
HOGAR_NIETO = ejecutor._proceso_hijo_espera()


def _no_espera_stdin():
    return "import sys; print('sin datos:', sys.stdin.read() == '', flush=True)"


class TestEstado(unittest.TestCase):
    def test_estado_declara_plataforma_y_nivel(self):
        e = ejecutor.estado()
        self.assertEqual(e["plataforma"], sys.platform)
        self.assertIn(e["nivel_maximo"], ("recursos", "solo_lectura"))
        if ES_LINUX and e["landlock_abi"] >= 1:
            self.assertEqual(e["nivel_maximo"], "solo_lectura")

    def test_nivel_invalido_rechazado(self):
        with self.assertRaises(ValueError):
            ejecutor.ejecutar(["python3", "-c", "print(1)"], nivel="magia")
        with self.assertRaises(ValueError):
            ejecutor.ejecutar(["python3", "-c", "print(1)"], nivel="workspace")  # sin escritura


class TestRecursos(unittest.TestCase):
    def test_salida_capturada_y_codigo_cero(self):
        r = ejecutor.ejecutar([sys.executable, "-c", "print('hola jaula')"],
                              timeout=30, nivel="recursos")
        self.assertEqual(r["codigo"], 0)
        self.assertIn("hola jaula", r["salida"])
        self.assertEqual(r["nivel_aplicado"], "recursos")
        self.assertTrue(r["garantias"], "siempre declara las garantías reales")

    def test_stdin_cerrado_sin_colgarse(self):
        r = ejecutor.ejecutar([sys.executable, "-c", _no_espera_stdin()],
                              timeout=20, nivel="recursos")
        self.assertEqual(r["codigo"], 0, f"error: {r['fallo'] or r['error']}")
        self.assertIn("sin datos: True", r["salida"])

    def test_timeout_detiene_arbol_completo(self):
        r = ejecutor.ejecutar([sys.executable, "-c", HOGAR_NIETO],
                              timeout=4, nivel="recursos")
        self.assertTrue(r["detuvo_arbol"], "el timeout debe matar el árbol entero")
        pid_nieto = int(r["salida"].split()[0])
        time.sleep(0.5)
        self.assertFalse(ejecutor._vivo(pid_nieto), "el nieto debió morir con el árbol")

    def test_techo_de_memoria_termina_el_proceso(self):
        r = ejecutor.ejecutar([sys.executable, "-c", "x = bytearray(2 * 1024 * 1024 * 1024)"],
                              timeout=40, nivel="recursos", memoria_mb=768)
        self.assertNotEqual(r["codigo"], 0, "un inflado de memoria debe morir en la jaula")

    def test_techo_de_cpu_termina_antes_del_timeout(self):
        inicio = time.time()
        r = ejecutor.ejecutar([sys.executable, "-c", "while True: pass"],
                              timeout=25, nivel="recursos", cpu_s=2)
        self.assertNotEqual(r["codigo"], 0, "el techo de CPU debe terminar el proceso")
        self.assertLess(time.time() - inicio, 20, "debió morir por CPU, no por timeout de pared")


@unittest.skipUnless(ES_LINUX and ejecutor._landlock_abi() >= 1
                     and ejecutor.landlock_aplica_de_verdad(),
                     "requiere Linux cuyo kernel APLICA Landlock de verdad (no lo finge)")
class TestSoloLecturaLinux(unittest.TestCase):
    def test_escritura_bloqueada_por_kernel(self):
        objetivo = Path(tempfile.gettempdir()) / "kori_sandbox_violacion"
        if objetivo.exists():
            objetivo.unlink()
        r = ejecutor.ejecutar([sys.executable, "-c",
                               f"open({str(objetivo)!r}, 'w').write('x')"],
                              timeout=20, nivel="solo_lectura")
        self.assertNotEqual(r["codigo"], 0, "escribir fuera debe ser denegado por el kernel")
        self.assertFalse(objetivo.exists(), "el archivo no debe haberse creado")
        self.assertTrue(any("Landlock" in g for g in r["garantias"]))

    def test_lectura_sigue_permitida(self):
        r = ejecutor.ejecutar([sys.executable, "-c",
                               "import pathlib; print(pathlib.Path('/etc/hostname').exists())"],
                              timeout=20, nivel="solo_lectura")
        self.assertEqual(r["codigo"], 0)
        self.assertIn("True", r["salida"])

    def test_workspace_permite_escribir_solo_dentro(self):
        with tempfile.TemporaryDirectory(prefix="kori_ws_") as carpeta:
            dentro = Path(carpeta) / "ok.txt"
            r = ejecutor.ejecutar([sys.executable, "-c",
                                   f"open({str(dentro)!r}, 'w').write('hola')"],
                                  timeout=20, nivel="workspace", escritura=carpeta)
            self.assertEqual(r["codigo"], 0, f"error: {r['error'][:300]}")
            self.assertTrue(dentro.exists())
            fuera = Path(tempfile.gettempdir()) / "kori_sandbox_fuera_ws"
            r2 = ejecutor.ejecutar([sys.executable, "-c",
                                    f"open({str(fuera)!r}, 'w').write('x')"],
                                   timeout=20, nivel="workspace", escritura=carpeta)
            self.assertNotEqual(r2["codigo"], 0)
            self.assertFalse(fuera.exists())

    def test_kernel_que_finge_landlock_se_detecta_y_se_declara(self):
        """En kernels que aceptan las syscalls pero no aplican la restricción
        (contenedores/hipervisores), el ejecutor debe negarse o degradar CON aviso:
        la garantía jamás se declara si no existe."""
        nivel_max = ejecutor.estado()["nivel_maximo"]
        if nivel_max == "solo_lectura":  # kernel honesto: la sonda no cambia nada
            self.skipTest("este kernel aplica Landlock; el escenario de farsa no aplica")
        r = ejecutor.ejecutar([sys.executable, "-c", "print('x')"],
                              timeout=10, nivel="solo_lectura", estricto=False)
        self.assertEqual(r["nivel_aplicado"], "recursos")
        self.assertTrue(any("no aplica" in a for a in r["avisos"]),
                        "la farsa del kernel se declara en los avisos")

    def test_estricto_niega_si_landlock_no_esta(self):
        with patch.object(ejecutor, "_landlock_abi", return_value=0):
            r = ejecutor.ejecutar([sys.executable, "-c", "print(1)"],
                                  timeout=10, nivel="solo_lectura", estricto=True)
        self.assertEqual(r["codigo"], None, "estricto: no se ejecuta nada sin garantía")
        self.assertIn("No se ejecutó", r["fallo"])

    def test_no_estricto_degrada_con_aviso_honesto(self):
        with patch.object(ejecutor, "_landlock_abi", return_value=0):
            r = ejecutor.ejecutar([sys.executable, "-c", "print('degradado')"],
                                  timeout=10, nivel="solo_lectura", estricto=False)
        self.assertEqual(r["codigo"], 0)
        self.assertEqual(r["nivel_aplicado"], "recursos")
        self.assertTrue(any("Landlock" in a or "no está disponible" in a for a in r["avisos"]),
                        "la degradación se declara, nunca se oculta")


@unittest.skipUnless(ES_WINDOWS, "requiere Windows real (Job Object)")
class TestJobObjectWindows(unittest.TestCase):
    def test_el_hijo_nace_en_la_jaula_sin_ventana(self):
        r = ejecutor.ejecutar([sys.executable, "-c", "print('jaula windows')"],
                              timeout=20, nivel="recursos")
        self.assertEqual(r["codigo"], 0, f"error: {r['fallo'] or r['error']}")
        self.assertIn("jaula windows", r["salida"])

    def test_timeout_termina_el_trabajo_completo(self):
        r = ejecutor.ejecutar([sys.executable, "-c", HOGAR_NIETO],
                              timeout=4, nivel="recursos")
        self.assertTrue(r["detuvo_arbol"])
        pid_nieto = int(r["salida"].split()[0])
        time.sleep(0.5)
        self.assertFalse(ejecutor._vivo(pid_nieto))

    def test_techo_de_memoria_del_trabajo(self):
        r = ejecutor.ejecutar([sys.executable, "-c", "x = bytearray(2 * 1024 * 1024 * 1024)"],
                              timeout=40, nivel="recursos", memoria_mb=768)
        self.assertNotEqual(r["codigo"], 0)


class TestSinAislamiento(unittest.TestCase):
    def test_nivel_explicito_corre_y_declara(self):
        r = ejecutor.ejecutar([sys.executable, "-c", "print('libre')"],
                              timeout=10, nivel="sin_aislamiento")
        self.assertEqual(r["codigo"], 0)
        self.assertIn("sin aislamiento", " ".join(r["garantias"]))


if __name__ == "__main__":
    unittest.main()
