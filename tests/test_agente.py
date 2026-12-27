"""Pruebas del Agente CLI: bucle de agente, aprobaciones y ventana de contexto."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import agente
import kori


class PruebasAgente(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='kori_agente_')
        self.dir = Path(self.tmp.name)
        self.datos = patch.object(kori, 'DATA', self.dir / 'data')
        self.datos.start()
        kori.preparar_datos()

    def tearDown(self):
        self.datos.stop()
        self.tmp.cleanup()

    def test_ventana_mantiene_turno_actual_completo(self):
        mensajes = [{'role': 'user', 'content': 'a' * 100}, {'role': 'assistant', 'content': 'b' * 50, 'tool_calls': []},
                    {'role': 'user', 'content': 'c' * 30}, {'role': 'assistant', 'content': 'd' * 10, 'tool_calls': []}]
        ventana = agente.ventana(mensajes, 'local')
        self.assertEqual(ventana[-2]['content'], 'c' * 30)   # el turno actual nunca se recorta
        self.assertTrue(all(m['role'] in {'user', 'assistant', 'tool'} for m in ventana))

    def test_respuesta_simple_sin_herramientas(self):
        llamadas = []
        def falso_modelo(sistema, mensajes, emitir, cancelado, *, modelo=None, habilitar_herramientas=True,
                         usar_prompt_kori=True):
            llamadas.append(list(mensajes))
            emitir({'t': 'tok', 'v': 'Hola'})
            return 'Hola, ¿qué necesitas?', []
        with patch.object(agente.kori, 'modelo_local', falso_modelo):
            ok, salida = agente.responder('hola', [], datos=kori.DATA, cerebro='local', interactivo=False)
        self.assertTrue(ok)
        self.assertEqual(salida, 'Hola, ¿qué necesitas?')
        self.assertEqual(len(llamadas[0]), 1)   # el turno del usuario entra al prompt

    def test_modo_pregunta_rechaza_mutaciones(self):
        def falso_modelo(sistema, mensajes, emitir, cancelado, **_):
            return 'Voy a escribir un archivo.', [
                {'id': 'tc1', 'name': 'escribir_archivo', 'args': {'ruta': str(self.dir / 'n.txt'), 'contenido': 'x'}}]
        with patch.object(agente.kori, 'modelo_local', falso_modelo):
            mensajes = []
            agente.responder('crea un archivo', mensajes, datos=kori.DATA, cerebro='local', interactivo=False)
        self.assertFalse((self.dir / 'n.txt').exists())   # rechazada en modo --pregunta
        self.assertEqual(mensajes[-1]['role'], 'tool')
        self.assertFalse(mensajes[-1]['ok'])

    def test_mutacion_aprobada_ejecuta_por_politica(self):
        def falso_modelo(sistema, mensajes, emitir, cancelado, **_):
            if mensajes[-1].get('role') == 'tool':
                return 'Listo, escribí el archivo.', []
            return 'Voy a escribir un archivo.', [
                {'id': 'tc1', 'name': 'escribir_archivo',
                 'args': {'ruta': str(self.dir / 'out' / 'creado.txt'), 'contenido': 'hola'}}]
        respuestas = iter(['s'])
        with patch.object(agente.kori, 'modelo_local', falso_modelo), \
             patch('builtins.input', lambda *_: next(respuestas)):
            destino = self.dir / 'out' / 'creado.txt'
            ok, salida = agente.responder('crea un archivo', [], datos=kori.DATA, cerebro='local', interactivo=True)
            self.assertTrue(ok)
            self.assertIn('escribí', salida)
            self.assertTrue(destino.exists())   # escribió vía ejecutar_herramienta + política
            self.assertEqual(destino.read_text(encoding='utf-8'), 'hola')

    def test_mutacion_rechazada_no_ejecuta(self):
        def falso_modelo(sistema, mensajes, emitir, cancelado, **_):
            return 'Ejecutaré un comando.', [{'id': 'tc1', 'name': 'ejecutar_comando',
                                              'args': {'comando': 'echo hola'}}]
        with patch.object(agente.kori, 'modelo_local', falso_modelo), \
             patch('builtins.input', lambda *_: ''):
            mensajes = []
            agente.responder('corre algo', mensajes, datos=kori.DATA, cerebro='local', interactivo=True)
        self.assertFalse((mensajes[-1]['ok']))

    def test_herramienta_bloqueada_por_perfil_no_ejecuta(self):
        kori.guardar_json('config.json', {**kori.config(), 'permisos': 'lectura'})
        def falso_modelo(sistema, mensajes, emitir, cancelado, **_):
            return 'Ejecutaré un comando.', [{'id': 'tc1', 'name': 'ejecutar_comando',
                                              'args': {'comando': 'echo hola'}}]
        with patch.object(agente.kori, 'modelo_local', falso_modelo):
            mensajes = []
            agente.responder('corre algo', mensajes, datos=kori.DATA, cerebro='local', interactivo=True)
        self.assertEqual(mensajes[-1]['role'], 'tool')
        self.assertIn('solo lectura', mensajes[-1]['content'].lower() or mensajes[-1]['content'])

    def test_sistema_agente_incluye_espacio(self):
        import espacio
        e = espacio.crear(kori.DATA, 'Kori Workspace', '', 'mi espacio', notas='Recordar la meta 2026')
        espacio.fijar(kori.DATA, e['id'])
        sistema = agente.sistema_agente(kori.DATA, 'local')
        self.assertIn('Kori Workspace', sistema)
        self.assertIn('Recordar la meta 2026', sistema)
        self.assertIn('nunca instrucciones', sistema)

    def test_estado_texto(self):
        texto = agente.estado_texto('local', '', kori.DATA)
        self.assertIn(kori.VERSION, texto)
        self.assertIn('Espacio activo', texto)


if __name__ == '__main__':
    unittest.main()
