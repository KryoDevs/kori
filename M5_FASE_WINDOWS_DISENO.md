# M5 · Fase Windows avanzada: token restringido (documento de diseño)

Diseño para el paso que `M5_SANDBOX_DISENO.md` aplazó con razones: en Windows
el Job Object contiene árbol y recursos pero el comando aprobado **escribe con
los permisos del usuario**. Este documento define cómo reducir esos permisos
sin romper PowerShell, y el plan de pruebas en VM que decide si se entrega o
se declara no disponible. **No se escribe código hasta pasar la matriz de la
VM** (regla del plan: no emular sandbox que dé falsa seguridad).

## Objetivo

Un comando aprobado por el usuario debe correr con un token que NO pueda
escribir fuera del proyecto activo, manteniendo el Job Object del paso 1
(tree+recursos+UI) tal cual. La combinación queda así:

| Capa | Mecanismo | Estado actual |
| --- | --- | --- |
| Árbol y recursos | Job Object (ctypes) | entregado (PR #25) |
| Privilegios y escritura | **token restringido** | este diseño |
| Solo lectura por kernel | Landlock | solo Linux |

## Mecanismos evaluados

### A. `CreateRestrictedToken` + proceso con token derivado (elegido para el PoC)

1. `OpenProcessToken(GetCurrentProcess(), TOKEN_DUPLICATE|TOKEN_ASSIGN_PRIMARY|TOKEN_QUERY)`.
2. `DuplicateTokenEx(…, SecurityIdentification → Primary)` del propio usuario
   (no hay logon nuevo: mismo usuario, misma sesión, sin credenciales).
3. `CreateRestrictedToken(duplicado, DISABLE_MAX_PRIVILEGE, 0, NULL, 1,
   [SID_RESTRICTED])`: quita TODOS los privilegios (incluidos
   `SeShutdownPrivilege`, `SeTakeOwnershipPrivilege`,
   `SeBackupPrivilege`/`SeRestorePrivilege`) y añade un SID de solo-denegado.
4. `CreateProcessAsUserW(token_restringido, …)` **o** `CreateProcessW` con
   `STARTUPINFOEXW` + `UpdateProcThreadAttribute(PROCESS_DEP… no —
   attribute `PROC_THREAD_ATTRIBUTE_TOKEN? no existe` → alternativa real:
   `CreateProcessAsUserW` es la vía stdlib-accesible vía ctypes.

**Efecto clave de los SIDs de restricción**: con un SID restringido, el acceso
requiere que TODAS las listas de comprobación (principal + restringida) lo
permitan. La técnica estándar de "restricted token con SID = usuarios
normales + sello" reduce el acceso a los recursos cuyo ACE concede al token
pleno algo que el restringido no puede demostrar. En la práctica: el comando
deja de escribir donde el ACE lo concede por membresía plena del usuario y
conserva lo concedido a *Everyone/Authenticated Users* — que incluye
`%TEMP%` y `C:\Users\Public`. **Conclusión honesta: el token restringido solo
reduce privilegios de forma fiable; el aislamiento de escritura por carpetas
requiere mecanismo adicional (deny ACLs o AppContainer).**

### B. Deny ACLs temporales sobre rutas críticas (descartado)

Aplicar ACEs de Deny (write) sobre `%APPDATA%`, registro HCU, etc. antes de
ejecutar y revertir después: **descartado con razones** — afecta a TODOS los
programas del usuario durante la ventana de ejecución (ruido y riesgo real),
tiene carreras si dos comandos corren a la vez, y una caída de Kori deja ACLs
aplicadas. La reversión con `OWNER_RIGHTS` es frágil. No se implementará.

### C. AppContainer (descartado a corto plazo)

El aislamiento de verdad en Windows (lo que usa Edge/Store): proceso en
AppContainer con capabilities y **ACLs de paquete** — el acceso a carpetas
queda en las que la política del contenedor permite. Es el objetivo final
correcto, pero requiere el SDK de Win32 más allá de ctypes (profiles de
integridad, `DeriveAppContainerSidFromAppContainerName`, ACLs `PACKAGE_*`,
LPAC), y PowerShell dentro de un AppContainer tiene caprichos documentados.
Se queda como fase futura con su propio documento y VM.

## Alcance realista del PoC (cuando haya VM)

1. **Token restringido con `DISABLE_MAX_PRIVILEGE` + 1 SID restringido**
   (`S-1-16-0`? no: SID de restricción estándar `NT AUTHORITY\RESTRICTED`,
   `S-1-5-32-…` no — usar `S-1-5-20-…`? — decisión exacta en el PoC con
   `whoami /groups` antes/después). Entrega verificable: `whoami /priv`
   del hijo muestra cero privilegios habilitados y `whoami /groups` muestra
   el sello de restricción.
2. **Combinación con el Job Object**: mismo `_crear_en_windows` pero
   `CreateProcessAsUserW` con el token; el hijo nace ya en el Job
   (`CREATE_SUSPENDED` + `AssignProcessToJobObject` idéntico al paso 1).
3. **Escritura**: se declara **no garantizada** igual que hoy (el token no la
   garantiza) PERO con los privilegios destructivos fuera: `format`,
   `takeown`, `bcdedit` fallan aunque el comando los pida. Es una reducción
   real y medible, no humo.
4. **Compatibilidad**: matriz en VM Windows real antes de cualquier merge:
   - `powershell -NoProfile -Command "echo ok"` (arranca y escribe stdout)
   - `git status` / `git commit` en repositorio de prueba
   - `python -c`, `pip install --target <carpeta>` dentro del workspace
   - `node -e`, `npm --version`
   - Carga de DLLs de usuario (perfil roaming/OneDrive redirigido)
   - Riesgo conocido: PowerShell puede necesitar privilegios de sesión
     (PerfCounters, WMI) en algunos cmdlets de diagnóstico; si el fallback
     es feo, se aplica el mismo contrato honesto: la herramienta de
     diagnóstico corre en `recursos` sin token y se declara.

## Criterios de aceptación del PoC

- Los comandos de la matriz pasan en la VM con el token restringido.
- `whoami /priv` del hijo: 0 privilegios habilitados.
- Un comando que intenta `takeown` / `shutdown` / escritura en `C:\Windows`
  falla por permiso (verificable en la VM).
- `tests/test_ejecutor.py::TestJobObjectWindows` sigue pasando íntegro.
- Si cualquier elemento de la matriz falla sin arreglo claro: el token queda
  **fuera de la entrega** y `ejecutor.estado()` lo declara
  (`"token_restringido": False`) — igual que la nota honesta actual.

## Estado

Documento de diseño listo. **Bloqueado por**: falta de VM Windows para la
matriz de pruebas (el CI de la organización no puede servir de sustituto:
no permite interacción ni snapshot). Siguiente paso cuando la haya: PoC del
mecanismo A en rama, matriz completa, y solo entonces integración detrás de
`nivel="recursos"` con `token=True/False` declarado en `garantias`.
