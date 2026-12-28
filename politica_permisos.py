"""Política común de herramientas. No sustituye las restricciones de rutas ni UAC.

M1: las herramientas con especificación (ESPEC en su módulo de dominio) declaran
aquí sus lecturas y su comportamiento en modo Sin internet; el resto mantiene
las reglas históricas. Añadir una herramienta con ESPEC no toca este archivo.
"""
from errores import ErrorHerramienta

import conectores
import espacio
import taller

PERFILES = frozenset({'lectura', 'documentos', 'desarrollo'})
ESPECS = {"espacio_trabajo": espacio.ESPEC, "spotify_control": conectores.ESPEC,
          "taller_informes": taller.ESPEC}

# Herramientas sin especificación que requieren red; las de ESPEC derivan de
# su campo sin_internet. El conjunto público queda igual que antes.
ACCIONES_SIN_INTERNET = frozenset({'probar_http', 'ejecutar_comando', 'abrir', 'probar_conexion', 'diagnosticar_red',
                                   'estado_git'}) | {n for n, e in ESPECS.items() if e.get("sin_internet")}


def http_mutante(args):
    metodo = str((args or {}).get('metodo') or 'GET').strip().upper()
    return metodo not in ('GET', 'HEAD', 'OPTIONS')


def requiere_confirmacion(nombre, args, confirmables):
    args = args or {}
    if nombre in ESPECS:
        return args.get('accion') not in ESPECS[nombre].get('lecturas') or frozenset()
    if nombre == 'probar_http' and (args.get('permitir_local') or http_mutante(args)):
        return True
    return nombre in confirmables


def validar(nombre, args, *, perfil, sin_internet, catalogo, confirmables, cambian_tareas):
    """Valida una herramienta conocida contra los perfiles; una configuración inválida falla cerrada."""
    if not isinstance(nombre, str) or nombre not in catalogo:
        raise ErrorHerramienta('La herramienta no está registrada en la política de permisos.')
    if not isinstance(perfil, str) or perfil not in PERFILES:
        raise ErrorHerramienta('El perfil de permisos configurado no es válido. Revísalo en ajustes.')
    if not isinstance(args, dict):
        raise ErrorHerramienta('Los argumentos de la herramienta deben ser un objeto.')
    mutacion = nombre in confirmables or nombre in cambian_tareas or nombre == 'guardar_nota'
    if nombre in ESPECS:
        mutacion = requiere_confirmacion(nombre, args, confirmables)
    if nombre.startswith('mcp_'):
        if perfil != 'desarrollo':
            raise ErrorHerramienta('Las herramientas MCP solo están disponibles en el perfil Desarrollo.')
        return
    if perfil == 'lectura' and nombre == 'probar_http' and (http_mutante(args) or args.get('permitir_local')):
        raise ErrorHerramienta('Solo lectura: petición HTTP mutante o privada bloqueada.')
    if perfil == 'lectura' and (mutacion or nombre in {'ejecutar_comando', 'abrir'}):
        raise ErrorHerramienta('El perfil de solo lectura bloquea esta acción.')
    if perfil == 'documentos' and nombre in {'ejecutar_comando', 'probar_http', 'abrir', 'estado_git'}:
        raise ErrorHerramienta('El perfil documentos no permite comandos, Git, HTTP ni abrir programas.')
    if sin_internet and nombre in ACCIONES_SIN_INTERNET:
        raise ErrorHerramienta('Esta acción está desactivada en modo sin internet.')
