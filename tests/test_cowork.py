import unittest

import cowork


class TestCoworkDatosYPrompts(unittest.TestCase):
    def setUp(self):
        self.modelos_nube = ["claude-haiku-5-5", "claude-sonnet-5-5"]

    def test_equipo_por_defecto_y_roles(self):
        agentes = cowork.agentes_por_defecto()
        self.assertEqual(len(agentes), 3)
        self.assertTrue(all(a["proveedor"] == "local" and not a["modelo"] for a in agentes))
        self.assertEqual(set(cowork.ROLES), {"analista", "especialista", "revisor", "sintesis"})

    def test_validar_agentes_acepta_modelos_locales_y_nube(self):
        agentes = cowork.agentes_por_defecto()[:2]
        agentes[0]["modelo"] = "qwen2.5-coder:7b"
        agentes[1].update(proveedor="anthropic", modelo="claude-sonnet-5-5", enfoque="Prioriza riesgos de seguridad.")
        resultado = cowork.validar_agentes(agentes, self.modelos_nube)
        self.assertEqual(resultado[0]["modelo"], "qwen2.5-coder:7b")
        self.assertEqual(resultado[1]["proveedor"], "anthropic")
        self.assertEqual(resultado[1]["enfoque"], "Prioriza riesgos de seguridad.")

    def test_validar_equipo_rechaza_tamano_ids_nombres_y_proveedores_invalidos(self):
        with self.assertRaisesRegex(ValueError, "entre 2 y 4"):
            cowork.validar_agentes(cowork.agentes_por_defecto()[:1], self.modelos_nube)
        duplicados = cowork.agentes_por_defecto()[:2]
        duplicados[1]["id"] = duplicados[0]["id"]
        with self.assertRaisesRegex(ValueError, "IDs"):
            cowork.validar_agentes(duplicados, self.modelos_nube)
        repetidos = cowork.agentes_por_defecto()[:2]
        repetidos[1]["nombre"] = repetidos[0]["nombre"]
        with self.assertRaisesRegex(ValueError, "nombres distintos"):
            cowork.validar_agentes(repetidos, self.modelos_nube)
        invalido = cowork.agentes_por_defecto()[:2]
        invalido[0]["proveedor"] = "claude_code"
        with self.assertRaisesRegex(ValueError, "Claude Code"):
            cowork.validar_agentes(invalido, self.modelos_nube)

    def test_validar_modelo_nube_exige_catalogo_permitido(self):
        agentes = cowork.agentes_por_defecto()[:2]
        agentes[0].update(proveedor="anthropic", modelo="openai/gpt")
        with self.assertRaisesRegex(ValueError, "catálogo"):
            cowork.validar_agentes(agentes, self.modelos_nube)

    def test_datos_mal_formados_recuperan_equipo_base_y_limpian_sesiones(self):
        normalizados = cowork.normalizar_datos({"agentes": [{"id": "invalido"}], "sesiones": "no"}, self.modelos_nube)
        self.assertEqual(normalizados["agentes"], cowork.agentes_por_defecto())
        self.assertEqual(normalizados["sesiones"], [])

    def test_prompt_de_paso_incluye_aportes_previos_recortados_y_no_los_trata_como_evidencia(self):
        agente = cowork.agentes_por_defecto()[2]
        sesion = cowork.nueva_sesion("Revisa una arquitectura hipotética.", [agente, {**agente, "id": "sintesis", "nombre": "Cierre", "rol": "sintesis"}])
        previo = {"estado": "completado", "nombre": "Analista", "rol_nombre": "Analista", "salida": "PROPUESTA" + "x" * 5000}
        entrada = cowork.preparar_entrada(sesion["objetivo"], [previo])
        self.assertIn("OBJETIVO ORIGINAL", entrada)
        self.assertIn("APORTES PREVIOS", entrada)
        self.assertIn("no son evidencia verificada", entrada)
        self.assertIn("contexto anterior recortado", entrada)
        self.assertLess(len(entrada), 5000)
        sistema = cowork.sistema_agente(sesion["pasos"][0])
        self.assertIn("No tienes herramientas", sistema)
        self.assertIn("Revisor", sistema)

    def test_sesion_tiene_ids_unicos_y_vista_de_resumen_no_incluye_textos(self):
        sesion = cowork.nueva_sesion("Diseña un plan de pruebas.", cowork.agentes_por_defecto())
        sesion["pasos"][0]["entrada"] = "prompt privado"
        sesion["pasos"][0]["salida"] = "salida detallada"
        resumen = cowork.resumen_sesion(sesion)
        self.assertEqual(len({p["id"] for p in sesion["pasos"]}), len(sesion["pasos"]))
        self.assertNotIn("entrada", resumen["pasos"][0])
        self.assertNotIn("salida", resumen["pasos"][0])
        self.assertIn("objetivo", resumen)


if __name__ == "__main__":
    unittest.main()
