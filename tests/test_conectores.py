"""Pruebas del conector Spotify con transporte simulado (sin red)."""
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

import conectores
import kori


class PruebasConectores(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='kori_conector_')
        self.dir = Path(self.tmp.name)
        self.datos = patch.object(kori, 'DATA', self.dir / 'data')
        self.datos.start()
        kori.preparar_datos()
        # Hermeticidad: ninguna prueba lee ni escribe el keyring del sistema.
        # En Windows el Administrador de credenciales persiste entre corridas y
        # contaminó la CI (los tokens de una pasada se veían en la siguiente).
        self.falso_keyring = types.SimpleNamespace(
            get_password=lambda servicio, campo: None,
            set_password=lambda servicio, campo, valor: None,
            delete_password=lambda servicio, campo: None)
        self._keyring_previo = sys.modules.get('keyring')
        sys.modules['keyring'] = self.falso_keyring
        self.claves = [patch.object(conectores, '_clave_segura', self._clave_segura_archivo),
                       patch.object(conectores, '_clave_guardar', self._clave_guardar_archivo)]
        for parche in self.claves:
            parche.start()

    def tearDown(self):
        for parche in reversed(self.claves):
            parche.stop()
        if self._keyring_previo is None:
            sys.modules.pop('keyring', None)
        else:
            sys.modules['keyring'] = self._keyring_previo
        self.datos.stop()
        self.tmp.cleanup()

    @staticmethod
    def _clave_segura_archivo(datos, campo):
        return str(conectores._leer(datos).get(campo) or "")

    @staticmethod
    def _clave_guardar_archivo(datos, campo, valor):
        estructura = conectores._leer(datos)
        estructura[campo] = valor
        conectores._guardar(datos, estructura)
        return False

    def test_cliente_id_validacion(self):
        with self.assertRaises(conectores.ErrorConector):
            conectores.guardar_cliente(kori.DATA, 'corto!')
        cid = conectores.guardar_cliente(kori.DATA, 'Abcdefgh12345678')
        self.assertEqual(conectores.cliente_id(kori.DATA), cid)
        est = conectores.estado(kori.DATA)
        self.assertFalse(est['conectado'])
        self.assertTrue(est['cliente_id_registrado'])

    def test_hermetico_sin_keyring_del_sistema(self):
        """Regresión de CI: aunque el keyring del sistema tenga tokens viejos de otra
        corrida, las pruebas solo ven su almacén de archivos aislado."""
        self.falso_keyring.get_password = lambda servicio, campo: 'token-viejo'
        conectores.guardar_cliente(kori.DATA, 'Abcdefgh12345678')
        est = conectores.estado(kori.DATA)
        self.assertFalse(est['conectado'])
        self.assertFalse(est['sesion_valida'])

    def test_iniciar_sin_cliente_falla(self):
        with self.assertRaises(conectores.ErrorConector):
            conectores.iniciar_conexion(kori.DATA)

    def test_iniciar_y_canjear(self):
        import urllib.parse
        conectores.guardar_cliente(kori.DATA, 'Abcdefgh12345678')
        url = conectores.iniciar_conexion(kori.DATA)
        self.assertIn(conectores.AUTORIZAR, url)
        self.assertIn('code_challenge_method=S256', url)
        consulta = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        self.assertEqual(consulta.get('redirect_uri'), [conectores.REDIRECCION_URI])
        self.assertEqual(consulta.get('client_id'), ['Abcdefgh12345678'])
        # Sin canjear aún: no hay sesión.
        self.assertFalse(conectores.estado(kori.DATA)['sesion_valida'])

        estado_param = url.split('state=')[1]
        url_retorno = (f"{conectores.REDIRECCION_URI}?code=CODIGO-123abc&state={estado_param}")
        with patch.object(conectores, '_http_json', return_value=(
                {'access_token': 'at-1', 'refresh_token': 'rt-1', 'expires_in': 3600,
                 'scope': conectores.ALCANCE}, 200)):
            resultado = conectores.completar_conexion(kori.DATA, url_retorno)
        self.assertTrue(resultado['conectado'])
        self.assertTrue(conectores.estado(kori.DATA)['conectado'])

    def test_canjear_estado_incorrecto_rechazado(self):
        conectores.guardar_cliente(kori.DATA, 'Abcdefgh12345678')
        conectores.iniciar_conexion(kori.DATA)
        with self.assertRaises(conectores.ErrorConector):
            conectores.completar_conexion(kori.DATA, conectores.REDIRECCION_URI + '?code=X123456&state=otro')

    def test_canjear_error_de_spotify(self):
        conectores.guardar_cliente(kori.DATA, 'Abcdefgh12345678')
        estado_param = conectores.iniciar_conexion(kori.DATA).split('state=')[1]
        url = conectores.REDIRECCION_URI + f'?error=access_denied&state={estado_param}'
        with self.assertRaises(conectores.ErrorConector):
            conectores.completar_conexion(kori.DATA, url)

    def test_token_sin_conexion_falla_cerrado(self):
        conectores.guardar_cliente(kori.DATA, 'Abcdefgh12345678')
        with self.assertRaises(conectores.ErrorConector):
            conectores._token_actual(kori.DATA)
        with self.assertRaises(conectores.ErrorConector):
            conectores.spotify_accion(kori.DATA, {'accion': 'actual'})

    def test_acciones_control_y_busqueda(self):
        conectores.guardar_cliente(kori.DATA, 'Abcdefgh12345678')
        conectores._clave_guardar(kori.DATA, 'refresh_token', 'rt')
        conectores._clave_guardar(kori.DATA, 'access_token', 'at')
        estructura = conectores._leer(kori.DATA)
        estructura['vence'] = conectores.time.time() + 3000
        conectores._guardar(kori.DATA, estructura)

        respuestas = []
        def falso_http(url, *, metodo='GET', token=None, cuerpo=None, formulario=None):
            respuestas.append((metodo, url, cuerpo))
            if '/me/player' == url[len(conectores.API):]:
                return ({'is_playing': True, 'progress_ms': 90_000,
                         'device': {'name': 'PC'},
                         'item': {'name': 'Canción', 'duration_ms': 200_000, 'uri': 'spotify:track:1',
                                  'artists': [{'name': 'Artista'}],
                                  'album': {'name': 'Disco'}}}, 200)
            if '/search' in url:
                return ({'tracks': {'items': [
                    {'name': 'Pista', 'uri': 'spotify:track:2',
                     'artists': [{'name': 'Alguien'}], 'album': {'name': 'Disco 2'}}]}}, 200)
            return ({}, 204)

        with patch.object(conectores, '_http_json', side_effect=falso_http):
            texto = conectores.spotify_accion(kori.DATA, {'accion': 'actual'})
            self.assertIn('Canción', texto)
            texto_buscar = conectores.spotify_accion(kori.DATA, {'accion': 'buscar', 'consulta': 'pista'})
            self.assertIn('spotify:track:2', texto_buscar)
            texto_pausa = conectores.spotify_accion(kori.DATA, {'accion': 'pausa'})
            self.assertIn('pausa', texto_pausa.lower())
            with self.assertRaises(conectores.ErrorConector):
                conectores.spotify_accion(kori.DATA, {'accion': 'encolar'})
            texto_cola = conectores.spotify_accion(kori.DATA, {'accion': 'encolar', 'uri': 'spotify:track:2'})
            self.assertIn('cola', texto_cola)
        # El control de reproducción usa PUT y la cola POST con el URI.
        self.assertEqual(respuestas[-1][0], 'POST')
        self.assertIn('uri=spotify%3Atrack%3A2', respuestas[-1][1])
        self.assertEqual(respuestas[-2][0], 'PUT')
        self.assertIn('/me/player/pause', respuestas[-2][1])

    def test_play_con_uri_invalido(self):
        conectores.guardar_cliente(kori.DATA, 'Abcdefgh12345678')
        conectores._clave_guardar(kori.DATA, 'refresh_token', 'rt')
        conectores._clave_guardar(kori.DATA, 'access_token', 'at')
        estructura = conectores._leer(kori.DATA)
        estructura['vence'] = conectores.time.time() + 3000
        conectores._guardar(kori.DATA, estructura)
        with self.assertRaises(conectores.ErrorConector):
            conectores.spotify_accion(kori.DATA, {'accion': 'play', 'uri': 'https://no-es-uri'})

    def test_accion_desconocida(self):
        with self.assertRaises(conectores.ErrorConector):
            conectores.spotify_accion(kori.DATA, {'accion': 'volumen'})

    def test_escuchar_respuesta_flujo_completo(self):
        """Navegador simulado: petición ajena (404), luego el callback, y canje automático."""
        import threading
        import time
        import urllib.error
        import urllib.request
        conectores.guardar_cliente(kori.DATA, 'Abcdefgh12345678')
        abiertas = []

        def navegador(url):
            abiertas.append(url)
            return True

        def navegador_simulado():
            for _ in range(120):
                pendiente = conectores._leer(kori.DATA).get('pendiente') or {}
                if pendiente.get('estado'):
                    break
                time.sleep(0.05)
            else:
                return
            time.sleep(0.3)   # deja que el listener llegue a accept()
            try:
                # Petición ajena bajo la ruta de retorno pero sin código: debe responderse 404
                # y no consumir la espera (un callback real siempre trae ?code=).
                urllib.request.urlopen('http://127.0.0.1:8788/callback/favicon.ico', timeout=3)
            except urllib.error.HTTPError:
                pass   # 404 esperado: no es la página de retorno
            except OSError:
                return
            url = f"{conectores.REDIRECCION_URI}?code=CODIGO123&state={pendiente['estado']}"
            for _ in range(3):
                try:
                    urllib.request.urlopen(url, timeout=3)
                    return
                except OSError:
                    time.sleep(0.2)

        with patch.object(conectores, '_http_json', return_value=(
                {'access_token': 'at', 'refresh_token': 'rt', 'expires_in': 3600,
                 'scope': conectores.ALCANCE}, 200)):
            hilo = threading.Thread(target=navegador_simulado, daemon=True)
            hilo.start()
            resultado = conectores.escuchar_respuesta(kori.DATA, segundos=10, abrir_navegador=navegador)
            hilo.join(timeout=5)
        self.assertTrue(resultado['conectado'])
        self.assertEqual(len(abiertas), 1)
        self.assertIn('accounts.spotify.com/authorize', abiertas[0])
        self.assertTrue(conectores.estado(kori.DATA)['conectado'])

    def test_escuchar_respuesta_tiempo_agotado(self):
        conectores.guardar_cliente(kori.DATA, 'Abcdefgh12345678')
        with self.assertRaises(conectores.ErrorConector):
            conectores.escuchar_respuesta(kori.DATA, segundos=1, abrir_navegador=lambda url: False)

    def test_escuchar_respuesta_puerto_ocupado(self):
        import os
        import socket as socket_mod
        bloqueo = socket_mod.socket()
        if os.name != 'nt':
            # Evita que TIME_WAIT de corridas anteriores impida armar el bloqueo;
            # en Windows el rebind sobre TIME_WAIT ya está permitido por omisión.
            bloqueo.setsockopt(socket_mod.SOL_SOCKET, socket_mod.SO_REUSEADDR, 1)
        bloqueo.bind(('127.0.0.1', conectores.REDIRECCION_PUERTO))
        bloqueo.listen(1)
        try:
            with self.assertRaises(conectores.ErrorConector) as contexto:
                conectores.escuchar_respuesta(kori.DATA, segundos=2, abrir_navegador=lambda url: False)
            self.assertIn('8788', str(contexto.exception))
        finally:
            bloqueo.close()

    def test_politica_aplica_lecturas_y_mutaciones(self):
        import politica_permisos
        catalogo = {'espacio_trabajo': None, 'spotify_control': None}
        self.assertFalse(politica_permisos.requiere_confirmacion('spotify_control', {'accion': 'actual'}, catalogo))
        self.assertTrue(politica_permisos.requiere_confirmacion('spotify_control', {'accion': 'pausa'}, catalogo))
        self.assertFalse(politica_permisos.requiere_confirmacion('espacio_trabajo', {'accion': 'listar'}, catalogo))
        self.assertTrue(politica_permisos.requiere_confirmacion('espacio_trabajo', {'accion': 'notas'}, catalogo))
        self.assertIn('spotify_control', politica_permisos.ACCIONES_SIN_INTERNET)


if __name__ == '__main__':
    unittest.main()
