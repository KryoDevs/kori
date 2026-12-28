# Plan de mejoras de arquitectura de Kori

**Fecha: 27 de diciembre de 2026.** Basado en medidas reales del código de hoy
(rama con PR #18 pendiente) y en la comparativa de proyectos equivalentes
(`COMPARATIVA_PARIDAD_2026-12-27.md`). Todo lo citado abajo está verificado en
el repositorio; nada es estimación sin fuente.

## 0. Invariantes que NO se negocian

Cualquier refactor debe preservar lo que hace a Kori ser Kori:

1. **Solo librería estándar en runtime** (el venv es solo para compilar el
   escritorio). Cualquier mejora que exija dependencias se descarta o se hace
   con `ctypes`/JSON-RPC manual.
2. **Falla cerrada**: config inválida o bitácora dañada bloquea la acción
   (ya lo aplica `politica_permisos.validar` y `auditar`).
3. **El humano aprueba** las mutaciones; la bitácora encadenada con SHA-256
   deja rastro verificable.
4. **Módulos de dominio no importan a kori** (`espacio.py`, `conectores.py`,
   `actualizaciones.py` son standalone) — este es el patrón ganador a
   generalizar, no una excepción.
5. Local-first, en español, datos en `data/`, instalable en Windows.

## 1. Diagnóstico: los números de hoy

| Medida | Valor | Lectura |
| --- | --- | --- |
| `kori.py` | **7.192 líneas, 245 funciones, 52 rutas HTTP en `elif` inline, 33 handlers `h_*`** | Monolito: servidor + motor de chat + runtime de herramientas + config + prompts en un archivo |
| `static/app.js` | 3.801 líneas | Grande, pero ya parcialmente modularizado (`taller.js`, `voz.js`, `mascota.js`, `cowork-ui.js`, `tema.js` son la prueba de que el split funciona) |
| `catalogo_herramientas.py` | 635 líneas | Declarativo (bien), pero cada herramienta toca varios archivos |
| `politica_permisos.py` | 50 líneas con `if` por herramienta | La cadena crece con cada herramienta nueva |
| Lectores/escritores JSON duplicados | **12 definiciones `_leer/_guardar/_ruta`** en `espacio.py`, `conectores.py`, `actualizaciones.py`, `historial_chat.py`, `taller.py` | Capa de datos reinventada por módulo |
| Consumidores que hacen `import kori` | `agente.py`, `desktop.py`, `desktop_bridge.py`, `desktop_web.py`, `evaluar_modelo.py`, `kori_mcp.py` | El monolito ES la interfaz: un split debe mantener esa superficie estable |

## 2. Mejoras propuestas (priorizadas)

### M1 · Registro declarativo de herramientas — 1 lugar en vez de 6
**Problema.** Añadir una herramienta hoy requiere tocar 6 sitios: módulo
standalone, handler `h_*` en `kori.py`, entrada en `catalogo_herramientas.py`
(+ binding en `manejadores`), conjuntos en `politica_permisos.py`, etiquetas en
`static/app.js`, y pruebas. Cada punto es una oportunidad de divergencia (una
etiqueta olvidada se ve como texto crudo en el chat).
**Propuesta.** Cada módulo de herramienta exporta una única especificación
(`ESPEC = {nombre, acciones, lecturas, requieren_confirmacion, etiquetas,
requeridos}`) y el núcleo deriva de ahí la entrada de catálogo, la política y
las etiquetas. `catalogo_herramientas` pasa a construirse recorriendo
especificaciones (patrón ya existente: `crear_catalogo` une módulos con
`manejadores`). Los 6 toques bajan a 2 (módulo + pruebas).
**Coste/riesgo.** Medio. Se hace herramienta por herramienta con pruebas en
verde; el catálogo resultante debe quedar byte-comparable (hay tests de
total_herramientas que lo protegen).

### M2 · Capa de datos única (`almacen.py`)
**Problema.** 12 copias de `_leer/_guardar` con semánticas ligeramente
distintas; la lección E-004 (`fsync` en `seguridad.atomico`) y el registro del
actualizador (`registro.json` con `.part` + `os.replace`) demuestran que el
patrón correcto existe pero vive repetido.
**Propuesta.** Un módulo `almacen.py` con `leer_json/ruta`, `guardar_json`,
`registro_con_ttl`, escritura atómica única y helpers para archivos
"corrupto→recuperar". Los 5 módulos migran a esa API; `seguridad.atomico`
queda como primitiva bajo ella. Beneficio colateral: un solo lugar para añadir
rotación (E-002) y métricas de disco.
**Coste/riesgo.** Bajo. Migración mecánica con las pruebas existentes.

### M3 · División de `kori.py` por el patrón strangler
**Problema.** 7.192 líneas mezclan 4 responsabilidades: transporte HTTP
(`Manejador`, 52 rutas), motor de conversación (turnos, streaming, cowork),
runtime de herramientas (`ejecutar_herramienta`, aprobaciones, bitácora) y
composición de prompts (`prompt_sistema` ~3.500). El coste aparece cada vez que
esta sesión tocó puntos dispersos (p. ej. `campos_cambiados`, validador de
config y `/api/estado` en tres zonas distintas del archivo).
**Propuesta.** Extraer en este orden, manteniendo `kori.py` como raíz de
composición que re-exporta nombres (así `import kori` sigue intacto para los 6
consumidores): 1) `configuracion.py` (CONFIG_BASE, validador, `campos_cambiados`),
2) `promptr.py` (`prompt_sistema` y reglas), 3) `registro_runtime.py`
(`ejecutar_herramienta`, `necesita_confirmacion`, `auditar`), 4)
`servidor_http.py` (`Manejador` y rutas; queda el archivo más grande pero solo
de transporte). Cada paso es un movimiento con tests en verde, no una
reescritura.
**Coste/riesgo.** Alto en tiempo, bajo en riesgo si se hace en pasos con la
suite como red (305 pruebas + 17 DOM hoy). No se toca la superficie HTTP ni el
contrato de import.

### M4 · Cliente MCP por stdio (extensión por estándar)
**Problema.** `kori_mcp.py` ya habla JSON-RPC como servidor (solo lectura).
Las herramientas externas se añaden una a una con conectores artesanales
(`conectores.py` costó ~500 líneas + 14 pruebas); el estándar del sector es
MCP y la comparativa lo confirmó en Goose/Gemini/Cline/Open WebUI/AnythingLLM.
**Propuesta.** Un cliente MCP stdio mínimo (JSON-RPC sobre subproceso, sin
dependencias): `mcp_servidores.json` declara servidores; sus herramientas se
anuncian como herramientas de Kori con acción `mcp:`. Política: perfil
`documentos` no los ve; toda llamada MCP es confirmable por defecto (nada de
auto-aprobar código ajeno). Sin red en modo Sin internet salvo stdio local.
**Coste/riesgo.** Medio-alto. Diseño primero; PoC con un servidor MCP de
prueba en el repo. Es la mejora con mayor apalancamiento para crecer sin
escribir conectores.

### M5 · Sandbox del sistema operativo para comandos (brecha #1)
**Problema.** Los comandos aprobados corren con los permisos del usuario; no
hay aislamiento (todo agente serio de 2026 lo tiene: Codex CLI, Open
Interpreter con Seatbelt/bubblewrap/Job Objects).
**Propuesta.** `ejecutor.py` con dos fases: (1) **solo lectura garantizada**
para herramientas de diagnóstico (Job Objects con límites + token restringido
vía `ctypes`, stdlib puro en Windows); (2) `workspace-write` para el taller y
Git (escritura solo dentro del proyecto activo). Las aprobaciones siguen
siendo necesarias: sandbox y permiso son controles distintos. `riesgos_comandos`
ya clasifica — el executor declara qué nivel exige cada herramienta.
**Coste/riesgo.** Alto. Requiere diseño y pruebas en Windows real (VM); se
entrega tras un documento de diseño propio. No emular sandbox casero que dé
falsa seguridad: si el nivel no se puede garantizar, se declara sin aislamiento
(mismo mensaje honesto que el actualizador).

### M6 · Modo intermedio por riesgo (`smart_approve`)
**Problema.** `politica_permisos` hoy es binario por perfil; el término medio
de Goose (aprobar automáticamente lo de bajo riesgo, preguntar lo demás) no
existe y la cadena de `if`s por herramienta ya muestra la presión.
**Propuesta.** Con M1 hecho: `lecturas` se auto-aprueba, mutaciones con
`riesgos_comandos` bajo puntaje umbral se aprueban con aviso en el chat (y
quedan en bitácora igual), el resto pide ficha. Configurable por perfil; el
modo `lectura` no cambia nunca.
**Coste/riesgo.** Bajo-medio. Es la mejora de UX de control más barata.

### M7 · Observabilidad desde la bitácora
**Propuesta.** `python kori.py --bitacora-resumen` y una tarjeta en
Diagnóstico: herramientas más usadas, tasa de rechazos, errores por acción,
latencia media — todo derivado de la bitácora encadenada sin nueva
infraestructura. Refuerza la ventaja diferencial (auditoría) y ayuda a detectar
picos de error tras releases.
**Coste/riesgo.** Bajo.

### M8 · Docker como canal de despliegue y nivel L0 de aislamiento *(agregado el 27-dic; implementado)*
**Problema.** Kori tenía dos vías de instalación (código y instalador
Windows), ambas locales al equipo; no había camino para servidores caseros,
Linux/NAS ni separación del entorno de ejecución. Además, la brecha de sandbox
(M5) no tenía ningún nivel de aislamiento disponible a corto plazo.
**Propuesta (ya en el repo).** Canal Docker **adicional**, no sustituto de las
vías nativas:
- `Dockerfile` (`python:3.12-slim`, sin dependencias, usuario no-root,
  healthcheck por socket, `KORI_DATA=/app/data`), `.dockerignore` que excluye
  estado y entorno, `compose.yaml` con guardas y `DOCKER.md` en español.
- **Seguridad sin cambios de diseño**: el contenedor usa el modo remoto que ya
  existía (`KORI_HOST=0.0.0.0` exige `KORI_PERMITIR_REMOTO=1` +
  `KORI_CLAVE_REMOTA`, guardado en `.env`) — el proxy de Docker hace que las
  conexiones no sean loopback y la política del proyecto ya obligaba a clave
  para bind 0.0.0.0. Capa Basic + token + bitácora.
- **Actualizaciones por imagen**: `KORI_SIN_ACTUALIZACIONES=1` dentro del
  contenedor — el actualizador de archivos no debe reescribir código que
  gestiona la imagen; actualizar = `docker compose up -d --build`.
- **Aislamiento L0**: el contenedor limita sistema de archivos (solo el
  volumen `data`) y red — es el primer nivel de la escalera de M5, gratis y
  multiplataforma; M5 sigue siendo necesario para el aislamiento por acción en
  Windows nativo.
- **Detalle resuelto**: Spotify en contenedor — `conectores._bind_host()` con
  `KORI_SPOTIFY_BIND=0.0.0.0` permite que el callback atraviese el proxy
  (puerto 8788 publicado); puntero/OCR/dictado documentados como no disponibles
  (son funciones de escritorio).
- **CI**: trabajo `docker` que valida `compose config` y **compila la imagen**
  en cada PR; pruebas estructurales en `tests/test_docker.py`.
**Coste/riesgo.** Bajo — no toca la interfaz ni la seguridad del núcleo; el
único cambio de código fue el bind configurable de Spotify (con prueba).

## 3. Orden sugerido (sprints)

**Estado de ejecución (28-dic-2026):** Sprint 1 (E-001 foco en Rechazar,
E-002 rotación de bitácora con empalme verificable, E-003 token no-ASCII →
403 limpio, E-004 fsync), M2 (`almacen.py` + migración de `kori`,
`espacio.py`, `conectores.py`, `actualizaciones.py`), **M1 con los tres
pilotos** (`espacio_trabajo`, `spotify_control`, `taller_informes`: cada
módulo exporta `ESPEC` y catálogo, política e interfaz derivan de ahí) y
**Sprint 5: M6 + M7** (M6 `auto_aprobar_bajo_riesgo`: decisión en
`kori.auto_aprobable` — solo comandos sin riesgos reconocidos y perfil
Desarrollo, con aviso en el chat, toggle en Permisos y entrada
`auto_aprobada` en bitácora; M7 `bitacora.resumen()`: agrega activa +
rotaciones con rechazos/errores/auto-aprobaciones, expuesto en
`GET /api/bitacora/resumen` y `python kori.py --bitacora-resumen`;
tarjeta con los agregados en el diálogo Diagnóstico, consulta a mano) y **M3
completo en 4 pasos** (kori.py: 7192 → 5710 líneas): 1) `configuracion.py`
(CONFIG_BASE, mezclar, preferencias de respuesta; reexport por identidad),
2) `promptr.py` (`prompt_sistema` con inyección de dependencias), 3)
`registro_runtime.py` (validar_argumentos, necesita_confirmacion, auditar,
ejecutar_herramienta con guardas y telemetría inyectadas), 4)
`servidor_http.py` (CuerpoGrande + Manejador, 265 referencias resueltas a
`kori.X` en tiempo de llamada; `import kori` y `python kori.py` intactos
con guard `sys.modules` en `__main__`). **Sprint 6: rollout Docker** (job `imagen` en el workflow de release:
compila en cada etiqueta, humo del contenedor con la política remota y
verificación del token de sesión, publica `Kori-imagen-docker-vX.Y.Z.tar.gz`
como asset y la imagen en GHCR; `compose.yaml` acepta
`KORI_IMAGEN=ghcr.io/kryodevs/kori:vX.Y.Z` para arrancar sin compilar). **Sprint 7 · M4
completo**: diseño y PoC del cliente MCP stdio (`mcp_cliente.py` sin
dependencias, timeout por petición que mata al hijo colgado) + integración al
catálogo (`mcp_runtime.py`, `data/mcp_servidores.json` validado sin bloquear el
arranque, herramientas `mcp_<servidor>_<herramienta>` siempre confirmables,
solo perfil Desarrollo, respuestas truncadas como datos, ficha con servidor y
comando, `/api/mcp` y sección en Ajustes). **Sprint 8 · M5 paso 1**: diseño y PoC del
sandbox (`M5_SANDBOX_DISENO.md`, `ejecutor.py` stdlib puro): niveles
declarados sin humo — recursos (Job Object con ctypes en Windows,
setsid+rlimits en POSIX), solo lectura por kernel con Landlock en Linux
(regla `/` de lectura y carpeta de workspace como única escribible),
árbol de procesos que muere entero al timeout o al apagar, degradación
honesta (estricto niega; no estricto avisa). **Paso 2 (integrado)**:
`h_ejecutar_comando` y `_ps_fijo` corren por el ejecutor con
`nivel_sugerido` (lecturas puras → solo lectura por kernel en Linux;
git-mutación con proyecto → workspace; el resto → recursos), línea
«Aislamiento» honesta en cada respuesta, timeout que mata el árbol
completo, evento `sandbox_aplicado` en bitácora y tarjeta del nivel
disponible en «Permisos y herramientas». La fase Windows avanzada
(token restringido) tiene documento de diseño propio
(`M5_FASE_WINDOWS_DISENO.md`) y queda a la espera de VM de pruebas —
sin código a ciegas.
Además el **actualizador consultó
en vivo**: el panel pide a GitHub Releases solo cuando la caché está vacía
o vencida (>6 h), con guarda de 60 s y frescura visible
(`consulta_edad_s`).
Divergencia histórica documentada en la prueba de M1: `'descargar'` está en
lecturas del taller pero no en su enum (el esquema la rechaza antes).
`historial_chat.py` sigue en kori (sus llamadas viven en el motor de chat;
migrarlo requeriría inyectar el estado de conversación: paso futuro).

| Sprint | Contenido | Por qué ese orden |
| --- | --- | --- |
| 1 | Deuda de la auditoría: E-001 (foco en Rechazar), E-002 (rotación bitácora), E-003 (token no-ASCII), E-004 (`fsync`) | Barato, cierra riesgos conocidos antes de mover estructura |
| 2 | M2 `almacen.py` + migración de los 5 módulos | Prepara el terreno: menos código duplicado que mover en M3 |
| 3 | M1 registro declarativo (2–3 herramientas piloto: `espacio_trabajo`, `spotify_control`, `taller_informes`) | Reduce la superficie que M3 tendrá que mover |
| 4 | M3 división de `kori.py` (pasos 1→4) | Con catálogo y datos ya ordenados, el split es mecánico |
| 5 | M6 `smart_approve` + M7 observabilidad | Ganancia de UX inmediata sobre la nueva estructura |
| 6 | M8 Docker: rollout (documentación, imagen publicada en GitHub Releases/registry, healthchecks finos) | Canal operativo y CI ya en verde; falta publicar la imagen y automatizarla en el workflow de release |
| 7 | M4 cliente MCP (diseño → PoC → integración) | Extensión por estándar cuando el runtime ya es estable |
| 8 | M5 sandbox (documento de diseño → PoC read-only → workspace-write) | La más valiosa y la más cara; el contenedor (M8) ya da el nivel L0 mientras tanto |

## 4. Qué NO hacer (y por qué)

- **Framework web/frontend**: `app.js` vanilla con `el()` funciona y las 17
  suites DOM lo cubren; un framework rompería "solo stdlib" y el modelo de
  CSP `connect-src 'self'` actual.
- **Multiusuario/SSO**: contradice el modelo single-user local (Open WebUI es
  el contraejemplo de complejidad).
- **Base de datos embebida (SQLite) para todo**: la capa JSON+atómico con
  respaldos es suficiente a la escala de un usuario; si algo pide índice (RAG)
  es un módulo aparte, no una migración global.
- **Marketplace de skills ejecutables**: el patrón AnythingLLM de código
  arbitrario de terceros contradice la filosofía auditada de Kori.
- **Reescrituras totales**: la lección de Open Interpreter (reescrito dos
  veces) y de Roo Code (archivado) es evolucionar con compatibilidad, como
  propone M3.

## 5. Primer paso concreto si se aprueba

Sprint 1 + M2 son ~1 semana de trabajo combinado y no cambian ninguna interfaz
externa: todo se verifica con la suite actual (305 pruebas + 17 DOM + CI
Windows en verde con el PR del keyring). Docker (M8) ya está integrado al
trunk con este commit; su rollout de sprint 6 es publicar la imagen compilada
como asset de release y añadirla al workflow `release.yml`.
