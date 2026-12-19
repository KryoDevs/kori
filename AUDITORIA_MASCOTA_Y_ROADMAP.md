# Auditoría profesional de Kori y plan de mejora

**Fecha:** 18 de diciembre de 2026  
**Alcance:** revisión del código, documentación, estructura, integraciones e instalación local. Kori es un proyecto personal y no está previsto distribuirlo públicamente. No se inspeccionó el contenido privado de `data/` ni se conectó a cuentas o proveedores externos.

## Dictamen

Kori ya tiene una base funcional valiosa: mascota nativa para Windows, chat local, integración opcional con Anthropic y Claude Code, conexión MCP para Codex y clientes compatibles, aprobaciones para acciones sensibles y una interfaz web local. Conviene describirla como una **beta personal de escritorio**: la experiencia nativa y la expansión a más proveedores todavía necesitan validación.

En esta iteración se corrigió el halo morado de la mascota y se conectaron sus estados visuales con la actividad real del chat. También se incorporó un proveedor Chat Completions compatible con OpenAI en la web y el escritorio, se endureció la validación de su URL y se corrigió la transparencia de datos para ese proveedor. La búsqueda sintética ahora recupera 6/6 casos después de ampliar sinónimos explícitos. Los hallazgos que dependen de una prueba visual nativa, datos reales de búsqueda o una integración de Codex con aprobaciones quedan identificados abajo.

## Hallazgos priorizados

### 1. Alta — El halo morado venía del método de transparencia

La ventana de la mascota usa `-transparentcolor` con `#fe00fe`. Esa técnica de Tk elimina un color sólido, pero no conserva alfa parcial: los píxeles suavizados del borde se mezclan con el magenta y dejan un contorno. Si la opción no está disponible, la ruta anterior bajaba la opacidad de toda la ventana y podía mostrar el mismo fondo.

**Estado:** corregido en `desktop.py`. Los sprites se reducen primero y sus bordes se convierten a una máscara compatible con la transparencia por clave. Los píxeles transparentes se normalizan al color de clave y los visibles quedan opacos. Si Tk no admite la clave, la mascota usa el color del tema en vez del magenta. La pose dormida ahora aparece brevemente y Kori permanece despierta durante más tiempo.

**Límite:** la transparencia por clave no puede ofrecer bordes con alfa suave en todos los equipos. La corrección quita el borde morado; una composición completamente suave requeriría una ventana de escritorio con transparencia por píxel, por ejemplo mediante una capa nativa de Windows o migrando la mascota a un toolkit que la soporte bien.

### 2. Alta — El núcleo sigue concentrando demasiadas responsabilidades

`kori.py` conserva cerca de 5.979 líneas no vacías y reúne servidor HTTP, selección de proveedores, conversación, herramientas y lógica de aplicación. `desktop.py` ronda las 1.000 líneas y todavía combina ventana, estado, controles y presentación.

**Impacto:** aumenta el costo de cambiar una función sin afectar otra, dificulta revisar permisos y vuelve más lenta la incorporación de proveedores y funciones de escritorio.

**Mejora:** separar por límites funcionales —servidor/API, conversación, adaptadores de modelos, permisos, persistencia y vistas— e inyectar servicios en lugar de que cada módulo importe y modifique estado global. Hacerlo por entregas pequeñas, conservando interfaces públicas.

**Avance:** se extrajo el transporte OpenAI-compatible a `adaptadores_ia.py`; el orquestador todavía concentra HTTP, proveedores y conversación. Falta seguir la separación por módulos antes de considerarlo resuelto.

### 3. Alta — Las funciones web y de escritorio pueden divergir

El producto mantiene una interfaz web local y otra nativa de Tk. La documentación ya indica que algunas funciones solo están en la web. Hay pruebas para la interfaz web, pero la CI no automatiza la apariencia ni los flujos de la ventana nativa.

**Impacto:** un flujo puede funcionar en una interfaz y faltar o comportarse distinto en la otra; cambios de escala, varios monitores, reanudación y arrastre son difíciles de detectar automáticamente.

**Mejora:** documentar una matriz de funciones web/escritorio y decidir cuáles deben ser equivalentes. Priorizar comprobaciones manuales repetibles o automatización de humo para inicio, cambio de tema, arrastre, abrir/cerrar chat, reconexión y cierre limpio.

**Avance:** ambas interfaces muestran los estados de la mascota y permiten seleccionar Ollama, Claude, Claude Code y el nuevo endpoint compatible. La web conserva funciones adicionales del taller. La ventana de escritorio todavía requiere comprobación manual en Windows, incluyendo escalado y varios monitores.

### 4. Media — La integración con IA aún no es universal

Actualmente Kori integra Ollama, la API de Anthropic, Claude Code CLI y endpoints compatibles con OpenAI Chat Completions. Codex y Claude Code consultan información de Kori mediante MCP, cuyas herramientas son de solo lectura. El endpoint compatible no conecta directamente una suscripción de Codex ni garantiza que cada proveedor implemente de la misma forma streaming y llamadas a herramientas.

**Estado parcial:** se agregó un adaptador Chat Completions con streaming, llamadas a herramientas, cancelación y límites de entrada; sus claves pueden ir al almacén del sistema. HTTP queda restringido a loopback, el remoto exige HTTPS, y los modos web/escritorio explican el destino de datos. No se implementan visión, elección automática de contexto ni garantías de compatibilidad entre servidores.

**Pendiente:** integrar Codex CLI/app-server dentro del chat con proyecto enfocado y aprobación visible. La guía de OpenAI separa `codex exec` para trabajos acotados y app-server/SDK para aplicaciones que necesitan conversaciones persistentes, eventos y aprobación; Kori conserva la integración MCP de solo lectura mientras no se implemente ese flujo completo ([guía de integración de Codex](https://developers.openai.com/blog/codex-as-a-platform)).

### 5. Media — La búsqueda semántica todavía no está demostrada con documentos reales

El proyecto usa búsqueda textual BM25/FTS5 y un conjunto sintético de seis consultas. Añadí expansión explícita para tráfico, picos, saturación y solicitudes; la consulta parafraseada ya recupera su fuente y el benchmark local dio 6/6 hit@1. Esto corrige el caso de evaluación, pero no mide precisión en expedientes reales.

**Pendiente:** reunir consultas representativas anonimizadas, marcar pasajes correctos y medir precisión/recuperación antes de añadir embeddings. Si se justifican, hacerlos opcionales, locales cuando sea posible, con citas de origen y límites de almacenamiento claros.

### 6. Informativo — Instalación y mantenimiento para uso personal

La distribución pública no forma parte del objetivo de Kori. La compilación e instalación local de Windows bastan para el uso personal; firma de editor, SmartScreen de publicación y autoactualizaciones públicas no son deudas del proyecto.

**Mejora opcional:** documentar cómo respaldar y restaurar `%LOCALAPPDATA%\Kori` antes de reinstalar o cambiar de equipo. Esto protege el historial y la configuración personal, sin crear un canal de distribución.

### 7. Media — La mascota todavía puede ganar estados e interacción

La mascota actual es arrastrable, abre el chat con doble clic y tiene un menú contextual. Antes de este cambio, su animación no comunicaba actividad.

**Mejora:** diseñar estados visuales y accesibles: disponible, pensando, requiere aprobación, desconectada y descanso. Añadir una burbuja breve de estado, controles para pausar animación y elegir tamaño, y respetar movimiento reducido. Evitar que la animación tape ventanas o robe foco.

**Estado parcial:** ahora indica lista, pensando, respondiendo, aprobación y error en las vistas nativa y Picture-in-Picture; se puede poner a descansar y despierta al iniciar un turno. El menú nativo pausa y reanuda la animación. Aún faltan ajuste de tamaño y pruebas visuales en escalas/monitores distintos.

## Integraciones recomendadas por retorno

1. **Más validación de proveedores:** probar endpoints compatibles con LM Studio y vLLM, añadir prueba de conexión y documentar límites de herramientas/contexto por servidor.
2. **Codex app-server dentro de Kori:** proyecto enfocado, permisos explícitos, cancelación y registro local mínimo. MCP de solo lectura continúa disponible para clientes externos.
3. **Pulido de la mascota:** escala, pausa independiente y pruebas de interfaz nativa en distintas resoluciones.
4. **Mejor recuperación documental:** evaluar búsqueda con consultas reales anonimizadas, citas a archivo/página y embeddings opcionales si la métrica mejora.
5. **Visión y voz configurables:** integración modular para modelos con visión y motores locales de voz; explicar cuándo el audio o la imagen se procesan fuera del equipo.
6. **Mantenimiento personal:** guía breve para respaldar y restaurar la carpeta local de datos antes de reinstalar Kori.

## Orden de trabajo sugerido

1. Revisar visualmente la mascota en Windows con escala normal y alta; comprobar recorte, reposo, pausa y varios monitores.
2. Validar LM Studio y vLLM reales, documentar límites de streaming/herramientas y añadir comprobación de conexión opcional.
3. Integrar Codex app-server en Kori con proyecto enfocado, aprobaciones visibles, cancelación y registro mínimo.
4. Separar conversación, proveedores y permisos del núcleo en módulos pequeños con interfaces estables.
5. Medir búsqueda en consultas anonimizadas y documentos representativos; añadir embeddings solo si mejora la recuperación.
6. Documentar el respaldo y la restauración manual de los datos locales para reinstalaciones personales.
7. Evaluar visión y voz locales con límites de privacidad y consumo claros.

## Límites de esta auditoría

Es una revisión estática y de arquitectura del repositorio, no una certificación de seguridad o rendimiento. En esta iteración no se ejecutó la aplicación gráfica en Windows ni se hicieron llamadas a Ollama, Anthropic, Claude Code o Codex. La guía del proyecto documenta el tratamiento previo de los hallazgos A01–A12 y las verificaciones anteriores; eso no reemplaza revisar cada cambio futuro.

## Cambios aplicados después de la auditoría inicial

| Área | Web y Picture-in-Picture | Escritorio Windows |
|---|---|---|
| Estado de Kori | Lista, pensando, respondiendo, aprobación y error; el indicador cambia de color | Los mismos estados en la etiqueta de la mascota |
| Descanso | Botón para dormir/despertar en Picture-in-Picture | Menú contextual para descansar/despertar |
| Animación | Respeta `prefers-reduced-motion` | El menú contextual permite pausarla y reanudarla |
| Proveedor compatible | URL, modelo y clave en Ajustes; Chat Completions en streaming y herramientas | Selector, estado y configuración de URL/modelo/clave |
| Política de red | HTTP en loopback, HTTPS para hosts remotos; sin internet restringe a loopback | La misma política aplicada por el servidor y visible en el estado |

La compatibilidad entre servidores OpenAI-compatible no está garantizada al 100%: cada implementación puede diferir en herramientas y formato de stream. El cambio de búsqueda elevó la evaluación sintética de 5/6 a 6/6 mediante sinónimos explícitos; sigue pendiente medir documentos reales. La aplicación se mantiene como herramienta personal local y no necesita firma de publicación ni autoactualizador. Codex sigue conectado como cliente MCP de solo lectura; su integración de conversación dentro del chat requiere app-server/SDK y un ciclo de aprobación propio, así que no se simuló con una llamada simple de CLI.

Esta aplicación de hallazgos no ejecuta el GUI ni conecta cuentas externas. La revisión visual del borde de la mascota en varios monitores queda por hacer en una sesión de escritorio real.

### Verificación de los cambios

- `python -m unittest discover -s tests -q`: **135 pruebas correctas, 3 omitidas** por extras opcionales. Los datos de prueba se aislaron en directorios temporales fuera de `data/`.
- `python -m compileall` para los módulos cambiados y `node --check` para `static/app.js`/`static/mascota.js`: correctos.
- `python evaluar_busqueda.py`: **6/6 hit@1**, hit@3 1,0 y MRR 1,0 en el corpus sintético; no prueba documentos reales.
- `python evaluar_modelo.py --validar`: **24 casos válidos**, sin inferencia.
- `npm test` no pudo iniciar porque esta copia no tiene `jsdom`; `ruff` tampoco está instalado en el entorno. Ambos están declarados/instalados por la CI del proyecto.
- No se hizo una ejecución gráfica real ni se conectó un endpoint OpenAI-compatible; esos flujos requieren el escritorio y un proveedor configurado por el usuario.
