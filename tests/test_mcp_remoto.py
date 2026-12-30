# -*- coding: utf-8 -*-
"""Pruebas del cliente MCP remoto (Streamable HTTP) y su validación de config.

El servidor MCP falso vive en un ThreadingHTTPServer local: responde
initialize/tools/list/tools/call, un caso en SSE y un caso con error.
No hay red real: todo en 127.0.0.1 con puerto efímero.
"""
import json
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import mcp_runtime
from mcp_cliente import ClienteMCPHTTP, ErrorMCP, validar_url_remota

_HERRAMIENTAS = [
    {"name": "listar_correos", "description": "Lista los últimos correos", "inputSchema": {"type": "object"}},
    {"name": "leer_nota", "description": "Lee una nota", "inputSchema": {"type": "object"}},
]


class ServidorMCPFalso(BaseHTTPRequestHandler):
    sesiones = set()
    ultimo_encabezado_auth = ""

    def log_message(self, *args):  # silencio en la suite
        pass

    def do_POST(self):
        cuerpo = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
        ServidorMCPFalso.ultimo_encabezado_auth = self.headers.get("Authorization") or ""
        sesion = self.headers.get("Mcp-Session-Id") or ""
        metodo = cuerpo.get("method")
        ident = cuerpo.get("id")
        def responder(resultado=None, error=None, tipo="application/json"):
            payload = {"jsonrpc": "2.0"}
            if ident is not None:
                payload["id"] = ident
            if error is not None:
                payload["error"] = error
            else:
                payload["result"] = resultado
            bruto = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", tipo)
            self.send_header("Mcp-Session-Id", "sesion-123" if (metodo == "initialize" or sesion) else "")
            self.send_header("Content-Length", str(len(bruto)))
            self.end_headers()
            self.wfile.write(bruto)
        if metodo == "initialize":
            ServidorMCPFalso.sesiones.add("sesion-123")
            responder({"protocolVersion": "2025-06-18",
                       "serverInfo": {"name": "correos-falso", "version": "1.0"}})
        elif metodo == "notifications/initialized":
            self.send_response(202)
            self.end_headers()
        elif metodo == "tools/list":
            responder({"tools": _HERRAMIENTAS})
        elif metodo == "tools/call":
            nombre = (cuerpo.get("params") or {}).get("name")
            if nombre == "fallar":
                responder({"content": [{"type": "text", "text": "la nota no existe"}], "isError": True})
            elif nombre == "en_sse":
                bruto = b'event: message\ndata: {"jsonrpc":"2.0","id":%s,"result":{"content":[{"type":"text","text":"respuesta sse"}]}}\n\n' % json.dumps(ident).encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Mcp-Session-Id", "sesion-123")
                self.send_header("Content-Length", str(len(bruto)))
                self.end_headers()
                self.wfile.write(bruto)
            else:
                responder({"content": [{"type": "text", "text": f"3 correos de {json.dumps((cuerpo.get('params') or {}).get('arguments'))}"}]})
        else:
            responder(error={"code": -32601, "message": "método desconocido"})

    def do_DELETE(self):
        ServidorMCPFalso.sesiones.discard(self.headers.get("Mcp-Session-Id") or "")
        self.send_response(200)
        self.end_headers()


class ServidorRemotoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.servidor = ThreadingHTTPServer(("127.0.0.1", 0), ServidorMCPFalso)
        cls.hilo = threading.Thread(target=cls.servidor.serve_forever, daemon=True)
        cls.hilo.start()
        cls.url = f"http://127.0.0.1:{cls.servidor.server_address[1]}/mcp"

    @classmethod
    def tearDownClass(cls):
        cls.servidor.shutdown()
        cls.servidor.server_close()

    def setUp(self):
        ServidorMCPFalso.ultimo_encabezado_auth = ""

    def test_ciclo_completo_con_sesion_y_autorizacion(self):
        with ClienteMCPHTTP(self.url, encabezados={"Authorization": "Bearer kori-clave"}) as cliente:
            self.assertEqual(cliente.nombre_servidor, "correos-falso")
            self.assertEqual(cliente.version_protocolo, "2025-06-18")
            herramientas = cliente.listar_herramientas()
            self.assertEqual([h["name"] for h in herramientas], ["listar_correos", "leer_nota"])
            texto = cliente.llamar("listar_correos", {"carpeta": "Recibidos"})
            self.assertIn("3 correos", texto)
            self.assertEqual(ServidorMCPFalso.ultimo_encabezado_auth, "Bearer kori-clave")
        self.assertNotIn("sesion-123", ServidorMCPFalso.sesiones)  # cerrar envió DELETE

    def test_respuesta_sse_y_error_de_herramienta(self):
        cliente = ClienteMCPHTTP(self.url)
        try:
            self.assertEqual(cliente.llamar("en_sse"), "respuesta sse")
            with self.assertRaises(ErrorMCP) as ctx:
                cliente.llamar("fallar")
            self.assertIn("la nota no existe", str(ctx.exception))
        finally:
            cliente.cerrar()

    def test_metodo_desconocido_es_error(self):
        cliente = ClienteMCPHTTP(self.url)
        try:
            with self.assertRaises(ErrorMCP):
                cliente._pedir("metodo/inexistente", {})
        finally:
            cliente.cerrar()


class ValidarURLTests(unittest.TestCase):
    def test_url_valida_y_encabezados_normalizados(self):
        url, encabezados = validar_url_remota("https://mcp.ejemplo.com/mcp ", {"Authorization": "Bearer tok"})
        self.assertEqual(url, "https://mcp.ejemplo.com/mcp")
        self.assertEqual(encabezados, {"Authorization": "Bearer tok"})

    def test_rechaza_esquema_userinfo_y_encabezado_salto(self):
        for url in ("ftp://x/mcp", "sin esquema", "https://u:clave@host/mcp"):
            with self.assertRaises(ErrorMCP):
                validar_url_remota(url)
        with self.assertRaises(ErrorMCP):
            validar_url_remota("https://ok/mcp", {"X-Mal": "una\nlinea"})
        with self.assertRaises(ErrorMCP):
            validar_url_remota("https://ok/mcp", {"x mal espacio": "v"})


class ConfigYRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.carpeta = Path(tempfile.mkdtemp(prefix="kori_mcpremoto_"))

    def test_validar_config_acepta_url_y_rechaza_malas(self):
        config, errores = mcp_runtime.validar_config({
            "correos": {"url": "https://mcp.ejemplo.com/mcp",
                        "encabezados": {"Authorization": "Bearer tok"}, "timeout": 45},
            "malo": {"url": "ftp://no/mcp"},
            "sin_ambos": {"argumentos": []},
        })
        self.assertEqual(list(config), ["correos"])
        self.assertEqual(config["correos"]["url"], "https://mcp.ejemplo.com/mcp")
        self.assertEqual(config["correos"]["encabezados"]["Authorization"], "Bearer tok")
        self.assertEqual(config["correos"]["timeout"], 45.0)
        self.assertEqual(len(errores), 2)
        self.assertTrue(any("http(s)" in e for e in errores))
        self.assertTrue(any("sin 'comando'" in e for e in errores))

    def test_validar_config_url_con_userinfo_reporta_error(self):
        config, errores = mcp_runtime.validar_config({"malo": {"url": "https://u:p@host/mcp"}})
        self.assertEqual(config, {})
        self.assertEqual(len(errores), 1)
        self.assertIn("usuario ni contraseña", errores[0])

    def test_gestor_con_servidor_remoto_conecta_llama_y_declara_estado(self):
        servidor = ThreadingHTTPServer(("127.0.0.1", 0), ServidorMCPFalso)
        hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
        hilo.start()
        url = f"http://127.0.0.1:{servidor.server_address[1]}/mcp"
        try:
            (self.carpeta / "mcp_servidores.json").write_text(json.dumps({
                "correos": {"url": url, "encabezados": {"Authorization": "Bearer kori"}},
            }), encoding="utf-8")
            registradas = []
            gestor = mcp_runtime.GestorMCP(self.carpeta,
                                           registrar=lambda nombre, cfg, herramientas: registradas.append((nombre, cfg, herramientas)),
                                           quitar=lambda nombre: None, auditar=lambda accion, detalles: None)
            herramientas = gestor.conectar("correos")
            self.assertEqual([h["name"] for h in herramientas], ["listar_correos", "leer_nota"])
            self.assertEqual(len(registradas), 1)
            self.assertEqual(gestor.llamar("correos", "listar_correos", {}), "3 correos de {}")
            estado = gestor.estado()
            servidor_estado = estado["servidores"][0]
            self.assertTrue(servidor_estado["conectado"])
            self.assertEqual(servidor_estado["url"], url)
            self.assertEqual(estado["herramientas"], 2)
            gestor.cerrar_todo()
        finally:
            servidor.shutdown()
            servidor.server_close()


if __name__ == "__main__":
    unittest.main()
