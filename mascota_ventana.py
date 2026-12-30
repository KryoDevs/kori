"""Control de la mascota de escritorio de la ventana instalada.

El controlador solo expone acciones de ventanas y estados prefijados: no abre
archivos ni ejecuta comandos. El backend y el historial siguen en Kori.
"""
from __future__ import annotations

import json
import threading


class ControlMascota:
    ESTADOS = frozenset({'lista', 'pensando', 'respondiendo', 'aprobacion', 'error', 'descanso'})

    def __init__(self):
        self.principal = None
        self.mascota = None
        self.visible = False
        self._lock = threading.RLock()

    def configurar(self, principal, mascota):
        self.principal = principal
        self.mascota = mascota
        self.visible = mascota is not None

    def estado(self):
        with self._lock:
            return {'disponible': self.mascota is not None, 'visible': self.visible}

    def alternar(self):
        with self._lock:
            if self.mascota is None:
                return self.estado()
            if self.visible:
                self.mascota.hide()
            else:
                self.mascota.show()
            self.visible = not self.visible
            return self.estado()

    def ocultar(self):
        with self._lock:
            if self.mascota is not None and self.visible:
                self.mascota.hide()
                self.visible = False
            estado = self.estado()
        if self.principal is not None:
            try:
                self.principal.evaluate_js(
                    "window.dispatchEvent(new CustomEvent('kori:mascota-nativa', {detail: "
                    + json.dumps(estado) + "}))"
                )
            except Exception:
                pass  # La ventana principal puede estar cerrándose.
        return estado

    def abrir_chat(self):
        if self.principal is not None:
            self.principal.show()
            self.principal.restore()
        return True

    def actualizar_estado(self, estado):
        if not isinstance(estado, str) or estado not in self.ESTADOS or self.mascota is None:
            return False
        try:
            self.mascota.evaluate_js('window.koriActualizarEstado && window.koriActualizarEstado('
                                     + json.dumps(estado) + ')')
            return True
        except Exception:
            return False  # La mascota puede no haber terminado de cargar o estar cerrándose.

    def aviso(self, texto):
        """Aviso proactivo en la burbuja de la mascota; sin foco ni filas nuevas."""
        if self.mascota is None:
            return False
        try:
            self.mascota.evaluate_js('window.koriMascotaAviso && window.koriMascotaAviso('
                                     + json.dumps(str(texto or "")[:160]) + ')')
            return True
        except Exception:
            return False  # la mascota puede estar cerrándose

    def cerrar(self):
        with self._lock:
            mascota, self.mascota = self.mascota, None
            self.visible = False
        if mascota is not None:
            try:
                mascota.destroy()
            except Exception:
                pass


class ApiMascota:
    """Única API de pywebview compartida por las dos ventanas locales."""
    def __init__(self, control):
        self._control = control

    def mascota_estado(self):
        return self._control.estado()

    def mascota_alternar(self):
        return self._control.alternar()

    def mascota_ocultar(self):
        return self._control.ocultar()

    def mascota_abrir_chat(self):
        return self._control.abrir_chat()

    def mascota_actualizar_estado(self, estado):
        return self._control.actualizar_estado(estado)

    def mascota_aviso(self, texto):
        return self._control.aviso(texto)
