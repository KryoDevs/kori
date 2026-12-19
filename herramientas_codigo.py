"""Adaptadores locales de análisis de código: detección, validación estática y sugerencias seguras.

Los validadores solo analizan sintaxis: no importan ni ejecutan el código del proyecto, no instalan
paquetes y no llaman a la red. Las pruebas, compilaciones y scripts de usuario solo se sugieren;
Kori los ejecuta mediante su flujo de aprobación cuando Kryo lo solicita.
"""

from __future__ import annotations

import ast
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

MAX_BYTES_ARCHIVO = 1_200_000
MAX_SALIDA = 2_000
TIMEOUT_VALIDACION = 6

EXTENSIONES = {
    ".py": "Python",
    ".pyi": "Python",
    ".js": "JavaScript",
    ".mjs": "JavaScript",
    ".cjs": "JavaScript",
    ".jsx": "React JSX",
    ".ts": "TypeScript",
    ".mts": "TypeScript",
    ".cts": "TypeScript",
    ".tsx": "TypeScript/React",
    ".go": "Go",
    ".rs": "Rust",
    ".java": "Java",
    ".kt": "Kotlin",
    ".kts": "Kotlin",
    ".cs": "C#",
    ".xaml": "XAML (WPF)",
    ".php": "PHP",
    ".rb": "Ruby",
    ".c": "C",
    ".h": "C/C++",
    ".cc": "C++",
    ".cpp": "C++",
    ".cxx": "C++",
    ".hh": "C++",
    ".hpp": "C++",
    ".hxx": "C++",
    ".swift": "Swift",
    ".dart": "Dart",
    ".html": "HTML",
    ".htm": "HTML",
    ".css": "CSS",
    ".scss": "SCSS",
    ".sql": "SQL",
    ".json": "JSON",
    ".jsonc": "JSONC",
    ".md": "Markdown",
    ".sh": "Shell",
    ".bash": "Shell",
    ".ps1": "PowerShell",
}

_FORMATOS_NO_LENGUAJE = {"HTML", "CSS", "SCSS", "XAML (WPF)", "JSON", "JSONC", "Markdown"}

_MANIFIESTOS = (
    ("pyproject.toml", "Python"),
    ("requirements.txt", "Python"),
    ("setup.py", "Python"),
    ("package.json", "JavaScript/TypeScript"),
    ("go.mod", "Go"),
    ("Cargo.toml", "Rust"),
    ("pom.xml", "Java"),
    ("build.gradle", "Java"),
    ("build.gradle.kts", "Kotlin"),
    ("composer.json", "PHP"),
    ("Gemfile", "Ruby"),
    ("CMakeLists.txt", "C/C++"),
)

_VALIDADORES_EXTENSION = {
    ".py": "Python AST",
    ".pyi": "Python AST",
    ".json": "JSON estándar",
    ".js": "Node.js --check",
    ".mjs": "Node.js --check",
    ".cjs": "Node.js --check",
    ".jsx": "TypeScript --jsx preserve",
    ".ts": "TypeScript --noEmit",
    ".mts": "TypeScript --noEmit",
    ".cts": "TypeScript --noEmit",
    ".tsx": "TypeScript --noEmit",
    ".go": "gofmt (solo análisis)",
    ".rs": "rustfmt (solo análisis)",
    ".php": "PHP -n -l",
    ".rb": "Ruby -c",
    ".sh": "bash -n",
    ".bash": "bash -n",
    ".ps1": "Parser de PowerShell",
}

_HERRAMIENTAS = {
    "Python": (("Python", ("python3", "python")), ("Ruff", ("ruff",)), ("Pytest", ("pytest",))),
    "JavaScript": (("Node.js", ("node",)), ("npm", ("npm",)), ("TypeScript", ("tsc",)), ("ESLint", ("eslint",))),
    "Go": (("Go", ("go",)), ("gofmt", ("gofmt",))),
    "Rust": (("Rust", ("rustc",)), ("Cargo", ("cargo",)), ("rustfmt", ("rustfmt",))),
    "Java": (("Java", ("java",)), ("JDK / javac", ("javac",)), ("Maven", ("mvn",)), ("Gradle", ("gradle",))),
    "Kotlin": (("Kotlin", ("kotlinc",)), ("Gradle", ("gradle",))),
    "C#": ((".NET SDK", ("dotnet",)),),
    "PHP": (("PHP", ("php",)), ("Composer", ("composer",))),
    "Ruby": (("Ruby", ("ruby",)), ("Bundler", ("bundle",)), ("RuboCop", ("rubocop",))),
    "C/C++": (("Compilador C/C++", ("clang++", "g++", "c++", "clang", "gcc")), ("CMake", ("cmake",))),
    "C": (("Compilador C", ("clang", "gcc", "cc")), ("CMake", ("cmake",))),
    "C++": (("Compilador C++", ("clang++", "g++", "c++")), ("CMake", ("cmake",))),
    "Swift": (("Swift", ("swift",)), ("Swift Package Manager", ("swift",))),
    "Dart": (("Dart", ("dart",)),),
    "Shell": (("Bash", ("bash",)),),
    "PowerShell": (("PowerShell", ("pwsh", "powershell")),),
}


def lenguaje_de_archivo(ruta: str | Path) -> str | None:
    return EXTENSIONES.get(Path(ruta).suffix.lower())


def tiene_validador(ruta: str | Path) -> bool:
    return Path(ruta).suffix.lower() in _VALIDADORES_EXTENSION


def codigo_sin_validador(ruta: str | Path) -> str:
    """Identifica lenguajes fuente detectados que aún no tienen parser estático integrado."""
    ext = Path(ruta).suffix.lower()
    lenguaje = EXTENSIONES.get(ext, "")
    if lenguaje and ext not in _VALIDADORES_EXTENSION and lenguaje not in _FORMATOS_NO_LENGUAJE:
        return lenguaje
    return ""


def detectar_lenguajes(raiz: str | Path) -> list[str]:
    """Detecta lenguajes por manifiestos y archivos de la raíz, sin ejecutar proyectos."""
    base = Path(raiz)
    if not base.is_dir():
        return []
    detectados: list[str] = []

    def agregar(lenguaje: str) -> None:
        if lenguaje not in detectados:
            detectados.append(lenguaje)

    for nombre, lenguaje in _MANIFIESTOS:
        manifiesto = base / nombre
        if manifiesto.is_file() and not manifiesto.is_symlink():
            agregar(lenguaje)
    try:
        hijos = sorted(base.iterdir(), key=lambda hijo: hijo.name.casefold())
    except OSError:
        return detectados
    for hijo in hijos:
        if hijo.is_file() and not hijo.is_symlink():
            lenguaje = lenguaje_de_archivo(hijo)
            if lenguaje and lenguaje not in _FORMATOS_NO_LENGUAJE:
                agregar(lenguaje)
        elif (
            hijo.is_dir()
            and not hijo.is_symlink()
            and not hijo.name.startswith(".")
            and hijo.name
            not in {
                "node_modules",
                "venv",
                "env",
                "target",
                "build",
                "dist",
                "coverage",
                "__pycache__",
                "site-packages",
            }
        ):
            for nombre, lenguaje in _MANIFIESTOS:
                manifiesto = hijo / nombre
                if manifiesto.is_file() and not manifiesto.is_symlink():
                    agregar(lenguaje)
            try:
                for nieto in sorted(hijo.iterdir(), key=lambda elemento: elemento.name.casefold()):
                    if nieto.is_file() and not nieto.is_symlink():
                        lenguaje = lenguaje_de_archivo(nieto)
                        if lenguaje and lenguaje not in _FORMATOS_NO_LENGUAJE:
                            agregar(lenguaje)
            except OSError:
                continue
    for patron, lenguaje in (("*.csproj", "C#"), ("*.sln", "C#")):
        try:
            if any(archivo.is_file() and not archivo.is_symlink() for archivo in base.glob(patron)):
                agregar(lenguaje)
        except OSError:
            pass
    return detectados


def _resultado(estado: str, lenguaje: str, validador: str, detalle: str = "") -> dict[str, str]:
    return {"estado": estado, "lenguaje": lenguaje, "validador": validador, "detalle": detalle[:MAX_SALIDA]}


def _error_sintaxis_python(contenido: str, nombre: str) -> dict[str, str]:
    try:
        ast.parse(contenido, filename=nombre, type_comments=True)
    except SyntaxError as error:
        linea = f" en línea {error.lineno}" if error.lineno else ""
        return _resultado("error_sintaxis", "Python", "Python AST", f"Error de sintaxis Python{linea}: {error.msg}")
    except (ValueError, RecursionError) as error:
        return _resultado("error_sintaxis", "Python", "Python AST", f"No se pudo analizar Python: {error}")
    return _resultado("ok", "Python", "Python AST")


def _node_tipo_modulo(raiz: str | Path | None, ruta: str | Path) -> str:
    if not raiz:
        return ""
    try:
        base = Path(raiz).resolve()
        destino = Path(ruta).resolve()
    except OSError:
        return ""
    actual = destino.parent
    while actual == base or base in actual.parents:
        manifest = actual / "package.json"
        try:
            if manifest.is_file() and not manifest.is_symlink() and manifest.stat().st_size <= 256_000:
                data = json.loads(manifest.read_text(encoding="utf-8"))
                tipo = data.get("type") if isinstance(data, dict) else ""
                if tipo in {"module", "commonjs"}:
                    return tipo
        except (OSError, ValueError, RecursionError):
            pass
        if actual == base:
            break
        actual = actual.parent
    return ""


def _entorno_validacion(tmp: str, ejecutable: str) -> dict[str, str]:
    """Limpia variables que pueden precargar código o cambiar opciones del intérprete."""
    entorno: dict[str, str] = {}
    for nombre in ("SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT", "LANG", "LC_ALL"):
        valor = os.environ.get(nombre)
        if valor:
            entorno[nombre] = valor
    ruta_bin = str(Path(ejecutable).resolve().parent)
    entorno["PATH"] = os.pathsep.join((ruta_bin, os.defpath))
    entorno["HOME"] = tmp
    entorno["TMPDIR"] = tmp
    entorno["TMP"] = tmp
    entorno["TEMP"] = tmp
    return entorno


def _ejecutar_validador(
    ejecutable: str,
    argumentos: list[str],
    ruta: str | Path,
    contenido: str,
    raiz: str | Path | None = None,
    entrada: bytes | None = None,
) -> tuple[str, int | None, str]:
    """Ejecuta un parser/compilador en temp, sin shell ni contenido ejecutable del proyecto."""
    extension = Path(ruta).suffix.lower()
    nombre = f"codigo{extension or '.txt'}"
    try:
        with tempfile.TemporaryDirectory(prefix="kori-check-") as temporal:
            base_tmp = Path(temporal)
            archivo = base_tmp / nombre
            archivo.write_text(contenido, encoding="utf-8", newline="")
            if extension == ".js":
                tipo = _node_tipo_modulo(raiz, ruta)
                if tipo:
                    (base_tmp / "package.json").write_text(json.dumps({"type": tipo}), encoding="utf-8")
            args = [ejecutable, *[argumento.replace("{archivo}", str(archivo)) for argumento in argumentos]]
            proc = subprocess.run(
                args,
                cwd=temporal,
                env=_entorno_validacion(temporal, ejecutable),
                stdin=subprocess.DEVNULL if entrada is None else None,
                input=entrada,
                capture_output=True,
                timeout=TIMEOUT_VALIDACION,
                check=False,
                shell=False,
            )
    except subprocess.TimeoutExpired:
        return "timeout", None, f"{Path(ejecutable).name} superó {TIMEOUT_VALIDACION} segundos."
    except (OSError, ValueError, UnicodeError) as error:
        return "fallo", None, f"No se pudo iniciar el validador ({type(error).__name__})."
    salida = (proc.stdout + proc.stderr).decode("utf-8", errors="replace").strip()
    salida = salida.replace(str(archivo), Path(ruta).name)
    return "termino", proc.returncode, salida[-MAX_SALIDA:]


def _typescript_es_sintaxis_error(salida: str) -> list[str]:
    errores = []
    for linea in salida.splitlines():
        match = re.search(r"error TS(\d+):", linea)
        if not match:
            continue
        codigo = int(match.group(1))
        if 1000 <= codigo < 2000 or 17000 <= codigo < 17100:
            errores.append(linea.strip())
    return errores[:4]


def validar_sintaxis(ruta: str | Path, contenido: str, raiz: str | Path | None = None) -> dict[str, str]:
    """Valida sintaxis con parsers locales disponibles; nunca ejecuta el programa del usuario."""
    archivo = Path(ruta)
    ext = archivo.suffix.lower()
    lenguaje = EXTENSIONES.get(ext, "Código")
    validador = _VALIDADORES_EXTENSION.get(ext)
    if not validador:
        return _resultado("no_admitido", lenguaje, "", "No hay validador de sintaxis configurado para este formato.")
    try:
        crudo = contenido.encode("utf-8")
    except (AttributeError, UnicodeError):
        return _resultado("error_sintaxis", lenguaje, validador, "El contenido no es texto UTF-8 válido.")
    if len(crudo) > MAX_BYTES_ARCHIVO:
        return _resultado("omitido", lenguaje, validador, "Archivo demasiado grande para validación automática.")
    if b"\x00" in crudo:
        return _resultado("omitido", lenguaje, validador, "Archivo binario; no se analizó como código fuente.")

    if ext in {".py", ".pyi"}:
        return _error_sintaxis_python(contenido, archivo.name)
    if ext == ".json":
        if archivo.name.lower().startswith("tsconfig"):
            return _resultado("omitido", "JSON", "JSON estándar")
        try:
            json.loads(contenido)
        except json.JSONDecodeError as error:
            return _resultado(
                "error_sintaxis",
                "JSON",
                "JSON estándar",
                f"JSON inválido en línea {error.lineno}, columna {error.colno}: {error.msg}",
            )
        except (ValueError, RecursionError) as error:
            return _resultado("error_sintaxis", "JSON", "JSON estándar", f"JSON inválido: {error}")
        return _resultado("ok", "JSON", "JSON estándar")

    ejecutable = ""
    argumentos: list[str] = []
    lenguaje = EXTENSIONES[ext]
    if ext in {".js", ".mjs", ".cjs"}:
        ejecutable = shutil.which("node") or ""
        argumentos = ["--check", "{archivo}"]
    elif ext in {".ts", ".mts", ".cts", ".tsx", ".jsx"}:
        ejecutable = shutil.which("tsc") or ""
        if ejecutable and os.name == "nt" and ejecutable.lower().endswith((".cmd", ".bat")):
            ejecutable = ""
        argumentos = [
            "--noEmit",
            "--pretty",
            "false",
            "--skipLibCheck",
            "--noResolve",
            "--target",
            "ES2022",
            "--module",
            "ESNext",
            "--moduleResolution",
            "Node",
            "--jsx",
            "preserve",
        ]
        if ext == ".jsx":
            argumentos += ["--allowJs", "--checkJs", "false"]
        argumentos += ["{archivo}"]
    elif ext == ".go":
        ejecutable = shutil.which("gofmt") or ""
        argumentos = ["-e", "-d", "{archivo}"]
    elif ext == ".rs":
        ejecutable = shutil.which("rustfmt") or ""
        argumentos = ["--emit", "stdout", "--edition", "2021", "--config", "skip_children=true", "{archivo}"]
    elif ext == ".php":
        ejecutable = shutil.which("php") or ""
        argumentos = ["-n", "-l", "{archivo}"]
    elif ext == ".rb":
        ejecutable = shutil.which("ruby") or ""
        argumentos = ["-c", "{archivo}"]
    elif ext in {".sh", ".bash"}:
        ejecutable = shutil.which("bash") or ""
        argumentos = ["-n", "{archivo}"]
    elif ext == ".ps1":
        ejecutable = shutil.which("pwsh") or shutil.which("powershell") or ""
        if ejecutable:
            script = (
                "$src=[Console]::In.ReadToEnd(); $t=$null; $e=$null; "
                "[System.Management.Automation.Language.Parser]::ParseInput($src,[ref]$t,[ref]$e) | Out-Null; "
                "if($e.Count){$e | ForEach-Object { $_.Message }; exit 1}"
            )
            argumentos = ["-NoProfile", "-NonInteractive", "-Command", script]

    if not ejecutable:
        return _resultado("sin_herramienta", lenguaje, validador, f"No se encontró {validador} en PATH.")
    estado, codigo, salida = _ejecutar_validador(
        ejecutable,
        argumentos,
        archivo,
        contenido,
        raiz=raiz,
        entrada=crudo if ext == ".ps1" else None,
    )
    if estado != "termino":
        return _resultado("error_herramienta", lenguaje, validador, salida)
    if codigo == 0:
        detalle = ""
        if ext in {".ts", ".mts", ".cts", ".tsx", ".jsx"}:
            detalle = "Sintaxis analizada; no se comprobó el tipado ni la resolución de dependencias."
        return _resultado("ok", lenguaje, validador, detalle)
    if ext in {".ts", ".mts", ".cts", ".tsx", ".jsx"}:
        errores = _typescript_es_sintaxis_error(salida)
        if errores:
            return _resultado("error_sintaxis", lenguaje, validador, "\n".join(errores))
        if re.search(r"error TS\d+:", salida):
            return _resultado(
                "ok",
                lenguaje,
                validador,
                "El parser no informó errores de sintaxis; no se evaluaron dependencias ni tipos.",
            )
    return _resultado("error_sintaxis", lenguaje, validador, salida or f"El validador terminó con código {codigo}.")


def _clave_herramientas(lenguaje: str) -> str:
    if lenguaje in {"JavaScript/TypeScript", "TypeScript", "TypeScript/React", "React JSX"}:
        return "JavaScript"
    if lenguaje in {"C++", "C"}:
        return lenguaje
    return lenguaje


def herramientas_disponibles(lenguaje: str) -> tuple[list[str], list[str]]:
    """Devuelve nombres de herramientas detectadas y ausentes sin iniciar sus procesos."""
    clave = _clave_herramientas(lenguaje)
    entradas = _HERRAMIENTAS.get(clave, ())
    presentes, ausentes = [], []
    for etiqueta, candidatos in entradas:
        if any(shutil.which(candidato) for candidato in candidatos):
            presentes.append(etiqueta)
        else:
            ausentes.append(etiqueta)
    return presentes, ausentes


def resumen_herramientas(lenguajes: list[str]) -> list[str]:
    lineas = []
    for lenguaje in lenguajes:
        presentes, ausentes = herramientas_disponibles(lenguaje)
        if not presentes and not ausentes:
            continue
        texto = f"- {lenguaje}: disponibles {', '.join(presentes) or 'ninguna'}"
        if ausentes:
            texto += f"; no detectadas {', '.join(ausentes)}"
        lineas.append(texto)
    return lineas


def comandos_recomendados(raiz: str | Path, lenguajes: list[str]) -> list[str]:
    """Sugiere verificaciones típicas según manifiestos y herramientas instaladas; no las ejecuta."""
    base = Path(raiz)
    comandos: list[str] = []

    def agregar(comando: str) -> None:
        if comando not in comandos:
            comandos.append(comando)

    if "Python" in lenguajes:
        if shutil.which("ruff"):
            agregar("ruff check .")
        if (base / "tests").is_dir():
            agregar("pytest" if shutil.which("pytest") else "python -m unittest discover -s tests")
        elif any(base.glob("test_*.py")):
            agregar("python -m unittest discover -s .")

    package = base / "package.json"
    if package.is_file() and any(
        lenguaje in lenguajes for lenguaje in ("JavaScript/TypeScript", "JavaScript", "TypeScript")
    ):
        try:
            data = json.loads(package.read_text(encoding="utf-8"))
        except (OSError, ValueError, RecursionError):
            data = {}
        scripts = data.get("scripts") if isinstance(data, dict) else {}
        if not isinstance(scripts, dict):
            scripts = {}
        declarado = str(data.get("packageManager") or "").split("@", 1)[0] if isinstance(data, dict) else ""
        if declarado in {"npm", "pnpm", "yarn", "bun"}:
            candidatos = [declarado]
        elif (base / "pnpm-lock.yaml").is_file():
            candidatos = ["pnpm"]
        elif (base / "yarn.lock").is_file():
            candidatos = ["yarn"]
        elif (base / "bun.lockb").is_file() or (base / "bun.lock").is_file():
            candidatos = ["bun"]
        else:
            candidatos = ["npm", "pnpm", "yarn", "bun"]
        gestor = next((opcion for opcion in candidatos if shutil.which(opcion)), "")
        if gestor:
            for nombre in ("test", "lint", "typecheck", "build"):
                if nombre in scripts:
                    agregar(f"{gestor} run {nombre}")
        dependencias = {}
        if isinstance(data, dict):
            for nombre_grupo in ("dependencies", "devDependencies"):
                grupo = data.get(nombre_grupo)
                if isinstance(grupo, dict):
                    dependencias.update(grupo)
        if (
            "typescript" in {str(dep).lower() for dep in dependencias}
            and shutil.which("tsc")
            and (base / "tsconfig.json").is_file()
        ):
            agregar("tsc --noEmit")

    if "Go" in lenguajes and (base / "go.mod").is_file() and shutil.which("go"):
        agregar("go test ./...")
        agregar("go vet ./...")
    if "Rust" in lenguajes and (base / "Cargo.toml").is_file() and shutil.which("cargo"):
        if shutil.which("rustfmt"):
            agregar("cargo fmt --check")
        agregar("cargo test")
        if shutil.which("cargo-clippy"):
            agregar("cargo clippy --all-targets --all-features")
    if "Java" in lenguajes:
        wrapper_maven = "mvnw.cmd" if os.name == "nt" else "mvnw"
        if (base / wrapper_maven).is_file():
            agregar("mvnw.cmd test" if os.name == "nt" else "./mvnw test")
        elif (base / "pom.xml").is_file() and shutil.which("mvn"):
            agregar("mvn test")
    if any(lenguaje in lenguajes for lenguaje in ("Java", "Kotlin")):
        wrapper_gradle = "gradlew.bat" if os.name == "nt" else "gradlew"
        if (base / wrapper_gradle).is_file():
            agregar("gradlew.bat test" if os.name == "nt" else "./gradlew test")
        elif any((base / nombre).is_file() for nombre in ("build.gradle", "build.gradle.kts")) and shutil.which(
            "gradle"
        ):
            agregar("gradle test")
    if "C#" in lenguajes and shutil.which("dotnet") and (any(base.glob("*.sln")) or any(base.glob("*.csproj"))):
        agregar("dotnet test")
        agregar("dotnet format --verify-no-changes")
    if "C/C++" in lenguajes and (base / "CMakeLists.txt").is_file() and shutil.which("cmake"):
        agregar("cmake -S . -B build")
        agregar("cmake --build build")
        if shutil.which("ctest"):
            agregar("ctest --test-dir build --output-on-failure")
    if "Swift" in lenguajes and (base / "Package.swift").is_file() and shutil.which("swift"):
        agregar("swift test")
    if "Dart" in lenguajes and (base / "pubspec.yaml").is_file() and shutil.which("dart"):
        agregar("dart analyze")
        if (base / "test").is_dir():
            agregar("dart test")
    if "PHP" in lenguajes and (base / "composer.json").is_file() and shutil.which("composer"):
        try:
            data = json.loads((base / "composer.json").read_text(encoding="utf-8"))
        except (OSError, ValueError, RecursionError):
            data = {}
        scripts = data.get("scripts") if isinstance(data, dict) else {}
        agregar("composer test" if isinstance(scripts, dict) and "test" in scripts else "composer validate")
    if "Ruby" in lenguajes and (base / "Gemfile").is_file() and shutil.which("bundle"):
        if (base / "Rakefile").is_file():
            agregar("bundle exec rake test")
        elif (base / "spec").is_dir():
            agregar("bundle exec rspec")
    return comandos[:8]
