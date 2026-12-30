# -*- coding: utf-8 -*-
"""Rutinas de Kori: automatizaciones programadas por el usuario.

Una rutina es {id, nombre, hora, texto, dias, ultima}: cuando la hora
local llega (o ya pasó: Kori compensa al arrancar) y hoy corresponde
según `dias` (letras L M X J V S D; vacío = todos los días), la rutina
se dispara UNA vez por día: entra al ciclo de avisos proactivos (pie
del chat y burbuja de las mascotas) y queda auditada en la bitácora.

Almacenamiento: data/automatizaciones.json vía la capa única de datos.
Máximo 10 rutinas: es una lista personal, no un cron corporativo. El
disparo no ejecuta comandos ni abre programas: SOLO avisa. Lo que
quieres que haga al sonar lo pides tú en el chat.
"""
from __future__ import annotations

import re

import almacen

MAXIMO_RUTINAS = 10
MAXIMO_NOMBRE = 60
MAXIMO_TEXTO = 160
DIAS_VALIDOS = {"L", "M", "X", "J", "V", "S", "D"}
_RE_HORA = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def letra_de(indice_semana):
    """Índice de weekday() (0=lunes) → letra del usuario."""
    return "LMXJVSD"[indice_semana] if 0 <= int(indice_semana) <= 6 else ""


def validar(rutinas):
    """Valida la lista completa. Devuelve (rutinas, errores); ids 1..n."""
    errores, limpias = [], []
    if not isinstance(rutinas, list):
        return [], ["las rutinas deben ser una lista."]
    for original in rutinas[:MAXIMO_RUTINAS * 2]:
        if not isinstance(original, dict):
            errores.append("rutina omitida: no es un objeto.")
            continue
        nombre = str(original.get("nombre") or "").strip()
        if not nombre or len(nombre) > MAXIMO_NOMBRE:
            errores.append(f"rutina omitida: el nombre va de 1 a {MAXIMO_NOMBRE} caracteres.")
            continue
        hora = str(original.get("hora") or "").strip()
        if not _RE_HORA.fullmatch(hora):
            errores.append(f"rutina '{nombre}' omitida: la hora debe ser HH:MM (24 horas).")
            continue
        texto = str(original.get("texto") or "").strip()
        if not texto or len(texto) > MAXIMO_TEXTO:
            errores.append(f"rutina '{nombre}' omitida: el texto va de 1 a {MAXIMO_TEXTO} caracteres.")
            continue
        dias_crudos = original.get("dias")
        dias = [str(d).strip().upper() for d in dias_crudos] if isinstance(dias_crudos, list) else []
        if any(d not in DIAS_VALIDOS for d in dias):
            errores.append(f"rutina '{nombre}' omitida: los días usan letras L M X J V S D.")
            continue
        limpias.append({"nombre": nombre, "hora": hora, "texto": texto, "dias": dias,
                        "ultima": str(original.get("ultima") or "")})
    if len(limpias) > MAXIMO_RUTINAS:
        errores.append(f"se conservan solo las primeras {MAXIMO_RUTINAS} rutinas.")
        limpias = limpias[:MAXIMO_RUTINAS]
    for i, rutina in enumerate(limpias, 1):
        rutina["id"] = i
    return limpias, errores


def leer(carpeta):
    """Lista tolerante: archivo dañado o ausente → lista vacía."""
    try:
        datos = almacen.leer_json(carpeta / "automatizaciones.json", {"rutinas": []})
    except Exception:
        return []
    crudo = datos.get("rutinas") if isinstance(datos, dict) else None
    if not isinstance(crudo, list):
        return []
    limpias, _errores = validar(crudo)
    return limpias


def guardar(carpeta, rutinas):
    """Guarda la lista validada. Devuelve (rutinas, errores). Jamás lanza."""
    limpias, errores = validar(rutinas)
    try:
        almacen.guardar_json(carpeta / "automatizaciones.json", {"rutinas": limpias})
    except Exception as e:
        errores.append(f"no se pudo guardar automatizaciones.json ({type(e).__name__}).")
    return limpias, errores


def agregar(carpeta, nombre, hora, texto, dias=None):
    previas = leer(carpeta)
    if len(previas) >= MAXIMO_RUTINAS:
        return previas, [f"ya hay {MAXIMO_RUTINAS} rutinas: quita una antes de agregar otra."]
    candidata = {"nombre": str(nombre or ""), "hora": str(hora or ""),
                 "texto": str(texto or ""), "dias": list(dias or [])}
    _, errores = validar([candidata])
    if errores:
        return previas, errores
    return guardar(carpeta, previas + [candidata])


def quitar(carpeta, identificador):
    previas = leer(carpeta)
    try:
        identificador = int(identificador)
    except (TypeError, ValueError):
        return previas, ["id de rutina inválido."]
    restantes = [r for r in previas if r["id"] != identificador]
    if len(restantes) == len(previas):
        return previas, [f"no hay ninguna rutina con id {identificador}."]
    return guardar(carpeta, restantes)


def debido(carpeta, fecha, hora, letra):
    """Rutinas que deben dispararse ahora: hora ya pasó, no disparadas hoy.

    `letra` es la letra del día local (L M X J V S D). Compensa arrancadas
    tardías: si Kori se abre a las 12:00 y la rutina sonaba a las 09:00,
    se dispara una vez, tarde y avisando. Jamás lanza.
    """
    disparadas = []
    try:
        for rutina in leer(carpeta):
            if rutina.get("ultima") == fecha:
                continue
            dias = rutina.get("dias") or []
            if dias and letra not in dias:
                continue
            if str(rutina.get("hora") or "") <= str(hora):
                disparadas.append(rutina)
    except Exception:
        return []
    return disparadas


def marcar(carpeta, identificador, fecha):
    """Deja constancia de que la rutina sonó hoy (idempotente por fecha)."""
    previas = leer(carpeta)
    restantes, cambios = [], False
    for rutina in previas:
        if rutina["id"] == identificador and rutina.get("ultima") != fecha:
            rutina["ultima"] = fecha
            cambios = True
        restantes.append(rutina)
    if cambios:
        guardar(carpeta, restantes)
    return restantes
