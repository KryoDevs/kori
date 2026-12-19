#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Interfaz de escritorio nativa y mascota flotante de Kori para Windows."""
from __future__ import annotations

import base64
import json
import math
import queue
import re
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk
from pathlib import Path

try:
    from PIL import Image, ImageTk
except ImportError as exc:  # pragma: no cover - se muestra un mensaje al usuario
    raise SystemExit("Falta Pillow. Instala las dependencias de escritorio con: python -m pip install -r requirements-desktop.txt") from exc

import kori
from desktop_bridge import PuenteKori


class MascotaKori:
    # Tk en Windows usa transparencia por clave de color, no alfa por píxel.
    FONDO = "#fe00fe"
    UMBRAL_ALFA_MASCOTA = 112
    PALETAS = {
        "claro": {
            "fondo": "#f3efe9", "panel": "#e8e1d7", "superficie": "#fbf9f6",
            "borde": "#cec3b4", "texto": "#1e1a18", "muted": "#5d524a",
            "cobre": "#c5521b", "cobre_hover": "#a63e11", "petroleo": "#0f5b67",
            "verde": "#256453", "ambar": "#8f530a", "peligro": "#a3271b",
            "entrada": "#fbf9f6", "terminal": "#12100f", "usuario": "#e8e1d7",
            "asistente": "#fbf9f6", "sobre_acento": "#fbf9f6",
        },
        "oscuro": {
            "fondo": "#141210", "panel": "#1d1917", "superficie": "#25201d",
            "borde": "#3d352f", "texto": "#f2ece4", "muted": "#b8aba0",
            "cobre": "#f08643", "cobre_hover": "#f59a60", "petroleo": "#6ec2cb",
            "verde": "#65c2a3", "ambar": "#e6a23c", "peligro": "#f0806f",
            "entrada": "#100e0d", "terminal": "#0a0908", "usuario": "#30231c",
            "asistente": "#201d1a", "sobre_acento": "#141210",
        },
    }

    def __init__(self, root: tk.Tk, puente: PuenteKori):
        self.root = root
        self.puente = puente
        apariencia = kori.leer_json("apariencia_escritorio.json", {})
        self.tema_oscuro = bool(apariencia.get("oscuro", False)) if isinstance(apariencia, dict) else False
        self.PALETA = self.PALETAS["oscuro" if self.tema_oscuro else "claro"]
        self.cola = queue.Queue()
        self.ventana_chat = None
        self.chat = None
        self.entrada = None
        self.estado = None
        self.estado_proveedor = None
        self.boton_reintentar = None
        self.boton_nueva = None
        self.boton_copiar = None
        self.boton_respaldos = None
        self.boton_tema = None
        self.selector = None
        self.selector_proyecto = None
        self.selector_modelo = None
        self.proyectos = []
        self.proyectos_por_etiqueta = {}
        self.estado_info = {}
        self.adjuntos_pendientes = []
        self.boton_adjuntar = None
        self.boton_biblioteca = None
        self.marco_adjuntos = None
        self.ventana_modelos = None
        self.modelo_local_combo = None
        self.estado_modelos_locales = None
        self.progreso_modelos_locales = None
        self.boton_descargar_local = None
        self.boton_cancelar_descarga = None
        self.entrada_modelo_local = None
        self.etiqueta_capacidad_modelo = None
        self.modelos_locales_datos = []
        self.ventana_biblioteca = None
        self.arbol_biblioteca = None
        self.estado_biblioteca = None
        self.resultados_biblioteca = None
        self.entrada_busqueda_biblioteca = None
        self.ventana_respaldos = None
        self.arbol_respaldos = None
        self.estado_respaldos = None
        self.boton_restaurar_respaldo = None
        self.respaldos_por_id = {}
        self.descarga_local_activa = False
        self.boton_enviar = None
        self.boton_detener = None
        self.acciones = None
        self.panel_actividad = None
        self.fila_actividad = None
        self.lista_actividad = None
        self.progreso_actividad = None
        self.etiqueta_actividad = None
        self._actividad_base = ""
        self._inicio_turno = 0.0
        self._temporizador_actividad = None
        self._actividad_animando = False
        self._buffer_respuesta = ""
        self._temporizador_buffer = None
        self.actividades = {}
        self.orden_actividades = []
        self.bienvenida = None
        self.cargando = False
        self.cargando_historial = False
        self.cambiando_proyecto = False
        self.inicializado = False
        self.conversacion_id = ""
        self.titulos_historial = {}
        self.aprobaciones = {}
        self._imagen_pet = None
        self._imagen_sueno = None
        self._imagen_cabeza = None
        self._imagen_bienvenida = None
        self._arrastre = None
        self.estado_mascota = "lista"
        self.descanso_manual = False
        self.animacion_pausada = False
        self._fase_animacion = time.monotonic()
        self._posicion_pet_base = 0.35
        self._temporizador_pet = None
        self._usa_clave_transparencia = True
        preferencias = kori.leer_json("mascota_escritorio.json", {})
        self.mascota_visible = preferencias.get("visible", True) is not False if isinstance(preferencias, dict) else True
        self.boton_mascota = None
        self._crear_mascota()
        if not self.mascota_visible:
            self.pet.withdraw()
            self._programar_animacion(0)
            self.abrir_chat()
        self._procesar_cola()
        self.root.protocol("WM_DELETE_WINDOW", self.salir)

    def _crear_mascota(self):
        self.pet = tk.Toplevel(self.root)
        self.pet.title("Kori")
        self.pet.overrideredirect(True)
        self.pet.attributes("-topmost", True)
        self.pet.configure(bg=self.FONDO)
        try:
            self.pet.attributes("-transparentcolor", self.FONDO)
        except tk.TclError:
            # La alternativa de Tk no permite transparencia selectiva. Usa una
            # superficie del tema para evitar que el color de clave quede expuesto.
            self._usa_clave_transparencia = False
            self.pet.configure(bg=self.PALETA["panel"])
            try:
                self.pet.attributes("-alpha", 1.0)
            except tk.TclError:
                pass
        posicion = kori.leer_json("mascota_escritorio.json", {})
        try:
            x = int(posicion.get("x", 80))
            y = int(posicion.get("y", 180))
        except (AttributeError, TypeError, ValueError):
            x, y = 80, 180
        x = max(0, min(x, max(0, self.pet.winfo_screenwidth() - 192)))
        y = max(0, min(y, max(0, self.pet.winfo_screenheight() - 248)))
        self.pet.geometry(f"192x248+{x}+{y}")
        carpeta_img = Path(kori.STATIC) / "img"
        normal = self._preparar_sprite(carpeta_img / "kori.webp", (160, 160))
        dormir = self._preparar_sprite(carpeta_img / "kori-dormido.webp", (160, 160))
        self._imagen_pet = ImageTk.PhotoImage(normal)
        self._imagen_sueno = ImageTk.PhotoImage(dormir)
        self.pet_icono = tk.Label(self.pet, image=self._imagen_pet, bg=self._fondo_mascota(), cursor="hand2", bd=0)
        self.pet_icono.place(relx=0.5, rely=self._posicion_pet_base, anchor="center")
        self.pet_nombre = tk.Label(self.pet, text="Kori", fg=self.PALETA["texto"], bg=self.PALETA["superficie"], padx=13, pady=3,
                                   font=("Segoe UI", 9, "bold"), cursor="hand2")
        self.pet_nombre.place(relx=0.5, rely=0.72, anchor="center")
        p = self.PALETA
        self.pet_toolbar = tk.Canvas(self.pet, width=160, height=44, bg=self._fondo_mascota(),
                                     highlightthickness=0, bd=0)
        pastilla = "#211d1a" if self.tema_oscuro else "#26221f"
        borde = "#3d352f" if self.tema_oscuro else "#3c342f"
        self.pet_toolbar.create_polygon(
            14, 0, 146, 0, 160, 14, 160, 30, 146, 44, 14, 44, 0, 30, 0, 14,
            smooth=True, splinesteps=24, fill=pastilla, outline=borde, width=1)
        self.pet_toolbar.place(relx=0.5, rely=0.89, anchor="center")
        botones_mascota = (
            ("✎", self.abrir_chat),
            ("▤", self.abrir_biblioteca),
            ("⌄", lambda: self._menu_mascota(None)),
        )
        for centro, (icono, accion) in zip((32, 80, 128), botones_mascota):
            boton = tk.Button(self.pet_toolbar, text=icono, command=accion, cursor="hand2", bd=0,
                              relief="flat", bg=pastilla, fg=p["texto"],
                              activebackground=("#342d28" if self.tema_oscuro else "#3a3430"),
                              activeforeground=p["texto"], font=("Segoe UI Symbol", 14),
                              width=2, height=1, takefocus=False)
            boton.place(x=centro, y=22, anchor="center")
            boton.bind("<Enter>", lambda _e, w=boton, color=("#342d28" if self.tema_oscuro else "#3a3430"): w.configure(bg=color))
            boton.bind("<Leave>", lambda _e, w=boton, color=pastilla: w.configure(bg=color))
            boton.bind("<Button-3>", self._menu_mascota)
            boton.configure(takefocus=False)
        self._actualizar_estado_mascota("lista")
        for objeto in (self.pet_icono, self.pet_nombre):
            objeto.bind("<Button-1>", self._iniciar_arrastre)
            objeto.bind("<B1-Motion>", self._mover_arrastre)
            objeto.bind("<ButtonRelease-1>", self._guardar_posicion)
            objeto.bind("<Double-Button-1>", lambda _e: self.abrir_chat())
            objeto.bind("<Button-3>", self._menu_mascota)
        self.pet.bind("<Button-3>", self._menu_mascota)
        self._programar_animacion(80)

    @classmethod
    def _preparar_sprite(cls, ruta, tamano):
        """Reduce el alfa a una máscara nítida compatible con la clave de Tk."""
        with Image.open(ruta) as origen:
            imagen = origen.convert("RGBA")
        imagen.thumbnail(tamano, Image.Resampling.LANCZOS)
        pixeles = imagen.load()
        ancho, alto = imagen.size
        color_clave = (254, 0, 254)
        for y in range(alto):
            for x in range(ancho):
                rojo, verde, azul, alfa = pixeles[x, y]
                if alfa < cls.UMBRAL_ALFA_MASCOTA:
                    pixeles[x, y] = (*color_clave, 0)
                else:
                    # Evita que un píxel opaco de la ilustración coincida con
                    # la clave y se vuelva transparente por accidente.
                    if (rojo, verde, azul) == color_clave:
                        rojo = 253
                    pixeles[x, y] = (rojo, verde, azul, 255)
        return imagen

    def _fondo_mascota(self):
        return self.FONDO if self._usa_clave_transparencia else self.PALETA["panel"]

    def _iniciar_arrastre(self, evento):
        self._arrastre = (evento.x_root, evento.y_root, self.pet.winfo_x(), self.pet.winfo_y())

    def _mover_arrastre(self, evento):
        if not self._arrastre:
            return
        x0, y0, px, py = self._arrastre
        x = max(0, min(px + evento.x_root - x0, max(0, self.pet.winfo_screenwidth() - 192)))
        y = max(0, min(py + evento.y_root - y0, max(0, self.pet.winfo_screenheight() - 248)))
        self.pet.geometry(f"+{x}+{y}")

    def _guardar_posicion(self, _evento=None):
        self._arrastre = None
        try:
            kori.guardar_json("mascota_escritorio.json", {"x": self.pet.winfo_x(), "y": self.pet.winfo_y(),
                                                        "visible": self.mascota_visible})
        except OSError:
            pass

    def alternar_visibilidad_mascota(self):
        """Oculta la mascota sin cerrar el chat; la preferencia se conserva."""
        self.mascota_visible = not self.mascota_visible
        if self.mascota_visible:
            self.pet.deiconify()
            self._programar_animacion(80)
        else:
            self.abrir_chat()  # Mantener una vía visible para volver a activarla.
            self.pet.withdraw()
            self._programar_animacion(0)
        if self.boton_mascota:
            self.boton_mascota.configure(text="Ocultar mascota" if self.mascota_visible else "Mostrar mascota")
        self._guardar_posicion()

    def _cerrar_chat(self):
        if self.mascota_visible:
            self.ventana_chat.withdraw()
        else:
            self.salir()

    def _animar_pet(self):
        self._temporizador_pet = None
        if not self.pet.winfo_exists() or not self.pet_icono.winfo_exists():
            return
        if self.descanso_manual:
            self.pet_icono.configure(image=self._imagen_sueno)
            self.pet_icono.place_configure(rely=self._posicion_pet_base)
            return
        if self.animacion_pausada or self.estado_mascota != "lista":
            self.pet_icono.configure(image=self._imagen_pet)
            self.pet_icono.place_configure(rely=self._posicion_pet_base)
            return

        # Flotación corta y lenta: anima el sprite sin mover la ventana ni
        # interrumpir el arrastre de la mascota por la pantalla.
        self.pet_icono.configure(image=self._imagen_pet)
        fase = ((time.monotonic() - self._fase_animacion) % 4.2) / 4.2
        desplazamiento = -0.014 * (1 - math.cos(math.tau * fase)) / 2
        self.pet_icono.place_configure(rely=self._posicion_pet_base + desplazamiento)
        self._programar_animacion(80)

    def _programar_animacion(self, milisegundos):
        if self._temporizador_pet is not None:
            try:
                self.pet.after_cancel(self._temporizador_pet)
            except tk.TclError:
                pass
            self._temporizador_pet = None
        if (self.pet.winfo_exists() and self.mascota_visible and not self.animacion_pausada and not self.descanso_manual
                and self.estado_mascota == "lista"):
            self._temporizador_pet = self.pet.after(milisegundos, self._animar_pet)

    def _actualizar_estado_mascota(self, estado):
        """Muestra en la mascota el estado real del chat sin robarle el foco."""
        textos = {
            "lista": ("Kori · Lista", "superficie", "texto"),
            "pensando": ("Kori · Pensando", "cobre", "sobre_acento"),
            "respondiendo": ("Kori · Responde", "petroleo", "sobre_acento"),
            "aprobacion": ("Kori · Te espera", "ambar", "sobre_acento"),
            "error": ("Kori · Revisa conexión", "peligro", "sobre_acento"),
            "descanso": ("Kori · Descansa", "superficie", "muted"),
        }
        if estado not in textos:
            estado = "lista"
        self.estado_mascota = estado
        if not self.pet.winfo_exists():
            return
        texto, fondo, color = textos[estado]
        if self.pet_nombre and self.pet_nombre.winfo_exists():
            self.pet_nombre.configure(text=texto, bg=self.PALETA[fondo], fg=self.PALETA[color])
        if estado != "lista" and self.pet_icono and self.pet_icono.winfo_exists():
            self.pet_icono.configure(image=self._imagen_sueno if estado == "descanso" else self._imagen_pet)
            self.pet_icono.place_configure(rely=self._posicion_pet_base)
        if estado == "lista":
            self._programar_animacion(80)
        else:
            self._programar_animacion(0)

    def alternar_descanso(self):
        self.descanso_manual = not self.descanso_manual
        if not self.descanso_manual and self.pet.winfo_exists():
            self.pet_icono.configure(image=self._imagen_pet)
        self._actualizar_estado_mascota("descanso" if self.descanso_manual else "lista")

    def alternar_animacion(self):
        self.animacion_pausada = not self.animacion_pausada
        if self.animacion_pausada:
            if self.pet_icono and self.pet_icono.winfo_exists():
                self.pet_icono.configure(image=self._imagen_sueno if self.descanso_manual else self._imagen_pet)
                self.pet_icono.place_configure(rely=self._posicion_pet_base)
            self._programar_animacion(0)
        elif self.estado_mascota == "lista" and not self.descanso_manual:
            self._fase_animacion = time.monotonic()
            self._programar_animacion(80)

    def _menu_mascota(self, evento):
        menu = tk.Menu(self.pet, tearoff=False)
        menu.add_command(label="Abrir chat de Kori", command=self.abrir_chat)
        menu.add_command(label="Biblioteca local", command=self.abrir_biblioteca)
        menu.add_command(label="Modelos locales", command=self.abrir_modelos_locales)
        menu.add_command(label="Respaldos y restauración", command=self.abrir_respaldos)
        menu.add_command(label="Ajustes de Kori", command=self.abrir_ajustes)
        menu.add_separator()
        menu.add_command(label="Despertar a Kori" if self.descanso_manual else "Poner a Kori a descansar",
                         command=self.alternar_descanso)
        menu.add_command(label="Reanudar animación" if self.animacion_pausada else "Pausar animación",
                         command=self.alternar_animacion)
        menu.add_command(label="Ocultar mascota", command=self.alternar_visibilidad_mascota)
        menu.add_separator()
        menu.add_command(label="Salir de Kori", command=self.salir)
        x = evento.x_root if evento else self.pet.winfo_rootx() + 170
        y = evento.y_root if evento else self.pet.winfo_rooty() + 220
        menu.tk_popup(x, y)

    def _crear_estilos(self):
        estilo = ttk.Style(self.root)
        estilo.theme_use("clam")
        p = self.PALETA
        estilo.configure("TFrame", background=p["fondo"])
        estilo.configure("Panel.TFrame", background=p["panel"])
        estilo.configure("BrandLine.TFrame", background=p["cobre"])
        estilo.configure("TLabel", background=p["fondo"], foreground=p["texto"], font=("Segoe UI", 10))
        estilo.configure("Panel.TLabel", background=p["panel"], foreground=p["texto"], font=("Segoe UI", 10))
        estilo.configure("Brand.TLabel", background=p["panel"], foreground=p["cobre"], font=("Segoe UI", 18, "bold"))
        estilo.configure("Muted.TLabel", foreground=p["muted"], font=("Segoe UI", 9))
        estilo.configure("Meta.TLabel", foreground=p["muted"], font=("Segoe UI", 9, "bold"))
        estilo.configure("Status.TLabel", foreground=p["verde"], font=("Segoe UI", 9, "bold"))
        estilo.configure("Info.TLabel", foreground=p["petroleo"], font=("Segoe UI", 9))
        estilo.configure("Warning.TLabel", foreground=p["ambar"], font=("Segoe UI", 9))
        estilo.configure("Panel.Muted.TLabel", background=p["panel"], foreground=p["muted"], font=("Segoe UI", 9))
        estilo.configure("Welcome.TLabel", background=p["panel"], foreground=p["cobre"],
                          font=("Segoe UI", 19, "bold"))
        estilo.configure("Panel.Status.TLabel", background=p["panel"], foreground=p["verde"], font=("Segoe UI", 9, "bold"))
        estilo.configure("Panel.Info.TLabel", background=p["panel"], foreground=p["petroleo"], font=("Segoe UI", 9))
        estilo.configure("Panel.Warning.TLabel", background=p["panel"], foreground=p["ambar"], font=("Segoe UI", 9))
        estilo.configure("TButton", font=("Segoe UI", 9, "bold"), padding=(10, 7),
                          background=p["superficie"], foreground=p["texto"], borderwidth=0)
        estilo.map("TButton", background=[("pressed", p["borde"]), ("active", p["borde"]),
                                           ("disabled", p["panel"])],
                   foreground=[("disabled", p["muted"])])
        estilo.configure("Accent.TButton", background=p["cobre"], foreground=p["sobre_acento"], padding=(14, 8))
        estilo.map("Accent.TButton", background=[("pressed", p["cobre_hover"]),
                                                   ("active", p["cobre_hover"]), ("disabled", p["borde"])],
                   foreground=[("disabled", p["muted"])])
        estilo.configure("TCombobox", fieldbackground=p["entrada"], background=p["superficie"],
                          foreground=p["texto"], arrowcolor=p["muted"], padding=(8, 6),
                          bordercolor=p["borde"], lightcolor=p["borde"], darkcolor=p["borde"])
        estilo.map("TCombobox", fieldbackground=[("readonly", p["entrada"]), ("focus", p["entrada"])],
                   foreground=[("readonly", p["texto"]), ("disabled", p["muted"])],
                   selectbackground=[("readonly", p["entrada"])],
                   selectforeground=[("readonly", p["texto"])])
        estilo.configure("TScrollbar", background=p["superficie"], troughcolor=p["fondo"],
                          bordercolor=p["fondo"], arrowcolor=p["muted"], relief="flat")
        estilo.map("TScrollbar", background=[("active", p["borde"])])
        estilo.configure("TLabelframe", background=p["panel"], bordercolor=p["borde"])
        estilo.configure("TLabelframe.Label", background=p["panel"], foreground=p["ambar"],
                          font=("Segoe UI", 9, "bold"))
        estilo.configure("Approval.TLabelframe", background=p["panel"], bordercolor=p["cobre"],
                          lightcolor=p["cobre"], darkcolor=p["cobre"])
        estilo.configure("Approval.TLabelframe.Label", background=p["panel"], foreground=p["cobre"],
                          font=("Segoe UI", 9, "bold"))
        estilo.configure("Quick.TButton", font=("Segoe UI", 9, "bold"), padding=(10, 8),
                         background=p["superficie"], foreground=p["texto"], borderwidth=1, anchor="w")
        estilo.map("Quick.TButton", background=[("pressed", p["borde"]), ("active", p["entrada"])],
                   foreground=[("disabled", p["muted"])])
        estilo.configure("Kori.Treeview", background=p["superficie"], fieldbackground=p["superficie"],
                         foreground=p["texto"], rowheight=27, borderwidth=0, font=("Segoe UI", 9))
        estilo.map("Kori.Treeview", background=[("selected", p["petroleo"])],
                   foreground=[("selected", p["sobre_acento"])])
        estilo.configure("Kori.Treeview.Heading", background=p["panel"], foreground=p["muted"],
                         font=("Segoe UI", 9, "bold"), relief="flat", padding=(8, 7))

    def _configurar_estilos_chat(self):
        if not self.chat:
            return
        p = self.PALETA
        self.chat.tag_configure("usuario_nombre", foreground=p["cobre"], font=("Segoe UI", 9, "bold"), spacing1=10)
        self.chat.tag_configure("kori_nombre", foreground=p["petroleo"], font=("Segoe UI", 9, "bold"), spacing1=10)
        self.chat.tag_configure("usuario", foreground=p["texto"], background=p["usuario"], justify="right",
                                lmargin1=120, lmargin2=120, rmargin=14, spacing1=3, spacing3=6)
        self.chat.tag_configure("kori", foreground=p["texto"], background=p["asistente"], justify="left",
                                lmargin1=10, lmargin2=10, rmargin=72, spacing1=3, spacing3=6)
        self.chat.tag_configure("sistema", foreground=p["muted"], font=("Segoe UI", 9, "italic"),
                                lmargin1=12, lmargin2=12, spacing1=4, spacing3=6)
        self.chat.tag_configure("herramienta", foreground=p["ambar"], font=("Segoe UI", 9),
                                lmargin1=12, lmargin2=12, spacing1=4, spacing3=6)
        self.chat.tag_configure("fuentes", foreground=p["petroleo"], font=("Segoe UI", 9),
                                lmargin1=12, lmargin2=12, spacing1=2, spacing3=3)
        self.chat.tag_configure("titulo_respuesta", foreground=p["cobre"], font=("Segoe UI", 12, "bold"),
                                spacing1=8, spacing3=3)
        self.chat.tag_configure("negrita", font=("Segoe UI", 10, "bold"))
        self.chat.tag_configure("cursiva", font=("Segoe UI", 10, "italic"))
        self.chat.tag_configure("codigo", foreground="#ede7df", background=p["terminal"],
                                font=("Cascadia Code", 9), lmargin1=20, lmargin2=20,
                                rmargin=16, spacing1=5, spacing3=8, relief="flat", borderwidth=4)
        self.chat.tag_configure("codigo_inline", foreground=p["ambar"], background=p["terminal"],
                                font=("Cascadia Code", 9))

    def _mostrar_chat(self):
        if self.bienvenida and self.bienvenida.winfo_manager():
            self.bienvenida.pack_forget()
        if self.chat and not self.chat.winfo_manager():
            self.chat.pack(fill="both", expand=True, before=self.acciones)

    def _mostrar_bienvenida(self):
        if self.chat and self.chat.winfo_manager():
            self.chat.pack_forget()
        if self.bienvenida and not self.bienvenida.winfo_manager():
            self.bienvenida.pack(fill="both", expand=True, before=self.acciones, pady=(0, 4))

    def _usar_sugerencia(self, texto):
        if not self.entrada:
            return
        self.entrada.delete("1.0", "end")
        self.entrada.insert("1.0", texto)
        self.entrada.focus_set()

    def cambiar_tema(self):
        self.tema_oscuro = not self.tema_oscuro
        self.PALETA = self.PALETAS["oscuro" if self.tema_oscuro else "claro"]
        no_guardado = False
        try:
            kori.guardar_json("apariencia_escritorio.json", {"oscuro": self.tema_oscuro})
        except OSError:
            no_guardado = True
        self.root.configure(bg=self.PALETA["fondo"])
        self._crear_estilos()
        self._repintar_widgets(self.root)
        self._configurar_estilos_chat()
        self._actualizar_estado_mascota(self.estado_mascota)
        if self.boton_tema:
            self.boton_tema.configure(text="Tema claro" if self.tema_oscuro else "Tema oscuro")
        self._notificar_estado("Tema aplicado; no pude guardarlo." if no_guardado else "Tema actualizado.")

    def _repintar_widgets(self, padre):
        p = self.PALETA
        for widget in padre.winfo_children():
            try:
                if isinstance(widget, tk.Toplevel):
                    widget.configure(bg=p["fondo"])
                if widget is self.pet:
                    widget.configure(bg=self._fondo_mascota())
                elif widget is self.pet_nombre:
                    self._actualizar_estado_mascota(self.estado_mascota)
                elif widget is self.pet_icono:
                    widget.configure(bg=self._fondo_mascota())
                elif widget is self.pet_toolbar:
                    pastilla = "#211d1a" if self.tema_oscuro else "#26221f"
                    borde = "#3d352f" if self.tema_oscuro else "#3c342f"
                    hover = "#342d28" if self.tema_oscuro else "#3a3430"
                    widget.configure(bg=self._fondo_mascota())
                    widget.itemconfigure(1, fill=pastilla, outline=borde)
                    for boton in widget.winfo_children():
                        boton.configure(bg=pastilla, fg=p["texto"],
                                        activebackground=hover,
                                        activeforeground=p["texto"])
                        boton.bind("<Enter>", lambda _e, w=boton, color=hover: w.configure(bg=color))
                        boton.bind("<Leave>", lambda _e, w=boton, color=pastilla: w.configure(bg=color))
                elif widget is self.chat:
                    widget.configure(bg=p["fondo"], fg=p["texto"], insertbackground=p["texto"])
                elif widget is self.entrada:
                    widget.configure(bg=p["entrada"], fg=p["texto"], insertbackground=p["texto"],
                                     highlightbackground=p["borde"], highlightcolor=p["petroleo"])
                elif isinstance(widget, tk.Text):
                    widget.configure(bg=p["terminal"], fg=p["ambar"], insertbackground=p["texto"])
                elif isinstance(widget, tk.Entry):
                    widget.configure(bg=p["entrada"], fg=p["texto"], insertbackground=p["texto"])
                elif isinstance(widget, tk.Checkbutton):
                    widget.configure(bg=p["fondo"], fg=p["texto"], selectcolor=p["entrada"],
                                     activebackground=p["fondo"], activeforeground=p["texto"])
            except tk.TclError:
                pass
            self._repintar_widgets(widget)

    def abrir_chat(self):
        if self.ventana_chat and self.ventana_chat.winfo_exists():
            self.ventana_chat.deiconify()
            self.ventana_chat.lift()
            self.entrada.focus_set()
            return
        self._crear_estilos()
        ventana = tk.Toplevel(self.root)
        ventana.title("Kori · Asistente")
        ancho = max(620, min(920, self.root.winfo_screenwidth() - 64))
        alto = max(460, min(820, self.root.winfo_screenheight() - 80))
        x = max(0, (self.root.winfo_screenwidth() - ancho) // 2)
        y = max(0, (self.root.winfo_screenheight() - alto) // 2)
        ventana.geometry(f"{ancho}x{alto}+{x}+{y}")
        ventana.minsize(620, 500)
        ventana.configure(bg=self.PALETA["fondo"])
        try:
            ventana.iconbitmap(str(Path(kori.STATIC) / "img" / "kori.ico"))
        except tk.TclError:
            pass
        ventana.protocol("WM_DELETE_WINDOW", self._cerrar_chat)
        self.ventana_chat = ventana
        marco = ttk.Frame(ventana, padding=16)
        marco.pack(fill="both", expand=True)
        encabezado = ttk.Frame(marco, style="Panel.TFrame", padding=(12, 10))
        encabezado.pack(fill="x", pady=(0, 10))
        carpeta_img = Path(kori.STATIC) / "img"
        cabeza = Image.open(carpeta_img / "kori-cabeza.webp").convert("RGBA")
        cabeza.thumbnail((38, 38), Image.Resampling.LANCZOS)
        self._imagen_cabeza = ImageTk.PhotoImage(cabeza)
        ttk.Label(encabezado, image=self._imagen_cabeza, style="Panel.TLabel").pack(side="left", padx=(0, 10))
        titulo = ttk.Frame(encabezado, style="Panel.TFrame")
        titulo.pack(side="left", fill="y")
        ttk.Label(titulo, text="Kori", style="Brand.TLabel").pack(anchor="w")
        ttk.Label(titulo, text="Chat local · modelos y documentos privados", style="Panel.Muted.TLabel").pack(anchor="w")
        ttk.Button(encabezado, text="Ajustes", command=self.abrir_ajustes).pack(side="right", padx=(8, 0))
        self.boton_mascota = ttk.Button(encabezado, text="Ocultar mascota" if self.mascota_visible else "Mostrar mascota",
                                        command=self.alternar_visibilidad_mascota)
        self.boton_mascota.pack(side="right", padx=(8, 0))
        etiqueta_tema = "Tema claro" if self.tema_oscuro else "Tema oscuro"
        self.boton_tema = ttk.Button(encabezado, text=etiqueta_tema, command=self.cambiar_tema)
        self.boton_tema.pack(side="right", padx=(8, 0))
        self.estado = ttk.Label(encabezado, text="Conectando…", style="Panel.Muted.TLabel")
        self.estado.pack(side="right", padx=(4, 8))
        self.boton_reintentar = ttk.Button(encabezado, text="Reintentar", command=self.reintentar_conexion)
        self.boton_reintentar.pack(side="right", padx=(0, 8))
        self.boton_reintentar.pack_forget()

        barra = ttk.Frame(marco)
        barra.pack(fill="x", pady=(0, 8))
        ttk.Label(barra, text="CONVERSACIÓN", style="Meta.TLabel").pack(side="left", padx=(0, 8))
        self.selector = ttk.Combobox(barra, state="readonly", width=23)
        self.selector.pack(side="left")
        self.selector.bind("<<ComboboxSelected>>", self.abrir_conversacion)
        self.boton_copiar = ttk.Button(barra, text="Copiar chat", command=self.copiar_conversacion)
        self.boton_copiar.pack(side="right", padx=(8, 0))
        self.boton_respaldos = ttk.Button(barra, text="Respaldos", command=self.abrir_respaldos)
        self.boton_respaldos.pack(side="right", padx=(8, 0))
        self.boton_nueva = ttk.Button(barra, text="Nueva", command=self.nueva_conversacion)
        self.boton_nueva.pack(side="right")

        barra_proyecto = ttk.Frame(marco)
        barra_proyecto.pack(fill="x", pady=(0, 10))
        ttk.Label(barra_proyecto, text="PROYECTO", style="Meta.TLabel").pack(side="left", padx=(0, 8))
        self.selector_proyecto = ttk.Combobox(barra_proyecto, state="readonly", width=22)
        self.selector_proyecto.pack(side="left")
        self.selector_proyecto.bind("<<ComboboxSelected>>", self.cambiar_proyecto)
        self.estado_proveedor = ttk.Label(barra_proyecto, text="Revisando proveedores…", style="Info.TLabel",
                                          wraplength=230, justify="right", anchor="e")
        self.estado_proveedor.pack(side="right")
        p = self.PALETA
        self.bienvenida = ttk.Frame(marco, style="Panel.TFrame", padding=(18, 16))
        self.bienvenida.pack(fill="both", expand=True, pady=(0, 4))
        retrato = Image.open(Path(kori.STATIC) / "img" / "kori.webp").convert("RGBA")
        retrato.thumbnail((112, 146), Image.Resampling.LANCZOS)
        self._imagen_bienvenida = ImageTk.PhotoImage(retrato)
        ttk.Label(self.bienvenida, image=self._imagen_bienvenida, style="Panel.TLabel").pack(side="left", padx=(0, 20))
        bienvenida_texto = ttk.Frame(self.bienvenida, style="Panel.TFrame")
        bienvenida_texto.pack(side="left", fill="both", expand=True)
        ttk.Label(bienvenida_texto, text="¿Qué resolvemos hoy?", style="Welcome.TLabel").pack(anchor="w")
        ttk.Label(bienvenida_texto, text="Elige una tarea frecuente o escribe tu propia idea.",
                  style="Panel.Muted.TLabel", wraplength=440, justify="left").pack(anchor="w", pady=(5, 12))
        sugerencias = ttk.Frame(bienvenida_texto, style="Panel.TFrame")
        sugerencias.pack(fill="x", anchor="w")
        sugerencias.columnconfigure(0, weight=1)
        sugerencias.columnconfigure(1, weight=1)
        for etiqueta, prompt in (
            ("Revisar proyecto", "Ayúdame a revisar el proyecto en foco y encontrar errores o mejoras."),
            ("Buscar documentos", "Busca en mi biblioteca local y responde citando archivo y página."),
            ("Depurar un error", "Ayúdame a diagnosticar este error. Primero explica la causa y luego propone una solución segura."),
            ("Planificar una idea", "Convierte esta idea en un plan breve, con pasos y criterios de terminado."),
            ("Redactar informe", "Ayúdame a preparar un informe claro. Pregunta por tema y fuentes si falta contexto."),
        ):
            indice = len(sugerencias.winfo_children())
            ttk.Button(sugerencias, text=etiqueta, style="Quick.TButton",
                       command=lambda texto=prompt: self._usar_sugerencia(texto)).grid(
                           row=indice // 2, column=indice % 2, sticky="ew", padx=(0, 6) if indice % 2 == 0 else (0, 0),
                           pady=3)
        self.chat = scrolledtext.ScrolledText(marco, wrap="word", state="disabled", bg=p["fondo"], fg=p["texto"],
                                              insertbackground=p["texto"], relief="flat", bd=0,
                                              height=12, padx=10, pady=10, font=("Segoe UI", 10),
                                              spacing1=2, spacing3=8)
        self._configurar_estilos_chat()
        self.acciones = ttk.Frame(marco, style="Panel.TFrame", padding=8)
        self.acciones.pack(fill="x", pady=(8, 0))
        self.panel_actividad = ttk.Frame(self.acciones, style="Panel.TFrame", padding=(2, 2))
        self.fila_actividad = ttk.Frame(self.panel_actividad, style="Panel.TFrame")
        self.fila_actividad.pack(fill="x")
        self.progreso_actividad = ttk.Progressbar(self.fila_actividad, mode="indeterminate", length=64)
        self.etiqueta_actividad = ttk.Label(self.fila_actividad, text="", style="Panel.Info.TLabel", anchor="w")
        self.etiqueta_actividad.pack(side="left", fill="x", expand=True)
        self.lista_actividad = ttk.Frame(self.panel_actividad, style="Panel.TFrame")
        self.lista_actividad.pack(fill="x", pady=(4, 0))
        compositor = ttk.Frame(marco, style="Panel.TFrame", padding=8)
        compositor.pack(fill="x", pady=(10, 0))
        ttk.Frame(compositor, style="BrandLine.TFrame", width=3).pack(side="left", fill="y", padx=(0, 9))
        self.entrada = tk.Text(compositor, height=3, wrap="word", bg=p["entrada"], fg=p["texto"],
                               insertbackground=p["texto"], relief="flat", highlightthickness=1,
                               highlightbackground=p["borde"], highlightcolor=p["petroleo"], padx=12, pady=10,
                               font=("Segoe UI", 10), undo=True)
        self.entrada.pack(side="left", fill="both", expand=True)
        self.entrada.bind("<Control-Return>", self._atajo_enviar)
        self.entrada.bind("<Control-Shift-C>", self._atajo_copiar_chat)
        controles = ttk.Frame(compositor, style="Panel.TFrame")
        controles.pack(side="right", fill="y", padx=(10, 0))
        self.boton_adjuntar = ttk.Button(controles, text="Adjuntar documentos", command=self.seleccionar_adjuntos)
        self.boton_adjuntar.pack(fill="x", pady=(0, 8))
        self.selector_modelo = ttk.Combobox(controles, state="readonly", width=15,
                                            values=("Local · Ollama", "Nube · Claude", "Claude Code", "API compatible"))
        self.selector_modelo.current({"local": 0, "nube": 1, "claude_code": 2, "compatible": 3}.get(kori.config().get("cerebro"), 0))
        self.selector_modelo.bind("<<ComboboxSelected>>", self.actualizar_estado_proveedor)
        self.selector_modelo.pack(fill="x", pady=(0, 8))
        self.boton_enviar = ttk.Button(controles, text="Enviar", style="Accent.TButton", command=self.enviar)
        self.boton_enviar.pack(fill="x")
        self.boton_enviar.configure(state="disabled")
        self.boton_detener = ttk.Button(controles, text="Detener", command=self.detener)
        self.boton_detener.pack(fill="x", pady=(8, 0))
        self.marco_adjuntos = ttk.Frame(marco, style="Panel.TFrame")
        self.marco_adjuntos.pack(fill="x", pady=(5, 0))
        ttk.Label(marco, text="Ctrl + Enter envía · Ctrl + Shift + C copia · Los documentos se procesan en este equipo.",
                  style="Muted.TLabel").pack(anchor="w", pady=(8, 0))
        self.entrada.focus_set()
        self._controles_turno(False)
        threading.Thread(target=self._cargar_estado_e_historial, daemon=True, name="kori-cargar-chat").start()

    def _atajo_enviar(self, _evento):
        self.enviar()
        return "break"

    def _atajo_copiar_chat(self, _evento):
        self.copiar_conversacion()
        return "break"

    def reintentar_conexion(self):
        if self.inicializado:
            return
        if self.estado:
            self.estado.configure(text="Conectando…", style="Panel.Muted.TLabel")
        if self.boton_reintentar:
            self.boton_reintentar.configure(state="disabled")
            self.boton_reintentar.pack_forget()
        threading.Thread(target=self._cargar_estado_e_historial, daemon=True, name="kori-reintentar-chat").start()

    def copiar_conversacion(self):
        if not self.chat or not self.chat.winfo_exists():
            return
        contenido = self.chat.get("1.0", "end-1c").strip()
        if not contenido:
            self._notificar_estado("Todavía no hay mensajes para copiar.")
            return
        try:
            self.ventana_chat.clipboard_clear()
            self.ventana_chat.clipboard_append(contenido)
        except tk.TclError:
            self._notificar_estado("No pude acceder al portapapeles.")
            return
        self._notificar_estado("Conversación copiada al portapapeles.")

    def _notificar_estado(self, mensaje):
        if not self.estado:
            return
        self.estado.configure(text=mensaje, style="Panel.Info.TLabel")
        self.root.after(2200, self._restaurar_estado)

    def _restaurar_estado(self):
        if not self.estado or not self.estado.winfo_exists():
            return
        if self.cargando:
            mensaje = "Kori está trabajando…"
            estilo = "Panel.Info.TLabel"
        elif self.cargando_historial:
            mensaje = "Cargando conversación…"
            estilo = "Panel.Info.TLabel"
        elif self.cambiando_proyecto:
            mensaje = "Actualizando proyecto…"
            estilo = "Panel.Info.TLabel"
        elif self.inicializado:
            mensaje = "Kori · conectada"
            estilo = "Panel.Status.TLabel"
        else:
            mensaje = "Conectando…"
            estilo = "Panel.Muted.TLabel"
        self.estado.configure(text=mensaje, style=estilo)

    def actualizar_estado_proveedor(self, _evento=None):
        if not self.estado_proveedor or not self.estado_info:
            return
        cerebro = ("local", "nube", "claude_code", "compatible")[max(0, self.selector_modelo.current())]
        cfg = self.estado_info
        if cerebro == "local":
            local = cfg.get("local", {})
            if not local.get("ok"):
                mensaje = "Ollama no responde; Kori intentará iniciarlo al enviar."
            elif not local.get("modelo_presente"):
                mensaje = f"Falta el modelo local {local.get('modelo', '')}."
            else:
                mensaje = f"Ollama listo · {local.get('modelo', 'modelo local')}"
        elif cerebro == "nube":
            if cfg.get("sin_internet"):
                mensaje = "Modo sin internet: usa Local o un endpoint localhost."
            else:
                mensaje = (f"Claude configurado · {cfg.get('nube', {}).get('modelo', '')}"
                           if cfg.get("nube", {}).get("configurada") else "Falta la clave de Anthropic; abre Ajustes.")
        elif cerebro == "compatible":
            compat = cfg.get("compatible", {})
            if cfg.get("sin_internet") and not self._compatible_local(compat.get("url")):
                mensaje = "Modo sin internet: configura un endpoint localhost o usa Local."
            elif compat.get("configurada"):
                mensaje = f"API compatible lista · {compat.get('modelo', '')}"
            else:
                mensaje = "Configura la URL y modelo compatibles en Ajustes."
        elif cfg.get("sin_internet"):
            mensaje = "Modo sin internet: Claude Code está desactivado."
        elif not cfg.get("claude_code", {}).get("instalado"):
            mensaje = "Instala Claude Code CLI para usar este proveedor."
        else:
            proyecto = next((p for p in self.proyectos if p.get("id") == cfg.get("proyecto_activo")), None)
            if not proyecto or not proyecto.get("carpeta_ok"):
                mensaje = "Claude Code necesita un proyecto con una carpeta existente."
            else:
                mensaje = f"Claude Code CLI detectado · {proyecto.get('nombre', 'proyecto')}"
        estilo = "Status.TLabel" if mensaje.startswith("Ollama listo") else "Info.TLabel"
        if any(palabra in mensaje.lower() for palabra in (
            "falta", "necesita", "sin internet", "no responde", "no disponible", "instala", "no está", "no pude",
        )):
            estilo = "Warning.TLabel"
        self.estado_proveedor.configure(text=mensaje, style=estilo)

    @staticmethod
    def _compatible_local(url):
        try:
            kori.adaptadores_ia.normalizar_base_url(url, sin_internet=True)
            return True
        except kori.adaptadores_ia.ErrorProveedor:
            return False

    def _actualizar_proyectos(self, proyectos, activo=""):
        self.proyectos = proyectos or []
        self.proyectos_por_etiqueta = {"Automático": ""}
        opciones = ["Automático"]
        for proyecto in self.proyectos:
            nombre = str(proyecto.get("nombre") or "Proyecto")
            etiqueta = nombre if proyecto.get("carpeta_ok") else f"{nombre} · carpeta no disponible"
            if etiqueta in self.proyectos_por_etiqueta:
                etiqueta += " · " + str(proyecto.get("id", ""))[:5]
            self.proyectos_por_etiqueta[etiqueta] = proyecto.get("id", "")
            opciones.append(etiqueta)
        if self.selector_proyecto:
            self.selector_proyecto.configure(values=opciones, state="readonly")
            seleccionado = next((et for et, ident in self.proyectos_por_etiqueta.items() if ident == activo), "Automático")
            self.selector_proyecto.set(seleccionado)
        self.actualizar_estado_proveedor()

    def cambiar_proyecto(self, _evento=None):
        if self.cargando or self.cargando_historial or self.cambiando_proyecto or not self.inicializado:
            self._actualizar_proyectos(self.proyectos, self.estado_info.get("proyecto_activo", ""))
            return
        etiqueta = self.selector_proyecto.get()
        if etiqueta not in self.proyectos_por_etiqueta:
            return
        proyecto_id = self.proyectos_por_etiqueta[etiqueta]
        if proyecto_id == self.estado_info.get("proyecto_activo", ""):
            return
        self.cambiando_proyecto = True
        self._controles_turno(False)
        self.estado_proveedor.configure(text="Actualizando proyecto…", style="Info.TLabel")

        def trabajo():
            try:
                self.puente.solicitud("POST", "/api/config", {"proyecto_activo": proyecto_id})
                estado = self.puente.solicitud("GET", "/api/estado")
                proyectos = self.puente.solicitud("GET", "/api/proyectos")
                self.cola.put(("proyecto", estado, proyectos))
            except Exception as exc:
                self.cola.put(("proyecto_error", str(exc)))

        threading.Thread(target=trabajo, daemon=True).start()

    def seleccionar_adjuntos(self, adjuntar_al_chat=True):
        if not self.inicializado:
            self._notificar_estado("Espera a que Kori termine de conectar.")
            return
        if self.estado_info.get("permisos") == "lectura":
            messagebox.showinfo("Modo de solo lectura", "Cambia el perfil de permisos en Ajustes para importar documentos.",
                                parent=self.ventana_chat or self.root)
            return
        rutas = filedialog.askopenfilenames(
            parent=self.ventana_chat or self.root,
            title="Adjuntar documentos a Kori",
            filetypes=(("Documentos admitidos", "*.docx *.txt *.md *.bib *.pdf *.png *.jpg *.jpeg"),
                       ("Todos los archivos", "*.*")),
        )
        if not rutas:
            return
        if adjuntar_al_chat and len(self.adjuntos_pendientes) + len(rutas) > kori.taller.MAX_ARCHIVOS_CHAT:
            messagebox.showinfo("Límite de adjuntos",
                                f"Puedes adjuntar hasta {kori.taller.MAX_ARCHIVOS_CHAT} documentos por mensaje.",
                                parent=self.ventana_chat or self.root)
            return
        if self.boton_adjuntar:
            self.boton_adjuntar.configure(state="disabled")
        if adjuntar_al_chat and self.estado_proveedor:
            self.estado_proveedor.configure(text="Extrayendo documentos en este equipo…", style="Info.TLabel")
        elif self.estado_biblioteca:
            self.estado_biblioteca.configure(text="Extrayendo documentos en este equipo…")
        threading.Thread(target=self._subir_archivos_hilo, args=(tuple(rutas), adjuntar_al_chat), daemon=True,
                         name="kori-importar-documentos").start()

    def _subir_archivos_hilo(self, rutas, adjuntar_al_chat):
        cargados, errores = [], []
        for ruta in rutas:
            archivo = Path(ruta)
            try:
                extension = archivo.suffix.lower()
                if extension not in {".docx", ".txt", ".md", ".bib", ".pdf", ".png", ".jpg", ".jpeg"}:
                    raise ValueError("Formato no admitido; usa DOCX, TXT, MD, BIB, PDF, PNG o JPG.")
                if archivo.stat().st_size > 1_000_000:
                    raise ValueError("Cada documento puede pesar como máximo 1 MB.")
                cuerpo = {"nombre": archivo.name, "datos": base64.b64encode(archivo.read_bytes()).decode("ascii")}
                resultado = self.puente.solicitud("POST", "/api/archivos", cuerpo)
                cargados.append({"id": resultado["id"], "nombre": resultado["nombre"],
                                 "paginas": resultado.get("paginas", 0)})
            except Exception as exc:
                errores.append(f"{archivo.name}: {exc}")
        self.cola.put(("archivos_procesados", adjuntar_al_chat, cargados, errores))

    def _pintar_adjuntos_pendientes(self):
        if not self.marco_adjuntos or not self.marco_adjuntos.winfo_exists():
            return
        for hijo in self.marco_adjuntos.winfo_children():
            hijo.destroy()
        if not self.adjuntos_pendientes:
            return
        ttk.Label(self.marco_adjuntos, text="PARA ESTE MENSAJE", style="Meta.TLabel").pack(side="left", padx=(3, 8))
        for archivo in self.adjuntos_pendientes:
            chip = ttk.Frame(self.marco_adjuntos, style="Panel.TFrame", padding=(6, 2))
            chip.pack(side="left", padx=(0, 5), pady=2)
            ttk.Label(chip, text="📎 " + archivo["nombre"][:28], style="Panel.Muted.TLabel").pack(side="left")
            ttk.Button(chip, text="×", width=2,
                       command=lambda id_=archivo["id"]: self.quitar_adjunto_pendiente(id_)).pack(side="left", padx=(4, 0))

    def quitar_adjunto_pendiente(self, ident):
        self.adjuntos_pendientes = [a for a in self.adjuntos_pendientes if a["id"] != ident]
        self._pintar_adjuntos_pendientes()

    def abrir_biblioteca(self):
        if self.ventana_biblioteca and self.ventana_biblioteca.winfo_exists():
            self.ventana_biblioteca.deiconify()
            self.ventana_biblioteca.lift()
            self._cargar_biblioteca_async(self.ventana_biblioteca)
            return
        ventana = tk.Toplevel(self.root)
        ventana.title("Biblioteca local de Kori")
        ventana.geometry("760x620")
        ventana.minsize(620, 480)
        ventana.configure(bg=self.PALETA["fondo"])
        ventana.transient(self.ventana_chat if self.ventana_chat and self.ventana_chat.winfo_exists() else self.root)
        self.ventana_biblioteca = ventana
        marco = ttk.Frame(ventana, padding=18)
        marco.pack(fill="both", expand=True)
        ttk.Label(marco, text="Biblioteca local", font=("Segoe UI", 17, "bold")).pack(anchor="w")
        ttk.Label(marco,
                  text="Kori extrae y conserva solo el texto en este equipo. Pídele que busque información en tus documentos.",
                  style="Muted.TLabel", wraplength=690).pack(anchor="w", pady=(4, 12))
        acciones = ttk.Frame(marco)
        acciones.pack(fill="x", pady=(0, 8))
        ttk.Button(acciones, text="Importar documentos", style="Accent.TButton",
                   command=lambda: self.seleccionar_adjuntos(adjuntar_al_chat=False)).pack(side="left")
        ttk.Button(acciones, text="Eliminar seleccionado", command=lambda: self._eliminar_archivo_biblioteca(ventana)).pack(
            side="left", padx=(8, 0))
        ttk.Button(acciones, text="Actualizar", command=lambda: self._cargar_biblioteca_async(ventana)).pack(side="right")
        cuerpo = ttk.Frame(marco)
        cuerpo.pack(fill="both", expand=True)
        columnas = ("nombre", "paginas", "caracteres", "fecha")
        arbol = ttk.Treeview(cuerpo, columns=columnas, show="headings", height=9, selectmode="browse")
        arbol.heading("nombre", text="Documento")
        arbol.heading("paginas", text="Páginas")
        arbol.heading("caracteres", text="Texto")
        arbol.heading("fecha", text="Añadido")
        arbol.column("nombre", width=330, anchor="w")
        arbol.column("paginas", width=65, anchor="center")
        arbol.column("caracteres", width=90, anchor="e")
        arbol.column("fecha", width=100, anchor="center")
        scroll = ttk.Scrollbar(cuerpo, orient="vertical", command=arbol.yview)
        arbol.configure(yscrollcommand=scroll.set)
        arbol.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        ttk.Label(marco, text="Buscar dentro de la biblioteca", style="Meta.TLabel").pack(anchor="w", pady=(12, 4))
        busqueda = ttk.Frame(marco)
        busqueda.pack(fill="x")
        entrada = ttk.Entry(busqueda)
        entrada.pack(side="left", fill="x", expand=True)
        estado = ttk.Label(marco, text="", style="Muted.TLabel")
        estado.pack(anchor="w", pady=(5, 3))
        resultados = scrolledtext.ScrolledText(marco, height=7, wrap="word", state="disabled",
                                               bg=self.PALETA["entrada"], fg=self.PALETA["texto"],
                                               insertbackground=self.PALETA["texto"], relief="flat", bd=0,
                                               font=("Segoe UI", 9), padx=9, pady=8)
        resultados.pack(fill="both", expand=True)
        ttk.Button(busqueda, text="Buscar", style="Accent.TButton",
                   command=lambda: self._buscar_biblioteca_async(ventana, entrada.get().strip())).pack(side="left", padx=(8, 0))
        entrada.bind("<Return>", lambda _e: self._buscar_biblioteca_async(ventana, entrada.get().strip()))
        self.arbol_biblioteca = arbol
        self.estado_biblioteca = estado
        self.resultados_biblioteca = resultados
        self.entrada_busqueda_biblioteca = entrada
        ventana.protocol("WM_DELETE_WINDOW", ventana.withdraw)
        self._cargar_biblioteca_async(ventana)

    def _cargar_biblioteca_async(self, ventana):
        def trabajo():
            try:
                datos = self.puente.solicitud("GET", "/api/archivos")
                self.cola.put(("biblioteca_lista", ventana, datos))
            except Exception as exc:
                self.cola.put(("biblioteca_error", ventana, str(exc)))
        threading.Thread(target=trabajo, daemon=True, name="kori-listar-documentos").start()

    def _buscar_biblioteca_async(self, ventana, consulta):
        if not consulta:
            if self.estado_biblioteca:
                self.estado_biblioteca.configure(text="Escribe qué quieres encontrar.")
            return
        if self.estado_biblioteca:
            self.estado_biblioteca.configure(text="Buscando localmente…")
        def trabajo():
            try:
                datos = self.puente.solicitud("POST", "/api/archivos/buscar", {"consulta": consulta})
                self.cola.put(("biblioteca_busqueda", ventana, datos))
            except Exception as exc:
                self.cola.put(("biblioteca_error", ventana, str(exc)))
        threading.Thread(target=trabajo, daemon=True, name="kori-buscar-documentos").start()

    def _eliminar_archivo_biblioteca(self, ventana):
        if not self.arbol_biblioteca:
            return
        seleccion = self.arbol_biblioteca.selection()
        if not seleccion:
            if self.estado_biblioteca:
                self.estado_biblioteca.configure(text="Selecciona primero un documento.")
            return
        ident = seleccion[0]
        nombre = self.arbol_biblioteca.item(ident, "values")[0]
        if not messagebox.askyesno("Eliminar documento", f"¿Quitar {nombre} y su texto de la biblioteca local?",
                                   parent=ventana):
            return
        if self.estado_biblioteca:
            self.estado_biblioteca.configure(text="Eliminando…")
        def trabajo():
            try:
                self.puente.solicitud("POST", "/api/archivos/eliminar", {"id": ident})
                datos = self.puente.solicitud("GET", "/api/archivos")
                self.cola.put(("biblioteca_lista", ventana, datos, f"Se eliminó {nombre} del almacenamiento local."))
            except Exception as exc:
                self.cola.put(("biblioteca_error", ventana, str(exc)))
        threading.Thread(target=trabajo, daemon=True, name="kori-eliminar-documento").start()

    def abrir_respaldos(self):
        if self.cargando:
            self._notificar_estado("Espera a que termine la respuesta antes de restaurar un archivo.")
            return
        if self.ventana_respaldos and self.ventana_respaldos.winfo_exists():
            self.ventana_respaldos.deiconify()
            self.ventana_respaldos.lift()
            self._cargar_respaldos_async(self.ventana_respaldos)
            return
        ventana = tk.Toplevel(self.root)
        ventana.title("Respaldos de Kori")
        ventana.geometry("820x500")
        ventana.minsize(620, 380)
        ventana.configure(bg=self.PALETA["fondo"])
        ventana.transient(self.ventana_chat if self.ventana_chat and self.ventana_chat.winfo_exists() else self.root)
        self.ventana_respaldos = ventana
        marco = ttk.Frame(ventana, padding=18)
        marco.pack(fill="both", expand=True)
        ttk.Label(marco, text="Respaldos y restauración", font=("Segoe UI", 18, "bold")).pack(anchor="w")
        ttk.Label(marco, text="Kori crea respaldos antes de cambiar archivos. Restaurar conserva primero una copia del archivo actual.",
                  style="Muted.TLabel", wraplength=740).pack(anchor="w", pady=(4, 12))
        columnas = ("fecha", "accion", "nombre", "destino")
        tabla = ttk.Treeview(marco, columns=columnas, show="headings", height=12, style="Kori.Treeview",
                             selectmode="browse")
        tabla.heading("fecha", text="FECHA")
        tabla.heading("accion", text="CAMBIO")
        tabla.heading("nombre", text="ARCHIVO")
        tabla.heading("destino", text="UBICACIÓN")
        tabla.column("fecha", width=145, minwidth=125, stretch=False)
        tabla.column("accion", width=140, minwidth=110, stretch=False)
        tabla.column("nombre", width=180, minwidth=130, stretch=False)
        tabla.column("destino", width=300, minwidth=180, stretch=True)
        scroll = ttk.Scrollbar(marco, orient="vertical", command=tabla.yview)
        tabla.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y", pady=(0, 8))
        tabla.pack(fill="both", expand=True, pady=(0, 8))
        self.arbol_respaldos = tabla
        self.estado_respaldos = ttk.Label(marco, text="Cargando respaldos…", style="Muted.TLabel")
        self.estado_respaldos.pack(anchor="w", pady=(0, 8))
        acciones = ttk.Frame(marco)
        acciones.pack(fill="x")
        self.boton_restaurar_respaldo = ttk.Button(acciones, text="Restaurar seleccionado", style="Accent.TButton",
                                                   state="disabled", command=self._restaurar_respaldo_seleccionado)
        self.boton_restaurar_respaldo.pack(side="left")
        ttk.Button(acciones, text="Actualizar", command=lambda: self._cargar_respaldos_async(ventana)).pack(side="left", padx=(8, 0))
        ttk.Button(acciones, text="Cerrar", command=ventana.withdraw).pack(side="right")
        tabla.bind("<<TreeviewSelect>>", lambda _e: self.boton_restaurar_respaldo.configure(
            state="normal" if tabla.selection() else "disabled"))
        ventana.protocol("WM_DELETE_WINDOW", ventana.withdraw)
        self._cargar_respaldos_async(ventana)

    def _cargar_respaldos_async(self, ventana):
        if self.estado_respaldos:
            self.estado_respaldos.configure(text="Actualizando la lista…")
        def trabajo():
            try:
                datos = self.puente.solicitud("GET", "/api/respaldos")
                self.cola.put(("respaldos_lista", ventana, datos))
            except Exception as exc:
                self.cola.put(("respaldos_error", ventana, str(exc)))
        threading.Thread(target=trabajo, daemon=True, name="kori-listar-respaldos").start()

    def _restaurar_respaldo_seleccionado(self):
        if not self.arbol_respaldos or not self.ventana_respaldos or self.cargando:
            return
        seleccion = self.arbol_respaldos.selection()
        if not seleccion:
            return
        ident = seleccion[0]
        respaldo = self.respaldos_por_id.get(ident)
        if not respaldo:
            return
        nombre = respaldo.get("nombre") or "el archivo seleccionado"
        destino = respaldo.get("destino") or "su ubicación original"
        confirmar = messagebox.askyesno(
            "Confirmar restauración",
            f"Se restaurará {nombre} en su ubicación original:\n\n{destino}\n\nKori guardará antes una copia del archivo actual. ¿Continuar?",
            parent=self.ventana_respaldos)
        if not confirmar:
            return
        if self.boton_restaurar_respaldo:
            self.boton_restaurar_respaldo.configure(state="disabled")
        if self.estado_respaldos:
            self.estado_respaldos.configure(text="Restaurando el archivo…")
        ventana = self.ventana_respaldos
        def trabajo():
            try:
                resultado = self.puente.solicitud("POST", "/api/respaldos/restaurar", {"id": ident})
                self.cola.put(("respaldo_restaurado", ventana, resultado))
            except Exception as exc:
                self.cola.put(("respaldos_error", ventana, str(exc)))
        threading.Thread(target=trabajo, daemon=True, name="kori-restaurar-respaldo").start()

    def abrir_modelos_locales(self):
        if self.ventana_modelos and self.ventana_modelos.winfo_exists():
            self.ventana_modelos.deiconify()
            self.ventana_modelos.lift()
            self._cargar_modelos_locales_async(self.ventana_modelos)
            return
        ventana = tk.Toplevel(self.root)
        ventana.title("Modelos locales · Ollama")
        ventana.geometry("560x440")
        ventana.minsize(500, 390)
        ventana.configure(bg=self.PALETA["fondo"])
        ventana.transient(self.ventana_chat if self.ventana_chat and self.ventana_chat.winfo_exists() else self.root)
        self.ventana_modelos = ventana
        marco = ttk.Frame(ventana, padding=20)
        marco.pack(fill="both", expand=True)
        ttk.Label(marco, text="Tu asistente local", font=("Segoe UI", 18, "bold")).pack(anchor="w")
        ttk.Label(marco, text="Kori usa Ollama para ejecutar modelos en este equipo. No cambia a la nube automáticamente.",
                  style="Muted.TLabel", wraplength=490).pack(anchor="w", pady=(4, 12))
        self.estado_modelos_locales = ttk.Label(marco, text="Comprobando Ollama…", style="Info.TLabel", wraplength=490)
        self.estado_modelos_locales.pack(anchor="w", pady=(0, 10))
        ttk.Label(marco, text="Modelo instalado para Kori", style="Meta.TLabel").pack(anchor="w")
        fila = ttk.Frame(marco)
        fila.pack(fill="x", pady=(5, 7))
        self.modelo_local_combo = ttk.Combobox(fila, state="readonly")
        self.modelo_local_combo.pack(side="left", fill="x", expand=True)
        self.modelo_local_combo.bind("<<ComboboxSelected>>", self._actualizar_capacidad_modelo)
        ttk.Button(fila, text="Usar modelo", style="Accent.TButton", command=self._aplicar_modelo_local).pack(
            side="left", padx=(8, 0))
        self.etiqueta_capacidad_modelo = ttk.Label(marco, text="Selecciona un modelo para ver sus capacidades.",
                                                   style="Muted.TLabel", wraplength=490)
        self.etiqueta_capacidad_modelo.pack(anchor="w", pady=(0, 8))
        ttk.Separator(marco).pack(fill="x", pady=(9, 12))
        ttk.Label(marco, text="Descargar otro modelo", style="Meta.TLabel").pack(anchor="w")
        ttk.Label(marco, text="Escribe el nombre exacto publicado por Ollama, por ejemplo qwen3:4b-instruct.",
                  style="Muted.TLabel", wraplength=490).pack(anchor="w", pady=(3, 5))
        self.entrada_modelo_local = ttk.Entry(marco)
        self.entrada_modelo_local.insert(0, "qwen3:4b-instruct")
        self.entrada_modelo_local.pack(fill="x", pady=(0, 8))
        botones = ttk.Frame(marco)
        botones.pack(fill="x")
        self.boton_descargar_local = ttk.Button(botones, text="Descargar en Ollama", style="Accent.TButton",
                                                command=self._descargar_modelo_local)
        self.boton_descargar_local.pack(side="left")
        self.boton_cancelar_descarga = ttk.Button(botones, text="Cancelar descarga",
                                                  command=self._cancelar_descarga_modelo, state="disabled")
        self.boton_cancelar_descarga.pack(side="left", padx=(8, 0))
        ttk.Button(botones, text="Actualizar", command=lambda: self._cargar_modelos_locales_async(ventana)).pack(side="right")
        self.progreso_modelos_locales = ttk.Progressbar(marco, mode="determinate", maximum=100)
        self.progreso_modelos_locales.pack(fill="x", pady=(14, 4))
        ttk.Label(marco, text="Los archivos adjuntos y la biblioteca se procesan localmente. Ollama y los modelos se instalan por separado.",
                  style="Muted.TLabel", wraplength=490).pack(anchor="w", pady=(4, 0))
        ventana.protocol("WM_DELETE_WINDOW", ventana.withdraw)
        self._cargar_modelos_locales_async(ventana)

    def _cargar_modelos_locales_async(self, ventana):
        def trabajo():
            try:
                datos = self.puente.solicitud("GET", "/api/modelos")
                self.cola.put(("modelos_locales", ventana, datos))
            except Exception as exc:
                self.cola.put(("modelos_locales_error", ventana, str(exc)))
        threading.Thread(target=trabajo, daemon=True, name="kori-listar-modelos-locales").start()

    def _aplicar_modelo_local(self):
        if not self.modelo_local_combo:
            return
        modelo = self.modelo_local_combo.get().strip()
        if not modelo:
            return
        if self.estado_modelos_locales:
            self.estado_modelos_locales.configure(text="Activando modelo…")
        def trabajo():
            try:
                self.puente.solicitud("POST", "/api/config", {"modelo_local": modelo, "cerebro": "local"})
                estado = self.puente.solicitud("GET", "/api/estado")
                modelos = self.puente.solicitud("GET", "/api/modelos")
                self.cola.put(("modelo_local_aplicado", self.ventana_modelos, estado, modelos))
            except Exception as exc:
                self.cola.put(("modelos_locales_error", self.ventana_modelos, str(exc)))
        threading.Thread(target=trabajo, daemon=True, name="kori-seleccionar-modelo-local").start()

    def _descargar_modelo_local(self):
        modelo = self.entrada_modelo_local.get().strip() if self.entrada_modelo_local else ""
        if not modelo:
            return
        self.descarga_local_activa = True
        if self.boton_descargar_local:
            self.boton_descargar_local.configure(state="disabled")
        if self.boton_cancelar_descarga:
            self.boton_cancelar_descarga.configure(state="normal")
        if self.estado_modelos_locales:
            self.estado_modelos_locales.configure(text=f"Iniciando descarga de {modelo}…")
        ventana = self.ventana_modelos
        def trabajo():
            try:
                self.puente.solicitud("POST", "/api/modelos/descargar", {"nombre": modelo})
                while True:
                    datos = self.puente.solicitud("GET", "/api/modelos/descarga")
                    descarga = datos.get("descarga") or {}
                    self.cola.put(("progreso_descarga_local", ventana, descarga))
                    if not descarga.get("activa"):
                        break
                    time.sleep(1)
                modelos = self.puente.solicitud("GET", "/api/modelos")
                self.cola.put(("modelos_locales", ventana, modelos))
                self.cola.put(("descarga_local_terminada", ventana))
            except Exception as exc:
                self.cola.put(("modelos_locales_error", ventana, str(exc)))
                self.cola.put(("descarga_local_terminada", ventana))
        threading.Thread(target=trabajo, daemon=True, name="kori-descargar-modelo-local").start()

    def _cancelar_descarga_modelo(self):
        ventana = self.ventana_modelos
        def trabajo():
            try:
                self.puente.solicitud("POST", "/api/modelos/cancelar", {})
                self.cola.put(("modelos_locales_aviso", ventana, "Cancelando descarga…"))
            except Exception as exc:
                self.cola.put(("modelos_locales_error", ventana, str(exc)))
        threading.Thread(target=trabajo, daemon=True, name="kori-cancelar-descarga-local").start()

    def abrir_ajustes(self):
        padre = self.ventana_chat if self.ventana_chat and self.ventana_chat.winfo_exists() else self.root
        ventana = tk.Toplevel(padre)
        ventana.title("Ajustes de Kori")
        ventana.geometry("560x710")
        ventana.resizable(True, True)
        ventana.configure(bg=self.PALETA["fondo"])
        ventana.transient(padre)
        ventana.grab_set()
        marco = ttk.Frame(ventana, padding=20)
        marco.pack(fill="both", expand=True)
        ttk.Label(marco, text="Claude en la nube", font=("Segoe UI", 16, "bold")).pack(anchor="w")
        ttk.Label(marco, text="Kori guarda la clave en el almacén de Windows si está disponible.",
                  style="Muted.TLabel", wraplength=390).pack(anchor="w", pady=(5, 14))
        ttk.Label(marco, text="API key de Anthropic").pack(anchor="w")
        clave = tk.Entry(marco, show="•", bg=self.PALETA["entrada"], fg=self.PALETA["texto"],
                         insertbackground=self.PALETA["texto"],
                         relief="flat", font=("Segoe UI", 10))
        clave.pack(fill="x", pady=(5, 4), ipady=7)
        ttk.Label(marco, text="Deja el campo vacío para conservar la clave actual. Para quitarla, usa el botón inferior.",
                  style="Muted.TLabel", wraplength=390).pack(anchor="w", pady=(0, 14))
        ttk.Label(marco, text="Modelo Anthropic").pack(anchor="w")
        modelo = ttk.Combobox(marco, state="readonly", values=tuple(m["nombre"] for m in kori.MODELOS_NUBE))
        modelo.set(kori.config()["nube"]["modelo"])
        modelo.pack(fill="x", pady=(5, 8))
        ttk.Separator(marco).pack(fill="x", pady=(12, 10))
        ttk.Label(marco, text="API compatible con OpenAI", font=("Segoe UI", 14, "bold")).pack(anchor="w")
        ttk.Label(marco, text="Compatible con LM Studio, vLLM y servicios con Chat Completions. Usa HTTPS para servidores remotos.",
                  style="Muted.TLabel", wraplength=490).pack(anchor="w", pady=(4, 8))
        compat = kori.config().get("compatible", {})
        ttk.Label(marco, text="URL base (por ejemplo, http://localhost:1234/v1)").pack(anchor="w")
        compat_url = tk.Entry(marco, bg=self.PALETA["entrada"], fg=self.PALETA["texto"],
                              insertbackground=self.PALETA["texto"], relief="flat", font=("Segoe UI", 10))
        compat_url.insert(0, compat.get("url", ""))
        compat_url.pack(fill="x", pady=(4, 8), ipady=6)
        ttk.Label(marco, text="Nombre del modelo").pack(anchor="w")
        compat_modelo = tk.Entry(marco, bg=self.PALETA["entrada"], fg=self.PALETA["texto"],
                                 insertbackground=self.PALETA["texto"], relief="flat", font=("Segoe UI", 10))
        compat_modelo.insert(0, compat.get("modelo", ""))
        compat_modelo.pack(fill="x", pady=(4, 8), ipady=6)
        ttk.Label(marco, text="API key compatible (opcional en servidores locales)").pack(anchor="w")
        compat_clave = tk.Entry(marco, show="•", bg=self.PALETA["entrada"], fg=self.PALETA["texto"],
                                insertbackground=self.PALETA["texto"], relief="flat", font=("Segoe UI", 10))
        compat_clave.pack(fill="x", pady=(4, 8), ipady=6)
        segura = tk.BooleanVar(value=True)
        tk.Checkbutton(marco, text="Guardar la clave en el almacén seguro del sistema",
                       variable=segura, bg=self.PALETA["fondo"], fg=self.PALETA["texto"],
                       selectcolor=self.PALETA["entrada"], activebackground=self.PALETA["fondo"],
                       activeforeground=self.PALETA["texto"], font=("Segoe UI", 9)).pack(anchor="w")
        solo_local = tk.BooleanVar(value=bool(kori.config().get("sin_internet", False)))
        tk.Checkbutton(marco, text="Modo solo local: bloquear proveedores remotos",
                       variable=solo_local, bg=self.PALETA["fondo"], fg=self.PALETA["texto"],
                       selectcolor=self.PALETA["entrada"], activebackground=self.PALETA["fondo"],
                       activeforeground=self.PALETA["texto"], font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(6, 0))
        ttk.Label(marco, text="Permite Ollama y servicios en localhost; desactiva Anthropic, Claude Code y acceso web.",
                  style="Muted.TLabel", wraplength=490).pack(anchor="w", pady=(2, 6))
        acciones = ttk.Frame(marco)
        acciones.pack(fill="x", side="bottom", pady=(16, 0))
        estado_ajustes = ttk.Label(acciones, text="", style="Muted.TLabel")
        estado_ajustes.pack(side="left")
        ttk.Button(acciones, text="Quitar clave Claude", command=lambda: guardar(quitar=True)).pack(side="left")
        ttk.Button(acciones, text="Quitar API", command=lambda: guardar(quitar_compatible=True)).pack(side="left", padx=(6, 0))
        ttk.Button(acciones, text="Guardar", style="Accent.TButton", command=lambda: guardar()).pack(side="right")

        def guardar(quitar=False, quitar_compatible=False):
            estado_ajustes.configure(text="Guardando…")
            datos = {"modelo_nube": modelo.get(), "compatible_url": compat_url.get().strip(),
                     "compatible_modelo": compat_modelo.get().strip(), "sin_internet": bool(solo_local.get())}
            if quitar:
                datos.update(api_key="", guardar_clave_segura=False)
            elif clave.get().strip():
                datos.update(api_key=clave.get().strip(), guardar_clave_segura=bool(segura.get()))
            if quitar_compatible:
                datos.update(api_key_compatible="", quitar_clave_compatible=True)
            elif compat_clave.get().strip():
                datos.update(api_key_compatible=compat_clave.get().strip(),
                             guardar_clave_compatible=bool(segura.get()))
            def trabajo():
                try:
                    self.puente.solicitud("POST", "/api/config", datos)
                    mensaje = ("Clave de Claude quitada; ANTHROPIC_API_KEY, si existe, sigue activa." if quitar else
                               "Clave compatible quitada; KORI_OPENAI_COMPAT_API_KEY, si existe, sigue activa." if quitar_compatible else
                               "Ajustes guardados.")
                    estado = self.puente.solicitud("GET", "/api/estado")
                    self.cola.put(("ajustes_ok", mensaje, ventana, estado))
                except Exception as exc:
                    self.cola.put(("ajustes_error", str(exc), estado_ajustes))
            threading.Thread(target=trabajo, daemon=True).start()

        ventana.after(80, clave.focus_set)

    def _agregar(self, texto: str, tipo="sistema", prefijo=""):
        if not self.chat or not self.chat.winfo_exists():
            return
        if texto or prefijo:
            self._mostrar_chat()
        self.chat.configure(state="normal")
        if prefijo:
            etiqueta = f"{tipo}_nombre" if tipo in ("usuario", "kori") else "sistema"
            self.chat.insert("end", prefijo, etiqueta)
        if texto:
            self.chat.insert("end", texto, tipo if tipo in ("usuario", "kori", "sistema", "herramienta", "fuentes") else ())
            if tipo in ("usuario", "sistema", "herramienta", "fuentes"):
                self.chat.insert("end", "\n\n")
        self.chat.configure(state="disabled")
        self.chat.see("end")

    def _actualizar_actividad(self, texto, ocupado=False):
        if not self.panel_actividad or not self.panel_actividad.winfo_exists():
            return
        self._actividad_base = texto
        if not self.panel_actividad.winfo_manager():
            self.panel_actividad.pack(fill="x", pady=(0, 4))
        if self.etiqueta_actividad and self.etiqueta_actividad.winfo_exists():
            duracion = max(0, int(time.monotonic() - self._inicio_turno)) if self._inicio_turno else 0
            sufijo = f" · {duracion} s" if ocupado else ""
            self.etiqueta_actividad.configure(text=texto + sufijo)
        if ocupado:
            if self.progreso_actividad and not self.progreso_actividad.winfo_manager():
                self.progreso_actividad.pack(side="left", padx=(0, 9), before=self.etiqueta_actividad)
            if self.progreso_actividad and not self._actividad_animando:
                self.progreso_actividad.start(12)
                self._actividad_animando = True
            if self._temporizador_actividad is None:
                self._temporizador_actividad = self.root.after(1000, self._refrescar_cronometro_actividad)
        else:
            if self.progreso_actividad:
                if self._actividad_animando:
                    self.progreso_actividad.stop()
                self._actividad_animando = False
                self.progreso_actividad.pack_forget()
            if self._temporizador_actividad is not None:
                try:
                    self.root.after_cancel(self._temporizador_actividad)
                except tk.TclError:
                    pass
                self._temporizador_actividad = None

    def _refrescar_cronometro_actividad(self):
        self._temporizador_actividad = None
        if not self.cargando or not self._actividad_base:
            return
        self._actualizar_actividad(self._actividad_base, ocupado=True)

    def _vaciar_buffer_respuesta(self):
        self._temporizador_buffer = None
        texto = self._buffer_respuesta
        self._buffer_respuesta = ""
        if self.progreso_actividad and self._actividad_animando:
            self.progreso_actividad.stop()
            self._actividad_animando = False
        if texto:
            self._agregar(texto, "kori")

    def _limpiar_actividad(self):
        if self._temporizador_buffer is not None:
            try:
                self.root.after_cancel(self._temporizador_buffer)
            except tk.TclError:
                pass
            self._temporizador_buffer = None
        self._buffer_respuesta = ""
        if self._temporizador_actividad is not None:
            try:
                self.root.after_cancel(self._temporizador_actividad)
            except tk.TclError:
                pass
            self._temporizador_actividad = None
        for registro in self.actividades.values():
            try:
                registro["marco"].destroy()
            except tk.TclError:
                pass
        self.actividades.clear()
        self.orden_actividades.clear()
        if self.panel_actividad and self.panel_actividad.winfo_manager():
            self.panel_actividad.pack_forget()

    @staticmethod
    def _titulo_herramienta(nombre):
        titulos = {
            "buscar_archivos": "Buscando en la biblioteca local",
            "buscar_en_proyecto": "Buscando en el proyecto",
            "leer_archivo": "Leyendo un archivo del proyecto",
            "analizar_proyecto": "Analizando estructura y código",
            "ejecutar_comando": "Ejecutando un comando local",
            "editar_archivo": "Preparando cambios en un archivo",
            "escribir_archivo": "Preparando un archivo nuevo",
            "crear_documento": "Preparando un documento",
            "buscar_notas_obsidian": "Buscando en Obsidian",
            "leer_nota_obsidian": "Leyendo una nota de Obsidian",
            "web_buscar": "Buscando información en la web",
        }
        return titulos.get(nombre, str(nombre or "Herramienta").replace("_", " ").capitalize())

    def _registrar_actividad_herramienta(self, evento):
        if not self.lista_actividad or not self.lista_actividad.winfo_exists():
            return
        ident = str(evento.get("id") or f"herramienta-{time.monotonic_ns()}")
        nombre = str(evento.get("nombre") or "herramienta")
        titulo = self._titulo_herramienta(nombre)
        marco = ttk.Frame(self.lista_actividad, style="Panel.TFrame", padding=(8, 5))
        marco.pack(fill="x", pady=(3, 0))
        cabeza = ttk.Frame(marco, style="Panel.TFrame")
        cabeza.pack(fill="x")
        ttk.Label(cabeza, text=titulo, style="Panel.TLabel").pack(side="left", anchor="w")
        etiqueta_estado = ttk.Label(cabeza, text="Esperando permiso" if evento.get("confirmar") else "En curso",
                                    style="Warning.TLabel" if evento.get("confirmar") else "Info.TLabel")
        etiqueta_estado.pack(side="right", anchor="e")
        args = evento.get("args") if isinstance(evento.get("args"), dict) else {}
        referencia = next((args.get(k) for k in ("proyecto", "consulta", "ruta", "archivo", "destino", "url", "comando")
                           if args.get(k)), "")
        if referencia:
            detalle = " ".join(str(referencia).split())
            if len(detalle) > 180:
                detalle = detalle[:177] + "…"
        else:
            detalle = "Acción local preparada con Kori."
        etiqueta_detalle = ttk.Label(marco, text=detalle, style="Panel.Muted.TLabel", wraplength=680, justify="left")
        etiqueta_detalle.pack(fill="x", anchor="w", pady=(2, 0))
        self.actividades[ident] = {"marco": marco, "estado": etiqueta_estado, "detalle": etiqueta_detalle, "titulo": titulo}
        self.orden_actividades.append(ident)
        while len(self.orden_actividades) > 4:
            anterior = self.orden_actividades.pop(0)
            registro = self.actividades.pop(anterior, None)
            if registro:
                registro["marco"].destroy()
        if evento.get("confirmar"):
            self._actualizar_actividad("Kori espera tu aprobación para continuar", ocupado=False)
        else:
            self._actualizar_actividad(titulo, ocupado=True)

    def _agregar_mensajes(self, mensajes):
        if not self.chat or not self.chat.winfo_exists():
            return
        tiene_mensajes = any(mensaje.get("role") in ("user", "assistant") for mensaje in mensajes)
        if tiene_mensajes:
            self._mostrar_chat()
        else:
            self._mostrar_bienvenida()
        self.chat.configure(state="normal")
        self.chat.delete("1.0", "end")
        for mensaje in mensajes:
            rol = mensaje.get("role")
            if rol not in ("user", "assistant"):
                continue
            texto = mensaje.get("content", "")
            if isinstance(texto, list):
                texto = "\n".join(str(p.get("text", "")) for p in texto if isinstance(p, dict))
            archivos = mensaje.get("archivos") or []
            if rol == "user" and archivos:
                nombres = ", ".join(str(a.get("nombre") or "documento") for a in archivos if isinstance(a, dict))
                if nombres:
                    texto = str(texto).rstrip() + "\n\nDocumentos: " + nombres
            nombre, etiqueta = ("Tú", "usuario") if rol == "user" else ("Kori", "kori")
            self.chat.insert("end", nombre + "\n", etiqueta + "_nombre")
            if rol == "assistant":
                self._insertar_respuesta_formateada(str(texto).strip())
                self.chat.insert("end", "\n\n", etiqueta)
            else:
                self.chat.insert("end", str(texto).strip() + "\n\n", etiqueta)
            if rol == "assistant" and isinstance(mensaje.get("transparencia"), dict):
                traza = mensaje["transparencia"]
                servicio = str(traza.get("servicio") or "Modelo seleccionado")
                modelo = str(traza.get("modelo") or "")
                destino = "proveedor externo" if traza.get("destino_externo") else "procesamiento local"
                self.chat.insert("end", f"Modelo: {servicio}{' · ' + modelo if modelo else ''} · {destino}\n", "sistema")
                herramientas = [str(h.get("nombre")) for h in traza.get("herramientas", [])
                                if isinstance(h, dict) and h.get("nombre")]
                if herramientas:
                    resumen = ", ".join(dict.fromkeys(herramientas[:6]))
                    self.chat.insert("end", "Pasos: " + resumen + "\n", "fuentes")
                fuentes = traza.get("fuentes") or []
                if fuentes:
                    self.chat.insert("end", "Fuentes consultadas:\n", "fuentes")
                    for fuente in fuentes[:8]:
                        if not isinstance(fuente, dict):
                            continue
                        titulo = str(fuente.get("titulo") or fuente.get("ruta") or fuente.get("url") or fuente.get("fuente") or "Fuente local")
                        self.chat.insert("end", "• " + titulo[:220] + "\n", "fuentes")
                self.chat.insert("end", "\n")
        self.chat.configure(state="disabled")
        self.chat.see("end")

    def _insertar_respuesta_formateada(self, texto):
        """Renderiza los bloques y énfasis Markdown más comunes en el chat nativo."""
        patron_codigo = re.compile(r"```([^\n]*)\n(.*?)```", re.DOTALL)
        cursor = 0
        for bloque in patron_codigo.finditer(texto):
            self._insertar_parrafos_chat(texto[cursor:bloque.start()])
            lenguaje = bloque.group(1).strip()
            if lenguaje:
                self.chat.insert("end", lenguaje + "\n", "fuentes")
            codigo = bloque.group(2).rstrip("\n")
            if codigo:
                self.chat.insert("end", codigo + "\n", "codigo")
            cursor = bloque.end()
        self._insertar_parrafos_chat(texto[cursor:])

    def _insertar_parrafos_chat(self, texto):
        patron_inline = re.compile(r"(\*\*[^*\n]+\*\*|(?<!\*)\*[^*\n]+\*|`[^`\n]+`)")
        for linea in texto.splitlines(keepends=True):
            contenido = linea[:-1] if linea.endswith("\n") else linea
            fin_linea = "\n" if linea.endswith("\n") else ""
            encabezado = re.match(r"^\s{0,3}(#{1,3})\s+(.+)$", contenido)
            if encabezado:
                self.chat.insert("end", encabezado.group(2), ("kori", "titulo_respuesta"))
                self.chat.insert("end", fin_linea or "\n", "kori")
                continue
            viñeta = re.match(r"^(\s*)[-*+]\s+", contenido)
            numerada = re.match(r"^(\s*\d+[.)])\s+", contenido)
            if viñeta:
                self.chat.insert("end", viñeta.group(1) + "• ", "kori")
                contenido = contenido[viñeta.end():]
            elif numerada:
                self.chat.insert("end", numerada.group(1) + " ", "kori")
                contenido = contenido[numerada.end():]
            cursor = 0
            for marca in patron_inline.finditer(contenido):
                if marca.start() > cursor:
                    self.chat.insert("end", contenido[cursor:marca.start()], "kori")
                token = marca.group(0)
                if token.startswith("**"):
                    self.chat.insert("end", token[2:-2], ("kori", "negrita"))
                elif token.startswith("*"):
                    self.chat.insert("end", token[1:-1], ("kori", "cursiva"))
                else:
                    self.chat.insert("end", token[1:-1], ("kori", "codigo_inline"))
                cursor = marca.end()
            if cursor < len(contenido):
                self.chat.insert("end", contenido[cursor:], "kori")
            if fin_linea:
                self.chat.insert("end", fin_linea, "kori")

    def _cargar_estado_e_historial(self):
        try:
            estado = self.puente.solicitud("GET", "/api/estado")
            resumen = self.puente.solicitud("GET", "/api/conversaciones")
            ident = resumen.get("activa", "")
            mensajes = self.puente.solicitud("GET", "/api/historial?id=" + ident) if ident else []
            try:
                proyectos = self.puente.solicitud("GET", "/api/proyectos")
            except Exception:
                proyectos = []
            self.cola.put(("inicial", estado, resumen, mensajes, proyectos))
        except Exception as exc:
            self.cola.put(("fallo", str(exc)))

    def _actualizar_selector(self, resumen):
        self.conversacion_id = resumen.get("activa", "")
        items = resumen.get("conversaciones", [])
        self.titulos_historial = {}
        valores = []
        for item in items[:30]:
            titulo = item.get("titulo") or "Conversación nueva"
            etiqueta = titulo[:54]
            if etiqueta in self.titulos_historial:
                etiqueta += " · " + item.get("id", "")[:5]
            self.titulos_historial[etiqueta] = item.get("id", "")
            valores.append(etiqueta)
        if self.selector:
            self.selector.configure(values=valores)
            activa = next((et for et, ident in self.titulos_historial.items() if ident == self.conversacion_id), "")
            self.selector.set(activa)

    def abrir_conversacion(self, _evento=None):
        if self.cargando or self.cargando_historial or not self.inicializado:
            return
        ident = self.titulos_historial.get(self.selector.get(), "")
        if not ident or ident == self.conversacion_id:
            return
        self.cargando_historial = True
        self._controles_turno(False)
        def trabajo():
            resumen = None
            try:
                resumen = self.puente.solicitud("POST", "/api/conversaciones", {
                    "accion": "abrir", "conversacion_id": self.conversacion_id, "id": ident,
                })
                mensajes = self.puente.solicitud("GET", "/api/historial?id=" + ident)
                self.cola.put(("historial", resumen, mensajes))
            except Exception as exc:
                if resumen is not None:
                    self.cola.put(("historial_error", resumen, str(exc)))
                else:
                    self.cola.put(("fallo_historial", str(exc)))
        threading.Thread(target=trabajo, daemon=True).start()

    def nueva_conversacion(self):
        if self.cargando or self.cargando_historial or not self.inicializado:
            return
        self.cargando_historial = True
        self._controles_turno(False)
        def trabajo():
            try:
                resumen = self.puente.solicitud("POST", "/api/conversaciones", {
                    "accion": "nueva", "conversacion_id": self.conversacion_id,
                })
                self.cola.put(("historial", resumen, []))
            except Exception as exc:
                self.cola.put(("fallo_historial", str(exc)))
        threading.Thread(target=trabajo, daemon=True).start()

    def enviar(self):
        if self.cargando or not self.entrada:
            return
        if not self.inicializado:
            if self.estado:
                self.estado.configure(text="Espera a que Kori termine de conectar.", style="Panel.Muted.TLabel")
            return
        texto = self.entrada.get("1.0", "end").strip()
        if not texto and not self.adjuntos_pendientes:
            return
        if not texto:
            texto = "Analiza los documentos adjuntos y ayúdame con su contenido."
        cerebro = ("local", "nube", "claude_code", "compatible")[max(0, self.selector_modelo.current())]
        listo, motivo = self._proveedor_listo(cerebro)
        if not listo:
            if self.estado_proveedor:
                self.estado_proveedor.configure(text=motivo, style="Warning.TLabel")
            if cerebro == "nube" and not self.estado_info.get("nube", {}).get("configurada"):
                self.abrir_ajustes()
            elif cerebro == "compatible" and not self.estado_info.get("compatible", {}).get("configurada"):
                self.abrir_ajustes()
            elif cerebro == "local":
                self.abrir_modelos_locales()
            return
        adjuntos = list(self.adjuntos_pendientes)
        proveedor_local = (cerebro == "local" or
                           (cerebro == "compatible" and self._compatible_local(
                               self.estado_info.get("compatible", {}).get("url", ""))))
        if adjuntos and not proveedor_local:
            proveedor = {"nube": "Anthropic", "claude_code": "Claude Code",
                         "compatible": "el servidor compatible configurado"}.get(cerebro, "el proveedor seleccionado")
            nombres = ", ".join(a["nombre"] for a in adjuntos)
            continua = messagebox.askyesno(
                "Confirmar envío de documentos",
                f"Al continuar, el mensaje y el texto extraído de estos documentos se enviarán a {proveedor}:\n\n{nombres}\n\n¿Continuar?",
                parent=self.ventana_chat,
            )
            if not continua:
                return
        texto_visible = texto + ("\n\nDocumentos: " + ", ".join(a["nombre"] for a in adjuntos) if adjuntos else "")
        self.entrada.delete("1.0", "end")
        if self.descanso_manual:
            self.descanso_manual = False
        self._actualizar_estado_mascota("pensando")
        self._agregar(texto_visible, "usuario", "Tú\n")
        self._agregar("", "kori", "Kori\n")
        self.cargando = True
        self._limpiar_actividad()
        self._inicio_turno = time.monotonic()
        self._actualizar_actividad("Preparando el mensaje y el contexto del proyecto", ocupado=True)
        self._controles_turno(True)
        threading.Thread(target=self._enviar_hilo,
                         args=(texto, cerebro, self.conversacion_id, [a["id"] for a in adjuntos]), daemon=True,
                         name="kori-chat-stream").start()

    def _proveedor_listo(self, cerebro):
        cfg = self.estado_info
        if cerebro == "local":
            local = cfg.get("local", {})
            if not local.get("ok"):
                return False, "Ollama no responde todavía; revisa Modelos locales."
            if not local.get("modelo_presente"):
                return False, f"Falta el modelo {local.get('modelo', 'local')}; instálalo desde Modelos locales."
        elif cerebro == "nube":
            if cfg.get("sin_internet"):
                return False, "Modo sin internet: selecciona Local."
            if not cfg.get("nube", {}).get("configurada"):
                return False, "Falta la clave de Anthropic; abre Ajustes."
        elif cerebro == "claude_code":
            if cfg.get("sin_internet"):
                return False, "Modo sin internet: selecciona Local."
            if not cfg.get("claude_code", {}).get("instalado"):
                return False, "Claude Code CLI no está instalado."
            proyecto = next((p for p in self.proyectos if p.get("id") == cfg.get("proyecto_activo")), None)
            if not proyecto or not proyecto.get("carpeta_ok"):
                return False, "Elige un proyecto con carpeta disponible en la fila Proyecto."
        elif cerebro == "compatible":
            if cfg.get("sin_internet") and not self._compatible_local(cfg.get("compatible", {}).get("url")):
                return False, "Modo sin internet: el proveedor debe estar en localhost."
            if not cfg.get("compatible", {}).get("configurada"):
                return False, "Configura la URL y el modelo compatibles en Ajustes."
        return True, ""

    def _controles_turno(self, ocupado):
        bloqueado = ocupado or self.cargando_historial or self.cambiando_proyecto or not self.inicializado
        if self.boton_enviar:
            self.boton_enviar.configure(state="disabled" if bloqueado else "normal")
        if self.boton_detener:
            self.boton_detener.configure(state="normal" if ocupado else "disabled")
        if self.boton_adjuntar:
            solo_lectura = self.estado_info.get("permisos") == "lectura"
            self.boton_adjuntar.configure(state="disabled" if bloqueado or solo_lectura else "normal")
        if self.selector_proyecto:
            self.selector_proyecto.configure(state="disabled" if bloqueado else "readonly")
        if self.selector_modelo:
            self.selector_modelo.configure(state="disabled" if bloqueado else "readonly")
        if self.selector:
            self.selector.configure(state="disabled" if bloqueado else "readonly")
        if self.boton_nueva:
            self.boton_nueva.configure(state="disabled" if bloqueado else "normal")
        if self.estado:
            if ocupado:
                texto, estilo = "Kori está trabajando…", "Panel.Info.TLabel"
            elif self.cargando_historial:
                texto, estilo = "Cargando conversación…", "Panel.Info.TLabel"
            elif self.cambiando_proyecto:
                texto, estilo = "Actualizando proyecto…", "Panel.Info.TLabel"
            elif self.inicializado:
                texto, estilo = "Kori · conectada", "Panel.Status.TLabel"
            else:
                texto, estilo = "Conectando…", "Panel.Muted.TLabel"
            self.estado.configure(text=texto, style=estilo)

    def _enviar_hilo(self, texto, cerebro, ident, archivos=()):
        conexion = None
        try:
            conexion, respuesta = self.puente.solicitud("POST", "/api/chat", {
                "texto": texto, "cerebro": cerebro, "conversacion_id": ident, "archivos": list(archivos),
            }, stream=True)
            if archivos:
                self.cola.put(("adjuntos_enviados", list(archivos)))
            while True:
                linea = respuesta.readline()
                if not linea:
                    break
                if linea.strip():
                    self.cola.put(("evento", json.loads(linea.decode("utf-8", "replace"))))
            self.cola.put(("fin_turno",))
        except Exception as exc:
            self.cola.put(("fallo_turno", str(exc)))
        finally:
            if conexion:
                conexion.close()

    def detener(self):
        ident = self.conversacion_id
        if self.boton_detener:
            self.boton_detener.configure(state="disabled")
        if self.estado:
            self.estado.configure(text="Deteniendo el turno…", style="Panel.Warning.TLabel")
        self._actualizar_actividad("Deteniendo de forma segura", ocupado=False)
        threading.Thread(target=lambda: self._post_en_cola("/api/detener", {"conversacion_id": ident}),
                         daemon=True).start()

    def _post_en_cola(self, ruta, cuerpo):
        try:
            self.puente.solicitud("POST", ruta, cuerpo)
        except Exception as exc:
            self.cola.put(("fallo", str(exc)))

    def _mostrar_aprobacion(self, evento):
        detalle = evento.get("detalle") or {}
        resumen = detalle.get("aviso") or detalle.get("descripcion") or "Revisa la acción solicitada y sus argumentos."
        if detalle.get("riesgoso"):
            riesgos = ", ".join(detalle.get("riesgos") or ["puede realizar cambios importantes"])
            resumen += " Riesgos: " + riesgos + "."
        args = json.dumps({"argumentos": evento.get("args", {}), "vista previa": detalle},
                          ensure_ascii=False, indent=2)
        tarjeta = ttk.LabelFrame(self.acciones, text=f"Permiso requerido · {evento.get('nombre', 'acción')}",
                                 padding=10, style="Approval.TLabelframe")
        tarjeta.pack(fill="x", pady=(4, 0))
        ttk.Label(tarjeta, text=resumen, wraplength=max(320, self.ventana_chat.winfo_width() - 80),
                  style="Panel.TLabel").pack(anchor="w")
        vista = tk.Text(tarjeta, height=7, wrap="word", bg=self.PALETA["terminal"],
                        fg=self.PALETA["ambar"], relief="flat", padx=10, pady=8, font=("Consolas", 9))
        vista.insert("1.0", args)
        vista.configure(state="disabled")
        barra = ttk.Scrollbar(tarjeta, orient="vertical", command=vista.yview)
        vista.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y", pady=6)
        vista.pack(fill="x", pady=6, expand=True)
        botones = ttk.Frame(tarjeta)
        botones.pack(fill="x")
        ttk.Label(botones, text="Kori espera tu permiso para continuar.", style="Muted.TLabel").pack(side="left")
        ttk.Button(botones, text="Rechazar", command=lambda: self._resolver_aprobacion(evento, False, tarjeta)).pack(side="right")
        ttk.Button(botones, text="Aprobar", style="Accent.TButton",
                   command=lambda: self._resolver_aprobacion(evento, True, tarjeta)).pack(side="right", padx=(0, 8))
        self.aprobaciones[evento.get("id", "")] = tarjeta
        self.chat.see("end")

    def _resolver_aprobacion(self, evento, aprobado, tarjeta):
        for hijo in tarjeta.winfo_children():
            for control in hijo.winfo_children():
                if isinstance(control, ttk.Button):
                    control.configure(state="disabled")
        payload = {"id": evento.get("confirmacion_id") or evento.get("id"), "aprobado": aprobado, "conversacion_id": self.conversacion_id}
        def trabajo():
            try:
                resultado = self.puente.solicitud("POST", "/api/confirmar", payload)
            except Exception as exc:
                self.cola.put(("aprobar_error", evento.get("id"), str(exc)))
                return
            if resultado.get("ok"):
                self.cola.put(("aprobar_fin", evento.get("id")))
            else:
                self.cola.put(("aprobar_fin", evento.get("id")))
                self.cola.put(("fallo", "Kori ya cerró esa solicitud de aprobación."))
        threading.Thread(target=trabajo, daemon=True).start()

    def _actualizar_panel_modelos(self, ventana, datos):
        if not ventana or not ventana.winfo_exists():
            return
        instalados = datos.get("instalados") or []
        self.modelos_locales_datos = instalados
        nombres = [str(m.get("nombre") or "") for m in instalados if m.get("nombre")]
        seleccionado = self.modelo_local_combo.get() if self.modelo_local_combo else ""
        actual = str((datos.get("actual") or {}).get("modelo") or "")
        if self.modelo_local_combo:
            self.modelo_local_combo.configure(values=nombres)
            self.modelo_local_combo.set(seleccionado if seleccionado in nombres else (actual if actual in nombres else ""))
        self._actualizar_capacidad_modelo()
        ram = datos.get("ram") or {}
        disco = datos.get("disco_libre_gb")
        if datos.get("ok"):
            detalle = f"Ollama conectado · {len(nombres)} modelo(s) · {ram.get('libre_gb', '?')} GB de RAM libre"
            if disco is not None:
                detalle += f" · {disco} GB libres en disco"
        else:
            detalle = "Ollama no responde. Inícialo en este equipo y vuelve a actualizar."
        descarga = datos.get("descarga") or {}
        if descarga.get("activa"):
            if descarga.get("total"):
                porcentaje = int(100 * descarga.get("completado", 0) / max(1, descarga["total"]))
                texto_descarga = f"Descargando {descarga.get('modelo', '')} · {porcentaje}% · {descarga.get('estado', '')}"
                if self.progreso_modelos_locales:
                    self.progreso_modelos_locales.configure(mode="determinate", value=porcentaje)
            else:
                texto_descarga = f"Descargando {descarga.get('modelo', '')} · {descarga.get('estado', 'preparando')}"
                if self.progreso_modelos_locales:
                    self.progreso_modelos_locales.configure(mode="determinate", value=0)
            detalle = texto_descarga
        elif descarga.get("estado") == "error" and descarga.get("error"):
            detalle = "Descarga fallida: " + str(descarga["error"])
            if self.progreso_modelos_locales:
                self.progreso_modelos_locales.configure(value=0)
        elif descarga.get("estado") == "cancelada":
            detalle = "Descarga cancelada. El modelo puede quedar incompleto; actualiza la lista antes de usarlo."
            if self.progreso_modelos_locales:
                self.progreso_modelos_locales.configure(value=0)
        elif self.progreso_modelos_locales:
            self.progreso_modelos_locales.configure(mode="determinate", value=0)
        if actual and actual not in nombres and not descarga.get("activa"):
            detalle += f" · Falta instalar el modelo configurado: {actual}."
        if self.estado_modelos_locales:
            self.estado_modelos_locales.configure(text=detalle,
                                                  style="Status.TLabel" if datos.get("ok") else "Warning.TLabel")
        activo = bool(descarga.get("activa"))
        if self.boton_descargar_local:
            self.boton_descargar_local.configure(state="disabled" if activo or not datos.get("ok") else "normal")
        if self.boton_cancelar_descarga:
            self.boton_cancelar_descarga.configure(state="normal" if activo else "disabled")

    def _actualizar_capacidad_modelo(self, _evento=None):
        if not self.etiqueta_capacidad_modelo or not self.etiqueta_capacidad_modelo.winfo_exists():
            return
        nombre = self.modelo_local_combo.get().strip() if self.modelo_local_combo else ""
        modelo = next((m for m in self.modelos_locales_datos if str(m.get("nombre") or "") == nombre), None)
        if not modelo:
            self.etiqueta_capacidad_modelo.configure(text="Selecciona un modelo instalado para ver sus capacidades.",
                                                      style="Muted.TLabel")
            return
        herramientas = bool(modelo.get("herramientas"))
        capacidad = "Admite herramientas de Kori" if herramientas else "Compatibilidad con herramientas no detectada"
        contexto = modelo.get("contexto_max")
        try:
            contexto = int(contexto) if contexto else 0
        except (TypeError, ValueError):
            contexto = 0
        detalle = capacidad + (f" · contexto máximo estimado: {contexto:,} tokens" if contexto > 0 else "")
        self.etiqueta_capacidad_modelo.configure(
            text=detalle,
            style="Status.TLabel" if herramientas else "Warning.TLabel")

    def _actualizar_progreso_descarga(self, ventana, descarga):
        if not ventana or not ventana.winfo_exists():
            return
        activo = bool(descarga.get("activa"))
        if activo:
            total = int(descarga.get("total") or 0)
            completado = int(descarga.get("completado") or 0)
            porcentaje = int(100 * completado / total) if total else 0
            mensaje = f"Descargando {descarga.get('modelo', '')}"
            if total:
                mensaje += f" · {porcentaje}%"
            if descarga.get("estado"):
                mensaje += f" · {descarga['estado']}"
            if self.progreso_modelos_locales:
                self.progreso_modelos_locales.configure(mode="determinate", value=porcentaje)
            if self.boton_descargar_local:
                self.boton_descargar_local.configure(state="disabled")
            if self.boton_cancelar_descarga:
                self.boton_cancelar_descarga.configure(state="normal")
        elif descarga.get("estado") == "error":
            mensaje = "Descarga fallida: " + str(descarga.get("error") or "error desconocido")
            if self.progreso_modelos_locales:
                self.progreso_modelos_locales.configure(value=0)
        elif descarga.get("estado") == "cancelada":
            mensaje = "Descarga cancelada. Actualiza la lista antes de usar el modelo."
            if self.progreso_modelos_locales:
                self.progreso_modelos_locales.configure(value=0)
        else:
            mensaje = "Actualizando modelos instalados…"
        if self.estado_modelos_locales:
            self.estado_modelos_locales.configure(text=mensaje, style="Info.TLabel" if activo else "Warning.TLabel")

    def _mostrar_resultados_biblioteca(self, ventana, datos):
        if not ventana or not ventana.winfo_exists() or not self.resultados_biblioteca:
            return
        resultados = datos.get("resultados") or []
        texto = ""
        for resultado in resultados:
            ubicacion = []
            if resultado.get("pagina"):
                ubicacion.append(f"página {resultado['pagina']}")
            if resultado.get("linea"):
                ubicacion.append(f"línea {resultado['linea']}")
            sufijo = " · ".join(ubicacion)
            texto += f"{resultado.get('archivo', 'Documento')}{' · ' + sufijo if sufijo else ''}\n"
            texto += str(resultado.get("extracto") or "") + "\n\n"
        self.resultados_biblioteca.configure(state="normal")
        self.resultados_biblioteca.delete("1.0", "end")
        self.resultados_biblioteca.insert("1.0", texto.strip() or "No encontré coincidencias. Prueba otros términos.")
        self.resultados_biblioteca.configure(state="disabled")
        if self.estado_biblioteca:
            metodo = datos.get("metodo") or "búsqueda local"
            self.estado_biblioteca.configure(text=f"{len(resultados)} resultado(s) · {metodo}")

    def _procesar_cola(self):
        try:
            while True:
                item = self.cola.get_nowait()
                tipo = item[0]
                if tipo == "inicial":
                    _tipo, estado, resumen, mensajes, proyectos = item
                    self.inicializado = True
                    self._actualizar_estado_mascota("lista")
                    self.estado_info = estado
                    self._actualizar_selector(resumen)
                    self._agregar_mensajes(mensajes)
                    cerebro = estado.get("cerebro", "local")
                    self.selector_modelo.current({"local": 0, "nube": 1, "claude_code": 2, "compatible": 3}.get(cerebro, 0))
                    self._actualizar_proyectos(proyectos, estado.get("proyecto_activo", ""))
                    self._controles_turno(False)
                    if self.boton_reintentar:
                        self.boton_reintentar.pack_forget()
                elif tipo == "historial":
                    _, resumen, mensajes = item
                    self.cargando_historial = False
                    self._actualizar_selector(resumen)
                    self._agregar_mensajes(mensajes)
                    self._controles_turno(False)
                elif tipo == "historial_recarga":
                    _, ident, resumen, mensajes = item
                    if ident == self.conversacion_id:
                        resumen["activa"] = ident
                        self._actualizar_selector(resumen)
                        self._agregar_mensajes(mensajes)
                elif tipo == "historial_error":
                    _, resumen, mensaje = item
                    self.cargando_historial = False
                    self._actualizar_selector(resumen)
                    self._agregar_mensajes([])
                    self._agregar("La conversación se abrió, pero no pude cargar sus mensajes: " + mensaje, "sistema")
                    self._controles_turno(False)
                elif tipo == "fallo_historial":
                    self.cargando_historial = False
                    if self.selector:
                        actual = next((et for et, ident in self.titulos_historial.items()
                                       if ident == self.conversacion_id), "")
                        self.selector.set(actual)
                    self._agregar("No pude cambiar la conversación: " + item[1], "sistema")
                    self._controles_turno(False)
                elif tipo == "evento":
                    self._manejar_evento(item[1])
                elif tipo == "fin_turno":
                    self._vaciar_buffer_respuesta()
                    self.cargando = False
                    self._actualizar_estado_mascota("lista")
                    duracion = max(0, int(time.monotonic() - self._inicio_turno)) if self._inicio_turno else 0
                    self._actualizar_actividad(f"Respuesta lista · {duracion} s", ocupado=False)
                    self._controles_turno(False)
                    threading.Thread(target=self._recargar_historial, daemon=True).start()
                elif tipo == "fallo_turno":
                    self._vaciar_buffer_respuesta()
                    self.cargando = False
                    self._actualizar_estado_mascota("error")
                    self._actualizar_actividad("Turno interrumpido", ocupado=False)
                    self._controles_turno(False)
                    if self.estado:
                        self.estado.configure(text="Respuesta interrumpida", style="Panel.Warning.TLabel")
                    self._agregar("Error: " + item[1], "sistema")
                elif tipo == "fallo":
                    self._actualizar_estado_mascota("error")
                    self._agregar("No pude conectar con Kori: " + item[1], "sistema")
                    if not self.inicializado:
                        if self.estado:
                            self.estado.configure(text="Kori no responde", style="Panel.Warning.TLabel")
                        if self.boton_reintentar:
                            self.boton_reintentar.configure(state="normal")
                            self.boton_reintentar.pack(side="right", padx=(0, 8))
                elif tipo == "ajustes_ok":
                    self._agregar(item[1], "sistema")
                    self.estado_info = item[3]
                    if item[3].get("sin_internet") and self.selector_modelo:
                        self.selector_modelo.current(0)
                    self.actualizar_estado_proveedor()
                    try:
                        item[2].destroy()
                    except tk.TclError:
                        pass
                elif tipo == "ajustes_error":
                    try:
                        item[2].configure(text=item[1])
                    except tk.TclError:
                        pass
                elif tipo == "archivos_procesados":
                    _, adjuntar_al_chat, cargados, errores = item
                    if adjuntar_al_chat:
                        self.adjuntos_pendientes.extend(cargados)
                        self._pintar_adjuntos_pendientes()
                        self.actualizar_estado_proveedor()
                    self._controles_turno(self.cargando)
                    if cargados:
                        resumen = f"{len(cargados)} documento(s) procesado(s) localmente."
                        if adjuntar_al_chat:
                            resumen += " Se incluirán en el próximo mensaje."
                        self._agregar(resumen, "sistema")
                    if errores:
                        self._agregar("No pude importar: " + " · ".join(errores), "sistema")
                    if self.ventana_biblioteca and self.ventana_biblioteca.winfo_exists():
                        self._cargar_biblioteca_async(self.ventana_biblioteca)
                elif tipo == "adjuntos_enviados":
                    ids = set(item[1])
                    self.adjuntos_pendientes = [a for a in self.adjuntos_pendientes if a["id"] not in ids]
                    self._pintar_adjuntos_pendientes()
                elif tipo == "biblioteca_lista":
                    _, ventana, datos, *mensaje = item
                    if ventana.winfo_exists() and self.arbol_biblioteca and self.arbol_biblioteca.winfo_exists():
                        for ident in self.arbol_biblioteca.get_children():
                            self.arbol_biblioteca.delete(ident)
                        archivos = datos.get("archivos") or []
                        for archivo in archivos:
                            fecha = ""
                            try:
                                fecha = time.strftime("%d %b %Y", time.localtime(float(archivo.get("creado") or 0)))
                            except (TypeError, ValueError, OSError):
                                pass
                            self.arbol_biblioteca.insert("", "end", iid=archivo["id"], values=(
                                archivo.get("nombre", "Documento"), archivo.get("paginas", 0),
                                f"{int(archivo.get('caracteres') or 0):,}", fecha))
                        if self.estado_biblioteca:
                            texto = mensaje[0] if mensaje else f"{datos.get('total', len(archivos))} documento(s) en la biblioteca."
                            self.estado_biblioteca.configure(text=texto)
                elif tipo == "biblioteca_busqueda":
                    self._mostrar_resultados_biblioteca(item[1], item[2])
                elif tipo == "biblioteca_error":
                    _, ventana, mensaje = item
                    if ventana.winfo_exists() and self.estado_biblioteca:
                        self.estado_biblioteca.configure(text="No pude acceder a la biblioteca: " + mensaje)
                elif tipo == "respaldos_lista":
                    _, ventana, datos = item
                    if ventana.winfo_exists() and self.arbol_respaldos and self.arbol_respaldos.winfo_exists():
                        for ident in self.arbol_respaldos.get_children():
                            self.arbol_respaldos.delete(ident)
                        self.respaldos_por_id = {str(r.get("id")): r for r in datos if isinstance(r, dict) and r.get("id")}
                        for ident, respaldo in self.respaldos_por_id.items():
                            self.arbol_respaldos.insert("", "end", iid=ident, values=(
                                respaldo.get("fecha", ""), respaldo.get("accion", "Cambio"),
                                respaldo.get("nombre", "Archivo"), respaldo.get("destino", "")))
                        cantidad = len(self.respaldos_por_id)
                        if self.estado_respaldos:
                            self.estado_respaldos.configure(text=(
                                f"{cantidad} respaldo(s) disponible(s)." if cantidad else
                                "Todavía no hay respaldos. Kori los crea antes de modificar archivos."))
                        if self.boton_restaurar_respaldo:
                            self.boton_restaurar_respaldo.configure(state="disabled")
                elif tipo == "respaldo_restaurado":
                    _, ventana, resultado = item
                    if ventana.winfo_exists():
                        destino = str(resultado.get("destino") or "el archivo seleccionado")
                        if self.estado_respaldos:
                            self.estado_respaldos.configure(text=f"Archivo restaurado: {destino}. Se conservó el estado anterior en otro respaldo.")
                        self._agregar("Respaldo restaurado: " + destino, "sistema")
                        self._cargar_respaldos_async(ventana)
                elif tipo == "respaldos_error":
                    _, ventana, mensaje = item
                    if ventana.winfo_exists() and self.estado_respaldos:
                        self.estado_respaldos.configure(text="No pude completar la operación de respaldo: " + mensaje,
                                                        style="Warning.TLabel")
                        if self.boton_restaurar_respaldo and self.arbol_respaldos and self.arbol_respaldos.selection():
                            self.boton_restaurar_respaldo.configure(state="normal")
                elif tipo == "modelos_locales":
                    self._actualizar_panel_modelos(item[1], item[2])
                elif tipo == "progreso_descarga_local":
                    self._actualizar_progreso_descarga(item[1], item[2])
                elif tipo == "modelos_locales_error":
                    _, ventana, mensaje = item
                    self.descarga_local_activa = False
                    if ventana and ventana.winfo_exists() and self.estado_modelos_locales:
                        self.estado_modelos_locales.configure(text="No pude conectar con Ollama: " + mensaje,
                                                              style="Warning.TLabel")
                        if self.boton_descargar_local:
                            self.boton_descargar_local.configure(state="normal")
                        if self.boton_cancelar_descarga:
                            self.boton_cancelar_descarga.configure(state="disabled")
                elif tipo == "modelos_locales_aviso":
                    _, ventana, mensaje = item
                    if ventana and ventana.winfo_exists() and self.estado_modelos_locales:
                        self.estado_modelos_locales.configure(text=mensaje, style="Info.TLabel")
                elif tipo == "modelo_local_aplicado":
                    _, ventana, estado, modelos = item
                    self.estado_info = estado
                    if self.selector_modelo:
                        self.selector_modelo.current(0)
                    self.actualizar_estado_proveedor()
                    self._actualizar_panel_modelos(ventana, modelos)
                    self._agregar("Modelo local activado: " + str((modelos.get("actual") or {}).get("modelo", "")), "sistema")
                elif tipo == "descarga_local_terminada":
                    _, _ventana = item
                    self.descarga_local_activa = False
                elif tipo == "aprobar_fin":
                    tarjeta = self.aprobaciones.pop(item[1], None)
                    if tarjeta:
                        tarjeta.destroy()
                elif tipo == "aprobar_error":
                    tarjeta = self.aprobaciones.get(item[1])
                    if tarjeta:
                        for hijo in tarjeta.winfo_children():
                            for control in hijo.winfo_children():
                                if isinstance(control, ttk.Button):
                                    control.configure(state="normal")
                    self._agregar("No pude enviar la aprobación. Kori no habrá ejecutado la acción; puedes volver a intentarlo. " + item[2], "sistema")
                elif tipo == "proyecto":
                    _, estado, proyectos = item
                    self.cambiando_proyecto = False
                    self.estado_info = estado
                    self._actualizar_proyectos(proyectos, estado.get("proyecto_activo", ""))
                    self._controles_turno(False)
                elif tipo == "proyecto_error":
                    self.cambiando_proyecto = False
                    if self.selector_proyecto:
                        self._actualizar_proyectos(self.proyectos, self.estado_info.get("proyecto_activo", ""))
                    self._controles_turno(False)
                    self._agregar("No pude cambiar el proyecto: " + item[1], "sistema")
        except queue.Empty:
            pass
        self.root.after(100, self._procesar_cola)

    def _manejar_evento(self, evento):
        tipo = evento.get("t")
        if tipo == "tok":
            if self.estado_mascota != "respondiendo":
                self._actualizar_estado_mascota("respondiendo")
            if self.estado:
                self.estado.configure(text="Kori está respondiendo…", style="Panel.Info.TLabel")
            if self._actividad_base != "Redactando la respuesta":
                self._actualizar_actividad("Redactando la respuesta", ocupado=False)
            self._buffer_respuesta += str(evento.get("v", ""))
            if self._temporizador_buffer is None:
                self._temporizador_buffer = self.root.after(45, self._vaciar_buffer_respuesta)
            return

        # Mantiene el orden visual entre el texto transmitido y las acciones.
        self._vaciar_buffer_respuesta()
        if tipo == "pensando":
            if self.estado_mascota != "pensando":
                self._actualizar_estado_mascota("pensando")
            if self.estado:
                self.estado.configure(text="Kori está pensando…", style="Panel.Info.TLabel")
            proveedor = max(0, self.selector_modelo.current()) if self.selector_modelo else 0
            if proveedor == 1:
                modelo = self.estado_info.get("nube", {}).get("modelo") or "Claude"
            elif proveedor == 2:
                modelo = "Claude Code"
            elif proveedor == 3:
                modelo = self.estado_info.get("compatible", {}).get("modelo") or "API compatible"
            else:
                modelo = self.estado_info.get("local", {}).get("modelo") or "modelo local"
            self._actualizar_actividad(f"Pensando con {modelo}", ocupado=True)
        elif tipo == "herr":
            if evento.get("confirmar"):
                self._actualizar_estado_mascota("aprobacion")
            self._registrar_actividad_herramienta(evento)
            if evento.get("confirmar"):
                self._mostrar_aprobacion(evento)
        elif tipo == "herr_fin":
            if not self.aprobaciones:
                self._actualizar_estado_mascota("pensando")
            ident = str(evento.get("id") or "")
            registro = self.actividades.get(ident)
            if registro:
                if evento.get("rechazada"):
                    estado, estilo = "No aprobada", "Warning.TLabel"
                elif evento.get("ok"):
                    estado, estilo = "Completada", "Status.TLabel"
                else:
                    estado, estilo = "Requiere atención", "Warning.TLabel"
                registro["estado"].configure(text=estado, style=estilo)
                salida = " ".join(str(evento.get("salida") or "").split())
                if salida:
                    registro["detalle"].configure(text=salida[:220] + ("…" if len(salida) > 220 else ""))
            if evento.get("mostrar") and evento.get("salida"):
                self._agregar("Resultado de la herramienta:\n" + str(evento["salida"])[:1800], "herramienta")
            self._actualizar_actividad("Kori continúa con el análisis", ocupado=True)
        elif tipo == "traza":
            self._mostrar_transparencia(evento.get("transparencia") or {})
            self._actualizar_actividad("Respuesta lista", ocupado=False)
        elif tipo == "ritmo":
            velocidad = evento.get("tps")
            if velocidad:
                self._actualizar_actividad(f"Respuesta generada · {velocidad} tokens/s", ocupado=False)
        elif tipo == "skill":
            self._agregar("Guía activa: " + str(evento.get("nombre", "")), "sistema")
            self._actualizar_actividad("Aplicando una guía especializada", ocupado=True)
        elif tipo in ("aviso", "error"):
            if tipo == "error":
                self._actualizar_estado_mascota("error")
                self._actualizar_actividad("Kori encontró un problema", ocupado=False)
            else:
                self._actualizar_actividad("Revisando una limitación del entorno", ocupado=True)
            self._agregar(evento.get("v", "Kori informó un error."), "sistema")

    def _mostrar_transparencia(self, transparencia):
        servicio = str(transparencia.get("servicio") or "Modelo seleccionado")
        modelo = str(transparencia.get("modelo") or "")
        destino = "proveedor externo" if transparencia.get("destino_externo") else "procesamiento local"
        self._agregar(f"Modelo: {servicio}{' · ' + modelo if modelo else ''} · {destino}", "sistema")
        fuentes = transparencia.get("fuentes") or []
        if fuentes:
            self._agregar("Fuentes consultadas:", "fuentes")
            for fuente in fuentes[:8]:
                if not isinstance(fuente, dict):
                    continue
                titulo = str(fuente.get("titulo") or fuente.get("ruta") or fuente.get("url") or fuente.get("fuente") or "Fuente local")
                if len(titulo) > 220:
                    titulo = titulo[:217] + "…"
                self._agregar("• " + titulo, "fuentes")

    def _recargar_historial(self):
        ident = self.conversacion_id
        try:
            resumen = self.puente.solicitud("GET", "/api/conversaciones?activa=" + ident)
            mensajes = self.puente.solicitud("GET", "/api/historial?id=" + ident)
            self.cola.put(("historial_recarga", ident, resumen, mensajes))
        except Exception:
            pass

    def _salida_limpia(self):
        try:
            self.puente.cerrar()
        except Exception:
            pass

    def salir(self):
        if messagebox.askyesno("Salir de Kori", "¿Quieres cerrar la mascota y Kori?"):
            self.root.withdraw()
            threading.Thread(target=self._salida_limpia, daemon=True).start()
            self.root.after(150, self.root.destroy)


def main():
    handle_mutex = None
    if kori.ES_WINDOWS:
        try:
            import ctypes
            handle_mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\KoriDesktopApp")
            if ctypes.windll.kernel32.GetLastError() == 183:
                root = tk.Tk()
                root.withdraw()
                messagebox.showinfo("Kori ya está abierto", "La mascota de Kori ya se está ejecutando.")
                root.destroy()
                return
        except Exception:
            handle_mutex = None
    if kori.ES_WINDOWS:
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Kryo.Kori.Desktop")
        except Exception:
            pass
    root = tk.Tk()
    root.withdraw()
    puente = None
    try:
        puente = PuenteKori()
        app = MascotaKori(root, puente)  # noqa: F841 - conserva la aplicación durante mainloop
    except Exception as exc:
        if puente:
            threading.Thread(target=puente.cerrar, daemon=True).start()
        messagebox.showerror("Kori no pudo iniciar", f"No se pudo preparar Kori.\n\n{exc}")
        root.destroy()
        return
    root.mainloop()
    if kori.SERVIDOR is puente.servidor:
        puente.cerrar()
    if handle_mutex:
        try:
            import ctypes
            ctypes.windll.kernel32.CloseHandle(handle_mutex)
        except Exception:
            pass


if __name__ == "__main__":
    main()
