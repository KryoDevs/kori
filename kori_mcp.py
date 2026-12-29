#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Kori como servidor MCP de LECTURA para clientes externos (Cline, Open WebUI, Codex…).

ARREGLADO en este ciclo: la versión anterior importaba `mcp.server.mcpserver`
(un SDK que el proyecto no tiene) y no podía arrancar. Esta versión habla el
protocolo por sí misma, igual que tests/servidor_mcp_prueba.py: JSON-RPC 2.0
sobre stdio, mensajes NDJSON, sin dependencias.

Regla de seguridad declarada: **solo lectura**. Un cliente MCP externo no pasa
por la interfaz de aprobaciones de Kori (perfiles, fichas, confirmaciones), así
que este servidor SOLO expone consultas (estado, memoria, notas, tareas,
proyectos, bitácora, Spotify). Escribir o ejecutar sigue siendo cosa del chat
de Kori, donde cada acción pide permiso y queda en la bitácora.

Uso: `python kori_mcp.py` y apunta tu cliente MCP a este comando.
"""
import json
import sys

import bitacora
import kori
from version import VERSION


def _estado(_):
    cfg = kori.config()
    spotify = kori.spotify_ahora()
    return json.dumps({"version": VERSION, "usuario": cfg.get("usuario", ""),
                       "perfil": cfg.get("permisos", "desarrollo"),
                       "sin_internet": bool(cfg.get("sin_internet")),
                       "spotify_conectado": bool(spotify.get("conectado")),
                       "datos": str(kori.DATA)}, ensure_ascii=False)


def _spotify(_):
    return json.dumps(kori.spotify_ahora(), ensure_ascii=False)


def _bitacora(_):
    return json.dumps(bitacora.resumen(kori.ruta_bitacora()), ensure_ascii=False)


def _texto(fn, args):
    """Ejecuta un handler de Kori y devuelve SIEMPRE una cadena plana."""
    try:
        salida = fn(args or {})
        return salida if isinstance(salida, str) else json.dumps(salida, ensure_ascii=False)
    except Exception as e:
        raise RuntimeError(str(e)[:500]) from None


HERRAMIENTAS = [
    {"name": "kori_estado",
     "description": "Estado de esta Kori: versión, perfil, Spotify y carpeta de datos.",
     "schema": {"type": "object", "properties": {}},
     "fn": _estado},
    {"name": "kori_memoria_buscar",
     "description": "Busca en la memoria de Kori. Args: consulta (obligatoria).",
     "schema": {"type": "object", "properties": {"consulta": {"type": "string"}},
                "required": ["consulta"]},
     "fn": lambda a: kori.h_buscar_memoria({"consulta": str(a.get("consulta") or "")})},
    {"name": "kori_notas_leer",
     "description": "Lee las notas guardadas. Args: proyecto (opcional, id del proyecto).",
     "schema": {"type": "object", "properties": {"proyecto": {"type": "string"}}},
     "fn": lambda a: kori.h_leer_notas({"proyecto": str(a.get("proyecto") or "")})},
    {"name": "kori_tareas_listar",
     "description": "Lista las tareas pendientes y completadas.",
     "schema": {"type": "object", "properties": {}},
     "fn": lambda a: kori.h_listar_tareas({})},
    {"name": "kori_proyectos_listar",
     "description": "Lista los espacios de trabajo registrados.",
     "schema": {"type": "object", "properties": {}},
     "fn": lambda a: kori.h_listar_proyectos({})},
    {"name": "kori_bitacora_resumen",
     "description": "Resumen de la bitácora verificable: eventos por acción.",
     "schema": {"type": "object", "properties": {}},
     "fn": _bitacora},
    {"name": "kori_spotify_estado",
     "description": "Estado de Spotify: conexión y pista en reproducción.",
     "schema": {"type": "object", "properties": {}},
     "fn": _spotify},
]

CATALOGO = [{"name": h["name"], "description": h["description"], "inputSchema": h["schema"]}
            for h in HERRAMIENTAS]


def responder(mensaje):
    ident = mensaje.get("id")
    metodo = mensaje.get("method", "")
    if ident is None:
        return None  # notificación: nada que responder
    if metodo == "initialize":
        return {"jsonrpc": "2.0", "id": ident, "result": {
            "protocolVersion": "2024-11-05",
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "kori", "version": VERSION}}}
    if metodo == "tools/list":
        return {"jsonrpc": "2.0", "id": ident, "result": {"tools": CATALOGO}}
    if metodo == "tools/call":
        nombre = str((mensaje.get("params") or {}).get("name") or "")
        args = ((mensaje.get("params") or {}).get("arguments") or {})
        herramienta = next((h for h in HERRAMIENTAS if h["name"] == nombre), None)
        if not herramienta:
            return {"jsonrpc": "2.0", "id": ident, "error":
                    {"code": -32602, "message": f"Herramienta desconocida: {nombre}"}}
        try:
            texto = _texto(herramienta["fn"], args)
            return {"jsonrpc": "2.0", "id": ident, "result":
                    {"content": [{"type": "text", "text": texto[:20000]}], "isError": False}}
        except RuntimeError as e:
            return {"jsonrpc": "2.0", "id": ident, "result":
                    {"content": [{"type": "text", "text": f"Error: {e}"}], "isError": True}}
    return {"jsonrpc": "2.0", "id": ident, "error":
            {"code": -32601, "message": f"Método no soportado: {metodo}"}}


def main():
    # Protocolo en UTF-8 SIEMPRE, sin importar la codificación local del SO.
    for corriente in (sys.stdin, sys.stdout):
        try:
            corriente.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError):
            pass
    kori.preparar_datos()
    for linea in sys.stdin:
        try:
            mensaje = json.loads(linea)
        except ValueError:
            continue
        respuesta = responder(mensaje)
        if respuesta is not None:
            sys.stdout.write(json.dumps(respuesta, ensure_ascii=True) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
