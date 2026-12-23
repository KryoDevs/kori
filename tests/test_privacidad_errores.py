"""Errores simulados: no enviar ni copiar la clave reflejada por un proveedor."""
import io
import json
import tempfile
import threading
import unittest
import urllib.error
from unittest.mock import MagicMock, patch

import adaptadores_ia
import diagnostico_ia
import kori
import privacidad_errores


class PrivacidadErroresTests(unittest.TestCase):
    clave = 'clávé-secreta-123'

    def error_http(self, req, timeout):
        cuerpo = json.dumps({'error': {'message': 'Rechazada: ' + self.clave}}).encode()
        raise urllib.error.HTTPError(req.full_url, 403, 'Forbidden', {}, io.BytesIO(cuerpo))

    def test_json_unicode_y_truncamiento(self):
        cuerpo = json.dumps({'error': {'message': self.clave + ' ' + 'x' * 2000}})
        resultado = privacidad_errores.mensaje_proveedor(cuerpo, self.clave)
        self.assertNotIn(self.clave, resultado)
        self.assertIn('[clave oculta]', resultado)
        self.assertLessEqual(len(resultado), 1000)

    def test_error_http_y_stream_compatible(self):
        evento = {'error': {'message': 'Rechazada: ' + self.clave}}
        def stream(req, timeout):
            return io.BytesIO(('data: ' + json.dumps(evento) + '\n\n').encode())
        for abrir in (self.error_http, stream):
            with self.subTest(abrir=abrir), self.assertRaises(adaptadores_ia.ErrorProveedor) as error:
                adaptadores_ia.chat_completions(base_url='https://example.com/v1', clave=self.clave,
                    modelo='modelo', mensajes=[], herramientas=[], emitir=lambda _: None,
                    cancelado=lambda: False, abrir=abrir)
            self.assertNotIn(self.clave, str(error.exception))
            self.assertIn('[clave oculta]', str(error.exception))

    def test_diagnostico_http_y_conexion(self):
        def conexion(req, timeout):
            raise urllib.error.URLError('rechazo: ' + self.clave)
        for abrir in (self.error_http, conexion):
            resultado = diagnostico_ia.probar_compatible(base_url='https://example.com/v1',
                modelo='modelo', clave=self.clave, sin_internet=False, abrir=abrir)
            self.assertNotIn(self.clave, resultado['detalle'])
            self.assertIn('[clave oculta]', resultado['detalle'])

    def test_anthropic_http_y_stream(self):
        evento = {'type': 'error', 'error': {'message': 'Rechazada: ' + self.clave}}
        def stream(req, timeout):
            return io.BytesIO(('data: ' + json.dumps(evento) + '\n\n').encode())
        cfg = {'sin_internet': False, 'nube': {'modelo': 'modelo', 'buscar_web': False}}
        with patch.object(kori, 'config', return_value=cfg), patch.object(kori, 'api_key_nube', return_value=self.clave):
            for abrir in (self.error_http, stream):
                with self.subTest(abrir=abrir), patch.object(kori.SIN_PROXY, 'open', side_effect=abrir):
                    with self.assertRaises(kori.ErrorModelo) as error:
                        kori.modelo_nube('', [], lambda _: None, lambda: False, habilitar_herramientas=False)
                    self.assertNotIn(self.clave, str(error.exception))
                    self.assertIn('[clave oculta]', str(error.exception))


class PrivacidadErroresInesperadosTests(unittest.TestCase):
    def test_error_al_borrar_modelo_no_refleja_detalles_de_ollama(self):
        secreto = 'dato-privado-de-prueba-908172'
        fallos = [RuntimeError(secreto), urllib.error.URLError(secreto),
                  urllib.error.HTTPError('https://example.invalid', 403, secreto, {},
                                         io.BytesIO(json.dumps({'error': secreto}).encode()))]
        for fallo in fallos:
            manejador = MagicMock()
            manejador._acceso_remoto.return_value = True
            manejador._autorizado.return_value = True
            manejador.headers = {}
            manejador.path = '/api/modelos/borrar'
            manejador._cuerpo.return_value = {'nombre': 'modelo-viejo'}
            with self.subTest(tipo=type(fallo).__name__), \
                    patch.object(kori, 'config', return_value={'local': {'modelo': 'modelo-actual'}}), \
                    patch.object(kori, 'descargar_modelo_local'), \
                    patch.object(kori, '_ollama', side_effect=fallo):
                kori.Manejador.do_POST(manejador)
            codigo, cuerpo = manejador._json.call_args.args
            self.assertEqual(codigo, 400)
            self.assertNotIn(secreto, json.dumps(cuerpo))
            self.assertIn('Ollama', cuerpo['error'])

    def test_error_herramienta_no_pasa_secretos_al_modelo(self):
        secreto = 'dato-privado-de-prueba-908172'
        def fallar(_):
            raise RuntimeError(secreto)
        herramienta = (fallar, {'esquema': {'type': 'object'}})
        with patch.dict(kori.HERRAMIENTAS, {'prueba_interna': herramienta}), \
                patch.object(kori, 'validar_permisos'), patch.object(kori, 'validar_flujo_herramienta'):
            ok, mensaje = kori.ejecutar_herramienta('prueba_interna', {})
        self.assertFalse(ok)
        self.assertNotIn(secreto, mensaje)
        self.assertIn('RuntimeError', mensaje)

    def test_error_inesperado_del_modelo_no_se_emite_ni_se_guarda(self):
        secreto = 'dato-privado-de-prueba-908172'
        conv = kori.Conversacion.__new__(kori.Conversacion)
        conv.detener = threading.Event()
        conv.mensajes = []
        conv.guardar = lambda: None
        eventos = []
        with patch.object(kori, 'elegir_skills', return_value=[]), \
                patch.object(kori, 'presupuesto_chars', return_value=10000), \
                patch.object(kori, 'pedido_de_recordar', return_value=None), \
                patch.object(kori, 'prompt_sistema', return_value='sistema'), \
                patch.object(kori, 'config', return_value={'local': {'modelo': 'prueba'}}), \
                patch.object(kori, 'auditar'), \
                patch.object(kori, '_info_transparencia', return_value={'fuentes': []}), \
                patch.object(conv, '_ventana', return_value=[]), \
                patch.object(kori, 'modelo_local', side_effect=RuntimeError(secreto)):
            conv.conversar('hola', 'local', eventos.append)
        self.assertTrue(any(ev.get('t') == 'error' for ev in eventos))
        self.assertNotIn(secreto, json.dumps(eventos))
        self.assertNotIn(secreto, json.dumps(conv.mensajes))


    def test_error_inesperado_claude_no_se_emite(self):
        secreto = 'dato-privado-de-prueba-908172'
        conv = kori.Conversacion.__new__(kori.Conversacion)
        conv.detener = threading.Event()
        conv.mensajes = []
        conv.guardar = lambda: None
        eventos = []
        with tempfile.TemporaryDirectory() as proyecto, \
                patch.object(kori, 'proyecto_fijado', return_value={'ruta': proyecto}), \
                patch.object(kori.claude_code, 'formar_prompt', side_effect=RuntimeError(secreto)), \
                patch.object(kori, 'auditar'), \
                patch.object(kori, '_info_transparencia', return_value={'fuentes': []}):
            conv.conversar('hola', 'claude_code', eventos.append)
        self.assertTrue(any(ev.get('t') == 'error' for ev in eventos))
        self.assertNotIn(secreto, json.dumps(eventos))
        self.assertNotIn(secreto, json.dumps(conv.mensajes))

    def test_error_inesperado_cowork_no_persiste_en_sesion_ni_eventos(self):
        secreto = 'dato-privado-de-prueba-908172'
        sesion = kori.cowork.nueva_sesion('Objetivo de prueba', kori.cowork.agentes_por_defecto()[:2])
        eventos = []
        kori._COWORK_CANCELAR.clear()
        with patch.object(kori, 'modelo_local', side_effect=RuntimeError(secreto)), \
                patch.object(kori, 'auditar'), patch.object(kori, '_persistir_sesion_cowork'):
            kori._ejecutar_cowork(sesion, eventos.append)
        self.assertEqual(sesion['estado'], 'error')
        self.assertNotIn(secreto, json.dumps(sesion))
        self.assertNotIn(secreto, json.dumps(eventos))
        self.assertIn('RuntimeError', sesion['error'])


if __name__ == '__main__':
    unittest.main()
