#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ventana instalable de Kori que muestra la interfaz web local completa."""
from __future__ import annotations

import tkinter as tk
import webbrowser
from tkinter import messagebox, ttk

import kori
from desktop_bridge import PuenteKori
from mascota_ventana import ApiMascota, ControlMascota


TITULO = "Kori — Asistente local"
ID_APLICACION = "Kryo.Kori.Desktop"
URL_WEBVIEW2 = "https://developer.microsoft.com/microsoft-edge/webview2/"


def _mensaje_inicio(titulo: str, mensaje: str) -> None:
    ventana = tk.Tk()
    ventana.withdraw()
    messagebox.showinfo(titulo, mensaje, parent=ventana)
    ventana.destroy()


def _instancia_unica():
    if not kori.ES_WINDOWS:
        return None, False
    try:
        import ctypes

        handle = ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\KoriDesktopApp")
        repetida = ctypes.windll.kernel32.GetLastError() == 183
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(ID_APLICACION)
        return handle, repetida
    except Exception:
        return None, False


def _mostrar_fallback(url: str, error: Exception) -> None:
    """Mantiene el servidor local vivo y ofrece la web en el navegador si falta WebView2."""
    kori.preparar_log()
    print(f"[Kori] No pude abrir la ventana integrada: {error!r}")

    root = tk.Tk()
    root.title("Kori — panel local")
    root.geometry("440x250")
    root.minsize(400, 230)
    root.configure(bg="#f3efe9")
    root.iconbitmap(str(kori.STATIC / "img" / "kori.ico"))

    contenedor = ttk.Frame(root, padding=22)
    contenedor.pack(fill="both", expand=True)
    ttk.Label(contenedor, text="Kori está lista en tu navegador", font=("Segoe UI", 15, "bold")).pack(anchor="w")
    ttk.Label(
        contenedor,
        text=(
            "No se pudo iniciar la ventana integrada de Edge. La interfaz web local ya está lista; "
            "esta ventana mantiene sus servicios activos mientras la usas. Para volver a la ventana "
            "integrada, instala Microsoft Edge WebView2 Runtime."
        ),
        wraplength=380,
        justify="left",
    ).pack(anchor="w", pady=(12, 18))
    ttk.Label(contenedor, text=url, font=("Segoe UI", 9)).pack(anchor="w")
    acciones = ttk.Frame(contenedor)
    acciones.pack(fill="x", side="bottom")
    ttk.Button(acciones, text="Abrir Kori", command=lambda: webbrowser.open(url)).pack(side="left")
    ttk.Button(acciones, text="Instalar WebView2", command=lambda: webbrowser.open(URL_WEBVIEW2)).pack(side="left", padx=(8, 0))
    ttk.Button(acciones, text="Cerrar Kori", command=root.destroy).pack(side="right")
    root.protocol("WM_DELETE_WINDOW", root.destroy)
    webbrowser.open(url)
    root.mainloop()


def main() -> None:
    handle_mutex, instancia_repetida = _instancia_unica()
    if instancia_repetida:
        _mensaje_inicio("Kori ya está abierta", "La ventana de Kori ya se está ejecutando.")
        if handle_mutex:
            import ctypes

            ctypes.windll.kernel32.CloseHandle(handle_mutex)
        return

    puente = None
    try:
        puente = PuenteKori()
        url = f"http://127.0.0.1:{puente.puerto}/"
        try:
            import webview
        except ImportError as exc:
            _mostrar_fallback(url, exc)
            return

        webview.settings["ALLOW_DOWNLOADS"] = True
        webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True
        webview.settings["SHOW_DEFAULT_MENUS"] = False

        ancho_pantalla = alto_pantalla = 0
        if kori.ES_WINDOWS:
            try:
                import ctypes

                ancho_pantalla = ancho_pantalla or int(ctypes.windll.user32.GetSystemMetrics(0))
                alto_pantalla = alto_pantalla or int(ctypes.windll.user32.GetSystemMetrics(1))
            except Exception:
                pass
        ancho = max(960, min(1500, int((ancho_pantalla or 1600) * 0.88)))
        alto = max(640, min(950, int((alto_pantalla or 1000) * 0.87)))
        icono = str(kori.STATIC / "img" / "kori.ico")
        control_mascota = ControlMascota()
        api_mascota = ApiMascota(control_mascota)
        principal = webview.create_window(
            TITULO,
            url,
            width=ancho,
            height=alto,
            min_size=(900, 600),
            text_select=True,
            confirm_close=False,
            background_color="#f3efe9",
            js_api=api_mascota,
        )
        mascota = None
        if kori.ES_WINDOWS:
            try:
                mascota = webview.create_window(
                    "Mascota Kori", url + "mascota-escritorio.html", js_api=api_mascota,
                    width=220, height=260, x=max(0, (ancho_pantalla or 1200) - 250),
                    y=max(0, (alto_pantalla or 800) - 330), resizable=False,
                    frameless=True, easy_drag=False, on_top=True, transparent=True,
                    shadow=False, focus=False, background_color="#f3efe9",
                )
            except Exception as exc:
                print(f"[Kori] No se pudo preparar la mascota de escritorio: {exc!r}")
        control_mascota.configurar(principal, mascota)
        principal.events.closed += control_mascota.cerrar
        perfil = kori.DATA / "webview"
        perfil.mkdir(parents=True, exist_ok=True)
        webview.start(
            gui="edgechromium" if kori.ES_WINDOWS else None,
            debug=False,
            http_server=False,
            private_mode=False,
            storage_path=str(perfil),
            icon=icono,
        )
    except Exception as exc:
        if puente is not None:
            try:
                _mostrar_fallback(f"http://127.0.0.1:{puente.puerto}/", exc)
            except Exception as error_fallback:
                kori.preparar_log()
                print(f"[Kori] También falló el navegador de respaldo: {error_fallback!r}")
                _mensaje_inicio(
                    "Kori no pudo abrir",
                    "No se pudo iniciar la ventana ni abrir el navegador. "
                    "Revisa el archivo %LOCALAPPDATA%\\Kori\\kori.log.",
                )
        else:
            _mensaje_inicio("Kori no pudo iniciar", str(exc))
    finally:
        if puente is not None:
            puente.cerrar()
        if handle_mutex:
            try:
                import ctypes

                ctypes.windll.kernel32.CloseHandle(handle_mutex)
            except Exception:
                pass


if __name__ == "__main__":
    main()
