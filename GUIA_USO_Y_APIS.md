# Guía de Kori para escritorio

Actualizada: 19 de diciembre de 2026. Esta guía también se puede abrir desde **Guía de uso** dentro de Kori. La aplicación instalada abre una ventana propia con WebView2; usa un servidor local para comunicar su interfaz y su motor. La modalidad Tk (`desktop.py`) es distinta y no es la que empaqueta el instalador actual.

## Primeros pasos

1. Para trabajar en tu equipo, instala y ejecuta Ollama; descarga y selecciona un modelo compatible desde Ajustes. Necesitarás espacio y memoria. Prueba con un modelo pequeño y aumenta si tu PC lo soporta.
2. Abre Kori y selecciona **Local**. Escribe un objetivo, el contexto, tus restricciones y el formato deseado. Comprueba que el estado indique que el modelo está disponible.
3. Usa **Nueva conversación** para separar temas, el selector de proyecto para dar contexto, y el historial para recuperar sesiones. Al adjuntar documentos revisa qué extractos se envían al proveedor. Verifica las respuestas con fuentes o pruebas.
4. En **Herramientas** encontrarás Tutor, Experto, Flujo seguro, Cowork, Transparencia y Taller. En Herramientas → Permisos y herramientas puedes revisar un inventario orientativo del chat y cambiar el perfil con confirmación. Esos perfiles no son un sandbox y no cubren todos los controles de la aplicación. Diagnóstico muestra el estado y ayuda de conexión. Su botón «Consultar equipo» muestra métricas puntuales de sistema, CPU lógica, memoria y espacio del volumen del usuario, sin leer archivos ni enviar el resumen a una IA. Una IA puede inventar información, fallar o ignorar instrucciones: no sustituye el criterio profesional.

### Modos de IA

- **Local:** Ollama ejecuta el modelo en tu equipo. Sin coste por petición, aunque consume electricidad y recursos. Algunas funciones de red deben desactivarse con el modo sin internet; este no sustituye un firewall ni aísla procesos externos.
- **Nube:** Anthropic mediante API propia; necesita una clave y puede cobrar por uso. Una suscripción de chat no equivale necesariamente a saldo de API.
- **API:** un único proveedor a la vez, compatible con Chat Completions de OpenAI. Puede ser local o remoto. Compatibilidad de conexión no garantiza streaming, herramientas o calidad equivalentes.
- **Code:** usa Claude Code instalado y el proyecto elegido. Comprueba el alcance, los permisos y las aprobaciones; las condiciones del servicio pueden generar cargos.

## Descargas locales y parada

Kori permite una descarga de modelo a la vez. **Cancelar descarga** solicita que Kori deje de esperar; si la conexión está bloqueada, puede tardar en recibir datos o agotar su tiempo de espera. Ollama es un proceso separado y podría seguir descargando o conservar archivos parciales: comprueba el modelo y el espacio en disco en Ollama. Activar **Sin internet** también solicita parar la descarga de Kori, pero no desconecta ni detiene Ollama y no sustituye un firewall. No inicies otra descarga hasta que Kori indique que la anterior ya no está activa.

## Personalizar y consultar el equipo

En **Ajustes → Cómo responde Kori** elige español, inglés, portugués o el idioma del mensaje, y respuestas adaptables, breves o detalladas. Guarda las preferencias para las siguientes solicitudes de Local, Nube y API. Son indicaciones al modelo: la interfaz sigue en español, la calidad depende del modelo y el ajuste no afecta a Cowork ni Claude Code. Los permisos y aprobaciones no cambian.

En **Estado y diagnóstico → Estado del equipo**, consulta una muestra local de memoria y espacio. Puedes activar la actualización cada 10 segundos; se detiene al cerrar el panel o ante un error. No lee archivos, no recopila procesos ni envía estos datos al proveedor; tampoco explica por qué el equipo funciona lento. El panel muestra, cuando existen, tiempos de la última inferencia registrada; no son una medición en directo ni una comparación de rendimiento.

## Consultas de Git desde el chat

Git puede ejecutar programas configurados por un repositorio incluso durante una consulta de diferencias. Por eso Kori muestra la carpeta y pide aprobación individual antes de consultar Git; usa solamente repositorios y ejecutables Git de confianza. Esta acción exige el perfil Desarrollo, está bloqueada en modo sin internet y durante un flujo seguro de proyecto. Kori desactiva algunas extensiones, pero aún pueden ejecutarse filtros del repositorio: no es un sandbox. La aprobación se vincula a la carpeta resuelta, no congela toda la configuración ni evita cambios simultáneos. Al rechazarla, la consulta no se ejecuta. Para ver diferencias hay que indicar un archivo concreto; se bloquean nombres sensibles, carpetas ocultas y datos internos, y se muestran nombres de remotos sin URL. El archivo indicado se interpreta literalmente, no como un patrón Git. Si Git falla, Kori no interpreta una salida vacía como éxito; un historial fallido se marca como no verificado. Estas restricciones no detectan todos los secretos: el resultado puede contener información confidencial y enviarse al proveedor seleccionado.

## Detener el chat y comandos aprobados

**Detener** solicita parar la conversación y sus aprobaciones pendientes; no garantiza interrumpir un comando que ya comenzó ni revertir sus efectos. Si un comando supera el límite de 120 segundos, Kori intenta terminar su intérprete principal, pero los procesos hijos pueden continuar. Revisa cada comando antes de aprobarlo: se ejecuta con los permisos de tu usuario, sin sandbox, y puede requerir intervención manual para detener tareas que haya iniciado.

## Movimiento manual del puntero (experimental)

En Windows, **Herramientas → Mover puntero** permite introducir coordenadas enteras del escritorio virtual, revisar una vista previa numérica y aprobar un solo movimiento. Solo funciona con el perfil Desarrollo. La vista previa caduca a los 30 segundos; al aprobar, el servidor espera cinco segundos y ofrece **Detener**. Cerrar el diálogo intenta cancelar, pero si la conexión falla no hay garantía de que la parada llegue. No puede deshacer ni detener una acción que ya comenzó.

No se efectúan clics ni teclas, ni se envían coordenadas o capturas al modelo. Mover el puntero puede activar menús o efectos por proximidad y, si se pulsa un botón a la vez, provocar un arrastre. Kori comprueba los botones justo antes de mover, pero no puede impedir que se pulsen después de esa comprobación. Suéltalos y no los pulses. El escalado, huecos entre monitores y restricciones del sistema pueden afectar la posición final. Prueba primero en un entorno seguro y verifica el resultado. La comprobación de conexión local no identifica clientes remotos detrás de un proxy local. Aún no se ha verificado esta función con una sesión real de Windows/WebView2.

## Leer texto de la pantalla (vista previa y OCR local)

En **Herramientas → Leer pantalla**, pulsa **Elegir ventana o pantalla** y selecciona qué compartir en el selector del sistema. Kori toma una sola imagen y detiene la captura; no graba continuamente ni maneja el ratón. Si el selector no está disponible en la ventana instalada, guarda una captura PNG o JPG con Windows y usa **Abrir captura guardada**. La compatibilidad de selección depende de WebView2 y del sistema; debe verificarse en la instalación concreta.

Revisa la vista previa y pulsa **Leer texto localmente**. Necesitas [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) instalado, accesible en `PATH` y con el idioma español `spa`; no se instala automáticamente. El OCR solo se acepta desde conexiones que el servidor de Kori detecta como locales. La imagen se limita a 1 MB y 1600 píxeles por lado, y se usan archivos temporales que se eliminan al terminar, sin garantía de borrado seguro. Si cierras durante una lectura ya iniciada, puede terminar en segundo plano, pero su resultado se descarta.

Revisa el texto reconocido: puede contener errores, contraseñas o instrucciones ajenas. **Añadir texto al borrador** no lo envía automáticamente, pero lo guarda en el borrador de la ventana; cuando envíes el chat, el texto irá al proveedor seleccionado, incluso a la nube si ese modo está activo. La lectura no interpreta imágenes ni comprueba que el contenido sea verdadero.

## Configurar modelos gratuitos para el chat

En **Ajustes → Proveedor compatible**, selecciona una sugerencia. Solo rellena los campos: no guarda, no llama al servicio ni activa el modo. Crea una cuenta y una clave en el proveedor, comprueba los precios y las condiciones de datos, introduce la clave en Kori y selecciona **Probar conexión**. Para usar el almacén seguro, guarda primero la URL sin clave y después introduce y guarda la clave. Después selecciona **API**. **Consultar catálogo** muestra hasta 200 modelos y no garantiza que la clave funcione, que sean de chat o que tengan cuota gratuita. En OpenRouter se priorizan las variantes `:free`; no todas las opciones del catálogo son gratis. Al elegir **Probar respuesta real**, Kori pide confirmación y envía únicamente «Responde solo: Hola», sin historial ni herramientas. Puede consumir cuota o generar cargos. La prueba verifica una respuesta de texto en streaming, no herramientas ni disponibilidad futura. No pegues claves en el chat ni las compartas. Kori intenta usar el almacén seguro del sistema; si no está disponible, solo guarda en configuración local si así lo eliges.

- **Ollama:** local, sin clave ni cuota de API; limitado por tu hardware y los modelos instalados.
- **OpenRouter:** URL `https://openrouter.ai/api/v1`, modelo sugerido `openrouter/free`. Su router elige entre modelos gratuitos disponibles; la calidad y las características varían. Las variantes `:free` solo existen para modelos que las publiquen. No configures alternativas de pago si quieres mantener el uso gratuito. El límite y la disponibilidad cambian. [Router gratuito](https://openrouter.ai/docs/guides/routing/routers/free-router), [límites y privacidad](https://openrouter.ai/docs/faq).
  La prueba revisa el catálogo completo recibido (hasta 5 MB). Si el router no figura, mostrará una advertencia y no lo declarará inválido: al ser un router, la disponibilidad efectiva, la clave y la cuota se comprueban al enviar una solicitud, no con el catálogo.
- **Groq:** URL `https://api.groq.com/openai/v1`, ejemplo `openai/gpt-oss-20b`. Confirma en tu cuenta que el modelo esté en el plan gratuito y consulta cuota y términos. [Compatibilidad](https://console.groq.com/docs/openai), [límites](https://console.groq.com/docs/rate-limits).
- **Google Gemini:** URL `https://generativelanguage.googleapis.com/v1beta/openai`, ejemplo `gemini-3.5-flash-lite`. Confirma que tu proyecto y modelo tengan cuota gratuita: los límites se muestran en AI Studio y pueden cambiar. Revisa especialmente la política de uso de datos del plan gratuito y evita información sensible. [Compatibilidad](https://ai.google.dev/gemini-api/docs/openai), [precios y datos](https://ai.google.dev/gemini-api/docs/pricing), [límites](https://ai.google.dev/gemini-api/docs/rate-limits).

Las solicitudes de herramientas que requieren permiso muestran una aprobación individual, de un solo uso y con caducidad; al cambiar el perfil durante la espera, Kori vuelve a comprobarlo antes de ejecutar. No garantizan reversión de acciones ni aíslan procesos.

Una respuesta 429 suele indicar cuota o límite de velocidad: espera o revisa la cuenta y modelo. Los planes, precios, regiones, herramientas y límites pueden cambiar sin previo aviso; Kori no puede garantizar gratuidad, funcionamiento ni disponibilidad. No hay cambio automático a servicios de pago. El modo API del chat **no añade estos proveedores a Cowork**.

**Al cambiar de proveedor:** la clave anterior no se usa automáticamente para probar una URL distinta. Si usas el almacén seguro, elimina la clave anterior, guarda la URL nueva sin clave y luego guarda la nueva clave. Si eliges guardar en configuración local, la clave se almacena en texto legible. Si configuraste `KORI_OPENAI_COMPAT_API_KEY` en el entorno, retírala y reinicia antes de cambiar la URL. El campo de clave vacío no significa que no exista una clave guardada.

## Agencia, herramientas y Cowork

**Flujo seguro** ayuda a planificar cambios en un proyecto enfocado: plan → aprobación → cambios con diff y respaldo → pruebas aprobadas → resumen o reversión. La aprobación del plan no aprueba cada acción: examina cada escritura y comando individualmente. Los procesos aprobados pueden tener los permisos de tu usuario y producir efectos externos que un respaldo no revierte. No ejecutes comandos que no entiendas. En la fase de pruebas no se admiten comandos encadenados ni redirecciones; aun así, las pruebas y scripts del proyecto pueden ejecutar código y modificar el equipo con los permisos de tu usuario.

**Cowork** hace pasadas secuenciales de texto, no una empresa de agentes autónomos. El equipo puede tener entre dos y cuatro agentes: analista (planifica), especialista (propone), revisor (cuestiona) y síntesis (integra). El botón **Añadir síntesis final** incorpora un coordinador local al final, sin guardar automáticamente. Mismo modelo en distintos roles no equivale a revisiones independientes.

1. Abre Herramientas → Cowork IA y revisa roles y proveedores. Puedes añadir la síntesis final. Guarda los cambios del equipo.
2. Escribe el objetivo con contexto y límites, o elige una plantilla. Cada agente ve el objetivo y extractos acotados de los pasos previos, no toda la conversación. No lee archivos ni navega. Pega únicamente contenido permitido.
3. Para Anthropic, acepta explícitamente el envío y los posibles cargos antes de cada ejecución; si cambias el objetivo o el equipo debes volver a aceptarlo. Inicia y revisa cada paso. Se puede detener, pero una petición externa ya enviada podría finalizar o generar cargos.
4. Las sesiones se guardan localmente. Puedes consultar o eliminar una sesión; los eventos de auditoría no se eliminan con ella. Si una sesión queda interrumpida, reanudar puede repetir un paso y su coste; revisa la confirmación.

Los agentes no comprueban automáticamente hechos, no acceden a archivos, no ejecutan comandos y no navegan. El contexto previo está limitado y puede perder detalles; las respuestas se influyen entre sí. Solo admite Ollama y Anthropic, no el proveedor compatible del chat.

**Taller** organiza la redacción y revisión de documentos, pero no certifica fuentes, formato ni nota. La disponibilidad de OCR, PDF y corrector depende de herramientas opcionales. **Experto** cambia el enfoque; **Tutor** fomenta aprendizaje guiado; **Transparencia** expone datos de la ejecución, no garantiza que sean correctos.

## Ideas de APIs para futuras versiones

1. **Catálogo de capacidades** `GET /api/capacidades`: proveedor, herramientas compatibles, límites conocidos y última comprobación. Evitar prometer compatibilidad sin una prueba real.
2. **Diagnóstico normalizado** `GET /api/salud`: estado resumido sin secretos y códigos para conexión, clave, modelo y cuota. El diagnóstico actual ya dispone de pruebas de proveedores; ampliarlo en lugar de duplicarlo.
3. **Operaciones de larga duración** `GET /api/operaciones/{id}` y cancelación para descargas, importaciones y flujos; estados persistentes, límites y caducidad.
4. **Eventos locales** `GET /api/eventos` con SSE para progreso y reconexión, con control de recursos y autenticación.
5. **Perfiles de proveedor**: varias configuraciones y claves asociadas a su destino, prueba explícita, costes y consentimiento. Para Cowork necesitaría validar compatibilidad y proteger datos, cancelación y reanudación antes de admitir más proveedores.
6. **Biblioteca de plantillas** locales versionadas: objetivos, criterios y roles editables sin ejecutar nada al seleccionarlos; importación/exportación con validación.

Prioridades profesionales: pruebas reales en Windows del instalador y WebView2, accesibilidad y teclado, registro de errores sin datos sensibles, recuperación tras caídas, y separación gradual del motor y la interfaz. Toda API nueva debe conservar token local, validación de origen, límites de tamaño, permisos y confirmaciones; no exponerla a internet por defecto.
