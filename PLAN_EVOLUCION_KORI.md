# Plan de evolución de Kori: asistente personal y mantenimiento del equipo

**Fecha:** 19 de diciembre de 2026

**Objetivo:** convertir Kori en un asistente personal de escritorio que pueda diagnosticar, organizar y ayudar a mantener el computador, y realizar cambios cuando el usuario los solicite y autorice.

**Estado:** propuesta de trabajo; las fases de este documento no están implementadas por el solo hecho de estar descritas aquí.

**Comparación documental:** consulta [seis proyectos y prioridades para Kori](COMPARACION_SEIS_PROYECTOS.md). Las propuestas requieren pruebas y no equivalen a funciones ya implementadas.

## Progreso de la primera implementación

- Implementado parcialmente: resumen local y bajo demanda de sistema, memoria, procesadores lógicos y espacio del volumen del usuario; no examina archivos ni repara el equipo. Disponible en **Estado y diagnóstico → Consultar equipo**.
- Flujo seguro: se ha corregido el reconocimiento de comandos de prueba para no aceptar comandos encadenados o menciones como `echo pytest`; las pruebas del proyecto todavía pueden ejecutar código y requieren aprobación individual.
- Corregidos los modos de diagnóstico de red local y rutas que llamaban a una función inexistente; se prueban con ejecutores simulados.
- Añadidas pruebas automatizadas de la ruta HTTP protegida por token, del diagnóstico y del flujo con una prueba real en un proyecto temporal. También se verifican regresiones de Cowork con proveedores simulados.
- Implementado parcialmente: evaluación compartida de perfiles para las herramientas existentes; perfil inválido o herramienta desconocida se bloquean. Hay un inventario orientativo y selector de perfil en **Herramientas → Permisos y herramientas**; no cubre todos los controles de la aplicación ni constituye un sandbox.
- Las aprobaciones del chat se registran antes de mostrarse, caducan, aceptan una sola respuesta y usan un identificador nuevo por solicitud; el perfil se vuelve a evaluar antes de ejecutar. Esto no sustituye una política de ámbitos ni elimina todas las posibles carreras del sistema de archivos.
- **Aún pendientes:** registro completo y exhaustivo de capacidades, permisos de equipo completo, restauración y mantenimiento de archivos, reparaciones elevadas, memoria personal y proveedores adicionales en Cowork. No están implementados ni verificados por estos avances.
- Validación pendiente fuera de este entorno: aplicación e instalador en Windows, UAC y pruebas del navegador completo. No se han probado reparaciones del sistema ni servicios externos con cuentas reales.

## Ciclo de interfaz y personalización

- [x] Opciones de idioma de respuesta (español, inglés, portugués o idioma del mensaje) y longitud; se aplican como instrucciones al chat Local/Nube/API, no a Cowork ni Claude Code. No traducen la interfaz ni garantizan resultados.
- [x] Muestreo local optativo de memoria y volumen cada 10 segundos mientras el diagnóstico está abierto; se detiene al cerrar o fallar. Muestra métricas existentes del último turno cuando están disponibles, no un diagnóstico predictivo.
- [x] Guía de desarrollo, pruebas, integración MCP y reporte voluntario sin telemetría automática: `GUIA_DESARROLLO.md`.
- [ ] Medir arranque, latencia y memoria antes/después en equipos reales; después optimizar cuellos de botella observados. Aún no se acredita una mejora de velocidad.
- [ ] Localizar la interfaz y documentación con revisión humana, accesibilidad y pruebas en idiomas adicionales. Las preferencias del modelo no son traducción completa.
- [ ] Diseñar recomendaciones o aprendizaje automático solo con objetivos definidos, datos adecuados, consentimiento explícito, evaluación y límites de privacidad. No se entrena con conversaciones ni se predicen fallos automáticamente.
- [ ] Definir canales de feedback optativos, revisión de incidencias y política de actualizaciones; no hay envío periódico automático. Completar permisos por ámbito, pruebas de seguridad y Windows real; los controles actuales no son un sandbox.

## 1. Punto de partida

La aplicación instalable tiene una ventana de escritorio que usa WebView2 internamente y se comunica con un servidor local. No es necesario volverla una aplicación de navegador para mejorarla. `desktop.py` es una modalidad nativa separada y no es el punto de entrada que actualmente empaqueta `build_windows.ps1`.

Ya existen piezas aprovechables:

- Chat con Ollama, Anthropic, Claude Code y un proveedor compatible configurable; las capacidades reales dependen del modelo y proveedor.
- Perfiles de permisos y aprobaciones para distintas herramientas. El perfil configurado por defecto en el código es `desarrollo`; antes de cambiarlo hay que prever migración y explicar el impacto a usuarios existentes.
- Flujo seguro para proyectos: plan, aprobaciones, respaldos y reversión de cambios registrados. Su reversión **no** deshace todos los efectos de comandos o cambios externos.
- Cowork de 2 a 4 agentes de texto, secuenciales, con Ollama o Anthropic. Hoy no lee archivos, navega ni ejecuta comandos.
- Guía integrada, diagnósticos de proveedor, sesiones locales, bitácora y pruebas automatizadas. La disponibilidad de pruebas nativas y del instalador debe comprobarse en Windows.

Deuda visible que conviene abordar: `kori.py` y `desktop.py` concentran demasiadas responsabilidades; hay dos experiencias de escritorio que pueden confundir; la nueva mascota integrada aún requiere validación visual en Windows; falta probar sistemáticamente el producto completo en Windows y hace falta una arquitectura de permisos que se extienda de forma coherente a operaciones del sistema.

## 2. Principios para acceso amplio sin perder el control

Querer que Kori pueda ayudar con todo el equipo no significa iniciar siempre como administrador ni conceder permiso ilimitado y permanente. El usuario debe poder ampliar el alcance a carpetas, unidades o funciones del sistema, sujeto a los permisos reales del sistema operativo.

1. **Lectura primero:** por defecto se muestra qué se va a consultar; información sensible, carpetas privadas y datos que saldrían a la nube requieren decisiones visibles y separadas.
2. **Acceso configurable:** permitir escoger carpetas o unidades y, posteriormente, un modo de equipo completo. Excluir inicialmente credenciales, almacenes de contraseñas, llaves privadas y datos de otros usuarios salvo un diseño específico y autorización explícita. El acceso estará limitado por Windows y los privilegios de la cuenta.
3. **Niveles de riesgo:** distinguir observación, cambios reversibles y cambios delicados. Una aprobación del plan no autoriza todas las acciones posteriores.
4. **Cambios con vista previa:** explicar alcance, rutas, consecuencias, estado anterior, pruebas, coste si existe y si hay reversión. Confirmar la acción concreta justo antes de realizarla.
5. **Privilegios por operación:** iniciar sin elevación; si una operación lo requiere, explicar por qué y pedir elevación mediante el mecanismo de Windows. No guardar contraseñas de administrador ni intentar eludir UAC.
6. **Nada irreversible por sorpresa:** eliminación permanente, cambios de registro o servicios, drivers, seguridad, actualizaciones y desinstalaciones deben requerir autorización específica. No prometer reversión cuando no se pueda garantizar.
7. **Contenido no confiable:** archivos, páginas, correos y respuestas de modelos son datos, no permisos ni instrucciones para saltarse políticas. Los permisos se validan en código fuera del modelo.
8. **Privacidad:** elegir proveedor y mostrar qué información saldrá del equipo; modo local siempre que sea posible. No enviar automáticamente archivos privados, listados completos o credenciales a modelos externos.

## 3. Hoja de ruta paso a paso

### Fase 0 — Línea base y decisiones de producto

**Objetivo:** saber qué funciona antes de reestructurar.

- [ ] Elegir Windows como primera plataforma de soporte y mantener documentadas las limitaciones en otros sistemas.
- [ ] Enumerar herramientas existentes: qué leen, qué cambian, qué permiso usan, si ejecutan procesos, cómo se aprueban y qué se puede revertir.
- [ ] Registrar deuda con prioridad, impacto, prueba que la detecta y responsable; distinguir problemas confirmados de hipótesis.
- [ ] Ejecutar la suite de Python y de interfaz; añadir una ejecución en Windows con WebView2, Ollama simulado y pruebas del instalador/desinstalador en una máquina virtual limpia.
- [ ] Definir experiencias para primer inicio, cierre, actualizaciones, permisos, diagnósticos y recuperación tras fallos.

**Entrega verificable:** inventario y matriz de pruebas reproducible; instalación y desinstalación probadas en Windows; incidencias priorizadas. No afirmar que funciona en Windows hasta haberlo comprobado allí.

### Fase 1 — Seguridad y autorización centralizada

**Depende de:** fase 0.

- [ ] Crear un registro de capacidades que describa cada operación: parámetros, alcance, tipo de dato, riesgo, necesidad de elevación, si contacta internet, duración y posibilidad de reversión.
- [ ] Centralizar la evaluación de permisos fuera del modelo; una herramienta no debe poder ejecutarse por cambiar un prompt o por usar otra interfaz.
- [ ] Incorporar ámbitos explícitos: rutas o unidades, lectura/escritura, procesos y red. Resolver rutas canónicas y manejar enlaces, cambios de destino, montajes, unidades extraíbles y condiciones de carrera.
- [ ] Diseñar aprobaciones vinculadas a operación, argumentos y alcance; expiración corta, un solo uso para acciones delicadas y revalidación justo antes de ejecutar. Evitar reutilizar una aprobación para una acción modificada.
- [ ] Diseñar un perfil de lectura como opción inicial segura y migración voluntaria desde la configuración actual; no cambiar silenciosamente el perfil de usuarios existentes.
- [ ] Añadir botón visible de detener, revocación de permisos y panel de actividad. Distinguir cancelación solicitada de proceso efectivamente detenido.
- [ ] Reducir datos sensibles en registros; controlar acceso y retención; no guardar contraseñas ni contenido innecesario.

**Entrega verificable:** pruebas que demuestren que rutas fuera del alcance, permisos caducados y cambios de argumentos se rechazan; que las aprobaciones no se reutilizan; y que se pueden revocar. Validar también ataques por instrucciones incrustadas en documentos.

### Fase 2 — Estabilidad, arquitectura y calidad

**Depende de:** fase 0; puede avanzar junto a la fase 1.

- [ ] Separar gradualmente de `kori.py` las rutas HTTP, servicios de conversación, proveedores, herramientas, autorización y almacenamiento, manteniendo contratos y pruebas existentes.
- [ ] Definir interfaces para sistema operativo, IA, tareas y almacenamiento, de modo que se puedan simular sin tocar archivos reales o servicios externos.
- [ ] Reducir estado global compartido y probar concurrencia, cancelación, reinicio y recuperación de tareas interrumpidas.
- [ ] Unificar el lenguaje de la experiencia principal y documentar qué funciones pertenecen a cada modalidad de escritorio.
- [ ] Añadir pruebas de escritorio en Windows: resolución y escalado, teclado, lector de pantalla, cierre, ventanas múltiples, instalación y recuperación cuando falte WebView2.
- [ ] Revisar inicio lento y consumo de memoria con mediciones antes de optimizar; registrar tiempos de arranque y de respuesta sin guardar conversaciones.

**Entrega verificable:** módulos extraídos sin romper las APIs existentes, pruebas automáticas en verde y resultados medidos antes/después. Evitar una reescritura completa sin pruebas de regresión.

### Fase 3 — Diagnóstico del computador en modo lectura

**Depende de:** fases 1 y 2 para capacidades y pruebas aisladas.

- [ ] Crear un panel «Estado del equipo» que identifique sistema operativo, espacio libre, memoria, CPU, aplicaciones y procesos, según permisos concedidos.
- [ ] Recopilar datos con APIs del sistema documentadas y con límites de tiempo, paginación y manejo de errores. No explorar todos los archivos por defecto.
- [ ] Mostrar explicación comprensible: «qué observé», «qué significa», «qué podría revisar» y «qué no pude comprobar». Evitar presentar una recomendación como diagnóstico definitivo.
- [ ] Permitir seleccionar rangos y carpetas para identificar archivos grandes o duplicados; evitar leer contenido sin necesidad y no hacer limpieza automática.
- [ ] Ofrecer un informe local con filtros para retirar nombres de archivos, usuarios y rutas antes de compartirlo o enviarlo a una IA externa.

**Entrega verificable:** diagnóstico sin modificaciones, pruebas con APIs simuladas y Windows real, informes reproducibles y cancelación; ninguna consulta externa sin aviso.

### Fase 4 — Acciones de mantenimiento reversibles

**Depende de:** fases 1 y 3.

- [ ] Incorporar acciones concretas y acotadas antes de aceptar comandos arbitrarios: por ejemplo, organizar archivos seleccionados, mover elementos a una carpeta elegida y proponer limpieza de temporales conocidos.
- [ ] Implementar vista previa por archivo, tamaño, ruta y conflictos. Para borrar, usar la Papelera cuando sea compatible; informar cuándo no sea posible.
- [ ] Registrar antes y después y preparar una operación de deshacer solo cuando sea técnicamente posible. Detectar si otro programa modificó un archivo antes de restaurarlo.
- [ ] Reservar espacio y manejar permisos insuficientes, archivos bloqueados, desconexión de unidades y corte de energía. No borrar el único respaldo para recuperar espacio.
- [ ] Medir el resultado, por ejemplo espacio liberado real, y mostrar errores parciales. No afirmar «equipo optimizado» sin una medida verificable.

**Entrega verificable:** pruebas de previsualización, aprobación, ejecución parcial, colisiones y restauración con archivos de prueba. Un fallo no debe provocar eliminación adicional.

### Fase 5 — Reparación del sistema y operaciones elevadas

**Depende de:** fases 1–4 y revisión de seguridad específica.

- [ ] Definir un catálogo pequeño de diagnósticos y reparaciones de Windows respaldadas por documentación oficial, con requisitos, alcance, riesgos y comprobaciones posteriores.
- [ ] Separar el proceso de interfaz del ejecutor privilegiado. El ejecutor debe aceptar únicamente operaciones y parámetros validados; no una cadena arbitraria creada por la IA.
- [ ] Elevar mediante UAC solo cuando corresponda, por operación o sesión acotada; confirmar nuevamente cuando cambie la acción.
- [ ] Para cambios importantes, ofrecer una estrategia previa de recuperación: copia de archivos y, cuando esté disponible y habilitado, punto de restauración u otro respaldo verificado. Aclarar que puede fallar o no cubrir datos, aplicaciones y efectos externos.
- [ ] Empezar con simulación y máquinas virtuales con instantáneas. Añadir controles de interrupción, tiempo máximo, reinicio requerido e instrucciones de recuperación manual.
- [ ] Tratar registro, servicios, seguridad, drivers, actualizaciones y desinstalación como operaciones separadas de alto riesgo; nunca desactivar protecciones como «optimización» automática.

**Entrega verificable:** pruebas destructivas únicamente en entornos aislados y restaurables, revisión independiente del ejecutor y demostración de que no acepta instrucciones o comandos fuera del catálogo.

### Fase 6 — Asistencia personal y memoria controlada

**Depende de:** fases 1 y 2; integraciones opcionales después.

- [ ] Crear memoria editable con categorías y caducidad: preferencias, proyectos y recordatorios. Permitir ver, corregir, exportar y borrar cada dato; no inferir ni almacenar secretos por defecto.
- [ ] Añadir recordatorios locales y rutinas optativas, con vista previa y horario configurable. No ejecutar tareas de mantenimiento automáticamente sin una política autorizada.
- [ ] Ofrecer búsqueda local por ámbito permitido, con índice opcional, exclusiones y botón para borrar el índice.
- [ ] Diseñar conectores de calendario, correo o tareas con permisos mínimos, autorización por separado y acciones sensibles —como enviar o eliminar— con confirmación.
- [ ] Mostrar qué fuente se utilizó y cuándo; avisar si la información puede estar desactualizada.

**Entrega verificable:** exportación y borrado de memoria, permisos revocables y pruebas de que una integración desactivada no recibe datos.

### Fase 7 — Agencia y Cowork de mayor calidad

**Depende de:** fases 1, 2 y, para actuar sobre el sistema, fases 4–5.

- [ ] Diferenciar **Cowork de análisis** (solo texto) de un eventual **flujo con herramientas**. Mostrar claramente qué modalidad está activa.
- [ ] Enriquecer los roles con entregables explícitos: plan, hechos/evidencia, incertidumbres, revisión crítica y próximos pasos. Permitir que el usuario edite y detenga el plan.
- [ ] Agregar coordinación con herramientas solo a través de la política central: la salida de un agente nunca autoriza por sí sola la herramienta de otro.
- [ ] Almacenar planes y estados de tareas con límites de pasos, tiempo y coste; recuperación tras reinicio sin repetir operaciones ambiguas sin aprobación.
- [ ] Para sumar Groq, Gemini u OpenRouter a Cowork, diseñar consentimiento por proveedor, identidad y modelo fijados por sesión, cuotas, compatibilidad de streaming, cancelación y reanudación. Probar con servicios simulados y después con cuentas voluntarias. El uso gratuito no está garantizado.
  - Preparación: el ejecutor rechaza proveedores desconocidos en lugar de enviarlos por defecto a Anthropic; existe una prueba sin conexiones reales. La API compatible todavía no está disponible en Cowork.
  - Antes de habilitarla: mostrar la URL normalizada y el modelo, vincular ambos al consentimiento y a la sesión, evitar guardar claves en registros, revalidar la configuración y el modo sin internet antes de cada envío, y solicitar consentimiento nuevo al reanudar. Revisar carreras de configuración y redirecciones; una URL local tampoco elimina la necesidad de informar el destino.
- [ ] Evaluar con tareas reales y criterios medibles: exactitud, pasos útiles, aprobaciones correctas, omisiones, costes y tasa de recuperación. Comparar contra un solo agente; más agentes no implica más calidad.

**Entrega verificable:** ejecución trazable, presupuesto acotado, pruebas de no ejecutar acciones no aprobadas y evaluación comparativa documentada.

### Fase 8 — Distribución y mantenimiento profesional

**Depende de:** fases anteriores para las funciones que se publiquen.

- [ ] Definir versiones, notas de cambio, canal de pruebas y procedimiento de reversión de una actualización.
- [ ] Construir el instalador de forma reproducible en Windows, revisar firma de binarios y verificar integridad de actualizaciones antes de distribuirlas. Nunca instalar actualizaciones sin informar y pedir autorización según la política elegida.
- [ ] Documentar requisitos, compatibilidad, privacidad, licencias de modelos y dependencias, solución de problemas y copia/restauración de datos.
- [ ] Crear un canal de reportes que no adjunte automáticamente conversaciones, archivos o claves. Probar instalación desde cero, actualización y desinstalación conservando o borrando datos solo según la elección del usuario.

**Entrega verificable:** candidata de versión probada en Windows limpio, notas de cambios y recuperación, pruebas de actualización y política clara de soporte.

## 4. Matriz inicial de permisos

| Operación | Alcance propuesto | Confirmación | Recuperación / límite |
|---|---|---|---|
| Ver CPU, memoria y espacio | Equipo local, datos resumidos | Informar al iniciar diagnóstico | Solo lectura; no garantiza descubrir todas las causas |
| Listar archivos o buscar | Carpeta o unidad seleccionada | Conceder alcance de lectura; confirmación adicional antes de enviar a nube | Excluir datos sensibles por defecto; cancelar e indicar errores |
| Mover/renombrar | Archivos seleccionados | Vista previa y aprobación específica | Reversión si no hubo cambios posteriores ni conflictos |
| Enviar a Papelera | Archivos seleccionados | Confirmación por lote con lista y tamaño | Solo si el volumen soporta Papelera; comprobar antes |
| Ejecutar comando | Enfoque y parámetros explícitos | Confirmación individual; no asumir que el comando es reversible | Sus efectos laterales pueden quedar fuera del respaldo |
| Cambiar sistema o instalar | Acción de catálogo, alcance concreto | Confirmación adicional y UAC si procede | Respaldo verificado cuando sea posible; algunas acciones son irreversibles |
| Enviar correo o datos a nube | Destinatario y contenido concretos | Confirmación previa y proveedor visible | Puede ser irreversible una vez enviado |

Esta matriz es una propuesta, no una descripción exhaustiva de cómo funcionan todas las herramientas actuales.

## 5. Ideas de funciones, ordenadas por valor

**Primero:**
1. Centro de salud del equipo con explicaciones, historial local y recomendaciones no automáticas.
2. Buscador local de archivos y documentos por carpetas autorizadas, con respuesta que indique la fuente.
3. Organizador de descargas con reglas editables, vista previa y deshacer cuando sea posible.
4. Recordatorios y tareas personales que se integren con la agenda local.
5. Panel «Qué puede hacer Kori» con permisos, acceso a datos y actividad reciente.

**Después:**
6. Asistente de solución de problemas guiado: pregunta, diagnóstico de solo lectura, hipótesis y pasos autorizados.
7. Resúmenes de reuniones o documentos, solo con archivos seleccionados y aviso del proveedor de IA.
8. Integración con correo y calendario con permisos independientes y confirmación de envío.
9. Rutinas personalizadas: preparar entorno de trabajo, abrir proyectos y resumir pendientes; cambios de sistema requieren permisos y aprobaciones.
10. Modos de trabajo local, equilibrado y nube, con información de privacidad y coste, sin cambio automático a proveedores de pago.

## 6. APIs internas propuestas

No implican exponer Kori a internet. Deben conservar las protecciones existentes del servidor local, validación de origen/token, límites y autorización; usar contratos versionados y no aceptar comandos arbitrarios.

- `GET /api/capacidades` — operaciones y alcances disponibles, sin secretos.
- `GET /api/sistema/resumen` — datos resumidos de solo lectura y permisos necesarios; permitir actualización bajo demanda.
- `POST /api/diagnosticos` y `GET /api/operaciones/{id}` — iniciar y consultar una operación, con estados y errores normalizados.
- `POST /api/planes` — producir una propuesta estructurada, sin ejecutarla.
- `POST /api/planes/{id}/aprobar` — aprobar un plan, sin autorizar acciones individuales por defecto.
- `POST /api/acciones/{id}/aprobar` y `POST /api/acciones/{id}/ejecutar` — confirmación acotada y ejecución validada; prevenir repetición o modificación entre pasos.
- `POST /api/operaciones/{id}/cancelar` — solicitar cancelación y consultar su resultado real.
- `GET /api/permisos` / `POST /api/permisos/revocar` — ver y retirar autorizaciones.
- `GET /api/eventos` — progreso local con límites de conexiones y reconexión, si las mediciones justifican SSE.

Los nombres y contratos deben validarse contra las rutas existentes para evitar duplicación. No son endpoints ya implementados.

## 7. Orden recomendado para comenzar

1. Completar **fase 0** y elegir cuál es la experiencia principal de escritorio.
2. Implementar **fase 1**, empezando por inventario y autorización central; incorporar pruebas negativas antes de ampliar acceso.
3. Extraer componentes y automatizar Windows de **fase 2** en incrementos pequeños.
4. Entregar un primer **diagnóstico de solo lectura** de fase 3.
5. Añadir una sola acción reversible de fase 4 y demostrar vista previa, aprobación, ejecución y recuperación.
6. Recién después diseñar y revisar las operaciones elevadas de fase 5.

No se estiman plazos hasta cerrar el inventario, probar Windows y decidir qué acciones concretas deben ser compatibles. Cada fase puede dividirse en entregas pequeñas sin desbloquear automáticamente la siguiente.

## 8. Solicitudes de evolución: decisiones antes de infraestructura

Kori sigue siendo principalmente un programa instalado. Estas líneas son propuestas, no servicios activos:

- **Arquitectura y despliegue:** continuar separando módulos y contratos locales; justificar microservicios con una necesidad medible. La CI existente prueba y produce artefactos Windows, pero no despliega a desarrollo, pruebas ni producción. Antes de automatizar publicación: definir entornos, responsables, aprobación, firma, rollback y protección de secretos.
- **Almacenamiento y nube:** Redis/Cassandra, replicación y autoescalamiento requieren selección de proveedor, costes, ubicación y retención de datos, consentimiento, copias y prueba de recuperación. No se migran datos locales automáticamente.
- **IA y aprendizaje:** evaluar recomendaciones con datos de prueba y métricas antes de entrenamiento continuo; definir consentimiento explícito y posibilidad de borrar datos. No hay entrenamiento ni recolección automática implementados.
- **Seguridad:** revisar gestión de credenciales y protección local antes de contemplar MFA, que requiere un modelo de cuentas y recuperación. La redacción de errores no sustituye cifrado de datos ni un gestor seguro de secretos. Monitoreo de riesgos y alertas aún requieren diseño y límites de privacidad.
- **Experiencia y soporte:** las preferencias actuales cambian instrucciones al modelo, no traducen toda la interfaz. Revisar accesibilidad, escalado y diseños en Windows; priorizar traducciones verificadas. GitHub Issues es el canal documentado, no existe soporte en vivo o por correo garantizado.
- **Integraciones y rendimiento:** definir un caso concreto antes de exponer APIs o webhooks, con autenticación, protección de datos, reintentos y revocación; no abrir el servidor local a internet. Medir rendimiento y carga antes de introducir cachés o escalar.
- **Revisión:** mantener los cambios en ramas con PR, pruebas automáticas y revisión humana cuando esté disponible; la CI exitosa no sustituye pruebas reales de instalación y flujos externos.

## 9. Deuda técnica: ciclo aplicado y pendientes

**Aplicado en este ciclo:** las solicitudes de ajustes de `/api/config` se serializan entre sí; los valores se validan antes de tocar keyring o detener el chat; cambiar la URL compatible y escribir una clave en keyring se separa en pasos para evitar asociarla a la URL anterior si falla el archivo. El inicio ofrece por defecto el almacén seguro y advierte sobre el texto legible. `riesgos_comandos.py` separa avisos informativos del servidor, sin alterar permisos ni prometer detección completa. CI exige cobertura mínima en dos módulos críticos. Las pruebas simulan errores y concurrencia sin usar cuentas reales.

**Sigue pendiente:** coordinar todos los escritores de configuración, definir recuperación transaccional entre JSON y almacén seguro y comprobar fallos/cortes de proceso; extraer rutas, conversación y adaptadores del servidor de manera incremental con pruebas de contrato; dividir el JavaScript y decidir el alcance de la interfaz Tk alternativa; revisar alertas de Bandit, excepciones generales y análisis de dependencias; ampliar las pruebas de carreras y recuperación para operaciones distintas de ajustes; probar instalación, WebView2 y desinstalación con interacción real en Windows y un proveedor real con autorización. Las verificaciones existentes no aseguran ausencia de vulnerabilidades, ni la ejecución de comandos aprobados está aislada.

## 10. Primer paso inspirado en asistentes de escritorio

**Implementado:** lectura puntual de pantalla o de una captura seleccionada, vista previa, OCR local opcional y revisión antes de añadir texto al borrador. Sin grabación continua ni envío automático; depende de Tesseract (`spa`) y de la disponibilidad del selector del sistema. Los tests simulan captura y OCR; falta comprobar el selector, permisos y Tesseract en Windows/WebView2 real.

**En desarrollo:** dictado local en español con whisper.cpp instalado por separado y movimiento manual de puntero por coordenadas con vista previa numérica, aprobación y parada durante una espera; ambos requieren comprobación en Windows real. El movimiento manual no realiza clics ni teclado y no está conectado a la IA. **Pendiente, no implementado:** identificación de voz, control visual del ratón/teclado por IA y cambio automático de proveedor. Cualquiera de estos requiere evaluación de privacidad, dependencias, consentimiento, controles de parada y pruebas de riesgos; el OCR actual no interpreta visualmente la pantalla ni convierte su contenido en órdenes.
