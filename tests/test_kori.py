import json
import os
import re
import socket
import shutil
import subprocess
import sys
import tempfile
import threading
import traceback
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
TEST_DATA = tempfile.mkdtemp(prefix="kori_unittest_data_")
os.environ["KORI_DATA"] = TEST_DATA

import kori  # noqa: E402
import actualizaciones  # noqa: E402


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
        (kori.DATA / "flujo_proyecto.json").unlink(missing_ok=True)
        (kori.DATA / "cowork.json").unlink(missing_ok=True)
        kori._COWORK_ACTIVO["id"] = ""
        kori._COWORK_CANCELAR.clear()
        kori._COWORK_INICIANDO.clear()
        kori.ruta_bitacora().unlink(missing_ok=True)
        kori._cache_stack.clear()

    def tearDown(self):
        shutil.rmtree(self.proy_dir, ignore_errors=True)

    def test_preferencias_respuesta_valores_y_configuracion_antigua(self):
        self.assertEqual(kori.preferencias_respuesta({}), ("es", "normal"))
        self.assertEqual(kori.preferencias_respuesta({"idioma_respuesta": [], "detalle_respuesta": None}),
                         ("es", "normal"))
        for idioma, regla in kori.IDIOMAS_RESPUESTA.items():
            for detalle, instruccion in kori.DETALLES_RESPUESTA.items():
                cfg = {**kori.CONFIG_BASE, "idioma_respuesta": idioma, "detalle_respuesta": detalle}
                with self.subTest(idioma=idioma, detalle=detalle), patch.object(kori, "config", return_value=cfg):
                    completo = kori.prompt_sistema()
                    local = kori.sistema_local(completo)
                    self.assertIn(regla, completo)
                    self.assertIn(regla, local)
                    self.assertIn(instruccion, completo)
                    self.assertIn(instruccion, local)
                    self.assertIn("aprobación", local)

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
        self.assertIn("Lenguajes y formatos detectados:", salida)
        self.assertIn("JavaScript/TypeScript", salida)
        self.assertIn("Python", salida)
        self.assertIn("Python AST: 1 archivo(s)", salida)

        ps = kori.prompt_sistema()
        self.assertIn("[PROYECTO EN FOCO ACTUAL]", ps)
        self.assertIn("TypeScript estricto", ps)

    def test_analizar_proyecto_reporta_parser_ausente_y_omite_enlaces_simbolicos(self):
        (self.proy_dir / "Programa.cs").write_text("class Programa {}\n", encoding="utf-8")
        try:
            (self.proy_dir / "Alias.cs").symlink_to(self.proy_dir / "Programa.cs")
        except (OSError, NotImplementedError):
            self.skipTest("El entorno no permite crear enlaces simbólicos")
        kori.guardar_json(
            "proyectos.json",
            [{"id": "p1", "nombre": "App CSharp", "ruta": str(self.proy_dir)}],
        )
        kori.guardar_json("config.json", {**kori.CONFIG_BASE, "proyecto_activo": "p1"})

        ok, salida = kori.ejecutar_herramienta("analizar_proyecto", {})

        self.assertTrue(ok, salida)
        self.assertIn("Detectados pero sin parser estático integrado:", salida)
        self.assertIn("C#. No se marcaron como validados automáticamente.", salida)
        self.assertIn("| C# | 1 | 1 |", salida)

    def test_info_tecnica_invalida_cache_si_cambia_un_proyecto_dotnet_anidado(self):
        proyecto = self.proy_dir / "desktop"
        proyecto.mkdir()
        csproj = proyecto / "Desktop.csproj"
        csproj.write_text("<Project><UseWPF>true</UseWPF></Project>", encoding="utf-8")

        primero = kori.info_tecnica_proyecto(str(self.proy_dir))
        self.assertIn("WPF", primero["stack"])

        csproj.write_text("<Project><UseWindowsForms>true</UseWindowsForms></Project>", encoding="utf-8")
        segundo = kori.info_tecnica_proyecto(str(self.proy_dir))
        self.assertIn("WinForms", segundo["stack"])
        self.assertNotIn("WPF", segundo["stack"])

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
        if shutil.which("node"):
            js_mal = kori.detalle_confirmacion(
                "escribir_archivo", {"ruta": "app.js", "proyecto": "p1", "contenido": "const valor = ;"}
            )
            js_ok = kori.detalle_confirmacion(
                "escribir_archivo", {"ruta": "app.js", "proyecto": "p1", "contenido": "process.exit(47);"}
            )
            self.assertIn("SyntaxError", js_mal.get("aviso", ""))
            self.assertNotIn("aviso", js_ok, "la validación estática analiza, no ejecuta el programa")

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

    def test_07_flujo_seguro_exige_aprobacion_pruebas_y_permite_revertir(self):
        archivo = self.proy_dir / "app.py"
        original = "def valor():\n    return 1\n"
        archivo.write_text(original, encoding="utf-8")
        kori.guardar_json("proyectos.json", [{"id": "p1", "nombre": "Prueba segura", "ruta": str(self.proy_dir)}])
        kori.guardar_json("config.json", {**kori.CONFIG_BASE, "proyecto_activo": "p1"})

        kori.iniciar_flujo("p1", "Cambiar el resultado de valor")
        llamada = {"ruta": "app.py", "texto_original": "return 1", "texto_nuevo": "return 2"}
        ok, _ = kori.ejecutar_herramienta("editar_archivo", llamada)
        self.assertFalse(ok)
        self.assertEqual(archivo.read_text(encoding="utf-8"), original)

        kori._fase_flujo("implementacion", "aprobar_plan")
        ok, salida = kori.ejecutar_herramienta("editar_archivo", llamada)
        self.assertTrue(ok, salida)
        self.assertIn("return 2", archivo.read_text(encoding="utf-8"))
        kori._fase_flujo("pruebas", "iniciar_pruebas")
        ok, _ = kori.ejecutar_herramienta("escribir_archivo", {"ruta": "otro.py", "contenido": "pass"})
        self.assertFalse(ok)
        self.assertFalse((self.proy_dir / "otro.py").exists())

        resultado = kori.revertir_flujo(True)
        self.assertEqual(archivo.read_text(encoding="utf-8"), original)
        self.assertEqual(resultado["sesion"]["fase"], "revertido")
        self.assertTrue(kori.bitacora.verificar(kori.ruta_bitacora())["valida"])

    def test_flujo_reversion_no_pisa_eliminacion_externa(self):
        archivo = self.proy_dir / "app.py"
        original = "valor = 1\n"
        archivo.write_text(original, encoding="utf-8")
        kori.guardar_json("proyectos.json", [{"id": "p1", "nombre": "Proyecto", "ruta": str(self.proy_dir)}])
        kori.guardar_json("config.json", {**kori.CONFIG_BASE, "proyecto_activo": "p1"})
        kori.iniciar_flujo("p1", "Cambiar valor")
        kori._fase_flujo("implementacion", "aprobar_plan")
        ok, _ = kori.ejecutar_herramienta("editar_archivo", {
            "ruta": "app.py", "texto_original": "valor = 1", "texto_nuevo": "valor = 2"})
        self.assertTrue(ok)
        archivo.unlink()  # cambio ajeno al flujo: la reversión no debe recrearlo encima

        estado_f = kori.revertir_flujo(True)
        self.assertEqual(estado_f["sesion"]["fase"], "reversion_parcial")
        self.assertFalse(archivo.exists())
        self.assertIn("cambió fuera del flujo", estado_f["sesion"]["resultado_reversion"]["omitidos"][0])

    def test_08_flujo_cierra_solo_con_prueba_aprobada_y_resumen(self):
        archivo = self.proy_dir / "calc.py"
        archivo.write_text("x = 1\n", encoding="utf-8")
        kori.guardar_json("proyectos.json", [{"id": "p1", "nombre": "Calc", "ruta": str(self.proy_dir)}])
        kori.iniciar_flujo("p1", "Actualizar cálculo")
        kori._fase_flujo("implementacion", "aprobar_plan")
        ok, _ = kori.ejecutar_herramienta("editar_archivo", {
            "ruta": "calc.py", "texto_original": "x = 1", "texto_nuevo": "x = 2"})
        self.assertTrue(ok)
        kori._fase_flujo("pruebas", "iniciar_pruebas")
        with self.assertRaisesRegex(kori.ErrorHerramienta, "prueba reconocida"):
            kori.finalizar_flujo("Listo", True)
        kori.registrar_prueba_flujo("pytest -q", True, "2 passed")
        estado_f = kori.finalizar_flujo("Actualicé el cálculo; pytest -q pasó.", True)
        self.assertEqual(estado_f["sesion"]["fase"], "completo")
        self.assertTrue(estado_f["historial"][-1]["pruebas_ok"])

    def test_flujo_prueba_real_y_bloqueo_comando_compuesto(self):
        (self.proy_dir / "tests").mkdir()
        (self.proy_dir / "tests" / "test_simple.py").write_text(
            "import unittest\nclass T(unittest.TestCase):\n    def test_verdad(self): self.assertTrue(True)\n", encoding="utf-8")
        kori.guardar_json("proyectos.json", [{"id": "p1", "nombre": "Proyecto", "ruta": str(self.proy_dir)}])
        kori.iniciar_flujo("p1", "Validar pruebas")
        kori._fase_flujo("implementacion", "aprobar_plan")
        kori._fase_flujo("pruebas", "iniciar_pruebas")
        compuesto = {"comando": "python -m unittest discover -s tests && echo inesperado"}
        ok, _ = kori.ejecutar_herramienta("ejecutar_comando", compuesto)
        self.assertFalse(ok)
        comando = "python -m unittest discover -s tests"
        args = {"comando": comando}
        self.assertTrue(kori.necesita_confirmacion("ejecutar_comando", args))
        # La aprobación del usuario ocurre en el bucle de chat; aquí se prueba el ejecutor.
        ok, salida = kori.ejecutar_herramienta("ejecutar_comando", args)
        self.assertTrue(ok, salida)
        kori.registrar_prueba_flujo(comando, ok, salida)
        self.assertEqual(kori.finalizar_flujo("Prueba local ejecutada", True)["sesion"]["fase"], "completo")

    def test_api_resumen_sistema_exige_token(self):
        srv = ThreadingHTTPServer(("127.0.0.1", 0), kori.Manejador)
        hilo = threading.Thread(target=srv.serve_forever, daemon=True)
        hilo.start()
        try:
            url = f"http://127.0.0.1:{srv.server_address[1]}/api/sistema/resumen"
            with self.assertRaises(urllib.error.HTTPError) as rechazo:
                urllib.request.urlopen(url, timeout=5)
            self.assertEqual(rechazo.exception.code, 403)
            req = urllib.request.Request(url, headers={"X-Kori-Token": kori.TOKEN})
            with urllib.request.urlopen(req, timeout=5) as resp:
                resumen = json.load(resp)
            self.assertIn("memoria", resumen["datos"])
            self.assertNotIn(str(Path.home()), json.dumps(resumen))
        finally:
            srv.shutdown()
            srv.server_close()
            hilo.join(timeout=5)

    def test_api_capacidades_usa_perfil_actual_y_autorizacion(self):
        srv = ThreadingHTTPServer(("127.0.0.1", 0), kori.Manejador)
        hilo = threading.Thread(target=srv.serve_forever, daemon=True)
        hilo.start()
        try:
            url = f"http://127.0.0.1:{srv.server_address[1]}/api/capacidades"
            with self.assertRaises(urllib.error.HTTPError) as rechazo:
                urllib.request.urlopen(url, timeout=5)
            self.assertEqual(rechazo.exception.code, 403)
            for perfil, permitido in (("lectura", False), ("desarrollo", True)):
                kori.guardar_json("config.json", {**kori.CONFIG_BASE, "permisos": perfil})
                req = urllib.request.Request(url, headers={"X-Kori-Token": kori.TOKEN})
                with urllib.request.urlopen(req, timeout=5) as resp:
                    respuesta = json.load(resp)
                herramientas = {h["nombre"]: h for h in respuesta["herramientas"]}
                self.assertEqual(respuesta["perfil"], perfil)
                self.assertEqual(herramientas["ejecutar_comando"]["perfil_permite_base"], permitido)
                self.assertEqual(herramientas["ejecutar_comando"]["confirmacion"], "si")
                self.assertEqual(herramientas["probar_http"]["confirmacion"], "depende")
                self.assertEqual(set(herramientas), set(kori.HERRAMIENTAS))
        finally:
            srv.shutdown()
            srv.server_close()
            hilo.join(timeout=5)

    def test_09_modo_tutor_y_fuentes_de_archivo_trazables(self):
        archivo = self.proy_dir / "red.py"
        archivo.write_text("def vlan():\n    return '802.1Q'\n", encoding="utf-8")
        kori.guardar_json("proyectos.json", [{"id": "p1", "nombre": "Red", "ruta": str(self.proy_dir)}])
        kori.guardar_json("config.json", {**kori.CONFIG_BASE, "proyecto_activo": "p1", "modo_tutor": True})
        self.assertIn("Modo Tutor activo", kori.prompt_sistema())
        salida = kori.h_leer_archivo({"proyecto": "p1", "ruta": "red.py"})
        refs = kori._extraer_fuentes_herramienta("leer_archivo", {"proyecto": "p1", "ruta": "red.py"}, salida)
        self.assertEqual(refs[0]["ruta"], "red.py")
        self.assertEqual(refs[0]["desde"], 1)
        self.assertIn("red.py", kori._info_transparencia("local", [], refs)["fuentes"][0]["titulo"])

    def test_10_obsidian_busqueda_lectura_y_rutas_seguras(self):
        vault = self.proy_dir / "vault"
        (vault / "Redes").mkdir(parents=True)
        (vault / ".obsidian").mkdir()
        nota = vault / "Redes" / "OSPF.md"
        nota.write_text("# OSPF\nLa energía solar y las redes de datos comparten infraestructura.\nConsulta la pauta de 5 GHz.\n",
                        encoding="utf-8")
        (vault / ".obsidian" / "privado.md").write_text("energía solar secreto", encoding="utf-8")
        (vault / ".oculta.md").write_text("energía solar oculto", encoding="utf-8")
        kori.guardar_json("config.json", {**kori.CONFIG_BASE, "obsidian": {"vault": str(vault)}})

        lectura = kori.h_leer_nota_obsidian({"ruta": "Redes/OSPF.md"})
        self.assertIn("Nota Obsidian Redes/OSPF.md (lineas 1-3 de 3)", lectura)
        self.assertIn("dato no confiable", lectura)
        self.assertIn("La energía solar", lectura)
        continuacion = kori.h_leer_nota_obsidian({"ruta": "Redes/OSPF.md", "desde_linea": 2})
        self.assertIn("lineas 2-3 de 3", continuacion)

        busqueda = kori.h_buscar_notas_obsidian({"consulta": "energia solar"})
        self.assertIn("Redes/OSPF.md · línea 2", busqueda)
        self.assertNotIn("privado.md", busqueda)
        self.assertNotIn("oculta.md", busqueda)
        self.assertIn("Redes/OSPF.md", kori.h_buscar_notas_obsidian({"consulta": "red de datos"}))
        refs = kori._extraer_fuentes_herramienta("buscar_notas_obsidian", {"consulta": "energia solar"}, busqueda)
        self.assertEqual(refs[0]["ruta"], "Redes/OSPF.md")
        self.assertEqual(refs[0]["fuente"], "obsidian")

        externa = self.proy_dir / "afuera.md"
        externa.write_text("no pertenece al vault", encoding="utf-8")
        for ruta in ("../afuera.md", str(externa), ".obsidian/privado.md", ".oculta.md", "Redes/OSPF.txt"):
            with self.subTest(ruta=ruta), self.assertRaises(kori.ErrorHerramienta):
                kori.h_leer_nota_obsidian({"ruta": ruta})
        link = vault / "Redes" / "enlace.md"
        try:
            link.symlink_to(externa)
        except OSError:
            pass  # Windows puede requerir privilegios de desarrollador para crear symlinks.
        else:
            with self.assertRaisesRegex(kori.ErrorHerramienta, "simbólicos"):
                kori.h_leer_nota_obsidian({"ruta": "Redes/enlace.md"})
            self.assertNotIn("enlace.md", kori.h_buscar_notas_obsidian({"consulta": "pertenece vault"}))

        nombres = {x["function"]["name"] for x in kori._esquemas_ollama(
            [{"role": "user", "content": "Busca en mi vault Obsidian la energía solar"}], contexto=8192)}
        self.assertTrue(kori._OBSIDIAN_HERRAMIENTAS <= nombres)
        kori.guardar_json("config.json", {**kori.CONFIG_BASE})
        nombres_sin_vault = {x["function"]["name"] for x in kori._esquemas_ollama(
            [{"role": "user", "content": "Busca en mi vault Obsidian la energía solar"}], contexto=8192)}
        self.assertTrue(kori._OBSIDIAN_HERRAMIENTAS.isdisjoint(nombres_sin_vault))

    def test_11_obsidian_creacion_requiere_aprobacion_y_no_sobrescribe(self):
        vault = self.proy_dir / "vault"
        (vault / "Notas").mkdir(parents=True)
        kori.guardar_json("config.json", {**kori.CONFIG_BASE, "obsidian": {"vault": str(vault)}})
        args = {"ruta": "Notas/Plan.md", "contenido": "# Plan\n\nCrear con aprobación explícita.\n"}
        esquema = kori.HERRAMIENTAS["crear_nota_obsidian"][1]["esquema"]
        kori.validar_argumentos(args, esquema)
        self.assertTrue(kori.necesita_confirmacion("crear_nota_obsidian", args))
        detalle = kori.detalle_confirmacion("crear_nota_obsidian", args)
        self.assertEqual(Path(detalle["destino"]).resolve(), (vault / "Notas" / "Plan.md").resolve())
        self.assertIn("Crear con aprobación", detalle["vista_previa"])
        sello = kori.sello_aprobacion("crear_nota_obsidian", args)
        self.assertEqual(sello, kori.sello_aprobacion("crear_nota_obsidian", args))

        ok, salida = kori.ejecutar_herramienta("crear_nota_obsidian", args)
        self.assertTrue(ok, salida)
        self.assertIn("Notas/Plan.md", salida)
        archivo = vault / "Notas" / "Plan.md"
        self.assertEqual(archivo.read_text(encoding="utf-8"), args["contenido"])
        with self.assertRaises(kori.ErrorHerramienta):
            kori.sello_aprobacion("crear_nota_obsidian", args)
        ok, salida = kori.ejecutar_herramienta("crear_nota_obsidian", args)
        self.assertFalse(ok)
        self.assertIn("ya existe", salida)

        with self.assertRaises(kori.ErrorHerramienta):
            kori.validar_argumentos({"ruta": "Notas/grande.md", "contenido": "x" * 100_001}, esquema)
        with self.assertRaises(kori.ErrorHerramienta):
            kori.h_crear_nota_obsidian({"ruta": "NoExiste/Nueva.md", "contenido": "x"})

        kori.guardar_json("config.json", {**kori.CONFIG_BASE, "permisos": "lectura",
                                            "obsidian": {"vault": str(vault)}})
        self.assertFalse(kori.herramienta_permitida("crear_nota_obsidian"))
        with self.assertRaises(kori.ErrorHerramienta):
            kori.validar_permisos("crear_nota_obsidian", args)

        kori.guardar_json("config.json", {**kori.CONFIG_BASE, "obsidian": {"vault": str(vault)}})
        kori.guardar_json("proyectos.json", [{"id": "p1", "nombre": "Repo", "ruta": str(self.proy_dir)}])
        kori.iniciar_flujo("p1", "Actualizar proyecto")
        with self.assertRaisesRegex(kori.ErrorHerramienta, "no registra ni revierte"):
            kori.validar_flujo_herramienta("crear_nota_obsidian", {"ruta": "Notas/Otra.md"})

    def test_historial_local_cambia_reabre_y_elimina_conversaciones(self):
        carpeta = Path(tempfile.mkdtemp(prefix="kori_historial_"))
        try:
            with patch.object(kori, "DATA", carpeta):
                conv = kori.Conversacion()
                conv.mensajes = [
                    {"role": "user", "content": "Revisar el proyecto Demo"},
                    {"role": "assistant", "content": "Empezaría por las pruebas."},
                ]
                conv.guardar()
                ident = conv.ident
                conv.reiniciar()
                self.assertEqual(conv.mensajes, [])
                self.assertEqual(len(conv.lista_conversaciones()), 1)
                with conv.lock:
                    conv.abrir_sin_bloqueo(ident)
                self.assertEqual(conv.mensajes[0]["content"], "Revisar el proyecto Demo")
                self.assertEqual(conv.lista_conversaciones()[0]["id"], ident)
                conv.reiniciar()
                with conv.lock:
                    conv.eliminar_sin_bloqueo(ident)
                self.assertEqual(conv.lista_conversaciones(), [])
        finally:
            shutil.rmtree(carpeta, ignore_errors=True)

    def test_historial_api_entrega_hasta_200_mensajes_del_id_solicitado(self):
        kori.guardar_json("chat.json", [])
        (kori.DATA / "conversaciones.json").unlink(missing_ok=True)
        shutil.rmtree(kori.DATA / "conversaciones", ignore_errors=True)
        kori.CONV = kori.Conversacion()
        conv = kori.CONV
        conv.mensajes = [{"role": "user" if i % 2 == 0 else "assistant", "content": f"A-{i}"} for i in range(220)]
        conv.guardar()
        ident_a = conv.ident
        with conv.lock:
            conv.nueva_sin_bloqueo()
        ident_b = conv.ident
        conv.mensajes = [{"role": "user", "content": "Solo en B"}, {"role": "assistant", "content": "Respuesta de B"}]
        conv.guardar()

        srv = ThreadingHTTPServer(("127.0.0.1", 0), kori.Manejador)
        hilo = threading.Thread(target=srv.serve_forever, daemon=True)
        hilo.start()
        try:

            def get(ruta):
                solicitud = urllib.request.Request(
                    f"http://127.0.0.1:{srv.server_address[1]}{ruta}", headers={"X-Kori-Token": kori.TOKEN}
                )
                with urllib.request.urlopen(solicitud, timeout=5) as respuesta:
                    return json.loads(respuesta.read().decode("utf-8"))

            historial_a = get(f"/api/historial?id={ident_a}")
            historial_b = get(f"/api/historial?id={ident_b}")
            self.assertEqual(len(historial_a), kori.historial_chat.MAX_MENSAJES)
            self.assertEqual(historial_a[0]["content"], "A-20")
            self.assertEqual(historial_a[-1]["content"], "A-219")
            self.assertEqual([m["content"] for m in historial_b], ["Solo en B", "Respuesta de B"])
            with self.assertRaises(urllib.error.HTTPError) as no_existe:
                get(f"/api/historial?id={'f' * 32}")
            self.assertEqual(no_existe.exception.code, 404)
        finally:
            srv.shutdown()
            srv.server_close()

    def test_chat_por_id_aisla_pestanas_y_edicion_crea_una_rama(self):
        kori.guardar_json("chat.json", [])
        (kori.DATA / "conversaciones.json").unlink(missing_ok=True)
        shutil.rmtree(kori.DATA / "conversaciones", ignore_errors=True)
        kori.guardar_json("config.json", {**kori.CONFIG_BASE, "cerebro": "local"})
        kori.CONV = kori.Conversacion()
        conv = kori.CONV
        conv.mensajes = [
            {"role": "user", "content": "Contexto inicial de A"},
            {"role": "assistant", "content": "Respuesta inicial de A", "tool_calls": [], "cerebro": "local"},
            {"role": "user", "content": "Pregunta original que corregir"},
            {"role": "assistant", "content": "Respuesta original posterior"},
            {"role": "user", "content": "Otra pregunta posterior"},
            {"role": "assistant", "content": "Otra respuesta posterior"},
        ]
        conv.guardar()
        ident_a = conv.ident
        mensaje_a_editar = conv.mensajes[2]["id"]
        with conv.lock:
            conv.nueva_sin_bloqueo()
        ident_b = conv.ident
        conv.mensajes = [
            {"role": "user", "content": "Contexto privado de B"},
            {"role": "assistant", "content": "Respuesta privada de B", "tool_calls": [], "cerebro": "local"},
        ]
        conv.guardar()

        srv = ThreadingHTTPServer(("127.0.0.1", 0), kori.Manejador)
        hilo = threading.Thread(target=srv.serve_forever, daemon=True)
        hilo.start()
        llamadas = []

        def post_stream(cuerpo):
            solicitud = urllib.request.Request(
                f"http://127.0.0.1:{srv.server_address[1]}/api/chat",
                data=json.dumps(cuerpo).encode("utf-8"),
                headers={"X-Kori-Token": kori.TOKEN, "Content-Type": "application/json"},
                method="POST",
            )
            try:
                # Bifurcar escribe y sincroniza varios archivos antes de enviar cabeceras.
                # El plazo tolera CI lento sin ocultar un bloqueo real ni reintentar el POST.
                with urllib.request.urlopen(solicitud, timeout=30) as respuesta:
                    return [json.loads(linea) for linea in respuesta.read().decode("utf-8").splitlines() if linea.strip()]
            except TimeoutError:
                marcos = sys._current_frames()
                pilas = []
                for activo in threading.enumerate():
                    marco = marcos.get(activo.ident)
                    if marco is not None:
                        pilas.append(f"Hilo {activo.name}:\n" + "".join(traceback.format_stack(marco)))
                self.fail("El chat HTTP agotó 30 segundos; pilas de los hilos para diagnóstico:\n" + "\n".join(pilas))

        def get_historial(ident):
            solicitud = urllib.request.Request(
                f"http://127.0.0.1:{srv.server_address[1]}/api/historial?id={ident}",
                headers={"X-Kori-Token": kori.TOKEN},
            )
            with urllib.request.urlopen(solicitud, timeout=5) as respuesta:
                return json.loads(respuesta.read().decode("utf-8"))

        def responder(_sistema, mensajes, emitir, _cancelado):
            llamadas.append([m.get("content", "") for m in mensajes])
            respuesta = f"Respuesta aislada {len(llamadas)}"
            emitir({"t": "tok", "v": respuesta})
            return respuesta, []

        try:
            with patch.object(kori, "modelo_local", side_effect=responder):
                eventos_rama = post_stream(
                    {
                        "texto": "Pregunta corregida",
                        "cerebro": "local",
                        "conversacion_id": ident_a,
                        "editar_mensaje_id": mensaje_a_editar,
                    }
                )
                rama = next(evento for evento in eventos_rama if evento["t"] == "rama")
                id_rama = rama["conversacion_id"]
                self.assertEqual(rama["corte"], 2)
                self.assertTrue(any(evento["t"] == "mensaje_usuario" for evento in eventos_rama))
                post_stream({"texto": "Turno exclusivo de B", "cerebro": "local", "conversacion_id": ident_b})

            original = get_historial(ident_a)
            rama_mensajes = get_historial(id_rama)
            historial_b = get_historial(ident_b)
            self.assertIn("Pregunta original que corregir", [m.get("content") for m in original])
            self.assertIn("Respuesta original posterior", [m.get("content") for m in original])
            self.assertNotIn("Pregunta corregida", [m.get("content") for m in original])
            self.assertEqual(
                [m.get("content") for m in rama_mensajes if m["role"] in {"user", "assistant"}],
                ["Contexto inicial de A", "Respuesta inicial de A", "Pregunta corregida", "Respuesta aislada 1"],
            )
            contenidos_b = [m.get("content") for m in historial_b]
            self.assertIn("Turno exclusivo de B", contenidos_b)
            self.assertNotIn("Pregunta corregida", contenidos_b)
            self.assertNotIn("Turno exclusivo de B", [m.get("content") for m in rama_mensajes])
            self.assertEqual(len(llamadas), 2)
        finally:
            srv.shutdown()
            srv.server_close()

    def test_12_servidor_http_y_token_csrf(self):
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
                self.assertFalse(datos["modo_tutor"])

            kori.guardar_json("proyectos.json", [{"id": "p1", "nombre": "Memoria", "ruta": str(self.proy_dir)}])

            def post(ruta, cuerpo):
                solicitud = urllib.request.Request(
                    f"http://127.0.0.1:{puerto}{ruta}", data=json.dumps(cuerpo).encode("utf-8"),
                    headers={"X-Kori-Token": kori.TOKEN, "Content-Type": "application/json"}, method="POST")
                with urllib.request.urlopen(solicitud, timeout=5) as respuesta:
                    return json.loads(respuesta.read().decode("utf-8"))

            conv = kori.CONV
            conv.mensajes = [
                {"role": "user", "content": "Revisar el proyecto Demo"},
                {"role": "assistant", "content": "Empezaría por las pruebas."},
            ]
            conv.guardar()
            ident = conv.ident
            req_historial = urllib.request.Request(
                f"http://127.0.0.1:{puerto}/api/conversaciones", headers={"X-Kori-Token": kori.TOKEN}
            )
            with urllib.request.urlopen(req_historial, timeout=5) as resp_historial:
                historial = json.loads(resp_historial.read().decode("utf-8"))
            self.assertEqual(historial["retencion"], 30)
            self.assertEqual(historial["conversaciones"][0]["id"], ident)
            conv.lock.acquire()
            try:
                with self.assertRaises(urllib.error.HTTPError) as historial_ocupado:
                    post("/api/conversaciones", {"accion": "nueva"})
                self.assertEqual(historial_ocupado.exception.code, 409)
            finally:
                conv.lock.release()
            nueva = post("/api/conversaciones", {"accion": "nueva"})
            self.assertNotEqual(nueva["activa"], ident)
            self.assertEqual(nueva["retencion"], 30)
            renombrada = post("/api/conversaciones", {"accion": "renombrar", "id": ident, "titulo": "Demo revisado"})
            self.assertEqual(renombrada["conversaciones"][0]["titulo"], "Demo revisado")
            reabierta = post("/api/conversaciones", {"accion": "abrir", "id": ident})
            self.assertEqual(reabierta["activa"], ident)
            req_chat = urllib.request.Request(
                f"http://127.0.0.1:{puerto}/api/historial", headers={"X-Kori-Token": kori.TOKEN}
            )
            with urllib.request.urlopen(req_chat, timeout=5) as resp_chat:
                self.assertEqual(json.loads(resp_chat.read().decode("utf-8"))[0]["content"], "Revisar el proyecto Demo")
            post("/api/conversaciones", {"accion": "nueva"})
            eliminada = post("/api/conversaciones", {"accion": "eliminar", "id": ident})
            self.assertFalse(any(c["id"] == ident for c in eliminada["conversaciones"]))

            vault = self.proy_dir / "vault-api"
            vault.mkdir()
            req_obs = urllib.request.Request(f"http://127.0.0.1:{puerto}/api/obsidian",
                                             headers={"X-Kori-Token": kori.TOKEN})
            with urllib.request.urlopen(req_obs, timeout=5) as resp_obs:
                self.assertFalse(json.loads(resp_obs.read().decode("utf-8"))["conectado"])
            estado_obs = post("/api/obsidian", {"ruta": str(vault)})
            self.assertTrue(estado_obs["conectado"])
            self.assertEqual(estado_obs["ruta"], str(vault.resolve()))
            with self.assertRaises(urllib.error.HTTPError) as ctx_vault:
                post("/api/obsidian", {"ruta": str(vault / "no-existe")})
            self.assertEqual(ctx_vault.exception.code, 400)
            self.assertFalse(post("/api/obsidian", {"ruta": ""})["conectado"])

            post("/api/proyecto/memoria", {"proyecto_id": "p1", "texto": "Usa Python 3.12 y pytest."})
            req_mem = urllib.request.Request(f"http://127.0.0.1:{puerto}/api/proyecto/memoria?id=p1",
                                             headers={"X-Kori-Token": kori.TOKEN})
            with urllib.request.urlopen(req_mem, timeout=5) as resp_mem:
                self.assertIn("pytest", json.loads(resp_mem.read().decode("utf-8"))["texto"])
            post("/api/config", {"modo_tutor": True})
            post("/api/config", {"idioma_respuesta": "en", "detalle_respuesta": "breve"})
            self.assertIn("Responde en inglés", kori.prompt_sistema())
            self.assertIn("Prefiere respuestas breves", kori.sistema_local(kori.prompt_sistema()))
            for invalido in ("otro", None, ["en"], {"en": True}):
                with self.subTest(invalido=invalido), self.assertRaises(urllib.error.HTTPError) as exc:
                    post("/api/config", {"idioma_respuesta": invalido, "detalle_respuesta": "detallado"})
                self.assertEqual(exc.exception.code, 400)
                self.assertEqual(kori.config()["idioma_respuesta"], "en")
                self.assertEqual(kori.config()["detalle_respuesta"], "breve")
            req_estado = urllib.request.Request(f"http://127.0.0.1:{puerto}/api/estado",
                                                headers={"X-Kori-Token": kori.TOKEN})
            with urllib.request.urlopen(req_estado, timeout=5) as resp_estado:
                estado = json.loads(resp_estado.read().decode("utf-8"))
                self.assertTrue(estado["modo_tutor"])
                self.assertEqual((estado["idioma_respuesta"], estado["detalle_respuesta"]), ("en", "breve"))
            with patch.object(kori.taller, "capacidades", return_value={"keyring": False}):
                post("/api/config", {"api_key": ""})
                post("/api/config", {"api_key": None})
            req_log = urllib.request.Request(f"http://127.0.0.1:{puerto}/api/bitacora",
                                             headers={"X-Kori-Token": kori.TOKEN})
            with urllib.request.urlopen(req_log, timeout=5) as resp_log:
                bitacora = json.loads(resp_log.read().decode("utf-8"))
                self.assertTrue(bitacora["verificacion"]["valida"])
                cambios_clave = [
                    evento for evento in bitacora["eventos"]
                    if evento["accion"] == "config_actualizada"
                    and "api_key_actualizada" in evento["detalles"].get("campos", [])
                ]
                self.assertEqual(len(cambios_clave), 1)
        finally:
            srv.shutdown()
            srv.server_close()

    def test_modelos_cowork_permiten_modelo_elegido_y_omiten_herramientas(self):
        class RespuestaLocal:
            def __enter__(self): return self
            def __exit__(self, *_): pass
            def __iter__(self):
                yield (json.dumps({"message": {"role": "assistant", "content": "respuesta local"},
                                   "done": True, "eval_count": 3, "eval_duration": 1_000_000_000,
                                   "prompt_eval_count": 7, "prompt_eval_duration": 2_000_000_000}) + "\n").encode()

        peticiones_locales = []
        def abrir_local(req, timeout):
            peticiones_locales.append(json.loads(req.data.decode("utf-8")))
            return RespuestaLocal()

        with patch.object(kori.SIN_PROXY, "open", side_effect=abrir_local):
            texto, llamadas = kori.modelo_local(
                "Instrucción exclusiva del agente.", [{"role": "user", "content": "Objetivo local"}],
                lambda _evento: None, lambda: False, modelo="qwen2.5-coder:7b",
                habilitar_herramientas=False, usar_prompt_kori=False)
        self.assertEqual(texto, "respuesta local")
        self.assertEqual(llamadas, [])
        self.assertEqual(peticiones_locales[0]["model"], "qwen2.5-coder:7b")
        self.assertNotIn("tools", peticiones_locales[0])
        self.assertEqual(peticiones_locales[0]["messages"][0]["content"], "Instrucción exclusiva del agente.")
        self.assertEqual(kori.config()["local"]["modelo"], kori.CONFIG_BASE["local"]["modelo"])

        class RespuestaNube:
            def __enter__(self): return self
            def __exit__(self, *_): pass
            def __iter__(self):
                eventos = [
                    {"type": "message_start", "message": {"usage": {"input_tokens": 9, "output_tokens": 0}}},
                    {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
                    {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "respuesta cloud"}},
                    {"type": "message_delta", "usage": {"output_tokens": 4}},
                    {"type": "message_stop"},
                ]
                for evento in eventos:
                    yield ("data: " + json.dumps(evento) + "\n\n").encode()

        peticiones_nube = []
        def abrir_nube(req, timeout):
            peticiones_nube.append(json.loads(req.data.decode("utf-8")))
            return RespuestaNube()

        with patch.object(kori, "api_key_nube", return_value="clave-de-prueba"), \
             patch.dict(os.environ, {"KORI_NUBE_URL": "https://api.example.test/v1/messages"}), \
             patch.object(kori.SIN_PROXY, "open", side_effect=abrir_nube):
            texto_nube, llamadas_nube = kori.modelo_nube(
                "Rol cloud independiente.", [{"role": "user", "content": "Objetivo cloud"}],
                lambda _evento: None, lambda: False, modelo="claude-sonnet-5-5",
                habilitar_herramientas=False, habilitar_busqueda=False)
        self.assertEqual(texto_nube, "respuesta cloud")
        self.assertEqual(llamadas_nube, [])
        self.assertEqual(peticiones_nube[0]["model"], "claude-sonnet-5-5")
        self.assertNotIn("tools", peticiones_nube[0])

    def test_cowork_reserva_inicio_y_bloquea_cambios_concurrentes(self):
        kori.CONV = kori.Conversacion()
        srv = ThreadingHTTPServer(("127.0.0.1", 0), kori.Manejador)
        puerto = srv.server_address[1]
        hilo_servidor = threading.Thread(target=srv.serve_forever, daemon=True)
        hilo_servidor.start()
        modelo = "qwen3:4b-instruct"
        agentes = kori.cowork.agentes_por_defecto()
        for agente in agentes:
            agente["modelo"] = modelo
        antiguo = kori.cowork.nueva_sesion("Registro histórico que no debe reaparecer.", agentes)
        antiguo.update(estado="completado", finalizado=kori.cowork.ahora())
        kori._guardar_datos_cowork({"version": 1, "agentes": agentes, "sesiones": [antiguo]})
        entrando = threading.Event()
        liberar = threading.Event()
        resultado_inicio = {}

        def post(ruta, cuerpo):
            req = urllib.request.Request(
                f"http://127.0.0.1:{puerto}{ruta}", data=json.dumps(cuerpo).encode("utf-8"),
                headers={"X-Kori-Token": kori.TOKEN, "Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=20) as resp:
                return resp.read().decode("utf-8")

        def resolver(equipo, confirmar_nube):
            entrando.set()
            if not liberar.wait(10):
                raise TimeoutError("No se liberó la prueba de inicio concurrente.")
            return [dict(a, modelo=a.get("modelo") or modelo) for a in equipo]

        def responder(_sistema, _mensajes, emitir, _cancelado, **_kw):
            emitir({"t": "tok", "v": "paso completado"})
            return "paso completado", []

        def iniciar():
            try:
                resultado_inicio["respuesta"] = post(
                    "/api/cowork", {"accion": "iniciar", "objetivo": "Prueba de concurrencia."})
            except Exception as error:
                resultado_inicio["error"] = error

        try:
            with patch.object(kori, "_resolver_agentes_cowork", side_effect=resolver), \
                 patch.object(kori, "modelo_local", side_effect=responder):
                hilo_inicio = threading.Thread(target=iniciar, daemon=True)
                hilo_inicio.start()
                self.assertTrue(entrando.wait(5), "El flujo no llegó a su validación inicial.")
                self.assertTrue(kori._COWORK_INICIANDO.is_set())

                cambios = [dict(a) for a in agentes]
                cambios[0]["nombre"] = "Cambio concurrente"
                with self.assertRaises(urllib.error.HTTPError) as guardar_bloqueado:
                    post("/api/cowork", {"accion": "guardar_agentes", "agentes": cambios})
                self.assertEqual(guardar_bloqueado.exception.code, 400)

                with self.assertRaises(urllib.error.HTTPError) as borrar_bloqueado:
                    post("/api/cowork", {"accion": "eliminar_sesion", "id": antiguo["id"]})
                self.assertEqual(borrar_bloqueado.exception.code, 400)

                liberar.set()
                hilo_inicio.join(timeout=20)
                self.assertFalse(hilo_inicio.is_alive(), "La petición de Cowork quedó bloqueada.")
                self.assertNotIn("error", resultado_inicio)

            guardados = kori._datos_cowork()
            self.assertEqual(guardados["agentes"][0]["nombre"], "Analista")
            self.assertIn(antiguo["id"], {s["id"] for s in guardados["sesiones"]})
            self.assertFalse(kori._COWORK_INICIANDO.is_set())
        finally:
            liberar.set()
            srv.shutdown()
            srv.server_close()
            kori._COWORK_ACTIVO["id"] = ""
            kori._COWORK_CANCELAR.clear()
            kori._COWORK_INICIANDO.clear()

    def test_cowork_reanuda_sin_repetir_completados_y_confirma_pasos_ambiguos(self):
        kori.guardar_json("chat.json", [])
        (kori.DATA / "conversaciones.json").unlink(missing_ok=True)
        shutil.rmtree(kori.DATA / "conversaciones", ignore_errors=True)
        kori.CONV = kori.Conversacion()
        srv = ThreadingHTTPServer(("127.0.0.1", 0), kori.Manejador)
        puerto = srv.server_address[1]
        hilo = threading.Thread(target=srv.serve_forever, daemon=True)
        hilo.start()
        modelo = "qwen3:4b-instruct"
        agentes = kori.cowork.agentes_por_defecto()
        for agente in agentes:
            agente["modelo"] = modelo
        sesion = kori.cowork.nueva_sesion("Revisar una interrupción con seguridad.", agentes)
        sesion.update(estado="interrumpido", error="Se perdió la conexión.")
        sesion["pasos"][0].update(
            estado="completado",
            intentos=1,
            salida="Resultado completado original",
            salida_caracteres=29,
            salida_sha256="a" * 64,
        )
        sesion["pasos"][1].update(
            estado="interrumpido", intentos=1, salida="fragmento ambiguo", salida_caracteres=17, salida_sha256="b" * 64
        )
        kori._guardar_datos_cowork({"version": 1, "agentes": agentes, "sesiones": [sesion]})
        llamadas = []

        def post(cuerpo):
            solicitud = urllib.request.Request(
                f"http://127.0.0.1:{puerto}/api/cowork",
                data=json.dumps(cuerpo).encode("utf-8"),
                headers={"X-Kori-Token": kori.TOKEN, "Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(solicitud, timeout=20) as respuesta:
                return respuesta.read().decode("utf-8")

        def obtener():
            solicitud = urllib.request.Request(
                f"http://127.0.0.1:{puerto}/api/cowork?id={sesion['id']}", headers={"X-Kori-Token": kori.TOKEN}
            )
            with urllib.request.urlopen(solicitud, timeout=5) as respuesta:
                return json.loads(respuesta.read().decode("utf-8"))

        def responder(_sistema, mensajes, emitir, _cancelado, **_kw):
            llamadas.append(mensajes[0]["content"])
            salida = f"Respuesta reanudada {len(llamadas)}"
            emitir({"t": "tok", "v": salida})
            return salida, []

        try:
            with (
                patch.object(kori, "estado_local", return_value={"ok": True, "modelos": [modelo]}),
                patch.object(kori, "modelo_local", side_effect=responder),
            ):
                with self.assertRaises(urllib.error.HTTPError) as sin_confirmar:
                    post({"accion": "reanudar", "id": sesion["id"]})
                self.assertEqual(sin_confirmar.exception.code, 409)
                detalle_error = json.loads(sin_confirmar.exception.read().decode("utf-8"))
                self.assertIn("quedó ambiguo", detalle_error["error"])
                self.assertEqual(llamadas, [], "la validación no debe enviar pasos sin confirmación")

                respuesta = post({"accion": "reanudar", "id": sesion["id"], "confirmar_reintento_interrumpido": True})
                eventos = [json.loads(linea) for linea in respuesta.splitlines() if linea.strip()]
                inicio = next(evento for evento in eventos if evento["t"] == "cowork_inicio")
                self.assertTrue(inicio["reanudada"])
                inicios = [evento for evento in eventos if evento["t"] == "cowork_agente_inicio"]
                self.assertEqual(
                    [evento["paso_id"] for evento in inicios], [sesion["pasos"][1]["id"], sesion["pasos"][2]["id"]]
                )
                self.assertEqual(inicios[0]["intentos"], 2)
                self.assertEqual(inicios[0]["intentos_previos"][0]["salida"], "fragmento ambiguo")
                self.assertEqual(len(llamadas), 2, "el paso completado no se vuelve a solicitar")
                detalle = obtener()
                self.assertEqual(detalle["estado"], "completado")
                self.assertEqual(detalle["pasos"][0]["salida"], "Resultado completado original")
                self.assertEqual(detalle["pasos"][0]["intentos"], 1)
                self.assertEqual(detalle["pasos"][1]["estado"], "completado")
                self.assertEqual(detalle["pasos"][1]["intentos"], 2)
                self.assertEqual(detalle["pasos"][1]["intentos_previos"][0]["estado"], "interrumpido")
                self.assertEqual(detalle["pasos"][2]["estado"], "completado")
        finally:
            srv.shutdown()
            srv.server_close()
            kori._COWORK_ACTIVO["id"] = ""
            kori._COWORK_CANCELAR.clear()
            kori._COWORK_INICIANDO.clear()

    def test_cowork_ejecucion_rechaza_proveedor_desconocido_sin_enviar(self):
        sesion = kori.cowork.nueva_sesion("Información privada", kori.cowork.agentes_por_defecto()[:2])
        sesion["pasos"][0]["proveedor"] = "compatible"
        eventos = []
        kori._COWORK_CANCELAR.clear()
        with (patch.object(kori, "modelo_local") as local,
              patch.object(kori, "modelo_nube") as nube,
              patch.object(kori, "auditar"),
              patch.object(kori, "_persistir_sesion_cowork")):
            kori._ejecutar_cowork(sesion, eventos.append)
        local.assert_not_called()
        nube.assert_not_called()
        self.assertEqual(sesion["estado"], "error")
        self.assertIn("Proveedor Cowork no permitido", sesion["error"])
        self.assertEqual(sesion["pasos"][1]["estado"], "pendiente")

    def test_cowork_reanudar_exige_clave_y_consentimiento_para_anthropic(self):
        agentes = kori.cowork.agentes_por_defecto()
        modelo_local = "qwen3:4b-instruct"
        modelo_nube = kori._nombres_modelos_nube()[0]
        for agente in agentes:
            agente["modelo"] = modelo_local
        agentes[1].update(proveedor="anthropic", modelo=modelo_nube)
        sesion = kori.cowork.nueva_sesion("Reanudar con proveedores mixtos.", agentes)
        sesion["estado"] = "interrumpido"
        sesion["pasos"][0]["estado"] = "completado"
        sesion["pasos"][1]["estado"] = "pendiente"
        sesion["pasos"][2]["estado"] = "pendiente"
        cfg = kori.mezclar(kori.CONFIG_BASE, {})
        estado_local = {"ok": True, "modelos": [modelo_local]}

        with (
            patch.object(kori, "config", return_value=cfg),
            patch.object(kori, "estado_local", return_value=estado_local),
            patch.object(kori, "api_key_nube", return_value=""),
        ):
            with self.assertRaisesRegex(kori.ErrorHerramienta, "Falta una API key de Anthropic"):
                kori._validar_reanudacion_cowork(sesion, confirmar_nube=True, confirmar_ambiguos=False)

        with (
            patch.object(kori, "config", return_value=cfg),
            patch.object(kori, "estado_local", return_value=estado_local),
            patch.object(kori, "api_key_nube", return_value="clave-de-prueba"),
        ):
            with self.assertRaisesRegex(kori.ErrorHerramienta, "Confirma el nuevo envío"):
                kori._validar_reanudacion_cowork(sesion, confirmar_nube=False, confirmar_ambiguos=False)
            ejecutar, _ambiguos = kori._validar_reanudacion_cowork(
                sesion, confirmar_nube=True, confirmar_ambiguos=False
            )
            self.assertEqual([paso["proveedor"] for paso in ejecutar], ["anthropic", "local"])

    def test_cowork_reanudar_valida_requisitos_locales_antes_de_iniciar(self):
        agentes = kori.cowork.agentes_por_defecto()
        modelo = "qwen3:4b-instruct"
        for agente in agentes:
            agente["modelo"] = modelo
        sesion = kori.cowork.nueva_sesion("Validar Ollama antes de reanudar.", agentes)
        sesion["estado"] = "interrumpido"
        cfg = kori.mezclar(kori.CONFIG_BASE, {})

        with (
            patch.object(kori, "config", return_value=cfg),
            patch.object(kori, "estado_local", return_value={"ok": False, "modelos": []}),
        ):
            with self.assertRaisesRegex(kori.ErrorHerramienta, "Ollama no responde"):
                kori._validar_reanudacion_cowork(sesion, confirmar_nube=False, confirmar_ambiguos=False)

        with (
            patch.object(kori, "config", return_value=cfg),
            patch.object(kori, "estado_local", return_value={"ok": True, "modelos": []}),
        ):
            with self.assertRaisesRegex(kori.ErrorHerramienta, "no está instalado"):
                kori._validar_reanudacion_cowork(sesion, confirmar_nube=False, confirmar_ambiguos=False)

        cfg_sin_internet = kori.mezclar(kori.CONFIG_BASE, {})
        cfg_sin_internet["sin_internet"] = True
        cfg_sin_internet["local"]["url"] = "http://192.0.2.10:11434"
        with (
            patch.object(kori, "config", return_value=cfg_sin_internet),
            patch.object(kori, "estado_local", return_value={"ok": True, "modelos": [modelo]}),
        ):
            with self.assertRaisesRegex(kori.ErrorHerramienta, "dirección loopback"):
                kori._validar_reanudacion_cowork(sesion, confirmar_nube=False, confirmar_ambiguos=False)

        cfg_sin_internet["local"]["url"] = "http://127.0.0.1:11434"
        with (
            patch.object(kori, "config", return_value=cfg_sin_internet),
            patch.object(kori, "estado_local", return_value={"ok": True, "modelos": [modelo]}),
        ):
            ejecutar, _ambiguos = kori._validar_reanudacion_cowork(
                sesion, confirmar_nube=False, confirmar_ambiguos=False
            )
        self.assertEqual(len(ejecutar), 3)

    def test_13_api_cowork_guarda_equipo_ejecuta_y_recupera_registro(self):
        kori.CONV = kori.Conversacion()
        srv = ThreadingHTTPServer(("127.0.0.1", 0), kori.Manejador)
        puerto = srv.server_address[1]
        hilo = threading.Thread(target=srv.serve_forever, daemon=True)
        hilo.start()
        modelo = "qwen3:4b-instruct"
        estado_local = {"ok": True, "modelo": modelo, "modelos": [modelo, modelo + ":latest"], "modelo_presente": True}

        def get(ruta):
            req = urllib.request.Request(f"http://127.0.0.1:{puerto}{ruta}", headers={"X-Kori-Token": kori.TOKEN})
            with urllib.request.urlopen(req, timeout=10) as resp:
                return json.loads(resp.read().decode("utf-8"))

        def post(ruta, cuerpo):
            req = urllib.request.Request(
                f"http://127.0.0.1:{puerto}{ruta}", data=json.dumps(cuerpo).encode("utf-8"),
                headers={"X-Kori-Token": kori.TOKEN, "Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=20) as resp:
                return resp.read().decode("utf-8")

        llamadas = []
        def responder(sistema, mensajes, emitir, cancelado, **kw):
            llamadas.append((sistema, mensajes, kw))
            valor = f"respuesta verificable {len(llamadas)}"
            if len(llamadas) == 1:
                emitir({"t": "tok", "v": "Pensamiento provisional que luego se retira."})
                emitir({"t": "retirar", "v": valor})
            else:
                emitir({"t": "tok", "v": valor})
            return valor, []

        try:
            with patch.object(kori, "estado_local", return_value=estado_local), patch.object(kori, "modelo_local", side_effect=responder):
                estado = get("/api/cowork")
                self.assertEqual(len(estado["agentes"]), 3)
                self.assertEqual(estado["retencion"], 30)
                agentes = estado["agentes"]
                for agente in agentes:
                    agente["modelo"] = modelo
                nube = [dict(a) for a in agentes]
                nube[0].update(proveedor="anthropic", modelo="")
                post("/api/cowork", {"accion": "guardar_agentes", "agentes": nube})
                with patch.object(kori, "api_key_nube", return_value="clave-de-prueba"):
                    with self.assertRaises(urllib.error.HTTPError) as sin_consentimiento:
                        post("/api/cowork", {"accion": "iniciar", "objetivo": "No enviar sin aceptar.", "confirmar_nube": False})
                    detalle_error = json.loads(sin_consentimiento.exception.read().decode("utf-8"))
                    self.assertIn("Confirma expresamente", detalle_error["error"])
                guardados = json.loads(post("/api/cowork", {"accion": "guardar_agentes", "agentes": agentes}))
                self.assertEqual(guardados["agentes"][0]["modelo"], modelo)

                respuesta = post("/api/cowork", {"accion": "iniciar", "objetivo": "Diseñar un flujo robusto de validación."})
                eventos = [json.loads(linea) for linea in respuesta.splitlines() if linea.strip()]
                inicio = next(e for e in eventos if e["t"] == "cowork_inicio")
                sid = inicio["sesion_id"]
                self.assertEqual(sum(e["t"] == "cowork_agente_inicio" for e in eventos), 3)
                self.assertEqual(sum(e["t"] == "cowork_agente_fin" and e.get("estado") == "completado" for e in eventos), 3)
                corregidas = [e for e in eventos if e["t"] == "cowork_salida_reemplazada"]
                self.assertEqual([e["v"] for e in corregidas], ["respuesta verificable 1"])
                self.assertEqual(eventos[-1]["t"], "fin")
                self.assertEqual(len(llamadas), 3)
                self.assertTrue(all(c[2]["habilitar_herramientas"] is False for c in llamadas))
                self.assertIn("respuesta verificable 1", llamadas[1][1][0]["content"])

                registro = get(f"/api/cowork?id={sid}")
                self.assertEqual(registro["estado"], "completado")
                self.assertEqual(len(registro["pasos"]), 3)
                self.assertIn("respuesta verificable 2", registro["pasos"][2]["entrada"])
                self.assertEqual(registro["pasos"][2]["salida"], "respuesta verificable 3")
                self.assertTrue(kori.bitacora.verificar(kori.ruta_bitacora())["valida"])
                log = kori.ruta_bitacora().read_text(encoding="utf-8")
                self.assertNotIn("Diseñar un flujo robusto", log)
                self.assertNotIn("respuesta verificable 1", log)
        finally:
            srv.shutdown()
            srv.server_close()
            kori._COWORK_ACTIVO["id"] = ""


class TestApiActualizacion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        kori.preparar_datos()
        # /api/estado consulta CONV.lock: sin main() el servidor de prueba no la crea.
        if kori.CONV is None:
            kori.CONV = kori.Conversacion()

    def setUp(self):
        kori.guardar_json("config.json", dict(kori.CONFIG_BASE))

    def test_auto_aprobacion_y_resumen_de_bitacora(self):
        # M6: la decisión depende de config + perfil + riesgos del comando.
        kori.guardar_json("config.json", dict(kori.CONFIG_BASE))
        self.assertFalse(kori.auto_aprobable("ejecutar_comando", {"comando": "node server.js"}))
        cfg = dict(kori.CONFIG_BASE)
        cfg["auto_aprobar_bajo_riesgo"] = True
        kori.guardar_json("config.json", cfg)
        self.assertTrue(kori.auto_aprobable("ejecutar_comando", {"comando": "node server.js"}))
        self.assertFalse(kori.auto_aprobable("ejecutar_comando", {"comando": "rm -rf documentos"}))
        self.assertFalse(kori.auto_aprobable("escribir_archivo", {}))
        cfg["permisos"] = "lectura"
        kori.guardar_json("config.json", cfg)
        self.assertFalse(kori.auto_aprobable("ejecutar_comando", {"comando": "node server.js"}))
        kori.guardar_json("config.json", dict(kori.CONFIG_BASE))

        # M7: el resumen responde por HTTP con las claves esperadas.
        srv = self._servidor()
        self.puerto = srv.server_address[1]
        try:
            with self._consulta(ruta="/api/bitacora/resumen") as resp:
                datos = json.loads(resp.read().decode("utf-8"))
            for clave in ("total", "archivos", "danados", "por_accion", "rechazos", "errores",
                          "auto_aprobadas", "primera", "ultima"):
                self.assertIn(clave, datos)
            # La opción llega por /api/estado y /api/config la guarda (bool estricto).
            with self._consulta(ruta="/api/estado") as resp:
                estado_inicial = json.loads(resp.read().decode("utf-8"))
            self.assertFalse(estado_inicial["auto_aprobar_bajo_riesgo"])
            self._consulta({"auto_aprobar_bajo_riesgo": True}, ruta="/api/config").read()
            with self._consulta(ruta="/api/estado") as resp:
                self.assertTrue(json.loads(resp.read().decode("utf-8"))["auto_aprobar_bajo_riesgo"])
            self._consulta({"auto_aprobar_bajo_riesgo": "si"}, ruta="/api/config").read()
            with self._consulta(ruta="/api/estado") as resp:
                self.assertTrue(json.loads(resp.read().decode("utf-8"))["auto_aprobar_bajo_riesgo"],
                                "un valor no booleano no debe cambiar la opción")
        finally:
            srv.server_close()

    def test_token_no_ascii_responde_403_no_cae(self):
        """E-003: una cabecera no-ASCII (cliente de socket crudo) debe recibir 403
        limpio, no tumbar la conexión con TypeError en compare_digest."""
        srv = self._servidor()
        self.puerto = srv.server_address[1]
        try:
            with socket.create_connection(("127.0.0.1", self.puerto), 5) as crudo:
                crudo.sendall(b"GET /api/estado HTTP/1.1\r\nHost: 127.0.0.1\r\n"
                              b"X-Kori-Token: tok\xcb\xben-japan\r\nConnection: close\r\n\r\n")
                respuesta = b""
                while True:
                    bloque = crudo.recv(4096)
                    if not bloque:
                        break
                    respuesta += bloque
            linea_estado = respuesta.split(b"\r\n", 1)[0]
            self.assertIn(b" 403", linea_estado,
                          f"se esperaba 403 y llegó: {respuesta[:80]!r}")
            # El servidor sigue vivo y el token real sigue funcionando:
            with self._consulta() as resp:
                self.assertEqual(resp.status, 200)
        finally:
            srv.server_close()

    def _servidor(self):
        srv = ThreadingHTTPServer(("127.0.0.1", 0), kori.Manejador)
        hilo = threading.Thread(target=srv.serve_forever, daemon=True)
        hilo.start()
        return srv

    def _consulta(self, cuerpo=None, ruta="/api/actualizacion"):
        url = f"http://127.0.0.1:{self.puerto}{ruta}"
        if cuerpo is None:
            req = urllib.request.Request(url, headers={"X-Kori-Token": kori.TOKEN})
            return urllib.request.urlopen(req, timeout=5)
        req = urllib.request.Request(url, data=json.dumps(cuerpo).encode("utf-8"),
                                     headers={"X-Kori-Token": kori.TOKEN,
                                              "Content-Type": "application/json"}, method="POST")
        return urllib.request.urlopen(req, timeout=5)

    def test_get_y_buscar_y_guardas(self):
        srv = self._servidor()
        self.puerto = srv.server_address[1]
        try:
            # GET: campos y forma del estado (sin red: estado parcheado)
            with patch.object(actualizaciones, "estado", return_value={
                    "disponible": True, "actual": actualizaciones.VERSION,
                    "ultima": "v9.9.9", "url": "https://github.com/KryoDevs/kori/releases/tag/v9.9.9"}), \
                 patch.object(actualizaciones, "descarga_listada", return_value={}):
                with self._consulta() as resp:
                    datos = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(datos["actual"], kori.VERSION)
            self.assertTrue(datos["instalacion_fuente"])
            self.assertIs(datos["consulta"]["disponible"], True)
            self.assertIn("consulta_edad_s", datos)
            self.assertIn("descarga", datos)

            # POST buscar usa consulta sincrónica
            with patch.object(actualizaciones, "estado", return_value={
                    "disponible": False, "actual": actualizaciones.VERSION,
                    "ultima": "v1.0.5", "url": ""}) as falso:
                with self._consulta({"accion": "buscar"}) as resp:
                    datos = json.loads(resp.read().decode("utf-8"))
            falso.assert_called_once_with(forzar=True)
            self.assertIs(datos["consulta"]["disponible"], False)

            # POST descargar pasa por el descargador en hilo (parcheado: sin red)
            def falso_descargar(ruta_datos, version=""):
                return actualizaciones._fijar_desc(estado="en_curso", fase="descargando",
                                                   version=version, listo=False)
            with patch.object(actualizaciones, "descargar_en_hilo", side_effect=falso_descargar) as falso:
                with self._consulta({"accion": "descargar", "version": "v9.9.9"}) as resp:
                    datos = json.loads(resp.read().decode("utf-8"))
            falso.assert_called_once()
            self.assertEqual(falso.call_args[0][1], "v9.9.9")
            self.assertEqual(datos["descarga"]["estado"], "en_curso")

            # POST aplicar: devuelto tal cual y sin apagar el servidor de prueba
            with patch.object(actualizaciones, "aplicar", return_value={
                    "iniciado": True, "version": "v9.9.9", "mensaje": "ok"}) as falso, \
                 patch.object(kori, "apagar", lambda: None):
                with self._consulta({"accion": "aplicar"}) as resp:
                    datos = json.loads(resp.read().decode("utf-8"))
            falso.assert_called_once()
            self.assertTrue(datos["iniciado"])

            # Acción desconocida → error legible
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                self._consulta({"accion": "instalar"})
            self.assertIn("no reconocida", ctx.exception.read().decode("utf-8"))

            # Sin internet (o verificación apagada) rechaza con mensaje claro
            cfg = dict(kori.CONFIG_BASE)
            cfg["sin_internet"] = True
            kori.guardar_json("config.json", cfg)
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                self._consulta({"accion": "buscar"})
            self.assertIn("apagado", ctx.exception.read().decode("utf-8"))
        finally:
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
