"""Run the test suite and mirror failure details into GitHub Actions annotations."""

from __future__ import annotations

import subprocess
import sys


COMANDO = [
    sys.executable,
    "-m",
    "coverage",
    "run",
    "-m",
    "unittest",
    "discover",
    "-s",
    "tests",
    "-v",
]


def main() -> int:
    # Windows runners may otherwise fail while printing Unicode test diagnostics.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    resultado = subprocess.run(
        COMANDO,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    sys.stdout.write(resultado.stdout)
    if resultado.returncode:
        lineas = resultado.stdout.splitlines()
        inicio = next(
            (indice for indice, linea in enumerate(lineas) if linea.startswith("=")), max(0, len(lineas) - 40)
        )
        detalle = "\n".join(lineas[inicio:])[-12_000:]
        segura = detalle.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
        print(f"::error title=unittest diagnostics::{segura}")
    return resultado.returncode


if __name__ == "__main__":
    raise SystemExit(main())
