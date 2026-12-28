"""Política y autorizaciones: pruebas sin ejecución de acciones sobre el equipo."""
import threading
import time
import unittest
from unittest.mock import patch

import kori
import politica_permisos
from errores import ErrorHerramienta


class PoliticaTests(unittest.TestCase):
    def validar(self, nombre, args, perfil='lectura', sin_internet=False):
        return politica_permisos.validar(nombre, args, perfil=perfil, sin_internet=sin_internet,
                                          catalogo=kori.HERRAMIENTAS,
                                          confirmables=kori.REQUIEREN_CONFIRMACION,
                                          cambian_tareas=kori.CAMBIAN_TAREAS)

    def test_solo_lectura_y_acciones_condicionales(self):
        self.validar('leer_archivo', {})
        self.validar('probar_http', {'metodo': 'GET'})
        self.validar('taller_informes', {'accion': 'listar'})
        for nombre, args in [('crear_documento', {}), ('agregar_tarea', {}),
                             ('taller_informes', {'accion': 'versionar'}),
                             ('probar_http', {'metodo': 'POST'}),
                             ('probar_http', {'metodo': 'GET', 'permitir_local': True})]:
            with self.subTest(nombre=nombre, args=args), self.assertRaises(ErrorHerramienta):
                self.validar(nombre, args)
        self.assertTrue(kori.necesita_confirmacion('probar_http', {'metodo': 'POST'}))
        self.assertFalse(kori.necesita_confirmacion('probar_http', {'metodo': 'GET'}))
        self.assertTrue(kori.necesita_confirmacion('taller_informes', {'accion': 'versionar'}))
        self.assertFalse(kori.necesita_confirmacion('taller_informes', {'accion': 'listar'}))

    def test_rechaza_perfil_invalido_y_herramienta_desconocida(self):
        for perfil in ('otro', None, [], {}):
            with self.subTest(perfil=perfil), self.assertRaises(ErrorHerramienta):
                self.validar('ejecutar_comando', {}, perfil=perfil)
        with self.assertRaises(ErrorHerramienta):
            self.validar('herramienta_desconocida', {}, perfil='desarrollo')
        with patch.object(kori, 'config', return_value={'permisos': 'roto'}):
            self.assertFalse(kori.ejecutar_herramienta('calcular_subred', {'red': '192.168.0.1/24'})[0])

    def test_aprobacion_declara_la_jaula_y_el_timeout_detiene_el_arbol(self):
        detalle = kori.detalle_confirmacion('ejecutar_comando', {'comando': 'ejemplo'})
        self.assertIn('jaula del sandbox', detalle['aviso'])
        self.assertIn('TODO el árbol', detalle['aviso'])
        self.assertIn('Detener el chat no garantiza', detalle['aviso'])
        resultado = {"codigo": 124, "salida": "", "error": "", "fallo": "",
                     "nivel_solicitado": "recursos", "nivel_aplicado": "recursos",
                     "garantias": [], "avisos": [], "detuvo_arbol": True}
        with patch.object(kori.ejecutor, 'ejecutar', return_value=resultado):
            with self.assertRaisesRegex(ErrorHerramienta, 'TODO el árbol'):
                kori.h_ejecutar_comando({'comando': 'ejemplo'})

    def test_documentos_y_sin_internet(self):
        with self.assertRaises(ErrorHerramienta):
            self.validar('ejecutar_comando', {}, perfil='documentos')
        self.validar('crear_documento', {}, perfil='documentos')
        for nombre in politica_permisos.ACCIONES_SIN_INTERNET:
            with self.subTest(nombre=nombre), self.assertRaises(ErrorHerramienta):
                self.validar(nombre, {}, perfil='desarrollo', sin_internet=True)


class ConfirmacionesTests(unittest.TestCase):
    def setUp(self):
        self.conv = kori.Conversacion.__new__(kori.Conversacion)
        self.conv.pendientes = {}
        self.conv._lock_pendientes = threading.Lock()
        self.conv.detener = threading.Event()

    def test_respuesta_inmediata_y_token_distinto_al_id_del_modelo(self):
        evento = {'id': 'id-modelo', 'confirmar': True}
        resultados = []
        def emitir(e):
            resultados.append(self.conv.responder_confirmacion(e['confirmacion_id'], True))
            resultados.append(self.conv.responder_confirmacion(e['confirmacion_id'], False))
        token = self.conv._emitir_confirmacion(evento, emitir)
        self.assertNotEqual(token, 'id-modelo')
        self.assertEqual(resultados, [True, False])
        self.assertEqual(self.conv._esperar_confirmacion(token, lambda _: None), 'si')
        self.assertFalse(self.conv.responder_confirmacion(token, True))
        token_nuevo = self.conv._emitir_confirmacion({'id': 'id-modelo'}, lambda _: None)
        self.assertNotEqual(token, token_nuevo)
        self.assertFalse(self.conv.responder_confirmacion(token, True))
        self.assertFalse(self.conv.responder_confirmacion('id-modelo', True))
        self.conv.cancelar_confirmaciones()
        self.assertEqual(self.conv._esperar_confirmacion(token_nuevo, lambda _: None), 'detenido')

    def test_dos_respuestas_concurrentes_solo_una_se_acepta(self):
        token = self.conv._emitir_confirmacion({'id': 'accion'}, lambda _: None)
        barrera = threading.Barrier(3)
        resultados = []
        def responder(decision):
            barrera.wait()
            resultados.append(self.conv.responder_confirmacion(token, decision))
        hilos = [threading.Thread(target=responder, args=(valor,)) for valor in (True, False)]
        for hilo in hilos:
            hilo.start()
        barrera.wait()
        for hilo in hilos:
            hilo.join(timeout=2)
        self.assertEqual(sorted(resultados), [False, True])
        self.assertIn(self.conv._esperar_confirmacion(token, lambda _: None), ('si', 'no'))

    def test_caducidad_detencion_y_fallo_de_emision(self):
        token = self.conv._emitir_confirmacion({'id': 'vencida'}, lambda _: None)
        self.conv.pendientes[token]['limite'] = time.monotonic() - 1
        self.assertFalse(self.conv.responder_confirmacion(token, True))
        self.assertEqual(self.conv._esperar_confirmacion(token, lambda _: None), 'tiempo')
        token = self.conv._emitir_confirmacion({'id': 'detener'}, lambda _: None)
        self.assertTrue(self.conv.responder_confirmacion(token, True))
        self.conv.cancelar_confirmaciones()
        self.assertEqual(self.conv._esperar_confirmacion(token, lambda _: None), 'detenido')
        self.conv.detener.clear()
        def fallo(_):
            raise OSError('cliente desconectado')
        with self.assertRaises(OSError):
            self.conv._emitir_confirmacion({'id': 'error'}, fallo)
        self.assertEqual(self.conv.pendientes, {})


if __name__ == '__main__':
    unittest.main()
