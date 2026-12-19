import json
import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import herramientas_codigo as codigo


class TestHerramientasCodigo(unittest.TestCase):
    def test_detecta_lenguajes_por_manifiestos_y_ignora_carpetas_generadas(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            (raiz / "go.mod").write_text("module ejemplo\n", encoding="utf-8")
            (raiz / "package.json").write_text("{}", encoding="utf-8")
            (raiz / "src").mkdir()
            (raiz / "src" / "lib.rs").write_text("fn main() {}\n", encoding="utf-8")
            (raiz / "node_modules").mkdir()
            (raiz / "node_modules" / "third-party.js").write_text("bad syntax = ;", encoding="utf-8")
            (raiz / ".generated").mkdir()
            (raiz / ".generated" / "bundle.ts").write_text("bad syntax = ;", encoding="utf-8")

            detectados = codigo.detectar_lenguajes(raiz)

        self.assertIn("Go", detectados)
        self.assertIn("JavaScript/TypeScript", detectados)
        self.assertIn("Rust", detectados)
        self.assertNotIn("JavaScript", detectados)
        self.assertNotIn("TypeScript", detectados)

    def test_detecta_manifiestos_subdirectorio_y_omite_enlaces_simbolicos(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            aplicacion = raiz / "frontend"
            aplicacion.mkdir()
            (aplicacion / "package.json").write_text('{"scripts": {}}', encoding="utf-8")
            (aplicacion / "main.ts").write_text("export const listo = true;\n", encoding="utf-8")
            (raiz / "destino.txt").write_text("no es codigo fuente", encoding="utf-8")
            try:
                (raiz / "enlace.rs").symlink_to(raiz / "destino.txt")
            except (OSError, NotImplementedError):
                self.skipTest("El entorno no permite crear enlaces simbólicos")

            detectados = codigo.detectar_lenguajes(raiz)

        self.assertIn("JavaScript/TypeScript", detectados)
        self.assertIn("TypeScript", detectados)
        self.assertNotIn("Rust", detectados)

    def test_codigo_sin_parser_se_identifica_sin_confundir_formatos(self):
        self.assertEqual(codigo.codigo_sin_validador("Main.cs"), "C#")
        self.assertEqual(codigo.codigo_sin_validador("config.jsonc"), "")
        self.assertEqual(codigo.codigo_sin_validador("app.js"), "")

    def test_valida_python_json_y_respeta_jsonc(self):
        python_ok = codigo.validar_sintaxis("ejemplo.py", "def sumar(a, b):\n    return a + b\n")
        python_mal = codigo.validar_sintaxis("ejemplo.py", "def sumar(:\n    pass\n")
        json_ok = codigo.validar_sintaxis("config.json", '{"ok": true}')
        json_mal = codigo.validar_sintaxis("config.json", '{"ok": }')
        tsconfig = codigo.validar_sintaxis(
            "tsconfig.json", '{\n  // comentario válido en JSONC\n  "compilerOptions": {},\n}'
        )

        self.assertEqual(python_ok["estado"], "ok")
        self.assertEqual(python_mal["estado"], "error_sintaxis")
        self.assertIn("línea 1", python_mal["detalle"])
        self.assertEqual(json_ok["estado"], "ok")
        self.assertEqual(json_mal["estado"], "error_sintaxis")
        self.assertEqual(tsconfig["estado"], "omitido")

    @unittest.skipUnless(shutil.which("node"), "Node.js no instalado")
    def test_javascript_se_parsea_sin_ejecutar_el_codigo(self):
        correcto = codigo.validar_sintaxis("app.js", "process.exit(47);\n")
        incorrecto = codigo.validar_sintaxis("app.js", "const valor = ;\n")
        self.assertEqual(correcto["estado"], "ok")
        self.assertEqual(incorrecto["estado"], "error_sintaxis")
        self.assertIn("SyntaxError", incorrecto["detalle"])

    def test_js_esmodule_toma_el_tipo_del_manifest_raiz(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            (raiz / "package.json").write_text('{"type":"module"}', encoding="utf-8")
            archivo = raiz / "src" / "app.js"
            contenido = "import { readFile } from 'node:fs/promises';\nexport const listo = true;\n"
            if not shutil.which("node"):
                self.skipTest("Node.js no instalado")
            resultado = codigo.validar_sintaxis(archivo, contenido, raiz=raiz)
        self.assertEqual(resultado["estado"], "ok", resultado)

    def test_go_sin_toolchain_se_reporta_no_validado(self):
        with patch.object(codigo.shutil, "which", return_value=None):
            resultado = codigo.validar_sintaxis("main.go", "package main\nfunc main() {}\n")
        self.assertEqual(resultado["estado"], "sin_herramienta")
        self.assertIn("gofmt", resultado["detalle"])

    def test_gofmt_se_invoca_sin_shell_y_sin_escribir_en_el_proyecto(self):
        proc = SimpleNamespace(returncode=0, stdout=b"", stderr=b"")
        with patch.object(
            codigo.shutil, "which", side_effect=lambda nombre: "/usr/bin/gofmt" if nombre == "gofmt" else None
        ):
            with patch.object(codigo.subprocess, "run", return_value=proc) as ejecutar:
                resultado = codigo.validar_sintaxis("main.go", "package main\nfunc main() {}\n")
        self.assertEqual(resultado["estado"], "ok")
        args, kwargs = ejecutar.call_args
        self.assertEqual(Path(args[0][0]).name, "gofmt")
        self.assertIn("-d", args[0])
        self.assertFalse(kwargs["shell"])
        self.assertNotIn("NODE_OPTIONS", kwargs["env"])
        self.assertIn("kori-check-", kwargs["cwd"])

    def test_typescript_separa_sintaxis_de_errores_de_tipos(self):
        error_sintaxis = SimpleNamespace(
            returncode=2,
            stdout=b"codigo.ts(1, 8): error TS1005: ';' expected.\n",
            stderr=b"",
        )
        error_dependencia = SimpleNamespace(
            returncode=2,
            stdout=b"codigo.ts(1, 1): error TS2307: Cannot find module 'x'.\n",
            stderr=b"",
        )
        with patch.object(
            codigo.shutil, "which", side_effect=lambda nombre: "/usr/bin/tsc" if nombre == "tsc" else None
        ):
            with patch.object(codigo.subprocess, "run", return_value=error_sintaxis):
                mal = codigo.validar_sintaxis("ejemplo.ts", "const x: number = ;")
            with patch.object(codigo.subprocess, "run", return_value=error_dependencia):
                parseado = codigo.validar_sintaxis("ejemplo.ts", "import x from 'x';")
        self.assertEqual(mal["estado"], "error_sintaxis")
        self.assertEqual(parseado["estado"], "ok")
        self.assertIn("no se evaluaron dependencias", parseado["detalle"])

    def test_sugiere_solo_scripts_configurados_y_no_los_ejecuta(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            manifest = {
                "packageManager": "npm@10.0.0",
                "scripts": {"test": "vitest run", "lint": "eslint .", "dev": "vite"},
                "devDependencies": {"typescript": "5.7.0"},
            }
            (raiz / "package.json").write_text(json.dumps(manifest), encoding="utf-8")
            (raiz / "tsconfig.json").write_text("{}", encoding="utf-8")
            with patch.object(
                codigo.shutil,
                "which",
                side_effect=lambda nombre: f"/usr/bin/{nombre}" if nombre in {"npm", "tsc"} else None,
            ):
                comandos = codigo.comandos_recomendados(raiz, ["JavaScript/TypeScript"])
            self.assertEqual(comandos, ["npm run test", "npm run lint", "tsc --noEmit"])
            self.assertNotIn("npm run dev", comandos)
            (raiz / "tsconfig.json").unlink()
            with patch.object(
                codigo.shutil,
                "which",
                side_effect=lambda nombre: f"/usr/bin/{nombre}" if nombre in {"npm", "tsc"} else None,
            ):
                sin_tsconfig = codigo.comandos_recomendados(raiz, ["JavaScript/TypeScript"])
            self.assertEqual(sin_tsconfig, ["npm run test", "npm run lint"])

    def test_gestor_javascript_respeta_package_manager_y_lockfile(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            package = raiz / "package.json"
            package.write_text(
                json.dumps({"packageManager": "yarn@4.1.0", "scripts": {"test": "vitest run"}}),
                encoding="utf-8",
            )
            (raiz / "pnpm-lock.yaml").write_text("lockfileVersion: '9.0'\n", encoding="utf-8")
            with patch.object(
                codigo.shutil,
                "which",
                side_effect=lambda nombre: f"/usr/bin/{nombre}" if nombre in {"npm", "pnpm", "yarn"} else None,
            ):
                declarado = codigo.comandos_recomendados(raiz, ["JavaScript/TypeScript"])
            self.assertEqual(declarado, ["yarn run test"])

            package.write_text(json.dumps({"scripts": {"test": "vitest run"}}), encoding="utf-8")
            with patch.object(
                codigo.shutil, "which", side_effect=lambda nombre: "/usr/bin/npm" if nombre == "npm" else None
            ):
                sin_pnpm = codigo.comandos_recomendados(raiz, ["JavaScript/TypeScript"])
            self.assertEqual(sin_pnpm, [], "no debe sugerir npm si el lockfile declara pnpm")

            with patch.object(
                codigo.shutil,
                "which",
                side_effect=lambda nombre: f"/usr/bin/{nombre}" if nombre in {"npm", "pnpm"} else None,
            ):
                por_lockfile = codigo.comandos_recomendados(raiz, ["JavaScript/TypeScript"])
            self.assertEqual(por_lockfile, ["pnpm run test"])

    def test_sugiere_validaciones_de_kotlin_dotnet_cmake_swift_y_dart(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            (raiz / "build.gradle.kts").touch()
            (raiz / "gradlew").touch()
            with (
                patch.object(codigo, "os", SimpleNamespace(name="posix")),
                patch.object(codigo.shutil, "which", return_value=None),
            ):
                unix = codigo.comandos_recomendados(raiz, ["Kotlin"])
            self.assertEqual(unix, ["./gradlew test"])

            (raiz / "gradlew.bat").touch()
            with (
                patch.object(codigo, "os", SimpleNamespace(name="nt")),
                patch.object(codigo.shutil, "which", return_value=None),
            ):
                windows = codigo.comandos_recomendados(raiz, ["Kotlin"])
            self.assertEqual(windows, ["gradlew.bat test"])

            (raiz / "App.csproj").touch()
            (raiz / "CMakeLists.txt").touch()
            (raiz / "Package.swift").touch()
            (raiz / "pubspec.yaml").touch()
            (raiz / "test").mkdir()
            disponibles = {"dotnet", "cmake", "ctest", "swift", "dart"}
            with patch.object(
                codigo.shutil,
                "which",
                side_effect=lambda nombre: f"/usr/bin/{nombre}" if nombre in disponibles else None,
            ):
                adicionales = codigo.comandos_recomendados(raiz, ["C#", "C/C++", "Swift", "Dart"])
        self.assertEqual(
            adicionales,
            [
                "dotnet test",
                "dotnet format --verify-no-changes",
                "cmake -S . -B build",
                "cmake --build build",
                "ctest --test-dir build --output-on-failure",
                "swift test",
                "dart analyze",
                "dart test",
            ],
        )

    def test_manifiestos_malformados_no_rompen_recomendaciones(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            (raiz / "package.json").write_text('{"dependencies": []}', encoding="utf-8")
            with patch.object(codigo.shutil, "which", return_value="/usr/bin/npm"):
                comandos = codigo.comandos_recomendados(raiz, ["JavaScript/TypeScript"])
        self.assertEqual(comandos, [])


if __name__ == "__main__":
    unittest.main()
