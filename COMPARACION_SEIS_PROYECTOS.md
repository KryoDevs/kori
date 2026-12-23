# Comparación de seis proyectos útiles para Kori

**Corte documental: 19 de diciembre de 2026.** Kori es un programa instalable; WebView2 es una tecnología interna de su ventana, no una propuesta para convertirlo en un sitio web. Esta comparación busca ideas aplicables a esa experiencia, no sustituir Kori ni adoptar todas las funciones de otros productos.

**Método y límites:** revisión de los README y licencias principales en las revisiones identificadas abajo, y contraste con el código y guías de Kori. Las capacidades de los otros proyectos son lo que sus autores documentan: no instalamos, ejecutamos, medimos ni auditamos esos proyectos, sus servicios o modelos. Tampoco probamos en esta comparación el instalador de Kori, WebView2, micrófono, OCR ni control del puntero en un Windows interactivo. No se realizó una evaluación legal. Las versiones, licencias, precios, capacidades y condiciones pueden cambiar.

## Punto de partida de Kori

- **Escritorio:** aplicación instalada para Windows con ventana WebView2 y mascota, servidor local interno y Ollama separado. La modalidad `desktop.py` con Tk es una alternativa distinta.
- **Modelos:** Ollama, Anthropic, Claude Code y un proveedor compatible con Chat Completions; las funciones dependen del proveedor y del modelo. No hay cambio automático de proveedor ni comprobación general de compatibilidad de herramientas.
- **Documentos:** biblioteca local con búsqueda léxica y fuentes; no hay índice semántico de embeddings. El puente MCP de Kori ofrece consultas de solo lectura; no equivale a un cliente MCP general que ejecute herramientas externas.
- **Voz y pantalla:** dictado Whisper local optativo, con motor y modelo instalados aparte; OCR puntual de una imagen elegida, también con motor externo. Los textos son revisables y no se envían automáticamente. Todavía no se validaron los dispositivos reales en Windows/WebView2.
- **Acciones:** perfiles y confirmaciones; flujo de proyecto con respaldos y reversión limitada. El puntero experimental solo permite un movimiento manual aprobado; no hay clic, teclado ni control visual por IA. Los comandos aprobados tienen los permisos del usuario y **no hay sandbox**.

## Resumen ejecutivo

| Proyecto | Qué documenta | Diferencia y aporte concreto para Kori | Prioridad sugerida |
| --- | --- | --- | --- |
| [Open Interpreter](https://github.com/openinterpreter/openinterpreter/tree/60fe0c1209337e5b38000907ee2ea8139923c303) | Agente de programación, permisos, ejecución con aislamiento nativo declarado, estándares MCP/ACP y una skill de pruebas de interfaces que puede usar herramientas externas. | Estudiar el diseño del ejecutor y de los límites de acciones; Kori ya solicita aprobaciones, pero no aísla procesos ni controla interfaces por IA. No asumir que el aislamiento ajeno pueda trasladarse sin diseño y prueba. | **Alta**, primero diseño y VM; no habilitar control autónomo todavía. |
| [Jan](https://github.com/janhq/jan/tree/49a84bdeaebdfc0f36c00f252eb638f516a48432) | Programa de escritorio con modelos locales, proveedores remotos, asistentes, servidor compatible y MCP. | Mejorar el inventario de modelos: origen, requisitos, capacidad comprobada, tamaño y estado. Kori usa Ollama por separado y ya ofrece alternativas visibles; no necesita cambiar de motor de inmediato. | **Alta**, enfocada en experiencia instalada. |
| [AnythingLLM](https://github.com/Mintplex-Labs/anything-llm/tree/72c99d3bb500739e49d0801cd95c2a9bf7cab0d4) | Escritorio y despliegue Docker; documentos, agentes, MCP, modelos locales/remotos, enrutamiento y tareas programadas. El README atribuye la capacidad multiusuario con permisos a Docker. | Comparar recuperación y citas con la biblioteca actual; estudiar índices locales opcionales y sincronización de borrados. No copiar el cambio automático de proveedor ni las tareas programadas sin controles explícitos. | **Alta** para calidad documental; **posterior** para automatización. |
| [Open WebUI](https://github.com/open-webui/open-webui/tree/8f8ff29b4c6e869049ccc915b2d73ab5ff3f03d4) | Plataforma autoalojada para modelos locales/remotos, ACP y ecosistema de sincronización de conocimientos y herramientas; también enlaza una aplicación de escritorio separada. | Tomar como referencia sincronización incremental, herramientas e inventario de integraciones, manteniendo Kori como programa instalado. La licencia principal incorpora condiciones de marca; no copiar código sin revisión específica. | **Media-alta** para biblioteca; **posterior** para integraciones. |
| [Leon](https://github.com/leon-ai/leon/tree/c14505b84df0dfb7c5c82af9a43555af3e8087a9) | Asistente personal; su rama de desarrollo describe herramientas, memoria, contexto progresivo y trabajadores aislados. El escritorio 2.0 aún no estaba publicado en la revisión. | Diseñar memoria editable por categorías y caducidad, junto con contratos de herramientas y manejo de errores. No presentar su versión de desarrollo como producto de escritorio ya terminado. | **Media**, después de permisos y pruebas. |
| [Local AI Assistant with Voice](https://github.com/jposn3r/local-ai-assistant/tree/9db767a261b29316f27f2a298464f80a1dff8739) | Guía de integración de Ollama, Open WebUI, Faster Whisper, Kokoro y Home Assistant; requiere varios componentes, Docker/WSL2 en el montaje descrito. | Referencia de arquitectura de voz y domótica, no aplicación instalable única equivalente. La guía usa ejemplos de voz en inglés; no demuestra calidad española ni privacidad de todos los dispositivos. | **Media** para voz; domótica **posterior y optativa**. |

La prioridad expresa utilidad estimada para los objetivos de Kori, no una puntuación de seguridad, rendimiento o calidad medida. **OpenUltron se revisó aparte** y no se incluye como uno de estos seis; no se instaló ni se copió.

## Análisis por proyecto

### 1. Open Interpreter: ejecución y observabilidad

En la revisión consultada, el README describe un agente de programación con protocolos y skills compartidas, y afirma que ejecuta comandos con aislamiento nativo en macOS, Linux y Windows. Para pruebas de interfaces menciona `agent-browser` y `trycua` como herramientas del ecosistema. Son declaraciones documentales, no una evaluación independiente del aislamiento.

**Para Kori:** antes de ampliar el control del equipo, especificar una interfaz separada de ejecución que describa acción, argumentos, destino, permisos y resultado. Comparar posibles límites de proceso, red y sistema de archivos con pruebas propias. Las aprobaciones de Kori seguirían siendo necesarias: aislamiento y permiso son controles distintos. No convertir sin más un comando libre o la salida de un modelo en una acción autorizada.

**Riesgos y límites:** las acciones de interfaz pueden afectar la ventana equivocada; los procesos hijos y efectos externos pueden sobrevivir a una cancelación. Falta verificar focos, DPI, ventanas, acceso y recuperación en Windows real. No se ha analizado el sandbox de Open Interpreter ni se asegura que cubra esos casos.

### 2. Jan: elegir modelos desde el escritorio

Jan documenta descargas y ejecución de modelos locales, proveedores externos, asistentes, un servidor compatible con OpenAI y MCP. Su README incluye Windows; eso no equivale a verificar aquí su instalador ni el funcionamiento de todos los motores y equipos.

**Para Kori:** una ficha por modelo con tamaño, memoria estimada marcada como estimación, origen de descarga y capacidades realmente comprobadas. Diferenciar «configurado», «servidor accesible», «modelo disponible» y «generación/herramientas verificadas». Kori ya ofrece pruebas de conexión y una prueba de generación explícita: extenderlas sin mandar conversaciones personales automáticamente.

**Riesgos y límites:** licencias y pesos de los modelos son independientes del código de Jan; GPU, RAM y compatibilidad dependen del equipo. Un endpoint compatible puede ser remoto o estar detrás de un proxy.

### 3. AnythingLLM: documentos y flujos

Su README documenta ingesta de documentos, agentes, modelos locales y externos, tareas programadas y enrutamiento configurable; distingue que el soporte multiusuario con permisos se refiere a Docker. También documenta telemetría configurable y conexiones externas que pueden mantenerse incluso si se desactiva.

**Para Kori:** añadir primero una evaluación reproducible de búsqueda local sobre documentos de prueba, con preguntas, respuestas esperadas y citas. Solo después considerar embeddings locales opcionales, actualización incremental y eliminación sincronizada, con una opción para reconstruir el índice. Mantener la búsqueda existente como alternativa ligera.

**Riesgos y límites:** un índice puede conservar fragmentos después de borrar el documento si no se implementa limpieza; embeddings o agentes externos pueden transmitir información. No agregar enrutamiento automático a nube o tareas programadas que actúen sin consentimiento y confirmación por acción.

### 4. Open WebUI: biblioteca e integraciones

Su README identifica Ollama, APIs compatibles y ACP; en el ecosistema enlaza un sincronizador de bases de conocimiento y una capa de terminal. La aplicación de escritorio enlazada es un proyecto aparte, no evidencia de que todas las capacidades o condiciones sean idénticas entre distribuciones.

**Para Kori:** estudiar un inventario de integraciones que indique origen, datos enviados, permisos, configuración y desconexión, y un sistema de sincronización documental con indicación de errores por archivo. Un cliente MCP futuro debería pedir consentimiento y controlar cada capacidad; el puente MCP actual de Kori es de lectura y resuelve otro problema.

**Riesgos y límites:** la licencia principal revisada incluye condiciones de marca y excepciones específicas, y el repositorio declara historial de licencias. Hay que revisar el archivo exacto, sus componentes y obligaciones antes de reutilizar código; no se asume que todo sea MIT ni se requiere copiarlo para aplicar ideas generales.

### 5. Leon: memoria y capacidades declaradas

La rama `develop` consultada dice que Leon 2.0 de escritorio estaba en desarrollo y que la vista previa disponible era una aplicación web incompleta. Describe herramientas con funciones y dependencias declaradas, administración progresiva del contexto, memoria y ejecución de herramientas en trabajadores separados.

**Para Kori:** diseñar memoria local optativa con vista de origen, categorías, fecha de última edición, vencimiento y controles de editar/borrar/exportar. Definir para cada herramienta qué lee, modifica, ejecuta o transmite, y cómo reporta resultados parciales. Evitar inferir secretos o conservar información personal automáticamente.

**Riesgos y límites:** separar trabajadores no demuestra aislamiento de seguridad. Borrar memoria debe contemplar también historial, respaldos e índices; no prometer borrado seguro sin implementarlo y comprobarlo. No se ha verificado la calidad de memoria de Leon ni su escritorio futuro.

### 6. Local AI Assistant with Voice: integración de voz

Es principalmente una receta que combina servicios existentes: Ollama, Open WebUI, reconocimiento de voz, síntesis y Home Assistant. El montaje descrito usa Docker Desktop/WSL2 y distintos procesos. Sus ejemplos de idiomas para la integración de voz son en inglés y los requisitos de recursos son los declarados por el autor, no mediciones de Kori.

**Para Kori:** documentar y probar por separado cada etapa: permiso de micrófono, captura acotada, transcripción española local, revisión de texto, envío voluntario y lectura en voz. Comprobar primero micrófono y Whisper reales; comparar después otras opciones de STT/TTS sin descargas silenciosas ni dependencia obligatoria de Docker.

**Riesgos y límites:** el tratamiento local depende de la configuración concreta de cada componente; una integración domótica puede comunicarse con dispositivos o servicios de terceros. Home Assistant sería opcional, con selección de entidades y confirmación por acción, no una autorización general para el hogar.

## Orden propuesto para aplicar ideas a Kori

1. **Consolidar el programa existente.** Probar en una VM Windows con instantánea la instalación/desinstalación, WebView2, teclado y escalado; comprobar micrófono/Whisper, OCR en español y movimiento manual, sin automatizar clics. Registrar versiones, pasos, resultado real y fallos. No equivale a las pruebas simuladas de CI.
2. **Modelos visibles y verificables — Jan.** Crear una matriz por proveedor para catálogo, respuesta, streaming, herramientas y cancelación. Cada prueba que envíe texto o incurra en costes requiere consentimiento. Criterio: estados distintos y resultados reproducibles con servicios simulados; comprobación manual opcional con proveedores reales.
3. **Biblioteca evaluada — AnythingLLM y Open WebUI.** Preparar un conjunto pequeño de documentos ficticios y evaluar recuperación y citas antes de introducir un índice opcional. Criterio: pruebas de ingesta, cambios, eliminación e índice reconstruible; medir y publicar resultados frente a la búsqueda actual, no prometer mejora sin medir.
4. **Permisos y ejecutor — Open Interpreter.** Diseñar contratos, aislamiento apropiado y acciones con vista previa/confirmación individual; probar consecuencias y cancelación primero en una VM descartable. Criterio: pruebas para permisos, destino alterado, foco cambiado, timeout, efectos parciales y recuperación. No implementar un control autónomo general como primer paso.
5. **Memoria personal — Leon.** Prototipo local y optativo, con acciones explícitas de ver/editar/borrar y documentación sobre historial y respaldos. Criterio: pruebas de consentimiento, persistencia, eliminación y exposición a proveedores; sin aprendizaje silencioso.
6. **Voz y domótica opcionales — Local AI Assistant.** Probar voz española con equipo y modelos reales antes de añadir otros motores; evaluar Home Assistant solo si el usuario lo desea. Criterio: pruebas de permisos, destinos, selección de dispositivos y confirmación, además de pruebas reales específicas.

Estos pasos son propuestas, no funciones ya implementadas. Su orden puede cambiar según los resultados de pruebas y las preferencias del usuario.

## Fuentes y licencias principales revisadas

Los enlaces apuntan a versiones concretas, para que la comparación no dependa del estado futuro de cada rama. Las licencias de componentes, modelos y dependencias pueden ser distintas a la licencia principal.

| Proyecto | Revisión examinada | Fuente y licencia principal en esa revisión |
| --- | --- | --- |
| Open Interpreter | `60fe0c1209337e5b38000907ee2ea8139923c303` | [README](https://github.com/openinterpreter/openinterpreter/blob/60fe0c1209337e5b38000907ee2ea8139923c303/README.md) · [Apache 2.0](https://github.com/openinterpreter/openinterpreter/blob/60fe0c1209337e5b38000907ee2ea8139923c303/LICENSE) |
| Jan | `49a84bdeaebdfc0f36c00f252eb638f516a48432` | [README](https://github.com/janhq/jan/blob/49a84bdeaebdfc0f36c00f252eb638f516a48432/README.md) · [aviso Apache 2.0 y atribución solicitada](https://github.com/janhq/jan/blob/49a84bdeaebdfc0f36c00f252eb638f516a48432/LICENSE) |
| AnythingLLM | `72c99d3bb500739e49d0801cd95c2a9bf7cab0d4` | [README](https://github.com/Mintplex-Labs/anything-llm/blob/72c99d3bb500739e49d0801cd95c2a9bf7cab0d4/README.md) · [MIT](https://github.com/Mintplex-Labs/anything-llm/blob/72c99d3bb500739e49d0801cd95c2a9bf7cab0d4/LICENSE) |
| Open WebUI | `8f8ff29b4c6e869049ccc915b2d73ab5ff3f03d4` | [README](https://github.com/open-webui/open-webui/blob/8f8ff29b4c6e869049ccc915b2d73ab5ff3f03d4/README.md) · [Open WebUI License](https://github.com/open-webui/open-webui/blob/8f8ff29b4c6e869049ccc915b2d73ab5ff3f03d4/LICENSE) · [historial](https://github.com/open-webui/open-webui/blob/8f8ff29b4c6e869049ccc915b2d73ab5ff3f03d4/LICENSE_HISTORY) |
| Leon | `c14505b84df0dfb7c5c82af9a43555af3e8087a9` | [README de `develop`](https://github.com/leon-ai/leon/blob/c14505b84df0dfb7c5c82af9a43555af3e8087a9/README.md) · [MIT](https://github.com/leon-ai/leon/blob/c14505b84df0dfb7c5c82af9a43555af3e8087a9/LICENSE.md) |
| Local AI Assistant with Voice | `9db767a261b29316f27f2a298464f80a1dff8739` | [README](https://github.com/jposn3r/local-ai-assistant/blob/9db767a261b29316f27f2a298464f80a1dff8739/README.md) · [MIT](https://github.com/jposn3r/local-ai-assistant/blob/9db767a261b29316f27f2a298464f80a1dff8739/LICENSE) |

Las referencias a licencias son orientativas y no autorizan por sí solas la reutilización de código, marcas, modelos o dependencias. En esta comparación no se incorporó código de esos proyectos.
