import io
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import claude_code
import kori


class Pipe:
    def __init__(self, datos=b""):
        self.lectura = io.BytesIO(datos)
        self.escrito = bytearray()
        self.cerrado = False
        self.escrituras = 0
        self.fallar_en_escritura = None

    def readline(self, limite=-1):
        return self.lectura.readline(limite)

    def read(self, limite=-1):
        return self.lectura.read(limite)

    def write(self, datos):
        self.escrituras += 1
        if self.escrituras == self.fallar_en_escritura:
            raise BrokenPipeError("CLI desconectado")
        self.escrito.extend(datos)
        return len(datos)

    def flush(self):
        return None

    def close(self):
        self.cerrado = True


class FakeProcess:
    def __init__(self, eventos, stderr=b"", stdout=None):
        self.stdin = Pipe()
        if stdout is None:
            stdout = b"".join((json.dumps(e) + "\n").encode() for e in eventos)
        self.stdout = Pipe(stdout)
        self.stderr = Pipe(stderr)
        self.returncode = None
        self.pid = 12345

    def poll(self):
        return self.returncode

    def wait(self, timeout=None):
        if self.returncode is None:
            self.returncode = 0
        return self.returncode

    def send_signal(self, _):
        self.returncode = -1

    def terminate(self):
        self.returncode = -1

    def kill(self):
        self.returncode = -9


class TestProtocoloClaudeCode(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="kori_claude_")
        self.proyecto = Path(self.tmp.name)
        self.eventos = []

    def tearDown(self):
        self.tmp.cleanup()

    def _responder(self, eventos, confirmar=None, validar=None):
        proc = FakeProcess(eventos)
        confirmar = confirmar or (lambda *_: "si")
        validar = validar or (lambda *_: {})
        with patch.object(claude_code, "ejecutable", return_value="claude-falso"), \
                patch.object(claude_code.subprocess, "Popen", return_value=proc) as spawn:
            texto = claude_code.responder(
                "Hola", self.proyecto, self.eventos.append, lambda: False,
                confirmar, validar)
        lineas = [json.loads(x) for x in proc.stdin.escrito.decode().splitlines()]
        return texto, lineas, spawn.call_args, proc

    def test_lanza_stream_json_con_permisos_por_defecto_y_sin_mcp(self):
        comando = claude_code._comando("claude")
        self.assertIn("--permission-prompt-tool", comando)
        self.assertIn("stdio", comando)
        self.assertIn("--permission-mode", comando)
        self.assertEqual(comando[comando.index("--permission-mode") + 1], "default")
        self.assertIn("--setting-sources", comando)
        self.assertEqual(comando[comando.index("--setting-sources") + 1], "")
        self.assertIn("--strict-mcp-config", comando)
        self.assertIn("--no-session-persistence", comando)
        self.assertNotIn("bypassPermissions", comando)
        self.assertNotIn("--dangerously-skip-permissions", comando)
        settings = json.loads(comando[comando.index("--settings") + 1])
        self.assertEqual(settings["permissions"]["ask"], ["Bash", "Edit", "Write", "NotebookEdit"])
        self.assertEqual(claude_code.HERRAMIENTAS, ("Read", "Glob", "Grep", "Bash", "Edit", "Write", "NotebookEdit"))

    def test_puentea_la_aprobacion_de_bash_y_emite_tokens(self):
        eventos_cli = [
            {"type": "control_response", "response": {"subtype": "success", "request_id": "init"}},
            {"type": "stream_event", "event": {"type": "content_block_delta", "delta": {"type": "text_delta", "text": "Revisando. "}}},
            {"type": "control_request", "request_id": "perm-1", "request": {
                "subtype": "can_use_tool", "tool_name": "Bash", "input": {"command": "npm test"}}},
            {"type": "stream_event", "event": {"type": "content_block_delta", "delta": {"type": "text_delta", "text": "Pruebas listas."}}},
            {"type": "result", "subtype": "success", "result": "Revisando. Pruebas listas."},
        ]
        confirmaciones = []
        texto, lineas, spawn, proc = self._responder(
            eventos_cli,
            confirmar=lambda cid, _: confirmaciones.append(cid) or "si",
            validar=lambda *_: {"carpeta": str(self.proyecto)},
        )
        self.assertEqual(texto, "Revisando. Pruebas listas.")
        self.assertEqual(confirmaciones, ["claude-perm-1"])
        self.assertEqual([e["v"] for e in self.eventos if e["t"] == "tok"], ["Revisando. ", "Pruebas listas."])
        tarjeta = next(e for e in self.eventos if e["t"] == "herr")
        self.assertEqual(tarjeta["nombre"], "claude_code_action")
        self.assertTrue(tarjeta["confirmar"])
        self.assertEqual(tarjeta["args"]["tool_name"], "Bash")
        self.assertEqual(tarjeta["args"]["input"]["command"], "npm test")
        respuesta = next(e for e in lineas if e.get("type") == "control_response")
        self.assertEqual(respuesta["response"]["response"]["behavior"], "allow")
        self.assertEqual(respuesta["response"]["response"]["updatedInput"], {"command": "npm test"})
        self.assertEqual(spawn.args[0][0], "claude-falso")
        self.assertEqual(Path(spawn.kwargs["cwd"]).resolve(), self.proyecto.resolve())
        self.assertFalse(spawn.kwargs.get("shell", False))
        self.assertTrue(proc.stdin.cerrado)

    def test_rechazo_devuelve_deny_sin_reintentar_la_accion(self):
        eventos_cli = [
            {"type": "control_request", "request_id": "perm-2", "request": {
                "subtype": "can_use_tool", "tool_name": "Write",
                "input": {"file_path": "salida.txt", "content": "hola"}}},
            {"type": "stream_event", "event": {"type": "content_block_delta", "delta": {"type": "text_delta", "text": "No lo hice."}}},
            {"type": "result", "subtype": "success", "result": "No lo hice."},
        ]
        confirmaciones = []
        texto, lineas, _, _ = self._responder(
            eventos_cli,
            confirmar=lambda cid, _: confirmaciones.append(cid) or "no",
        )
        self.assertEqual(texto, "No lo hice.")
        self.assertEqual(confirmaciones, ["claude-perm-2"])
        respuesta = next(e for e in lineas if e.get("type") == "control_response")
        self.assertEqual(respuesta["response"]["response"]["behavior"], "deny")
        self.assertTrue(any(e.get("t") == "herr_fin" and e.get("rechazada") for e in self.eventos))

    def test_ciclo_confirmacion_kori_y_respuesta_claude_allow_deny(self):
        solicitud = {"type": "control_request", "request_id": "perm-puente", "request": {
            "subtype": "can_use_tool", "tool_name": "Bash", "input": {"command": "npm test"}}}
        for aprobado, esperado in ((True, "allow"), (False, "deny")):
            with self.subTest(aprobado=aprobado):
                conv = kori.Conversacion()
                def confirmar(cid, emitir):
                    conv._registrar_confirmacion(cid)
                    resultado, fallos = [], []
                    def esperar():
                        try:
                            resultado.append(conv._esperar_confirmacion(cid, emitir))
                        except Exception as e:
                            fallos.append(e)
                    hilo = threading.Thread(target=esperar)
                    hilo.start()
                    limite = time.monotonic() + 2
                    while cid not in conv.pendientes and time.monotonic() < limite:
                        time.sleep(0.001)
                    self.assertIn(cid, conv.pendientes)
                    self.assertTrue(conv.responder_confirmacion(cid, aprobado))
                    hilo.join(timeout=2)
                    self.assertFalse(hilo.is_alive())
                    self.assertEqual(fallos, [])
                    return resultado[0]
                _, lineas, _, _ = self._responder(
                    [solicitud, {"type": "result", "subtype": "success", "result": "Terminado."}],
                    confirmar=lambda cid, emitir: confirmar(cid, emitir),
                )
                respuesta = next(e for e in lineas if e.get("type") == "control_response")
                self.assertEqual(respuesta["response"]["response"]["behavior"], esperado)
                self.assertEqual(conv.pendientes, {})

    def test_decision_invalida_y_tiempo_de_espera_se_rechazan(self):
        solicitud = {"type": "control_request", "request_id": "perm-invalida", "request": {
            "subtype": "can_use_tool", "tool_name": "Bash", "input": {"command": "npm test"}}}
        for decision, fragmento in (("aprobar", "aprobación válida"), ("tiempo", "a tiempo")):
            with self.subTest(decision=decision):
                _, lineas, _, _ = self._responder(
                    [solicitud, {"type": "result", "subtype": "success", "result": "Cancelado."}],
                    confirmar=lambda *_: decision,
                )
                respuesta = next(e for e in lineas if e.get("type") == "control_response")
                self.assertEqual(respuesta["response"]["response"]["behavior"], "deny")
                self.assertIn(fragmento, respuesta["response"]["response"]["message"])

    def test_timeout_general_termina_el_proceso(self):
        proc = FakeProcess([])
        with patch.object(claude_code, "ejecutable", return_value="claude-falso"), \
                patch.object(claude_code.subprocess, "Popen", return_value=proc), \
                patch.object(claude_code, "_TIMEOUT_S", -1):
            with self.assertRaisesRegex(claude_code.ClaudeCodeError, "15 minutos"):
                claude_code.responder("Hola", self.proyecto, self.eventos.append, lambda: False,
                                      lambda *_: "si", lambda *_: {})
        self.assertIsNotNone(proc.returncode)
        self.assertLess(proc.returncode, 0)

    def test_respuesta_de_protocolo_invalida_cancela_el_proceso(self):
        for salida in (b"esto no es JSON\n", b"[]\n"):
            with self.subTest(salida=salida):
                proc = FakeProcess([], stdout=salida)
                with patch.object(claude_code, "ejecutable", return_value="claude-falso"), \
                        patch.object(claude_code.subprocess, "Popen", return_value=proc):
                    with self.assertRaises(claude_code.ClaudeCodeError):
                        claude_code.responder("Hola", self.proyecto, self.eventos.append, lambda: False,
                                              lambda *_: "si", lambda *_: {})
                self.assertIsNotNone(proc.returncode)
                self.assertLess(proc.returncode, 0)

    def test_desconexion_del_navegador_termina_cli_sin_aprobar(self):
        proc = FakeProcess([{"type": "control_request", "request_id": "perm-offline", "request": {
            "subtype": "can_use_tool", "tool_name": "Write",
            "input": {"file_path": "salida.txt", "content": "hola"}}}])
        confirmaciones = []
        def emitir(evento):
            if evento.get("t") == "herr":
                raise kori.ClienteDesconectado()
        with patch.object(claude_code, "ejecutable", return_value="claude-falso"), \
                patch.object(claude_code.subprocess, "Popen", return_value=proc):
            with self.assertRaises(kori.ClienteDesconectado):
                claude_code.responder("Hola", self.proyecto, emitir, lambda: False,
                                      lambda *args: confirmaciones.append(args) or "si", lambda *_: {})
        self.assertEqual(confirmaciones, [])
        self.assertFalse(any(json.loads(x).get("type") == "control_response" for x in proc.stdin.escrito.decode().splitlines()))
        self.assertIsNotNone(proc.returncode)
        self.assertLess(proc.returncode, 0)

    def test_cli_desconectado_al_responder_permiso_no_recibe_aprobacion(self):
        proc = FakeProcess([{"type": "control_request", "request_id": "perm-cli-offline", "request": {
            "subtype": "can_use_tool", "tool_name": "Bash", "input": {"command": "npm test"}}}])
        proc.stdin.fallar_en_escritura = 3  # initialize, mensaje del usuario y respuesta de permiso
        with patch.object(claude_code, "ejecutable", return_value="claude-falso"), \
                patch.object(claude_code.subprocess, "Popen", return_value=proc):
            with self.assertRaisesRegex(claude_code.ClaudeCodeError, "cerró el canal"):
                claude_code.responder("Hola", self.proyecto, self.eventos.append, lambda: False,
                                      lambda *_: "si", lambda *_: {})
        self.assertFalse(any(json.loads(x).get("type") == "control_response" for x in proc.stdin.escrito.decode().splitlines()))
        self.assertIsNotNone(proc.returncode)
        self.assertLess(proc.returncode, 0)

    def test_falla_cerrada_si_la_politica_de_kori_bloquea(self):
        eventos_cli = [
            {"type": "control_request", "request_id": "perm-3", "request": {
                "subtype": "can_use_tool", "tool_name": "Write",
                "input": {"file_path": "salida.txt", "content": "hola"}}},
            {"type": "result", "subtype": "success", "result": "Bloqueado."},
        ]
        confirmaciones = []
        _, lineas, _, _ = self._responder(
            eventos_cli,
            confirmar=lambda *_: confirmaciones.append(True) or "si",
            validar=lambda *_: (_ for _ in ()).throw(ValueError("Ruta sensible")),
        )
        self.assertEqual(confirmaciones, [])
        respuesta = next(e for e in lineas if e.get("type") == "control_response")
        self.assertEqual(respuesta["response"]["response"]["behavior"], "deny")
        self.assertEqual(respuesta["response"]["response"]["message"], "Ruta sensible")

    def test_estado_no_inicia_cli_y_prompt_conserva_historial(self):
        with patch.object(claude_code.shutil, "which", return_value=None):
            self.assertEqual(claude_code.estado(), {"instalado": False})
        prompt = claude_code.formar_prompt("Ahora ejecuta pruebas", [
            {"role": "user", "content": "Revisa el proyecto"},
            {"role": "assistant", "content": "Voy a revisar."},
            {"role": "tool", "content": "se omite"},
        ])
        self.assertIn("Revisa el proyecto", prompt)
        self.assertIn("Ahora ejecuta pruebas", prompt)
        self.assertNotIn("se omite", prompt)


class TestPoliticaKori(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="kori_claude_guard_")
        self.base = Path(self.tmp.name)
        self.proyecto = self.base / "proyecto"
        self.proyecto.mkdir()
        self.datos = patch.object(kori, "DATA", self.base / "kori-data")
        self.datos.start()
        self.cfg = {**kori.CONFIG_BASE, "permisos": "desarrollo", "sin_internet": False}
        self.config = patch.object(kori, "config", return_value=self.cfg)
        self.config.start()

    def tearDown(self):
        self.config.stop()
        self.datos.stop()
        self.tmp.cleanup()

    def test_limita_rutas_al_proyecto_y_bloquea_secretos(self):
        (self.proyecto / ".env").write_text("ANTHROPIC_API_KEY=secreto", encoding="utf-8")
        salida = kori.validar_herramienta_claude("Read", {"file_path": "README.md"}, self.proyecto)
        self.assertEqual(salida["destino"], str((self.proyecto / "README.md").resolve()))
        for ruta in (".env", str(self.base / "fuera.txt"), ".ssh/id_ed25519"):
            with self.subTest(ruta=ruta), self.assertRaises(kori.ErrorHerramienta):
                kori.validar_herramienta_claude("Read", {"file_path": ruta}, self.proyecto)

    def test_revalida_proyecto_fijado_antes_y_despues_del_permiso(self):
        otro = self.base / "otro-proyecto"
        otro.mkdir()
        with patch.object(kori, "proyecto_fijado", return_value={"ruta": str(self.proyecto)}):
            detalle = kori.validar_herramienta_claude_en_foco(
                "Write", {"file_path": "salida.txt", "content": "hola"}, self.proyecto)
        self.assertEqual(detalle["destino"], str((self.proyecto / "salida.txt").resolve()))
        with patch.object(kori, "proyecto_fijado", return_value={"ruta": str(otro)}):
            with self.assertRaisesRegex(kori.ErrorHerramienta, "proyecto en foco cambió"):
                kori.validar_herramienta_claude_en_foco(
                    "Write", {"file_path": "salida.txt", "content": "hola"}, self.proyecto)

    def test_perfil_solo_lectura_bloquea_edicion_y_comandos(self):
        self.cfg["permisos"] = "lectura"
        for nombre, args in [
            ("Write", {"file_path": "nuevo.txt", "content": "no"}),
            ("Edit", {"file_path": "README.md", "old_string": "a", "new_string": "b"}),
            ("Bash", {"command": "npm test"}),
        ]:
            with self.subTest(nombre=nombre), self.assertRaises(kori.ErrorHerramienta):
                kori.validar_herramienta_claude(nombre, args, self.proyecto)

    def test_modo_sin_internet_bloquea_bash_y_cli_no_omite_conversacion(self):
        self.cfg["sin_internet"] = True
        with self.assertRaises(kori.ErrorHerramienta):
            kori.validar_herramienta_claude("Bash", {"command": "npm test"}, self.proyecto)

    def test_cli_bloquea_lectura_si_perfil_invalido_o_sin_internet(self):
        self.cfg["permisos"] = "no-valido"
        with self.assertRaises(kori.ErrorHerramienta):
            kori.validar_herramienta_claude("Read", {"file_path": "README.md"}, self.proyecto)
        self.cfg["permisos"] = "lectura"
        self.cfg["sin_internet"] = True
        for nombre, argumentos in (("Read", {"file_path": "README.md"}), ("ExitPlanMode", {})):
            with self.subTest(nombre=nombre), self.assertRaises(kori.ErrorHerramienta):
                kori.validar_herramienta_claude(nombre, argumentos, self.proyecto)

    def test_bloquea_bash_de_claude_code_durante_flujo_seguro(self):
        kori.guardar_json("flujo_proyecto.json", {"actual": {
            "id": "flujo-1", "proyecto_id": "p1", "proyecto": "Proyecto",
            "raiz": str(self.proyecto), "fase": "pruebas", "archivos": {},
        }, "historial": []})
        with self.assertRaisesRegex(kori.ErrorHerramienta, "desde el chat de Kori"):
            kori.validar_herramienta_claude("Bash", {"command": "pytest -q"}, self.proyecto)

    def test_reversion_externa_de_claude_code_se_registra_aunque_falle_el_cli(self):
        archivo = self.proyecto / "app.py"
        original = "valor = 1\n"
        archivo.write_text(original, encoding="utf-8")
        kori.guardar_json("proyectos.json", [{"id": "p1", "nombre": "Proyecto", "ruta": str(self.proyecto)}])
        self.cfg["proyecto_activo"] = "p1"
        kori.iniciar_flujo("p1", "Cambiar valor")
        kori._fase_flujo("implementacion", "aprobar_plan")

        def responder_falso(_prompt, cwd, emitir, _cancelado, _confirmar, validar):
            entrada = {"file_path": "app.py", "content": "valor = 2\n"}
            detalle = validar("Write", entrada, cwd)
            emitir({"t": "herr", "id": "claude-perm-1", "nombre": "claude_code_action",
                    "args": {"tool_name": "Write", "input": entrada}, "confirmar": True,
                    "detalle": detalle})
            emitir({"t": "herr_fin", "id": "claude-perm-1", "ok": True, "salida": "Aprobado"})
            archivo.write_text("valor = 2\n", encoding="utf-8")
            raise claude_code.ClaudeCodeError("fallo simulado después de la escritura")

        eventos = []
        with patch.object(kori.claude_code, "responder", side_effect=responder_falso):
            kori.Conversacion().conversar("Cambia valor a 2", "claude_code", eventos.append)
        registro = kori._datos_flujo()["actual"]["archivos"][str(archivo.resolve())]
        self.assertEqual(registro["esperado_sha256"], kori._hash_archivo(archivo))
        estado_f = kori.revertir_flujo(True)
        self.assertEqual(estado_f["sesion"]["fase"], "revertido")
        self.assertEqual(archivo.read_text(encoding="utf-8"), original)

    def test_conversacion_claude_acepta_respuesta_inmediata_con_token(self):
        for aprobado, esperado in ((True, 'si'), (False, 'no')):
            with self.subTest(aprobado=aprobado):
                conv = kori.Conversacion()
                eventos = []
                def emitir_usuario(evento):
                    eventos.append(evento)
                    if evento.get('t') == 'herr' and evento.get('confirmar'):
                        self.assertTrue(conv.responder_confirmacion(evento['confirmacion_id'], aprobado))
                def responder_falso(_prompt, _cwd, emitir, _cancelado, confirmar, _validar):
                    emitir({'t': 'herr', 'id': 'claude-repetido', 'nombre': 'claude_code_action',
                            'args': {'tool_name': 'Bash', 'input': {'command': 'npm test'}},
                            'confirmar': True, 'detalle': {}})
                    self.assertEqual(confirmar('claude-repetido', emitir), esperado)
                    return 'Terminado.'
                with patch.object(kori, 'proyecto_fijado', return_value={'ruta': str(self.proyecto)}), \
                     patch.object(kori.claude_code, 'responder', side_effect=responder_falso):
                    conv.conversar('Revisa este proyecto', 'claude_code', emitir_usuario)
                solicitud = next(e for e in eventos if e.get('t') == 'herr')
                self.assertNotEqual(solicitud['id'], solicitud['confirmacion_id'])
                self.assertEqual(conv.pendientes, {})
                self.assertFalse(any(e.get('t') == 'error' for e in eventos))

    def test_conversacion_se_enruta_al_cli_y_guarda_respuesta(self):
        path_datos = kori.DATA
        path_datos.mkdir(parents=True)
        kori.guardar_json("chat.json", [])
        eventos = []
        def responder_falso(prompt, cwd, emitir, cancelado, confirmar, validar):
            self.assertIn("Solicitud actual del usuario", prompt)
            self.assertEqual(Path(cwd), self.proyecto)
            emitir({"t": "tok", "v": "Respuesta de Claude Code."})
            return "Respuesta de Claude Code."
        with patch.object(kori, "proyecto_fijado", return_value={"ruta": str(self.proyecto)}), \
                patch.object(kori.claude_code, "responder", side_effect=responder_falso) as responder:
            conv = kori.Conversacion()
            conv.conversar("Revisa este proyecto", "claude_code", eventos.append)
        self.assertEqual(responder.call_count, 1)
        self.assertIs(responder.call_args.args[5], kori.validar_herramienta_claude_en_foco)
        self.assertEqual(conv.mensajes[-1]["cerebro"], "claude_code")
        self.assertEqual(conv.mensajes[-1]["content"], "Respuesta de Claude Code.")
        self.assertTrue((path_datos / "chat.json").is_file())
        self.assertTrue(any(e.get("t") == "tok" for e in eventos))


if __name__ == "__main__":
    unittest.main()
