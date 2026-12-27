"""Política común de herramientas. No sustituye las restricciones de rutas ni UAC."""
from errores import ErrorHerramienta

PERFILES = frozenset({'lectura', 'documentos', 'desarrollo'})
TALLER_LECTURA = frozenset({'listar', 'abrir', 'buscar', 'fuente', 'contenido', 'comparar', 'salud', 'gramatica', 'descargar'})
ESPACIO_LECTURA = frozenset({'listar', 'contexto'})
SPOTIFY_LECTURA = frozenset({'estado', 'actual', 'cola', 'buscar'})
ACCIONES_SIN_INTERNET = frozenset({'probar_http', 'ejecutar_comando', 'abrir', 'probar_conexion', 'diagnosticar_red',
                                   'estado_git', 'spotify_control'})


def http_mutante(args):
    metodo = str((args or {}).get('metodo') or 'GET').strip().upper()
    return metodo not in ('GET', 'HEAD', 'OPTIONS')


def requiere_confirmacion(nombre, args, confirmables):
    args = args or {}
    if nombre == 'taller_informes':
        return args.get('accion') not in TALLER_LECTURA
    if nombre == 'espacio_trabajo':
        return args.get('accion') not in ESPACIO_LECTURA
    if nombre == 'spotify_control':
        return args.get('accion') not in SPOTIFY_LECTURA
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
    if nombre == 'taller_informes':
        mutacion = requiere_confirmacion(nombre, args, confirmables)
    if nombre == 'espacio_trabajo' or nombre == 'spotify_control':
        mutacion = requiere_confirmacion(nombre, args, confirmables)
    if perfil == 'lectura' and nombre == 'probar_http' and (http_mutante(args) or args.get('permitir_local')):
        raise ErrorHerramienta('Solo lectura: petición HTTP mutante o privada bloqueada.')
    if perfil == 'lectura' and (mutacion or nombre in {'ejecutar_comando', 'abrir'}):
        raise ErrorHerramienta('El perfil de solo lectura bloquea esta acción.')
    if perfil == 'documentos' and nombre in {'ejecutar_comando', 'probar_http', 'abrir', 'estado_git'}:
        raise ErrorHerramienta('El perfil documentos no permite comandos, Git, HTTP ni abrir programas.')
    if sin_internet and nombre in ACCIONES_SIN_INTERNET:
        raise ErrorHerramienta('Esta acción está desactivada en modo sin internet.')
