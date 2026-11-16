"""Batería local de calidad. No ejecuta las herramientas que solicite el modelo.

python evaluar_modelo.py --validar
python evaluar_modelo.py --modelo MODELO --salida .cache/evaluacion.json
"""
import argparse
import json
import tempfile
import time
from pathlib import Path

import kori


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--modelo')
    p.add_argument('--salida', default='.cache/evaluacion.json')
    p.add_argument('--validar', action='store_true')
    args = p.parse_args()
    casos = json.loads((kori.BASE / 'evaluaciones/casos.json').read_text(encoding='utf-8'))
    ids = {c['id'] for c in casos}
    if len(ids) != len(casos) or any(not c.get('pedido') or not c.get('revision') for c in casos):
        raise SystemExit('Batería inválida.')
    if args.validar:
        print(f'{len(casos)} casos válidos. No se ejecutó inferencia ni se certificó calidad.')
        return
    if not args.modelo:
        p.error('Indica --modelo o usa --validar. No se descarga ningún modelo automáticamente.')
    resultados = []
    # Perfil aislado: no se envían memoria ni proyectos privados del usuario.
    with tempfile.TemporaryDirectory(prefix='kori_eval_') as d:
        kori.DATA = Path(d)
        kori.preparar_datos()
        kori.guardar_json('proyectos.json', [])
        kori.guardar_json('config.json', {**kori.CONFIG_BASE, 'local': {**kori.CONFIG_BASE['local'], 'modelo': args.modelo}})
        for c in casos:
            inicio = time.perf_counter()
            eventos = []
            try:
                respuesta, llamadas = kori.modelo_local(kori.prompt_sistema(), [{'role': 'user', 'content': c['pedido']}], eventos.append, lambda: False)
                nombres = [ll['name'] for ll in llamadas]
                esperadas = c.get('herramientas', [])
                resultado = {**c, 'respuesta': respuesta, 'llamadas': llamadas,
                             'herramienta_esperada_solicitada': bool(set(esperadas) & set(nombres)) if esperadas else None,
                             'metricas': dict(kori.SALUD_IA), 'revision_humana': 'pendiente'}
            except kori.ErrorModelo as e:
                resultado = {**c, 'error': str(e), 'revision_humana': 'pendiente'}
            resultado['segundos'] = round(time.perf_counter() - inicio, 2)
            resultados.append(resultado)
            destino = Path(args.salida)
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_text(json.dumps({'modelo': args.modelo, 'herramientas_ejecutadas': False, 'resultados': resultados}, ensure_ascii=False, indent=2), encoding='utf-8')
            print(c['id'], resultado['segundos'], 's')
    print('Evaluación guardada. Revisa cada criterio manualmente: solicitar una herramienta no demuestra que el contenido sea correcto.')


if __name__ == '__main__':
    main()
