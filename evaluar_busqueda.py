"""Evalúa el ranking léxico del taller en un corpus sintético y aislado.

No llama a modelos, no usa la red ni toca la carpeta data/ del usuario:
    python evaluar_busqueda.py
    python evaluar_busqueda.py --validar
"""
import argparse
import base64
import json
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from taller import Taller


RUTA_CASOS = Path(__file__).parent / "evaluaciones" / "busqueda.json"


def validar(corpus):
    if not isinstance(corpus, dict) or not isinstance(corpus.get("fuentes"), list) or not corpus["fuentes"]:
        raise ValueError("fuentes debe ser una lista no vacía.")
    archivos = set()
    for i, fuente in enumerate(corpus["fuentes"]):
        if not isinstance(fuente, dict):
            raise ValueError(f"fuentes[{i}] debe ser un objeto.")
        nombre, texto = fuente.get("archivo"), fuente.get("texto")
        if not isinstance(nombre, str) or not nombre.strip() or nombre in archivos:
            raise ValueError(f"fuentes[{i}].archivo debe ser único y no vacío.")
        if not isinstance(texto, str) or not texto.strip():
            raise ValueError(f"fuentes[{i}].texto debe ser texto no vacío.")
        archivos.add(nombre)

    consultas = corpus.get("consultas")
    if not isinstance(consultas, list) or not consultas:
        raise ValueError("consultas debe ser una lista no vacía.")
    ids = set()
    for i, caso in enumerate(consultas):
        if not isinstance(caso, dict):
            raise ValueError(f"consultas[{i}] debe ser un objeto.")
        id_, consulta, esperadas = caso.get("id"), caso.get("consulta"), caso.get("esperadas")
        if not isinstance(id_, str) or not id_.strip() or id_ in ids:
            raise ValueError(f"consultas[{i}].id debe ser único y no vacío.")
        if not isinstance(consulta, str) or not consulta.strip():
            raise ValueError(f"consultas[{i}].consulta debe ser texto no vacío.")
        if (not isinstance(esperadas, list) or not esperadas
                or not all(isinstance(x, str) and x in archivos for x in esperadas)):
            raise ValueError(f"consultas[{i}].esperadas debe referir a archivos existentes.")
        ids.add(id_)
    return len(corpus["fuentes"]), len(consultas)


def ejecutar(corpus=None):
    """Ejecuta el benchmark en SQLite temporal y devuelve medidas mecánicas."""
    if corpus is None:
        corpus = json.loads(RUTA_CASOS.read_text(encoding="utf-8"))
    validar(corpus)
    detalle = []
    with tempfile.TemporaryDirectory(prefix="kori_busqueda_") as temporal:
        taller = Taller(Path(temporal))
        trabajo = taller.accion({"accion": "crear", "nombre": "Corpus de evaluación", "tema": "sintético"})["id"]
        for fuente in corpus["fuentes"]:
            datos = base64.b64encode(fuente["texto"].encode("utf-8")).decode("ascii")
            taller.accion({"accion": "importar", "trabajo": trabajo, "nombre": fuente["archivo"], "datos": datos})
        with closing(taller.conectar()) as conexion:
            try:
                indice = "FTS5" if conexion.execute(
                    "SELECT 1 FROM sqlite_master WHERE name='fuentes_fts'"
                ).fetchone() else "fallback léxico"
            except sqlite3.OperationalError:
                indice = "fallback léxico"

        for caso in corpus["consultas"]:
            respuesta = taller.accion({
                "accion": "buscar", "trabajo": trabajo, "consulta": caso["consulta"],
            })
            nombres = [r["archivo"] for r in respuesta["resultados"]]
            puestos = [i + 1 for i, nombre in enumerate(nombres) if nombre in caso["esperadas"]]
            rango = min(puestos) if puestos else None
            detalle.append({
                "id": caso["id"], "rango_esperado": rango,
                "primeros_resultados": nombres[:3], "acierta_top_1": rango == 1,
            })

    cantidad = len(detalle)
    return {
        "mecanismo": indice,
        "fuentes_sinteticas": len(corpus["fuentes"]),
        "consultas": cantidad,
        "hit_at_1": round(sum(x["rango_esperado"] == 1 for x in detalle) / cantidad, 3),
        "hit_at_3": round(sum(x["rango_esperado"] is not None and x["rango_esperado"] <= 3 for x in detalle) / cantidad, 3),
        "mrr": round(sum(1 / x["rango_esperado"] for x in detalle if x["rango_esperado"]) / cantidad, 3),
        "resultados": detalle,
        "advertencia": "Medida sobre datos sintéticos; no estima la calidad en documentos ni consultas reales.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validar", action="store_true", help="Valida el JSON sin crear la base temporal.")
    parser.add_argument("--casos", type=Path, default=RUTA_CASOS, help="Ruta de otro corpus/consultas JSON.")
    args = parser.parse_args()
    try:
        corpus = json.loads(args.casos.read_text(encoding="utf-8"))
        resumen = validar(corpus)
        resultado = {"valido": True, "fuentes": resumen[0], "consultas": resumen[1]} if args.validar else ejecutar(corpus)
    except (OSError, ValueError, json.JSONDecodeError) as e:
        parser.error(f"Evaluación inválida: {e}")
    print(json.dumps(resultado, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
