# Kori — asistente personal local

Kori corre en tu PC como una app web local (`http://127.0.0.1:8765`). No instala nada más que lo que tú decidas y solo escucha en tu propio equipo.

## Encenderlo

**Primera vez**

1. Instala **Python 3** (python.org, marcando "Add python.exe to PATH") si no lo tienes.
2. Instala **Ollama** desde https://ollama.com/download (es el cerebro local).
3. Doble clic en **`iniciar_kori.bat`**. Revisa todo, ofrece descargar el modelo `qwen3:4b-instruct` (unos 2,5 GB) y abre Kori.
4. Doble clic en **`crear_acceso_directo.bat`**: crea el icono "Kori" en el Escritorio y en el menú Inicio, y pregunta si quieres que se encienda con Windows.

**Día a día**

- **Ctrl+Alt+K** o el icono **Kori**: lo abre sin ventana negra. Si ya estaba encendido, solo trae la pestaña.
- Kori despierta a Ollama solo si no estaba corriendo.
- Para apagarlo: botón **Apagar** abajo a la izquierda (libera la memoria del modelo).
- Si algo falla sin ventana, el registro queda en `data/kori.log`. `iniciar_kori.bat` sigue sirviendo para verlo todo en consola.

Usa Chrome o Edge: el dictado por voz solo existe en esos navegadores.

## Qué hace

| Función | Cómo |
|---|---|
| Cerebro híbrido | Botones **Local / Nube** arriba del chat. Local usa Ollama (gratis, privado). Nube usa la API de Anthropic con tu propia API key (se configura en *Ajustes*, se cobra por uso). |
| Modo Experto (Combinado o Selección múltiple) | Botón **Experto: Combinado** arriba del chat. Por defecto fusiona **Informática + Redes/Telecom + Web/Cloud + Datos/SQL + Ciberseguridad** (hasta 2 skills a la vez), o puedes marcar **1 o varias especialidades** a medida. |
| Contexto de programación y Proyecto en foco | Selector **Proyecto: Automático / Foco** en la barra superior (o botón *Enfocar en el chat* en la pestaña Proyectos). Detecta stack, scripts, rama Git y archivo **`KORI.md` / `.korirules`** (reglas por proyecto), e incluye `analizar_proyecto`, `estado_git`, `editar_archivo` (con diff visual y validación de sintaxis Python/JSON), `probar_http` y `utilidades_dev` (matemática exacta, binario/hex/IP, SHA-256, Base64, JWT, Regex, Timestamp). |
| Redes y Telecomunicaciones (exactas por código) | `calcular_subred`, `calcular_vlsm`, `calcular_telecom` (radioenlace Friis + Fresnel, fibra óptica GPON Clase B+/C+, VoIP + Erlang B, sumarización CIDR), `generar_router_on_a_stick`, `generar_servicios_red` (OSPF, DHCP, NAT/PAT, SSHv2, Switch L3 SVI), `generar_acl`, `auditar_config_cisco` (revisa `show running-config`), `probar_conexion` y `diagnosticar_red` (DNS, puertos TCP remotos/locales y rutas). |
| Tareas, Memoria y Exportación | Pestaña **Tareas**, buscador en memoria y notas (`buscar_memoria`), plantillas rápidas escribiendo **`/`** en la caja de chat y botón **Exportar** para bajar la conversación en `.md`. |
| Estado, Respaldos y Acción segura en el PC | `estado_pc` en solo lectura; `ejecutar_comando`, `editar_archivo`, `escribir_archivo`, `restaurar_respaldo` y `abrir` **siempre muestran vista previa/diff y esperan tu aprobación**, guardando respaldo indexado en `data/respaldos` con botón **Revertir este cambio** en 1 clic. |
| Voz | Micrófono para dictarle; botón **Voz** para que lea sus respuestas. |

## Al abrir Kori

Kori te pregunta con qué cerebro trabajar: un perfil local (Rápido, Equilibrado, Potente, Máximo), otro modelo instalado, o Claude en la nube. No carga nada hasta que eliges. Si prefieres que use siempre el último, marca "No volver a preguntar" (se reactiva en Ajustes).

## Skills y perfil

- `skills/` tiene las mismas skills que usas en Claude (redes y Packet Tracer, telecomunicaciones, archivos .pkt, mascota y portafolio, auditoría de proyectos, sitios para Hostinger). Kori adjunta sola la que calza con lo que pides y lo muestra con una etiqueta junto a su nombre. Puedes apagarlas en Ajustes → Skills, o agregar otra copiando una carpeta con su `SKILL.md`.
- `data/perfil.md` es lo que Kori sabe de ti. Se edita en Ajustes → Lo que Kori sabe de ti.
- En modo Nube (Claude), Kori puede buscar en internet si lo permites en Ajustes.

## Ajustes útiles

- **Otro modelo local:** en *Ajustes* escribe el nombre después de bajarlo con `ollama pull <modelo>`. Debe soportar *tools*. Medido en tu notebook: `qwen3:4b-instruct` responde a unos 11-13 tokens/s y `qwen3:8b` a unos 5-6, con resultados parecidos en las pruebas. Evita las variantes *thinking* (como `qwen3:4b` a secas): razonan antes de cada respuesta y son mucho más lentas; Kori oculta ese razonamiento si aparece.
- **Puerto, nombre de usuario, tamaño de contexto:** `data/config.json`.
- **Todo tu contenido** (tareas, notas, memoria, historial, clave) vive en la carpeta `data/`. Respáldala o bórrala cuando quieras. No la subas a GitHub: contiene tu API key si la configuraste.

## Límites que conviene saber

- Un modelo local de este tamaño es bastante menos capaz que uno en la nube: a veces se equivoca al usar herramientas o responde lento. Para tareas difíciles, cambia a Nube.
- En modo Nube, tus mensajes y los archivos que Kori lea para responder se envían a la API.
- El dictado de Chrome/Edge usa el servicio de voz del navegador (necesita internet), aunque el cerebro sea local.
- Kori solo responde cuando la ventana del servidor está abierta; no corre en segundo plano ni te avisa por su cuenta.
