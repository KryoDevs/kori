# Kori — imagen oficial para autoalojamiento.
# Sin dependencias de runtime: Python 3.12 slim y el código. Los datos viven
# en /app/data (volumen); el cerebro local (Ollama) corre fuera o en otro
# servicio del mismo compose. Ver DOCKER.md.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    KORI_DATA=/app/data

WORKDIR /app

COPY . /app

RUN useradd --create-home --uid 1000 kori \
    && mkdir -p /app/data \
    && chown -R kori:kori /app

USER kori

VOLUME ["/app/data"]

# 8765: interfaz web. 8788: retorno de Spotify (/spotify conectar).
EXPOSE 8765 8788

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import socket; socket.create_connection(('127.0.0.1', int(__import__('os').environ.get('KORI_PUERTO') or 8765)), 3).close()"

# En el contenedor se pasa por el proxy de Docker: KORI_HOST=0.0.0.0 exige el
# modo remoto (KORI_PERMITIR_REMOTO=1 + KORI_CLAVE_REMOTA), que es la política
# de seguridad del proyecto; ver compose.yaml y DOCKER.md.
ENTRYPOINT ["python", "kori.py", "--no-abrir"]
