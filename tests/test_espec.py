"""M1: una sola fuente de verdad por herramienta (ESPEC del módulo de dominio).

Catálogo, política de permisos y etiquetas de la interfaz deben derivarse de la
especificación; ninguna copia paralela puede divergir.
"""
import threading
import json
import os
import tempfile
import unittest
import urllib.request
from http.server import ThreadingHTTPServer

os.environ.setdefault("KORI_DATA", tempfile.mkdtemp(prefix="kori_espec_data_"))

import catalogo_herramientas
import conectores
import espacio
import kori
import politica_permisos
import taller

TRES = (("espacio_trabajo", espacio), ("spotify_control", conectores), ("taller_informes", taller))


class PruebasEspecificacion(unittest.TestCase):
    def test_catalogo_deriva_de_espec(self):
        for nombre, modulo in TRES:
            meta = kori.HERRAMIENTAS[nombre][1]
            esperado = catalogo_herramientas._de_espec(modulo.ESPEC)
            self.assertEqual(meta["descripcion"], esperado["descripcion"], nombre)
            self.assertEqual(meta["esquema"], esperado["esquema"], nombre)
            self.assertEqual(meta["lecturas"], esperado["lecturas"], nombre)
            self.assertEqual(meta["titulos"], esperado["titulos"], nombre)
            self.assertEqual(meta["verbos"], esperado["verbos"], nombre)

    def test_las_lecturas_pertenecen_al_enum_o_estan_justificadas(self):
        """Divergencia conocida histórica: 'descargar' está en lecturas del taller
        pero no en el enum (el esquema la rechaza antes); se conserva el comportamiento."""
        for nombre, modulo in TRES:
            enum = set(modulo.ESPEC["esquema"]["properties"]["accion"]["enum"])
            fuera = modulo.ESPEC["lecturas"] - enum
            permitido = {("taller_informes", "descargar")}
            for accion in fuera:
                self.assertIn((nombre, accion), permitido, f"{nombre}:{accion}")

    def test_politica_lecturas_y_mutaciones_desde_espec(self):
        confirmables = set(kori.REQUIEREN_CONFIRMACION)
        self.assertFalse(politica_permisos.requiere_confirmacion("espacio_trabajo", {"accion": "listar"}, confirmables))
        self.assertTrue(politica_permisos.requiere_confirmacion("espacio_trabajo", {"accion": "notas"}, confirmables))
        self.assertFalse(politica_permisos.requiere_confirmacion("spotify_control", {"accion": "estado"}, confirmables))
        self.assertTrue(politica_permisos.requiere_confirmacion("spotify_control", {"accion": "play"}, confirmables))
        self.assertFalse(politica_permisos.requiere_confirmacion("taller_informes", {"accion": "listar"}, confirmables))
        self.assertTrue(politica_permisos.requiere_confirmacion("taller_informes", {"accion": "versionar"}, confirmables))

    def test_validar_responde_a_espec(self):
        argumentos_comunes = dict(catalogo=kori.HERRAMIENTAS, confirmables=kori.REQUIEREN_CONFIRMACION,
                                  cambian_tareas=kori.CAMBIAN_TAREAS)
        politica_permisos.validar("espacio_trabajo", {"accion": "listar"}, perfil="lectura",
                                  sin_internet=False, **argumentos_comunes)
        with self.assertRaises(kori.ErrorHerramienta):
            politica_permisos.validar("espacio_trabajo", {"accion": "notas"}, perfil="lectura",
                                      sin_internet=False, **argumentos_comunes)
        # Spotify entero está apagado en modo Sin internet (sin_internet en ESPEC):
        with self.assertRaises(kori.ErrorHerramienta):
            politica_permisos.validar("spotify_control", {"accion": "estado"}, perfil="desarrollo",
                                      sin_internet=True, **argumentos_comunes)
        politica_permisos.validar("espacio_trabajo", {"accion": "listar"}, perfil="desarrollo",
                                  sin_internet=True, **argumentos_comunes)

    def test_sin_internet_deriva_de_espec(self):
        self.assertIn("spotify_control", politica_permisos.ACCIONES_SIN_INTERNET)
        self.assertNotIn("espacio_trabajo", politica_permisos.ACCIONES_SIN_INTERNET)
        self.assertNotIn("taller_informes", politica_permisos.ACCIONES_SIN_INTERNET)
        # El conjunto público no cambió respecto al histórico:
        self.assertEqual(politica_permisos.ACCIONES_SIN_INTERNET,
                         {'probar_http', 'ejecutar_comando', 'abrir', 'probar_conexion', 'diagnosticar_red',
                          'estado_git', 'spotify_control'})

    def test_total_de_herramientas_sin_cambios(self):
        self.assertGreaterEqual(len(kori.HERRAMIENTAS), 41)
        for nombre, _ in TRES:
            self.assertIn(nombre, kori.HERRAMIENTAS)


class PruebasEtiquetasEnEstado(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        kori.preparar_datos()
        kori.CONV = kori.Conversacion()

    def test_estado_expone_etiquetas_de_herramientas_con_espec(self):
        srv = ThreadingHTTPServer(("127.0.0.1", 0), kori.Manejador)
        hilo = threading.Thread(target=srv.serve_forever, daemon=True)
        hilo.start()
        try:
            req = urllib.request.Request(f"http://127.0.0.1:{srv.server_address[1]}/api/estado",
                                         headers={"X-Kori-Token": kori.TOKEN})
            with urllib.request.urlopen(req, timeout=5) as resp:
                datos = json.loads(resp.read().decode("utf-8"))
        finally:
            srv.server_close()
        etiquetas = datos.get("etiquetas_herramientas") or {}
        self.assertIn("espacio_trabajo", etiquetas)
        self.assertEqual(etiquetas["espacio_trabajo"]["titulos"]["notas"],
                         espacio.ESPEC["titulos"]["notas"])
        self.assertEqual(etiquetas["spotify_control"]["verbos"]["play"], "Reproducir")
        self.assertNotIn("ejecutar_comando", etiquetas)  # sin ESPEC → sin etiquetas dinámicas


if __name__ == "__main__":
    unittest.main()
