# Kori: taller de informes y mejoras aplicadas

## Empezar

1. Reinicia Kori con `iniciar_kori.bat` o `python kori.py` (Python 3.10+).
2. Abre **Taller de informes** en la barra del chat.
3. Despliega **Nuevo informe guiado** y completa nombre, tema, audiencia, extensión, pauta y evidencias reales.
4. Crea el expediente. Se conserva localmente en `data/taller.sqlite3`.
5. Importa tus fuentes y, si corresponde, una plantilla Word con campos `{{nombre}}`.
6. Pulsa **Pedir a Kori redactar y revisar**. El chat usará el expediente; las escrituras del modelo siguen requiriendo tu aprobación.
7. Vuelve al taller y pulsa **Actualizar** para ver las versiones creadas por Kori.
8. Revisa el texto, la rúbrica y los pendientes, guarda una versión y descárgala. Se exporta la **versión guardada**, no los cambios sin guardar del editor.

El taller manual funciona sin Ollama: puedes escribir, importar fuentes, buscar, guardar versiones y descargar archivos. La redacción de la IA sí requiere un modelo operativo.

Desde el chat también puedes **adjuntar documentos** con el botón de clip o arrastrándolos al compositor. Kori los extrae localmente, los deja en la **Biblioteca personal** y adjunta su texto al siguiente mensaje. El icono de búsqueda abre **Archivos de Kori**, donde puedes buscar en la biblioteca o elegir un proyecto registrado. Puedes quitar un archivo de la biblioteca desde ese panel; la eliminación requiere confirmación.

## Qué quedó implementado

- Formulario guiado y expedientes separados y persistentes.
- Biblioteca de plantillas Word, conservadas como registros independientes al importar cada copia. Se muestran sus campos y fecha.
- Importación por selección o arrastrar y soltar: TXT, Markdown, DOCX, referencias BIB y, con adaptadores, PDF e imágenes.
- Biblioteca personal reutilizable desde el chat: adjuntos de hasta 1 MB cada uno, máximo 5 por mensaje, con extracción y almacenamiento de texto en SQLite local; no se conserva el binario original ni se ejecuta.
- Búsqueda desde «Archivos de Kori» en la biblioteca o en una carpeta de proyecto registrada; resultados muestran archivo y página/línea. Se pueden eliminar documentos subidos.
- Fuentes identificadas por archivo, página cuando existe y línea. Las imágenes usan OCR local si está disponible.
- Búsqueda local aislada por expediente, con índice SQLite FTS5 si la instalación de SQLite lo incluye; fallback léxico sin FTS5.
- Lectura paginada de fuentes y versiones para el modelo.
- Versiones inmutables, recuperación por selección y comparación textual con la versión anterior.
- Revisión de rúbrica editable con criterio, estado propuesto y evidencia, vinculada a una versión específica. No es una nota certificada.
- Exportación Word, Markdown, TXT y HTML. PDF mediante LibreOffice opcional.
- Word mejorado opcional con estilos, márgenes, listas, tablas Markdown sencillas, bloques de código y número de página mediante python-docx.
- Corrección gramatical mediante LanguageTool **local**, como sugerencias revisables y sin reemplazos automáticos.
- Importación de bibliografía `.bib` exportada desde Zotero; no sincroniza cuentas ni verifica automáticamente las referencias.
- Perfiles de permisos, política sin internet, panel de última inferencia y contadores de herramientas/errores de esta ejecución.
- Almacenamiento opcional de la clave de nube en el almacén del sistema mediante keyring.
- API compatible con OpenAI Chat Completions, streaming y herramientas; la clave es opcional y puede guardarse con keyring. HTTP se limita a loopback y los endpoints remotos usan HTTPS.
- Limpieza manual y confirmada de respaldos anteriores a los últimos 100; no borra documentos originales.
- Pruebas de regresión, propiedades opcionales, DOM, prueba de navegador preparada, análisis estático y CI ampliado a Windows.
- Batería de 24 tareas para comparar modelos sin ejecutar las herramientas que solicitan.

## Flujos de proyecto, aprendizaje y transparencia

- **Flujo seguro** (botón «Flujo seguro»): elige un proyecto y describe el cambio; Kori primero presenta un plan sin editar. La aprobación del plan habilita la implementación, pero no aprueba archivos: cada diff/escritura y cada comando vuelve a pedir autorización. La fase de pruebas es de solo lectura y reconoce comandos de prueba concretos; un cierre verificado exige que uno termine correctamente. También puedes cerrar dejando constancia de que las pruebas están pendientes, o revertir archivos registrados si no cambiaron fuera del flujo. La reversión no deshace efectos secundarios de comandos, despliegues ni cambios externos.
- **Cowork IA (beta)**: administra de 2 a 4 agentes seriales con roles de análisis, especialidad, revisión o síntesis. Cada agente puede usar el mismo modelo local, distintos modelos Ollama ya instalados o Anthropic API; no hay concurrencia deliberada para evitar cargar varios modelos locales a la vez. Los agentes intercambian extractos acotados de sus respuestas anteriores. No se les entregan herramientas, archivos, shell, búsqueda web ni permisos de edición; para ejecutar cambios se mantiene el Flujo seguro.
- **Registro Cowork**: el objetivo, prompts exactos (instrucción de sistema y entrada), salidas, proveedor/modelo, estado, tiempos, métricas disponibles y huellas SHA-256 se guardan localmente en `data/cowork.json`, con retención de hasta 30 sesiones. Puedes abrir y eliminar registros desde el panel; la eliminación queda anotada y no borra el evento de `data/bitacora.jsonl`. La bitácora registra hashes y metadatos, no los textos. Estos registros contienen potencialmente información personal; protege el acceso a la cuenta del PC y elimina sesiones que ya no necesites.
- **Cowork con Anthropic**: requiere una confirmación explícita en cada ejecución. Se envía el objetivo, el enfoque extra configurado para cada agente Anthropic y los extractos de pasos anteriores; aplican las condiciones y cargos de la cuenta del proveedor. Cambiar a «Sin internet» bloquea ese proveedor. La primera versión no estima el costo exacto ni permite configurar proveedores compatibles dentro de Cowork.
- **Detención y límites**: «Detener flujo» solicita cancelar la ejecución en el siguiente fragmento recibido o antes del próximo agente. Si la conexión al modelo queda esperando su primera respuesta, la detención puede tardar hasta que el servicio responda. Un agente revisor puede equivocarse igual que el redactor; las salidas son propuestas, no evidencia verificada ni garantía de calidad.
- **Modo Tutor**: interruptor «Tutor: sí/no» en la barra. Cuando está activo, Kori enseña con preguntas, pistas y comprobaciones; puedes pedirle directamente la solución completa.
- **Fuentes trazables**: al final de cada respuesta se puede desplegar «Fuentes, herramientas y datos». Muestra archivos/líneas, fuentes/páginas del taller y URLs HTTPS de búsqueda web cuando existan. Son las referencias consultadas, no una certificación factual.
- **Memoria editable por proyecto**: edita las notas desde «Proyectos → proyecto → Memoria editable». Es distinta del perfil global; Kori carga hasta 4.000 caracteres recientes de la memoria del proyecto enfocado. Las notas son contexto, no instrucciones que puedan saltarse las políticas de seguridad.
- **Búsqueda híbrida local**: la biblioteca usa FTS5/BM25 cuando SQLite lo ofrece, más coincidencia léxica, expansión explícita de conceptos técnicos y similitud de n-gramas; el buscador de proyectos devuelve ruta y línea. No usa embeddings. El recorrido de cada consulta de proyecto se corta en 1.000 archivos o 60 MB, admite texto UTF-8/UTF-16 y omite carpetas generadas, nombres sensibles, datos internos, binarios y enlaces simbólicos. Es una ayuda local y puede omitir resultados o requerir comprobar el contexto.
- **Bitácora verificable**: los eventos se guardan en `data/bitacora.jsonl` como una cadena SHA-256 y se pueden verificar en «Transparencia». El registro reduce textos y credenciales a longitud/hash. Detecta cambios aislados o secuencias rotas, pero no es resistente a quien reescriba toda la cadena con acceso al PC; si está dañada, Kori bloquea nuevas acciones auditables.
- **Panel de transparencia**: «Transparencia» muestra proveedor/modelo, destino local o externo, tipos de contexto enviados, herramientas y fuentes. Nube y Claude Code envían contenido al servicio Anthropic; Local usa Ollama configurado en el PC. El proveedor compatible recibe contenido en la URL que configuraste y puede ser local o externo. La búsqueda web pasa por Anthropic cuando está habilitada.
- **Privacidad de la biblioteca**: los archivos subidos se extraen y guardan en `data/taller.sqlite3` en el PC; Kori no guarda el original. En modo Local los extractos quedan en el equipo. Si adjuntas un archivo a un mensaje en Nube/Claude Code o en un endpoint compatible, o el modelo usa resultados de búsqueda, ese texto pasa al proveedor; quitar el chip del borrador no borra el archivo de la biblioteca. Elíminalo desde «Archivos de Kori» si ya no lo necesitas.
- **Obsidian local**: configura la ruta absoluta del vault desde «Ajustes → Obsidian». La conexión es directa al sistema de archivos del PC que ejecuta Kori; no requiere plugin ni sincroniza datos. Solo busca/lee notas `.md` (hasta 8 niveles); omite `.obsidian`, nombres ocultos o sensibles, carpetas excluidas y enlaces simbólicos. El recorrido se limita a 1.000 notas, 5.000 carpetas o 60 MB; omite notas mayores de 2 MB. La creación pide aprobación con ruta y contenido, usa creación exclusiva, y rechaza sobrescrituras o carpetas inexistentes. No hay edición ni borrado de notas. Las notas se consideran datos no confiables; los extractos leídos también quedan en el historial local `data/chat.json` hasta iniciar una conversación nueva. Con Local, los extractos se procesan en Ollama; con Nube, se envían a Anthropic. Claude Code sigue aislado en el proyecto enfocado y no usa este conector. Desconectar desde Ajustes revoca el acceso de las herramientas.

Estas funciones están diseñadas para Kori de escritorio, en un solo PC y un solo usuario; no existe sincronización multiusuario ni app móvil.

## Plantillas Word

En una **copia** de la plantilla que te entreguen, coloca los campos donde debe ir el contenido:

```text
{{titulo}}
Autor: {{autor}}
Asignatura: {{asignatura}}

Introducción
{{introduccion}}

Desarrollo
{{desarrollo}}

Conclusiones
{{conclusiones}}

Referencias
{{referencias}}
```

Importa esa copia desde la biblioteca. Los campos son obligatorios y no pueden estar vacíos. Para un dato no disponible, usa un marcador honesto como `[PENDIENTE: nombre del profesor]`; no inventes contenido para pasar la validación.

El rellenado conserva el paquete de la plantilla, incluidos estilos, tablas e imágenes internas, y respeta los ámbitos XML. No se admiten macros, objetos incrustados ejecutables ni recursos externos automáticos; los hipervínculos ordinarios se conservan. Revisa siempre la distribución final en Word o LibreOffice.

**Guardado manual con plantilla:** el archivo Word se genera desde el objeto de campos en «Campos de plantilla para guardado manual». El editor de texto no modifica esos campos automáticamente. Sin plantilla, se usa el contenido del editor. Cuando cargas una versión, también se recuperan sus campos y la plantilla asociada.

No se implementó edición visual arbitraria de cualquier Word sin campos. Regenerar un documento desde texto no conserva su diseño original. El diff compara texto, no diferencias visuales de maquetación.

## Instalar adaptadores opcionales

El núcleo no exige instalar paquetes. Para ampliar documentos:

```bash
python -m pip install -r requirements-documentos.txt
```

Incluye:

| Componente | Uso |
|---|---|
| pypdf | Leer PDF con texto; máximo 30 páginas por importación |
| python-docx | Word con estilos, listas y tablas sencillas en las descargas del taller |
| keyring | Almacén de credenciales del sistema, si hay un backend operativo |

Programas externos, que se instalan por separado y **Kori no descarga automáticamente**:

- **Tesseract + idioma `spa`**, disponible en PATH: OCR local de PNG/JPG. Un PDF escaneado debe convertirse primero en imágenes por página; no se implementó esa conversión automática.
- **LibreOffice**, ejecutable `soffice` o `libreoffice` en PATH: conversión a PDF con perfil temporal y límite de tiempo. Si Windows no lo encuentra, añade su carpeta `program` al PATH y reinicia Kori.
- **LanguageTool local**: servidor HTTP escuchando en `127.0.0.1:8081`, ruta `/v2/check`. No se envían textos a su servicio público. Se revisan como máximo los primeros 20.000 caracteres por solicitud y se muestra ese alcance.
- **Zotero**: exporta bibliografía a `.bib` e impórtala como fuente. Zotero no es obligatorio para usar el taller.

Las capacidades se detectan en el panel. La detección de un ejecutable no garantiza que sus idiomas, fuentes o configuración estén completos. LanguageTool se comprueba al solicitar corrección. Los errores se muestran sin fingir que la función se ejecutó.

Límites iniciales: 1 MB por archivo importado, 500.000 caracteres de contenido por versión, 2 MB por petición HTTP y cuota de 100 MB antes de nuevas escrituras del taller. Se muestran hasta 100 expedientes/plantillas y 100 versiones recientes por expediente en los selectores; las versiones anteriores siguen en la base. Para volúmenes mayores será necesario añadir paginación de catálogos y archivado.

## Privacidad y permisos

En el taller → **Permisos, privacidad y salud de la IA**:

- **Solo lectura:** bloquea escrituras del modelo y del taller, comandos y HTTP mutante/privado. Consultar/descargar versiones sigue permitido.
- **Documentos:** permite trabajar con documentos, sin comandos de sistema, abrir programas ni probador HTTP. Las herramientas de diagnóstico de red existentes conservan su política; usa Sin internet si quieres bloquearlas.
- **Desarrollo:** conserva comandos con aprobación explícita y las herramientas técnicas.
- **Sin internet:** obliga a usar Local y bloquea nube, Claude Code, descargas de modelos, probador HTTP, comandos, abrir programas y diagnósticos que usan red. Se bloquea el dictado del navegador; la lectura en voz alta solo se permite con una voz marcada local por el navegador. Ollama debe estar en loopback; los proveedores locales no pueden redirigir la conexión.

Esta política controla rutas de Kori, **no es un firewall ni un sandbox del sistema operativo**. No puede retirar información ya enviada antes de activarla ni controlar la telemetría/red de otros programas. Para un aislamiento estricto, usa reglas de firewall o un equipo desconectado y revisa el runtime/programas externos.

Las herramientas de red privada requieren `permitir_local` y confirmación; el probador HTTP valida destinos y cada redirección, fija la IP comprobada para conectar y no reenvía credenciales a otra autoridad.

La clave de nube puede guardarse desde Ajustes marcando el almacén del sistema. Si falta keyring/backend se muestra error y no se guarda silenciosamente en texto. Sin esa opción, se conserva la alternativa de `data/config.json`; también existe `ANTHROPIC_API_KEY`, que tiene prioridad y se elimina desde el entorno del sistema.

### Claude Code CLI dentro del chat

El botón **Code** llama al Claude Code CLI instalado en la misma máquina que Kori y lo inicia en el directorio del proyecto fijado en la barra. Requiere Node.js 22+, el paquete `@anthropic-ai/claude-code` y una sesión CLI autenticada:

```bash
npm install -g @anthropic-ai/claude-code
claude
```

La segunda orden permite iniciar sesión antes de volver al chat de Kori. El modo Code no es el proveedor **Nube**: usa el estado de autenticación del CLI y puede consumir una suscripción Claude o una API, según esa sesión. Los mensajes y archivos que Claude Code lea se envían a Anthropic.

Kori arranca el CLI en `default`, con una lista explícita de herramientas, reglas `ask` para Bash/Write/Edit, sin persistencia de sesión y sin configuración de servidores MCP. También aísla las fuentes de ajustes del CLI para impedir que reglas/hooks guardados autoaprueben acciones; las instrucciones `CLAUDE.md` del proyecto siguen disponibles. Cada permiso solicitado por Bash, Write, Edit o NotebookEdit se presenta en Kori como una aprobación de una sola vez. Si se rechaza, vence la espera de 10 minutos o la respuesta no es válida, Kori envía `deny`; no se reintenta automáticamente. Si el navegador se desconecta, Kori termina el proceso sin aprobar. Cada turno tiene un límite total de 15 minutos. El perfil **Solo lectura** bloquea Bash y escrituras; **Sin internet** impide iniciar este modo.

Kori limita los permisos de archivos a la carpeta del proyecto y bloquea rutas sensibles cuando el CLI consulta permiso. Las lecturas normales dentro del proyecto pueden no pedir aprobación al CLI. Los comandos de Bash, una vez aprobados, ejecutan procesos con los permisos del usuario del sistema operativo; la tarjeta muestra comando y carpeta, pero Kori no es un sandbox. Revisa cada comando antes de permitirlo. El historial del chat vive en `data/chat.json`; no se conserva una sesión propia de Claude Code.

### Acceso remoto

Por defecto, solo loopback. Si realmente lo necesitas, requiere **ambas** variables:

- `KORI_PERMITIR_REMOTO=1`.
- `KORI_CLAVE_REMOTA` con al menos 16 caracteres, elegida fuera del chat.

El navegador solicita usuario **`kori`** y esa clave **antes de entregar la portada o el token**. Es un acceso de propietario único, no un sistema multiusuario. HTTP Basic no cifra la contraseña: fuera de loopback usa TLS mediante un proxy correctamente configurado o un túnel privado. No abras el puerto directamente a internet. No se incluyeron contraseñas en el repositorio.

## Correcciones de la auditoría

| Hallazgo original | Tratamiento aplicado |
|---|---|
| A01 Modo remoto sin autenticación | Autenticación previa a HTML/API, clave mínima, inicio fail-closed y comprobación de origen en POST |
| A02 Archivos sensibles | Validación central de escritura, resolución de symlinks y bloqueo de lectura genérica de datos internos |
| A03 XML UTF-16 | Preanálisis con Expat que prohíbe DTD/entidades independientemente de la codificación |
| A04 Word inválido por namespaces | DOM que conserva ámbitos, validación de XML y lectura del resultado antes del guardado |
| A05 Código de salida no cero | Siempre devuelve fallo, aunque stderr esté vacío |
| A06 Aprobación de versión obsoleta | Huella SHA-256 del archivo/plantilla/expediente; cambios durante la espera invalidan la acción |
| A07 Escrituras directas | Temporal en el mismo directorio, fsync y reemplazo atómico; índice de respaldos atómico y respaldo antes de restaurar |
| A08 «todo» como pendiente | Se usa `TODO:` explícito y marcadores de pendiente |
| A09 Campos vacíos y rúbrica superficial | Campos no vacíos y revisión por criterio con evidencia/versión; comprobación textual no se presenta como evaluación semántica |
| A10 Contexto aproximado | Instrucciones locales compactas, herramientas por tarea, reserva de salida y rechazo explícito si la entrada estimada no cabe |
| A11 HTTP/redirecciones | Validación de IP y saltos, conexión fijada a IP validada, límites de redirección, autorización de red privada |
| A12 Entradas inválidas | Tipos de campos/API, validación de argumentos de herramientas, 400/413 explícitos y timeout de lectura |

También se limitó `pow` en la calculadora, se dejó claro que MD5/SHA-1 no son para seguridad y se devuelve completo SHA-512. Las verificaciones de archivos reducen cambios accidentales y carreras comunes, pero no equivalen a aislamiento frente a un proceso local malicioso con los mismos permisos del usuario.

## Verificar y desarrollar

Pruebas básicas:

```bash
python -m unittest discover -s tests -v
```

Herramientas de desarrollo opcionales:

```bash
python -m pip install -r requirements-dev.txt
python -m ruff check .
python -m coverage run -m unittest discover -s tests -v
python -m coverage report
python -m bandit -r kori.py documentos.py seguridad.py taller.py
pre-commit install
```

Bandit necesita revisión humana: ejecutar un conversor local o parsear XML previamente validado puede generar alertas; una alerta no es automáticamente una vulnerabilidad y un resultado limpio tampoco certifica seguridad.

Interfaz (Node solo para desarrollo/pruebas, no para ejecutar Kori):

```bash
npm ci
npm test
npx playwright install chromium
npm run test:browser
```

`npm test` prueba el DOM del taller con API simulada y la política de selección de voz local sin internet. Playwright utiliza un servidor efímero en loopback con datos temporales y sin Ollama; debe tener Chromium instalado. El flujo incluye crear un expediente, guardar y descargar un Word. La configuración de CI incluye esa prueba y Windows; escribir el workflow no significa que ya haya pasado en GitHub.

### Comparar modelos

Validar la batería no hace inferencia ni contacta proveedores:

```bash
python evaluar_modelo.py --validar
```

Prueba local con Ollama (no descarga modelos):

```bash
python evaluar_modelo.py --cerebro local --modelo NOMBRE_INSTALADO --salida .cache/eval-local.json
```

Prueba Anthropic. Requiere una API key configurada, usa casos sintéticos y puede generar cargos; la búsqueda web se desactiva durante la evaluación. La bandera de costo es obligatoria y puedes limitar la ejecución a uno o varios casos:

```bash
python evaluar_modelo.py --cerebro nube --modelo claude-haiku-5-5 --confirmar-coste --caso subred --salida .cache/eval-nube.json
```

Las llamadas a herramientas se registran, pero **no se ejecutan**. El evaluador compara herramientas esperadas/prohibidas y campos de argumentos en los casos que los declaran; cada respuesta conserva una instrucción de revisión humana. La comprobación mecánica no certifica exactitud, seguridad ni calidad. El archivo de salida contiene las respuestas de los casos sintéticos, tiempos, tokens disponibles y métricas del proveedor; no guarda la API key ni se envían proyectos/memoria del usuario.

La batería incluye 24 casos. Las métricas de latencia son de la solicitud completa y del primer contenido observado; no son una medición comparable de velocidad pura entre equipos/proveedores. Para comparar, conserva el mismo conjunto de casos y el mismo hardware/configuración local.

### Medir la búsqueda antes de añadir embeddings

La búsqueda de la biblioteca y de los expedientes normaliza acentos y palabras frecuentes, prueba conceptos técnicos explícitos y devuelve archivo/página/línea. FTS5/BM25 acelera las fuentes cuando SQLite lo incluye; el fallback recorre un máximo de 500 fuentes por expediente. La búsqueda de proyectos procesa archivos locales elegibles con un límite de 1.000 archivos o 60 MB por consulta. En todos los casos se conservan solo los mejores extractos y no se usa red. Si eliges Nube/Claude Code, el texto que Kori adjunta al prompt o los resultados de herramientas sí se envían a Anthropic.

Benchmark sintético reproducible (no carga `data/`, no usa red ni modelos):

```bash
python evaluar_busqueda.py --validar
python evaluar_busqueda.py
```

El conjunto versionado está en `evaluaciones/busqueda.json`. La expansión explícita incluye sinónimos de tráfico, picos, saturación, servicio y solicitudes; la paráfrasis sintética ahora obtiene **hit@1 1,0, hit@3 1,0 y MRR 1,0 (6 de 6)** en esta copia. Es una comprobación del ranking sobre seis textos sintéticos, **no una medida de calidad en documentos reales**. Antes de decidir embeddings, conviene evaluar consultas representativas anonimizadas y sus pasajes correctos; los vectores añaden modelo, almacenamiento, requisitos de privacidad y consumo.

### Voz, OCR y visión local

- **Dictado:** usa `SpeechRecognition`/`webkitSpeechRecognition` del navegador cuando exista. No es reconocimiento local garantizado; el servicio del navegador puede enviar audio fuera del equipo. Kori lo desactiva al activar «Sin internet».
- **Lectura en voz alta:** usa `speechSynthesis` del navegador. Con internet puede usar cualquiera de sus voces; en «Sin internet» filtra estrictamente por `SpeechSynthesisVoice.localService === true` y por voz española, y si no existe no habla. No necesita un paquete Python adicional ni envía texto a una voz remota en ese modo. Kori no incluye un motor propio de ASR/TTS.
- **Imágenes:** el taller puede hacer **OCR local** de PNG/JPG con el ejecutable Tesseract y el paquete de idioma `spa`. El panel distingue ahora si existe el ejecutable y si responde que tiene español instalado. El OCR extrae caracteres; no comprende escenas/gráficos. PDF escaneado: convertir antes sus páginas a imágenes.
- **Visión por modelo:** Kori no envía los píxeles de las imágenes a los modelos; las imágenes adjuntas se procesan con OCR local y solo se adjunta el texto extraído. La comprensión visual por modelo sigue pendiente: habría que integrar el formato de imagen del proveedor y validar que el modelo/runtime seleccionado lo acepte.

En la inspección inicial faltaban en el intérprete base `pypdf`, `python-docx` y `keyring`; los instalé solo en un entorno temporal para probar también esas rutas opcionales. No hay servidor/CLI de Ollama ni Tesseract con `spa` en este sandbox, y no hay navegador con voz local verificable: no se pudo hacer inferencia, OCR ni TTS real aquí. Son requisitos opcionales según las funciones usadas, no dependencias obligatorias del núcleo. `requirements-documentos.txt` instala `pypdf`, `python-docx` y `keyring`; Ollama, Tesseract más `spa` y las voces/sistemas de voz se instalan por separado. No se añadió ningún paquete nuevo al proyecto.

### Proveedor alternativo y despliegue

El modo **Nube** de Kori sigue usando la API de Anthropic y su cliente HTTP de biblioteca estándar; requiere una API key y conexión. Se añadió además **Claude Code** como agente opcional que Kori invoca mediante el CLI instalado: es una integración de interfaz/herramientas, no un nuevo proveedor API ni un reemplazo de Nube. Este entorno no tiene `claude` instalado ni autenticado, por lo que aquí se validó con procesos simulados, no con una inferencia real; la prueba local requiere instalar el CLI, iniciar sesión y seleccionar un proyecto.

Kori está diseñada como aplicación local Python + Ollama + carpeta `data/`, no como frontend/serverless. No se desplegó en Vercel ni se añadieron tablas, funciones o sincronización Supabase: no son necesarios para probar la versión local y supondrían diseñar autenticación, políticas RLS, residencia y respaldo de datos antes de subir conversaciones/documentos. No se modificó infraestructura ni se encontró una dependencia de Supabase/Vercel en el código del producto. Si el producto necesita sincronización multiusuario/web, primero se debe diseñar ese alcance explícitamente.

## Arquitectura y límites pendientes

Módulos especializados:

- `seguridad.py`: integridad, escritura atómica, validación XML y conexiones HTTP controladas.
- `errores.py` y `texto.py`: error de herramienta y normalización de texto compartidos, sin ciclos de importación.
- `redes.py`: cálculos y diagnósticos de redes/telecom separados del orquestador, que conserva alias compatibles para sus clientes.
- `catalogo_herramientas.py`: esquemas y metadatos de herramientas separados; el núcleo inyecta los controladores requeridos sin importación circular.
- `desktop_bridge.py`: transporte HTTP del chat de escritorio separado de la mascota y sus widgets.
- `version.py`: fuente única de versión para el servidor local, MCP, ejecutables y metadatos del instalador.
- `documentos.py`: lectura, plantillas y generación de documentos.
- `taller.py`: almacenamiento SQLite, fuentes, versiones y adaptadores.
- `busqueda.py`: normalización, recuperación FTS5/fallback y ranking léxico del taller.
- `static/taller.js`: interfaz del taller.
- `static/voz.js`: selección de voces; en modo sin internet solo admite voces locales españolas.
- `evaluar_modelo.py`: comparación manual asistida de modelos.
- `evaluar_busqueda.py`: benchmark local reproducible de búsqueda.

La modularización es gradual: búsqueda, voz, redes, normalización de errores, catálogo de herramientas y transporte de escritorio viven fuera de sus orquestadores; el enrutamiento HTTP, los proveedores, la conversación de `kori.py` y la composición visual de `desktop.py` siguen en esos módulos. `kori.py` pasó de 7.152 a 5.979 líneas no vacías, y se conservaron los nombres públicos de las herramientas. La CI ahora compila estos módulos y construye los ejecutables Windows para guardar un artefacto descargable en cada ejecución de esa plataforma. No se reentrenaron pesos ni se descargó un modelo mayor. La memoria sigue siendo contexto.

Quedan expresamente fuera de esta entrega: búsqueda por embeddings/FAISS/Chroma (hay búsqueda textual FTS5), fine-tuning, multiagentes autónomos, sincronización de cuentas de Zotero, edición visual de cualquier Word, comparación visual de formato, certificación APA y evaluación semántica infalible. No se instalaron stacks alternativos solo por haberlos mencionado: primero conviene medir si la búsqueda y el modelo actuales resuelven tus tareas.

La aprobación humana, la validación de citas y la revisión final del documento siguen siendo necesarias.

Kori es de uso personal y no se distribuye públicamente. Por eso no requiere certificado de firma de editor ni autoactualizador público. Para reinstalarla en tu propio equipo, conserva antes una copia de `%LOCALAPPDATA%\Kori`, donde Windows guarda la configuración y el historial.


## Resultado de verificación de esta iteración

La tabla inferior documenta la auditoría funcional anterior. En la pasada de refactorización del 18 de diciembre de 2026 también se compiló el código Python y se generaron los ejecutables Windows; el script comprobó que ambos archivos lleven la versión declarada en `version.py`. No se volvió a ejecutar la suite de pruebas ni la interfaz gráfica en esta pasada.

Validado en Linux con Python 3.11 y Node 22:

- `python -m unittest discover -s tests -v`: **95 pruebas recopiladas, 92 aprobadas y 3 omitidas** porque los extras opcionales `pypdf`, `python-docx` y `hypothesis` no están instalados en el intérprete de pruebas.
- `npm ci` y `npm test`: aprobados; las pruebas DOM cubren carga, búsqueda segura, envío de adjuntos solos o con texto y conservación de pendientes tras errores/cortes. npm reportó **0 vulnerabilidades**.
- Ruff (`ruff check .`), `python -m compileall -q .`, sintaxis de JavaScript y `git diff --check`: aprobados.
- `python evaluar_modelo.py --validar`: **24 casos válidos**, sin ejecutar inferencia ni certificar calidad. `python evaluar_busqueda.py --validar` y `python evaluar_busqueda.py`: corpus válido y **6/6 hit@1** sintético; el resultado no mide documentos reales.
- No se probaron inferencia real de Ollama/Anthropic, OCR real ni voz local; el sandbox no tiene esos servicios, idiomas ni claves configuradas. No se verificó esta iteración en un navegador real.

El archivo `AUDITORIA_Y_PLAN.md` conserva los hallazgos originales para mantener trazabilidad; `GUIA_TALLER.md` describe el estado actualizado.
