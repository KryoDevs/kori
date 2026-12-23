# Revisión de seguridad en curso

Este documento es un registro de trabajo, no una certificación ni una auditoría exhaustiva. Se revisaron las seis alertas de severidad media de Bandit y los puntos de errores inesperados indicados abajo; no se revisaron manualmente todas las 35 alertas bajas ni todas las rutas del proyecto. Los resultados de herramientas estáticas dependen de las versiones instaladas y no prueban que un hallazgo sea explotable o que no existan otros problemas.

## Análisis automatizado

- Bandit ejecutado sobre los Python del repositorio, excluyendo tests, skills, dependencias y entorno virtual: 41 alertas, 6 medias y 35 bajas, ninguna clasificada como alta por la herramienta. CI sigue usando `--exit-zero`: las alertas requieren revisión humana y no bloquean automáticamente el PR.
- `npm audit` no identificó vulnerabilidades conocidas en el árbol npm en esta ejecución. Esto no cubre binarios externos, dependencias Python ni la seguridad general del programa.
- Ruff y la suite de pruebas automatizadas se usan como regresión, no como pruebas de seguridad completas.

## Revisión de las alertas medias

1. **Tres usos de XML en `documentos.py` (B314/B318).** Antes de los parseadores se invoca `seguridad.validar_xml`, que usa Expat para rechazar declaraciones DTD y entidades; el paquete DOCX también limita entradas y tamaño descomprimido. Hay pruebas con DTD en UTF-8 y UTF-16. Bandit no reconoce este control. Aún se necesitan pruebas adversariales más amplias y mantener actualizado el runtime; esto no garantiza seguridad frente a todo XML o DOCX malicioso.
2. **Dos consultas en `taller.py` (B608).** La interpolación solo construye marcadores `?` según el número de IDs, mientras los valores se pasan como parámetros SQLite. No se confirmó inyección en esas dos consultas; se debe mantener ese contrato al modificarlas y revisar el resto de consultas por separado.
3. **Escucha de red en `kori.py` (B104).** Por defecto se usa loopback. La escucha remota exige configuración explícita y una clave de al menos 16 caracteres; Basic Auth sin TLS no cifra el tráfico. El código recomienda TLS o túnel privado y la aplicación instalada fuerza modo local. Un proxy local puede ocultar el origen real; no tratar loopback como garantía frente a proxies. Falta una evaluación completa de acceso remoto y despliegue.

## Corrección aplicada en este ciclo

Se evitó reflejar el contenido de excepciones **inesperadas** en las rutas revisadas de herramientas, chat, Claude Code, Cowork y estados de carga/descarga de modelos. Un mensaje de excepción podía contener datos sensibles y llegar a la interfaz, al contexto del modelo o a una sesión de Cowork. Las pruebas introducen datos ficticios y verifican que no aparezcan en resultados o eventos. Los errores esperados mantienen detalles útiles y otras rutas aún pueden reflejar información: esto no garantiza eliminación de secretos ni sustituye una revisión completa de registros, historial, errores de proveedores y extensiones.

## Pendientes prioritarios

- Revisar las alertas bajas, en especial ejecución de procesos, búsquedas de ejecutables en PATH, excepciones ignoradas y permisos de rutas. Los programas y comandos aprobados se ejecutan con los permisos del usuario; Kori no es un sandbox.
- Investigar la intermitencia observada en una prueba HTTP de Windows: se amplió su plazo, pero no se determinó la causa.
- Ampliar el análisis de dependencias Python y binarios externos; `npm audit` no los cubre.
- Probar instalación, micrófono, Whisper, captura y OCR en Windows/WebView2 real. Los tests actuales usan simulaciones.
- Diseñar control de Windows antes de habilitar acciones: destino inequívoco, vista previa vinculada a la acción y ventana, aprobación individual, comprobación de cambios de foco/destino, límites de tiempo y pasos, parada y pruebas en una VM con instantánea. No implementar entrada global automática sin comprobar riesgos y recuperación. Existe solo movimiento manual experimental por coordenadas; no hay clics, escritura ni control por IA. El movimiento no ha sido validado en una sesión real de Windows.

## Dependencias Python y detención de comandos

La resolución de `requirements-desktop.txt` en Linux/Python 3.11 eligió Pillow 12.3.0; `pip-audit` consultando PyPI informó 42 identificadores de avisos para esa versión, algunos potencialmente alias del mismo problema, corregidos según el servicio en Pillow 13.0.0. No se evaluó la explotabilidad de cada aviso en Kori. Se elevó el requisito de escritorio a `Pillow>=13,<14`, que requiere Python 3.11 o posterior, y se añadió un mensaje de comprobación a la compilación de Windows; el núcleo sigue admitiendo Python 3.10. Con la nueva resolución Linux/Python 3.11, `pip-audit` no reportó vulnerabilidades conocidas en `requirements-desktop.txt` ni en `requirements-documentos.txt`. La CI también audita las dependencias instaladas en el entorno de compilación Windows. Los rangos no son un lockfile y los resultados pueden cambiar; no cubren binarios externos ni garantizan ausencia de vulnerabilidades. Los ejecutables ya instalados no se actualizan solos y deben reconstruirse y actualizarse una vez verificados.

La revisión de `ejecutar_comando` detectó un mensaje que afirmaba que un comando había terminado al superar el tiempo límite. `subprocess.run` intenta terminar el intérprete, pero no garantiza terminar todos sus descendientes. El mensaje y la tarjeta de aprobación ahora advierten ese límite; detener el chat tampoco garantiza interrumpir un comando que ya se inició. Esto no añade una terminación segura del árbol de procesos. Queda pendiente revisar individualmente las demás alertas bajas, las rutas de ejecutables confiables y los límites de cancelación de otras herramientas.

La primera auditoría del entorno de compilación Windows encontró avisos en el `pip` 25.0.1 creado por `venv` (herramienta de construcción, no evidencia de que se incluya en Kori.exe). La compilación ahora actualiza `pip` y `setuptools` en ese entorno antes de instalar las dependencias, y CI vuelve a auditar lo instalado. Si la auditoría falla, el artefacto no se publica desde ese job.

## Consulta Git desde el chat

En un repositorio temporal de prueba se observó que `git status` podía activar un `core.fsmonitor` definido en la configuración local y que `git diff` puede invocar filtros `clean` del repositorio. Antes `estado_git` se presentaba como lectura sin aprobación. Ahora requiere aprobación individual, muestra la carpeta y advierte que Git puede ejecutar código; solo está disponible en el perfil Desarrollo, fuera del modo sin internet y del flujo seguro. La aprobación se vincula a la carpeta resuelta, sin congelar el contenido de configuración. Se eliminan variables Git heredadas, se ignora la configuración global/sistema y se desactivan fsmonitor, diferencias externas, textconv y bloqueos opcionales; los filtros locales todavía pueden ejecutarse y los binarios del PATH deben ser confiables. No es un sandbox ni una protección completa frente a repositorios no confiables. Pruebas con repositorios temporales en Linux y Windows de CI; las pruebas de scripts POSIX y nombres no admitidos en Windows se omiten allí.

La consulta general de diff podía incluir archivos sensibles y `remote -v` podía exponer credenciales guardadas en URL. Se limita el diff a un archivo concreto fuera de rutas ocultas o nombres sensibles y se muestran nombres de remotos sin URL. La detección por nombres no detecta secretos dentro de archivos ordinarios, nombres de rama o mensajes de commit: el resultado puede enviarse al proveedor del chat.

## Precisión de resultados y pathspec Git

En la revisión siguiente se detectó que los códigos de error de las consultas se ignoraban y una salida vacía podía presentarse como un repositorio limpio o sin diferencias. También se combinaba stderr con la salida, que podía contener información sensible. Ahora se comprueban los códigos, se informa del fallo sin reflejar stderr y el historial se marca como no verificado si falla (incluye repositorios sin commits). Un plazo agotado no garantiza terminar procesos hijos.

Otro caso: un nombre de archivo con sintaxis especial de pathspec Git podía ampliar el diff más allá del archivo seleccionado. `--literal-pathspecs` trata el nombre como literal; una prueba POSIX crea un archivo con ese nombre y comprueba que no aparezca un `.env` modificado. La prueba de pathspec se omite en Windows por las restricciones de nombres. Esto no protege de secretos dentro del archivo seleccionado, mensajes de commit, ramas u otras salidas.

## Aviso nuevo de Pillow sin versión corregida

La CI del commit `2d2f863` falló en la auditoría Windows al detectar CVE-2026-137940 / [GHSA-rr9w-vmjp-9cg9](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) en Pillow 13.0.0. El aviso describe una posible interrupción del proceso al realizar ciertas operaciones de división o módulo con `ImageMath` sobre imágenes enteras manipuladas; la ficha consultada no declaraba una versión corregida y PyPI ofrecía 13.0.0 como última versión estable. Una búsqueda en el código propio encontró usos de Pillow en la alternativa `desktop.py`, pero no de `ImageMath`; esto no verifica exhaustivamente los paquetes de terceros ni todos los caminos de ejecución.

La aplicación instalada usa `desktop_web.py` y `mascota_ventana.py`, no la alternativa Tk. Se quitó Pillow de los requisitos explícitos del ejecutable instalado para evitar instalar una dependencia no usada directamente; se mantiene la auditoría de todo el entorno sin ignorar el CVE. El entorno de compilación preexistente puede conservar Pillow y requerir recreación manual, y otra dependencia podría traerlo de nuevo. La alternativa Tk aún requiere Pillow por separado y mantiene el aviso pendiente. Hasta que un job Windows reconstruya y audite el entorno limpio y se pruebe la aplicación instalada, no se afirma compatibilidad completa ni ausencia de Pillow en el artefacto. Los ejecutables ya distribuidos no cambian.

## Descarga de modelos: concurrencia y cancelación

La reserva de descarga antes se realizaba en el hilo de trabajo, después de responder a la solicitud; dos peticiones podían iniciar descargas simultáneas y compartir el estado, y una cancelación previa al inicio podía perderse. Ahora la reserva es atómica y se serializa con cambios de modo desde la API; se rechaza una segunda solicitud con 409. Activar Sin internet desde Ajustes solicita cancelar una descarga activa. Se probaron simultaneidad, cancelación temprana y durante un flujo simulado, fallo al iniciar el hilo y aviso de interfaz, sin Ollama ni descargas reales.

La cancelación es cooperativa: mientras la conexión espera datos puede tardar hasta su timeout, y el servicio Ollama externo podría continuar, completar la descarga o conservar archivos parciales. Ni cerrar el flujo ni activar Sin internet garantizan cortar la red de ese servicio. La interfaz advierte estos límites. Los cambios de configuración fuera de la API no comparten necesariamente la misma coordinación.

## Estado y gestión de Ollama en modo Sin internet

En la revisión posterior se detectó que la comprobación de estado de Ollama, la precarga y la liberación de un modelo podían consultar el servidor configurado sin aplicar la restricción de loopback que ya usaban otras rutas en modo Sin internet. Ahora esas rutas comprueban la URL concreta antes de su petición; las pruebas sustituyen la red y comprueban que no se llama al servidor remoto, conservando el caso loopback. Los cambios simultáneos de configuración, conexiones ya iniciadas, proxies locales y procesos externos quedan fuera de una garantía de aislamiento: el modo no es un firewall.

La eliminación de modelos también reflejaba el cuerpo de error HTTP o texto arbitrario de excepciones. Ahora muestra el código HTTP o la clase de error sin esos detalles. Se probaron errores simulados con datos ficticios; otras rutas de error y estados de Ollama todavía necesitan revisión y podrían mostrar contenido del servicio.

## Intermitencia en pruebas HTTP de chat

En el commit `e531804`, dos ejecuciones CI del mismo código dieron resultados distintos: la ejecución 51240092883 agotó el timeout de 10 segundos antes de recibir cabeceras en la prueba de bifurcación de chat, mientras la 51240098631 pasó. La causa no está determinada. El flujo de la prueba incluye escrituras sincronizadas previas a la respuesta; una medición local observó 27 llamadas `fsync` durante toda la prueba, lo que no demuestra que fueran la causa de la demora de CI. Se aumentó a 30 segundos el plazo de esa prueba específica y, si vuelve a agotarse, se adjuntan las pilas de los hilos a su fallo para diagnóstico. No hay reintento automático ni se modificaron los plazos o el comportamiento del producto. Un resultado verde posterior no demuestra por sí solo que la intermitencia esté resuelta.
