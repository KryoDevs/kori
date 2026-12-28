# M5 · Sandbox del sistema operativo para comandos

**Brecha #1 del plan (2026-12).** Los comandos aprobados corren hoy con los
permisos del usuario: `subprocess.run` con timeout de 120 s y nada más — el
propio mensaje de timeout admite que «sus procesos hijos podrían seguir
ejecutándose». El contenedor (M8) ya da el nivel L0 de aislamiento para quien
corre Docker; este documento define el aislamiento por acción para la
instalación nativa (Windows primero).

## Objetivos y no-objetivos

**Contiene (fase 1 de este documento, paso 1 = PoC):**
1. **Árbol de procesos**: al timeout, al apagar Kori o al cerrar la jaula
   mueren TODOS los descendientes, no solo el intérprete principal.
2. **Recursos**: techo de memoria, de tiempo de CPU y de número de procesos.
   Una bomba de fork o un bucle que infla memoria no pueden afectar al equipo
   más allá del techo declarado.
3. **Solo lectura garantizada por el kernel (Linux ≥ 5.13, Landlock)**: el
   comando no puede escribir en ninguna ruta, incluido `$HOME` y `/tmp`.

**No contiene (declarado, no oculto):**
- **Red**: ni el Job Object ni Landlock filtran la red. El control de red
  sigue siendo el modo Sin internet de Kori (bloquea las herramientas que
  abren red) y el firewall del equipo. Queda como fase futura.
- **Escritura en Windows (fase 1)**: el Job Object no filtra el sistema de
  archivos; un comando aprobado en Windows escribe con los permisos del
  usuario. La garantía de escritura solo existe vía Landlock (Linux). Para
  Windows, la fase 2 evaluará ACLs Deny sobre rutas críticas y un token
  restringido; hasta entonces el nivel aplicado se declara sin esa garantía.
- **Degradación del propio kernel o del sandbox**: nada protege contra
  vulnerabilidades del SO; esto no es una VM ni un contenedor.

## Niveles declarados (la herramienta declara qué exige; el ejecutor aplica)

| Nivel | Garantía | Windows | Linux | macOS |
| --- | --- | --- | --- | --- |
| `sin_aislamiento` | como hoy, explícito | ✓ | ✓ | ✓ |
| `recursos` (L1) | árbol contenido + límites de memoria/CPU/procesos (+ UI restringida en Windows) | ✓ ctypes Job Object | ✓ setsid + `setrlimit` | ✓ setsid + `setrlimit` |
| `solo_lectura` (L2) | L1 + escritura bloqueada por el kernel | ✗ no disponible | ✓ Landlock | ✗ no disponible |
| `workspace` (L3) | L2 + escritura SOLO en la carpeta del proyecto | ✗ no disponible | ✓ Landlock (regla de escritura) | ✗ no disponible |

Regla de honestidad (del plan): **si el nivel pedido no se puede garantizar
en la plataforma, no se finge**. Dos comportamientos, elegidos por llamada:
- `estricto=True` (defecto): **no se ejecuta**; error accionable.
- `estricto=False`: se ejecuta al máximo nivel alcanzable, con el nivel real
  y los avisos en la respuesta (y, en el paso 2, en la bitácora).

## Implementación (stdlib puro: `ctypes`, `resource`, `subprocess`)

### Windows — Job Object (`ejecutor.py`, ctypes)
- `CreateJobObjectW` + `SetInformationJobObject(ExtendedLimitInformation)`:
  `PROCESS_MEMORY` (techo por proceso), `JOB_MEMORY`, `JOB_TIME` (techo de CPU
  total del trabajo), `ACTIVE_PROCESS` (número de procesos) y
  `KILL_ON_JOB_CLOSE` (cierre de Kori = muerte del árbol).
- `CreateProcessW` con `CREATE_SUSPENDED | CREATE_NO_WINDOW` y **sin**
  `BREAKAWAY_OK`: se asigna al Job antes de reanudar, así ningún hijo escapa
  (los descendientes heredan el Job; el intento de escape muere).
- Restricciones de UI (`JobObjectBasicUIRestrictions`): sin portapapeles
  (leer/escribir), sin apagar el equipo, sin cambiar escritorio ni
  configuración de pantalla ni parámetros del sistema ni átomos globales.
- Timeout: espera con límite de pared; al vencer, `TerminateJobObject`.
- **Token restringido aplazado**: un token demasiado estricto rompe
  PowerShell (necesita grupos de sesión/interacción); se hará en una fase
  Windows con pruebas en VM real, no a ciegas.

### Linux — Landlock + rlimits (`ejecutor.py`, ctypes)
- Sonda `landlock_create_ruleset(VERSION)` → ABI del kernel (0 = sin
  Landlock → degradación honesta). Máscara de derechos según ABI (v1:
  ejecución/lectura/escritura/enlaces; v2: `REFER`; v3: `TRUNCATE`; v4:
  `IOCTL_DEV`).
- Regla raíz `/` con solo `EXECUTE|READ_FILE|READ_DIR`; en `workspace` se
  añade una segunda regla con derechos de escritura SOLO para la carpeta del
  proyecto (la más específica gana: se puede leer todo, escribir solo ahí).
- `PR_SET_NO_NEW_PRIVS` antes de `landlock_restrict_self` (obligatorio y útil
  por sí mismo: el proceso y sus hijos no ganan privilegios).
- `setrlimit`: `RLIMIT_AS` (memoria virtual), `RLIMIT_CPU` (SIGXCPU antes del
  timeout de pared), `RLIMIT_FSIZE` (techo por fichero). **Sin
  `RLIMIT_NPROC`**: en Linux cuenta procesos de TODO el UID y afectaría a
  programas del usuario fuera de Kori; el techo de procesos solo existe en
  Windows (`ACTIVE_PROCESS`).
- Sesión propia (`setsid`) + `killpg(SIGKILL)` al timeout: el árbol muere
  entero.

### Común
- `ejecutar(args, cwd, timeout, nivel, escritura, memoria_mb, cpu_s,
  estricto)` → estructura con `codigo`, `salida`/`error` (truncadas a
  20.000), `nivel_solicitado`, `nivel_aplicado`, `garantias` (frases reales,
  sin marketing), `avisos` y `detuvo_arbol`.
- Sin shell dentro del ejecutor: envuelve lo que Kori le pase (el wrapper de
  PowerShell/bash se arma en `kori.py`, paso 2). El sandbox cubre al wrapper
  y a todos sus descendientes.
- sandbox ≠ permiso: las aprobaciones y los perfiles no cambian. El paso 2
  mapea `riesgos_comandos` → nivel: lecturas puras → `solo_lectura`,
  escrituras del proyecto → `workspace`, el resto → `recursos` con ficha de
  confirmación como hoy.

## Fases

1. **Paso 1 (este PR): PoC** — `ejecutor.py` + `M5_SANDBOX_DISENO.md` +
   pruebas que corren en CI real: ubuntu-latest valida Landlock (bloqueo de
   escritura, workspace, degradación) y windows-latest valida el Job Object
   (muerte del árbol, techo de memoria, UI). No se integra aún en Kori.
2. **Paso 2 — integración (APLICADO en esta rama)** — `h_ejecutar_comando` y
   `_ps_fijo` corren por el ejecutor. Clasificación (`riesgos_comandos.
   nivel_sugerido`): lecturas puras → `solo_lectura`; mutaciones de Git con
   proyecto activo → `workspace`; todo lo demás (riesgos conocidos,
   redirecciones, subcomandos, sudo/tee, comandos desconocidos) →
   `recursos`; siempre `estricto=False` para que Windows degrade a
   `recursos` en lugar de bloquear, con la degradación declarada en la
   respuesta (`[se pidió X: no garantizable aquí]`) y avisos del sandbox.
   La respuesta añade la línea «Aislamiento: <nivel> (<garantía real>)»;
   el timeout ahora dice que la jaula detuvo TODO el árbol (sin huérfanos).
   Cada comando deja `sandbox_aplicado` en la bitácora (nivel pedido vs
   aplicado, árbol detenido, riesgos). `/api/capacidades` expone
   `ejecutor.estado()` y el panel «Permisos y herramientas» muestra la
   tarjeta honesta del nivel disponible en el equipo. El texto del perfil
   pasó de «no son un sandbox» a «aprobación y sandbox son controles
   distintos».
3. **Fase Windows avanzada** — token restringido y ACLs (con VM de pruebas);
   posible filtro de red en fase futura. **Documento de diseño listo**:
   `M5_FASE_WINDOWS_DISENO.md` (mecanismo A elegido, B y C descartados con
   razones, matriz de VM y criterios de aceptación).

## Riesgos conocidos

- `preexec_fn` con hilos: documentado como no seguro entre hilos; Kori tiene
  hilos. Mitigación paso 2: el ejecutor se usa desde el hilo de herramientas
  y el preexec solo hace syscalls idempotentes; si aparece un problema real,
  se migra a `start_new_session` + helper pre-exec con `forkserver`.
- Techo de memoria generoso por defecto (1,5 GB) para no romper herramientas
  legítimas; configurable por llamada.
- Landlock v1 no bloquea `O_TRUNC` (sin `TRUNCATE`); en kernels con ABI ≥ 3
  queda cubierto. Declarado en `garantias`/`avisos` según el kernel.
