# Proyectos open-source muy similares a Kori — comparativa de arquitectura

**Corte documental: 27 de diciembre de 2026.** Propósito: estudiar cómo otros
resuelven lo mismo que Kori (asistente local, con herramientas, aprobaciones y
cerebros locales/nubes) para decidir refactorizaciones. Complementa
`COMPARACION_SEIS_PROYECTOS.md` (corte 19-dic, orientado a escritorio): este
informe añade la dimensión que a esa fecha no era central para Kori, los
**agentes de terminal**, y actualiza el estado de los proyectos previos.

**Método y límites:** revisión documental de README, licencias y guías
publicadas (enlaces abajo); no instalamos, ejecutamos, medimos ni auditamos
esos proyectos. Las capacidades son lo que sus autores documentan. Las cifras
de actividad corresponden a lo publicado por terceros en las fechas citadas.

## La lista corta

| Proyecto | Forma | Licencia | Cerebros | Herramientas/extensión | Aprobaciones y sandbox | Estado (dic 2026) |
| --- | --- | --- | --- | --- | --- | --- |
| **OpenAI Codex CLI** | CLI | Apache-2.0 | GPT (ChatGPT/API) | shell, git, tests; MCP | Política + sandbox del SO (Seatbelt/bubblewrap+seccomp) | Vivo, releases constantes |
| **Gemini CLI** | CLI | Apache-2.0 | Gemini (API) | shell, archivos, búsqueda; MCP cliente; extensiones | Confirmación por herramienta | Vivo; capa gratuita movida a Antigravity (jun 2026) |
| **Goose** | CLI + escritorio | Apache-2.0 | 85+ proveedores, modelos locales sin servidor | 70+ extensiones MCP; skills; recetas YAML | Auto / approve / smart_approve / chat; revisor adversario | Vivo, release semanal; fundador de AAIF (Linux Foundation) |
| **Aider** | CLI | Apache-2.0 | BYOK: OpenAI, Anthropic, Ollama, LM Studio… | repo map, linting; sin MCP | Auto-commits en git como mecanismo de revert | Vivo (0.86.2); sin MCP |
| **Cline** | IDE (VS Code/JetBrains) + CLI + escritorio | Apache-2.0 | BYOK | MCP; reglas `.clinerules` | **Plan/Act con aprobación por paso** | Vivo, 70k+ ⭐; comprado por Replit (16-dic-2026), local sigue |
| **Open Interpreter** | CLI | Apache-2.0 (era AGPL-3.0) | modelos abiertos (Kimi, Qwen, DeepSeek) | binario único; harness por modelo | Sandbox nativo del SO + política de aprobación | **Reescrito en Rust** (fork de Codex) a mitad de 2026 |
| **Open WebUI** | Web autoalojada | BSD-3 + cláusula de marca (no OSI) desde 0.6.6 | Ollama, vLLM, cualquier API compatible | Tools/functions; MCP Streamable HTTP | Servidores de herramientas = decisión de seguridad | Vivo (0.13.x), ~máxima adopción web |
| **AnythingLLM** | Escritorio + Docker | MIT | locales + nube | workspaces con RAG aislado; agents; Agent Flows; MCP | Agentes activados por workspace | Vivo (1.21.0, dic 2026); 69,5k ⭐ |

Fuentes: [Codex CLI](https://github.com/openai/codex/) y sus
[modos de sandbox y aprobación](https://github.com/openai/codex/blob/rust-v0.36.0/codex-rs/core/prompt.md)
(enforcement por sistema operativo: [2](https://lizard.build/blog/codex-cli));
[Gemini CLI](https://github.com/google-gemini/gemini-cli) y su
[integración MCP](https://docsearch.algolia.com/mcp/docs/repo/google-gemini/gemini-cli);
[Goose](https://theaiagentindex.com/agents/goose) y sus
[modos de permisos](https://goose-docs.ai/docs/guides/managing-tools/goose-permissions/)
(guía práctica: [1](https://agentvera.dev/blog/how-to-use-goose/));
[Aider](https://theaiagentindex.com/agents/aider) y su
[integración git](https://aider.chat/docs/git.html);
[Cline/Roo](https://www.pkgpulse.com/guides/cline-vs-roo-code-vs-aider-open-source-ai-coding-agents-2026)
(resumen de agentes: [2](https://openalternative.co/blog/best-open-source-ai-coding-agents);
adquisición de Cline: [3](https://capy.ai/resources/best-open-source-ai-coding-agents));
[Open Interpreter](https://hivebook.wiki/wiki/open-interpreter-local-natural-language-code-execution)
(historia de la reescritura: [1](https://ai.miraheze.org/wiki/Open_Interpreter),
[3](https://mindpattern.ai/s/2026-07-19-open-interpreter-rebooted-as-a-coding-agent-for-open-models-including-kimi-k3));
[Open WebUI](https://kevinwelter.com/en/blog/open-webui) y su
[ficha técnica](https://wiki.wyrdwerk.com/tools/openwebui);
[AnythingLLM](https://zakariaelahbabi.com/en/anythingllm-local-ai-guide/)
(revisión 1.21.0: [3](https://pasqualepillitteri.it/en/news/3844/anythingllm-what-it-is-review-2026)).

## Dónde está la paridad con Kori (y dónde no)

Kori hoy: chat web + Agente CLI + 41 herramientas con perfiles y aprobaciones +
bitácora SHA-256 + espacios + conectores + actualizador, todo stdlib y en
español. Contraste arquitec­tónico:

| Capacidad | Kori | Mejor referente | Brecha |
| --- | --- | --- | --- |
| Aprobación humana por acción | ✔ fichas + [s/N] + rechazo por omisión | Cline (Plan/Act por paso), Goose (approve) | **Ninguna en concepto**; Kori es tan estricta como los más serios |
| Bitácora verificable de acciones | ✔ SHA-256 encadenado | Nadie la tiene como primera clase | **Ventaja de Kori** |
| Sandbox a nivel SO para comandos | ✘ (los comandos corren con permisos del usuario) | Codex CLI, Open Interpreter (Seatbelt/bubblewrap/Job Objects) | **La brecha #1** |
| Cliente MCP | ✘ (Kori solo expone puente MCP de lectura) | Goose, Gemini CLI, Cline, Open WebUI, AnythingLLM | **La brecha #2** (estándar de facto) |
| Cerebros locales/nubes múltiples | ✔ Ollama/Anthropic/compatible | Goose (85+), Aider (límites/planificador) | Paridad funcional para el caso de uso; Goose supera en variedad |
| Espacios de trabajo con contexto | ✔ espacio.py | AnythingLLM (workspaces + RAG aislado) | A AnythingLLM le falta la regla "notas = contexto, no instrucciones" de Kori |
| Agente de terminal con streaming y aprobación | ✔ agente.py | Codex/Gemini/Goose/Cline | Paridad de concepto; falta ejecución con aislamiento |
| Actualizador propio con verificación | ✔ GitHub Releases + SHA-256 | Pocos lo tienen integrado | **Ventaja de Kori** |
| Revert de cambios | respaldo + reversión limitada del taller | Aider (auto-commit + /undo), Kori flujo | Aider es el modelo a estudiar |
| Automatización declarada | ✘ | Goose (recetas YAML), AnythingLLM (Agent Flows) | Brecha futura, no urgente |
| Español nativo y datos en el PC | ✔ | Nadie (todos en inglés) | **Ventaja de Kori** |

## Qué aprender de cada uno (mapeado a módulos de Kori)

### 1. Codex CLI y Open Interpreter — el sandbox del sistema operativo
Ambos imponen límites **fuera del proceso del agente**: Codex con
Seatbelt/bubblewrap+seccomp según el modo (`read-only`,
`workspace-write`, `danger-full-access`); Open Interpreter reescribió su núcleo
en Rust (fork de Codex) precisamente para tener sandbox nativo en un binario
único. **Para Kori**: `politica_permisos` decide *si* una acción se permite y
`seguridad.atomico` protege archivos, pero los comandos aprobados corren con
los permisos del usuario, sin aislamiento. El refactor de mayor valor a futuro
es un executor que lance los comandos con límites de sistema de archivos y red
en Windows (Job Objects/AppContainer) — diseñar primero, probar después, y sin
confundir sandbox con permiso (son controles distintos, como ya advierte la
comparación previa).

### 2. Goose — gradiente de riesgo y extensión por estándar
Tres ideas importables: (a) **modos por sesión** (`chat` → `approve` →
`smart_approve` → `auto`) en lugar de solo perfiles globales — mapea bien sobre
`permisos` de Kori añadiendo el modo intermedio por riesgo; (b) **todas las
extensiones son servidores MCP** (70+), lo que evita escribir adaptadores uno a
uno como hace `catalogo_herramientas`; (c) **recetas YAML** portables para
flujos repetibles — el equivalente natural del taller de informes. Su "adversary
mode" (un revisor independiente que vigila las tool-calls) es una idea de
defensa en profundidad compatible con la bitácora.

### 3. Cline — Plan/Act como contrato de la interfaz
La separación **Plan (explora y propone) / Act (ejecuta con aprobación por
paso)** es el patrón de UX de aprobación más claro del mercado; encaja con el
"flujo seguro (plan→implementar→probar)" que Kori ya tiene en el chat y hace
falta llevar al Agente CLI. Lección también de mercado: Cline (70k ⭐) fue
comprado por Replit y su nube se apaga; el valor quedó en el producto **local
BYOK** — exactamente el terreno de Kori.

### 4. Aider — git como mecanismo de revert
Cada edición se commitea con mensaje generado por un modelo débil, marcada
como autoría del agente, con `/undo` y `/diff` — el historial del chat queda
vinculado al historial de git. Para `taller.py`/`agente.py` de Kori: cuando el
proyecto activo es un repo, commitear antes de editar (como hace Aider con
archivos "dirty") daría reversión exacta sin nuevo estado propio.

### 5. AnythingLLM — espacios con aislamiento de conocimiento
Su unidad central (workspace con documentos, modelo y vectores **aislados**,
modo "solo-query") valida el diseño de `espacio.py` de Kori y sugiere el
siguiente nivel: que cada espacio pueda tener su propia base de documentos con
búsqueda acotada. Sus "skills" en JavaScript ejecutan código arbitrario
(su propia documentación advierte: solo ejecutar skills de confianza) — Kori
debería mantener su patrón de herramientas declaradas y auditadas en su lugar.

### 6. Open WebUI — lo que **no** copiar
Su licencia desde v0.6.6 añade una cláusula de marca (no es OSI-approved) y su
enterprise exige licencia comercial; además multiplica configuración (RBAC,
SSO, 13 vector DBs) que contradice el objetivo de Kori de ser instalable y
simple. Lo único portable: su catálogo de funciones/pipes como referencia de
organización, y su advertencia de que los servidores de herramientas corren
con los privilegios de la instancia (tratar cada conexión como decisión de
seguridad).

### 7. Gemini CLI — la lección de dependencia
Apache-2.0 y excelente arquitectura MCP (capas de descubrimiento y ejecución),
pero la capa gratuita se movió a otro producto en junio de 2026: un agente tan
acoplado a un proveedor puede quedarse sin cerebro de un día para otro. Kori
ya mitigó esto con tres cerebros y el modo Sin internet — mantener esa
independencia como criterio de diseño.

## Conclusiones para el roadmap de refactorización

1. **Sandbox del SO (prioridad alta, diseño primero)**: es la única capacidad
   donde Kori está por detrás de *todos* los agentes serios. Sustituible por
   nada de su stack actual; habilitaría el perfil más estricto con comandos
   de solo lectura garantizados.
2. **Cliente MCP (prioridad alta)**: convertir `kori_mcp.py` (hoy servidor de
   consulta) en cliente también, para incorporar herramientas externas por el
   estándar y reemplazar el costo de escribir conectores uno a uno.
3. **Modo intermedio por riesgo (prioridad media)**: `smart_approve` de Goose
   sobre `politica_permisos` — aprobar automáticamente lecturas y clasificar
   escrituras por riesgo ya calculado (`riesgos_comandos`).
4. **Git como revert en el taller (prioridad media)**: patrón Aider para el
   Agente CLI cuando hay repo activo.
5. **Plan/Act en la CLI (prioridad media)**: contraste explícito en el
   REPL de `agente.py` antes del flujo seguro completo.
6. **No perseguir**: multiusuario, SSO, automatización programada, marketplace
   de skills ejecutables, branding-based licensing. Cada caso de 2026 (Roo
   Code archivado, Cline absorbido, Open Interpreter reescrito dos veces) dice
   lo mismo: la ventaja sostenible de Kori es **local, en español, auditable y
   sin dependencias** — y eso es también su moat frente a esta lista.

*Informe no comprometido al repositorio a propósito: el PR #18 (CI) está en
vuelo y este documento es material de estudio, no código. Di la palabra y lo
convierto en commit/PR aparte.*
