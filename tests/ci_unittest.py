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
        lineas = [linea for linea in resultado.stdout.splitlines() if linea.strip()][-40:]
        for linea in lineas:
            segura = linea.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
            print(f"::error title=unittest failure::{segura}")
    return resultado.returncode


if __name__ == "__main__":
    raise SystemExit(main())
