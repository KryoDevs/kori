# Kori: auditoría técnica y plan de evolución

> **Documento histórico de la auditoría inicial.** Después se implementaron correcciones y el taller de informes. Consulta [GUIA_TALLER.md](GUIA_TALLER.md) para el estado actual, la tabla de tratamientos A01–A12 y los límites pendientes. Las cifras y la frase «no se corrigieron» de este documento describen el turno de auditoría, no la implementación posterior.

**Fecha:** 16 de noviembre de 2026.  
**Rama:** `arena/6c587193-kori`.  
**Estado auditado:** árbol de trabajo actual, incluidas las funciones de documentos agregadas en el turno anterior. Las líneas citadas corresponden a este estado, no necesariamente al commit base.

## 1. Dictamen

Kori tiene una buena base de asistente personal local: interfaz sin dependencias de frontend, herramientas especializadas, separación local/nube, confirmaciones, respaldos y pruebas automatizadas. Es un proyecto personal, no destinado a distribución pública; los riesgos de exponer el servidor a una red son condicionales y solo aplican si se cambia su configuración local.

Las 12 pruebas existentes pasan, pero las comprobaciones adicionales detectaron fallos reales fuera de esa cobertura. En este turno se auditó y documentó: **no se corrigieron estos hallazgos ni se implementaron las propuestas**.

Prioridad: cerrar seguridad y errores de documentos, crear pruebas de regresión y un conjunto de evaluaciones del modelo; después añadir PDF/OCR, biblioteca de plantillas y búsqueda documental con fuentes. No conviene empezar conectando más servicios ni entrenando un modelo desde cero.

## 2. Alcance y verificaciones

Se revisaron servidor HTTP, permisos y confirmaciones, rutas, archivos, respaldos, flujo de herramientas, integración de modelos, contexto, documentos Word, interfaz, pruebas, CI e instrucciones de uso. Se ejecutaron pruebas adicionales con archivos temporales y un servidor HTTP ligado exclusivamente a loopback. No se tocaron documentos del usuario ni se expuso un servidor público.

| Verificación | Resultado observado |
|---|---|
| `python -m unittest discover -s tests -v` | 12/12 pruebas aprobadas |
| Compilación de `kori.py` y `documentos.py` | Sin errores de sintaxis |
| `node --check static/app.js` | Sin errores de sintaxis |
| `git diff --check` | Sin errores de espacios/parche |
| Cobertura medida con Coverage.py | `kori.py`: 34%; `documentos.py`: 95%; total: 37% de sentencias |
| Bandit | 18 alertas automáticas; no equivalen a 18 vulnerabilidades confirmadas |
| Entorno de ejecución | Python 3.11.2, Node 22.22.3, Linux |
| Ollama | Ejecutable no encontrado en este entorno; no se probó inferencia real |

Coverage.py y Bandit se instalaron solo en una carpeta temporal de herramientas de auditoría; no se agregaron como dependencias de la aplicación. Los resultados intermedios se generaron en `.cache/auditoria/` y se eliminaron al terminar para no dejar artefactos en Git. Las conclusiones están contenidas en este documento.

**No verificado:** apariencia en Microsoft Word/LibreOffice, Windows y sus accesos directos/PowerShell, conversaciones reales con Ollama, compatibilidad de modelos de nube con la cuenta del usuario, rendimiento/RAM del equipo, pruebas visuales o de accesibilidad en navegador, pentest exhaustivo y recuperación ante cortes de energía. Esta es una auditoría de repositorio con comprobaciones dirigidas, no una certificación de seguridad.

## 3. Hallazgos y pendientes, por prioridad

### A01 — Alta, condicionada: el modo remoto no tiene autenticación de usuario

**Ubicación:** `kori.py:4151`, `4196–4205`, `4228–4246`, `4585`.

Con `KORI_PERMITIR_REMOTO=1`, se aceptan hosts arbitrarios, el enlace predeterminado pasa a todas las interfaces y la portada entrega el token a cualquiera que pueda acceder. Ese token sirve como defensa frente a peticiones de otros sitios en el modo local; **no es un inicio de sesión para el modo remoto**.

**Comprobación:** una petición GET sin credenciales y con un Host remoto ficticio devolvió HTTP 200 e incluyó el token válido. Se verificó en loopback, sin abrir puertos públicos.

**Impacto:** si el puerto queda accesible a terceros, pueden obtener acceso a la interfaz y a las API, incluidas acciones que normalmente confirma el usuario. Las confirmaciones no separan identidades.

**Recomendación:** mantener loopback como predeterminado. Antes de acceso remoto real, añadir autenticación y sesiones, validación de origen, TLS mediante una capa apropiada y separación de privilegios. Nunca publicar esta instancia tal cual en internet. La gravedad no implica que el modo local por defecto esté expuesto públicamente.

### A02 — Alta para integridad: protección de archivos sensibles inconsistente

**Ubicación:** `kori.py:1168`, comparado con `_preparar_edicion` y `_preparar_documento`.

`escribir_archivo` no aplica el filtro `ARCHIVO_SENSIBLE` que sí usan otros caminos. La comprobación creó un `.env` temporal y devolvió éxito. El reemplazo sigue requiriendo confirmación en el flujo de conversación, pero el bloqueo anunciado para archivos sensibles no es uniforme.

**Recomendación:** unificar validación de ruta, tipo, nombre sensible y directorios autorizados para todos los escritores. Agregar casos para `.env`, claves, enlaces simbólicos y reemplazos. La detección por nombre es solo una defensa auxiliar, no un detector de secretos.

### A03 — Media: filtro XML evadible mediante UTF-16

**Ubicación:** `documentos.py:29–35`.

La búsqueda binaria de `<!DOCTYPE`/`<!ENTITY` solo reconoce su representación ASCII contigua. Un XML realmente codificado en UTF-16 con una entidad interna pasó el filtro y ElementTree expandió la entidad de prueba.

**Impacto:** el filtro no cumple la política de rechazar entidades y DTD. Esto **no demuestra ejecución de código, lectura de archivos ni una bomba XML ilimitada**; Expat/Python tiene protecciones propias según versión.

**Recomendación:** usar un parser endurecido, por ejemplo `defusedxml`, con entidades/DTD prohibidas, o implementar una política de codificaciones y análisis que no dependa de buscar bytes ASCII. Probar UTF-8/UTF-16 y documentos malformados; conservar límites de tamaño y expansión del ZIP.

### A04 — Alta para fidelidad documental: determinadas plantillas generan Word inválido

**Ubicación:** `documentos.py:78`, `103–112`.

Se recopilan declaraciones `xmlns` de todo el XML y luego se añaden a la raíz. Si el mismo prefijo se redefine legalmente en un nodo interno con otra URI, la reconstrucción puede añadir declaraciones duplicadas a la raíz.

**Comprobación:** una plantilla mínima válida, con un campo y un prefijo redefinido en un párrafo interno, pudo rellenarse, pero el resultado no pudo volver a leerse: `XML de Word inválido`.

**Recomendación:** conservar ámbitos de namespaces con una biblioteca adecuada o evitar esa reconstrucción manual. Validar el ZIP y todos los XML modificados **antes de guardar**. Añadir corpus con documentos reales de Word, tablas, encabezados, pies y namespaces de compatibilidad.

### A05 — Media: un comando fallido puede informarse como exitoso

**Ubicación:** `kori.py:1653–1683`.

El error solo se eleva si el código de salida no es cero **y** hay contenido en stderr.

**Comprobación:** `exit 7` produjo `(True, 'Codigo de salida: 7\n(sin salida)')`.

**Impacto:** la IA puede continuar una tarea asumiendo que se completó un paso fallido.

**Recomendación:** cualquier `returncode != 0` debe producir estado de fallo, con independencia de stdout/stderr. Probar salida vacía, error escrito en stdout, timeout y errores de PowerShell.

### A06 — Media: la aprobación no fija una versión exacta del archivo/plantilla

**Ubicación:** `_preparar_edicion`, `detalle_confirmacion`, `h_editar_archivo`, `_preparar_documento` y `h_crear_documento`.

La vista previa se calcula y la preparación se vuelve a ejecutar después de aprobar. No se compara un hash del archivo con el que se mostró al usuario.

**Comprobación:** se mostró una edición, se agregó una línea externa al archivo y luego la edición se ejecutó sin pedir una nueva aprobación. La línea nueva se conservó, pero el resultado ya no era exactamente el documento mostrado. Con cambios sobre el destino o la plantilla pueden variar contenidos relevantes.

**Recomendación:** asociar aprobación a SHA-256 del origen/destino y de la operación; si cambian, invalidar aprobación y regenerar vista previa. No sobrescribir cambios externos silenciosamente.

### A07 — Media: guardado de documentos e índice de respaldos no atómico

**Ubicación:** `kori.py:1084`, `1154–1190`, `1256–1265`.

Los escritores modifican directamente el destino y el índice de respaldos se escribe directamente. Un fallo durante la escritura puede dejar el archivo o el índice incompleto. `guardar_json` ya usa un temporal con reemplazo, una base útil para unificar el comportamiento.

**Evidencia:** revisión estática; no se simuló un corte de energía.

**Recomendación:** preparar y validar en un temporal del mismo directorio, guardar respaldo, sustituir con `os.replace`, limpiar temporales ante fallos. Usar escritura atómica también para el índice, con bloqueo coherente. La restauración debería permitir respaldar la versión actual antes de reemplazarla.

### A08 — Baja: falsos pendientes por la palabra española «todo»

**Ubicación:** `documentos.py:154`.

El patrón `TODO` se busca sin distinguir mayúsculas/minúsculas, por lo que una frase normal en español se interpreta como tarea pendiente.

**Comprobación:** «Todo el análisis está completo. Se consideró todo.» produjo `['Todo', 'todo']`.

**Recomendación:** usar marcadores explícitos como `[PENDIENTE: ...]` y reconocer `TODO:` con una política específica; no buscar una palabra española común sin contexto.

### A09 — Media funcional: campos vacíos y revisión superficial

**Ubicación:** `documentos.py:69–113`, `149–157`; `kori.py:1268`.

Se rechazan campos ausentes, pero se aceptan valores vacíos. La plantilla `{{titulo}}` se rellenó con una cadena vacía sin error. Además, los requisitos se verifican mediante subcadenas: mencionar «conclusiones» no prueba que exista una conclusión ni que sea correcta.

**Recomendación:** esquema de campos con obligatorios/opcionales y validación de contenido; checklist por criterio con evidencia y estado `cumple / parcial / falta / no verificable`. Mantener separadas la revisión mecánica, la del modelo y la aprobación humana. No emitir una supuesta nota académica garantizada.

### A10 — Media: presupuesto local de contexto aproximado e insuficientemente controlado

**Ubicación:** `prompt_sistema`, `_esquemas_ollama`, `presupuesto_chars`, `Conversacion._ventana`.

Se reservan aproximadamente 4000 tokens para instrucciones, herramientas y salida, pero no se mide su tamaño real. En la configuración de prueba se observaron **9207 caracteres de instrucciones** y **17544 caracteres de esquemas serializados**, antes del historial. El presupuesto calculado para historial fue 13414 caracteres con contexto 8192.

Estas cifras **no son tokens medidos**; aun así, muestran que la reserva fija no se adapta a la carga real. El turno actual tampoco queda necesariamente reducido bajo el presupuesto después de todos los recortes. Con contexto 2048/4096, el mínimo de 8000 caracteres de historial resulta particularmente agresivo.

**Recomendación:** medir uso real que informa Ollama, contar/estimar por modelo, reservar salida, limitar herramientas por tarea y fallar de manera explícita si el material no cabe. Para informes largos, trabajar por secciones con un expediente persistente y fuentes recuperables.

### A11 — Media de seguridad: comprobación HTTP incompleta frente a redirecciones y destinos

**Ubicación:** `kori.py:1434–1478`.

La URL inicial se comprueba con una lista literal de hosts y se sigue usando un opener que admite redirecciones. No se revalida cada salto ni se aplica una política de IP resuelta. El objetivo de bloquear el propio servidor y algunos destinos de metadatos queda incompleto ante alias, formas alternativas de dirección o redirecciones.

**Evidencia:** revisión estática; no se consultaron metadatos reales ni servicios ajenos.

**Recomendación:** validar cada salto y resolución de destino, limitar redirecciones y credenciales/cabeceras reenviadas, y definir perfiles: diagnóstico local autorizado versus internet. No bloquear toda red privada indiscriminadamente: Kori necesita diagnosticar redes del usuario. El acceso a destinos sensibles debe tener reglas y permisos explícitos.

### A12 — Media de robustez: entradas HTTP sin esquema estricto

**Ubicación:** `kori.py:4215`, `4325`, `4480`, `4501`.

`_cuerpo` acepta objetos JSON sin validar tipos de cada campo y algunos controladores llaman `.strip()` a valores externos. Por ejemplo, un `texto` numérico o un `nombre` de proyecto que sea una lista puede causar una excepción distinta de `ErrorHerramienta`, no cubierta por el manejador de errores de `do_POST`. Los cuerpos demasiado grandes o JSON malformado se convierten silenciosamente en `{}` en vez de devolver un error específico.

**Evidencia:** revisión estática; no se ejecutó fuzzing de todas las API.

**Recomendación:** esquemas de petición, límites por campo, respuestas 400/413 consistentes y pruebas de entradas malformadas. Añadir tiempos límite para lectura de clientes si alguna vez se permite acceso remoto.

## 4. Interpretación de las alertas automáticas

Bandit marcó XML, procesos, MD5/SHA-1, apertura de URL y enlace de red, entre otros. No hay que contar todas como fallos confirmados:

- MD5/SHA-1 se ofrecen como utilidades de conversión/hash; no se observó que autentiquen usuarios o protejan contraseñas. Advertir que no son opciones para seguridad; considerar `usedforsecurity=False` cuando corresponda.
- Ejecutar procesos es una función intencionada y tiene confirmación en el chat, pero no es un sandbox. Una orden aprobada tiene los permisos del usuario del sistema.
- Una alerta de contraseña por el texto `'None'` no demuestra una credencial incrustada.
- Los riesgos de XML y exposición remota sí tienen comprobaciones dirigidas descritas arriba.

Otros pendientes operativos: la clave de nube se guarda en JSON si se configura así; existe alternativa por variable de entorno, pero conviene un almacén de credenciales del sistema. El índice conserva las últimas 100 referencias de respaldo, mientras que no se observó una política de limpieza de las copias antiguas: definir retención y cuota de disco.

## 5. Funcionalidades prometidas versus estado real

| Función | Estado actual |
|---|---|
| Crear un archivo de texto/código | Disponible con confirmación; falta uniformar seguridad |
| Editar TXT/Markdown por fragmentos | Disponible con diff y respaldo |
| Crear Word básico | Disponible, sin maquetación avanzada validada visualmente |
| Rellenar plantilla Word con `{{campos}}` | Disponible con límites; corregir namespaces antes de prometer fidelidad amplia |
| Adaptar cualquier Word sin campos conservando diseño | No implementado |
| Leer PDF o documento escaneado | No implementado |
| Generar PDF nativo | No implementado; alternativa HTML → imprimir |
| Corrección ortográfica independiente del modelo | No implementada |
| Evaluación semántica verificable de rúbrica | No implementada; solo búsqueda textual y revisión solicitada al modelo |
| Citas verificadas con página y fuente | No implementadas como sistema documental |
| Aprender automáticamente al conversar | No: memoria e historial no reentrenan los pesos del modelo |
| Ejecución aislada en sandbox | No implementada |
| Pruebas reales de calidad del modelo | No hay una batería automatizada observada |

## 6. Ideas nuevas, ordenadas por valor para tu trabajo

| Prioridad | Idea | Qué te resuelve | Criterio para darla por terminada |
|---|---|---|---|
| 1 | **Asistente guiado de informes** | Pide tema, pauta, plantilla, datos, extensión y salida en un formulario sencillo | Puedes generar un informe sin recordar rutas y nombres de herramientas |
| 1 | **Biblioteca de plantillas por asignatura** | Guarda portada, campos, estilos y requisitos una sola vez | Seleccionar plantilla muestra versión, campos obligatorios y vista previa |
| 1 | **Expediente del trabajo** | Separa archivos fuente, instrucciones, evidencias, borradores y entrega final | Reiniciar Kori no hace perder el avance ni confundir datos de trabajos distintos |
| 1 | **Revisor de rúbrica con evidencias** | Te dice qué falta y en qué sección/página está cada respuesta | Cada criterio tiene estado, evidencia y limitaciones; no solo un check por palabra |
| 2 | **Arrastrar y soltar PDF/Word/imágenes** | Evita copiar rutas; permite trabajar con pautas escaneadas | Hay límites de tamaño, validación real de tipo y extracción segura |
| 2 | **Búsqueda en tus apuntes con fuentes (RAG)** | Responde usando tu material y muestra de dónde lo sacó | Cada afirmación documental enlaza archivo y página/fragmento; si no hay evidencia, lo dice |
| 2 | **Comparador de versiones** | Ves qué cambió en contenido, formato y referencias | Puedes aprobar por secciones y recuperar la versión anterior |
| 2 | **Corrector español separado** | Detecta errores comunes aunque el modelo los pase por alto | Sugerencias revisables, diccionario técnico y sin modificar comandos Cisco |
| 2 | **Exportación profesional** | Portada, índice, tablas, numeración, encabezados y PDF | Un corpus de plantillas supera revisión visual y no se desbordan tablas |
| 3 | **Carpeta de laboratorio inteligente** | Convierte configuraciones, capturas y resultados de red en anexos y tablas | Distingue resultados medidos de simulados y no inventa pruebas |
| 3 | **Panel de salud de la IA** | Muestra modelo, memoria usada, contexto, latencia y errores de herramientas | Puedes comparar configuraciones con la misma batería de tareas |
| 3 | **Perfiles de permisos** | Modo lectura, documentos y desarrollo con comandos | Una herramienta fuera del perfil no puede ejecutarse aunque el modelo la solicite |
| 3 | **Modo sin internet comprobable** | Evita envíos accidentales a nube o servicios de voz | Bloqueo técnico y aviso visible de qué procesos necesitan red |

Evitaría por ahora: múltiples agentes autónomos en paralelo sobre el mismo Word, acceso irrestricto a carpetas, memorizar todo sin consentimiento y descargar modelos cada vez más grandes sin medir calidad y memoria.

## 7. Herramientas recomendadas

Son propuestas de integración, **no están instaladas ni integradas en Kori** (salvo las dos herramientas temporales usadas en la auditoría). Verificar requisitos, licencias y compatibilidad antes de adoptarlas. No se consultaron versiones ni precios actuales.

### Para documentos e informes

- **python-docx**: creación y edición estructurada de Word. Adecuada para párrafos, estilos y tablas; no garantiza fidelidad de todo documento complejo al volver a guardar.
- **docxtpl**: plantillas Word con variables y bloques. Interesante para reemplazar el motor mínimo actual; ejecutar solo plantillas de confianza y no exponer objetos/funciones arbitrarios a la plantilla.
- **pypdf**: extracción y manipulación de PDF con texto. No convierte por sí solo una imagen escaneada en texto.
- **Tesseract OCR**: reconocer texto de escaneos, con idioma español; revisar tablas y errores de reconocimiento.
- **LibreOffice en modo headless**: exportar Word a PDF localmente. Requiere instalación externa, aislamiento del proceso y revisión de compatibilidad de fuentes/diseño.
- **Pandoc**: convertir un contenido estructurado a distintos formatos. Para PDF requiere elegir un motor adicional; no resuelve por sí solo plantillas Word arbitrarias.
- **LanguageTool local**: sugerencias ortográficas y gramaticales en español. Revisar requisitos del servidor local y evitar usar una API externa si el documento es privado.
- **Zotero**: gestionar fuentes y referencias. Útil para no pedirle al modelo que invente bibliografía; la integración y la verificación de las fuentes serían trabajo adicional.

### Para conocimiento local

- **SQLite FTS5**, si la distribución de SQLite lo incluye: empezar con búsqueda textual y metadatos, simple y fácil de respaldar.
- **Embeddings locales + FAISS o Chroma**, si la búsqueda textual no basta: búsqueda semántica con trazabilidad. Separar datos por proyecto y mantener la relación entre fragmento y documento/página.
- **Ollama** como runtime existente: medir herramientas, contexto y calidad de cada modelo; no cambiarlo solo por añadir otra capa de agentes.

### Para desarrollar con menos errores

- **Ruff**: análisis y formato de Python.
- **pytest + Coverage.py**: pruebas más pequeñas, fixtures y cobertura por módulo. Es posible mantener unittest si se prefiere no migrar.
- **Hypothesis**: generar casos difíciles de XML, rutas, campos y tamaños para pruebas de propiedades.
- **Bandit**: revisión estática de seguridad; revisar manualmente sus alertas.
- **Playwright**: probar en navegador confirmaciones, rechazos, descargas, reconexión, teclado y renderizado del chat.
- **pre-commit**: ejecutar comprobaciones antes de compartir cambios.
- **keyring**: guardar credenciales mediante el almacén del sistema cuando exista un backend apropiado.

La recomendación no es instalar todo: primero pruebas y seguridad; después un motor Word, un lector PDF y un corrector; búsqueda semántica solo cuando haya documentos suficientes que lo justifiquen.

## 8. Cómo se desarrolla realmente la IA de Kori

Kori no entrena un cerebro desde cero. Su funcionamiento actual es, de manera simplificada:

```text
Tu mensaje
  → instrucciones + perfil + proyecto + selección de skills
  → modelo local en Ollama (o proveedor de nube)
  → respuesta o petición de herramienta
  → validación y aprobación cuando corresponde
  → ejecución de código Python
  → resultado devuelto al modelo
  → respuesta final
```

Los pesos y la capacidad lingüística del modelo provienen del modelo descargado. Las skills son guías de texto; memoria e historial aportan contexto, no cambian esos pesos. Las nuevas herramientas amplían lo que puede hacer; no garantizan que el modelo elija bien cuándo usarlas.

### Arquitectura sugerida para informes confiables

```text
Entrada + plantilla + rúbrica + evidencias
  → expediente persistente y validación de permisos
  → extracción de texto/estructura con referencias de origen
  → plan aprobado de secciones y criterios
  → redacción por sección con fuentes
  → comprobaciones deterministas (campos, cifras, citas, estructura)
  → revisión lingüística + revisión semántica del modelo
  → motor de maquetación
  → validación del archivo + vista previa + aprobación
  → guardado atómico + versión + registro de auditoría
```

El «redactor» y el «revisor» pueden ser dos pasadas del mismo modelo. No es necesario cargar dos modelos simultáneamente ni montar un sistema multiagente. La segunda pasada puede detectar fallos, pero también compartir los errores del redactor: hace falta evidencia y revisión humana.

### Orden correcto para hacerla más inteligente

1. **Medir:** crear 20–30 tareas reales anonimizadas, con resultado esperado: lectura de pauta, campos, edición, tablas, no inventar fuentes, rechazar un dato faltante y ejecutar/rechazar herramientas.
2. **Mejorar contexto:** expediente, búsqueda documental, citas y selección de herramientas relevantes.
3. **Mejorar ejecución:** validadores de esquema, permisos, errores estructurados y recuperación tras fallos.
4. **Comparar modelos:** exactitud, uso correcto de herramientas, latencia, RAM/VRAM y cumplimiento de pautas, con las mismas tareas.
5. **Optimizar:** contexto y cuantización según el equipo, no según el número más grande disponible.
6. **Considerar ajuste fino solo después:** si persiste un patrón claro y hay ejemplos autorizados de calidad. No es la solución para documentos cambiantes ni reemplaza RAG y validaciones.

Indicadores útiles: porcentaje de archivos que abren sin reparación, campos obligatorios completos, criterios con evidencia, citas válidas, llamadas correctas a herramientas, cumplimiento de permisos, tiempo de tarea y número de correcciones humanas. «Suena convincente» no es una métrica suficiente.

## 9. Plan de implementación por etapas

### Etapa 1 — Cerrar la base

- Corregir A01–A05 y A08; añadir una prueba de regresión por fallo.
- Centralizar permisos y validación de peticiones.
- Añadir hashes a aprobaciones, guardado atómico y validación de archivos generados.
- Documentar el uso estrictamente local y los límites del motor Word.

**Salida esperada:** ninguna regresión conocida de esta auditoría sin prueba o decisión explícita.

### Etapa 2 — Producto útil para tus informes

- Formulario «Nuevo informe», biblioteca de plantillas y expediente por trabajo.
- Motor de plantilla más robusto con campos obligatorios.
- Checklist de rúbrica con evidencias y corrector español.
- Vista previa y exportación controlada a PDF.

**Salida esperada:** completar de principio a fin un informe real de ejemplo y abrirlo en Word/LibreOffice sin reparación.

### Etapa 3 — Conocimiento y calidad medibles

- Importación segura PDF/OCR y búsqueda con referencias.
- Conjunto de evaluaciones y panel de rendimiento del modelo.
- Pruebas en Windows y navegador dentro de CI; probar versiones de Python soportadas. La cabecera anuncia Python 3.9+, pero CI solo verifica 3.10–3.12: alinear el soporte declarado con versiones probadas y mantenidas.
- Separar progresivamente `kori.py` en servidor, modelos, permisos, almacenamiento, documentos y herramientas de red, manteniendo pruebas de compatibilidad.

**Salida esperada:** poder demostrar que un cambio mejora tareas reales sin empeorar seguridad ni velocidad de forma inadvertida.

## 10. Recomendación final

Para este proyecto, la mejora de mayor valor es **un taller de informes guiado**, no un chatbot con más botones: plantilla + pauta + evidencias + redacción + revisión trazable + archivo final versionado. Primero haría la etapa de correcciones, luego un informe completo como caso de aceptación y finalmente incorporaría PDF y búsqueda local con fuentes.
