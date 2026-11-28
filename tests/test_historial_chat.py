import json
import tempfile
import unittest
from pathlib import Path

import historial_chat


class TestHistorialChat(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.datos = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_migra_chat_existente_y_archiva_al_cambiar(self):
        mensajes = [
            {"role": "user", "content": "Revisa el proyecto de redes"},
            {"role": "assistant", "content": "Claro"},
        ]
        ident, recuperados = historial_chat.iniciar(self.datos, mensajes)
        self.assertEqual(recuperados, mensajes)
        historial_chat.archivar(self.datos, ident, mensajes)
        lista = historial_chat.listar(self.datos, ident)
        self.assertEqual(len(lista), 1)
        self.assertEqual(lista[0]["titulo"], "Revisa el proyecto de redes")
        self.assertTrue(lista[0]["activa"])
        self.assertEqual(historial_chat.cargar(self.datos, ident), mensajes)

    def test_renombrar_eliminar_y_no_borrar_conversacion_activa(self):
        ident, _ = historial_chat.iniciar(self.datos, [])
        mensajes = [{"role": "user", "content": "Preparar una prueba"}]
        historial_chat.archivar(self.datos, ident, mensajes)
        historial_chat.renombrar(self.datos, ident, "Prueba de red")
        self.assertEqual(historial_chat.listar(self.datos, ident)[0]["titulo"], "Prueba de red")
        with self.assertRaisesRegex(ValueError, "otra conversación"):
            historial_chat.eliminar(self.datos, ident, activa=ident)
        historial_chat.eliminar(self.datos, ident, activa="b" * 32)
        self.assertEqual(historial_chat.listar(self.datos, "b" * 32), [])
        self.assertFalse((self.datos / "conversaciones" / f"{ident}.json").exists())

    def test_recupera_snapshot_activo_si_chat_json_quedo_vacio(self):
        ident = "c" * 32
        mensajes = [{"role": "user", "content": "No perder el contexto"}]
        indice = {
            "version": 1,
            "activa": ident,
            "conversaciones": [
                {
                    "id": ident,
                    "titulo": "No perder el contexto",
                    "creada": "2026-01-01T00:00:00+00:00",
                    "actualizada": "2026-01-01T00:00:00+00:00",
                    "cantidad": 1,
                    "manual": False,
                }
            ],
        }
        historial_chat._escribir_indice(self.datos, indice)
        historial_chat._guardar_atomico(
            historial_chat._ruta_conversacion(self.datos, ident), json.dumps(mensajes).encode("utf-8")
        )
        ident_recuperado, recuperados = historial_chat.iniciar(self.datos, [])
        self.assertEqual(ident_recuperado, ident)
        self.assertEqual([m["content"] for m in recuperados], ["No perder el contexto"])
        self.assertRegex(recuperados[0]["id"], r"^[0-9a-f]{32}$")

    def test_indice_con_cantidad_malformada_no_rompe_listado(self):
        ident = "d" * 32
        indice = {
            "version": 1,
            "activa": ident,
            "conversaciones": [
                {
                    "id": ident,
                    "titulo": "Registro dañado",
                    "cantidad": "no es un número",
                }
            ],
        }
        historial_chat._ruta_indice(self.datos).write_text(json.dumps(indice), encoding="utf-8")
        self.assertEqual(historial_chat.listar(self.datos, ident), [])

    def test_limita_retencion_y_titulo(self):
        ident = None
        for n in range(historial_chat.MAX_CONVERSACIONES + 4):
            ident = f"{n + 1:032x}"
            mensajes = [{"role": "user", "content": f"Consulta {n} " + "x" * 120}]
            historial_chat.archivar(self.datos, ident, mensajes)
        lista = historial_chat.listar(self.datos, ident)
        self.assertEqual(len(lista), historial_chat.MAX_CONVERSACIONES)
        self.assertLessEqual(len(lista[0]["titulo"]), historial_chat.MAX_TITULO)
        self.assertTrue(lista[0]["activa"])


if __name__ == "__main__":
    unittest.main()
