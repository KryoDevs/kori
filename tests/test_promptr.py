"""M3 paso 2: promptr arma el prompt del sistema por inyección de dependencias.

No levanta servidor ni disco de datos: todas las dependencias vivas son
parámetros. El wrapper kori.prompt_sistema() (cubierto por test_kori) es quien
las resuelve; aquí se comprueba el armado puro.
"""

import tempfile
import unittest
from pathlib import Path

import promptr


def _deps(**extra):
    base = dict(
        cfg={"usuario": "Kryo", "modo_tutor": False, "idioma_respuesta": "es", "detalle_respuesta": "normal"},
        exp={"modo": "combinado", "activas": []},
        fijo=None,
        flujo=None,
        perfil="",
        skills=[],
        proyectos_lista=[],
        tareas_lista=[],
        info_tecnica=lambda ruta: {"stack": [], "rama": "", "archivos_raiz": [], "scripts": []},
        leer_reglas=lambda ruta: ("KORI.md", ""),
        archivo_notas=lambda f: Path("/no/existe/notas.md"),
        texto_tarea=lambda t: t.get("texto", ""),
        ruta_memoria=None,
        es_windows=False,
    )
    base.update(extra)
    return base


class TestPromptr(unittest.TestCase):
    def test_prompt_base_modo_combinado(self):
        ps = promptr.prompt_sistema(**_deps())
        self.assertIn("Eres Kori, el asistente personal e ingeniero de cabecera de Kryo", ps)
        self.assertIn("Modo experto activo: COMBINADO MULTIDISCIPLINARIO", ps)
        self.assertIn("Sistema del PC:", ps)
        self.assertIn("Proyectos de Kryo:", ps)
        self.assertIn("Responde en español", ps, "el idioma por defecto sale de configuracion")

    def test_sistema_windows_y_preferencias(self):
        ps = promptr.prompt_sistema(**_deps(es_windows=True,
                                            cfg={"usuario": "Kryo", "modo_tutor": False,
                                                 "idioma_respuesta": "en", "detalle_respuesta": "breve"}))
        self.assertIn("PowerShell 5.1", ps)
        self.assertIn("Responde en inglés", ps)
        self.assertIn("Prefiere respuestas breves", ps)

    def test_modo_seleccion_lista_directrices(self):
        exp = {"modo": "seleccion", "activas": [{"nombre": "Redes", "directriz": "cuida el plano de datos"}]}
        ps = promptr.prompt_sistema(**_deps(exp=exp))
        self.assertIn("Modo experto seleccionado por Kryo: Redes", ps)
        self.assertIn("- Redes: cuida el plano de datos", ps)

    def test_flujo_seguro_fase_plan(self):
        ps = promptr.prompt_sistema(**_deps(flujo={"fase": "plan", "proyecto": "Demo", "objetivo": "migrar"}))
        self.assertIn("Flujo seguro activo [plan] para Demo: migrar", ps)
        self.assertIn("espera la aprobación explícita", ps)

    def test_proyecto_en_foco_con_stack_reglas_y_notas(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "app.py").write_text("x = 1\n", encoding="utf-8")
            (Path(tmp) / "notas.md").write_text("usar ruff\n", encoding="utf-8")
            deps = _deps(
                fijo={"id": "p1", "nombre": "Demo", "ruta": tmp},
                proyectos_lista=[{"id": "p1", "nombre": "Demo", "ruta": tmp, "descripcion": "prueba"}],
                info_tecnica=lambda ruta: {"stack": ["Python"], "rama": "main",
                                           "archivos_raiz": ["app.py"], "scripts": []},
                leer_reglas=lambda ruta: ("KORI.md", "cada cambio pasa por tests"),
                archivo_notas=lambda f: Path(tmp) / "notas.md",
            )
            ps = promptr.prompt_sistema(**deps)
        self.assertIn("Demo [PROYECTO EN FOCO ACTUAL]", ps)
        self.assertIn("stack: Python", ps)
        self.assertIn("git: main", ps)
        self.assertIn("Convenciones tecnicas de este proyecto (KORI.md", ps)
        self.assertIn("cada cambio pasa por tests", ps)
        self.assertIn("Memoria editable del proyecto en foco", ps)
        self.assertIn("usar ruff", ps)

    def test_tutor_tareas_y_memoria_permanente(self):
        with tempfile.TemporaryDirectory() as tmp:
            memoria = Path(tmp) / "memoria.md"
            memoria.write_text("Kryo prefiere ejemplos cortos\n", encoding="utf-8")
            ps = promptr.prompt_sistema(**_deps(
                cfg={"usuario": "Kryo", "modo_tutor": True, "idioma_respuesta": "es", "detalle_respuesta": "normal"},
                tareas_lista=[{"texto": "comprar cable", "hecha": False},
                              {"texto": "ya hecha", "hecha": True}],
                texto_tarea=lambda t: t["texto"],
                ruta_memoria=memoria))
        self.assertIn("Modo Tutor activo", ps)
        self.assertIn("Tareas pendientes (1):", ps, "las tareas hechas no se listan")
        self.assertIn("- comprar cable", ps)
        self.assertIn("Kryo prefiere ejemplos cortos", ps)


if __name__ == "__main__":
    unittest.main()
