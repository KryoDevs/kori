"""Servidor efímero para pruebas de navegador; sin Ollama ni datos del usuario."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import kori  # noqa: E402

if __name__ == '__main__':
    with tempfile.TemporaryDirectory(prefix='kori_browser_') as d:
        kori.DATA = Path(d)
        kori.preparar_datos()
        kori.guardar_json('config.json', {**kori.CONFIG_BASE, 'preguntar_modelo': False})
        kori.CONV = kori.Conversacion()
        server = kori.ServidorKori(('127.0.0.1', 8877), kori.Manejador)
        try:
            server.serve_forever()
        finally:
            server.server_close()
