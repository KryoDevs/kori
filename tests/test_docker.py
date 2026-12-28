"""Validación estructural del despliegue con Docker (sin demonio de Docker)."""
import os
import unittest
from pathlib import Path
from unittest.mock import patch

import conectores

RAIZ = Path(__file__).resolve().parent.parent


class PruebasDocker(unittest.TestCase):
    def setUp(self):
        self.dockerfile = (RAIZ / "Dockerfile").read_text("utf-8")
        self.compose = (RAIZ / "compose.yaml").read_text("utf-8")

    def test_dockerfile_minimo_seguro(self):
        self.assertIn("FROM python:3.12-slim", self.dockerfile)
        self.assertIn("EXPOSE 8765 8788", self.dockerfile)
        self.assertIn("USER kori", self.dockerfile)          # no root
        self.assertIn("KORI_DATA=/app/data", self.dockerfile)
        self.assertIn('ENTRYPOINT ["python", "kori.py", "--no-abrir"]', self.dockerfile)
        # El healthcheck no pasa por el HTTP autenticado: prueba el socket.
        self.assertIn("HEALTHCHECK", self.dockerfile)
        self.assertIn("socket.create_connection", self.dockerfile)

    def test_compose_guardas_de_seguridad(self):
        self.assertIn("KORI_HOST: 0.0.0.0", self.compose)
        # La clave remota es obligatoria (fallo de compose si falta):
        self.assertIn("${KORI_CLAVE_REMOTA:?", self.compose)
        self.assertIn("KORI_PERMITIR_REMOTO: \"1\"", self.compose)
        # El actualizador de archivos está apagado: las actualizaciones son por imagen.
        self.assertIn("KORI_SIN_ACTUALIZACIONES: \"1\"", self.compose)
        self.assertIn("./data:/app/data", self.compose)
        self.assertIn('"8788:8788"', self.compose)
        self.assertIn("host.docker.internal:host-gateway", self.compose)

    def test_compose_imagen_parametrizable(self):
        # Sprint 6: por defecto compila local; la publicada llega por KORI_IMAGEN.
        self.assertIn("${KORI_IMAGEN:-kryodevs/kori:local}", self.compose)

    def test_release_publica_la_imagen_como_asset_y_en_ghcr(self):
        release = (RAIZ / ".github" / "workflows" / "release.yml").read_text("utf-8")
        self.assertIn("imagen:", release, "falta el job que publica la imagen")
        self.assertIn("packages: write", release, "GHCR exige permiso de paquetes")
        # Humo con la política del proyecto: bind remoto exige clave (Basic) y
        # el actualizador de archivos apagado dentro del contenedor.
        self.assertIn("KORI_PERMITIR_REMOTO=1", release)
        self.assertIn("KORI_SIN_ACTUALIZACIONES=1", release)
        self.assertIn('grep -q "kori-token"', release, "el humo debe verificar la web servida")
        self.assertIn("docker save", release)
        self.assertIn("Kori-imagen-docker-", release, "asset tar.gz de la imagen")
        self.assertIn("ghcr.io/kryodevs/kori", release)
        self.assertIn("docker push", release)

    def test_dockerignore_excluye_estado_y_entorno(self):
        excluidos = (RAIZ / ".dockerignore").read_text("utf-8").splitlines()
        for critico in (".git", "data", "node_modules", "dist", "build", ".venv-desktop"):
            self.assertIn(critico, excluidos, critico)

    def test_bind_host_spotify_configurable(self):
        self.assertEqual(conectores._bind_host(), "127.0.0.1")
        with patch.dict(os.environ, {"KORI_SPOTIFY_BIND": "0.0.0.0"}):
            self.assertEqual(conectores._bind_host(), "0.0.0.0")
        with patch.dict(os.environ, {"KORI_SPOTIFY_BIND": "  "}):
            self.assertEqual(conectores._bind_host(), "127.0.0.1")


if __name__ == "__main__":
    unittest.main()
