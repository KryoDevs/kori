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
