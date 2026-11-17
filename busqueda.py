"""Búsqueda léxica local y trazable para las fuentes del taller.

No hace llamadas de red ni requiere embeddings. La consulta usa FTS5 si SQLite
lo ofrece y conserva un camino léxico cuando la extensión no está disponible.
"""
import re
import sqlite3

import documentos

_TOKEN = re.compile(r"\w+", re.UNICODE)
_STOP = frozenset({
    "a", "al", "algo", "como", "con", "contra", "cual", "cuando", "de", "del", "donde",
    "el", "ella", "en", "entre", "era", "es", "esa", "ese", "eso", "esta", "este", "esto",
    "fue", "ha", "hay", "la", "las", "lo", "los", "me", "mi", "o", "para", "pero", "por",
    "que", "se", "sin", "su", "sus", "te", "tu", "tus", "un", "una", "uno", "y", "ya",
})


def terminos(consulta, limite=8):
    """Normaliza acentos, quita palabras funcionales y conserva términos únicos.

    Los números de un dígito se conservan para búsquedas técnicas (por ejemplo,
    "VLAN 2"); las letras sueltas y las palabras frecuentes no aportan señal.
    """
    salida = []
    vistos = set()
    for palabra in _TOKEN.findall(documentos.normalizar(consulta)):
        if palabra in _STOP or (len(palabra) == 1 and not palabra.isdigit()) or palabra in vistos:
            continue
        salida.append(palabra)
        vistos.add(palabra)
        if len(salida) >= limite:
            break
    return tuple(salida)


def _candidatas(conexion, trabajo, palabras):
    expresion = " OR ".join('"' + p.replace('"', '""') + '"' for p in palabras)
    try:
        return conexion.execute(
            "SELECT f.*, bm25(fuentes_fts) AS ranking_fts "
            "FROM fuentes f JOIN fuentes_fts ON fuentes_fts.rowid=f.rowid "
            "WHERE fuentes_fts MATCH ? AND f.trabajo=? "
            "ORDER BY ranking_fts LIMIT 100",
            (expresion, trabajo),
        ).fetchall()
    except sqlite3.OperationalError:
        # SQLite sin FTS5: mantener disponibilidad con el mismo aislamiento por expediente.
        return conexion.execute(
            "SELECT * FROM fuentes WHERE trabajo=? ORDER BY rowid", (trabajo,)
        ).fetchall()


def _ranking_fts(fila):
    columnas = set(fila.keys()) if hasattr(fila, "keys") else set(fila)
    if "ranking_fts" not in columnas:
        return 0.0
    try:
        return float(fila["ranking_fts"])
    except (TypeError, ValueError):
        return 0.0


def buscar(conexion, trabajo, consulta):
    """Devuelve líneas con procedencia, ordenadas por coincidencia y ranking FTS."""
    palabras = terminos(consulta)
    if not palabras:
        raise ValueError("Escribe al menos un término útil para buscar.")

    resultados = []
    for fuente in _candidatas(conexion, trabajo, palabras):
        ranking = _ranking_fts(fuente)
        for linea, parrafo in enumerate(fuente["texto"].splitlines(), 1):
            tokens = _TOKEN.findall(documentos.normalizar(parrafo))
            presentes = set(tokens)
            coincidencias = sum(palabra in presentes for palabra in palabras)
            if not coincidencias:
                continue
            frase = any(tokens[i:i + len(palabras)] == list(palabras)
                        for i in range(max(0, len(tokens) - len(palabras) + 1)))
            resultado = {
                "fuente": fuente["id"], "archivo": fuente["nombre"], "pagina": fuente["pagina"],
                "linea": linea, "extracto": parrafo[:1600], "coincidencias": coincidencias,
                "cobertura": round(coincidencias / len(palabras), 3),
            }
            resultados.append((coincidencias, frase, ranking, resultado))

    resultados.sort(key=lambda x: (
        -x[0], -int(x[1]), x[2], x[3]["archivo"].casefold(), x[3]["pagina"] or 0, x[3]["linea"],
    ))
    return {
        "resultados": [r[3] for r in resultados[:12]],
        "aviso": "Coincidencias léxicas, no verificación de hechos. Cita archivo/página/línea y no inventes lo que no aparece.",
    }
