"""M4 paso 2: integración de servidores MCP al catálogo de Kori.

Usa el servidor MCP de prueba del repo (stdio, subproceso real, sin red):
validación de mcp_servidores.json, registro en el catálogo combinado,
política de perfiles, confirmación obligatoria, ejecución por el runtime
estándar de Kori y desconexión que retira todo.
"""

import json
import sys
import unittest
import urllib.request
from pathlib import Path
from unittest.mock import patch

import kori
import mcp_runtime
from errores import ErrorHerramienta
from mcp_cliente import ErrorMCP

SERVIDOR = str(Path(__file__).resolve().parent / "servidor_mcp_prueba.py")


class TestConfigMcp(unittest.TestCase):
    def test_validar_config_acepta_y_filtra(self):
        config, errores = mcp_runtime.validar_config({
            "bueno": {"comando": " python ", "argumentos": ["-m", "x"], "entorno": {"K": "v"}, "timeout": 5},
            "sin-comando": {"argumentos": []},
            "mal nombre": {"comando": "x"},
            "args-malos": {"comando": "x", "argumentos": [1]},
        })
        self.assertEqual(list(config), ["bueno"])
        self.assertEqual(config["bueno"]["comando"], "python")
        self.assertEqual(config["bueno"]["timeout"], 5.0)
        self.assertEqual(len(errores), 3, "las entradas inválidas se reportan y se omiten")

    def test_leer_servidores_ausente_y_danado(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            config, errores = mcp_runtime.leer_servidores(tmp)
            self.assertEqual((config, errores), ({}, []))
            (Path(tmp) / "mcp_servidores.json").write_text("{ roto", encoding="utf-8")
            config, errores = mcp_runtime.leer_servidores(tmp)
            self.assertEqual(config, {})
            self.assertTrue(errores and "no se pudo leer" in errores[0])

    def test_nombre_herramienta_normalizado(self):
        self.assertEqual(mcp_runtime.nombre_herramienta("Mi-Servidor", "leer datos!"),
                         "mcp_mi_servidor_leer_datos")


class TestIntegracionMcp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        kori.preparar_datos()
        if kori.CONV is None:
            kori.CONV = kori.Conversacion()
        kori.guardar_json("mcp_servidores.json",
                          {"prueba": {"comando": sys.executable, "argumentos": [SERVIDOR],
                                      "timeout": 30}})
        kori.gestor_mcp.recargar_config()
        kori.gestor_mcp.conectar("prueba")

    @classmethod
    def tearDownClass(cls):
        kori.gestor_mcp.cerrar_todo()

    def setUp(self):
        # unittest corre alfabético: la prueba HTTP puede haber desconectado.
        estado = kori.mcp_estado()
        srv = next(s for s in estado["servidores"] if s["nombre"] == "prueba")
        if not srv["conectado"]:
            kori.gestor_mcp.conectar("prueba")

    def test_conectado_registra_herramientas_confirmables(self):
        estado = kori.mcp_estado()
        srv = next(s for s in estado["servidores"] if s["nombre"] == "prueba")
        self.assertTrue(srv["conectado"])
        self.assertIn("eco", {h["nombre"] for h in srv["herramientas"]})
        nombre = mcp_runtime.nombre_herramienta("prueba", "eco")
        self.assertIn(nombre, kori._HERRAMIENTAS_MCP)
        self.assertIn(nombre, kori.REQUIEREN_CONFIRMACION)
        self.assertIn(nombre, kori.herramientas_todas())
        # Esquema y descripción llegan del servidor MCP:
        meta = kori._HERRAMIENTAS_MCP[nombre][1]
        self.assertEqual(meta["esquema"]["required"], ["texto"])
        self.assertIn("Devuelve el texto", meta["descripcion"])

    def test_ejecutar_herramienta_fluye_por_el_runtime_estandar(self):
        nombre = mcp_runtime.nombre_herramienta("prueba", "eco")
        ok, salida = kori.ejecutar_herramienta(nombre, {"texto": "hola ñandú"})
        self.assertTrue(ok)
        self.assertEqual(salida, "hola ñandú")
        ok, salida = kori.ejecutar_herramienta(nombre, {"texto": "x" * 30_000})
        self.assertTrue(ok)
        self.assertIn("truncada", salida, "las respuestas MCP se cortan a 20.000 caracteres")

    def test_politica_perfiles_solo_desarrollo(self):
        nombre = mcp_runtime.nombre_herramienta("prueba", "eco")
        kori.validar_permisos(nombre, {})  # perfil desarrollo: pasa
        for perfil in ("lectura", "documentos"):
            cfg = {**kori.CONFIG_BASE, "permisos": perfil}
            with patch.object(kori, "config", return_value=cfg):
                with self.assertRaises(ErrorHerramienta) as ctx:
                    kori.validar_permisos(nombre, {})
            self.assertIn("solo están disponibles en el perfil Desarrollo", str(ctx.exception))

    def test_ficha_de_confirmacion_declara_servidor_y_comando(self):
        nombre = mcp_runtime.nombre_herramienta("prueba", "eco")
        detalle = kori.detalle_confirmacion(nombre, {"texto": "x"})
        self.assertEqual(detalle["servidor"], "prueba")
        self.assertEqual(detalle["comando"], sys.executable)
        self.assertIn("mcp_servidores.json", detalle["aviso"])

    def test_esquemas_del_modelo_incluyen_las_herramientas_mcp(self):
        nombres = {e["function"]["name"] for e in kori._esquemas_ollama(contexto=32768)}
        self.assertIn(mcp_runtime.nombre_herramienta("prueba", "suma"), nombres)

    def test_desconectar_retira_todo(self):
        kori.gestor_mcp.desconectar("prueba")
        nombre = mcp_runtime.nombre_herramienta("prueba", "eco")
        self.assertNotIn(nombre, kori._HERRAMIENTAS_MCP)
        self.assertNotIn(nombre, kori.REQUIEREN_CONFIRMACION)
        srv = next(s for s in kori.mcp_estado()["servidores"] if s["nombre"] == "prueba")
        self.assertFalse(srv["conectado"])
        with self.assertRaises(ErrorMCP):
            kori.gestor_mcp.llamar("prueba", "eco", {"texto": "x"})
        kori.gestor_mcp.conectar("prueba")  # restaurar para tearDownClass

    def test_api_mcp_estado_y_conectar_por_http(self):
        srv = kori.ThreadingHTTPServer(("127.0.0.1", 0), kori.Manejador)
        import threading
        hilo = threading.Thread(target=srv.serve_forever, daemon=True)
        hilo.start()
        try:
            url = f"http://127.0.0.1:{srv.server_address[1]}/api/mcp"
            req = urllib.request.Request(url, headers={"X-Kori-Token": kori.TOKEN})
            datos = json.loads(urllib.request.urlopen(req, timeout=5).read().decode("utf-8"))
            self.assertIn("servidores", datos)
            cuerpo = json.dumps({"accion": "desconectar", "servidor": "prueba"}).encode("utf-8")
            req2 = urllib.request.Request(url, data=cuerpo, headers={"X-Kori-Token": kori.TOKEN,
                                                                     "Content-Type": "application/json"},
                                          method="POST")
            datos2 = json.loads(urllib.request.urlopen(req2, timeout=5).read().decode("utf-8"))
            srv_prueba = next(s for s in datos2["servidores"] if s["nombre"] == "prueba")
            self.assertFalse(srv_prueba["conectado"])
        finally:
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
