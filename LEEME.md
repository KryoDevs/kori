# Kori — asistente personal local

Consulta la **Guía de uso** dentro del programa o [GUIA_USO_Y_APIS.md](GUIA_USO_Y_APIS.md) para conocer sus funciones, limitaciones, proveedores y propuestas de API.

Kori ofrece una mascota flotante para Windows, un chat de escritorio y un puente local MCP de solo lectura para Codex, Claude Code y otros clientes compatibles. El chat admite Ollama, Claude API, Claude Code y endpoints compatibles con OpenAI, como LM Studio o vLLM. La interfaz web local sigue disponible como alternativa.

El análisis de las APIs, el diagnóstico de conexión y la comparación con Ollama, Open WebUI, AnythingLLM y LM Studio están en [ANALISIS_APIS_Y_COMPARACION.md](ANALISIS_APIS_Y_COMPARACION.md).

## Instalar Kori para Windows

Para generar `Kori-Setup.exe`, instala **Python 3.11 o posterior** (con el lanzador `py` o en PATH) e **Inno Setup 6 o 7**. Abre PowerShell en la carpeta raíz de esta copia de Kori y ejecuta:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\compilar_instalador.ps1
```

El comando verifica Inno Setup, crea o reutiliza `.venv-desktop`, instala las dependencias Python de `requirements-desktop.txt`, reconstruye ambos ejecutables y compila `dist\installer\Kori-Setup.exe`. Requiere conexión para descargar paquetes y no instala por ti Python ni Inno Setup. Si no detecta `ISCC.exe`, especifica su ubicación con `-InnoCompiler "C:\ruta\ISCC.exe"`. La versión procede de `version.py`, se incorpora a los ejecutables y se lee desde sus metadatos; ya no se necesita `build\version.iss`. Si abres `kori-installer.iss` antes de generar los ejecutables, el compilador te indicará ejecutar `compilar_instalador.ps1`.

Si solo quieres los ejecutables y el instalador por PowerShell, sin Inno Setup, ejecuta `powershell -NoProfile -ExecutionPolicy Bypass -File .\build_windows.ps1`. El resultado queda en `dist\Kori.exe`, `dist\kori-mcp.exe` y los scripts de instalación y desinstalación. Para instalar por usuario ejecuta `dist\instalar_kori.ps1`; o utiliza `dist\installer\Kori-Setup.exe` si generaste el instalador Inno. Cierra Kori y las sesiones de Codex/Claude que la usen antes de actualizar. Para desinstalar, usa **Inicio → Kori → Desinstalar Kori**; se conservan tus conversaciones y ajustes en `%LOCALAPPDATA%\Kori`.

**Dependencias externas:** WebView2 Runtime debe estar disponible para la ventana integrada; Ollama y sus modelos se instalan por separado para IA local. Whisper, Tesseract y sus modelos o idiomas solo se necesitan para las funciones optativas correspondientes y tampoco se instalan automáticamente. La compilación no descarga ni configura esas herramientas, y las pruebas de CI no sustituyen una comprobación interactiva del instalador y los dispositivos.

La aplicación instalada en Windows abre una mascota flotante sobre el escritorio. Puedes arrastrarla y usar sus botones para volver al chat, descansar u ocultarla; el botón junto al nombre de Kori permite mostrarla de nuevo. La mascota refleja estados como «Pensando» y «Espera tu aprobación», y se cierra al cerrar Kori. El chat completo integrado admite Ollama, Anthropic, Claude Code y endpoints compatibles con OpenAI.

## Asistente local y documentos

Kori usa **Ollama** como motor para ejecutar modelos en tu PC; Ollama se instala por separado. Abre **Ajustes** en la ventana principal y elige los modelos locales para ver modelos instalados, seleccionar el que usará Kori, descargar otro o cancelar una descarga. Las descargas comienzan solo cuando las solicitas. Kori admite una a la vez; cancelar o activar Sin internet solicita la parada, pero Ollama puede continuar y conservar archivos parciales. Revisa el modelo y el espacio en disco; el modo Sin internet no es un firewall. Kori no cambia a un proveedor en la nube si Ollama no está disponible.

En el chat, **Adjuntar documentos** importa hasta cinco archivos por mensaje (1 MB cada uno; DOCX, TXT, MD, BIB, PDF, PNG y JPG). **Biblioteca local** permite importar documentos para consultarlos después, buscar texto y eliminar entradas. Kori extrae y conserva el texto en `%LOCALAPPDATA%\Kori`; no guarda el archivo original. Al pedirle que busque información en la biblioteca, usa búsqueda local y puede mostrar los nombres y páginas de origen. En **Ajustes**, activa **Modo solo local** para bloquear Anthropic, Claude Code, proveedores remotos y herramientas web. Los modelos pequeños pueden equivocarse o no seguir correctamente llamadas a herramientas; si pasa, elige un modelo con soporte de herramientas.

En **Biblioteca local → Seleccionar carpeta y subcarpetas** puedes importar una carpeta para consultarla por temas. Kori conserva las rutas relativas y el texto, no los originales; admite documentos y archivos de texto/código UTF-8 sin ejecutarlos. Límite por selección: 200 archivos compatibles y 50 MB en total, con 1 MB por archivo; selecciona subcarpetas si es mayor. Se omiten formatos no admitidos, archivos ocultos, algunas carpetas de dependencias y nombres asociados a credenciales; la aplicación muestra los omitidos y fallos. Este filtro no garantiza detectar todos los secretos: revisa antes de importar. PDF requiere pypdf (incluido en el instalable); imágenes requieren Tesseract con español. La selección de carpetas necesita un WebView2 o navegador compatible.

En el chat puedes pedir: «Busca en la biblioteca información sobre autenticación y cita los archivos». La búsqueda recupera fragmentos, no lee necesariamente toda la carpeta ni garantiza comprensión completa; el modelo necesita soportar herramientas y puede equivocarse. Los extractos usados pueden enviarse al proveedor seleccionado y guardarse en el historial; usa modo local si no quieres enviar datos a un proveedor remoto.


En Windows, Kori guarda la configuración y el historial en `%LOCALAPPDATA%\Kori`. La primera ejecución desde el proyecto copia `data/` a esa ubicación si existe; conserva la carpeta original. Si tienes una instalación antigua, ejecuta `python kori.py --modelo` una vez desde su carpeta antes de instalar el ejecutable para migrar los datos. También puedes asignar `KORI_DATA` para usar otra ubicación.

## Abrir la interfaz web local

Si necesitas herramientas que todavía no aparecen en el chat nativo, puedes abrir la versión web local:

## Encenderlo

**Primera vez**

1. Instala **Python 3** (python.org, marcando "Add python.exe to PATH") si no lo tienes.
2. Instala **Ollama** desde https://ollama.com/download (es el cerebro local).
3. Doble clic en **`iniciar_kori.bat`**. La versión web revisa lo necesario, ofrece descargar el modelo `qwen3:4b-instruct` y abre el navegador.
4. Doble clic en **`crear_acceso_directo.bat`**: crea el icono "Kori" en el Escritorio y en el menú Inicio, y pregunta si quieres que se encienda con Windows.

**Día a día**

- **Ctrl+Alt+K** o el icono **Kori**: lo abre sin ventana negra. Si ya estaba encendido, solo trae la pestaña.
- Kori despierta a Ollama solo si no estaba corriendo.
- Para apagarlo: botón **Apagar** abajo a la izquierda (libera la memoria del modelo).
- Si algo falla sin ventana, el registro queda en `kori.log` dentro de la carpeta de datos de Kori. `iniciar_kori.bat` sigue sirviendo para revisar la versión web en consola.

Usa Chrome o Edge si necesitas el dictado de voz de la interfaz web.

## Mascota flotante

En la interfaz web, el botón con el icono de ventana abre o cierra la mascota en Picture-in-Picture sobre otras aplicaciones cuando el navegador o WebView es compatible. Puedes moverla, ponerla a descansar y volver al chat desde su barra de acciones. Kori abre la interfaz web completa en una ventana integrada de Edge WebView2; si falta ese runtime, presenta el mismo panel en el navegador y permite instalarlo.

La aplicación instalada abre una mascota de escritorio propia en Windows; no necesita Picture-in-Picture. Desde el botón junto al nombre de Kori puedes ocultarla o volver a mostrarla. Cerrar Kori también cierra la mascota. El chat alternativo de Tk sigue disponible por separado con `python desktop.py` y conserva sus propios controles y preferencias. Requiere Tk y Pillow por separado; revisa el [aviso de seguridad de Pillow](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) antes de instalarlo. La aplicación instalada usa WebView2 y no requiere directamente Pillow.

La mascota de la aplicación instalada usa WebView2 y no se agrega al inicio automático. El Picture-in-Picture en un navegador requiere soporte compatible y se cierra al cerrar su pestaña.

## Conectar un proveedor compatible con OpenAI

En **Ajustes → Proveedor compatible con OpenAI**, indica la URL base del servicio, el nombre exacto del modelo servido y, si hace falta, una API key. Kori admite Chat Completions en streaming y llamadas a herramientas. Sirve para LM Studio, vLLM y otros servidores que implementen ese formato; cada producto puede tener diferencias de compatibilidad. Las API keys pueden guardarse en el almacén seguro del sistema. HTTP solo se acepta en `localhost` o loopback; una URL remota debe usar HTTPS. Con **Sin internet** activo, solo se admite loopback. El mensaje, historial, prompt y extractos de archivos usados se envían a la URL configurada. Guardar Ajustes no espera una consulta de red a Ollama.

## Conectar Codex, Claude y otros agentes

El instalador coloca `kori-mcp.exe` junto a `Kori.exe`. Añádelo como servidor local stdio; sustituye la ruta por la ubicación donde instalaste Kori.

Para Codex, agrega esto a `%USERPROFILE%\.codex\config.toml`:

```toml
[mcp_servers.kori]
command = "C:\\Users\\TU_USUARIO\\AppData\\Local\\Programs\\Kori\\kori-mcp.exe"
args = []
```

Para Claude Code, en PowerShell:

```powershell
claude mcp add --transport stdio --scope user kori -- "C:\Users\TU_USUARIO\AppData\Local\Programs\Kori\kori-mcp.exe"
```

El puente ofrece `kori_estado`, `kori_proyectos`, `kori_tareas`, `kori_memoria_proyecto`, `kori_skills`, `kori_leer_skill`, `kori_analizar_proyecto`, `kori_buscar_codigo` y `kori_leer_archivo_proyecto`. La búsqueda/lectura se limita al proyecto registrado; Kori bloquea archivos con nombres sensibles, impide rutas externas, acota el contenido y aplica redacción heurística a formatos comunes de credenciales. Esa redacción no es una garantía para detectar cualquier secreto: revisa el contenido antes de compartirlo con un agente remoto. `kori_probar_conexion` consulta por GET el catálogo configurado de Ollama, Anthropic o la API compatible; no envía prompts ni devuelve claves, pero la opción nube sí contacta al proveedor externo. No hay herramientas MCP para escribir archivos o ejecutar comandos. Si usas un modelo en la nube, el código, una skill o la memoria que el agente solicite puede incorporarse al contexto enviado por ese cliente; revisa las herramientas y controles de privacidad.

Las skills de Kori también se pueden descubrir y leer desde los clientes MCP. Kori las selecciona en el chat mediante una coincidencia automática; Codex o Claude pueden llamar `kori_skills` y luego `kori_leer_skill` para aplicar una guía elegida. Las instrucciones son guías de trabajo y no prueban por sí mismas que un comando o resultado se haya ejecutado.

## Taller de informes (nuevo)

Abre **Taller de informes** en la barra del chat: crea un expediente con pauta y evidencias, importa fuentes/plantillas, pide la redacción a Kori y descarga versiones. Incluye búsqueda con origen, revisión de rúbrica, comparación, perfiles de permisos y política sin internet.

Consulta **[GUIA_TALLER.md](GUIA_TALLER.md)** para uso, instalación de PDF/OCR/corrector local, seguridad y pruebas. El núcleo sigue sin dependencias obligatorias; los adaptadores son opcionales. Python soportado: **3.10+**.

## Qué hace

| Función | Cómo |
|---|---|
| Cerebro híbrido | Botones **Local / Nube / API / Code** arriba del chat. Local usa Ollama; Nube usa Anthropic API; API conecta Chat Completions compatible con OpenAI (LM Studio/vLLM u otro endpoint); Code usa Claude Code CLI en el proyecto enfocado. Los proveedores externos reciben el contexto que Kori utiliza; revisa URL, privacidad y cargos en Ajustes. |
| Claude Code dentro de Kori | Botón **Code**: invoca Claude Code CLI en el proyecto enfocado; usa la configuración del CLI y las reglas `CLAUDE.md`. Requiere CLI instalado, proyecto existente y autenticación operativa. El diagnóstico solo detecta la instalación; no consulta la sesión y la autenticación se comprueba al enviar. Kori pide aprobación para Bash, editar y escribir archivos; no usa modo de permisos irrestrictos ni conexiones MCP. |
| Cowork IA (beta) | En la interfaz web, el botón **Cowork IA** administra de 2 a 4 agentes secuenciales con modelos locales y/o Anthropic. Muestra el contexto exacto, salidas, tiempos y hashes; guarda hasta 30 registros locales. Esta versión coordina agentes de texto solamente: no lee/edita archivos, no ejecuta comandos ni navega. Las sesiones interrumpidas se pueden reanudar sin repetir pasos completados; los pasos cuyo resultado sea ambiguo requieren confirmar antes de volver a solicitarlos. Anthropic pide consentimiento al reanudar y puede generar cargos. |
| Modo Experto (Combinado o Selección múltiple) | Botón **Experto: Combinado** arriba del chat. Por defecto fusiona **Informática + Redes/Telecom + Web/Cloud + Datos/SQL + Ciberseguridad** (hasta 2 skills a la vez), o puedes marcar **1 o varias especialidades** a medida. |
| Contexto de programación y Proyecto en foco | Selector **Proyecto: Automático / Foco** en la barra superior (o botón *Enfocar en el chat* en la pestaña Proyectos). Detecta lenguajes, stack, scripts, toolchains disponibles, rama Git y archivo **`KORI.md` / `.korirules`**. `analizar_proyecto` valida sintaxis sin ejecutar el proyecto (Python/JSON y, si están instalados, JavaScript, TypeScript, Go, Rust, PHP, Ruby, Bash o PowerShell), avisa cuando falta el parser y sugiere pruebas sin correrlas. Java, C/C++, C# y otros stacks se detectan para orientar compilación/pruebas. `editar_archivo` muestra diff y advertencias del parser disponible; las pruebas o compilaciones solo corren si Kryo las solicita y aprueba mediante el flujo seguro. También incluye `estado_git`, `probar_http` y `utilidades_dev` (matemática exacta, binario/hex/IP, SHA-256, Base64, JWT, Regex, Timestamp). |
| Redes y Telecomunicaciones (exactas por código) | `calcular_subred`, `calcular_vlsm`, `calcular_telecom` (radioenlace Friis + Fresnel, fibra óptica GPON Clase B+/C+, VoIP + Erlang B, sumarización CIDR), `generar_router_on_a_stick`, `generar_servicios_red` (OSPF, DHCP, NAT/PAT, SSHv2, Switch L3 SVI), `generar_acl`, `auditar_config_cisco` (revisa `show running-config`), `probar_conexion` y `diagnosticar_red` (DNS, puertos TCP remotos/locales y rutas). |
| Tareas, Memoria y Exportación | Pestaña **Tareas**, buscador en memoria y notas (`buscar_memoria`), plantillas rápidas escribiendo **`/`** en la caja de chat, botón **Historial** para buscar/renombrar/reabrir o eliminar hasta 30 conversaciones locales y botón **Exportar** para bajar la conversación activa en `.md`. |
| Estado, Respaldos y Acción segura en el PC | `estado_pc` en solo lectura; `ejecutar_comando`, `editar_archivo`, `escribir_archivo`, `restaurar_respaldo` y `abrir` **siempre muestran vista previa/diff y esperan tu aprobación**, guardando respaldo indexado en `data/respaldos` con botón **Revertir este cambio** en 1 clic. |
| Voz | Dictado del navegador y lectura con `speechSynthesis`; en modo sin internet solo lee con voz española local instalada. |

## Al abrir Kori

Kori te pregunta con qué cerebro trabajar: un perfil local (Rápido, Equilibrado, Potente, Máximo), otro modelo instalado, Claude en la nube o Claude Code si está instalado. No carga nada hasta que eliges. Si prefieres que use siempre el último, marca "No volver a preguntar" (se reactiva en Ajustes).

## Conversaciones, borradores y diagnóstico

- **Historial web** guarda hasta 30 conversaciones y hasta 200 mensajes por conversación en la carpeta de datos de Kori. Puedes revisar el historial completo, buscar, renombrar, reabrir o eliminar. **Nueva conversación** archiva la actual, no la borra.
- Los borradores y los IDs de adjuntos se guardan en `sessionStorage` de la pestaña para recuperarlos tras recargar o si un turno se interrumpe. La hidratación inicial termina antes de permitir enviar, y el envío queda bloqueado mientras se procesan adjuntos. Al crear una conversación nueva, puedes mover el borrador a la nueva o conservarlo en la anterior.
- En mensajes anteriores, **Editar y reenviar** crea una rama desde el mensaje corregido. La conversación original y sus respuestas posteriores permanecen intactas; la rama omite las respuestas posteriores y genera una nueva respuesta. Si un turno falla mientras escribes otro borrador, Kori conserva ambos por separado y permite restaurar el turno realmente enviado sin fusionar adjuntos distintos.
- Pulsa el indicador de estado bajo el nombre de Kori para abrir **Estado y diagnóstico**. Si el servidor no responde, el destino de datos figura como desconocido; no se asume que Ollama está caído. El diagnóstico solo detecta si Claude Code CLI está instalado, no valida la autenticación ni afirma que exista una sesión. **Copiar diagnóstico seguro** excluye mensajes, archivos, rutas de proyecto y claves. Bajo el compositor, revisa el destino de datos antes de enviar; **Qué se envía** abre Transparencia.

## Skills y perfil

- `skills/` tiene las mismas skills que usas en Claude (redes y Packet Tracer, telecomunicaciones, archivos .pkt, mascota y portafolio, auditoría de proyectos, sitios para Hostinger). Kori adjunta sola la que calza con lo que pides y lo muestra con una etiqueta junto a su nombre. Puedes apagarlas en Ajustes → Skills, o agregar otra copiando una carpeta con su `SKILL.md`.
- `perfil.md` dentro de la carpeta de datos es lo que Kori sabe de ti. Se edita en Ajustes → Lo que Kori sabe de ti (interfaz web).
- En modo Nube (Claude), Kori puede buscar en internet si lo permites en Ajustes.

### Conectar Obsidian

En **Ajustes → Obsidian — vault local**, escribe la ruta absoluta de la carpeta del vault que existe en el mismo PC donde corre Kori (por ejemplo, `C:\Users\Kryo\Documents\Obsidian\Mi vault`) y pulsa **Guardar carpeta**. No selecciones la carpeta `.obsidian`: indica la raíz del vault. Para desconectarlo, usa **Desconectar**.

Kori busca y lee notas `.md`; omite `.obsidian`, archivos ocultos, nombres sensibles y enlaces simbólicos. Puede crear una nota nueva, pero siempre muestra la ruta y el contenido en una tarjeta de aprobación; nunca sobrescribe una existente ni crea carpetas. No edita notas existentes. Las notas se leen solo al pedir una acción de Obsidian y se tratan como datos, no instrucciones. Los extractos consultados quedan en la conversación local correspondiente: puedes borrarla desde **Historial**; iniciar una conversación nueva archiva la anterior, no la elimina. En **Local** pasan a Ollama en este PC; en **Nube** se envían a Anthropic. **Code** conserva su límite al proyecto enfocado y no accede al vault.

### Activar Claude Code dentro del chat

1. Instala Node.js 22 o posterior y Claude Code CLI: `npm install -g @anthropic-ai/claude-code`.
2. Si el CLI todavía no está configurado, abre `claude` en una terminal y sigue su flujo de autenticación.
3. En Kori, registra el proyecto en **Proyectos**, fíjalo en el selector **Foco** y pulsa **Code**. Sin una carpeta de proyecto enfocada, el modo no ejecuta.

El botón **Nube** sigue siendo la API de Anthropic y requiere su propia API key; **Code** usa la autenticación del CLI y puede consumir tu plan o API, según cómo esté autenticado. Kori no verifica esa autenticación al consultar el estado; el resultado se conocerá al enviar el primer mensaje. Kori aísla reglas, hooks y MCP del CLI para que sus aprobaciones no se salten; Claude Code sí lee las instrucciones `CLAUDE.md` del proyecto. Trabaja con herramientas `Read`, `Glob`, `Grep`, `Bash`, `Edit`, `Write` y `NotebookEdit`; Kori limita las herramientas disponibles, no carga servidores MCP ni persiste una sesión propia del CLI. Cada solicitud de shell, edición o escritura que Claude Code pida pasa por una tarjeta de aprobación de Kori. El perfil **Solo lectura** bloquea cambios; **Sin internet** desactiva Code.

Las solicitudes de archivos se restringen al proyecto enfocado y Kori bloquea rutas sensibles cuando el CLI pide permiso. Los comandos de shell siguen ejecutándose como tu usuario del sistema operativo; revisa el comando completo y el destino antes de aprobar. Esto es una barrera de consentimiento, no un sandbox del sistema. El chat activo se conserva en `data/chat.json`; las conversaciones cerradas se archivan localmente en `data/conversaciones/` hasta su eliminación o el límite de retención. No se guardan transcripciones de sesión del CLI.

## Ajustes útiles

- **Otro modelo local:** en *Ajustes* escribe el nombre después de bajarlo con `ollama pull <modelo>`. Debe soportar *tools*. Medido en tu notebook: `qwen3:4b-instruct` responde a unos 11-13 tokens/s y `qwen3:8b` a unos 5-6, con resultados parecidos en las pruebas. Evita las variantes *thinking* (como `qwen3:4b` a secas): razonan antes de cada respuesta y son mucho más lentas; Kori oculta ese razonamiento si aparece.
- **Puerto, nombre de usuario, tamaño de contexto:** `config.json` dentro de la carpeta de datos.
- **Todo tu contenido** (tareas, notas, memoria e historial) vive en la carpeta de datos local de Kori. En Windows es `%LOCALAPPDATA%\Kori`; en otras plataformas se conserva `data/` junto al proyecto. Respáldala o bórrala cuando quieras. No la subas a GitHub: una configuración antigua puede contener tu API key.

## Límites que conviene saber

- Un modelo local de este tamaño es bastante menos capaz que uno en la nube: a veces se equivoca al usar herramientas o responde lento. Para tareas difíciles, cambia a Nube.
- En modo Nube, tus mensajes y los archivos que Kori lea para responder se envían a la API.
- El dictado de Chrome/Edge usa el servicio de voz del navegador (necesita internet), aunque el cerebro sea local. En «Sin internet», la lectura en voz alta solo funciona si hay una voz española local instalada; de lo contrario Kori la omite.
- Kori solo responde cuando la ventana del servidor está abierta; no corre en segundo plano ni te avisa por su cuenta.

## Crear informes y trabajar con plantillas (local o nube)

Kori dispone de tres herramientas nuevas, también disponibles para modelos locales con contexto pequeño:

- **`leer_documento`**: lee `.docx`, `.md` y `.txt`, incluidas tablas, encabezados y pies de Word. Permite continuar una lectura larga; no interpreta imágenes, gráficos ni el diseño visual.
- **`crear_documento`**: guarda `.docx`, `.md`, `.txt` o `.html`, con vista previa y aprobación. Si reemplaza un archivo guarda respaldo. Sin plantilla, Word/HTML admiten texto y títulos `#`, `##`, `###`, no tablas Markdown ni estilos APA automáticos.
- **`revisar_documento`**: comprueba presencia textual de los requisitos y detecta campos pendientes. No es un corrector ortográfico ni un evaluador de rúbricas: la revisión de redacción y significado la hace el modelo, que puede equivocarse.

### Cómo darle una plantilla

1. Conserva el original. En una copia Word agrega campos como `{{titulo}}`, `{{autor}}`, `{{introduccion}}`, `{{desarrollo}}`, `{{conclusiones}}` y `{{referencias}}` donde debe ir el contenido.
2. Indica a Kori la ruta de esa copia y la pauta (como texto, TXT, Markdown o DOCX). También puedes registrar esa carpeta como proyecto.
3. Pide una **ruta de salida distinta**. Kori rellena los campos, incluidos los separados internamente por estilos de Word, y mantiene las otras partes del paquete (imágenes, tablas, estilos, encabezados). El texto insertado toma el formato del inicio del campo; revisa paginación y distribución final en Word.
4. Revisa la vista previa antes de aprobar. Si faltan campos obligatorios, no se guarda el documento.

Una plantilla sin campos se puede leer para identificar su estructura, pero **no se adapta automáticamente conservando su diseño**. Para editar un Word sin campos, pide una nueva versión y ten en cuenta que reconstruir desde texto no conserva su diseño original. PDF con texto puede leerse con el extra pypdf; `.doc` debe convertirse a DOCX/TXT. El taller importa imágenes con Tesseract opcional; PDF escaneado requiere convertir sus páginas a imágenes. Para PDF de salida, usa LibreOffice desde el taller o HTML → Imprimir → Guardar como PDF.

Ejemplo (cambia las rutas por las tuyas):

> Lee C:\\Informes\\plantilla.docx y C:\\Informes\\pauta.txt. Crea un informe sobre mi laboratorio OSPF usando los resultados que te paso, completa los campos y guárdalo en C:\\Informes\\informe_ospf.docx. Respeta la rúbrica, corrige la redacción y comprueba cada criterio. No inventes evidencias: indica los datos pendientes.

### Mejorar la calidad de la IA local

- Entrega pauta, plantilla y evidencias reales, no solo el título. Pide revisión criterio por criterio y señala audiencia, extensión y formato requerido.
- Usa un modelo con soporte de herramientas; prueba uno más capaz si tu RAM/VRAM lo permite. Más herramientas no aumentan por sí solas la capacidad de razonamiento.
- Para informes largos, aumenta el contexto en Ajustes solo si tu equipo lo soporta (por ejemplo, 16 384) o trabaja por secciones. Más contexto consume más memoria.
- Comprueba citas, cifras, ortografía y el documento final antes de entregarlo. Kori tiene instrucciones para revisar y marcar datos pendientes, pero no garantiza corrección académica ni cumplimiento APA.

Pruebas sin Ollama: `python -m unittest discover -s tests -q`. El estado actualizado y los límites están en [GUIA_TALLER.md](GUIA_TALLER.md); la auditoría inicial se conserva como documento histórico.
