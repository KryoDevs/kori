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

1. Crea una app en <https://developer.spotify.com/dashboard>.
2. En la app, agrega exactamente este **Redirect URI**:
   `http://127.0.0.1:8788/callback`.
3. Guarda el Client ID: en la web, la acción de herramienta
   `spotify_control` con `{"accion":"cliente","cliente_id":"..."}`; en la CLI,
   `/spotify cliente <id>`.
4. Conecta: `/spotify conectar` (o la acción `conectar`). Kori devuelve una
   URL de autorización con PKCE; ábrela, autoriza y **copia la URL completa**
   a la que te devuelve Spotify (empieza por `http://127.0.0.1:8788/callback?...`).
5. Canjea: `/spotify canjear <url-copiada>` (o la acción `canjear`).

El flujo es Authorization Code + PKCE **sin client secret**: no hay servidor
extra, no hay secretos en la config y el token de refresco vive en el almacén
de credenciales del sistema cuando hay keyring (si no, en
`data/conectores/spotify.json`, que es un archivo local tuyo). Los controles de
reproducción (`play`, `pausa`, `siguiente`, `anterior`, `encolar`) piden
aprobación como cualquier acción de Kori; en modo **Sin internet** el conector
queda bloqueado porque necesita red.

## Actualizaciones

`version.py` sigue siendo la única fuente de versión. Con
`verificar_actualizacion` activo (por defecto), Kori consulta
`api.github.com/repos/KryoDevs/kori/releases/latest` una vez cada 6 horas en un
hilo de fondo y muestra el aviso en `/estado` del agente y en `/api/estado`
del chat. Solo **informa**; nunca descarga ni instala nada. Desactívalo en
Ajustes vía `/api/config` (`verificar_actualizacion: false`) o con la variable
de entorno `KORI_SIN_ACTUALIZACIONES=1`.

### Ritual de versión (para mantener el proyecto sano)

1. Actualiza `version.py`.
2. CI compila el instalador con esa versión y verifica que instalador y
   ejecutables coincidan (`compilar_instalador.ps1` ya lo exige).
3. Publica un **GitHub Release** con `vX.Y.Z` y notas breves; el verificador
   de arriba detectará la versión nueva en los clientes instalados.
