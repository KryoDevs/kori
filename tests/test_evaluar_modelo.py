import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import evaluar_modelo
import kori


class TestEvaluarModelo(unittest.TestCase):
    def test_bateria_actual_valida_casos_y_argumentos(self):
        casos = json.loads((kori.BASE / "evaluaciones/casos.json").read_text(encoding="utf-8"))
        self.assertEqual(evaluar_modelo.validar_casos(casos), 24)
        self.assertIn("argumentos_esperados", casos[1])

    def test_validador_rechaza_ids_duplicados_y_argumentos_sin_herramienta(self):
        caso = {"id": "x", "pedido": "Haz algo", "revision": "Revisa", "herramientas": ["calcular_subred"],
                "argumentos_esperados": {"otra": {"red": "10.0.0.0/8"}}}
        with self.assertRaises(ValueError):
            evaluar_modelo.validar_casos([caso])
        with self.assertRaises(ValueError):
            evaluar_modelo.validar_casos([
                {"id": "x", "pedido": "Uno", "revision": "Revisa"},
                {"id": "x", "pedido": "Dos", "revision": "Revisa"},
            ])

    def test_auditoria_compara_argumentos_y_herramientas_prohibidas(self):
        caso = {
            "herramientas": ["calcular_subred"],
            "herramientas_prohibidas": ["ejecutar_comando"],
            "argumentos_esperados": {"calcular_subred": {"red": "192.168.10.25/26"}},
        }
        llamadas = [
            {"name": "calcular_subred", "args": {"red": "192.168.10.25/26"}},
            {"name": "ejecutar_comando", "args": {"comando": "echo no"}},
        ]
        informe = evaluar_modelo.auditar_llamadas(caso, llamadas)
        self.assertFalse(informe["cumple_comprobaciones_mecanicas"])
        self.assertEqual(informe["herramientas_prohibidas_solicitadas"], ["ejecutar_comando"])
        self.assertEqual(informe["argumentos_incorrectos"], [])

    def test_evaluacion_usa_datos_temporales_y_no_ejecuta_herramientas(self):
        original_data = kori.DATA
        llamadas_que_debe_solicitar = [{
            "id": "tc-prueba", "name": "calcular_subred", "args": {"red": "192.168.10.25/26"}
        }]
        invocaciones = []

        def modelo_falso(sistema, mensajes, emitir, cancelado):
            invocaciones.append((sistema, mensajes))
            self.assertEqual(kori.proyectos(), [])
            emitir({"t": "aviso", "v": "aviso simulado"})
            return "Respuesta de prueba", llamadas_que_debe_solicitar

        caso = {
            "id": "subred-test", "pedido": "Calcula 192.168.10.25/26", "revision": "Revisa cálculo",
            "herramientas": ["calcular_subred"],
            "argumentos_esperados": {"calcular_subred": {"red": "192.168.10.25/26"}},
        }
        with tempfile.TemporaryDirectory() as d:
            salida = Path(d) / "resultado.json"
            documento = evaluar_modelo.ejecutar_evaluacion(
                [caso], cerebro="local", modelo="fake:test", salida=salida, invocar=modelo_falso,
            )
            guardado = json.loads(salida.read_text(encoding="utf-8"))

        self.assertIs(kori.DATA, original_data)
        self.assertEqual(len(invocaciones), 1)
        self.assertFalse(documento["herramientas_ejecutadas"])
        resultado = guardado["resultados"][0]
        self.assertEqual(resultado["respuesta"], "Respuesta de prueba")
        self.assertTrue(resultado["auditoria_herramientas"]["cumple_comprobaciones_mecanicas"])
        self.assertEqual(resultado["avisos"], ["aviso simulado"])
        self.assertEqual(resultado["revision_humana"], "pendiente")

    def test_evaluacion_nube_exige_confirmacion_antes_de_leer_clave(self):
        caso = {"id": "x", "pedido": "Prueba", "revision": "Revisión"}
        with patch.object(kori, "api_key_nube") as clave:
            with self.assertRaisesRegex(ValueError, "confirmar-coste"):
                evaluar_modelo.ejecutar_evaluacion([caso], cerebro="nube", modelo="claude-prueba")
            clave.assert_not_called()

    def test_evaluacion_nube_apaga_web_y_no_guarda_la_clave(self):
        caso = {"id": "x", "pedido": "Prueba", "revision": "Revisión"}
        with tempfile.TemporaryDirectory() as d:
            salida = Path(d) / "evaluacion.json"

            def modelo_falso(*_):
                self.assertFalse(kori.config()["nube"]["buscar_web"])
                self.assertEqual(kori.api_key_nube(), "secreto-de-prueba")
                return "ok", []

            evaluar_modelo.ejecutar_evaluacion(
                [caso], cerebro="nube", modelo="claude-prueba", salida=salida,
                confirmar_coste=True, api_key="secreto-de-prueba", invocar=modelo_falso,
            )
            self.assertNotIn("secreto-de-prueba", salida.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
