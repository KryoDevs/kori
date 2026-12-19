# Revisión de Kori — diciembre de 2026

## Alcance y hallazgos

Revisión estática focalizada en el arranque, el puente local, mascota, interfaz y pruebas; no es una auditoría integral ni una prueba de seguridad en Windows.

- **Corregido:** el arranque automático de Ollama comprobaba si la URL *contenía* `localhost` o `127.0.0.1`, por lo que una URL remota con ese texto podía provocar un arranque local innecesario. Ahora se comprueba el host exacto y se rechazan URL malformadas.
- **Corregido:** pulsaciones repetidas durante la apertura de la mascota web podían solicitar varias ventanas. El botón queda bloqueado hasta terminar la solicitud.
- **Mejorado:** la mascota Tk puede ocultarse o mostrarse desde su menú y desde el chat; se guarda la preferencia junto a su posición. Al arrancar oculta se abre el chat para poder recuperarla. Se detiene su temporizador mientras está oculta.
- **Compatibilidad importante:** el instalador actual (`build_windows.ps1`) empaqueta `desktop_web.py`, no `desktop.py`. La mascota nativa mejorada se usa ejecutando `python desktop.py` con las dependencias de escritorio instaladas. En la interfaz web el botón con icono de ventana activa/desactiva Picture-in-Picture, solo si el navegador o WebView lo soporta; no se abre automáticamente al iniciar. Para integrar una mascota nativa en el instalador hace falta diseñar y probar un puente entre WebView y una ventana nativa, y coordinar su ciclo de vida y el servidor compartido.
- **Documentación inconsistente:** `LEEME.md` presenta tanto la mascota nativa como el instalador web; conviene separar claramente ambas modalidades y requisitos.
- **Mantenibilidad:** `kori.py` y `desktop.py` concentran muchas responsabilidades. Extraer gradualmente rutas, servicios, estado y UI detrás de interfaces pequeñas, manteniendo pruebas de regresión.
- **Concurrencia y rendimiento:** el servidor utiliza `ThreadingHTTPServer` y estado compartido; revisar las rutas que modifican conversaciones y cancelaciones con pruebas de concurrencia. Medir latencia, tamaño de respuestas y consumo antes de aplicar cachés; evitar sondeos innecesarios y actualizar solo lo que cambia.
- **Accesibilidad:** animaciones web respetan `prefers-reduced-motion`; falta ofrecer una preferencia equivalente y persistente para la mascota nativa y probar navegación con teclado y lector de pantalla.

## APIs candidatas (propuestas, no implementadas)

1. `GET /api/capacidades`: capacidades y versiones efectivamente disponibles, incluido soporte de mascota nativa, con contrato estable. El soporte de Picture-in-Picture debe detectarse también en el cliente.
2. `GET /api/salud`: salud resumida del servidor y proveedores sin exponer rutas, credenciales ni contenido de conversaciones; separar estados rápido y detallado.
3. `GET /api/operaciones/{id}` y cancelación: progreso uniforme para descargas e importaciones, con expiración y límites de recursos.
4. `GET /api/eventos` (SSE): estados de chat y operaciones para reducir sondeos, con desconexión, reconexión y límites de clientes.
5. `GET/PATCH /api/preferencias/interfaz`: preferencias validadas de movimiento y mascota; no asumir que una petición HTTP pueda abrir una ventana del navegador sin interacción del usuario.

Mantener autenticación y controles de origen existentes, validar entradas y permisos, definir errores/versionado y añadir pruebas antes de publicar nuevas rutas. Evitar duplicar rutas ya existentes como `/api/estado`, `/api/modelos/descarga` y `/api/archivos` sin justificar diferencias.
