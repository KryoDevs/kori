# Lista de validación manual en Windows — PR #10

**Estado: pendiente de ejecución por una persona en Windows.** Esta lista prepara la revisión; no es evidencia de que los pasos hayan pasado. La CI compila y prueba en Windows, pero no maneja una sesión interactiva de WebView2, micrófono ni monitores reales. Completar solo lo que se desee comprobar; marcar lo demás como **No probado**, no como aprobado.

## Antes de empezar

1. Preferir una máquina virtual o cuenta de prueba sin datos personales y con instantánea recuperable. Para micrófono, GPU o varios monitores puede ser necesario un equipo físico controlado. No usar proyectos de trabajo, contraseñas ni documentos sensibles.
2. Registrar el **SHA exacto del HEAD del PR** y la ejecución CI correspondiente. Si el PR cambia, repetir lo afectado; no confundir un artefacto de un commit anterior con el actual. La CI publica `Kori-Windows-<SHA>` solo después de compilar y auditar las dependencias instaladas; el artefacto tiene retención limitada y no es una versión final firmada.
3. Usar únicamente artefactos obtenidos desde las acciones oficiales del repositorio o compilar la revisión elegida según `LEEME.md`. No ejecutar scripts descargados de terceros para esta prueba. El instalador por usuario puede reemplazar una instalación existente de Kori: **no probar sobre la instalación personal**. La desinstalación conserva los datos; no borrarlos sin decisión explícita.
4. Anotar versión y edición de Windows, WebView2 Runtime, SHA, identificador de CI, resolución/escalado y si es VM o equipo físico. No adjuntar capturas que muestren datos privados ni incluir tokens, rutas personales o conversaciones reales en informes públicos.
5. Si una prueba falla, detener esa sección y registrar pasos, resultado esperado y real. No ejecutar reparaciones, cambios de registro, borrado de archivos ni comandos propuestos por IA para «arreglarla».

## Comprobaciones de instalación y ventana

- [ ] En la cuenta de prueba, instalar con los archivos del mismo artefacto según `LEEME.md`. Confirmar accesos de Inicio y Escritorio y que la aplicación abre en una ventana integrada. Si abre el navegador por fallback, registrarlo: **no cuenta** como WebView2 aprobado.
- [ ] Comprobar mascota: aparece, se puede mover, ocultar y volver a mostrar; al cerrar Kori se cierra también. Probar teclado y controles visibles; anotar cualquier problema de foco o accesibilidad.
- [ ] Abrir ajustes y guía; cerrar y reabrir. Verificar mensajes de error cuando Ollama no esté disponible. Con un Ollama local y modelo de prueba ya instalado, enviar un mensaje ficticio y comprobar la respuesta, historial y cierre. No configurar proveedores remotos ni claves para esta prueba.
- [ ] Comprobar escala y resolución disponibles sin cambiar ajustes ajenos. Si hay varios monitores, registrar posiciones y escala; si no, marcar la prueba multimonitor como no realizada.
- [ ] Cerrar Kori y el puente MCP. En esta cuenta de prueba, ejecutar el desinstalador documentado y comprobar que se quitan accesos y ejecutables. Comprobar que los datos locales se conservan. No borrar datos de forma automática.

## Dictado local — requiere dispositivos y dependencias confiables

- [ ] Instalar por separado y solo si se desea el ejecutable confiable `whisper-cli` y el modelo multilingüe indicados en `GUIA_DESARROLLO.md`; anotar versiones y origen. Kori no los descarga automáticamente. Preparar un micrófono con contenido de prueba, sin información privada.
- [ ] Abrir **Dictado local**, verificar requisitos y solicitar grabación explícitamente. Dictar una frase breve en español, detener y comprobar que la transcripción aparece editable. Documentar errores de idioma y tiempos sin afirmar calidad general por una sola frase.
- [ ] Descartar una segunda grabación y comprobar que no se añade al borrador. En otra, añadir el texto al borrador y comprobar que **no se envía** hasta pulsar Enviar. La transcripción puede continuar en segundo plano si se cierra durante el procesamiento; verificar solo que el resultado tardío no se inserta automáticamente.

## Pantalla y OCR — usar únicamente contenido ficticio

- [ ] En una ventana de prueba con texto español ficticio, abrir **Leer pantalla**. Si el selector del sistema aparece, seleccionar solo esa ventana. Si no aparece, registrar la limitación de WebView2 y probar, si se desea, **Abrir captura guardada** de prueba.
- [ ] Verificar la vista previa antes de leer. Con Tesseract confiable y paquete español instalados aparte, pulsar **Leer texto localmente** y comparar con el texto de muestra. Comprobar que añadir al borrador no envía el chat. Si faltan dependencias, registrar el mensaje y marcar OCR real como no probado.
- [ ] Cerrar el diálogo durante una segunda lectura y confirmar que un resultado tardío no se agrega automáticamente. Esto no demuestra que el proceso OCR se haya interrumpido ni que los temporales se borren de forma segura.

## Puntero experimental — una acción manual, sin clics

- [ ] Solo en un escritorio de prueba seguro, con perfil Desarrollo y sin botones del ratón pulsados, abrir **Mover puntero**. Preparar coordenadas válidas y confirmar que la vista previa no mueve el puntero.
- [ ] Aprobar y pulsar **Detener** durante la espera; confirmar que no se inició el movimiento observado. Un fallo de conexión puede impedir la parada y este paso no demuestra que se pueda detener una acción ya iniciada.
- [ ] Solo si se acepta el riesgo, preparar un punto vacío y aprobar un movimiento. Verificar la posición observada; no pulsar ningún botón durante la operación. El movimiento puede activar efectos de proximidad y la escala o los monitores pueden alterar el destino. No probar clics, escritura ni control por IA: no están implementados.

## Evidencia y decisión

| Apartado | Resultado: aprobado / falló / no probado | Versión o condición y observaciones sin datos privados |
| --- | --- | --- |
| Instalación y desinstalación | No probado | |
| Ventana WebView2 y mascota | No probado | |
| Accesibilidad, teclado y escalado | No probado | |
| Chat con Ollama local | No probado | |
| Micrófono y Whisper en español | No probado | |
| Selector de pantalla y OCR | No probado | |
| Puntero y parada | No probado | |
| Varios monitores | No probado | |

La revisión del código y el merge del PR son decisiones separadas de una publicación o validación completa del instalador. La existencia de esta lista, una CI aprobada o un artefacto generado no prueban el comportamiento interactivo ni eliminan los riesgos documentados en `AUDITORIA_SEGURIDAD_EN_CURSO.md`.
