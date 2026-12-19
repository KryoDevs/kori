#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Puente HTTP local usado por la aplicación instalable de Kori."""
import http.client
import json
import threading

import kori

class PuenteKori:
    """Servidor local privado compartido por la app nativa y el núcleo existente."""

    def __init__(self):
        kori.preparar_datos()
        kori.preparar_log()
        kori.PERMITIR_REMOTO = False
        kori.CONV = kori.Conversacion()
        puerto = int(kori.config().get("puerto") or 8765)
        try:
            servidor = kori.ServidorKori(("127.0.0.1", puerto), kori.Manejador)
        except OSError as exc:
            raise RuntimeError(f"El puerto local {puerto} está ocupado. Cierra otra instancia de Kori y vuelve a intentarlo.") from exc
        servidor.daemon_threads = True
        self.servidor = servidor
        self.puerto = servidor.server_address[1]
        kori.SERVIDOR = servidor
        self.hilo = threading.Thread(target=servidor.serve_forever, name="kori-api-local", daemon=True)
        self.hilo.start()
        self._cerrado = False
        self._lock_cierre = threading.Lock()
        cfg = kori.config()
        if not cfg.get("preguntar_modelo", True):
            kori.ELECCION["hecha"] = True
            if cfg.get("cerebro") == "local":
                threading.Thread(target=kori.precalentar, daemon=True, name="kori-precalentar").start()
        else:
            threading.Thread(target=kori.despertar_ollama, daemon=True, name="kori-ollama").start()

    def solicitud(self, metodo: str, ruta: str, cuerpo=None, stream=False):
        conexion = http.client.HTTPConnection("127.0.0.1", self.puerto, timeout=300 if stream else 15)
        datos = None if cuerpo is None else json.dumps(cuerpo, ensure_ascii=False).encode("utf-8")
        cabeceras = {"X-Kori-Token": kori.TOKEN}
        if datos is not None:
            cabeceras["Content-Type"] = "application/json; charset=utf-8"
        conservar_abierta = False
        try:
            conexion.request(metodo, ruta, body=datos, headers=cabeceras)
            respuesta = conexion.getresponse()
            if stream:
                if respuesta.status != 200:
                    cuerpo_error = respuesta.read().decode("utf-8", "replace")
                    try:
                        detalle = json.loads(cuerpo_error).get("error", f"Error {respuesta.status}")
                    except (ValueError, AttributeError):
                        detalle = f"Error {respuesta.status}: {cuerpo_error[:500]}"
                    raise RuntimeError(detalle)
                conservar_abierta = True
                return conexion, respuesta
            bruto = respuesta.read()
        finally:
            if not conservar_abierta:
                conexion.close()
        try:
            valor = json.loads(bruto.decode("utf-8")) if bruto else {}
        except ValueError:
            valor = {}
        if respuesta.status >= 400:
            raise RuntimeError(valor.get("error", f"Error {respuesta.status}"))
        return valor

    def cerrar(self):
        with self._lock_cierre:
            if self._cerrado:
                return
            self._cerrado = True
        if kori.CONV:
            kori.CONV.detener.set()
            for pendiente in list(kori.CONV.pendientes.values()):
                pendiente["aprobado"] = False
                pendiente["evento"].set()
        self.servidor.shutdown()
        self.servidor.server_close()


