# -*- coding: utf-8 -*-
"""Ejecutor sandboxeado de comandos: contención de proceso y recursos, stdlib puro.

M5 paso 1 (ver M5_SANDBOX_DISENO.md). El nivel lo declara la llamada:

- "recursos": el árbol vive en una jaula de recursos (Job Object en Windows
  vía ctypes; setsid + setrlimit en POSIX) y muere entero al timeout o al
  cerrar. Sin garantía sobre escritura.
- "solo_lectura": además la escritura al sistema de archivos queda bloqueada
  por el kernel (Landlock, Linux >= 5.13). En Windows no existe con stdlib:
  se niega (estricto) o se degrada con aviso.
- "workspace": como solo_lectura pero con escritura permitida SOLO en la
  carpeta indicada en `escritura` (Landlock; la ruta específica gana).
- "sin_aislamiento": como hoy, explícito.

Nunca dispara excepciones de ejecución: devuelve una estructura con el nivel
REAL aplicado, las garantías y los avisos; quien llama decide si le sirve.
Sin shell dentro del ejecutor: recibe la lista de argumentos tal cual.
"""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import time

ES_WINDOWS = sys.platform == "win32"
_ES_LINUX = sys.platform.startswith("linux")
_LIMITE_SALIDA = 20_000

# Derechos de Landlock (abi v1 .. v4)
L_EJECUTAR = 0x1
L_ESCRIBIR_FICHERO = 0x2
L_LEER_FICHERO = 0x4
L_LEER_CARPETA = 0x8
_L_QUITAR_CARPETA = 0x10
_L_QUITAR_FICHERO = 0x20
_L_CREAR = 0x40 | 0x80 | 0x100 | 0x200 | 0x400 | 0x800 | 0x1000
_L_REFER = 0x2000       # abi v2
_L_TRUNCAR = 0x4000     # abi v3
_L_IOCTL = 0x8000       # abi v4
L_LECTURA = L_EJECUTAR | L_LEER_FICHERO | L_LEER_CARPETA
L_ESCRITURA = (L_ESCRIBIR_FICHERO | _L_QUITAR_CARPETA | _L_QUITAR_FICHERO | _L_CREAR)

_LANDLOCK_REAL = None  # se comprueba una sola vez por proceso


def landlock_aplica_de_verdad():
    """Decisión cacheada: True solo si este kernel APLICA la restricción (no la finge)."""
    global _LANDLOCK_REAL
    if _LANDLOCK_REAL is None:
        _LANDLOCK_REAL = kernel_aplica_landlock()
    return _LANDLOCK_REAL


_NIVELES = ("recursos", "solo_lectura", "workspace", "sin_aislamiento")


def _libc():
    if ES_WINDOWS or not _ES_LINUX:
        return None
    import ctypes
    try:
        return ctypes.CDLL(None, use_errno=True)
    except OSError:
        return None


def _landlock_abi():
    """Versión del ABI de Landlock del kernel; 0 si no está disponible."""
    lib = _libc()
    if lib is None:
        return 0
    import ctypes
    try:
        n = lib.syscall(ctypes.c_long(444), None, ctypes.c_size_t(0),
                        ctypes.c_uint(1))  # create_ruleset + VERSION
    except Exception:
        return 0
    return int(n) if n and int(n) >= 1 else 0


def _mascara_landlock(abi):
    mascara = L_LECTURA | L_ESCRITURA
    if abi >= 2:
        mascara |= _L_REFER
    if abi >= 3:
        mascara |= _L_TRUNCAR
    if abi >= 4:
        mascara |= _L_IOCTL
    return mascara


def _verificar_landlock_post(nivel, escritura):
    """Tras restrict_self: intenta escribir en una ruta PROHIBIDA. Si se puede,
    el kernel está fingiendo (contenedores, gVisor) y la garantía no existe:
    se lanza RuntimeError para que el ejecutor degrade o niegue con honestidad."""
    import tempfile
    from pathlib import Path
    if nivel == "solo_lectura":
        prohibida = Path(tempfile.gettempdir())
    else:
        prohibida = Path(escritura).resolve().parent
    sonda = prohibida / f".kori-sonda-{os.getpid()}"
    try:
        fd = os.open(str(sonda), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
    except OSError:
        return  # bloqueado: la restricción es real
    # se pudo crear: la garantía no existe
    try:
        os.unlink(str(sonda))
    except OSError:
        pass
    raise RuntimeError("el kernel aceptó Landlock pero NO lo aplica en este entorno "
                       "(contenedor o hipervisor): la garantía de escritura no existe aquí")


def _preexec_posix(nivel, escritura, memoria_mb, cpu_s, timeout):
    """Hook pre-exec: sesión propia, límites y Landlock. Syscalls idempotentes."""
    import ctypes
    import resource
    os.setsid()
    try:
        _libc().prctl(38, 1, 0, 0, 0)  # PR_SET_NO_NEW_PRIVS
    except Exception:
        pass
    techo = memoria_mb * 1024 * 1024
    for recurso, limite in ((resource.RLIMIT_AS, techo), (resource.RLIMIT_FSIZE, 256 << 20)):
        try:
            resource.setrlimit(recurso, (limite, limite))
        except (OSError, ValueError):
            pass
    try:
        cpu = int(cpu_s if cpu_s else max(10, timeout * 0.9))
        resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu + 1))
    except (OSError, ValueError):
        pass
    if nivel not in ("solo_lectura", "workspace"):
        return
    lib = _libc()
    if lib is None:
        raise RuntimeError("Landlock no disponible en esta plataforma.")
    abi = _landlock_abi()
    if abi < 1:
        raise RuntimeError("Landlock no está disponible en este kernel (necesita Linux 5.13+).")
    reglas = [("/", L_LECTURA)]
    if nivel == "workspace":
        reglas.append((str(escritura), L_LECTURA | L_ESCRITURA))

    class AtributoReglas(ctypes.Structure):
        _fields_ = [("derechos", ctypes.c_uint64)]

    class ReglaRuta(ctypes.Structure):
        _pack_ = 1  # landlock_path_beneath_attr va empacado sin relleno: 12 bytes
        _fields_ = [("derechos", ctypes.c_uint64), ("carpeta_fd", ctypes.c_int32)]

    atributo = AtributoReglas(_mascara_landlock(abi))
    fd = lib.syscall(ctypes.c_long(444), ctypes.byref(atributo),
                     ctypes.c_size_t(ctypes.sizeof(atributo)), ctypes.c_uint(0))
    if fd < 0:
        raise RuntimeError("No se pudo crear el conjunto de reglas de Landlock.")
    try:
        for carpeta, derechos in reglas:
            pfd = os.open(carpeta, os.O_PATH | os.O_CLOEXEC)
            try:
                regla = ReglaRuta(derechos, pfd)
                # add_rule NO lleva tamaño: (ruleset_fd, tipo, regla, flags=0)
                if lib.syscall(ctypes.c_long(445), ctypes.c_int(fd), ctypes.c_int(1),
                               ctypes.byref(regla), ctypes.c_uint(0)) < 0:
                    raise RuntimeError(f"No se pudo aplicar la regla de Landlock para {carpeta}.")
            finally:
                os.close(pfd)
        if lib.syscall(ctypes.c_long(446), ctypes.c_int(fd), ctypes.c_uint(0)) < 0:
            raise RuntimeError("No se pudo activar Landlock (restrict_self).")
        _verificar_landlock_post(nivel, escritura)
    finally:
        os.close(fd)


# ------------------------------------------------------------------ Windows
def _crear_en_windows(args, cwd, memoria_mb, cpu_s, timeout):
    """CreateProcessW con jaula de Job Object. Devuelve (proceso, avisos)."""
    import ctypes
    import ctypes.wintypes as wt
    import msvcrt

    class SA_ESTRUCTURA(ctypes.Structure):
        _fields_ = [("nLength", wt.DWORD), ("lpSecurityDescriptor", wt.LPVOID),
                    ("bInheritHandle", wt.BOOL)]
    class INFO_ARRANQUE(ctypes.Structure):
        _fields_ = [("cb", wt.DWORD), ("lpReservado", wt.LPWSTR), ("lpEscritorio", wt.LPWSTR),
                    ("lpTitulo", wt.LPWSTR), ("x", wt.DWORD), ("y", wt.DWORD),
                    ("ancho", wt.DWORD), ("alto", wt.DWORD), ("chars_x", wt.DWORD),
                    ("chars_y", wt.DWORD), ("atributos", wt.DWORD), ("banderas", wt.DWORD),
                    ("mostrar", wt.WORD), ("reservado2", wt.WORD),
                    ("reservado_ptr", ctypes.c_void_p), ("entrada_std", wt.HANDLE),
                    ("salida_std", wt.HANDLE), ("error_std", wt.HANDLE)]
    class INFO_PROCESO(ctypes.Structure):
        _fields_ = [("hProceso", wt.HANDLE), ("hHilo", wt.HANDLE),
                    ("pid", wt.DWORD), ("tid", wt.DWORD)]

    kernel32 = ctypes.windll.kernel32
    kernel32.CreateJobObjectW.restype = wt.HANDLE
    kernel32.CreateFileW.restype = wt.HANDLE
    avisos = []
    sa = SA_ESTRUCTURA()
    sa.nLength = ctypes.sizeof(sa)
    sa.bInheritHandle = True
    si = INFO_ARRANQUE()
    si.cb = ctypes.sizeof(si)
    pi = INFO_PROCESO()

    def tuberia():
        lectura, escritura = wt.HANDLE(), wt.HANDLE()
        if not kernel32.CreatePipe(ctypes.byref(lectura), ctypes.byref(escritura),
                                   ctypes.byref(sa), 0):
            raise OSError("CreatePipe falló.")
        kernel32.SetHandleInformation(lectura, 1, 0)  # el extremo de lectura no se hereda
        return lectura.value, escritura.value  # .value: int siempre (evita int(HANDLE))

    lectura_out, escritura_out = tuberia()
    lectura_err, escritura_err = tuberia()
    nulo = kernel32.CreateFileW("NUL", 0x80000000, 3, ctypes.byref(sa), 3, 0, None)
    if not nulo:
        raise OSError("No se pudo abrir NUL para la entrada estándar.")
    si.banderas |= 0x100  # STARTF_USESTDHANDLES: el hijo USA nuestras tuberías
    si.entrada_std = wt.HANDLE(nulo)
    si.salida_std = wt.HANDLE(escritura_out)
    si.error_std = wt.HANDLE(escritura_err)

    job = kernel32.CreateJobObjectW(None, None)
    if job:
        # JOBOBJECT_EXTENDED_LIMIT_INFORMATION: memoria, CPU total, nº procesos, kill-on-close.
        class LimitesBasicos(ctypes.Structure):
            _fields_ = [("tengo_proceso", ctypes.c_longlong), ("tengo_trabajo", ctypes.c_longlong),
                        ("banderas", wt.DWORD), ("min_ws", ctypes.c_size_t), ("max_ws", ctypes.c_size_t),
                        ("procesos_activos", wt.DWORD), ("afinidad", ctypes.c_size_t),
                        ("prioridad", wt.DWORD), ("planificacion", wt.DWORD)]
        class ContadoresIO(ctypes.Structure):
            _fields_ = [("n", ctypes.c_ulonglong * 6)]
        class LimitesExtendidos(ctypes.Structure):
            _fields_ = [("basicos", LimitesBasicos), ("io", ContadoresIO),
                        ("memoria_proceso", ctypes.c_size_t), ("memoria_trabajo", ctypes.c_size_t),
                        ("pico_proceso", ctypes.c_size_t), ("pico_trabajo", ctypes.c_size_t)]

        memoria = memoria_mb * 1024 * 1024
        limites = LimitesExtendidos()
        limites.basicos.banderas = (0x2000 | 0x100 | 0x200 | 0x8 | 0x4)  # KILL_ON_CLOSE | PROC_MEM | JOB_MEM | ACTIVE_PROCESS | JOB_TIME
        limites.basicos.tengo_trabajo = int((cpu_s if cpu_s else max(10, timeout * 0.9)) * 10_000_000)
        limites.basicos.procesos_activos = 64
        limites.memoria_proceso = memoria
        limites.memoria_trabajo = memoria
        if not kernel32.SetInformationJobObject(job, 9, ctypes.byref(limites),
                                                ctypes.sizeof(limites)):
            avisos.append("No se pudieron fijar los límites del Job Object; se mantiene la contención del árbol.")
        ui = wt.DWORD(0xFE)  # sin portapapeles, apagado, escritorio, pantalla, parámetros, átomos
        if not kernel32.SetInformationJobObject(job, 4, ctypes.byref(ui), ctypes.sizeof(ui)):
            avisos.append("No se pudieron aplicar las restricciones de UI del Job Object.")
    else:
        avisos.append("No se pudo crear el Job Object: sin aislamiento de recursos.")

    comando = subprocess.list2cmdline(args)
    banderas = 0x08000000 | 0x4  # CREATE_NO_WINDOW | CREATE_SUSPENDED
    ok = kernel32.CreateProcessW(None, ctypes.create_unicode_buffer(comando), None,
                                 ctypes.byref(sa), True, wt.DWORD(banderas), None,
                                 str(cwd) if cwd else None, ctypes.byref(si), ctypes.byref(pi))
    if not ok:
        if job:
            kernel32.CloseHandle(job)
        for h in (lectura_out, lectura_err, escritura_out, escritura_err, nulo):
            kernel32.CloseHandle(wt.HANDLE(h))
        raise OSError(f"CreateProcessW falló (error {kernel32.GetLastError()}).")

    if job and not kernel32.AssignProcessToJobObject(job, pi.hProceso):
        avisos.append("No se pudo asignar el proceso al Job Object: sin aislamiento de recursos.")
        kernel32.CloseHandle(job)
        job = None
    kernel32.ResumeThread(pi.hHilo)
    kernel32.CloseHandle(pi.hHilo)
    for h in (escritura_out, escritura_err, nulo):
        kernel32.CloseHandle(wt.HANDLE(h))

    fd_out = msvcrt.open_osfhandle(lectura_out, os.O_RDONLY)
    fd_err = msvcrt.open_osfhandle(lectura_err, os.O_RDONLY)
    # los campos c_void_p de una estructura ya se leen como int (no instancia)
    return ({"handle": pi.hProceso, "pid": pi.pid, "job": job,
             "fd_out": fd_out, "fd_err": fd_err}, avisos)


def _esperar_en_windows(proceso, timeout):
    import ctypes
    import ctypes.wintypes as wt
    kernel32 = ctypes.windll.kernel32
    detuvo = False
    if kernel32.WaitForSingleObject(wt.HANDLE(proceso["handle"]), int(timeout * 1000)) != 0:
        if proceso["job"]:
            kernel32.TerminateJobObject(wt.HANDLE(proceso["job"]), 124)
        else:
            kernel32.TerminateProcess(wt.HANDLE(proceso["handle"]), 124)
        detuvo = True
        kernel32.WaitForSingleObject(wt.HANDLE(proceso["handle"]), 5000)
    codigo = wt.DWORD(259)
    kernel32.GetExitCodeProcess(wt.HANDLE(proceso["handle"]), ctypes.byref(codigo))
    return (124 if codigo.value == 259 else codigo.value), detuvo


def _cerrar_windows(proceso):
    import ctypes
    import ctypes.wintypes as wt
    kernel32 = ctypes.windll.kernel32
    if proceso["job"]:
        kernel32.CloseHandle(wt.HANDLE(proceso["job"]))  # KILL_ON_JOB_CLOSE: muere todo
    kernel32.CloseHandle(wt.HANDLE(proceso["handle"]))


def _drenar(fd, recipiente):
    try:
        while True:
            trozo = os.read(fd, 65536)
            if not trozo:
                break
            recipiente.append(trozo)
    except OSError:
        pass
    finally:
        try:
            os.close(fd)
        except OSError:
            pass


def _cerrar_windows(proceso):
    import ctypes
    import ctypes.wintypes as wt
    kernel32 = ctypes.windll.kernel32
    if proceso["job"]:
        kernel32.CloseHandle(wt.HANDLE(proceso["job"]))  # KILL_ON_JOB_CLOSE: muere todo
    kernel32.CloseHandle(wt.HANDLE(proceso["handle"]))


# ------------------------------------------------------------------- común
def _vivo(pid):
    if ES_WINDOWS:
        import ctypes
        import ctypes.wintypes as wt
        kernel32 = ctypes.windll.kernel32
        h = kernel32.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
        if not h:
            return False
        resultado = kernel32.WaitForSingleObject(wt.HANDLE(h), 300)
        kernel32.CloseHandle(wt.HANDLE(h))
        return resultado == 0x102  # WAIT_TIMEOUT: sigue vivo
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def _garantias(nivel, escritura):
    if nivel == "sin_aislamiento":
        return ["sin aislamiento: nivel declarado y solicitado explícitamente"]
    if ES_WINDOWS:
        lista = ["árbol de procesos contenido: todo muere al timeout, al apagar Kori o al cerrar la jaula",
                 "techo de memoria por proceso y para el trabajo completo",
                 "techo de tiempo de CPU para el trabajo completo",
                 "máximo de 64 procesos en la jaula",
                 "sin portapapeles ni apagado ni cambios de escritorio desde la jaula (UI restringida)"]
        if nivel != "recursos":
            lista = lista[:-1] + ["(la garantía de solo lectura NO está disponible en Windows: se declara sin ella)"]
        return lista
    lista = ["proceso en sesión propia: el timeout mata TODO el árbol",
             "techo de memoria virtual por proceso",
             "techo de tiempo de CPU (SIGXCPU antes del timeout de pared)",
             "techo de tamaño por fichero escrito"]
    if nivel in ("solo_lectura", "workspace"):
        lista.append("escritura al sistema de archivos bloqueada por el kernel (Landlock):"
                     + (f" solo se puede escribir dentro de {escritura}" if nivel == "workspace"
                        else " ninguna ruta es escribible"))
    return lista


def nivel_maximo():
    """Nivel más fuerte garantizable en esta plataforma (honesto, sin humo)."""
    if ES_WINDOWS:
        return "recursos"
    if _ES_LINUX and _landlock_abi() >= 1:
        return "solo_lectura"
    return "recursos"


def kernel_aplica_landlock():
    """True si este kernel aplica Landlock de verdad (probado escribiendo y fallando)."""
    if ES_WINDOWS or not _ES_LINUX:
        return False
    try:
        subprocess.Popen(
            ["/bin/sh", "-c", "true"], stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, preexec_fn=lambda: _preexec_posix(
                "solo_lectura", None, 512, None, 10)).wait(timeout=10)
        return True
    except (RuntimeError, OSError, subprocess.SubprocessError):
        return False


def estado():
    return {"plataforma": sys.platform, "landlock_abi": (_landlock_abi() if _ES_LINUX else 0),
            "landlock_aplica": (landlock_aplica_de_verdad() if _ES_LINUX else False),
            "nivel_maximo": nivel_maximo(),
            "nota": "Landlock bloquea escritura por kernel (Linux 5.13+); en Windows el Job Object "
                    "contiene recursos y árbol pero no garantiza solo lectura."}


def ejecutar(args, cwd=None, timeout=120, nivel="recursos", escritura=None,
             memoria_mb=1536, cpu_s=None, estricto=True):
    """Ejecuta args bajo el nivel pedido y devuelve el resultado real aplicado."""
    if nivel not in _NIVELES:
        raise ValueError(f"nivel debe ser uno de: {', '.join(_NIVELES)}.")
    if nivel in ("solo_lectura", "workspace") and nivel == "workspace" and not escritura:
        raise ValueError("el nivel workspace necesita la carpeta de escritura.")
    resultado = {"codigo": None, "salida": "", "error": "", "fallo": "",
                 "nivel_solicitado": nivel, "nivel_aplicado": nivel,
                 "garantias": [], "avisos": [], "detuvo_arbol": False}
    avisos = resultado["avisos"]

    if nivel in ("solo_lectura", "workspace"):
        if ES_WINDOWS or not _ES_LINUX or _landlock_abi() < 1 or not landlock_aplica_de_verdad():
            falta = ("solo lectura garantizada por kernel no está disponible en " +
                     ("Windows (el Job Object no filtra el sistema de archivos)." if ES_WINDOWS
                      else "este entorno (el kernel acepta Landlock pero no lo aplica, o es anterior a 5.13)."))
            if estricto:
                resultado["fallo"] = ("No se ejecutó: se pidió " + nivel + " pero " + falta
                                      + " Puedes repetir con nivel 'recursos'.")
                resultado["nivel_aplicado"] = "sin_aislamiento"
                return resultado
            avisos.append(falta + " Se ejecuta con nivel 'recursos'.")
            resultado["nivel_aplicado"] = "recursos"
    nivel_real = resultado["nivel_aplicado"]

    preexec = None
    if not ES_WINDOWS:
        if _ES_LINUX:
            preexec = (lambda: _preexec_posix(nivel_real, escritura, memoria_mb, cpu_s, timeout)) \
                if nivel_real != "sin_aislamiento" else (lambda: os.setsid())
        else:
            preexec = lambda: os.setsid()  # noqa: E731 - macOS: solo sesión propia
        kwargs_pre = {"preexec_fn": preexec} if preexec else {}
    else:
        kwargs_pre = {}

    inicio = time.time()
    try:
        if ES_WINDOWS:
            proceso, avisos_w = _crear_en_windows(args, cwd, memoria_mb, cpu_s, timeout)
            avisos.extend(avisos_w)
            bolsas_out, bolsas_err = [], []
            hilos = [threading.Thread(target=_drenar, args=(proceso["fd_out"], bolsas_out), daemon=True),
                     threading.Thread(target=_drenar, args=(proceso["fd_err"], bolsas_err), daemon=True)]
            for h in hilos:
                h.start()
            try:
                codigo, detuvo = _esperar_en_windows(proceso, timeout)
            finally:
                for h in hilos:
                    h.join(3)
                resultado["detuvo_arbol"] = detuvo
                _cerrar_windows(proceso)
            resultado["codigo"] = codigo
            resultado["salida"] = b"".join(bolsas_out).decode("utf-8", errors="replace")
            resultado["error"] = b"".join(bolsas_err).decode("utf-8", errors="replace")
        else:
            popen = subprocess.Popen(args, cwd=str(cwd) if cwd else None,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     stdin=subprocess.DEVNULL, **kwargs_pre)
            try:
                salida, error = popen.communicate(timeout=timeout)
                resultado["codigo"] = popen.returncode
            except subprocess.TimeoutExpired:
                resultado["detuvo_arbol"] = True
                if _ES_LINUX:
                    os.killpg(popen.pid, 9)
                else:
                    popen.kill()
                salida, error = popen.communicate(timeout=10)
                resultado["codigo"] = popen.returncode
            resultado["salida"] = (salida or b"").decode("utf-8", errors="replace")
            resultado["error"] = (error or b"").decode("utf-8", errors="replace")
    except subprocess.SubprocessError as e:
        resultado["fallo"] = ("No se ejecutó: el sandbox no se pudo aplicar en este kernel "
                              f"({type(e).__name__}).")
        resultado["nivel_aplicado"] = "sin_aislamiento"
        return resultado
    except RuntimeError as e:
        resultado["fallo"] = f"No se ejecutó: {e}"
        resultado["nivel_aplicado"] = "sin_aislamiento"
        return resultado
    except OSError as e:
        resultado["fallo"] = f"No se pudo ejecutar: {e}"
        resultado["nivel_aplicado"] = "sin_aislamiento"
        return resultado

    resultado["garantias"] = _garantias(nivel_real, escritura)
    if nivel_real != "sin_aislamiento" and ES_WINDOWS:
        avisos.append("La red no está filtrada por la jaula: usa el modo Sin internet para bloquearla.")
    if nivel_real == "recursos" and _ES_LINUX and _landlock_abi() < 1:
        avisos.append("Landlock no disponible (kernel < 5.13): sin bloqueo de escritura.")
    resultado["segundos"] = round(time.time() - inicio, 2)
    resultado["salida"] = resultado["salida"][-_LIMITE_SALIDA:]
    resultado["error"] = resultado["error"][-_LIMITE_SALIDA:]
    return resultado


def _proceso_hijo_espera():
    return ("import subprocess, sys, time; p = subprocess.Popen([sys.executable, '-c', "
            "'import time; time.sleep(300)']); print(p.pid, flush=True); p.wait()")
