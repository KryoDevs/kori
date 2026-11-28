# Kori — asistente personal local

Kori corre en tu PC como una app web local (`http://127.0.0.1:8765`). No instala nada más que lo que tú decidas y solo escucha en tu propio equipo.

## Encenderlo

**Primera vez**

1. Instala **Python 3** (python.org, marcando "Add python.exe to PATH") si no lo tienes.
2. Instala **Ollama** desde https://ollama.com/download (es el cerebro local).
3. Doble clic en **`iniciar_kori.bat`**. Revisa todo, ofrece descargar el modelo `qwen3:4b-instruct` (unos 2,5 GB) y abre Kori.
4. Doble clic en **`crear_acceso_directo.bat`**: crea el icono "Kori" en el Escritorio y en el menú Inicio, y pregunta si quieres que se encienda con Windows.

**Día a día**

- **Ctrl+Alt+K** o el icono **Kori**: lo abre sin ventana negra. Si ya estaba encendido, solo trae la pestaña.
- Kori despierta a Ollama solo si no estaba corriendo.
- Para apagarlo: botón **Apagar** abajo a la izquierda (libera la memoria del modelo).
- Si algo falla sin ventana, el registro queda en `data/kori.log`. `iniciar_kori.bat` sigue sirviendo para verlo todo en consola.

Usa Chrome o Edge: el dictado por voz solo existe en esos navegadores.

## Taller de informes (nuevo)

Abre **Taller de informes** en la barra del chat: crea un expediente con pauta y evidencias, importa fuentes/plantillas, pide la redacción a Kori y descarga versiones. Incluye búsqueda con origen, revisión de rúbrica, comparación, perfiles de permisos y política sin internet.

Consulta **[GUIA_TALLER.md](GUIA_TALLER.md)** para uso, instalación de PDF/OCR/corrector local, seguridad y pruebas. El núcleo sigue sin dependencias obligatorias; los adaptadores son opcionales. Python soportado: **3.10+**.

## Qué hace

| Función | Cómo |
|---|---|
| Cerebro híbrido | Botones **Local / Nube** arriba del chat. Local usa Ollama (gratis, privado). Nube usa la API de Anthropic con tu propia API key (se configura en *Ajustes*, se cobra por uso). |
| Claude Code dentro de Kori | Botón **Code**: invoca Claude Code CLI en el proyecto enfocado; usa la configuración del CLI y las reglas `CLAUDE.md`. Requiere CLI instalado, proyecto existente y autenticación operativa. El diagnóstico solo detecta la instalación; no consulta la sesión y la autenticación se comprueba al enviar. Kori pide aprobación para Bash, editar y escribir archivos; no usa modo de permisos irrestrictos ni conexiones MCP. |
| Cowork IA (beta) | Botón **Cowork IA**: administra de 2 a 4 agentes secuenciales con modelos locales y/o Anthropic. Muestra el contexto exacto, salidas, tiempos y hashes; guarda hasta 30 registros locales en `data/cowork.json`. Esta versión coordina agentes de texto solamente: no lee/edita archivos, no ejecuta comandos ni navega. Las sesiones interrumpidas se pueden reanudar sin repetir pasos completados; los pasos cuyo resultado sea ambiguo requieren confirmar antes de volver a solicitarlos. Anthropic pide consentimiento al reanudar y puede generar cargos. |
| Modo Experto (Combinado o Selección múltiple) | Botón **Experto: Combinado** arriba del chat. Por defecto fusiona **Informática + Redes/Telecom + Web/Cloud + Datos/SQL + Ciberseguridad** (hasta 2 skills a la vez), o puedes marcar **1 o varias especialidades** a medida. |
| Contexto de programación y Proyecto en foco | Selector **Proyecto: Automático / Foco** en la barra superior (o botón *Enfocar en el chat* en la pestaña Proyectos). Detecta lenguajes, stack, scripts, toolchains disponibles, rama Git y archivo **`KORI.md` / `.korirules`**. `analizar_proyecto` valida sintaxis sin ejecutar el proyecto (Python/JSON y, si están instalados, JavaScript, TypeScript, Go, Rust, PHP, Ruby, Bash o PowerShell), avisa cuando falta el parser y sugiere pruebas sin correrlas. Java, C/C++, C# y otros stacks se detectan para orientar compilación/pruebas. `editar_archivo` muestra diff y advertencias del parser disponible; las pruebas o compilaciones solo corren si Kryo las solicita y aprueba mediante el flujo seguro. También incluye `estado_git`, `probar_http` y `utilidades_dev` (matemática exacta, binario/hex/IP, SHA-256, Base64, JWT, Regex, Timestamp). |
| Redes y Telecomunicaciones (exactas por código) | `calcular_subred`, `calcular_vlsm`, `calcular_telecom` (radioenlace Friis + Fresnel, fibra óptica GPON Clase B+/C+, VoIP + Erlang B, sumarización CIDR), `generar_router_on_a_stick`, `generar_servicios_red` (OSPF, DHCP, NAT/PAT, SSHv2, Switch L3 SVI), `generar_acl`, `auditar_config_cisco` (revisa `show running-config`), `probar_conexion` y `diagnosticar_red` (DNS, puertos TCP remotos/locales y rutas). |
| Tareas, Memoria y Exportación | Pestaña **Tareas**, buscador en memoria y notas (`buscar_memoria`), plantillas rápidas escribiendo **`/`** en la caja de chat, botón **Historial** para buscar/renombrar/reabrir o eliminar hasta 30 conversaciones locales y botón **Exportar** para bajar la conversación activa en `.md`. |
| Estado, Respaldos y Acción segura en el PC | `estado_pc` en solo lectura; `ejecutar_comando`, `editar_archivo`, `escribir_archivo`, `restaurar_respaldo` y `abrir` **siempre muestran vista previa/diff y esperan tu aprobación**, guardando respaldo indexado en `data/respaldos` con botón **Revertir este cambio** en 1 clic. |
| Voz | Dictado del navegador y lectura con `speechSynthesis`; en modo sin internet solo lee con voz española local instalada. |

## Al abrir Kori

Kori te pregunta con qué cerebro trabajar: un perfil local (Rápido, Equilibrado, Potente, Máximo), otro modelo instalado, Claude en la nube o Claude Code si está instalado. No carga nada hasta que eliges. Si prefieres que use siempre el último, marca "No volver a preguntar" (se reactiva en Ajustes).

## Conversaciones, borradores y diagnóstico

- **Historial** guarda hasta 30 conversaciones y hasta 200 mensajes por conversación en `data/`. Puedes revisar el historial completo, buscar, renombrar, reabrir o eliminar. **Nueva conversación** archiva la actual, no la borra. Cada pestaña conserva su propio ID de conversación; un turno obsoleto no puede escribirse en la conversación seleccionada por otra pestaña.
- Los borradores y los IDs de adjuntos se guardan en `sessionStorage` de la pestaña para recuperarlos tras recargar o si un turno se interrumpe. La hidratación inicial termina antes de permitir enviar, y el envío queda bloqueado mientras se procesan adjuntos. Al crear una conversación nueva, puedes mover el borrador a la nueva o conservarlo en la anterior.
- En mensajes anteriores, **Editar y reenviar** crea una rama desde el mensaje corregido. La conversación original y sus respuestas posteriores permanecen intactas; la rama omite las respuestas posteriores y genera una nueva respuesta. Si un turno falla mientras escribes otro borrador, Kori conserva ambos por separado y permite restaurar el turno realmente enviado sin fusionar adjuntos distintos.
- Pulsa el indicador de estado bajo el nombre de Kori para abrir **Estado y diagnóstico**. Si el servidor no responde, el destino de datos figura como desconocido; no se asume que Ollama está caído. El diagnóstico solo detecta si Claude Code CLI está instalado, no valida la autenticación ni afirma que exista una sesión. **Copiar diagnóstico seguro** excluye mensajes, archivos, rutas de proyecto y claves. Bajo el compositor, revisa el destino de datos antes de enviar; **Qué se envía** abre Transparencia.

## Skills y perfil

- `skills/` tiene las mismas skills que usas en Claude (redes y Packet Tracer, telecomunicaciones, archivos .pkt, mascota y portafolio, auditoría de proyectos, sitios para Hostinger). Kori adjunta sola la que calza con lo que pides y lo muestra con una etiqueta junto a su nombre. Puedes apagarlas en Ajustes → Skills, o agregar otra copiando una carpeta con su `SKILL.md`.
- `data/perfil.md` es lo que Kori sabe de ti. Se edita en Ajustes → Lo que Kori sabe de ti.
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
- **Puerto, nombre de usuario, tamaño de contexto:** `data/config.json`.
- **Todo tu contenido** (tareas, notas, memoria, historial, clave) vive en la carpeta `data/`. Respáldala o bórrala cuando quieras. No la subas a GitHub: contiene tu API key si la configuraste.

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
