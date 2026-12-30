# -*- coding: utf-8 -*-
"""Reglas de Kori: tus propias reglas deterministas, «cuando X → Y».

Una regla es {id, cuando, patron, texto}: si un comando coincide con el
patrón (regex, sin distinción de mayúsculas), Kori lo BLOQUEA antes de
ejecutarlo (antes_de_comando) o te lo RECUERDA en el resultado
(despues_de_comando). A diferencia de una instrucción al modelo, una
regla se aplica siempre: es código, no una petición.

Almacenamiento: data/reglas.json (vía la capa única de datos). Máximo
20 reglas y patrones de 200 caracteres: es una lista personal, no un
firewall corporativo. Nada de esto sustituye al sandbox ni a la
aprobación: las reglas son una capa MÁS de la política del usuario.
"""
from __future__ import annotations

import re

import almacen

MAXIMO_REGLAS = 20
MAXIMO_PATRON = 200
MAXIMO_TEXTO = 200
MAXIMO_RECORDATORIOS = 3

CUANDOS = {
    "antes_de_comando": "bloquea el comando antes de ejecutarlo si coincide con el patrón",
    "despues_de_comando": "muestra un recordatorio después de ejecutar el comando si coincide",
}
_ACCION_DE = {"antes_de_comando": "bloquear", "despues_de_comando": "recordar"}


def leer(carpeta):
    """Lista tolerante de reglas: dañado o ausente → lista vacía."""
    try:
        datos = almacen.leer_json(carpeta / "reglas.json", {"reglas": []})
    except Exception:
        return []
    crudo = datos.get("reglas") if isinstance(datos, dict) else None
    if not isinstance(crudo, list):
        return []
    limpias, _errores = validar(crudo)
    return limpias


def validar(reglas):
    """Valida la lista completa. Devuelve (reglas, errores).

    Las entradas inválidas se reportan y se omiten: una regla rota nunca
    bloquea a las demás ni el guardado. Los ids se renumeran 1..n según
    el orden resultante.
    """
    errores, limpias = [], []
    if not isinstance(reglas, list):
        return [], ["las reglas deben ser una lista."]
    for original in reglas[:MAXIMO_REGLAS * 2]:
        if not isinstance(original, dict):
            errores.append("regla omitida: no es un objeto.")
            continue
        cuando = str(original.get("cuando") or "").strip()
        if cuando not in CUANDOS:
            errores.append("regla omitida: 'cuando' debe ser antes_de_comando o despues_de_comando.")
            continue
        patron = str(original.get("patron") or "").strip()
        if not patron or len(patron) > MAXIMO_PATRON:
            errores.append(f"regla omitida: el patrón va de 1 a {MAXIMO_PATRON} caracteres.")
            continue
        try:
            re.compile(patron, re.IGNORECASE)
        except re.error as e:
            errores.append(f"regla omitida: patrón inválido ({e}).")
            continue
        texto = str(original.get("texto") or "").strip()
        if len(texto) > MAXIMO_TEXTO:
            errores.append(f"regla omitida: el texto supera {MAXIMO_TEXTO} caracteres.")
            continue
        limpias.append({"cuando": cuando, "patron": patron, "texto": texto})
    if len(limpias) > MAXIMO_REGLAS:
        errores.append(f"se conservan solo las primeras {MAXIMO_REGLAS} reglas.")
        limpias = limpias[:MAXIMO_REGLAS]
    for i, regla in enumerate(limpias, 1):
        regla["id"] = i
    return limpias, errores


def guardar(carpeta, reglas):
    """Guarda la lista validada; devuelve (reglas, errores). Jamás lanza."""
    limpias, errores = validar(reglas)
    try:
        almacen.guardar_json(carpeta / "reglas.json", {"reglas": limpias})
    except Exception as e:
        errores.append(f"no se pudo guardar reglas.json ({type(e).__name__}).")
    return limpias, errores


def agregar(carpeta, cuando, patron, texto):
    """Agrega una regla validada. Devuelve (reglas, errores)."""
    candidata = {"cuando": str(cuando or ""), "patron": str(patron or ""),
                 "texto": str(texto or "")}
    previas = leer(carpeta)
    if len(previas) >= MAXIMO_REGLAS:
        return previas, [f"ya hay {MAXIMO_REGLAS} reglas: quita una antes de agregar otra."]
    _, errores = validar([candidata])
    if errores:
        return previas, errores
    return guardar(carpeta, previas + [candidata])


def quitar(carpeta, identificador):
    """Quita la regla con ese id. Devuelve (reglas, errores)."""
    previas = leer(carpeta)
    try:
        identificador = int(identificador)
    except (TypeError, ValueError):
        return previas, ["id de regla inválido."]
    restantes = [r for r in previas if r["id"] != identificador]
    if len(restantes) == len(previas):
        return previas, [f"no hay ninguna regla con id {identificador}."]
    return guardar(carpeta, restantes)


def _coincidencias(carpeta, comando, cuando):
    """Reglas de ese 'cuando' cuyo patrón coincide. Jamás lanza."""
    resultado = []
    if not isinstance(comando, str) or not comando:
        return resultado
    try:
        reglas = leer(carpeta)
    except Exception:
        return resultado
    for regla in reglas:
        if regla.get("cuando") != cuando:
            continue
        try:
            if re.search(regla["patron"], comando, re.IGNORECASE):
                resultado.append(regla)
        except re.error:
            continue
    return resultado


def antes_de_comando(carpeta, comando):
    """(bloqueado, razones): las reglas de bloqueo que coincide el comando."""
    razones = [r.get("texto") or "coincide con una regla tuya"
               for r in _coincidencias(carpeta, comando, "antes_de_comando")]
    return bool(razones), razones


def despues_de_comando(carpeta, comando):
    """Recordatorios (máx. 3) de las reglas que coincide el comando."""
    textos = [r.get("texto") or "coincide con una regla tuya"
              for r in _coincidencias(carpeta, comando, "despues_de_comando")]
    return textos[:MAXIMO_RECORDATORIOS]
