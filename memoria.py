# -*- coding: utf-8 -*-
"""Búsqueda híbrida de la memoria de Kori: FTS5 + semántica opcional, fusionadas.

Dos patas independientes que se combinan con Reciprocal Rank Fusion (k=60):

- **Palabras (FTS5)**: índice efímero en memoria — se arma por búsqueda a
  partir de las fuentes (memoria permanente y notas por proyecto), sin fichero
  de índice que quede obsoleto. Si el SQLite del sistema no trae FTS5, cae a
  un solapamiento de tokens en Python y LO DECLARA.
- **Semántica (opcional)**: un callback del llamador entrega el vector de un
  texto (en kori: Ollama con nomic-embed-text y caché en data/). Si el modelo
  no está disponible, la pata se omite y se declara — jamás se inventa.

El resultado ordena por consenso entre patas: una línea encontrada por ambas
sube; las patas fallidas no penalizan.
"""
from __future__ import annotations

import math
import re
import sqlite3

_PALABRA = re.compile(r"[a-z0-9áéíóúñü]+", re.IGNORECASE)
_K_RRF = 60
_FTS5_OK = None


def _fts5_disponible():
    global _FTS5_OK
    if _FTS5_OK is None:
        try:
            con = sqlite3.connect(":memory:")
            con.execute("create virtual table sonda using fts5(x)")
            con.close()
            _FTS5_OK = True
        except Exception:
            _FTS5_OK = False
    return _FTS5_OK


def tokeniza(texto):
    return [p.lower() for p in _PALABRA.findall(texto or "") if len(p) > 1]


def _consulta_fts(consulta):
    """Tokens citados unidos con OR: la entrada del usuario no es sintaxis FTS."""
    tokens = tokeniza(consulta)[:12]
    if not tokens:
        return None
    return " OR ".join(f'"{t}"' for t in tokens)


def _pata_fts(fuentes, consulta):
    """Ranking [(fuente_idx, numero_linea, texto)] por BM25, o None si no hay FTS5."""
    if not _fts5_disponible():
        return None
    q = _consulta_fts(consulta)
    if not q:
        return []
    con = sqlite3.connect(":memory:")
    try:
        con.execute("create virtual table indice using fts5(texto)")
        filas = []
        for i, (_nombre, _ruta, lineas) in enumerate(fuentes):
            for n, texto in lineas:
                filas.append((texto, i, n))
        if not filas:
            return []
        con.executemany("insert into indice(texto) values (?)",
                        [(texto,) for texto, _i, _n in filas])
        # rank de FTS5: menor = más relevante; rowid (desde 1) conserva el orden
        mapa = {pos: (i, n, texto) for pos, (texto, i, n) in enumerate(filas)}
        encontrados = con.execute(
            "select rowid from indice where indice match ? order by rank limit 40",
            (q,)).fetchall()
        return [mapa[rowid - 1] for (rowid,) in encontrados if rowid - 1 in mapa]
    except Exception:
        return None  # sintaxis inesperada u otra falla: pata sin resultados
    finally:
        con.close()


def _pata_fallback(fuentes, consulta):
    """Solapamiento de tokens en Python cuando FTS5 no está en el SQLite."""
    tokens = set(tokeniza(consulta))
    if not tokens:
        return []
    resultados = []
    for i, (_nombre, _ruta, lineas) in enumerate(fuentes):
        for n, texto in lineas:
            t = set(tokeniza(texto))
            if t & tokens:
                resultados.append((i, n, texto))
    return resultados[:40]


def _pata_semantica(fuentes, consulta, semantico):
    """Ranking por similitud de coseno con el callback del llamador."""
    if semantico is None:
        return None
    try:
        vconsulta = semantico(consulta)
    except Exception:
        return None
    if not vconsulta:
        return None
    rankeados = []
    for i, (_nombre, _ruta, lineas) in enumerate(fuentes):
        for n, texto in lineas:
            try:
                vlinea = semantico(texto)
            except Exception:
                return None  # el servicio falló a mitad: pata completa fuera
            if not vlinea or len(vlinea) != len(vconsulta):
                continue
            producto = sum(a * b for a, b in zip(vconsulta, vlinea))
            norma = (math.sqrt(sum(a * a for a in vconsulta))
                     * math.sqrt(sum(b * b for b in vlinea)))
            if norma > 0:
                rankeados.append((producto / norma, i, n, texto))
    rankeados.sort(key=lambda x: -x[0])
    return [(i, n, t) for _s, i, n, t in rankeados[:40]]


def fusionar(listas):
    """Reciprocal Rank Fusion: cada lista aporta 1/(k + posición)."""
    puntaje = {}
    for lista in listas:
        if lista is None:
            continue
        for posicion, clave in enumerate(lista):
            puntaje[clave] = puntaje.get(clave, 0.0) + 1.0 / (_K_RRF + posicion + 1)
    return sorted(puntaje, key=lambda c: -puntaje[c])


def buscar(consulta, fuentes, semantico=None, limite=6000):
    """fuentes: [(etiqueta, ruta, [(n_linea, texto)])]; devuelve texto para el chat.

    Nunca lanza: cualquier falla se convierte en ausencia de esa pata y, si
    cambia el resultado, se declara al final del texto.
    """
    consulta = (consulta or "").strip()
    con_consulta = bool(consulta)
    if con_consulta:
        fts = _pata_fts(fuentes, consulta)
        declarar_fallback = False
        if fts is None:
            fts = _pata_fallback(fuentes, consulta)
            declarar_fallback = _fts5_disponible() is False
        semantica = _pata_semantica(fuentes, consulta, semantico)
        claves = fusionar([fts, semantica])
        notas = []
        if semantica is None and semantico is not None:
            notas.append("la pata semántica no está disponible ahora (modelo no responde)")
        if declarar_fallback:
            notas.append("este SQLite no trae FTS5: se usó solapamiento de palabras")
    else:
        claves = [(i, n, t) for i, (_e, _r, lineas) in enumerate(fuentes) for (n, t) in lineas]
        notas = []

    bloques = []
    usados = {}
    for i, n, texto in claves:
        usados.setdefault(i, []).append(texto)
    for i, (etiqueta, _ruta, _lineas) in enumerate(fuentes):
        lineas = usados.get(i) or []
        if not lineas:
            continue
        cola = "" if con_consulta else lineas[-30:]
        cuerpo = lineas if con_consulta else cola
        bloques.append(f"{etiqueta}:\n" + "\n".join(cuerpo[-(15 if con_consulta else 30):]))
    if not bloques:
        if con_consulta:
            return ("No hay recuerdos ni notas que coincidan"
                    + (" (" + "; ".join(notas) + ")." if notas else "."))
        return "Aun no hay recuerdos ni notas guardadas."
    texto = "\n\n".join(bloques)[:limite]
    if notas:
        texto += "\n\n(" + "; ".join(notas) + ".)"
    return texto
