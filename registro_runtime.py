"""Runtime de herramientas: validación de argumentos, decisión de confirmación,
ejecución con telemetría y auditoría en la bitácora.

Módulo de lógica pura (no importa a kori): lo vivo llega por inyección.
- ejecutar_herramienta recibe el registro (nombre → (función, meta con esquema)),
  los contadores de salud y las guardas con estado de kori (flujo seguro y
  permisos del perfil); el wrapper en kori las resuelve en tiempo de llamada.
- necesita_confirmacion delega en politica_permisos con la tabla de
  confirmables que kori construye del catálogo.
- auditar escribe la bitácora verificable y convierte el fallo de disco en
  ErrorHerramienta: sin bitácora no hay acción.
"""

import bitacora
from errores import ErrorHerramienta
from politica_permisos import requiere_confirmacion

_TIPOS = {"string": str, "object": dict, "array": list, "boolean": bool, "integer": int, "number": (int, float)}


def validar_argumentos(valor, esquema, ruta="argumentos"):
    """Validador minimalista de esquema JSON para los argumentos de herramientas."""
    tipo = esquema.get("type")
    if tipo in _TIPOS and (not isinstance(valor, _TIPOS[tipo]) or tipo in {"integer", "number"} and isinstance(valor, bool)):
        raise ErrorHerramienta(f"{ruta}: tipo esperado {tipo}.")
    if isinstance(valor, str):
        if len(valor) < int(esquema.get("minLength", 0)):
            raise ErrorHerramienta(f"{ruta}: texto demasiado corto.")
        if len(valor) > int(esquema.get("maxLength", 2_000_000)):
            raise ErrorHerramienta(f"{ruta}: texto supera el máximo de caracteres permitido.")
    if "enum" in esquema and valor not in esquema["enum"]:
        raise ErrorHerramienta(f"{ruta}: valor no permitido.")
    if isinstance(valor, dict):
        for requerido in esquema.get("required", []):
            if requerido not in valor:
                raise ErrorHerramienta(f"{ruta}: falta {requerido}.")
        for k, v in valor.items():
            sub = esquema.get("properties", {}).get(k, esquema.get("additionalProperties", {}))
            if isinstance(sub, dict):
                validar_argumentos(v, sub, f"{ruta}.{k}")
    elif isinstance(valor, list):
        if len(valor) > 1000:
            raise ErrorHerramienta(f"{ruta}: demasiados elementos.")
        for i, v in enumerate(valor):
            validar_argumentos(v, esquema.get("items", {}), f"{ruta}[{i}]")


def necesita_confirmacion(nombre, args, requieren):
    return requiere_confirmacion(nombre, args, requieren)


def auditar(ruta, accion, detalles=None):
    """Registra un evento verificable. Los textos sensibles se reducen a longitud y hash."""
    try:
        return bitacora.registrar(ruta, accion, detalles or {})
    except OSError as e:
        raise ErrorHerramienta(f"La bitácora local no está disponible o no es válida; acción bloqueada: {e}") from e


def ejecutar_herramienta(registro, salud, nombre, args, *, validar_flujo, validar_permisos):
    """Ejecuta una herramienta del registro con sus guardas; nunca bota al servidor.

    registro: dict nombre -> (función, meta) donde meta trae el esquema de
    argumentos; salud: dict con los contadores "herramientas" y
    "errores_herramientas"; validar_flujo y validar_permisos son las guardas
    con estado de kori (flujo seguro por fase y perfil de permisos).
    """
    if nombre not in registro:
        return False, f"La herramienta '{nombre}' no existe. Disponibles: {', '.join(registro)}"
    if not isinstance(args, dict):
        return False, "Los argumentos deben ser un objeto JSON."
    try:
        salud["herramientas"] += 1
        validar_argumentos(args, registro[nombre][1]["esquema"])
        validar_flujo(nombre, args)
        validar_permisos(nombre, args)
        return True, registro[nombre][0](args)
    except ErrorHerramienta as e:
        salud["errores_herramientas"] += 1
        return False, f"Error: {e}"
    except Exception as e:  # una herramienta nunca debe botar el servidor
        salud["errores_herramientas"] += 1
        return False, f"Error inesperado en {nombre} ({type(e).__name__}). No se muestran detalles que podrían contener datos sensibles."
