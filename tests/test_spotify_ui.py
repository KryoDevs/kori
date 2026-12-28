# -*- coding: utf-8 -*-
"""Pruebas de la zona Spotify: estado para la UI, control y endpoint HTTP.

El conector real (conectores.py) se parchea: aquí se prueba el pegamento
kori.spotify_ahora / kori.spotify_accion_ui y las rutas /api/spotify, no la
API de Spotify. No hace ninguna llamada de red.
"""
import json
import sys
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import conectores
import kori


REPRODUCCION = {"reproduciendo": True, "cancion": "Blinding Lights", "artistas": "The Weeknd",
                "album": "After Hours", "avance_s": 42, "duracion_s": 200,
                "dispositivo": "Este equipo", "aleatorio": False, "uri": "spotify:track:1",
                "portada": "https://i.scdn.co/x.jpg"}


class TestSpotifyEstado(unittest.TestCase):
    def test_sin_conectar_da_puente_para_autorizar(self):
        with patch.object(conectores, "_clave_segura", return_value=""):
            estado = kori.spotify_ahora()
        self.assertFalse(estado["conectado"])
        self.assertIn("redirect_uri", estado, "la UI necesita el URI de retorno para guiar la conexión")
        self.assertIn("127.0.0.1:8788", estado["redirect_uri"])

    def test_conectado_con_reproduccion_activa(self):
        with patch.object(conectores, "_leer", return_value={"vence": time.time() + 900}), \
             patch.object(conectores, "_clave_segura", return_value="tok"), \
             patch.object(conectores, "cliente_id", return_value="cli"), \
             patch.object(conectores, "_reproduccion", return_value=dict(REPRODUCCION)):
            estado = kori.spotify_ahora()
        self.assertTrue(estado["conectado"])
        self.assertTrue(estado["activo"])
        self.assertEqual(estado["cancion"], "Blinding Lights")
        self.assertEqual(estado["portada"], "https://i.scdn.co/x.jpg")
        self.assertEqual(estado["avance_s"], 42)

    def test_conectado_sin_reproduccion_no_reventa(self):
        with patch.object(conectores, "_leer", return_value={"vence": time.time() + 900}), \
             patch.object(conectores, "_clave_segura", return_value="tok"), \
             patch.object(conectores, "cliente_id", return_value="cli"), \
             patch.object(conectores, "_reproduccion",
                          side_effect=conectores.ErrorConector("Sin reproducción activa.")):
            estado = kori.spotify_ahora()
        self.assertTrue(estado["conectado"])
        self.assertFalse(estado["activo"])
        self.assertIn("Sin reproducción activa", estado["error"])

    def test_reproduccion_incluye_portada_del_album(self):
        respuesta = {"is_playing": True, "progress_ms": 42000,
                     "item": {"name": "Cancion", "artists": [{"name": "A"}],
                              "album": {"name": "D", "images": [{"url": "https://i.scdn.co/x.jpg"}]},
                              "duration_ms": 200000, "uri": "spotify:track:1"},
                     "device": {"name": "PC"}, "shuffle_state": False}
        with patch.object(conectores, "_token_actual", return_value="tok"), \
             patch.object(conectores, "_http_json", return_value=(respuesta, 200)):
            r = conectores._reproduccion(Path("datos-de-prueba"))
        self.assertEqual(r["portada"], "https://i.scdn.co/x.jpg")


class TestSpotifyAccionUi(unittest.TestCase):
    def test_control_llega_al_conector_y_a_la_bitacora(self):
        llamadas = []
        with patch.object(conectores, "spotify_accion",
                          side_effect=lambda datos, args: llamadas.append(args) or "Reproducción en pausa."), \
             patch.object(kori, "auditar", side_effect=lambda acc, det=None: llamadas.append({"bitacora": acc})):
            salida = kori.spotify_accion_ui("pausa")
        self.assertEqual(llamadas[0], {"accion": "pausa"})
        self.assertEqual(llamadas[1], {"bitacora": "spotify_pausa"})
        self.assertEqual(salida, {"detalle": "Reproducción en pausa."})

    def test_cliente_y_canje_pasan_sus_argumentos(self):
        vistos = []
        with patch.object(conectores, "spotify_accion",
                          side_effect=lambda datos, args: vistos.append(dict(args)) or "ok"), \
             patch.object(kori, "auditar", lambda *a, **k: None):
            kori.spotify_accion_ui("cliente", cliente_id="abcd1234abcd1234")
            kori.spotify_accion_ui("canjear", url="http://127.0.0.1:8788/callback?code=abc")
        self.assertEqual(vistos[0]["cliente_id"], "abcd1234abcd1234")
        self.assertEqual(vistos[1]["url"], "http://127.0.0.1:8788/callback?code=abc")
        self.assertNotIn("uri", vistos[0])

    def test_accion_desconocida_rechazada(self):
        with self.assertRaises(kori.ErrorHerramienta) as ctx:
            kori.spotify_accion_ui("volar")
        self.assertIn("play", str(ctx.exception), "el error lista las acciones válidas")

    def test_error_del_conector_sale_como_herramienta(self):
        with patch.object(conectores, "spotify_accion",
                          side_effect=conectores.ErrorConector("Spotify no está conectado: …")), \
             patch.object(kori, "auditar", lambda *a, **k: None):
            with self.assertRaises(kori.ErrorHerramienta) as ctx:
                kori.spotify_accion_ui("siguiente")
        self.assertIn("no está conectado", str(ctx.exception))


class TestSpotifyHttp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        kori.preparar_datos()
        if kori.CONV is None:
            kori.CONV = kori.Conversacion()

    def _servidor(self):
        srv = kori.ThreadingHTTPServer(("127.0.0.1", 0), kori.Manejador)
        import threading
        hilo = threading.Thread(target=srv.serve_forever, daemon=True)
        hilo.start()
        return srv

    def test_get_estado(self):
        srv = self._servidor()
        try:
            with patch.object(kori, "spotify_ahora",
                              return_value={"conectado": True, "activo": True,
                                            "reproduciendo": True, "cancion": "Cancion"}):
                url = f"http://127.0.0.1:{srv.server_address[1]}/api/spotify"
                req = urllib.request.Request(url, headers={"X-Kori-Token": kori.TOKEN})
                datos = json.loads(urllib.request.urlopen(req, timeout=5).read().decode("utf-8"))
            self.assertTrue(datos["conectado"])
            self.assertEqual(datos["cancion"], "Cancion")
        finally:
            srv.server_close()

    def test_post_control(self):
        srv = self._servidor()
        try:
            with patch.object(kori, "spotify_accion_ui",
                              return_value={"detalle": "Pasó a la siguiente pista."}) as accion:
                url = f"http://127.0.0.1:{srv.server_address[1]}/api/spotify"
                cuerpo = json.dumps({"accion": "siguiente"}).encode("utf-8")
                req = urllib.request.Request(url, data=cuerpo, headers={"X-Kori-Token": kori.TOKEN,
                                                                        "Content-Type": "application/json"},
                                             method="POST")
                datos = json.loads(urllib.request.urlopen(req, timeout=5).read().decode("utf-8"))
            accion.assert_called_once()
            self.assertEqual(accion.call_args.args[0], "siguiente")
            self.assertEqual(datos, {"detalle": "Pasó a la siguiente pista."})
        finally:
            srv.server_close()

    def test_post_accion_invalida_rechazada(self):
        srv = self._servidor()
        try:
            url = f"http://127.0.0.1:{srv.server_address[1]}/api/spotify"
            cuerpo = json.dumps({"accion": "volar"}).encode("utf-8")
            req = urllib.request.Request(url, data=cuerpo, headers={"X-Kori-Token": kori.TOKEN,
                                                                    "Content-Type": "application/json"},
                                         method="POST")
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(req, timeout=5)
            self.assertEqual(ctx.exception.code, 400)
            detalle = json.loads(ctx.exception.read().decode("utf-8"))
            self.assertIn("Acción Spotify desconocida", detalle["error"])
        finally:
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
