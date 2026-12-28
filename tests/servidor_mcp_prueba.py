#!/usr/bin/env python3
"""Servidor MCP de prueba por stdio (NDJSON): plantilla mínima del protocolo.

Herramientas: eco (devuelve el texto), suma (a + b), rompe (resultado
isError) y lento (duerme 60 s, para probar el timeout del cliente).
Un nombre de herramienta desconocido responde con error JSON-RPC.
"""
import json
import sys
import time

HERRAMIENTAS = [
    {"name": "eco", "description": "Devuelve el texto recibido.",
     "inputSchema": {"type": "object", "properties": {"texto": {"type": "string"}},
                     "required": ["texto"]}},
    {"name": "suma", "description": "Suma dos enteros.",
     "inputSchema": {"type": "object",
                     "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}},
                     "required": ["a", "b"]}},
    {"name": "rompe", "description": "Falla a propósito con isError.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "lento", "description": "Duerme 60 s antes de responder.",
     "inputSchema": {"type": "object", "properties": {}}},
]


def responder(mensaje):
    ident = mensaje.get("id")
    metodo = mensaje.get("method", "")
    if ident is None:
        return  # notificación: no se responde
    if metodo == "initialize":
        salida = {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}},
                  "serverInfo": {"name": "kori-prueba", "version": "0.0.1"}}
    elif metodo == "tools/list":
        salida = {"tools": HERRAMIENTAS}
    elif metodo == "tools/call":
        nombre = (mensaje.get("params") or {}).get("name", "")
        args = (mensaje.get("params") or {}).get("arguments") or {}
        if nombre not in {h["name"] for h in HERRAMIENTAS}:
            escribir({"jsonrpc": "2.0", "id": ident, "error": {"code": -32602,
                     "message": f"Herramienta desconocida: {nombre}"}})
            return
        if nombre == "eco":
            salida = {"content": [{"type": "text", "text": str(args.get("texto", ""))}],
                      "isError": False}
        elif nombre == "suma":
            salida = {"content": [{"type": "text", "text": str(int(args.get("a", 0)) + int(args.get("b", 0)))}],
                      "isError": False}
        elif nombre == "rompe":
            salida = {"content": [{"type": "text", "text": "Fallo a propósito de la prueba."}],
                      "isError": True}
        else:  # lento
            time.sleep(60)
            salida = {"content": [{"type": "text", "text": "demasiado tarde"}], "isError": False}
    else:
        escribir({"jsonrpc": "2.0", "id": ident, "error": {"code": -32601,
                 "message": f"Método no soportado: {metodo}"}})
        return
    escribir({"jsonrpc": "2.0", "id": ident, "result": salida})


def escribir(objeto):
    sys.stdout.buffer.write((json.dumps(objeto, ensure_ascii=False,
                                        separators=(",", ":")) + "\n").encode("utf-8"))
    sys.stdout.buffer.flush()


def main():
    for linea in sys.stdin.buffer:
        linea = linea.strip()
        if not linea:
            continue
        try:
            mensaje = json.loads(linea.decode("utf-8"))
        except (ValueError, UnicodeError):
            continue
        if isinstance(mensaje, dict):
            responder(mensaje)


if __name__ == "__main__":
    main()
