# Kori en Docker (autoalojamiento)

Canal de despliegue **adicional** para Kori: el mismo proyecto, sin instalar
Python ni nada, en un contenedor. Pensado para servidores caseros, Linux, NAS o
para tener Kori separado del PC de escritorio. En Windows de escritorio, la
vía recomendada sigue siendo `iniciar_kori.bat` (ventana nativa, puntero,
dictado local); el contenedor no incluye esas funciones de escritorio.

## Inicio rápido

Requisitos: Docker Engine o Docker Desktop (con Compose v2).

```bash
# 1. Clave de acceso (mínimo 16 caracteres; el navegador la pedirá, usuario "kori")
cp .env.example .env
#    …edita .env y define KORI_CLAVE_REMOTA

# 2. Arrancar
docker compose up -d --build

# 3. Abrir http://localhost:8765
```

El navegador pide la clave de `.env` (capa Basic) y Kori añade su token de
sesión como siempre: son dos controles distintos y ambos quedan en la bitácora.

## El cerebro local (Ollama)

El contenedor no incluye Ollama. Dos opciones:

- **Ollama del anfitrión**: dentro del contenedor, la dirección del host es
  `http://host.docker.internal:11434`. Cambia la URL local en
  `data/config.json` (`"local": {"url": …}`) o en Ajustes si tu versión lo
  permite.
- **Ollama en el mismo stack**: `docker compose --profile ollama up -d` y usa
  `http://ollama:11434`. Los modelos se descargan dentro del volumen `ollama`
  (`docker compose exec ollama ollama pull qwen3:4b-instruct`).

## Qué cambia en el contenedor (y por qué)

| Tema | En el contenedor | Motivo |
| --- | --- | --- |
| Acceso | Modo remoto de Kori (`KORI_PERMITIR_REMOTO=1` + `KORI_CLAVE_REMOTA`) | Con el proxy de Docker las conexiones no son loopback; la política del proyecto exige clave para bind 0.0.0.0 |
| Actualizaciones | **Por imagen** (`docker compose up -d --build` tras `git pull` o nueva imagen) | `KORI_SIN_ACTUALIZACIONES=1`: el actualizador de archivos no debe reescribir código que gestiona la imagen |
| Spotify: `/spotify conectar` | Funciona; el listener usa `KORI_SPOTIFY_BIND=0.0.0.0` para recibir el callback a través del proxy (puerto 8788 publicado) | Sin esto el retorno quedaría dentro del contenedor |
| Puntero, captura/OCR, dictado local | **No disponibles** | Son funciones del equipo de escritorio; el contenedor no tiene pantalla ni micrófono |
| Respaldos | Tu `./data` del anfitrión es el único estado | Configuración, bitácora, historial y espacios viven ahí |

## Datos, ajustes y respaldo

Todo el estado de Kori está en `./data` del anfitrión (volumen montado en
`/app/data`). Copia de seguridad = copiar esa carpeta con el contenedor
parado. Las credenciales de Spotify sin keyring quedan en
`data/conectores/spotify.json` (dentro de `data`).

## Imagen publicada (sin compilar)

Cada etiqueta `vX.Y.Z` publica la imagen de dos formas (workflow de release):

- **GHCR**: `ghcr.io/kryodevs/kori:vX.Y.Z` y `ghcr.io/kryodevs/kori:latest`.
  Es best-effort: si la organización tiene restringida la creación de
  paquetes por GITHUB_TOKEN (Settings → Packages → Package creation), el
  push falla sin romper la release — habilita la creación de paquetes para
  el repo o haz el primer push desde una sesión con permisos. La primera
  publicación crea el paquete; ajusta su visibilidad a pública en
  Settings → Packages si quieres hacer `docker pull` sin autenticarte.
- **Asset de la release**: `Kori-imagen-docker-vX.Y.Z.tar.gz` (imagen guardada
  con `docker save` y comprimida). Útil para servidores sin salida a ghcr.io:
  descarga, `docker load -i Kori-imagen-docker-vX.Y.Z.tar.gz` y arranca.

Para usar la imagen publicada en vez de compilar (`build: .` sigue disponible
para desarrollo):

```bash
export KORI_IMAGEN=ghcr.io/kryodevs/kori:v1.0.7
docker compose pull kori
docker compose up -d          # sin --build: usa la imagen traída
```

El workflow de release ejecuta un humo del contenedor antes de publicar:
arranca con la política remota (`KORI_PERMITIR_REMOTO=1` + clave de prueba),
espera la interfaz y verifica que el HTML lleva el token de sesión
(`kori-token`); si falla, la imagen no se publica.

## Verificación

- Estructural: `python -m unittest tests.test_docker` (valida Dockerfile,
  compose, `.dockerignore` y el job de release que publica la imagen).
- CI: cada PR compila la imagen (`docker build`) y valida `compose.yaml`
  (`docker compose config`).
- Release: en cada etiqueta, el job `imagen` compila, ejecuta el humo del
  contenedor y publica el asset tar.gz y la imagen en GHCR.
