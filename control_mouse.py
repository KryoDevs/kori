"""Movimiento manual optativo del puntero: un paso, sin clics ni teclado.

La cuenta regresiva y el estado viven en el servidor, no en el navegador.
No constituye un sandbox ni automatización visual de ventanas.
"""
from __future__ import annotations

import ctypes
import os
import secrets
import threading
import time

ESPERA = 5
VIGENCIA = 30


class MouseWindows:
    def __init__(self):
        if os.name != 'nt':
            raise ValueError('El movimiento manual solo está disponible en Windows.')
        self.user32 = ctypes.WinDLL('user32', use_last_error=True)
        self.user32.GetSystemMetrics.argtypes = [ctypes.c_int]
        self.user32.GetSystemMetrics.restype = ctypes.c_int
        self.user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
        self.user32.GetAsyncKeyState.restype = ctypes.c_short
        self.user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
        self.user32.SetCursorPos.restype = ctypes.c_int

    def limites(self):
        # Escritorio virtual Windows: origen y tamaño pueden incluir coordenadas negativas.
        valores = tuple(self.user32.GetSystemMetrics(i) for i in (76, 77, 78, 79))
        if valores[2] <= 0 or valores[3] <= 0:
            raise ValueError('No se pudo consultar el escritorio virtual de Windows.')
        return valores

    def botones_pulsados(self):
        return any(self.user32.GetAsyncKeyState(vk) & 0x8000 for vk in (1, 2, 4, 5, 6))

    def mover(self, x, y):
        if not self.user32.SetCursorPos(x, y):
            raise ValueError('Windows no pudo mover el puntero. No se intentó ninguna otra acción.')


class ControlMouse:
    def __init__(self, fabrica=MouseWindows, espera=ESPERA, vigencia=VIGENCIA):
        self.fabrica = fabrica
        self.espera = espera
        self.vigencia = vigencia
        self.lock = threading.Lock()
        self.plan = None

    @staticmethod
    def _validar_punto(x, y, limites):
        if type(x) is not int or type(y) is not int:
            raise ValueError('Las coordenadas deben ser números enteros.')
        izquierda, arriba, ancho, alto = limites
        if not (izquierda <= x < izquierda + ancho and arriba <= y < arriba + alto):
            raise ValueError('El punto está fuera de los límites del escritorio virtual.')

    def preparar(self, x, y, permitido):
        permitido()
        with self.lock:
            if self.plan and self.plan['estado'] == 'preparado' and time.monotonic() >= self.plan['limite']:
                self.plan = None
            if self.plan:
                raise ValueError('Ya hay una operación de puntero pendiente. Deténla primero.')
            mouse = self.fabrica()
            limites = mouse.limites()
            self._validar_punto(x, y, limites)
            token = secrets.token_urlsafe(24)
            self.plan = {'token': token, 'x': x, 'y': y, 'limites': limites,
                         'limite': time.monotonic() + self.vigencia,
                         'estado': 'preparado', 'cancelar': threading.Event(), 'mouse': mouse}
            return {'id': token, 'x': x, 'y': y, 'limites': limites,
                    'espera_segundos': self.espera, 'vigencia_segundos': self.vigencia}

    def ejecutar(self, token, confirmar, permitido):
        if confirmar is not True or not isinstance(token, str) or not token.isascii():
            raise ValueError('Se requiere una aprobación explícita de la vista previa.')
        with self.lock:
            plan = self.plan
            if not plan or not secrets.compare_digest(plan['token'], token) or plan['estado'] != 'preparado':
                raise ValueError('La vista previa ya no está disponible o ya fue utilizada.')
            if time.monotonic() >= plan['limite']:
                self.plan = None
                raise ValueError('La vista previa caducó. Prepara una nueva.')
            try:
                permitido()
            except Exception:
                self.plan = None
                raise
            plan['estado'] = 'esperando'
        try:
            if plan['cancelar'].wait(self.espera):
                return {'estado': 'cancelado'}
            # La parada y el inicio del movimiento se serializan bajo el mismo lock.
            with self.lock:
                if self.plan is not plan or plan['cancelar'].is_set():
                    return {'estado': 'cancelado'}
                if time.monotonic() >= plan['limite']:
                    raise ValueError('La vista previa caducó. Prepara una nueva.')
                permitido()
                mouse = plan['mouse']
                if mouse.limites() != plan['limites']:
                    raise ValueError('La configuración de pantallas cambió; prepara una vista previa nueva.')
                self._validar_punto(plan['x'], plan['y'], plan['limites'])
                if mouse.botones_pulsados():
                    raise ValueError('Suelta los botones del ratón para evitar un arrastre y vuelve a intentarlo.')
                mouse.mover(plan['x'], plan['y'])
                return {'estado': 'movimiento_solicitado', 'x': plan['x'], 'y': plan['y']}
        finally:
            with self.lock:
                if self.plan is plan:
                    self.plan = None

    def cancelar(self, token):
        with self.lock:
            plan = self.plan
            if not isinstance(token, str) or not token.isascii() or not plan or not secrets.compare_digest(plan['token'], token):
                return {'cancelado': False}
            self.plan = None
            plan['cancelar'].set()
            return {'cancelado': True}

    def cancelar_todos(self):
        with self.lock:
            plan = self.plan
            self.plan = None
            if plan:
                plan['cancelar'].set()


control = ControlMouse()
