"""Configuración base de Kori: valores por defecto, fusión de ajustes y
preferencias de respuesta.

Módulo puro (solo biblioteca estándar): no importa a kori ni al servidor,
para que los pasos del split M3 (promptr, registro_runtime, servidor_http)
puedan depender de él sin ciclos. La lectura del config.json del usuario
queda en kori.config(), que fusiona lo leído sobre CONFIG_BASE con mezclar().
"""

CONFIG_BASE = {
    "usuario": "Kryo",
    "puerto": 8765,
    "cerebro": "local",
    "local": {"url": "http://127.0.0.1:11434", "modelo": "qwen3:4b-instruct", "contexto": 8192, "hilos": 0,
              "mantener": "30m"},
    "nube": {"api_key": "", "modelo": "claude-haiku-5-5", "max_tokens": 4096, "buscar_web": True},
    "compatible": {"url": "", "modelo": "", "api_key": ""},
    "sin_internet": False,
    "permisos": "desarrollo",  # lectura | documentos | desarrollo
    "preguntar_modelo": True,
    "verificar_actualizacion": True,   # aviso de versión nueva contra GitHub Releases; no instala nada
    "auto_aprobar_bajo_riesgo": False,  # M6: solo comandos sin riesgos reconocidos, perfil Desarrollo; queda en bitácora
    "modo_tutor": False,
    "idioma_respuesta": "es",
    "detalle_respuesta": "normal",
    "modo_experto": "combinado",   # "combinado" | "seleccion"
    "areas_experto": [],           # ids de ESPECIALIDADES cuando modo_experto == "seleccion"
    "proyecto_activo": "",         # id o nombre del proyecto fijado en el chat ("" = automatico)
    "obsidian": {"vault": ""},     # carpeta local del vault; lectura/busqueda y creacion aprobada
}

IDIOMAS_RESPUESTA = {
    "es": "Responde en español, salvo que la persona solicite otro idioma en ese mensaje.",
    "en": "Responde en inglés, salvo que la persona solicite otro idioma en ese mensaje.",
    "pt": "Responde en portugués, salvo que la persona solicite otro idioma en ese mensaje.",
    "auto": "Responde en el idioma del mensaje de la persona, salvo que ella solicite otro idioma.",
}
DETALLES_RESPUESTA = {
    "normal": "Adapta la longitud a la pregunta y conserva las advertencias importantes.",
    "breve": "Prefiere respuestas breves, sin omitir riesgos, resultados ni pasos esenciales.",
    "detallado": "Ofrece explicaciones detalladas y pasos cuando sean útiles, sin inventar datos.",
}


def preferencias_respuesta(cfg):
    idioma = cfg.get("idioma_respuesta")
    detalle = cfg.get("detalle_respuesta")
    return (idioma if isinstance(idioma, str) and idioma in IDIOMAS_RESPUESTA else "es",
            detalle if isinstance(detalle, str) and detalle in DETALLES_RESPUESTA else "normal")


def mezclar(base, extra):
    """Fusión recursiva: el ajuste del usuario gana; las claves nuevas heredan el defecto."""
    out = dict(base)
    for k, v in (extra or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = mezclar(out[k], v)
        else:
            out[k] = v
    return out
