"""Búsqueda léxica local y trazable para fuentes y archivos del usuario.

Usa FTS5 cuando SQLite lo ofrece, con fallback acotado; no hace llamadas de red
ni requiere embeddings. La expansión es explícita y heurística, nunca certifica hechos.
"""
import heapq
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

# Expansión técnica pequeña, local y auditable. Las relaciones se acumulan: un
# concepto que aparece en dos grupos no pierde sinónimos del grupo anterior.
_CONCEPTOS = (
    ("seguridad", "proteccion", "ciberseguridad", "security"),
    ("autenticacion", "login", "identificacion", "inicio-sesion"),
    ("contrasena", "clave", "password"),
    ("router", "enrutador"),
    ("switch", "conmutador"),
    ("fibra", "optica", "fibra-optica"),
    ("rendimiento", "performance", "desempeno"),
    ("error", "falla", "fallo", "problema", "incidencia"),
    ("actualizar", "modificar", "cambiar", "editar"),
    ("guardar", "almacenar", "persistir"),
    ("buscar", "encontrar", "localizar", "recuperar"),
    ("ruta", "camino", "trayecto", "route"),
    ("enviar", "transmitir", "transportar"),
    ("base", "datos", "database", "bd"),
    ("velocidad", "tasa", "throughput", "rendimiento"),
    ("trafico", "carga", "solicitudes", "peticiones", "requests", "pico", "picos", "peak"),
    ("sobrecarga", "saturacion", "saturar", "ahogar", "ahogue", "rate-limiting"),
    ("servidor", "servicio"),
)
_expansion = {}
for _grupo in _CONCEPTOS:
    _palabras = {palabra for frase in _grupo for palabra in frase.split("-")}
    for _palabra in _palabras:
        _expansion.setdefault(_palabra, set()).update(_palabras - {_palabra})
_EXPANSION = {palabra: tuple(sorted(variantes)) for palabra, variantes in _expansion.items()}

_METODO_FRAGMENTOS = "Híbrida local: coincidencia léxica + expansión de conceptos + similitud de n-gramas."
_METODO_FUENTES = "Híbrida local: FTS5/BM25 + coincidencia léxica + expansión de conceptos técnicos + similitud de n-gramas."
_AVISO = ("La búsqueda se ejecuta localmente y no hace llamadas de red; los resultados pueden enviarse al modelo "
          "elegido cuando Kori los usa. La expansión es heurística, no embeddings. Las coincidencias orientan, "
          "no verifican hechos: cita archivo/página/línea y comprueba el contexto.")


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


def _expandir(palabras, limite=32):
    salida = list(palabras)
    vistos = set(salida)
    for palabra in palabras:
        for variante in _EXPANSION.get(palabra, ()):
            if variante not in vistos:
                salida.append(variante)
                vistos.add(variante)
                if len(salida) >= limite:
                    return tuple(salida)
    return tuple(salida)


def _trigramas(texto):
    limpio = " " + " ".join(_TOKEN.findall(documentos.normalizar(texto))) + " "
    return {limpio[i:i + 3] for i in range(len(limpio) - 2)}


def _similitud_con(trigramas_consulta, texto):
    if not trigramas_consulta:
        return 0.0
    trigramas_texto = _trigramas(texto)
    return len(trigramas_consulta & trigramas_texto) / len(trigramas_consulta)


def _similitud_local(a, b):
    """Compatibilidad interna: cobertura de trigramas de la consulta en el texto."""
    return _similitud_con(_trigramas(a), b)


def _limite_resultados(limite):
    try:
        return max(1, min(int(limite), 50))
    except (TypeError, ValueError):
        return 12


def _ofrecer(heap, maximo, calidad, orden, resultado, secuencia):
    """Mantiene solo los mejores N resultados; evita retener cada línea del corpus."""
    entrada = (calidad, -secuencia, orden, resultado)
    if len(heap) < maximo:
        heapq.heappush(heap, entrada)
    elif (calidad, -secuencia) > (heap[0][0], heap[0][1]):
        heapq.heapreplace(heap, entrada)


def _frase(tokens, palabras):
    """Indica si la secuencia de términos aparece contigua y en el mismo orden."""
    n = len(palabras)
    if not n or n > len(tokens):
        return False
    frase = tuple(palabras)
    return any(tuple(tokens[i:i + n]) == frase for i in range(len(tokens) - n + 1))


def _candidatas(conexion, trabajo, palabras):
    expresion = " OR ".join('"' + p.replace('"', '""') + '"' for p in palabras)
    try:
        filas = conexion.execute(
            "SELECT f.*, bm25(fuentes_fts) AS ranking_fts "
            "FROM fuentes f JOIN fuentes_fts ON fuentes_fts.rowid=f.rowid "
            "WHERE fuentes_fts MATCH ? AND f.trabajo=? "
            "ORDER BY ranking_fts LIMIT 100",
            (expresion, trabajo),
        ).fetchall()
        if filas:
            return filas
        # Sin coincidencias FTS, habilitar una pasada acotada de similitud local.
        return conexion.execute("SELECT * FROM fuentes WHERE trabajo=? ORDER BY rowid LIMIT 500", (trabajo,)).fetchall()
    except sqlite3.OperationalError:
        # SQLite sin FTS5: mantener disponibilidad con el mismo aislamiento por expediente.
        return conexion.execute(
            "SELECT * FROM fuentes WHERE trabajo=? ORDER BY rowid LIMIT 500", (trabajo,)
        ).fetchall()


def _ranking_fts(fila):
    columnas = set(fila.keys()) if hasattr(fila, "keys") else set(fila)
    if "ranking_fts" not in columnas:
        return 0.0
    try:
        return float(fila["ranking_fts"])
    except (TypeError, ValueError):
        return 0.0


def buscar_fragmentos(fragmentos, consulta, limite=12):
    """Busca en textos locales de archivos y devuelve ruta/línea como procedencia."""
    palabras = terminos(consulta)
    if not palabras:
        raise ValueError("Escribe al menos un término útil para buscar.")
    maximo = _limite_resultados(limite)
    expandidas = _expandir(palabras)
    alternativas = set(expandidas) - set(palabras)
    trigramas_consulta = _trigramas(" ".join(palabras))
    heap, secuencia = [], 0

    for fragmento in fragmentos:
        if not isinstance(fragmento, dict):
            continue
        archivo = str(fragmento.get("archivo") or "")
        texto = str(fragmento.get("texto") or "")
        for linea, parrafo in enumerate(texto.splitlines(), 1):
            tokens = _TOKEN.findall(documentos.normalizar(parrafo))
            presentes = set(tokens)
            coincidencias = sum(p in presentes for p in palabras)
            expansion = sum(p in presentes for p in alternativas)
            similitud = _similitud_con(trigramas_consulta, parrafo)
            if not coincidencias and not expansion and similitud < 0.18:
                continue
            frase = _frase(tokens, palabras)
            resultado = {"archivo": archivo, "linea": linea, "extracto": parrafo[:1000],
                         "coincidencias": coincidencias,
                         "cobertura": round(min(1.0, (coincidencias + .45 * expansion) / len(palabras)), 3),
                         "similitud_local": round(similitud, 3), "terminos_expandido": expansion}
            orden = (-coincidencias, -expansion, -int(frase), -similitud, archivo.casefold(), linea)
            _ofrecer(heap, maximo, (coincidencias, expansion, int(frase), similitud), orden, resultado, secuencia)
            secuencia += 1

    mejores = sorted(heap, key=lambda x: x[2])
    return {"resultados": [x[3] for x in mejores], "metodo": _METODO_FRAGMENTOS}


def buscar(conexion, trabajo, consulta):
    """Recuperación híbrida local: FTS5, términos, expansión técnica y n-gramas."""
    palabras = terminos(consulta)
    if not palabras:
        raise ValueError("Escribe al menos un término útil para buscar.")
    expandidas = _expandir(palabras)
    alternativas = set(expandidas) - set(palabras)
    trigramas_consulta = _trigramas(" ".join(palabras))
    heap, secuencia = [], 0

    for fuente in _candidatas(conexion, trabajo, expandidas):
        ranking = _ranking_fts(fuente)
        for linea, parrafo in enumerate(str(fuente["texto"] or "").splitlines(), 1):
            tokens = _TOKEN.findall(documentos.normalizar(parrafo))
            presentes = set(tokens)
            coincidencias = sum(palabra in presentes for palabra in palabras)
            expansion = sum(palabra in presentes for palabra in alternativas)
            similitud = _similitud_con(trigramas_consulta, parrafo)
            if not coincidencias and not expansion and similitud < 0.18:
                continue
            frase = _frase(tokens, palabras)
            cobertura = min(1.0, (coincidencias + .45 * expansion) / len(palabras))
            resultado = {
                "fuente": fuente["id"], "archivo": fuente["nombre"], "pagina": fuente["pagina"],
                "linea": linea, "extracto": parrafo[:1600], "coincidencias": coincidencias,
                "cobertura": round(cobertura, 3), "similitud_local": round(similitud, 3),
                "terminos_expandido": expansion,
            }
            orden = (-coincidencias, -expansion, -int(frase), -similitud, ranking,
                     resultado["archivo"].casefold(), resultado["pagina"] or 0, linea)
            calidad = (coincidencias, expansion, int(frase), similitud, -ranking)
            _ofrecer(heap, 12, calidad, orden, resultado, secuencia)
            secuencia += 1

    mejores = sorted(heap, key=lambda x: x[2])
    return {
        "resultados": [x[3] for x in mejores],
        "metodo": _METODO_FUENTES,
        "aviso": _AVISO,
    }
