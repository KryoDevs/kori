# Guía de desarrollo y soporte de Kori

## Componentes y alcance

- `desktop_web.py` inicia la aplicación instalada y el servidor local mediante `desktop_bridge.py`. La mascota integrada usa `mascota_ventana.py` y `static/mascota-escritorio.*`; `desktop.py` es una alternativa Tk separada.
- `kori.py` implementa conversación, rutas internas y orquestación. `politica_permisos.py` evalúa los perfiles; `riesgos_comandos.py` genera advertencias orientativas y `diagnostico_sistema.py` contiene métricas locales acotadas. `static/` contiene la interfaz de la aplicación.
- `adaptadores_ia.py` implementa transporte compatible con Chat Completions; `cowork.py` conserva el flujo secuencial de texto, actualmente Ollama/Anthropic. No asumir que todo proveedor admite las mismas herramientas.
- Para integrar agentes locales, el puente MCP de solo lectura es el punto de partida documentado en [Conectar Codex, Claude y otros agentes](LEEME.md#conectar-codex-claude-y-otros-agentes). El catálogo MCP también se descubre desde el cliente conectado. No hay API pública estable de Chat Completions de Kori.

## Preparar y probar

Usa Python 3.10 o posterior y Node. En una copia de desarrollo, desde la raíz:

```sh
python -m pip install -r requirements-dev.txt
npm ci
python -m ruff check .
python -m unittest discover -s tests -p 'test_*.py'
npm test
python evaluar_modelo.py --validar
```

Para pruebas reales de navegador instala Chromium y sus dependencias con Playwright y ejecuta `npm run test:browser`; el servidor de pruebas usa un directorio temporal. La compilación de Windows conserva el requisito Python 3.11 o posterior, aunque el núcleo sigue admitiendo Python 3.10; se describe en [LEEME](LEEME.md). CI prueba Windows y empaquetado, pero eso no sustituye probar instalación, mascota, transparencia, escalado y desinstalación en una máquina Windows real. No apuntes pruebas destructivas al perfil o a archivos personales.

## API interna y seguridad

Las rutas `/api/` son internas y pueden cambiar. El servidor usa loopback por defecto y exige `X-Kori-Token` para estas rutas; el token se genera al iniciar el proceso y no es una credencial permanente para publicar o compartir. Las peticiones de modificación también comprueban el origen. El modo remoto requiere autenticación y transporte seguro externo: no publiques el puerto en internet ni lo trates como servicio multiusuario. `GET /api/estado` expone información del entorno; `GET /api/sistema/resumen` ofrece memoria y volumen del usuario sin explorar archivos ni procesos. El resumen es una muestra puntual, no telemetría continua ni diagnóstico médico o de reparación.

Para cambios de configuración, la interfaz usa `POST /api/config`; `idioma_respuesta` acepta `es`, `en`, `pt`, `auto` y `detalle_respuesta` acepta `normal`, `breve`, `detallado`. Valores desconocidos se rechazan. Estas opciones son instrucciones para el modelo del chat, no traducción de la aplicación ni controles de autorización. El modelo puede no respetarlas; no afectan a Cowork ni a Claude Code.

Las herramientas, perfiles y aprobaciones se validan en código, no solo en el prompt. No agregues privilegios por defecto, acceso a rutas arbitrarias, telemetría, envío de datos o acciones de mantenimiento sin diseño específico, confirmación y pruebas. Las comprobaciones actuales no forman un sandbox y la reversión no cubre todos los efectos externos. No pongas claves, conversaciones, rutas sensibles ni tokens en incidencias, pruebas, capturas o registros.

## Reportar problemas y proponer mejoras

En la aplicación abre **Estado y diagnóstico → Copiar diagnóstico seguro** y revisa el resultado antes de compartirlo. Incluye versión, sistema, pasos, resultado esperado y real, y si ocurre en la aplicación instalada. No pegues claves, chats ni archivos privados. Puedes abrir una incidencia en [GitHub Issues](https://github.com/KryoDevs/kori/issues); es un canal voluntario y público, no garantiza respuesta inmediata. Las prioridades y tareas pendientes se mantienen en [PLAN_EVOLUCION_KORI.md](PLAN_EVOLUCION_KORI.md).

## Rendimiento, idiomas y aprendizaje

Antes de afirmar una mejora de rendimiento, mide tiempos comparables con el mismo modelo, equipo y carga. El panel muestra métricas disponibles del último turno registrado y permite muestreo local opcional cada 10 segundos; pueden faltar métricas o corresponder a una ejecución anterior. Las preferencias de idioma no equivalen a localización completa. No se añade entrenamiento automático, recopilación de feedback ni predicción de fallos del equipo: exigirían consentimiento, evaluación, privacidad y pruebas propias.

## Secretos y límites de la redacción

Los errores HTTP y de stream de Anthropic y del proveedor compatible, y los errores del diagnóstico de proveedores, ocultan la clave conocida en el mensaje antes de mostrarlo; también se eliminan algunos formatos comunes de token. Esto es una protección limitada: no detecta todos los secretos, transformaciones ni datos personales que un servidor pueda reflejar, y no cubre las respuestas normales del modelo. Revisa siempre cualquier contenido antes de compartirlo. `.gitignore` excluye archivos de entorno y algunas extensiones de claves nuevas, pero no elimina ni protege archivos ya rastreados. Ante una filtración, revoca y reemplaza la credencial.

## Ajustes y credenciales: límites de consistencia

La ruta de configuración valida campos antes de modificar keyring y serializa solicitudes simultáneas a esa ruta dentro del proceso. Otras operaciones que escriben `config.json` usan mecanismos distintos, por lo que esto no constituye una transacción global. JSON y el almacén del sistema no comparten transacciones: al cambiar la URL compatible con una clave en keyring se exige quitar la clave anterior, guardar la URL y guardar la nueva clave en pasos separados. Un fallo del disco o del almacén durante otros cambios todavía puede exigir revisar los ajustes; la auditoría se registra antes de aplicar el cambio y no prueba que haya terminado. No se ofrece garantía ante cortes de energía ni otros procesos escribiendo archivos.

CI comprueba además mínimos de cobertura en `politica_permisos.py` y `privacidad_errores.py`. Son barreras para regresiones, no una certificación de seguridad. Bandit sigue siendo informativo y sus alertas necesitan revisión.

## Lectura puntual de pantalla

`Herramientas → Leer pantalla` obtiene una imagen solo después de la selección del usuario o de abrir un archivo local. La vista previa permanece en la interfaz; al pedir OCR, `POST /api/pantalla/ocr` exige token, origen válido, conexión detectada como loopback y confirmación, y valida PNG, tamaño, dimensiones y concurrencia. `lectura_pantalla.py` usa el adaptador OCR local de `taller.extraer`: Tesseract debe estar instalado con `spa` y crea archivos temporales eliminados al finalizar, no con borrado seguro. La interfaz descarta respuestas obsoletas y solo incorpora texto al borrador tras un segundo clic; no ejecuta acciones ni envía al modelo. El servidor no puede verificar si un proxy local representa a un cliente remoto, y el reconocimiento de texto no debe tratarse como instrucción confiable.

### Dictado local (experimental)

El diálogo **Dictado local** graba por solicitud hasta 20 segundos y requiere permiso de micrófono. Requiere instalar por separado `whisper-cli` de [whisper.cpp](https://github.com/ggml-org/whisper.cpp) en PATH y colocar el modelo **multilingüe** `ggml-base.bin` en la carpeta `whisper` dentro del directorio de datos de Kori; el diálogo muestra la ruta. No se descarga nada automáticamente. El servidor acepta WAV PCM mono de 16 kHz y ejecuta el motor en español; elimina los temporales al terminar, sin garantizar borrado seguro. El motor debe ser confiable y no se ejecuta en un sandbox. El texto se revisa antes de añadirlo al borrador y solo se envía al proveedor si el usuario envía el chat. Cerrar el diálogo descarta la respuesta pendiente, pero no detiene una transcripción ya iniciada. La comprobación de loopback no identifica clientes remotos detrás de un proxy local. La disponibilidad del micrófono depende del permiso y del WebView instalado.

### Movimiento manual del puntero (experimental)

`control_mouse.py` implementa únicamente un paso manual: `preparar` valida perfil y límites y crea una autorización efímera de un uso; `ejecutar` exige confirmación y revalida perfil, vencimiento, límites y botones antes de llamar a `SetCursorPos`; `cancelar` serializa la parada con el inicio del movimiento. La espera es del servidor, no del reloj de interfaz. Las rutas requieren token, origen válido y conexión detectada como loopback. Una parada recibida después de comenzar no revierte la acción; una desconexión o proxy local impide garantías de identidad o cancelación. La lectura de botones y la comprobación de perfil son puntuales; no impiden cambios posteriores ni son transacciones con el sistema o la configuración. No se controla ninguna ventana, no hay clics, teclado ni llamadas desde el modelo. Tests con backend simulado; falta validar en Windows interactivo, escalados y múltiples monitores.

## Consultas Git y aprobación

`estado_git` exige perfil Desarrollo y aprobación individual, se bloquea en modo sin internet y en un flujo seguro. La confirmación muestra la carpeta resuelta y el sello se vuelve a comprobar tras aprobar. El comando ignora variables Git heredadas y configuración global/sistema, desactiva fsmonitor y diferencias externas/textconv, y evita bloqueos opcionales; sin embargo, la configuración y los filtros del repositorio aún pueden ejecutar código con los permisos del usuario. La carpeta se comprueba, pero la configuración del repositorio no se congela ni se verifica transaccionalmente. No tratar estas medidas como sandbox ni como garantía de que no habrá efectos externos.

## Pillow y la alternativa Tk

La aplicación instalada usa `desktop_web.py` y no necesita directamente Pillow; se retiró la dependencia explícita del entorno de compilación, sin desactivar la auditoría de lo instalado. Un entorno `.venv-desktop` existente puede conservar paquetes que ya no figuran en los requisitos: para una compilación limpia, revísalo y recréalo manualmente si corresponde, conservando lo que necesites. `desktop.py` es una alternativa Tk separada y requiere Pillow instalado por separado. La versión 13.0.0 tiene el aviso [GHSA-rr9w-vmjp-9cg9](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9), sin versión corregida declarada en el momento de revisión. El código propio revisado no usa `ImageMath`, condición descrita en ese aviso; eso no certifica el conjunto de dependencias ni ausencia de otros problemas. Consulta el aviso actualizado antes de usar Tk.

Para preparar la revisión del PR y registrar las pruebas interactivas aún pendientes, consulta [Validación manual en Windows](VALIDACION_WINDOWS_PR10.md). Es una lista sin ejecutar, no un certificado.
