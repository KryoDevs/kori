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

## Qué quedó implementado

- Formulario guiado y expedientes separados y persistentes.
- Biblioteca de plantillas Word, conservadas como registros independientes al importar cada copia. Se muestran sus campos y fecha.
- Importación por selección o arrastrar y soltar: TXT, Markdown, DOCX, referencias BIB y, con adaptadores, PDF e imágenes.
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
- Limpieza manual y confirmada de respaldos anteriores a los últimos 100; no borra documentos originales.
- Pruebas de regresión, propiedades opcionales, DOM, prueba de navegador preparada, análisis estático y CI ampliado a Windows.
- Batería de 24 tareas para comparar modelos sin ejecutar las herramientas que solicitan.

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

La búsqueda del taller sigue siendo local: normaliza acentos y palabras frecuentes, busca términos completos, ordena por cobertura y relevancia FTS5 y devuelve archivo/página/línea. SQLite sin FTS5 conserva el fallback léxico. No necesita paquetes Python adicionales ni transmite las fuentes.

Benchmark sintético reproducible (no carga `data/`, no usa red ni modelos):

```bash
python evaluar_busqueda.py --validar
python evaluar_busqueda.py
```

El conjunto versionado está en `evaluaciones/busqueda.json`. Incluye una paráfrasis sin coincidencias literales para mostrar una limitación del enfoque. La puntuación actual en este entorno fue **hit@1 0,833, hit@3 0,833 y MRR 0,833 (5 de 6)**; la consulta semántica prevista no recupera su fuente. Es una comprobación del ranking sobre seis textos sintéticos, **no una medida de calidad en tus documentos reales**. Antes de decidir embeddings, conviene evaluar consultas representativas anonimizadas y sus pasajes correctos; si predominan sinónimos/paráfrasis, añadir vectores puede ser útil, pero también exige modelo de embeddings, almacenamiento, pruebas de privacidad y recursos.

### Voz, OCR y visión local

- **Dictado:** usa `SpeechRecognition`/`webkitSpeechRecognition` del navegador cuando exista. No es reconocimiento local garantizado; el servicio del navegador puede enviar audio fuera del equipo. Kori lo desactiva al activar «Sin internet».
- **Lectura en voz alta:** usa `speechSynthesis` del navegador. Con internet puede usar cualquiera de sus voces; en «Sin internet» filtra estrictamente por `SpeechSynthesisVoice.localService === true` y por voz española, y si no existe no habla. No necesita un paquete Python adicional ni envía texto a una voz remota en ese modo. Kori no incluye un motor propio de ASR/TTS.
- **Imágenes:** el taller puede hacer **OCR local** de PNG/JPG con el ejecutable Tesseract y el paquete de idioma `spa`. El panel distingue ahora si existe el ejecutable y si responde que tiene español instalado. El OCR extrae caracteres; no comprende escenas/gráficos. PDF escaneado: convertir antes sus páginas a imágenes.
- **Visión por modelo:** el chat no envía imágenes a modelos locales; no basta con instalar un modelo multimodal de Ollama. Hace falta integrar adjuntos y comprobar que el modelo/runtime elegido acepte imágenes.

En la inspección inicial faltaban en el intérprete base `pypdf`, `python-docx` y `keyring`; los instalé solo en un entorno temporal para probar también esas rutas opcionales. No hay servidor/CLI de Ollama ni Tesseract con `spa` en este sandbox, y no hay navegador con voz local verificable: no se pudo hacer inferencia, OCR ni TTS real aquí. Son requisitos opcionales según las funciones usadas, no dependencias obligatorias del núcleo. `requirements-documentos.txt` instala `pypdf`, `python-docx` y `keyring`; Ollama, Tesseract más `spa` y las voces/sistemas de voz se instalan por separado. No se añadió ningún paquete nuevo al proyecto.

### Proveedor alternativo y despliegue

El modo **Nube** de Kori sigue usando la API de Anthropic y su cliente HTTP de biblioteca estándar; requiere una API key y conexión. Se añadió además **Claude Code** como agente opcional que Kori invoca mediante el CLI instalado: es una integración de interfaz/herramientas, no un nuevo proveedor API ni un reemplazo de Nube. Este entorno no tiene `claude` instalado ni autenticado, por lo que aquí se validó con procesos simulados, no con una inferencia real; la prueba local requiere instalar el CLI, iniciar sesión y seleccionar un proyecto.

Kori está diseñada como aplicación local Python + Ollama + carpeta `data/`, no como frontend/serverless. No se desplegó en Vercel ni se añadieron tablas, funciones o sincronización Supabase: no son necesarios para probar la versión local y supondrían diseñar autenticación, políticas RLS, residencia y respaldo de datos antes de subir conversaciones/documentos. No se modificó infraestructura ni se encontró una dependencia de Supabase/Vercel en el código del producto. Si el producto necesita sincronización multiusuario/web, primero se debe diseñar ese alcance explícitamente.

## Arquitectura y límites pendientes

Módulos especializados:

- `seguridad.py`: integridad, escritura atómica, validación XML y conexiones HTTP controladas.
- `documentos.py`: lectura, plantillas y generación de documentos.
- `taller.py`: almacenamiento SQLite, fuentes, versiones y adaptadores.
- `busqueda.py`: normalización, recuperación FTS5/fallback y ranking léxico del taller.
- `static/taller.js`: interfaz del taller.
- `static/voz.js`: selección de voces; en modo sin internet solo admite voces locales españolas.
- `evaluar_modelo.py`: comparación manual asistida de modelos.
- `evaluar_busqueda.py`: benchmark local reproducible de búsqueda.

La modularización es gradual: esta iteración extrajo búsqueda a `busqueda.py` y aisló la política de voz en `static/voz.js`; el enrutamiento, proveedores y conversación de `kori.py` siguen en el módulo principal. No se reentrenaron pesos ni se descargó un modelo mayor. La memoria sigue siendo contexto. La mejora proviene de fuentes, herramientas, permisos y comprobaciones.

Quedan expresamente fuera de esta entrega: búsqueda por embeddings/FAISS/Chroma (hay búsqueda textual FTS5), fine-tuning, multiagentes autónomos, sincronización de cuentas de Zotero, edición visual de cualquier Word, comparación visual de formato, certificación APA y evaluación semántica infalible. No se instalaron stacks alternativos solo por haberlos mencionado: primero conviene medir si la búsqueda y el modelo actuales resuelven tus tareas.

La aprobación humana, la validación de citas y la revisión final del documento siguen siendo necesarias.


## Resultado de verificación de esta iteración

En Linux/Python 3.11, usando un entorno virtual temporal con dependencias de desarrollo y adaptadores de documentos:

- **62 pruebas ejecutadas: 62 aprobadas**, incluidos PDF y Word con `pypdf` y `python-docx` instalados en ese entorno temporal.
- Ruff: `python -m ruff check .` aprobado; compilación Python, comprobación sintáctica de los JavaScript y `git diff --check` aprobados.
- **Cobertura de sentencias: 51% total** (`kori.py` 44%, `documentos.py` 92%, `seguridad.py` 90%, `taller.py` 82%, `busqueda.py` 94%, `evaluar_busqueda.py` 70% y `evaluar_modelo.py` 69%). No representa cobertura total de escenarios.
- `npm ci` y `npm test` aprobados; interfaz DOM y política de voces locales pasan, con **0 vulnerabilidades** reportadas por npm.
- `python evaluar_modelo.py --validar`: **24 casos válidos**, sin inferencia ni certificación de calidad. `python evaluar_busqueda.py`: **5/6 hit@1** en el corpus sintético; la paráfrasis semántica no recupera la fuente prevista.
- La prueba Playwright se intentó, pero no pudo iniciar porque falta el ejecutable Chromium de Playwright. No se verificó la interfaz en un navegador real.
- No se probó inferencia real de Ollama/Anthropic, OCR real ni voz local: el sandbox no tiene Ollama ni Tesseract/`spa`, y no hay claves de proveedor configuradas. Los cambios de voz solo se probaron con voces simuladas.

El archivo `AUDITORIA_Y_PLAN.md` conserva los hallazgos originales para mantener trazabilidad; `GUIA_TALLER.md` describe el estado actualizado.
