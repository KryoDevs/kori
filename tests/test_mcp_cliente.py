"""M4 PoC: cliente MCP stdio contra el servidor de prueba del repo.

Apunta a tests/servidor_mcp_prueba.py con el intérprete actual: sin red,
sin dependencias externas. Cubre el apretón de manos, herramientas, errores
(isError y JSON-RPC) y el timeout que mata al hijo colgado.
"""

import sys
import unittest
from pathlib import Path

from mcp_cliente import ClienteMCP, ErrorMCP, TiempoAgotado

SERVIDOR = str(Path(__file__).resolve().parent / "servidor_mcp_prueba.py")


def cliente(timeout=30.0):
    return ClienteMCP(sys.executable, [SERVIDOR], timeout=timeout)


class TestClienteMCP(unittest.TestCase):
    def test_apreton_de_manos_y_listado(self):
        with cliente() as c:
            self.assertEqual(c.nombre_servidor, "kori-prueba")
            self.assertEqual(c.version_protocolo, "2024-11-05")
            self.assertTrue(c.vivo())
            nombres = [h["name"] for h in c.listar_herramientas()]
            self.assertEqual(nombres, ["eco", "suma", "rompe", "lento"])
            esquema = c.listar_herramientas()[0]["inputSchema"]
            self.assertIn("required", esquema)

    def test_llamar_herramientas_con_unicode(self):
        with cliente() as c:
            self.assertEqual(c.llamar("eco", {"texto": "hola ñandú ✓"}), "hola ñandú ✓")
            self.assertEqual(c.llamar("suma", {"a": 2, "b": 40}), "42")

    def test_herramienta_con_iserror_y_desconocida(self):
        with cliente() as c:
            with self.assertRaises(ErrorMCP) as ctx:
                c.llamar("rompe", {})
            self.assertIn("Fallo a propósito", str(ctx.exception))
            with self.assertRaises(ErrorMCP) as ctx2:
                c.llamar("fantasma", {})
            self.assertIn("desconocida", str(ctx2.exception))

    def test_timeout_mata_al_servidor_colgado(self):
        c = cliente(timeout=1.5)
        try:
            self.assertTrue(c.vivo())
            with self.assertRaises(TiempoAgotado):
                c.llamar("lento", {})
            self.assertFalse(c.vivo(), "el hijo colgado debe quedar muerto tras el timeout")
        finally:
            c.cerrar()

    def test_cierre_ordenado_termina_al_hijo(self):
        c = cliente()
        c.listar_herramientas()
        c.cerrar()
        self.assertEqual(c._proceso.poll(), 0, "el servidor de prueba debe salir limpio al cerrar stdin")

    def test_comando_inexistente_da_error_claro(self):
        with self.assertRaises(ErrorMCP) as ctx:
            ClienteMCP("no-existe-comando-kori-xyz", [])
        self.assertIn("No se pudo iniciar", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
