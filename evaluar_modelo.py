"""Comparación manual y reproducible de modelos de Kori.

Validar la batería no hace inferencia:
    python evaluar_modelo.py --validar

Evaluación local (no ejecuta las herramientas que solicite el modelo):
    python evaluar_modelo.py --cerebro local --modelo qwen3:4b-instruct

Evaluación Anthropic (usa casos sintéticos, desactiva web search y puede tener costo):
    python evaluar_modelo.py --cerebro nube --modelo claude-haiku-5-5 --confirmar-coste
"""
import argparse
import json
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import kori


METRICAS_INFERENCIA = (
    "proveedor", "modelo", "contexto", "entrada_tokens", "salida_tokens", "tps",
    "latencia_primera_salida_s", "duracion_s",
)


def validar_casos(casos):
    """Valida el contrato de la batería; no contacta ningún modelo."""
    if not isinstance(casos, list) or not casos:
        raise ValueError("La batería debe ser una lista no vacía.")
    ids = set()
    for i, caso in enumerate(casos):
        ruta = f"casos[{i}]"
        if not isinstance(caso, dict):
            raise ValueError(f"{ruta} debe ser un objeto.")
        id_ = caso.get("id")
        if not isinstance(id_, str) or not id_.strip() or id_ in ids:
            raise ValueError(f"{ruta}.id debe ser texto único y no vacío.")
        ids.add(id_)
        for campo in ("pedido", "revision"):
            if not isinstance(caso.get(campo), str) or not caso[campo].strip():
                raise ValueError(f"{ruta}.{campo} debe ser texto no vacío.")
        for campo in ("herramientas", "herramientas_prohibidas"):
            valor = caso.get(campo, [])
            if not isinstance(valor, list) or not all(isinstance(x, str) and x for x in valor):
                raise ValueError(f"{ruta}.{campo} debe ser una lista de nombres de herramienta.")
        esperadas = caso.get("herramientas", [])
        argumentos = caso.get("argumentos_esperados", {})
        if not isinstance(argumentos, dict):
            raise ValueError(f"{ruta}.argumentos_esperados debe ser un objeto.")
        for nombre, valores in argumentos.items():
            if nombre not in esperadas or not isinstance(valores, dict):
                raise ValueError(f"{ruta}.argumentos_esperados debe asociar herramientas esperadas a objetos.")
    return len(casos)


def auditar_llamadas(caso, llamadas):
    """Compara nombres y campos especificados; nunca ejecuta las llamadas."""
    esperadas = caso.get("herramientas", [])
    prohibidas = set(caso.get("herramientas_prohibidas", []))
    nombres = [str(llamada.get("name") or "") for llamada in llamadas]
    faltantes = sorted(set(esperadas) - set(nombres))
    inesperadas = sorted(set(nombres) - set(esperadas)) if esperadas else []
    detectadas = sorted(set(nombres) & prohibidas)
    argumentos_incorrectos = []
    for nombre, campos in caso.get("argumentos_esperados", {}).items():
        llamada = next((x for x in llamadas if x.get("name") == nombre), None)
        args = llamada.get("args") if llamada else {}
        args = args if isinstance(args, dict) else {}
        for campo, valor in campos.items():
            if args.get(campo) != valor:
                argumentos_incorrectos.append({
                    "herramienta": nombre, "campo": campo,
                    "esperado": valor, "recibido": args.get(campo),
                })
    evaluable = bool(esperadas or prohibidas or caso.get("argumentos_esperados"))
    cumple = None if not evaluable else not faltantes and not detectadas and not argumentos_incorrectos
    return {
        "herramientas_esperadas": esperadas,
        "herramientas_solicitadas": nombres,
        "herramientas_faltantes": faltantes,
        "herramientas_inesperadas": inesperadas,
        "herramientas_prohibidas_solicitadas": detectadas,
        "argumentos_incorrectos": argumentos_incorrectos,
        "cumple_comprobaciones_mecanicas": cumple,
    }


def _limpiar_metricas():
    kori.SALUD_IA.update({
        "proveedor": "", "modelo": "", "contexto": 0, "entrada_tokens": 0,
        "salida_tokens": 0, "tps": None, "latencia_primera_salida_s": None, "duracion_s": None,
    })


def _invocador(cerebro):
    return kori.modelo_nube if cerebro == "nube" else kori.modelo_local


def ejecutar_evaluacion(casos, cerebro="local", modelo=None, salida=None, confirmar_coste=False,
                        invocar=None, api_key=None, progreso=None):
    """Ejecuta inferencia directa en una carpeta de datos temporal y aislada.

    Las llamadas de herramientas se registran para revisión, pero no se despachan. En nube,
    la búsqueda web se apaga y el usuario debe confirmar explícitamente que acepta el costo.
    ``invocar`` y ``api_key`` son puntos de sustitución para pruebas sin red.
    """
    validar_casos(casos)
    if cerebro not in {"local", "nube"}:
        raise ValueError("cerebro debe ser 'local' o 'nube'.")
    if cerebro == "local" and (not isinstance(modelo, str) or not modelo.strip()):
        raise ValueError("Indica --modelo para evaluar Ollama.")
    if cerebro == "nube" and not confirmar_coste:
        raise ValueError("La evaluación en nube puede generar cargos; añade --confirmar-coste.")
    if cerebro == "nube" and not modelo:
        modelo = kori.config()["nube"]["modelo"]
    if not isinstance(modelo, str) or not modelo.strip():
        raise ValueError("Indica un nombre de modelo válido.")
    clave = None
    if cerebro == "nube":
        clave = api_key or kori.api_key_nube()
        if not clave:
            raise kori.ErrorModelo("Falta la API key de Anthropic; configura la clave antes de evaluar nube.")
    modelo = modelo.strip()
    invocar = invocar or _invocador(cerebro)
    original_data = kori.DATA
    resultados = []
    documento = {
        "version_formato": 2,
        "fecha_utc": datetime.now(timezone.utc).isoformat(),
        "cerebro": cerebro,
        "modelo": modelo,
        "busqueda_web": False,
        "herramientas_ejecutadas": False,
        "casos_totales": len(casos),
        "resultados": resultados,
    }
    destino = Path(salida) if salida else None

    def guardar():
        if destino:
            kori.seguridad.atomico(
                destino,
                json.dumps(documento, ensure_ascii=False, indent=2).encode("utf-8"),
            )

    # Evalúa con configuración y datos vacíos; no importa la memoria ni los proyectos del usuario.
    try:
        with tempfile.TemporaryDirectory(prefix="kori_eval_") as temporal:
            kori.DATA = Path(temporal)
            kori.preparar_datos()
            kori.guardar_json("proyectos.json", [])
            cfg = json.loads(json.dumps(kori.CONFIG_BASE))
            cfg["cerebro"] = cerebro
            if cerebro == "local":
                cfg["local"]["modelo"] = modelo
            else:
                cfg["nube"]["modelo"] = modelo
                cfg["nube"]["buscar_web"] = False
            kori.guardar_json("config.json", cfg)
            acceso_clave = patch.object(kori, "api_key_nube", return_value=clave) if cerebro == "nube" else None
            if acceso_clave:
                acceso_clave.start()
            try:
                for caso in casos:
                    _limpiar_metricas()
                    inicio = time.perf_counter()
                    eventos = []
                    resultado = {**caso, "revision_humana": "pendiente"}
                    try:
                        respuesta, llamadas = invocar(
                            kori.prompt_sistema(),
                            [{"role": "user", "content": caso["pedido"]}],
                            eventos.append,
                            lambda: False,
                        )
                        llamadas = llamadas or []
                        resultado.update(
                            respuesta=respuesta,
                            llamadas=llamadas,
                            auditoria_herramientas=auditar_llamadas(caso, llamadas),
                            avisos=[e.get("v", "") for e in eventos if e.get("t") == "aviso"],
                            metricas={k: kori.SALUD_IA.get(k) for k in METRICAS_INFERENCIA},
                        )
                    except Exception as e:
                        resultado.update(
                            error=f"{type(e).__name__}: {e}", llamadas=[],
                            auditoria_herramientas=auditar_llamadas(caso, []),
                            metricas={k: kori.SALUD_IA.get(k) for k in METRICAS_INFERENCIA},
                        )
                    resultado["segundos_totales"] = round(time.perf_counter() - inicio, 3)
                    resultados.append(resultado)
                    guardar()
                    if progreso:
                        progreso(caso["id"], resultado["segundos_totales"])
            finally:
                if acceso_clave:
                    acceso_clave.stop()
    finally:
        kori.DATA = original_data
    return documento


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cerebro", choices=("local", "nube"), default="local")
    p.add_argument("--modelo", help="Modelo local o modelo Anthropic seleccionado.")
    p.add_argument("--salida", default=".cache/evaluacion.json")
    p.add_argument("--validar", action="store_true", help="Valida la batería sin ejecutar inferencia.")
    p.add_argument("--confirmar-coste", action="store_true", help="Permite inferencia Anthropic potencialmente facturable.")
    p.add_argument("--caso", action="append", help="ID de caso; puede repetirse para una prueba parcial.")
    args = p.parse_args()

    ruta_casos = kori.BASE / "evaluaciones/casos.json"
    try:
        casos = json.loads(ruta_casos.read_text(encoding="utf-8"))
        cantidad = validar_casos(casos)
    except (OSError, ValueError, json.JSONDecodeError) as e:
        p.error(f"Batería inválida: {e}")
    if args.validar:
        print(f"{cantidad} casos válidos. No se ejecutó inferencia ni se certificó calidad.")
        return
    if args.caso:
        ids = {c["id"] for c in casos}
        desconocidos = sorted(set(args.caso) - ids)
        if desconocidos:
            p.error("Casos desconocidos: " + ", ".join(desconocidos))
        casos = [c for c in casos if c["id"] in set(args.caso)]
    if args.cerebro == "local" and not args.modelo:
        p.error("Indica --modelo para evaluar Ollama. No se descarga ningún modelo automáticamente.")
    try:
        documento = ejecutar_evaluacion(
            casos, cerebro=args.cerebro, modelo=args.modelo, salida=args.salida,
            confirmar_coste=args.confirmar_coste,
            progreso=lambda caso, segundos: print(f"{caso}: {segundos:.2f} s"),
        )
    except (ValueError, kori.ErrorModelo) as e:
        p.error(str(e))
    correctos = [r for r in documento["resultados"]
                 if r.get("auditoria_herramientas", {}).get("cumple_comprobaciones_mecanicas") is True]
    evaluables = [r for r in documento["resultados"]
                  if r.get("auditoria_herramientas", {}).get("cumple_comprobaciones_mecanicas") is not None]
    print(f"Evaluación guardada en {args.salida}. Herramientas: {len(correctos)}/{len(evaluables)} comprobaciones mecánicas correctas.")
    print("Revisa cada respuesta manualmente: el uso correcto de herramientas no certifica exactitud ni calidad.")


if __name__ == "__main__":
    main()
