import copy
import json
import unittest
from unittest.mock import patch

import kori


class RespuestaSSE:
    def __init__(self, eventos):
        self.lineas = [b"data: " + json.dumps(e).encode("utf-8") + b"\n\n" for e in eventos]

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def __iter__(self):
        return iter(self.lineas)


class TestEsquemasYMetricasProveedor(unittest.TestCase):
    def setUp(self):
        self.salud_original = dict(kori.SALUD_IA)
        self.cfg = copy.deepcopy(kori.CONFIG_BASE)
        self.cfg["local"]["contexto"] = 8192
        self.cfg["nube"]["modelo"] = "claude-prueba"
        self.cfg["nube"]["buscar_web"] = False
        self.parche_config = patch.object(kori, "config", return_value=self.cfg)
        self.parche_config.start()

    def tearDown(self):
        self.parche_config.stop()
        kori.SALUD_IA.clear()
        kori.SALUD_IA.update(self.salud_original)

    def test_esquemas_anthropic_reducen_herramientas_por_dominio(self):
        mensajes = [{"role": "user", "content": "Genera configuración OSPF para 192.168.10.0/24"}]
        esquemas = kori._esquemas_anthropic(mensajes)
        nombres = {e["name"] for e in esquemas}
        self.assertIn("generar_servicios_red", nombres)
        self.assertNotIn("ejecutar_comando", nombres)
        self.assertLess(len(esquemas), len(kori.HERRAMIENTAS))
        self.assertTrue(all("input_schema" in e and "description" in e for e in esquemas))

    def test_esquemas_anthropic_combina_busqueda_documental_y_dominio_tecnico(self):
        mensajes = [{"role": "user", "content": "En el expediente demo busca en fuentes pérdida óptica de GPON"}]
        nombres = {e["name"] for e in kori._esquemas_anthropic(mensajes)}
        self.assertIn("taller_informes", nombres)
        self.assertIn("calcular_telecom", nombres)
        self.assertNotIn("ejecutar_comando", nombres)

    def test_esquemas_anthropic_ocultan_mutaciones_bajo_solo_lectura(self):
        self.cfg["permisos"] = "lectura"
        mensajes = [{"role": "user", "content": "Edita este proyecto Python y ejecuta las pruebas"}]
        nombres = {e["name"] for e in kori._esquemas_anthropic(mensajes)}
        self.assertNotIn("editar_archivo", nombres)
        self.assertNotIn("escribir_archivo", nombres)
        self.assertNotIn("ejecutar_comando", nombres)
        self.assertIn("leer_archivo", nombres)

    def test_anthropic_registra_tokens_y_latencia_de_stream(self):
        eventos = [
            {"type": "message_start", "message": {"model": "claude-prueba", "usage": {"input_tokens": 17, "output_tokens": 1}}},
            {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
            {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "Respuesta simulada."}},
            {"type": "message_delta", "delta": {"stop_reason": "end_turn"}, "usage": {"output_tokens": 5}},
            {"type": "message_stop"},
        ]
        respuesta = RespuestaSSE(eventos)
        salida_eventos = []
        mensaje = [{"role": "user", "content": "Genera configuración OSPF para 192.168.10.0/24"}]
        with patch.object(kori, "api_key_nube", return_value="clave-de-prueba"), \
                patch.object(kori.SIN_PROXY, "open", return_value=respuesta) as abrir:
            texto, llamadas = kori.modelo_nube("Instrucciones de prueba", mensaje, salida_eventos.append, lambda: False)

        self.assertEqual(texto, "Respuesta simulada.")
        self.assertEqual(llamadas, [])
        self.assertTrue(any(e.get("t") == "tok" for e in salida_eventos))
        self.assertEqual(kori.SALUD_IA["proveedor"], "Anthropic")
        self.assertEqual(kori.SALUD_IA["modelo"], "claude-prueba")
        self.assertEqual(kori.SALUD_IA["entrada_tokens"], 17)
        self.assertEqual(kori.SALUD_IA["salida_tokens"], 5)
        self.assertIsNone(kori.SALUD_IA["tps"])
        self.assertGreaterEqual(kori.SALUD_IA["duracion_s"], 0)
        self.assertGreaterEqual(kori.SALUD_IA["latencia_primera_salida_s"], 0)

        cuerpo = json.loads(abrir.call_args.args[0].data.decode("utf-8"))
        nombres = {e["name"] for e in cuerpo["tools"]}
        self.assertIn("generar_servicios_red", nombres)
        self.assertNotIn("ejecutar_comando", nombres)
        self.assertNotIn("web_search", nombres)


if __name__ == "__main__":
    unittest.main()
