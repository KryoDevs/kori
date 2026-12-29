# -*- coding: utf-8 -*-
"""Pruebas de kori_mcp.py: Kori como servidor MCP de lectura, con el cliente propio.

Se conecta el ClienteMCP real de Kori (mcp_cliente.py) a kori_mcp.py por
subproceso: initialize, tools/list y tools/call. Solo lectura: ninguna
herramienta expuesta puede escribir.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import kori
from mcp_cliente import ClienteMCP

RUTA_SERVIDOR = str(Path(__file__).resolve().parent.parent / "kori_mcp.py")


class TestKoriServidorMcp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        kori.preparar_datos()
        if kori.CONV is None:
            kori.CONV = kori.Conversacion()

    def setUp(self):
        # el subproceso trabaja en una carpeta de datos aislada, nunca en la del usuario
        self.datos = tempfile.mkdtemp(prefix="kori_mcp_datos_")
        self.cliente = ClienteMCP(sys.executable, [RUTA_SERVIDOR], timeout=30,
                                  entorno={"KORI_DATA": self.datos})

    def tearDown(self):
        try:
            self.cliente.cerrar()
        except Exception:
            pass

    def test_inicializa_y_lista_herramientas_de_lectura(self):
        nombres = {h["name"] for h in self.cliente.listar_herramientas()}
        esperados = {"kori_estado", "kori_memoria_buscar", "kori_notas_leer",
                     "kori_tareas_listar", "kori_proyectos_listar",
                     "kori_bitacora_resumen", "kori_spotify_estado"}
        self.assertEqual(nombres, esperados)

    def test_estado_devuelve_la_version_y_el_perfil(self):
        resultado = self.cliente.llamar("kori_estado", {})
        datos = json.loads(resultado)
        self.assertEqual(datos["version"], kori.VERSION)
        self.assertIn(datos["perfil"], ("lectura", "documentos", "desarrollo"))
        self.assertIn("spotify_conectado", datos)

    def test_llamadas_a_lecturas_reales(self):
        self.assertTrue(self.cliente.llamar("kori_tareas_listar", {}).strip())
        listado = self.cliente.llamar("kori_proyectos_listar", {})
        self.assertTrue(listado.strip(), "el listado responde aunque el catálogo venga sembrado")
        resumen = self.cliente.llamar("kori_bitacora_resumen", {})
        self.assertIn("por_accion", resumen, "el resumen de la bitácora llega en JSON")

    def test_memoria_responde_buscando(self):
        salida = self.cliente.llamar("kori_memoria_buscar", {"consulta": "pato-fresa-42"})
        self.assertTrue(isinstance(salida, str) and salida)

    def test_herramienta_desconocida_y_argumento_faltante_sin_reventar(self):
        with self.assertRaises(Exception):
            self.cliente.llamar("kori_borrar_todo", {})
        salida = self.cliente.llamar("kori_memoria_buscar", {})
        self.assertTrue(salida, "un argumento faltante responde algo útil, no cuelga")

    def test_nada_de_lo_expuesto_escribe(self):
        """El catálogo completo es de lectura: no hay handlers de escritura."""
        import kori_mcp
        for herramienta in kori_mcp.HERRAMIENTAS:
            nombre = herramienta["name"]
            self.assertNotIn(nombre, {"kori_guardar", "kori_borrar", "kori_ejecutar"},
                            "solo existen herramientas de consulta")
        # la ejecución real de las consultas no crea ficheros nuevos de contenido
        antes = sorted(p.name for p in kori.DATA.glob("*.json"))
        kori_mcp._estado({})
        kori_mcp._bitacora({})
        despues = sorted(p.name for p in kori.DATA.glob("*.json"))
        self.assertEqual(antes, despues)


if __name__ == "__main__":
    unittest.main()
