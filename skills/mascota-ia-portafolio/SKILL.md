---
name: "mascota-ia-portafolio"
description: "Diseña y anima mascotas de IA originales con widget de soporte, y construye o reestructura la página del portafolio con calidad profesional y estética no futurista."
---

# Mascota de IA + soporte para portafolio

Este skill produce tres cosas que funcionan juntas:

1. **Una mascota original**, construida como SVG por capas y animada.
2. **Un widget de soporte** donde la mascota atiende a los visitantes.
3. **La página del portafolio**, con estructura, sistema de diseño y código ordenados.

El estándar es el de un equipo formado por un ingeniero de software y diseñadores digitales: cada decisión visual tiene una razón, y el código es mantenible, accesible y rápido.

## Proyecto base: Portafolio de Kryo

Ya existe un portafolio con mascota. **Se trabaja sobre él, no desde cero.** La versión oficial es el repositorio `KryoDevs/portafolio` de GitHub (copia local en `Documents\portafolio-kryo\portafolio-kryo`), publicado en Vercel. El artefacto "Portafolio de Kryo" es un borrador anterior con otro diseño: no usarlo como referencia. Antes de cambiar algo, leer el README, `docs/mascota.md` y el mapa de trabajo del portafolio.

Forma de trabajo en el repositorio: cada cambio pasa `npm test` y `npm run test:e2e` antes de subirse, y cada función nueva lleva su prueba.

Lo que ya está definido y se conserva:

- **Identidad:** "Hielo, cobre y río". Niebla glacial de base, pizarra nocturna de tinta, teal glacial para acciones y cobre como acento. Tema claro por defecto y tema oscuro seleccionable.
- **Mascota:** Kori, un mapache con un cable de red en las manos. El dibujo publicado es de estilo anime con audífonos cobre; está en rediseño hacia un estilo naturalista (proporciones reales, polerón negro, ojos pardos café con verde). La hoja de personaje es `docs/mascota.md` y los bocetos están en `docs/bocetos-kori.html`. No redibujar sin que el usuario haya elegido boceto.
- **Paleta (tokens):** `--bg`, `--surface`, `--line`, `--fg`, `--muted`, `--frost` (teal), `--moss`, `--copihue`, `--copper`, `--fur`, `--cream`, `--ink`, definidos en `assets/css/tokens.css` para claro y oscuro.
- **Tipografías:** Bricolage Grotesque (títulos), Instrument Sans (texto y etiquetas, en minúsculas), Fraunces itálica (acento), Caveat (voz de Kori). Space Mono solo para código y la terminal oculta. Se sirven desde `assets/fonts/`, sin Google Fonts.
- **Estructura:** `index.html`, `404.html`, `tarjeta.html`, `casos/`, `bitacora/`, `assets/css/` (`tokens`, `fonts`, `kori`, `styles`, `paginas`), `assets/js/` (`config`, `interface`, `main`, `kori`, `soporte`, `herramientas`, `terminal`, `accesos`), `api/` (función del soporte con IA), `docs/`, `scripts/`, `tests/`.
- **Secciones:** inicio, servicios, diagnóstico, trabajos, proceso, cotizador, sobre mí, formación, bitácora, contacto.
- **Configuración:** objeto `window.KRYO` (correo, disponibilidad, WhatsApp, LinkedIn, tarifas, clima). Todo ajuste nuevo va ahí.
- **Rig de Kori:** SVG `#ping` con grupos `.head`, `.ear`, `.eyes`, `.tail`, `.torso`, `.hop`; estados por clase `is-pinging`, `is-asleep`, `is-rainy`; símbolo reutilizable `#ping-head`; Kori de la esquina en `.buddy`.
- **Servicios:** apps y sitios web, redes, soporte y automatización. Contacto por correo, LinkedIn y GitHub.

Para una mascota distinta (un cliente u otro proyecto), partir de la Fase 1 y no reutilizar a Kori.

## Dirección visual: no futurista

Regla fija para la mascota, el widget y la página. El sitio debe sentirse cálido, hecho a mano y cercano, no de ciencia ficción.

**Evitar siempre:**

- Neón, resplandores (`glow`), bordes luminosos y luces que parpadean.
- Hologramas, rejillas en perspectiva, circuitos, líneas de escaneo, efecto glitch.
- Interfaces tipo HUD, vidrio esmerilado, fondos espaciales, partículas flotantes, degradados eléctricos.
- Tipografías tecno o monoespaciadas en titulares.
- En la mascota: partes robóticas, visores, ojos que brillan, accesorios cibernéticos. Es un animal, no un robot.
- Movimiento mecánico: giros exactos, destellos, entradas con rebote exagerado.

**Usar en su lugar:**

- Ilustración con oficio: trazo orgánico, sombras suaves, textura de pelaje y tela.
- Los tres tipos de letra actuales, con Caveat reservada para la voz de Kori.
- Superficies planas, bordes finos, sombras cortas. Mucho espacio en blanco.
- Detalles artesanales: subrayados a mano, huellas como separadores, stickers.
- Movimiento natural de animal: respiración, peso, cola que acompaña.
- El oficio de redes se muestra con **objetos físicos dibujados** (cable, conector, router), no con efectos digitales.

**Elementos que ya se quitaron del repositorio (noviembre de 2026).** La tabla queda como referencia de lo que no debe volver. También se quitaron las etiquetas en letra de máquina y mayúsculas, la numeración "01 /" de las secciones, los íconos flotantes junto a Kori y la cinta de servicios:

| Elemento actual | Lectura | Alternativa |
|---|---|---|
| LED que parpadea en audífonos y conector | luz tecnológica | punto fijo de color, sin parpadeo |
| Brillo radial que sigue al cursor en tarjetas | resplandor | cambio de borde y leve elevación |
| Desenfoque de fondo en la barra de navegación | vidrio esmerilado | fondo sólido con línea inferior |
| Estrellas que titilan y chispas al tocar a Kori | partículas | hojas, gotas o huellas dibujadas |
| Arcos de señal sobre la cabeza al hacer ping | icono wifi animado | gesto corporal: orejas arriba y saludo |
| Paquetes animados en el mapa de red del pie | diagrama digital | mapa dibujado a mano con cable punteado |
| Terminal oculta | consola de hacker | mantener como sorpresa oculta, sin protagonismo |

La paleta se conserva. Si un color resulta futurista por cómo se usa, mantener el color y aplicarlo plano.

## Antes de empezar

- Leer el HTML, los tres CSS y el JS de la mascota. Lo existente manda: tokens, nombres de clases, convenciones.
- Preguntar solo lo que no se pueda deducir, máximo 3 preguntas. Ejemplo: ¿el soporte usará IA real o respuestas predefinidas?
- Trabajar por fases y mostrar un avance visible al terminar cada una.

## Fase 1: Hoja de personaje

Escribir `docs/mascota.md`. Para Kori, documentar lo que ya existe; para una mascota nueva, definirlo:

- **Concepto** en una frase y qué representa de la marca.
- **Personalidad:** 3 rasgos y cómo se notan en el movimiento.
- **Voz en el chat:** cercana, con humor breve, frases cortas, español de Chile neutro. Seguir el tono de las frases que Kori ya dice en el sitio.
- **Anatomía y proporciones:** silueta reconocible a 32 px.
- **Paleta del personaje** con el rol de cada color.
- **Poses clave:** reposo, saludo, escuchando, pensando, hablando, feliz, error, dormida.

### Regla de originalidad

El diseño debe ser propio. No copiar ni parecerse a personajes de películas, juegos o marcas, ni calcar ilustraciones ajenas. Si la silueta recuerda a un personaje existente, cambiar proporciones, rasgos y vestuario.

## Fase 2: Rig SVG

- Un solo SVG en línea con `viewBox` fijo. Un `<g>` por parte móvil, con clase o `id` estable.
- `transform-origin` definido en cada articulación (base de oreja, hombro, base de cola).
- Colores solo mediante variables CSS.
- Estilo realista dentro de SVG: formas superpuestas, degradados suaves y mechones en el borde de la silueta. Mantener el SVG liviano.
- Las partes repetidas (orejas, brazos) se definen una vez y se reflejan, como ya hace el rig actual.
- En Kori, **ampliar el rig existente**: agregar las partes que falten (brazo que saluda, boca para hablar) sin renombrar lo que ya funciona.
- Mantener al día el avatar `#ping-head`, el favicon y los stickers.

## Fase 3: Animación

Unificar los estados en una sola máquina de estados. Conservar las clases actuales y sumar las nuevas con el mismo patrón `is-*`.

| Estado | Cuándo | Movimiento |
|---|---|---|
| reposo | por defecto | respiración, parpadeo, cola que se mece, bigotes |
| saludo | primera visita, abrir el chat | levanta el brazo una vez |
| escuchando | el visitante escribe | ladea la cabeza, orejas atentas |
| pensando | esperando respuesta | mirada hacia arriba, cola más rápida |
| hablando | llega la respuesta | boca en ciclo corto |
| feliz (`is-pinging`) | toque, mensaje copiado | salto pequeño, ojos sonrientes |
| error | fallo de red | orejas abajo |
| dormida (`is-asleep`) | de noche o sin actividad | ojos cerrados, respiración profunda |
| lluvia (`is-rainy`) | llueve en Valdivia | paraguas |

Reglas:

- Animar solo `transform` y `opacity`.
- Duraciones: microgestos 150 a 250 ms, gestos 400 a 750 ms, ciclos de reposo 3 a 9 s.
- Anticipación antes del salto; cola y orejas llegan después que el cuerpo.
- CSS para ciclos; Web Animations API para gestos por evento. Sin librerías salvo que se pidan.
- Los ojos siguen al cursor con desplazamiento corto; sin cursor, miran solos a los lados.
- Pausar cuando la mascota sale de pantalla o la pestaña no está visible.
- **Obligatorio:** respetar `prefers-reduced-motion`, como ya hace el sitio.

## Fase 4: Widget de soporte

**El soporte ya existe:** Kori de la esquina (`.buddy`) abre el panel `#soporte`, con respuestas preparadas en `assets/js/soporte.js` y la IA opcional en `api/chat.js` (interruptor `soporteIA` en `config.js`, conocimiento en `api/_conocimiento.js`). Mejorarlo, no rehacerlo. No crear un segundo botón flotante. Al tocarlo se abre un panel de conversación con globos de diálogo simples, en la tipografía y superficies del sitio. No debe parecer una consola de IA.

**Nivel 1, siempre incluido (sin backend):**

- Base de conocimiento en `assets/data/soporte.json`: servicios, trabajos, forma de trabajo, contacto. Los precios salen de `window.KRYO`; si son `null`, responder "a cotizar".
- Botones de preguntas rápidas y coincidencia por palabras clave.
- Derivar a lo que ya existe: el diagnóstico de cuatro preguntas, el cotizador y el formulario de contacto. El widget los abre o lleva a ellos; no los duplica.
- Conservar los comentarios de Kori según la sección visible, como saludo inicial del panel.
- Sin respuesta: ofrecer el contacto directo. Nunca inventar.

**Nivel 2, opcional (IA real):**

- El navegador nunca llama directo a la API del modelo ni contiene la clave. Ruta: widget → función serverless (Vercel o Supabase Edge Function) → API del modelo.
- La función guarda la clave en variables de entorno, limita peticiones por IP y recorta el largo de mensaje e historial.
- El prompt de sistema se arma con la voz de `docs/mascota.md` y el contenido de `soporte.json`. Instrucción fija: responder solo sobre el portafolio y los servicios; ante lo desconocido, derivar al contacto.
- Se activa con una opción en `window.KRYO`. Si la función falla, caer al Nivel 1 y pasar la mascota a error.

**En ambos niveles:**

- El primer mensaje declara que es un asistente automático y no una persona.
- No pedir datos sensibles. Historial solo en `sessionStorage`.
- Accesibilidad: botón con `aria-label`; panel como `<dialog>` con foco atrapado, cierre con Escape y devolución del foco; mensajes nuevos en región `aria-live="polite"`.
- Conectar los eventos del chat con los estados de la Fase 3.

## Fase 5: Página y estructura

**Orden de secciones.** El sitio tiene diez; cuidar que el recorrido de un cliente sea claro:

1. Inicio: quién es, qué hace y para quién; Kori; un botón principal y uno secundario.
2. Servicios.
3. Trabajos, cada uno con problema, solución, tecnologías y enlaces.
4. Cómo trabajo.
5. Diagnóstico y cotizador, como herramientas para decidir.
6. Sobre mí y formación.
7. Bitácora.
8. Contacto.

Proponer reordenar o fusionar solo con una razón concreta, y confirmar antes.

**Estructura de archivos.** Hoy el CSS y el JS principales viven dentro de `index.html`. Separarlos sin cambiar el comportamiento:

```
portafolio-kryo/
├── index.html
├── tarjeta.html
├── casos/            # un HTML por caso
├── bitacora/         # índice + notas
├── assets/
│   ├── css/
│   │   ├── tokens.css     # colores, tipografías, radios
│   │   ├── styles.css     # base y componentes
│   │   ├── paginas.css    # casos, bitácora, tarjeta
│   │   └── kori.css       # rig y animaciones
│   ├── js/
│   │   ├── config.js      # window.KRYO
│   │   ├── main.js
│   │   ├── kori.js        # máquina de estados
│   │   ├── soporte.js     # widget
│   │   └── herramientas.js
│   ├── data/
│   │   ├── proyectos.json
│   │   └── soporte.json
│   └── img/
├── api/chat.js       # solo con Nivel 2
├── docs/mascota.md
└── README.md
```

**Sistema de diseño:**

- Todo valor visual sale de `tokens.css`. No escribir colores ni tamaños sueltos.
- Reutilizar los componentes que ya existen (`.btn`, `.card`, `.skill`, `.chips`, `.sec-head`, `.squig`, `.hand`) antes de crear otros.
- El acento copihue se reserva para énfasis y foco; escarcha para acciones.
- Contraste mínimo 4.5:1 en texto, en tema claro y oscuro. Foco visible en todo lo interactivo.

**Ingeniería:**

- HTML semántico, un solo `h1`, enlace para saltar al contenido.
- Sin scroll horizontal desde 375 px.
- Imágenes con `width`, `height` y `loading="lazy"`. JS con `defer`.
- SEO: `title`, descripción, Open Graph con imagen de Kori, `lang="es"`.
- Resolver los pendientes marcados con `TODO` en el código: capturas reales en vez de ilustraciones de portada, cifras de resultado y un alias limpio para la demo.
- README: cómo ejecutar, cómo agregar un trabajo o una nota, cómo publicar.

## Fase 6: Verificación

Abrir la página y comprobar antes de dar algo por terminado:

- [ ] La mascota se ve bien a 52 px, 200 px y 370 px.
- [ ] Cada estado se dispara con su evento y vuelve a reposo.
- [ ] Con movimiento reducido no hay animación continua.
- [ ] El widget se usa completo solo con teclado.
- [ ] Sin errores en consola; sin clave de API en el código del navegador.
- [ ] Correcto en 375 px, 820 px y 1280 px, en tema claro y oscuro.
- [ ] Nada de la lista "Evitar siempre" aparece en la mascota, el widget ni la página.
- [ ] El diseño no recuerda a ningún personaje existente.
- [ ] Diagnóstico, cotizador, formulario y enlaces siguen funcionando.

Informar qué se verificó y qué no se pudo verificar.

## Entregables

- `docs/mascota.md`
- Rig de la mascota ampliado, con avatar, favicon y stickers al día
- `kori.css` y `kori.js` con todos los estados
- Widget de soporte (Nivel 1 siempre; Nivel 2 si se pidió)
- Página con la estructura indicada y README