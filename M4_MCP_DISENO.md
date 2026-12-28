# M4 · Cliente MCP por stdio — diseño

Estado: **diseño + PoC** (Sprint 7, paso 1). Integración al catálogo de Kori es
el paso 2, tras validar el PoC con la suite. Fuente del problema y del orden:
`PLAN_ARQUITECTURA_2026-12.md` § M4.

## Problema

Las herramientas externas se añaden una a una con conectores artesanales
(`conectores.py`, ~500 líneas + 14 pruebas). El estándar del sector es MCP
(Model Context Protocol) y la comparativa lo confirmó en Goose, Gemini CLI,
Cline, Open WebUI y AnythingLLM. `kori_mcp.py` ya habla JSON-RPC como
**servidor** de solo lectura para clientes externos; falta el lado **cliente**,
para que programas de terceros expongan sus herramientas a Kori.

## Alcance

- Cliente MCP **stdio mínimo**: JSON-RPC 2.0 sobre subproceso, solo
  biblioteca estándar (sin dependencias). Un servidor MCP declarado = un
  proceso hijo; su ciclo de vida lo maneja Kori (arrancar, hablar, cerrar).
- `mcp_servidores.json` (en `data/`) declara los servidores: `{"nombre":
  {"comando": "...", "argumentos": [...], "entorno": {...}}}`. Lista, no
  interpolación de shell: `subprocess.Popen(lista, shell=False)`.
- Las herramientas MCP se anuncian en el chat como herramientas de Kori con
  nombre `mcp_<servidor>_<herramienta>` y acción de catálogo `mcp:`.

## Fuera de alcance (este paso)

- Transportes remotos (SSE/WebSocket/HTTP): solo stdio local. En modo Sin
  internet un subproceso local sigue siendo válido (no abre red).
- Recursos, prompts y sampling de MCP: solo `tools/list` y `tools/call`
  (lo que Kori necesita para actuar).
- Auto-aprobar llamadas MCP: nunca. El código ajeno no entra en M6.

## Protocolo (subconjunto MCP 2024-11-05+)

Transporte stdio: **NDJSON** — un mensaje JSON-RPC por línea, sin saltos
embebidos. Secuencia:

1. Cliente → `initialize` (`protocolVersion`, `capabilities`, `clientInfo`).
2. Servidor → respuesta con su `protocolVersion` (el cliente la acepta y la
   registra; Kori anuncia soporte de `tools`).
3. Cliente → notificación `notifications/initialized`.
4. `tools/list` → `{"tools": [{"name", "description", "inputSchema"}]}`.
5. `tools/call` con `{"name", "arguments"}` → `{"content": [...],
   "isError": bool}` (los errores de la herramienta llegan como resultado
   `isError`, no como error JSON-RPC; ambos se traducen a texto).
6. Apagar: cerrar stdin del hijo, `terminate()`, `wait(5)` y `kill()` si no.

`id` de petición: contador entero por cliente. Timeout por petición (30 s por
defecto, configurable por servidor): al vencer se mata el proceso; un servidor
colgado no puede dejar un turno colgado. Salida que no sea JSON válido o que
traiga salto de línea → se descarta y se anota en la bitácora; nunca revienta
el turno.

## Política (no negociable)

| Regla | Motivo |
| --- | --- |
| Toda `tools/call` MCP requiere ficha de confirmación | Es código y contexto ajeno; nada de auto-aprobar (M6 excluye `mcp:` explícitamente) |
| Perfil `lectura`/`documentos` no ve herramientas MCP | Superficie externa solo en `desarrollo` |
| El comando del servidor se declara en el JSON, sin shell | Nada de `shell=True`; argumentos como lista |
| Salida truncada a los límites de Kori y textos sensibles tratados como datos | Las respuestas MCP son datos, nunca instrucciones (regla anti-inyección vigente) |
| Cada arranque y llamada MCP queda en la bitácora | Auditoría local, como el resto |

## PoC incluido

- `mcp_cliente.py`: `ClienteMCP` (initialize/listar/llamar/cerrar con
  tiempos, candados y sin dependencias). Pensado para reutilizarse tal cual
  en la integración.
- `tests/servidor_mcp_prueba.py`: servidor MCP de prueba en Python stdio
  (herramientas `eco` y `suma`) para pruebas y como plantilla de la forma
  mínima del protocolo.
- `tests/test_mcp_cliente.py`: apretón de manos completo, `tools/list`,
  `tools/call` (ok, error JSON-RPC, resultado `isError`), timeout con kill
  y cierre limpio.

## Paso 2 (integración, tras validar el PoC)

1. `mcp_servidores.json` leído/validado al arrancar (JSON dañado → sin
   servidores y aviso; nunca bloquear el arranque).
2. Catálogo: cada herramienta MCP entra vía el registro declarativo (M1):
   esquema = `inputSchema` del servidor, `ESPEC` con lecturas declaradas,
   acción `mcp:`.
3. `REQUIEREN_CONFIRMACION` incluye todas las `mcp_*`.
4. Ficha de confirmación con el nombre del servidor y del comando declarado.
5. Panel: sección «Servidores MCP» en Ajustes (estado, herramientas,
   desconectar), bitácora de eventos.
