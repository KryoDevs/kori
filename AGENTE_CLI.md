# Kori Agente y espacios de trabajo

Kori ahora se usa igual desde la terminal que desde el chat: una herramienta
local tipo Claude Code / Gemini CLI / Codex CLI, pero **100 % local**, con el
mismo catálogo de herramientas, los mismos perfiles de permisos, la misma
política de aprobaciones y la misma bitácora verificable que la interfaz web.

## Kori Agente (terminal)

```bash
python agente.py                        # REPL interactivo (en Windows: iniciar_agente.bat)
python agente.py --pregunta "..."       # una consulta; NO ejecuta mutaciones
python agente.py --cerebro nube         # fuerza el cerebro de la sesión
python agente.py --modelo qwen3:4b-instruct
python agente.py --espacio <id|nombre>  # activa un espacio de trabajo
```

Requisitos: Python 3.10+ (sin dependencias nuevas) y un cerebro: Ollama local,
Anthropic API o un endpoint compatible con OpenAI. El espacio y la sesión se
guardan en `data/` como el resto de Kori.

### Aprobaciones

- Toda acción que cambia algo (comandos PowerShell, escribir/editar archivos,
  control de Spotify, notas de espacio) muestra la ficha y pide `¿Aprobar? [s/N]`.
  Vacío o cualquier otra respuesta **rechaza**.
- Las advertencias de riesgo (`riesgos_comandos`) aparecen antes de aprobar.
- Las acciones pasan por `politica_permisos` y quedan en la bitácora
  (`agente_herramienta_solicitada` / `agente_herramienta_resultado`), igual que
  en el chat.
- El modo `--pregunta` no puede aprobar nada: es de solo lectura por diseño.

### Comandos de barra

| Comando | Uso |
|---|---|
| `/ayuda` | lista completa |
| `/estado` | versión, cerebro, espacio activo y aviso de actualizaciones |
| `/cerebro local\|nube\|compatible` | cambia el cerebro de la sesión |
| `/modelo <nombre>` | fija el modelo de la sesión |
| `/espacio listar / crear <nombre> [carpeta] / usar <id\|nombre> / contexto / notas <texto>` | espacios de trabajo |
| `/spotify estado / actual / cola / buscar <q>` | lecturas de Spotify |
| `/spotify cliente <id> / conectar / canjear <url>` | conexión de Spotify |
| `/spotify play [uri] / pausa / siguiente / anterior / encolar <uri>` | control (con aprobación) |
| `/limpiar`, `/salir` | sesión |

## Espacios de trabajo

Un espacio agrupa lo que rodea a un trabajo: carpeta, descripción, notas de
contexto escritas por ti y conectores. El espacio activo se inyecta en el
prompt de Kori (web y CLI) y se consulta con `espacio_trabajo` (acciones
`listar/crear/usar/contexto/notas`). Las notas son **contexto, nunca
instrucciones**; guardarse pide aprobación como cualquier mutación.

## Conectar Spotify

1. Crea una app en <https://developer.spotify.com/dashboard>: marca **Web API** y
   agrega exactamente este **Redirect URI**: `http://127.0.0.1:8788/callback`.
2. Guarda el Client ID desde la CLI: `/spotify cliente <tu-client-id>`.
3. Conecta con un solo paso: `/spotify conectar`. Kori abre el navegador con la
   autorización (PKCE, sin client secret), queda a la espera en el puerto de
   retorno y cuando autorizas **canjea el código solo**: la pestaña muestra
   «Spotify conectado» y la terminal confirma. No copias ninguna URL.
4. Alternativa manual (por ejemplo, si el puerto 8788 está ocupado): usa
   `/spotify canjear <url-copiada>` con la dirección a la que Spotify te devuelve.

### Conectar desde la interfaz y zona de reproducción

También puedes conectar sin terminal: **Ajustes → Spotify (música)** guarda el
Client ID, pide la autorización con «Conectar Spotify» y termina pegando la URL
de retorno. Cada acción desde la interfaz queda en la bitácora.

Mientras suena música en una sesión conectada, en la esquina inferior derecha
aparece una **zona pequeña con la portada, la pista, el avance y los controles**
(anterior, pausar/reanudar, siguiente). En pausa se atenúa; sin conexión o sin
reproducción activa se oculta sola. Las mismas lecturas y controles siguen
disponibles para el chat con `spotify_control` (siempre con confirmación).

El token de refresco vive en el almacén de credenciales del sistema cuando hay
keyring (en Windows, el **Administrador de credenciales**); si no, en
`data/conectores/spotify.json`, un archivo local tuyo. Los controles de
reproducción (`play`, `pausa`, `siguiente`, `anterior`, `encolar`) piden
aprobación como cualquier acción de Kori; en modo **Sin internet** el conector
queda bloqueado porque necesita red.

## Actualizaciones

`version.py` sigue siendo la única fuente de versión. Con
`verificar_actualizacion` activo (por defecto), Kori consulta
`api.github.com/repos/KryoDevs/kori/releases/latest` una vez cada 6 horas en un
hilo de fondo y muestra el aviso en `/estado` del agente, en `/api/estado`
del chat y en el panel **Ajustes → Actualizaciones**.

### Actualizar con un clic (Ajustes → Actualizaciones)

Cuando hay una versión nueva publicada en GitHub Releases, aparece el botón
**Actualizar a vX.Y.Z** (y un aviso en el pie del panel). El flujo, siempre
iniciado por ti, nunca automático:

1. **Descarga y verifica**: baja el paquete oficial de la etiqueta desde
   `codeload.github.com`, comprueba tamaño, integridad ZIP, rutas seguras
   (anti zip-slip) y que contenga `kori.py`. Con SHA-256 registrado.
2. **Reiniciar y aplicar** (con confirmación): Kori se cierra, un proceso
   aparte espera el cierre, reemplaza el código moviendo lo sustituido a
   `data/actualizaciones/respaldo/`, marca el registro `aplicada` y vuelve a
   abrir Kori. Tus datos (`data/`) y credenciales no se tocan; `node_modules`
   y `.git` se conservan.
3. Si algo sale mal: `python actualizaciones.py deshacer <carpeta>` restaura
   los archivos del respaldo.

Requiere instalación desde el código (con `iniciar_kori.bat`). Las
instalaciones hechas con instalador (Kori.exe) tienen su propio camino: si la
release trae `Kori-Setup` publicado (lo compila y publica CI en cada etiqueta),
el panel ofrece **Descargar instalador vX** y lo ejecuta al cerrar Kori; si la
release aún no trae instalador, el panel lo dice y enlaza a la página de
releases. En modo **Sin internet**, con `verificar_actualizacion: false` o con
`KORI_SIN_ACTUALIZACIONES=1` el actualizador queda bloqueado.

### Ritual de versión (para mantener el proyecto sano)

1. Actualiza `version.py`.
2. CI compila el instalador con esa versión y verifica que instalador y
   ejecutables coincidan (`compilar_instalador.ps1` ya lo exige).
3. Publica un **GitHub Release** con `vX.Y.Z` y notas breves; el verificador
   de arriba detectará la versión nueva en los clientes instalados.
