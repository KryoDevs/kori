"""Ejecuta la auditoría y conserva el diagnóstico en anotaciones de CI."""
from __future__ import annotations

import subprocess
import sys


def main():
    comando = [sys.executable, '-m', 'pip_audit', '--path', sys.argv[1],
               '--vulnerability-service', 'pypi', '--progress-spinner', 'off']
    resultado = subprocess.run(comando, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, encoding='utf-8', errors='replace', check=False)
    print(resultado.stdout)
    if resultado.returncode:
        detalle = resultado.stdout[-12_000:].replace('%', '%25').replace('\r', '%0D').replace('\n', '%0A')
        print(f'::error title=Auditoría de dependencias Windows::{detalle}')
    return resultado.returncode


if __name__ == '__main__':
    raise SystemExit(main())
