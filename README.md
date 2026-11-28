# Kori

Asistente personal local en español con Ollama y proveedor de nube opcional. Servidor Python e interfaz web sin dependencias obligatorias.

## Ejecutar

Python **3.10+**:

```bash
python kori.py
```

En Windows también puedes usar `iniciar_kori.bat`. Para respuestas locales necesitas Ollama y un modelo con soporte de herramientas. El taller manual funciona sin inferencia.

## Buscar y adjuntar archivos

En el chat, usa el clip o arrastra hasta cinco archivos (máximo 1 MB cada uno) para extraerlos localmente y adjuntar el texto al siguiente mensaje. El icono de búsqueda permite consultar la biblioteca personal o un proyecto registrado; desde ahí puedes quitar documentos de la biblioteca. Kori conserva el texto extraído en `data/taller.sqlite3`, no el archivo original. En Nube o Claude Code, los adjuntos o resultados que uses se envían a Anthropic; consulta la [guía de privacidad y búsqueda](GUIA_TALLER.md#flujos-de-proyecto-aprendizaje-y-transparencia).

## Historial, borradores y diagnóstico

El botón **Historial** conserva hasta 30 conversaciones con hasta 200 mensajes cada una en `data/`; permite buscar títulos, renombrar, reabrir o eliminar. **Nueva conversación** archiva el chat actual en vez de borrarlo. Cada pestaña conserva su propio ID de conversación y sus borradores en `sessionStorage`, por lo que dos pestañas no escriben por accidente en el chat seleccionado por la otra. Al crear una conversación nueva, puedes mover el borrador actual o dejarlo guardado en la conversación anterior. Los adjuntos se procesan en Kori al adjuntarlos y quedan en la biblioteca local según la sección anterior.

En mensajes anteriores aparece **Editar y reenviar**. La corrección crea una rama desde ese turno: conserva intacta la conversación original y sus respuestas posteriores, y vuelve a generar en la rama nueva. Si un turno se interrumpe, Kori recupera el texto y los adjuntos realmente enviados; si ya estabas escribiendo otro borrador, no lo reemplaza y ofrece guardarlo/restaurarlo aparte.

El indicador de estado del panel abre un diagnóstico con los requisitos de Ollama, Anthropic y Claude Code. Si el servidor Kori no responde, el destino de datos figura como **desconocido** y no se atribuye el fallo a Ollama. El diagnóstico solo comprueba que Claude Code CLI está instalado; no verifica autenticación ni sesión. **Copiar diagnóstico seguro** excluye mensajes, archivos, rutas y claves. Bajo el compositor, **Qué se envía** abre el detalle de transparencia.

Las pruebas DOM de estas experiencias también se ejecutan con `npm test` (requiere jsdom de las dependencias del proyecto).

## Revisión de proyectos de software

`analizar_proyecto` detecta lenguajes y toolchains por los manifiestos y archivos del proyecto. Puede validar sintaxis localmente con Python/JSON y, si sus herramientas están instaladas, JavaScript, TypeScript, Go, Rust, PHP, Ruby, Bash y PowerShell. La validación usa parsers; no ejecuta el programa ni instala dependencias. Cuando falta un parser, Kori lo indica en vez de afirmar que el código está correcto.

También propone comandos de prueba, lint o compilación a partir de manifiestos conocidos. Son sugerencias, no ejecuciones: los scripts del proyecto solo se corren si los solicitas mediante el flujo seguro y apruebas la tarjeta de `ejecutar_comando`.

## Obsidian local

Conecta una carpeta de vault desde **Ajustes → Obsidian**. Kori busca y lee notas Markdown locales; crear una nota nueva siempre requiere aprobación con vista previa y no sobrescribe archivos. Consulta la [guía de privacidad y seguridad](LEEME.md#conectar-obsidian).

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
- [Auditoría inicial histórica](AUDITORIA_Y_PLAN.md)

## Comprobar

```bash
python -m unittest discover -s tests -v
python evaluar_modelo.py --validar
```

Consulta la guía para análisis estático, cobertura, pruebas generativas y navegador. Los datos personales se guardan en `data/`, excluido de Git. Por defecto el servidor escucha solo en loopback; no lo expongas directamente a internet.
