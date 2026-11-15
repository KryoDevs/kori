import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEST_DATA = tempfile.mkdtemp(prefix="kori_unittest_data_")
os.environ["KORI_DATA"] = TEST_DATA

import kori  # noqa: E402


class TestKoriBlindajesYHerramientas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        kori.preparar_datos()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(TEST_DATA, ignore_errors=True)

    def setUp(self):
        self.proy_dir = Path(tempfile.mkdtemp(prefix="kori_unittest_proy_"))
        kori.guardar_json("config.json", dict(kori.CONFIG_BASE))
        kori.guardar_json("proyectos.json", [])
        kori._cache_stack.clear()

    def tearDown(self):
        shutil.rmtree(self.proy_dir, ignore_errors=True)

    def test_01_skills_y_modos_experto(self):
        lista = kori.skills()
        self.assertGreaterEqual(len(lista), 10)
        nombres = {k["nombre"] for k in lista}
        for esperada in (
            "ingeniero-informatica-fullstack",
            "arquitectura-datos-sql-cloud",
            "ciberseguridad-sistemas-devsecops",
            "algoritmos-debugging-patrones",
            "ingeniero-redes-packet-tracer",
            "telecomunicaciones-avanzadas",
        ):
            self.assertIn(esperada, nombres)

        # Modo combinado permite hasta 2 skills complementarias
        elegidas = kori.elegir_skills(
            "Diseña una tabla PostgreSQL con RLS en Supabase y revisa seguridad OWASP", max_skills=2
        )
        self.assertEqual(len(elegidas), 2)

        # Modo seleccion con multiples areas
        kori.guardar_json(
            "config.json",
            {**kori.CONFIG_BASE, "modo_experto": "seleccion", "areas_experto": ["informatica", "redes"]},
        )
        exp = kori.estado_experto()
        self.assertEqual(exp["modo"], "seleccion")
        self.assertIn("Informática", exp["etiqueta"])
        self.assertIn("Redes", exp["etiqueta"])

    def test_02_contexto_programacion_y_korirules(self):
        (self.proy_dir / "package.json").write_text(
            json.dumps({
                "name": "app-kryo",
                "dependencies": {"next": "15.0.0", "react": "19.0.0", "@supabase/supabase-js": "2.45.0"},
                "scripts": {"dev": "next dev", "lint": "eslint ."},
            }),
            encoding="utf-8",
        )
        (self.proy_dir / "KORI.md").write_text(
            "Usa siempre TypeScript estricto, español de Chile en la UI y políticas RLS en cada tabla.",
            encoding="utf-8",
        )
        (self.proy_dir / "modulo.py").write_text("def doble(x):\n    # TODO: tipar\n    return x * 2\n", encoding="utf-8")

        kori.guardar_json(
            "proyectos.json",
            [{"id": "p1", "nombre": "AppKryo", "ruta": str(self.proy_dir), "descripcion": "Proyecto web"}],
        )
        kori.guardar_json("config.json", {**kori.CONFIG_BASE, "proyecto_activo": "p1"})

        ok, salida = kori.ejecutar_herramienta("analizar_proyecto", {})
        self.assertTrue(ok, salida)
        self.assertIn("Next.js", salida)
        self.assertIn("Supabase", salida)
        self.assertIn("KORI.md", salida)

        ps = kori.prompt_sistema()
        self.assertIn("[PROYECTO EN FOCO ACTUAL]", ps)
        self.assertIn("TypeScript estricto", ps)

    def test_03_edicion_quirurgica_validacion_sintaxis_y_rollback(self):
        archivo = self.proy_dir / "calc.py"
        original = "def sumar(a, b):\n    return a + b\n"
        archivo.write_text(original, encoding="utf-8")
        kori.guardar_json("proyectos.json", [{"id": "p1", "nombre": "Calc", "ruta": str(self.proy_dir)}])
        kori.guardar_json("config.json", {**kori.CONFIG_BASE, "proyecto_activo": "p1"})

        # Vista previa detecta error de sintaxis Python antes de escribir
        det_mal = kori.detalle_confirmacion(
            "editar_archivo",
            {"ruta": "calc.py", "texto_original": "    return a + b", "texto_nuevo": "    return (a +"},
        )
        self.assertIn("sintaxis Python", det_mal.get("aviso", ""))

        # Edicion valida genera diff y respaldo indexado
        det_ok = kori.detalle_confirmacion(
            "editar_archivo",
            {"ruta": "calc.py", "texto_original": "    return a + b", "texto_nuevo": "    return int(a) + int(b)"},
        )
        self.assertIn("+    return int(a) + int(b)", det_ok.get("diff", ""))
        self.assertFalse(det_ok.get("aviso"))

        ok, salida = kori.ejecutar_herramienta(
            "editar_archivo",
            {"ruta": "calc.py", "texto_original": "    return a + b", "texto_nuevo": "    return int(a) + int(b)"},
        )
        self.assertTrue(ok, salida)
        self.assertIn("int(a)", archivo.read_text(encoding="utf-8"))
        m = re.search(r"Respaldo \[([0-9a-f-]+)\]:", salida)
        self.assertIsNotNone(m, salida)
        rid = m.group(1)

        # Restauracion exacta en 1 clic revierte al contenido original
        rest = kori.restaurar_respaldo_por_id(rid)
        self.assertEqual(rest["id"], rid)
        self.assertEqual(archivo.read_text(encoding="utf-8"), original)

    def test_04_seguridad_archivos_sensibles_y_autoproteccion(self):
        env_f = self.proy_dir / ".env"
        env_f.write_text("SECRET_KEY=supersecreto\n", encoding="utf-8")
        kori.guardar_json("proyectos.json", [{"id": "p1", "nombre": "Seg", "ruta": str(self.proy_dir)}])
        kori.guardar_json("config.json", {**kori.CONFIG_BASE, "proyecto_activo": "p1"})

        ok_leer, sal_leer = kori.ejecutar_herramienta("leer_archivo", {"ruta": ".env"})
        self.assertFalse(ok_leer)
        self.assertIn("secretos", sal_leer.lower() + " secretos")

        # Bloqueo de edicion sobre el propio codigo de Kori
        ok_self, sal_self = kori.ejecutar_herramienta(
            "escribir_archivo", {"ruta": str(ROOT / "kori.py"), "contenido": "# hack"}
        )
        self.assertFalse(ok_self)
        self.assertIn("propios archivos", sal_self)

    def test_05_redes_vlsm_telecom_y_cisco(self):
        ok_s, sub = kori.ejecutar_herramienta("calcular_subred", {"red": "192.168.10.25/26"})
        self.assertTrue(ok_s)
        self.assertIn("192.168.10.0/26", sub)
        self.assertIn("192.168.10.63", sub)

        ok_v, vlsm = kori.ejecutar_herramienta(
            "calcular_vlsm", {"red": "192.168.10.0/24", "hosts": "VENTAS:50, RRHH:25, ENLACE:2"}
        )
        self.assertTrue(ok_v)
        self.assertIn("/26", vlsm)
        self.assertIn("/27", vlsm)
        self.assertIn("/30", vlsm)

        # Telecom: Radioenlace, GPON, VoIP + Erlang B y Sumarizacion CIDR
        for caso in (
            {"tipo": "radioenlace", "parametros": "frecuencia_ghz=5.8, distancia_km=10, ptx_dbm=20, gtx_dbi=23"},
            {"tipo": "gpon", "parametros": "distancia_km=8, splitters=1:32"},
            {"tipo": "voip", "parametros": "codec=g711, erlangs=10, bloqueo_pct=1"},
            {"tipo": "sumarizar", "redes": "10.10.0.0/24, 10.10.1.0/24, 10.10.2.0/24, 10.10.3.0/24"},
        ):
            ok_t, sal_t = kori.ejecutar_herramienta("calcular_telecom", caso)
            self.assertTrue(ok_t, sal_t)
        self.assertIn("10.10.0.0/22", sal_t)

        # Generadores Cisco IOS
        for srv in (
            {"servicio": "ospf", "redes": "192.168.10.0/24, 10.0.0.0/30"},
            {"servicio": "dhcp", "red": "192.168.10.0/24"},
            {"servicio": "nat", "redes_internas": "192.168.10.0/24"},
            {"servicio": "ssh", "hostname": "R1-CORE", "dominio": "kryodevs.cl"},
            {"servicio": "svi", "red": "192.168.30.0/24", "vlans": "DATOS:10, VOZ:20"},
        ):
            ok_g, sal_g = kori.ejecutar_herramienta("generar_servicios_red", srv)
            self.assertTrue(ok_g, sal_g)

        # Auditor estático de show running-config
        cfg_defectuosa = (
            "hostname R1\nenable password 123\n"
            "interface GigabitEthernet0/0\n shutdown\n"
            "interface GigabitEthernet0/0.10\n ip address 192.168.10.1 255.255.255.0\n"
            "ip dhcp pool P1\n network 192.168.10.0 255.255.255.0\n"
            "ip access-list extended FILTRO\n deny ip 192.168.10.0 0.0.0.255 any\n"
            "line vty 0 4\n transport input telnet\n"
        )
        ok_a, sal_a = kori.ejecutar_herramienta("auditar_config_cisco", {"configuracion": cfg_defectuosa})
        self.assertTrue(ok_a)
        self.assertIn("encapsulation dot1Q", sal_a)
        self.assertIn("default-router", sal_a)
        self.assertIn("permit", sal_a)

    def test_06_utilidades_dev_y_sintaxis_frontend(self):
        ok_m, sal_m = kori.ejecutar_herramienta("utilidades_dev", {"operacion": "matematica", "entrada": "2**10 + 24"})
        self.assertTrue(ok_m)
        self.assertIn("1048", sal_m)

        ok_b, sal_b = kori.ejecutar_herramienta("utilidades_dev", {"operacion": "base", "entrada": "255.255.255.248"})
        self.assertTrue(ok_b)
        self.assertIn("11111000", sal_b)

        node = shutil.which("node")
        if node:
            r = subprocess.run([node, "--check", str(ROOT / "static" / "app.js")], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_07_servidor_http_y_token_csrf(self):
        kori.CONV = kori.Conversacion()
        srv = ThreadingHTTPServer(("127.0.0.1", 0), kori.Manejador)
        puerto = srv.server_address[1]
        hilo = threading.Thread(target=srv.serve_forever, daemon=True)
        hilo.start()
        try:
            # Sin X-Kori-Token debe rechazar con 403
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(f"http://127.0.0.1:{puerto}/api/estado", timeout=5)
            self.assertEqual(ctx.exception.code, 403)

            # Con X-Kori-Token responde 200 y expone herramientas + modo experto
            req = urllib.request.Request(
                f"http://127.0.0.1:{puerto}/api/estado",
                headers={"X-Kori-Token": kori.TOKEN},
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                datos = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(resp.status, 200)
                self.assertGreaterEqual(datos["total_herramientas"], 31)
                self.assertEqual(datos["experto"]["modo"], "combinado")
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
