# Diagnóstico de APIs y comparación de Kori

**Revisión:** 18 de diciembre de 2026  
**Alcance:** lectura del código y contraste con documentación oficial. No se enviaron prompts a proveedores ni se inspeccionó el contenido privado de `data/`. La prueba en Ajustes consulta los catálogos, pero no sustituye una conversación real.

## Qué se implementó

Kori ya tenía una API HTTP local para su interfaz y adaptadores de salida para Ollama, Anthropic y servicios compatibles con OpenAI Chat Completions. No exponía una API estándar para que otra aplicación consumiera a Kori como proveedor.

La versión 1.0.4 añadió `POST /api/proveedores/probar`, integrado en Ajustes para los tres proveedores:

| Proveedor | Consulta de diagnóstico | Qué confirma |
| --- | --- | --- |
| Ollama local | `GET /api/tags` | Servicio accesible y presencia del modelo configurado |
| Compatible con OpenAI | `GET /models` | Endpoint accesible y presencia del modelo configurado |
| Anthropic | `GET /v1/models` | Clave aceptada y presencia del modelo configurado |

La prueba no manda prompts ni genera contenido. La clave que se escribe y aún no se guarda solo se usa en esa petición; no se persiste ni se incluye en el resultado. Kori limita la espera a 8 segundos y la respuesta a 1 MB, no sigue redirecciones, no usa proxies y respeta el modo **Sin internet**. La validación de catálogo no comprueba saldo/crédito, generación, streaming ni llamadas a herramientas.

También se endureció el adaptador de Chat Completions: un evento SSE con JSON inválido, un evento con formato inesperado o un stream vacío ahora produce un error visible, en vez de parecer una respuesta correcta sin contenido.

En la iteración 1.0.5 se centraliza ese diagnóstico para la API de Kori y el puente MCP. Codex/Claude pueden consultar el catálogo sin enviar prompts. El puente también permite descubrir y leer skills activas, analizar repositorios sin ejecutar su código, buscar/leer archivos con los límites de Kori, leer memoria con límite acotado y detectar el proyecto enfocado aunque se haya guardado por nombre. El contenido de las herramientas MCP ahora pasa por un filtro heurístico para formatos comunes de credenciales. El filtro reduce exposición accidental, pero no sustituye inspección ni garantiza detección completa.

Se agregan skills concretas de QA/pruebas, APIs/MCP, DevOps de escritorio Windows, análisis de datos local y documentación técnica/académica. Cada una fija un flujo y una definición de evidencia; la selección automática las adjunta por tema. El MCP permite a Codex/Claude consultarlas y buscar/leer fragmentos acotados del proyecto, sin edición, ejecución de comandos ni conversación delegada.

## Diferencias frente a proyectos similares

| Proyecto | Capacidades documentadas | Diferencia actual de Kori |
| --- | --- | --- |
| **Ollama** | API nativa para chat, generación, embeddings y administración de modelos; también ofrece interfaces compatibles con OpenAI y Anthropic. [Documentación de API](https://docs.ollama.com/api/introduction) | Kori es un cliente/escritorio que usa Ollama; no reemplaza el servidor de inferencia de Ollama ni expone sus APIs estándar. |
| **Open WebUI** | Organiza herramientas/MCP/OpenAPI, voz, artefactos, búsqueda web y bases de conocimiento con extracción, fragmentos y citas. [Funciones](https://docs.openwebui.com/features/), [documentos y conocimiento](https://docs.openwebui.com/features/knowledge/), [herramientas y MCP](https://docs.openwebui.com/features/tools/) | Kori destaca por su mascota de escritorio, flujos de proyecto y aprobaciones locales. Le faltan una base de conocimiento con recuperación semántica y una superficie de integraciones entrantes tan amplia. |
| **AnythingLLM** | API de desarrollador documentada por instancia en `/api/docs`, claves API y operaciones para administrar espacios de trabajo, documentos y chat. [API y claves](https://docs.anythingllm.com/features/api) | Kori ofrece herramientas MCP de solo lectura para consultar estado/proyectos/tareas/memoria; todavía no ofrece una API de desarrollador general con claves y permisos por alcance. |
| **LM Studio** | Servidor local con API REST propia y endpoints compatibles con OpenAI y Anthropic. [Servidor local](https://lmstudio.ai/docs/developer/core/server) | Kori puede conectarse como cliente a LM Studio mediante Chat Completions, pero no cubre todavía toda su API nativa ni garantiza equivalencia de herramientas entre servidores. |

## Deficiencias y errores detectados

1. **“Configurado” se podía confundir con “conectado”.** El estado anterior reflejaba URL, nombre de modelo o clave guardados; no consultaba el servicio. El nuevo botón prueba el catálogo y muestra si el modelo aparece.
2. **El adaptador podía ocultar streams rotos.** Eventos mal formados se ignoraban y un stream sin texto podía pasar como respuesta vacía. Ahora se informa como error. Todavía hay que comprobar los formatos de stream de cada proveedor compatible.
3. **La API de Kori está pensada para su propio panel.** Las rutas `/api/*` requieren un token de la sesión local, y `/api/chat` devuelve eventos NDJSON propios de Kori. No son intercambiables con `/v1/chat/completions` ni con el formato de Ollama.
4. **La integración MCP no permite operar Kori desde Codex.** El servidor MCP ya expone consulta de estado, proyectos, tareas, memoria acotada, skills, análisis/búsqueda/lectura de código y diagnóstico de catálogo. Sigue sin iniciar una conversación de Kori ni aprobar/escribir por encargo de un cliente externo.
5. **La búsqueda es local e híbrida, pero no vectorial.** Kori usa FTS5/BM25 cuando está disponible, coincidencia léxica, expansión explícita y n-gramas; no usa embeddings. Eso es transparente y ligero, aunque puede perder pasajes relevantes cuando la pregunta usa vocabulario distinto. Open WebUI documenta extracción, fragmentación, recuperación y citas a fuentes. [Comparación de conocimiento documental](https://docs.openwebui.com/features/knowledge/)
6. **La entrada multimodal es limitada.** El adaptador compatible actual se centra en texto, streaming y llamadas a herramientas; todavía no implementa una compatibilidad general de visión/audio/embeddings con los distintos backends.
7. **La instalación personal no tiene aún una API estable para automatizaciones.** El modo de escritorio usa el mismo backend local, pero falta una guía versionada para scripts, gestión de claves de cliente y compatibilidad de endpoints. Para un proyecto personal esto es una capacidad pendiente, no un problema de distribución.
8. **El selector de skills necesita una evaluación más amplia.** Se verificó el enrutamiento de cinco solicitudes representativas para las nuevas áreas. Falta medir falsos positivos y falsos negativos con una colección mayor de pedidos reales y anónimos.

## Siguiente orden recomendado

1. **API compatible con OpenAI para clientes externos:** `GET /v1/models` y `POST /v1/chat/completions`, con streaming SSE, clave API propia, enlace exclusivo a `127.0.0.1`, límites de solicitudes y una lista explícita de modelos. No reutilizar el token interno del panel.
2. **API local de trabajo:** rutas versionadas `/api/v1/projects`, `/documents`, `/search`, `/skills` y `/providers/health`, cada una con scopes separados, validación de rutas, límites de tamaño y auditoría local. Mantener lectura como valor inicial; escritura exigiría confirmación en Kori.
3. **Recuperación documental:** embeddings opcionales locales, ingesta incremental, borrado sincronizado e índices reconstruibles. Comparar calidad contra la búsqueda léxica actual y devolver citas a archivo y página.
4. **Compatibilidad real de proveedores:** una matriz de verificación para Ollama, LM Studio y APIs Chat Completions que cubra catálogo, generación, streaming, herramientas, cancelación, límites y errores. El diagnóstico actual solo confirma catálogo.
5. **Operación desde Codex:** usar app-server/SDK o acciones MCP de alcance específico, con confirmación visible para editar o ejecutar; no habilitar acceso genérico al sistema.
6. **Multimodalidad:** incorporar visión, voz y embeddings por backend y mostrar las capacidades comprobadas del modelo activo.

Kori no necesita clonar todas las funciones de los proyectos comparados. Para su uso personal, la prioridad es mantener privacidad/localidad, mejorar diagnóstico y compatibilidad, y hacer que las funciones actuales —mascota, chat, documentos y flujo seguro— funcionen de manera consistente desde el instalable.
