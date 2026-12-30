# -*- coding: utf-8 -*-
"""Comandos locales del chat de Kori: /ayuda /estado /prueba /diario ….

Igual que las barras de Codex y Claude Code, pero con la identidad de
Kori: los comandos son LOCALES (no usan el modelo, no gastan RAM del
cerebro, no quedan en el historial de la conversación) y responden con
lo que Kori ya sabe de tu equipo y de sí misma.

Este módulo es puro: recibe datos ya armados (las "fuentes" son
callables que inyecta servidor_http) y devuelve texto para el chat.
Jamás lanza: un comando roto responde con un aviso útil.
"""
from __future__ import annotations

import re

COMANDOS = ("ayuda", "estado", "prueba", "diario", "reglas", "rutinas", "avisos", "skills")
MAXIMO_TEXTO_ENVIADO = 60
MAXIMO_RESPUESTA = 6000
_RE_FECHA = re.compile(r"^\d{4}-\d{2}-\d{2}$")

AYUDA = """Comandos locales de Kori (no usan el modelo ni quedan en el historial):

/ayuda — esta lista.
/estado — cómo está Kori ahora mismo (cerebro, permisos, herramientas).
/prueba — la prueba de Kori: bitácora verificable, jaula y diario, en corto.
/diario [AAAA-MM-DD] — el día escrito al apagar (sin fecha: el más nuevo).
/reglas — tus reglas deterministas de comandos.
/rutinas — tus rutinas programadas (avisos por hora).
/avisos — lo que Kori notó y quiere contarte.
/skills — las skills instaladas y cuáles están activas."""


def procesar(texto, fuentes):
    """Ejecuta un comando del chat. Devuelve (nombre, respuesta).

    Sin '/' inicial → ("", ""): no es un comando, sigue el flujo normal.
    Comando desconocido o fallo de su fuente → ("", aviso útil).
    """
    texto = str(texto or "").strip()
    if not texto.startswith("/"):
        return "", ""
    texto = texto[:MAXIMO_TEXTO_ENVIADO]
    partes = texto[1:].split(None, 1)
    nombre = (partes[0] or "").strip().lower()
    argumento = (partes[1] if len(partes) > 1 else "").strip()[:40]
    if nombre not in COMANDOS:
        return "", ("No conozco ese comando. Los locales son: "
                    + ", ".join("/" + c for c in COMANDOS) + " (usa /ayuda para el detalle).")
    fuente = fuentes.get(nombre)
    if fuente is None:
        return "", f"El comando /{nombre} no está disponible en este momento."
    try:
        respuesta = str(fuente(argumento) or "")
    except Exception as e:
        return "", f"El comando /{nombre} falló ({type(e).__name__}). Nada se modificó."
    if not respuesta:
        respuesta = f"/{nombre} no devolvió nada que mostrar."
    return nombre, respuesta[:MAXIMO_RESPUESTA]


def formato_estado(info):
    lineas = [f"Kori {info.get('version', '?')} · cerebro {info.get('cerebro', '?')}"
              + (" (sin internet)" if info.get("sin_internet") else ""),
              f"Permisos: {info.get('permisos', '?')} · herramientas: {info.get('herramientas', 0)}"
              + (f" · MCP: {info.get('mcp_herramientas', 0)} externa(s)" if info.get('mcp_herramientas') else "")]
    if info.get("modelo_local"):
        lineas.append(f"Modelo local configurado: {info['modelo_local']}")
    lineas.append("Proyecto en foco: " + (info.get("proyecto") or "ninguno"))
    lineas.append("Turno: " + ("Kori está respondiendo" if info.get("ocupado") else "libre"))
    return "\n".join(lineas)


def formato_prueba(informe):
    v = informe.get("verificacion") or {}
    r = informe.get("resumen") or {}
    s = informe.get("sandbox") or {}
    d = informe.get("diario") or {}
    if v.get("valida"):
        lineas = [f"Cadena íntegra: {v.get('eventos', 0)} evento(s) enlazados con SHA-256."]
        hash_largo = str(v.get("ultimo_hash") or "")
        if hash_largo:
            lineas.append(f"Huella más reciente: {hash_largo[:12]}…")
    else:
        lineas = [f"⚠ Cadena ROTA tras {v.get('eventos', 0)} evento(s): {str(v.get('error') or '')[:140]}"]
    detalles = []
    if r.get("rechazos"):
        detalles.append(f"{r['rechazos']} permiso(s) rechazado(s)")
    if r.get("errores"):
        detalles.append(f"{r['errores']} error(es) auditado(s)")
    if r.get("auto_aprobadas"):
        detalles.append(f"{r['auto_aprobadas']} auto-aprobada(s)")
    if detalles:
        lineas.append("Bitácora: " + ", ".join(detalles))
    if s.get("plataforma"):
        lineas.append("Jaula: " + ("Landlock verificado con sonda activa"
                                    if s.get("landlock_aplica") else str(s.get("nota") or "contención declarada")[:120]))
    lineas.append(f"Diario: {d.get('total', 0)} día(s) escrito(s) al apagar.")
    return "\n".join(lineas)


def formato_diario(dias, argumento=""):
    if not dias:
        return "Aún no hay días escritos: Kori cierra y firma su día al apagar."
    argumento = str(argumento or "").strip()
    if argumento and not _RE_FECHA.fullmatch(argumento):
        return "La fecha debe ser AAAA-MM-DD (ejemplo: /diario 2026-12-26)."
    elegido = None
    if argumento:
        elegido = next((d for d in dias if d.get("fecha") == argumento), None)
        if elegido is None:
            ultimos = ", ".join(d["fecha"] for d in dias[:5])
            return f"No hay día escrito para {argumento}. Días disponibles: {ultimos}."
    else:
        elegido = dias[0]
    contenido = str(elegido.get("contenido") or "").strip()
    if len(contenido) > 2000:
        contenido = contenido[:2000] + "\n…(truncado: el día completo vive en data/dias/)"
    return contenido


def formato_reglas(reglas):
    if not reglas:
        return "Sin reglas todavía. Créalas en Ajustes → Reglas de Kori (o dime en el chat qué quieres bloquear)."
    lineas = [f"{r['id']}. {'⛔ bloquea' if r['cuando'] == 'antes_de_comando' else '💡 recuerda'} · patrón «{r['patron']}»"
              + (f" — «{r['texto']}»" if r.get("texto") else "")
              for r in reglas]
    return "\n".join(lineas)


def formato_rutinas(rutinas):
    if not rutinas:
        return "Sin rutinas todavía. Créalas en Ajustes → Rutinas de Kori: nombre, hora y el aviso que quieres oír."
    lineas = []
    for r in rutinas:
        dias = r.get("dias") or []
        cuando = "días " + " ".join(dias) if dias else "todos los días"
        lineas.append(f"{r['id']}. {r['hora']} · {r['nombre']}: {r['texto']} · {cuando}")
    return "\n".join(lineas) + "\n\nLas rutinas solo avisan: no ejecutan comandos ni programas."


def formato_avisos(avisos):
    if not avisos:
        return "Sin avisos nuevos: todo en silencio y en orden."
    icono = {"grave": "⚠", "aviso": "•", "info": "✓"}
    return "\n".join(f"{icono.get(a.get('nivel'), '·')} {a.get('texto', '')}" for a in avisos)


def formato_skills(skills):
    if not skills:
        return "Sin skills instaladas. Van en la carpeta skills/ del proyecto, cada una con su SKILL.md."
    lineas = [f"{'✓' if s.get('activa') else '○'} {s.get('nombre', '?')} — {str(s.get('descripcion') or '')[:100]}"
              for s in skills]
    return "Skills instaladas (○ desactivada, en Ajustes):\n" + "\n".join(lineas)
