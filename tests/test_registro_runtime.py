"""M3 paso 3: registro_runtime concentra el runtime de herramientas.

La lógica (validación de argumentos, decisión de confirmación, ejecución con
telemetría y auditoría) vive aquí sin importar a kori; kori solo resuelve las
dependencias vivas. Estas pruebas ejercitan los caminos sin levantar servidor.
"""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import bitacora
import registro_runtime
from errores import ErrorHerramienta


def _registro_ok():
    return {"eco": (lambda args: args.get("texto"), {"esquema": {"type": "object",
            "properties": {"texto": {"type": "string", "minLength": 1}}, "required": ["texto"]}})}


def _salud():
    return {"herramientas": 0, "errores_herramientas": 0}


def _guardas(ok=True):
    return (lambda nombre, args: None), (lambda nombre, args: None) if ok else (
        lambda nombre, args: (_ for _ in ()).throw(ErrorHerramienta("perfil sin permiso")))


class TestValidarArgumentos(unittest.TestCase):
    def test_tipos_requeridos_y_enum(self):
        esquema = {"type": "object", "properties": {"modo": {"type": "string", "enum": ["a", "b"]}},
                   "required": ["modo"]}
        registro_runtime.validar_argumentos({"modo": "a"}, esquema)
        with self.assertRaises(ErrorHerramienta):
            registro_runtime.validar_argumentos({"otro": 1}, esquema)  # falta requerido
        with self.assertRaises(ErrorHerramienta):
            registro_runtime.validar_argumentos({"modo": "z"}, esquema)  # fuera de enum
        with self.assertRaises(ErrorHerramienta):
            registro_runtime.validar_argumentos({"modo": 3}, esquema)  # tipo equivocado

    def test_boolean_no_pasa_por_integer(self):
        with self.assertRaises(ErrorHerramienta):
            registro_runtime.validar_argumentos(True, {"type": "integer"})

    def test_limites_de_texto_y_lista(self):
        with self.assertRaises(ErrorHerramienta):
            registro_runtime.validar_argumentos("", {"type": "string", "minLength": 1})
        with self.assertRaises(ErrorHerramienta):
            registro_runtime.validar_argumentos("x" * 101, {"type": "string", "maxLength": 100})
        with self.assertRaises(ErrorHerramienta):
            registro_runtime.validar_argumentos(list(range(1001)), {"type": "array"})


class TestEjecutarHerramienta(unittest.TestCase):
    def test_camino_feliz_y_telemetria(self):
        flujo, permisos = _guardas()
        salud = _salud()
        ok, salida = registro_runtime.ejecutar_herramienta(_registro_ok(), salud, "eco",
                                                           {"texto": "hola"}, validar_flujo=flujo,
                                                           validar_permisos=permisos)
        self.assertTrue(ok)
        self.assertEqual(salida, "hola")
        self.assertEqual(salud, {"herramientas": 1, "errores_herramientas": 0})

    def test_inexistente_y_args_no_dict_sin_contar_salud(self):
        flujo, permisos = _guardas()
        salud = _salud()
        ok, salida = registro_runtime.ejecutar_herramienta(_registro_ok(), salud, "fantasma", {},
                                                           validar_flujo=flujo, validar_permisos=permisos)
        self.assertFalse(ok)
        self.assertIn("no existe", salida)
        ok, salida = registro_runtime.ejecutar_herramienta(_registro_ok(), salud, "eco", "texto",
                                                           validar_flujo=flujo, validar_permisos=permisos)
        self.assertFalse(ok)
        self.assertIn("objeto JSON", salida)
        self.assertEqual(salud["herramientas"], 0, "rechazos previos al intento no incrementan telemetría")

    def test_error_de_herramienta_y_error_inesperado(self):
        registro = {"mala": (lambda args: (_ for _ in ()).throw(ErrorHerramienta("ruta fuera del proyecto")),
                            {"esquema": {}}),
                    "rota": (lambda args: 1 / 0, {"esquema": {}})}
        flujo, permisos = _guardas()
        salud = _salud()
        ok, salida = registro_runtime.ejecutar_herramienta(registro, salud, "mala", {},
                                                           validar_flujo=flujo, validar_permisos=permisos)
        self.assertFalse(ok)
        self.assertEqual(salida, "Error: ruta fuera del proyecto")
        ok, salida = registro_runtime.ejecutar_herramienta(registro, salud, "rota", {},
                                                           validar_flujo=flujo, validar_permisos=permisos)
        self.assertFalse(ok)
        self.assertIn("Error inesperado en rota (ZeroDivisionError)", salida)
        self.assertIn("No se muestran detalles", salida)
        self.assertEqual(salud["errores_herramientas"], 2)

    def test_guardas_lanzan_error_herramienta(self):
        flujo, permisos = _guardas(ok=False)
        salud = _salud()
        ok, salida = registro_runtime.ejecutar_herramienta(_registro_ok(), salud, "eco",
                                                           {"texto": "x"}, validar_flujo=flujo,
                                                           validar_permisos=permisos)
        self.assertFalse(ok)
        self.assertEqual(salida, "Error: perfil sin permiso")


class TestConfirmacionYAuditoria(unittest.TestCase):
    def test_necesita_confirmacion_delega_en_la_politica(self):
        tabla = {"ejecutar_comando": True}
        self.assertTrue(registro_runtime.necesita_confirmacion("ejecutar_comando", {"comando": "dir"}, tabla))
        self.assertFalse(registro_runtime.necesita_confirmacion("lectura_segura", {}, tabla))

    def test_auditar_registra_y_convierte_fallo_de_disco(self):
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / "bitacora.jsonl"
            evento = registro_runtime.auditar(ruta, "prueba_runtime", {"nota": "ok"})
            self.assertEqual(evento["accion"], "prueba_runtime")
            self.assertTrue(bitacora.verificar(ruta)["valida"])
            with patch.object(bitacora, "registrar", side_effect=OSError("disco lleno")):
                with self.assertRaises(ErrorHerramienta) as ctx:
                    registro_runtime.auditar(ruta, "prueba_runtime", {})
        self.assertIn("bitácora local no está disponible", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
