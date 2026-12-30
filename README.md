# Kori

Asistente personal en español con Ollama, Claude y endpoints compatibles con OpenAI. En Windows, la aplicación instalable abre la interfaz completa en una ventana de escritorio integrada con WebView2 y muestra una mascota flotante independiente en el escritorio. Codex, Claude y otros clientes también pueden consultar Kori mediante su puente MCP de solo lectura.

## Escritorio nativo de Windows

Para generar `Kori-Setup.exe`, instala **Python 3.11 o posterior** e **Inno Setup 6 o 7** en Windows. Abre PowerShell dentro de la carpeta del proyecto y ejecuta:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\compilar_instalador.ps1
```

Este comando prepara el entorno y las dependencias Python, reconstruye `dist\Kori.exe` y `dist\kori-mcp.exe`, y genera `dist\installer\Kori-Setup.exe`. La compilación necesita conexión para descargar paquetes; no instala Inno Setup ni Python por ti. Si Inno Setup está en otra ubicación, agrega `-InnoCompiler "C:\ruta\ISCC.exe"`. La versión de `version.py` se incorpora a ambos ejecutables y el instalador la lee de ellos: ya no depende de `build\version.iss`. Si compilas `kori-installer.iss` directamente sin haber generado los ejecutables, verás una indicación para ejecutar el comando anterior.

Como alternativa sin Inno, `powershell -NoProfile -ExecutionPolicy Bypass -File .\build_windows.ps1` genera los ejecutables y `dist\instalar_kori.ps1`. Cierra Kori y las sesiones que usen su puente MCP antes de actualizar. Para desinstalar, usa **Inicio → Kori → Desinstalar Kori**; se conservan los datos del usuario. El ejecutable se empaqueta con sus dependencias Python, pero **WebView2 Runtime, Ollama, Whisper, Tesseract y sus modelos/idiomas son requisitos o complementos externos**, según las funciones que quieras usar; no se instalan automáticamente.

La mascota de escritorio incluye un indicador de estado y controles para abrir el chat, descansar u ocultarla. El chat integrado permite adjuntar documentos y gestionar modelos instalados en Ollama, consultar el progreso de una descarga y cancelar una descarga. **Modelos locales** permite elegir cuál usa Kori; **Biblioteca local** permite importar, buscar y eliminar documentos. Kori extrae el texto localmente y el modelo puede recuperar pasajes al pedírselo. En **Ajustes**, activa **Modo solo local** para bloquear proveedores remotos y herramientas web. Kori es la interfaz y el asistente: Ollama sigue siendo el motor local que ejecuta el modelo y se instala por separado. El chat reutiliza las conversaciones, proveedores y aprobaciones del núcleo actual. Windows usa el almacén de credenciales del sistema cuando está disponible. El historial y la configuración en Windows viven en `%LOCALAPPDATA%\Kori`; si vienes de una carpeta antigua, ejecuta `python kori.py --modelo` una vez desde esa carpeta antes de instalar para migrar los datos y conservar la copia original. `KORI_DATA` permite elegir otra ubicación.

La integración MCP para Codex, Claude y otros agentes ofrece estado, proyectos, tareas, memoria acotada, skills, análisis/búsqueda/lectura limitada de código y comprobaciones de catálogo sin prompts. Los archivos sensibles se bloquean por nombre y el texto pasa por redacción heurística de credenciales comunes; esto no garantiza detectar todos los secretos. No otorga escritura ni ejecución de comandos. Configura `kori-mcp.exe` siguiendo [la guía de conexión](LEEME.md#conectar-codex-claude-y-otros-agentes). Kori también incluye una API interna protegida para su propia interfaz; no expone todavía un servidor público compatible con OpenAI. El chat de Kori además puede usar servidores MCP propios, declarados en `data/mcp_servidores.json`: un proceso local (`comando`) o un servidor remoto (`url`, transporte Streamable HTTP con encabezados opcionales para credenciales). Las claves viven en tu equipo como el resto de los datos y los mensajes de error jamás las muestran; sus herramientas siempre piden confirmación antes de ejecutarse.

La ventana instalable reutiliza la interfaz web completa: chat con respuesta progresiva y trazas de actividad, proyectos, tareas, historial, biblioteca, ajustes, taller de informes, Cowork IA, flujo seguro, transparencia, exportación y tema oscuro. Las respuestas y los adjuntos siguen pasando por el servidor Kori en loopback; la aplicación no necesita abrir una pestaña del navegador. WebView2 permite guardar la apariencia de la interfaz y habilita la descarga de conversaciones. La mascota de escritorio aparece al abrir Kori en Windows: arrástrala, usa sus controles para abrir el chat, descansar u ocultarla y vuelve a mostrarla con el botón junto al nombre de Kori. El runtime de Edge WebView2 debe estar disponible. Si no se puede crear la ventana integrada, Kori abre la interfaz web en el navegador y mantiene un pequeño panel para controlar el servicio local. Puedes usar Ollama, Claude API, Claude Code o un endpoint compatible con OpenAI como LM Studio/vLLM. **Ajustes → Modo solo local** bloquea Anthropic, Claude Code y herramientas web.

Consulta la [comparación de seis proyectos](COMPARACION_SEIS_PROYECTOS.md) para conocer ideas y límites de la evolución propuesta.

Consulta la [guía de desarrollo y soporte](GUIA_DESARROLLO.md) para pruebas, integración MCP y límites de seguridad.

## Ejecutar

Python **3.10+**:

```bash
python kori.py
```

En Windows también puedes usar `iniciar_kori.bat`. Para respuestas locales necesitas Ollama y un modelo con soporte de herramientas. El taller manual funciona sin inferencia.

La interfaz recuerda el tema claro u oscuro en el navegador o en la ventana instalada y sigue la apariencia del sistema la primera vez. En el chat puedes cambiarlo desde **Tema oscuro / Tema claro**. La mascota flotante tiene movimiento suave; la interfaz respeta la opción de accesibilidad **Reducir movimiento** del sistema.

## Lectura de pantalla bajo demanda

En **Herramientas → Mover puntero** hay un primer control manual experimental de Windows: muestra las coordenadas antes de una aprobación individual y permite detener durante una espera de cinco segundos. No realiza clics ni escribe y la IA no lo controla; todavía requiere pruebas con una sesión real de Windows. Consulta las advertencias en la [guía](GUIA_USO_Y_APIS.md#movimiento-manual-del-puntero-experimental).

En **Herramientas → Leer pantalla**, elige una ventana o una imagen guardada, revisa la captura y extrae texto con OCR local opcional. No hay captura continua ni envío automático al modelo. Requiere Tesseract con español y la compatibilidad del selector varía según WebView2; consulta la [guía de uso](GUIA_USO_Y_APIS.md#leer-texto-de-la-pantalla-vista-previa-y-ocr-local).

## Buscar y adjuntar archivos

En la interfaz web, usa el clip o arrastra hasta cinco archivos (máximo 1 MB cada uno) para extraerlos localmente y adjuntar el texto al siguiente mensaje. El icono de búsqueda permite consultar la biblioteca personal o un proyecto registrado; desde ahí puedes quitar documentos de la biblioteca. Kori conserva el texto extraído localmente, no el archivo original. En Nube o Claude Code, los adjuntos o resultados que uses se envían a Anthropic; consulta la [guía de privacidad y búsqueda](GUIA_TALLER.md#flujos-de-proyecto-aprendizaje-y-transparencia).

## Historial, borradores y diagnóstico

La interfaz web tiene un **Historial** de hasta 30 conversaciones con hasta 200 mensajes cada una; permite buscar títulos, renombrar, reabrir o eliminar. **Nueva conversación** archiva el chat actual en vez de borrarlo. Cada pestaña conserva su propio ID de conversación y sus borradores en `sessionStorage`, por lo que dos pestañas no escriben por accidente en el chat seleccionado por la otra.

En mensajes anteriores aparece **Editar y reenviar**. La corrección crea una rama desde ese turno: conserva intacta la conversación original y sus respuestas posteriores, y vuelve a generar en la rama nueva. Si un turno se interrumpe, Kori recupera el texto y los adjuntos realmente enviados; si ya estabas escribiendo otro borrador, no lo reemplaza y ofrece guardarlo/restaurarlo aparte.

El indicador de estado del panel abre un diagnóstico con los requisitos de Ollama, Anthropic y Claude Code. Si el servidor Kori no responde, el destino de datos figura como **desconocido** y no se atribuye el fallo a Ollama. El diagnóstico solo comprueba que Claude Code CLI está instalado; no verifica autenticación ni sesión. **Copiar diagnóstico seguro** excluye mensajes, archivos, rutas y claves. Bajo el compositor, **Qué se envía** abre el detalle de transparencia.

Las pruebas DOM de estas experiencias también se ejecutan con `npm test` (requiere jsdom de las dependencias del proyecto).

## Revisión de proyectos de software

`analizar_proyecto` detecta lenguajes y toolchains por los manifiestos y archivos del proyecto. Puede validar sintaxis localmente con Python/JSON y, si sus herramientas están instaladas, JavaScript, TypeScript, Go, Rust, PHP, Ruby, Bash y PowerShell. La validación usa parsers; no ejecuta el programa ni instala dependencias. Cuando falta un parser, Kori lo indica en vez de afirmar que el código está correcto.

También propone comandos de prueba, lint o compilación a partir de manifiestos conocidos. Son sugerencias, no ejecuciones: los scripts del proyecto solo se corren si los solicitas mediante el flujo seguro y apruebas la tarjeta de `ejecutar_comando`.

## Obsidian local

Conecta una carpeta de vault desde **Ajustes → Obsidian**. Kori busca y lee notas Markdown locales; crear una nota nueva siempre requiere aprobación con vista previa y no sobrescribe archivos. Consulta la [guía de privacidad y seguridad](LEEME.md#conectar-obsidian).

## Mascota flotante

En la aplicación instalada de Windows, la mascota es un PNG flotante sobre otras ventanas mientras Kori está abierta: solo el personaje, sin recuadro. Su burbuja de diálogo aparece al pedir (pensando, respondiendo, esperando tu aprobación) y se disuelve sola; con doble clic abres el chat y con clic derecho un menú con descanso, chat y ocultar. Kori también usa la burbuja para contarte lo que notó sin que preguntes (cadena de la bitácora rota, diario firmado, servidores MCP con error). En un navegador compatible se conserva la alternativa Picture-in-Picture. WebView2 requiere el runtime de Microsoft Edge; si falta, Kori abre el mismo panel en tu navegador y muestra un acceso para instalarlo. Consulta [LEEME.md](LEEME.md#mascota-flotante).

## La prueba de Kori

La portada muestra un escudo con el estado real de la cadena de la bitácora: cada evento enlaza la huella SHA-256 del registro anterior, y si el archivo se edita o rompe la secuencia, la zona pasa a rojo indicando el evento exacto. El diálogo **La prueba de Kori** reúne la verificación completa (huella más reciente, permisos rechazados, errores auditados, auto-aprobaciones), el estado real de la jaula de comandos y **El diario de Kori**: al apagarse, deja el día escrito en `data/dias/<fecha>.md` y puedes leerlo por día. Si un endpoint degrada, la zona se oculta: la confianza nunca se finge. La verificación es local; no es resistente a alguien que reescriba toda la cadena con acceso al PC.

## Reglas, rutinas y comandos

En **Ajustes → Reglas de Kori** defines reglas deterministas que se aplican siempre, sin que el modelo decida: si un comando coincide con tu patrón, Kori lo bloquea antes de ejecutarlo o lo recuerda en el resultado. No sustituyen al sandbox ni a la aprobación: son una capa más de tu política.

En **Ajustes → Rutinas de Kori** programas avisos por hora (máximo 10, con días opcionales): llegan a la burbuja de la mascota y al pie del chat. Una rutina solo avisa — nunca ejecuta comandos ni programas.

En el chat, los comandos locales empiezan con `/` y no usan el modelo ni quedan en el historial: `/ayuda` lista los disponibles (`/estado`, `/prueba`, `/diario`, `/reglas`, `/rutinas`, `/avisos`, `/skills`).

## Cowork IA (beta)

El botón **Cowork IA** administra un equipo de 2 a 4 agentes y ejecuta sus pasos secuencialmente. Cada agente puede usar el mismo modelo local de Ollama, otro modelo instalado o Anthropic API. Cowork muestra la entrada, la instrucción, la salida, el modelo, la duración y los hashes de cada paso.

Esta primera versión solo analiza y redacta texto: no lee ni modifica proyectos, no ejecuta comandos, no usa herramientas ni navega. Para cambios reales en archivos, usa el chat y el **Flujo seguro** con sus aprobaciones.

El registro detallado se guarda en `data/cowork.json` (máximo 30 sesiones). Una sesión interrumpida se puede reanudar: los pasos completados se conservan y no se vuelven a ejecutar. Si un paso quedó en curso cuando se perdió la conexión, su resultado es ambiguo; Kori explica que reintentarlo puede duplicar una solicitud/cargo y exige confirmación. Si hay pasos Anthropic por ejecutar, pide consentimiento de envío de nuevo. El objetivo, los enfoques configurados y los aportes previos enviados a esos agentes salen del PC y pueden generar cargos. La bitácora `data/bitacora.jsonl` conserva solo metadatos y hashes; borrar el detalle de una sesión no borra ese evento.

## Taller de informes

En la barra del chat, **Taller de informes** permite:

- Crear expedientes con tema, pauta, evidencias, extensión y audiencia.
- Importar plantillas Word con campos y fuentes con referencias de origen.
- Redactar con la IA, revisar criterios, conservar versiones y comparar texto.
- Descargar Word, Markdown, TXT, HTML y PDF con LibreOffice opcional.
- Configurar perfiles de permisos y bloqueo de funciones de red.

Los extras PDF, Word avanzado y credenciales del sistema se instalan con:

```bash
python -m pip install -r requirements-documentos.txt
```

OCR, PDF de salida y corrección gramatical requieren programas locales adicionales. No se instalan automáticamente ni se garantiza corrección académica sin revisión humana.

## Documentación

- [Guía del taller, seguridad y adaptadores](GUIA_TALLER.md)
- [Uso general y Windows](LEEME.md)
- [Kori Agente en la terminal, espacios de trabajo y Spotify](AGENTE_CLI.md)
- [Autoalojamiento con Docker](DOCKER.md)
- [Auditoría inicial histórica](AUDITORIA_Y_PLAN.md)

## Comprobar

```bash
python -m unittest discover -s tests -v
python evaluar_modelo.py --validar
```

Consulta la guía para análisis estático, cobertura, pruebas generativas y navegador. Los datos personales se guardan en `data/`, excluido de Git. Por defecto el servidor escucha solo en loopback; no lo expongas directamente a internet.

## Licencia

Kori se distribuye bajo la [Licencia Apache-2.0](LICENSE) (Copyright 2026 KryoDevs): puedes usarlo, modificarlo y redistribuirlo, también comercialmente, conservando el aviso de licencia.

El **cerebro por defecto** (`qwen3:4b-instruct`) y todos los modelos recomendados de la familia Qwen (Qwen3 y Qwen2.5-Coder) se publican por Alibaba bajo **Apache-2.0**. Excepciones del catálogo: `llama3.2:3b` usa la **Meta Llama 3.2 Community License**, que no es Apache y tiene restricciones de marca y de uso a gran escala (está marcado así en Ajustes). Los cerebros en la nube (Anthropic Claude) se usan bajo los términos comerciales de la API de Anthropic. Cada modelo tiene su propia licencia: revísala antes de redistribuir un modelo concreto.
