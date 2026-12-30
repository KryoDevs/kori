"""Capa de transporte HTTP de Kori: Manejador (rutas y respuestas).

M3 paso 4 del split strangler: la clase Manejador vive aquí y kori la
reexporta, así `import kori` y `python kori.py` siguen intactos. La lógica
de dominio no se duplica: los métodos resuelven los nombres vivos
(CONV, TOKEN, config(), auditar(), HERRAMIENTAS...) a través del módulo
kori en tiempo de llamada. Este módulo se importa siempre desde kori
(raíz de composición); no está pensado para importarse primero.
"""

from http.server import BaseHTTPRequestHandler
import base64
import datetime
import hashlib
import ipaddress
import json
import mimetypes
import os
import platform
import re
import secrets
import sys
import threading
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

import actualizaciones
import adaptadores_ia
import bitacora
import claude_code
import confianza
import control_mouse
import cowork
import diagnostico_sistema
import lectura_pantalla
import politica_permisos
import reglas
import rutinas
import comandos
import seguridad
import taller
import voz_local
from errores import ErrorHerramienta
from version import VERSION

import kori


class CuerpoGrande(ErrorHerramienta):
    pass


class Manejador(BaseHTTPRequestHandler):
    server_version = f"Kori/{VERSION}"

    def setup(self):
        super().setup()
        self.connection.settimeout(30)

    def log_message(self, *_):
        pass

    # ---- utilidades
    def _host_valido(self):
        if kori.PERMITIR_REMOTO:
            return True
        host = (self.headers.get("Host") or "").split(":")[0].lower()
        return host in ("127.0.0.1", "localhost")

    def _acceso_remoto(self):
        if not kori.PERMITIR_REMOTO:
            return True
        clave = os.environ.get("KORI_CLAVE_REMOTA", "")
        esperado = "Basic " + base64.b64encode(("kori:" + clave).encode()).decode()
        if len(clave) >= 16 and secrets.compare_digest(self.headers.get("Authorization", ""), esperado):
            return True
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="Kori privado", charset="UTF-8"')
        self.send_header("Content-Length", "0")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        return False

    def _autorizado(self):
        dado = self.headers.get("X-Kori-Token") or ""
        if not dado.isascii():   # cabecera no-ASCII rompería compare_digest: rechazar con 403, no caer
            return False
        return self._host_valido() and secrets.compare_digest(dado, kori.TOKEN)

    def _json(self, codigo, obj):
        cuerpo = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(cuerpo)

    def _id_conversacion(self, ident, requerido=True):
        if not ident and not requerido:
            return kori.CONV.ident
        if not isinstance(ident, str) or not re.fullmatch(r"[0-9a-f]{32}", ident):
            raise ErrorHerramienta("El identificador de conversación no es válido.")
        return ident

    def _resumen_conversaciones(self, activa):
        return {
            "activa": activa,
            "conversaciones": kori.historial_chat.listar(kori.DATA, activa),
            "ids": kori.historial_chat.ids_conversaciones(kori.DATA),
            "retencion": kori.historial_chat.MAX_CONVERSACIONES,
        }

    def _snapshot_conversacion(self, ident):
        if not kori.CONV.lock.acquire(blocking=False):
            return None
        try:
            if ident == kori.CONV.ident:
                return json.loads(json.dumps(kori.CONV.mensajes, ensure_ascii=False))
            return kori.historial_chat.cargar(kori.DATA, ident)
        finally:
            kori.CONV.lock.release()

    def _cuerpo(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError as e:
            raise ErrorHerramienta("Content-Length inválido.") from e
        if n > 2_000_000:
            raise CuerpoGrande("Máximo 2 MB por petición.")
        if n <= 0:
            raise ErrorHerramienta("Se requiere un objeto JSON.")
        try:
            d = json.loads(self.rfile.read(n).decode("utf-8"))
        except (ValueError, UnicodeError) as e:
            raise ErrorHerramienta("JSON inválido.") from e
        if not isinstance(d, dict):
            raise ErrorHerramienta("Se requiere un objeto JSON.")
        for k in (
            "texto",
            "nombre",
            "ruta",
            "descripcion",
            "titulo",
            "proyecto",
            "proyecto_id",
            "objetivo",
            "resumen",
            "accion",
            "prioridad",
            "vence",
            "id",
            "conversacion_id",
            "editar_mensaje_id",
            "cerebro",
            "perfil",
            "api_key",
            "api_key_compatible",
            "proveedor",
            "modelo_local",
            "modelo_nube",
            "compatible_url",
            "compatible_modelo",
            "proyecto_activo",
            "permisos",
            "consulta",
            "fuente",
            "trabajo",
            "version",
            "anterior",
            "formato",
            "datos",
        ):
            if k in d and d[k] is not None and not isinstance(d[k], str):
                raise ErrorHerramienta(f"{k} debe ser texto.")
        for k, maximo in (("api_key", 500), ("api_key_compatible", 500),
                          ("compatible_url", 2048), ("compatible_modelo", 200),
                          ("modelo_local", 200), ("modelo_nube", 200)):
            if isinstance(d.get(k), str) and len(d[k]) > maximo:
                raise ErrorHerramienta(f"{k} supera el límite de {maximo} caracteres.")
        if "archivos" in d:
            adjuntos = d["archivos"]
            if (not isinstance(adjuntos, list) or len(adjuntos) > taller.MAX_ARCHIVOS_CHAT
                    or not all(isinstance(i, str) and re.fullmatch(r"[0-9a-f]{32}", i) for i in adjuntos)
                    or len(set(adjuntos)) != len(adjuntos)):
                raise ErrorHerramienta(f"archivos debe ser una lista de hasta {taller.MAX_ARCHIVOS_CHAT} identificadores válidos y sin duplicados.")
        for k in (
            "aprobado",
            "hecha",
            "activa",
            "sin_internet",
            "modo_tutor",
            "confirmar",
            "confirmar_nube",
            "confirmar_reintento_interrumpido",
            "con_pruebas",
            "guardar_clave_segura",
        ):
            if k in d and not isinstance(d[k], bool):
                raise ErrorHerramienta(f"{k} debe ser booleano.")
        return d

    def _estatico(self, ruta):
        if ruta in ("/", "/index.html"):
            html = (kori.STATIC / "index.html").read_text(encoding="utf-8").replace("__KORI_TOKEN__", kori.TOKEN)
            cuerpo = html.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.send_header("Cache-Control", "no-store")
            csp = ("default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; connect-src 'self'"
                   + ("" if kori.PERMITIR_REMOTO else "; frame-ancestors 'none'"))
            self.send_header("Content-Security-Policy", csp)
            self.end_headers()
            self.wfile.write(cuerpo)
            return
        archivo = (kori.STATIC / ruta.lstrip("/")).resolve()
        if kori.STATIC.resolve() not in archivo.parents or not archivo.is_file():
            self.send_error(404)
            return
        tipo = mimetypes.guess_type(archivo.name)[0] or "application/octet-stream"
        if archivo.suffix == ".woff2":
            tipo = "font/woff2"
        elif archivo.suffix == ".webp":
            tipo = "image/webp"
        elif archivo.suffix == ".js":
            tipo = "text/javascript; charset=utf-8"
        elif archivo.suffix == ".css":
            tipo = "text/css; charset=utf-8"
        cuerpo = archivo.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(cuerpo)

    # ---- rutas
    def do_GET(self):
        if not self._acceso_remoto():
            return
        ruta = self.path.split("?")[0]
        if not self._host_valido():
            self.send_error(403)
            return
        if not ruta.startswith("/api/"):
            self._estatico(ruta)
            return
        if not self._autorizado():
            self._json(403, {"error": "No autorizado"})
            return
        if ruta == "/api/voz-local/estado":
            try:
                local = ipaddress.ip_address(self.client_address[0]).is_loopback
            except ValueError:
                local = False
            if not local:
                self._json(403, {"error": "El dictado requiere una conexión local."})
                return
            self._json(200, voz_local.estado(kori.DATA))
        elif ruta == "/api/estado":
            cfg = kori.config()
            compatible = cfg.get("compatible", {})
            try:
                url_compatible_configurada = adaptadores_ia.normalizar_base_url(compatible.get("url", ""))
            except adaptadores_ia.ErrorProveedor:
                url_compatible_configurada = ""
            compatible_bloqueada = bool(cfg.get("sin_internet") and url_compatible_configurada
                                        and not adaptadores_ia.url_es_loopback(url_compatible_configurada))
            compatible_url = "" if compatible_bloqueada else url_compatible_configurada
            exp = kori.estado_experto(cfg)
            fijo = kori.proyecto_fijado(cfg)
            self._json(200, {
                "version": VERSION,
                "sin_internet": cfg.get("sin_internet", False), "permisos": cfg.get("permisos", "desarrollo"),
                "modo_tutor": bool(cfg.get("modo_tutor", False)),
                "auto_aprobar_bajo_riesgo": bool(cfg.get("auto_aprobar_bajo_riesgo", False)),
                "idioma_respuesta": kori.preferencias_respuesta(cfg)[0],
                "detalle_respuesta": kori.preferencias_respuesta(cfg)[1], "flujo": kori.estado_flujo(),
                "cowork": {"activo": bool(kori._COWORK_ACTIVO.get("id") or kori._COWORK_INICIANDO.is_set()),
                           "iniciando": kori._COWORK_INICIANDO.is_set(),
                           "sesion_activa": kori._COWORK_ACTIVO.get("id") or ""},
                "salud_ia": kori.SALUD_IA,
                "usuario": cfg["usuario"], "cerebro": cfg["cerebro"], "local": kori.estado_local(),
                "actualizacion": ({"disponible": None, "actual": VERSION, "ultima": "", "url": ""}
                                  if cfg.get("sin_internet") or not cfg.get("verificar_actualizacion", True)
                                  else actualizaciones.estado()),
                "claude_code": claude_code.estado(),
                "nube": {"configurada": bool(kori.api_key_nube()), "modelo": cfg["nube"]["modelo"],
                         "modelos": [m["nombre"] for m in kori.MODELOS_NUBE]},
                "compatible": {"configurada": bool(compatible_url and str(compatible.get("modelo") or "").strip()),
                               "modelo": str(compatible.get("modelo") or ""), "url": compatible_url,
                               "bloqueada_sin_internet": compatible_bloqueada,
                               "clave_configurada": bool(kori.api_key_compatible())},
                "sistema": platform.system(), "datos": str(kori.DATA), "ocupado": kori.CONV.lock.locked(),
                "elegir_modelo": not kori.ELECCION["hecha"] and bool(cfg.get("preguntar_modelo", True)),
                "preguntar_modelo": bool(cfg.get("preguntar_modelo", True)),
                "buscar_web": bool(cfg["nube"].get("buscar_web", True)),
                "experto": {"modo": exp["modo"], "areas": exp["areas"], "etiqueta": exp["etiqueta"],
                            "catalogo": [{k: e[k] for k in ("id", "nombre", "corto", "desc", "sugerencias", "skills")}
                                         for e in kori.ESPECIALIDADES]},
                "proyecto_activo": fijo["id"] if fijo else "",
                "etiquetas_herramientas": {n: {"titulos": m.get("titulos") or {}, "verbos": m.get("verbos") or {}}
                                           for n, (_, m) in kori.HERRAMIENTAS.items() if isinstance(m, dict) and m.get("titulos")},
                "total_herramientas": len(kori.HERRAMIENTAS)})
        elif ruta == "/api/capacidades":
            cfg = kori.config()
            perfil = cfg.get("permisos", "desarrollo")
            capacidades = []
            for nombre, (_, meta) in sorted(kori.HERRAMIENTAS.items()):
                argumentos = {"accion": "listar"} if nombre == "taller_informes" else {}
                try:
                    politica_permisos.validar(nombre, argumentos, perfil=perfil,
                                              sin_internet=cfg.get("sin_internet", False), catalogo=kori.HERRAMIENTAS,
                                              confirmables=kori.REQUIEREN_CONFIRMACION, cambian_tareas=kori.CAMBIAN_TAREAS)
                    permitido = True
                except ErrorHerramienta:
                    permitido = False
                confirmacion = ("depende" if nombre in {"taller_informes", "probar_http"}
                                else ("si" if kori.necesita_confirmacion(nombre, argumentos) else "no"))
                capacidades.append({"nombre": nombre, "descripcion": meta.get("descripcion", ""),
                                    "perfil_permite_base": permitido, "confirmacion": confirmacion})
            self._json(200, {"perfil": perfil, "sin_internet": bool(cfg.get("sin_internet")),
                             "herramientas": capacidades, "sandbox": kori.ejecutor.estado(),
                             "limites": "Evaluación orientativa con argumentos básicos. El proyecto, el flujo, los argumentos y otras políticas pueden bloquear una acción. No es un aislamiento del sistema operativo."})
        elif ruta == "/api/sistema/resumen":
            self._json(200, diagnostico_sistema.resumen(kori.ram_bytes))
        elif ruta == "/api/autocuidado":
            self._json(200, kori.autocuidado_informe())
        elif ruta == "/api/bitacora/resumen":
            self._json(200, bitacora.resumen(kori.ruta_bitacora()))
        elif ruta == "/api/confianza":
            self._json(200, confianza.informe(kori.ruta_bitacora(), kori.DATA))
        elif ruta == "/api/reglas":
            self._json(200, {"reglas": reglas.leer(kori.DATA), "cuandos": reglas.CUANDOS})
        elif ruta == "/api/avisos":
            self._json(200, kori.avisos_proactivos())
        elif ruta == "/api/rutinas":
            self._json(200, {"rutinas": rutinas.leer(kori.DATA)})
        elif ruta == "/api/comando":
            self._comando_chat()
        elif ruta == "/api/mcp":
            self._json(200, kori.mcp_estado())
        elif ruta == "/api/spotify":
            self._json(200, kori.spotify_ahora())
        elif ruta == "/api/actualizacion":
            cfg = kori.config()
            apagado = bool(cfg.get("sin_internet")) or not cfg.get("verificar_actualizacion", True)
            consulta = ({"disponible": None, "actual": VERSION, "ultima": "", "url": "", "instalador": ""}
                        if apagado else actualizaciones.estado())
            self._json(200, {
                "actual": VERSION,
                "verificar": bool(cfg.get("verificar_actualizacion", True)),
                "sin_internet": bool(cfg.get("sin_internet")),
                "instalacion_fuente": (kori.BASE / "kori.py").is_file(),
                "congelado": bool(getattr(sys, "frozen", False)),
                "consulta": consulta,
                "consulta_edad_s": actualizaciones.edad_consulta() if not apagado else None,
                "descarga": actualizaciones.descarga_estado(),
                "listada": actualizaciones.descarga_listada(kori.DATA),
            })
        elif ruta == "/api/obsidian":
            self._json(200, kori.estado_obsidian())
        elif ruta == "/api/proyectos":
            lista = kori.proyectos()
            fijo = kori.proyecto_fijado()
            for p in lista:
                p["carpeta_ok"] = bool(p.get("ruta")) and Path(p["ruta"]).is_dir()
                p["tiene_notas"] = (kori.DATA / "notas" / f"{p['id']}.md").exists()
                info_p = kori.info_tecnica_proyecto(p["ruta"]) if p["carpeta_ok"] else {"stack": [], "rama": "", "reglas": ""}
                p["stack"] = info_p["stack"]
                p["rama"] = info_p["rama"]
                p["reglas"] = info_p.get("reglas") or ""
                p["activo"] = bool(fijo and fijo["id"] == p["id"])
            self._json(200, lista)
        elif ruta == "/api/archivos":
            self._json(200, taller.Taller(kori.DATA).accion({"accion": "listar_archivos"}))
        elif ruta == "/api/respaldos":
            self._json(200, list(reversed(kori._indice_respaldos()))[:30])
        elif ruta == "/api/exportar":
            qs = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            try:
                ident = self._id_conversacion((qs.get("id") or [""])[0], requerido=False)
                mensajes = self._snapshot_conversacion(ident)
            except (ErrorHerramienta, ValueError) as e:
                self._json(404, {"error": str(e)})
                return
            if mensajes is None:
                self._json(409, {"error": "Espera a que termine el turno antes de exportar esta conversación."})
                return
            self._json(
                200,
                {
                    "markdown": kori.exportar_conversacion_md(mensajes),
                    "archivo": f"kori-chat-{datetime.date.today().isoformat()}.md",
                },
            )
        elif ruta == "/api/tareas":
            self._json(200, kori.tareas())
        elif ruta == "/api/modelos/descarga":
            self._json(200, {"descarga": {k: v for k, v in kori.DESCARGA.items() if k != "cancelar"}})
        elif ruta == "/api/modelos":
            self._json(200, kori.resumen_modelos())
        elif ruta == "/api/skills":
            off = set(kori.config().get("skills_off") or [])
            self._json(200, [{"nombre": k["nombre"], "descripcion": k["descripcion"], "activa": k["nombre"] not in off,
                              "kb": round(len(k["cuerpo"]) / 1024, 1), "archivos": len(k["archivos"])}
                             for k in kori.skills()])
        elif ruta == "/api/perfil":
            self._json(200, {"texto": kori.perfil_texto()})
        elif ruta == "/api/proyecto/memoria":
            qs = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            try:
                proyecto = kori.buscar_proyecto((qs.get("id") or [""])[0])
                archivo = kori._archivo_notas(proyecto)
                if archivo.is_symlink():
                    raise ErrorHerramienta("La memoria del proyecto apunta a un enlace simbólico y se bloqueó.")
                texto = archivo.read_text(encoding="utf-8") if archivo.exists() else ""
            except (ErrorHerramienta, OSError) as e:
                self._json(400, {"error": str(e)})
                return
            self._json(200, {"texto": texto, "proyecto": proyecto["nombre"]})
        elif ruta == "/api/flujo":
            self._json(200, kori.estado_flujo())
        elif ruta == "/api/cowork":
            qs = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            ident = (qs.get("id") or [""])[0]
            if ident:
                sesion = kori.buscar_sesion_cowork(ident)
                self._json(200 if sesion else 404, sesion if sesion else {"error": "No existe esa sesión Cowork."})
            else:
                self._json(200, kori.estado_cowork())
        elif ruta == "/api/bitacora":
            verificacion = bitacora.verificar(kori.ruta_bitacora())
            try:
                eventos = bitacora.recientes(kori.ruta_bitacora(), 120)
            except OSError:
                eventos = []
            self._json(200, {"verificacion": verificacion, "eventos": eventos})
        elif ruta == "/api/conversaciones":
            qs = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            solicitado = (qs.get("activa") or [""])[0]
            try:
                solicitado = self._id_conversacion(solicitado, requerido=False)
            except ErrorHerramienta:
                solicitado = kori.CONV.ident
            valido = solicitado == kori.CONV.ident or kori.historial_chat.contiene(kori.DATA, solicitado)
            activa = solicitado if valido else kori.CONV.ident
            resumen = self._resumen_conversaciones(activa)
            resumen["seleccion_valida"] = valido
            self._json(200, resumen)
        elif ruta == "/api/historial":
            qs = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            try:
                ident = self._id_conversacion((qs.get("id") or [""])[0], requerido=False)
                mensajes = self._snapshot_conversacion(ident)
            except (ErrorHerramienta, ValueError) as e:
                self._json(404, {"error": str(e)})
                return
            if mensajes is None:
                self._json(409, {"error": "El historial está ocupado por un turno en curso; vuelve a intentarlo."})
                return
            self._json(200, mensajes[-kori.historial_chat.MAX_MENSAJES :])
        else:
            self._json(404, {"error": "No existe"})

    def do_POST(self):
        if not self._acceso_remoto():
            return
        origen = self.headers.get("Origin")
        if origen and urllib.parse.urlsplit(origen).netloc != self.headers.get("Host"):
            self._json(403, {"error": "Origen no permitido"})
            return
        ruta = self.path.split("?")[0]
        if not self._autorizado():
            self._json(403, {"error": "No autorizado"})
            return
        try:
            d = self._cuerpo()
            if ruta in {"/api/puntero/preparar", "/api/puntero/ejecutar", "/api/puntero/cancelar"}:
                try:
                    local = ipaddress.ip_address(self.client_address[0]).is_loopback
                except ValueError:
                    local = False
                if not local:
                    raise ErrorHerramienta("El control del puntero requiere una conexión local.")
                if ruta == "/api/puntero/cancelar":
                    self._json(200, control_mouse.control.cancelar(d.get("id")))
                else:
                    def permitir_puntero():
                        if kori.config().get("permisos", "desarrollo") != "desarrollo":
                            raise ErrorHerramienta("El puntero requiere el perfil Desarrollo.")
                    if ruta == "/api/puntero/preparar":
                        resultado = control_mouse.control.preparar(d.get("x"), d.get("y"), permitir_puntero)
                    else:
                        resultado = control_mouse.control.ejecutar(d.get("id"), d.get("confirmar"), permitir_puntero)
                    self._json(200, resultado)
            elif ruta == "/api/voz-local/transcribir":
                try:
                    local = ipaddress.ip_address(self.client_address[0]).is_loopback
                except ValueError:
                    local = False
                if not local:
                    raise ErrorHerramienta("El dictado requiere una conexión local al programa.")
                self._json(200, voz_local.transcribir(d.get("datos"), d.get("confirmar"), kori.DATA))
            elif ruta == "/api/pantalla/ocr":
                try:
                    local = ipaddress.ip_address(self.client_address[0]).is_loopback
                except ValueError:
                    local = False
                if not local:
                    raise ErrorHerramienta("La lectura de pantalla requiere una conexión local al programa.")
                self._json(200, lectura_pantalla.extraer(d.get("datos"), d.get("confirmar")))
            elif ruta == "/api/proveedores/probar-generacion":
                self._json(200, kori.probar_generacion_compatible(d))
            elif ruta == "/api/proveedores/probar":
                proveedor = d.get("proveedor")
                self._json(200, kori.diagnosticar_proveedor(proveedor, d))
            elif ruta == "/api/archivos":
                d["accion"] = "adjuntar_archivo"
                kori.validar_permisos("taller_informes", {"accion": "adjuntar_archivo"})
                resultado = taller.Taller(kori.DATA).accion(d)
                self._json(200, resultado)
            elif ruta == "/api/archivos/eliminar":
                kori.validar_permisos("taller_informes", {"accion": "eliminar_archivo"})
                resultado = taller.Taller(kori.DATA).accion({"accion": "eliminar_archivo", "id": d.get("id")})
                self._json(200, resultado)
            elif ruta == "/api/archivos/buscar":
                consulta = d.get("consulta") or ""
                proyecto = d.get("proyecto") or ""
                if len(consulta) > 200:
                    raise ErrorHerramienta("La búsqueda admite hasta 200 caracteres.")
                if proyecto:
                    resultado = kori.buscar_archivos_proyecto(proyecto, consulta)
                else:
                    resultado = taller.Taller(kori.DATA).accion({"accion": "buscar_archivos", "consulta": consulta})
                self._json(200, resultado)
            elif ruta == "/api/taller":
                accion = d.get("accion")
                kori.validar_permisos("taller_informes", d)
                if kori.config().get("permisos") == "lectura" and accion not in {"listar", "abrir", "buscar", "fuente", "comparar", "contenido", "salud", "gramatica", "descargar"}:
                    raise ErrorHerramienta("Perfil de solo lectura.")
                if accion == "descargar":
                    formato = taller.texto(d, "formato", 10, True)
                    archivo = taller.Taller(kori.DATA).descargar(taller.texto(d, "trabajo", 80, True), taller.texto(d, "version", 80, True), formato)
                    self.send_response(200)
                    self.send_header("Content-Type", "application/octet-stream")
                    self.send_header("Content-Disposition", f'attachment; filename="informe.{formato}"')
                    self.send_header("Content-Length", str(len(archivo)))
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    self.wfile.write(archivo)
                else:
                    self._json(200, taller.Taller(kori.DATA).accion(d))
            elif ruta == "/api/conversaciones":
                accion = d.get("accion")
                if accion not in {"nueva", "abrir", "renombrar", "eliminar"}:
                    raise ErrorHerramienta("Acción de historial desconocida.")
                esperado = self._id_conversacion(d.get("conversacion_id"), requerido=False)
                objetivo = self._id_conversacion(d.get("id")) if accion in {"abrir", "renombrar", "eliminar"} else ""
                if not kori.CONV.lock.acquire(blocking=False):
                    self._json(409, {"error": "Espera a que termine la respuesta antes de cambiar el historial."})
                    return
                try:
                    if esperado != kori.CONV.ident and not kori.historial_chat.contiene(kori.DATA, esperado):
                        self._json(
                            409,
                            {
                                "error": "La conversación de esta pestaña ya no está disponible. Actualiza el historial antes de continuar."
                            },
                        )
                        return
                    if accion in {"nueva", "abrir"}:
                        kori.CONV.abrir_sin_bloqueo(esperado)
                    if accion == "nueva":
                        kori.CONV.nueva_sin_bloqueo()
                    elif accion == "abrir":
                        if not kori.historial_chat.contiene(kori.DATA, objetivo):
                            self._json(404, {"error": "No existe esa conversación."})
                            return
                        kori.CONV.abrir_sin_bloqueo(objetivo)
                    elif accion == "renombrar":
                        if not kori.historial_chat.contiene(kori.DATA, objetivo):
                            self._json(404, {"error": "No existe esa conversación."})
                            return
                        kori.historial_chat.renombrar(kori.DATA, objetivo, d.get("titulo"))
                    else:
                        if objetivo == esperado:
                            self._json(
                                409, {"error": "No puedes eliminar la conversación seleccionada en esta pestaña."}
                            )
                            return
                        if not kori.historial_chat.contiene(kori.DATA, objetivo):
                            self._json(404, {"error": "No existe esa conversación."})
                            return
                        if kori.CONV.ident == objetivo:
                            kori.CONV.abrir_sin_bloqueo(esperado)
                        kori.historial_chat.eliminar(kori.DATA, objetivo, activa=esperado)
                    activa = kori.CONV.ident if accion in {"nueva", "abrir"} else esperado
                    respuesta = self._resumen_conversaciones(activa)
                finally:
                    kori.CONV.lock.release()
                self._json(200, respuesta)
            elif ruta == "/api/chat":
                self._chat(d)
            elif ruta == "/api/confirmar":
                esperado = self._id_conversacion(d.get("conversacion_id"), requerido=False)
                if esperado != kori.CONV.ident:
                    self._json(409, {"error": "La confirmación pertenece a otra conversación."})
                    return
                self._json(200, {"ok": kori.CONV.responder_confirmacion(d.get("id"), d.get("aprobado"))})
            elif ruta == "/api/detener":
                esperado = self._id_conversacion(d.get("conversacion_id"), requerido=False)
                if esperado != kori.CONV.turno_id:
                    self._json(409, {"error": "No hay un turno activo para la conversación seleccionada."})
                    return
                kori.CONV.detener.set()
                self._json(200, {"ok": True})
            elif ruta == "/api/skills":
                nombre = str(d.get("nombre") or "")
                if nombre not in {k["nombre"] for k in kori.skills()}:
                    raise ErrorHerramienta("Esa skill no existe.")
                actual = kori.leer_json("config.json", {})
                off = set(actual.get("skills_off") or [])
                off.discard(nombre) if d.get("activa") else off.add(nombre)
                actual["skills_off"] = sorted(off)
                kori.guardar_json("config.json", actual)
                self._json(200, {"ok": True})
            elif ruta == "/api/mcp":
                self._json(200, kori.mcp_accion(d.get("accion"), d.get("servidor")))
            elif ruta == "/api/spotify":
                self._json(200, kori.spotify_accion_ui(
                    d.get("accion"),
                    cliente_id=str(d.get("cliente_id") or d.get("id") or ""),
                    url=str(d.get("url") or d.get("respuesta") or ""),
                    uri=str(d.get("uri") or "")))
            elif ruta == "/api/perfil":
                texto = str(d.get("texto") or "")
                if len(texto) > 6000:
                    raise ErrorHerramienta("El perfil es muy largo (maximo 6000 caracteres).")
                with kori._lock_datos:
                    (kori.DATA / "perfil.md").write_text(texto, encoding="utf-8")
                self._json(200, {"ok": True})
            elif ruta == "/api/modelos/descargar":
                nombre = str(d.get("nombre") or "").strip().lower()
                if not kori._RE_NOMBRE_MODELO.match(nombre):
                    raise ErrorHerramienta("Nombre de modelo invalido. Ejemplo: qwen3:4b-instruct")
                if not kori.descargar_modelo_nuevo(nombre):
                    self._json(409, {"error": "Ya hay una descarga en curso."})
                    return
                self._json(200, {"ok": True})
            elif ruta == "/api/modelos/cancelar":
                self._json(200, {"ok": True, "solicitada": kori.cancelar_descarga_modelo()})
            elif ruta == "/api/modelos/borrar":
                nombre = str(d.get("nombre") or "").strip()
                if nombre in (kori.config()["local"]["modelo"], kori.config()["local"]["modelo"] + ":latest"):
                    raise ErrorHerramienta("Ese es el modelo que Kori esta usando. Cambia a otro antes de borrarlo.")
                if not kori._RE_NOMBRE_MODELO.match(nombre.lower()):
                    raise ErrorHerramienta("Nombre de modelo invalido.")
                kori.descargar_modelo_local(nombre)
                try:
                    kori._ollama("/api/delete", {"model": nombre, "name": nombre}, metodo="DELETE", timeout=30)
                except urllib.error.HTTPError as e:
                    raise ErrorHerramienta(f"Ollama no pudo borrar el modelo (HTTP {e.code}).") from None
                except Exception as e:
                    raise ErrorHerramienta(f"No se pudo borrar el modelo en Ollama ({type(e).__name__}).") from None
                kori._cache_info.pop(nombre, None)
                self._json(200, {"ok": True})
            elif ruta == "/api/actualizacion":
                accion = str(d.get("accion") or "")
                cfg = kori.config()
                if cfg.get("sin_internet") or not cfg.get("verificar_actualizacion", True):
                    raise ErrorHerramienta("El actualizador está apagado: sal del modo Sin internet y activa "
                                           "«Verificar actualizaciones» en Ajustes.")
                if accion == "buscar":
                    self._json(200, {"consulta": actualizaciones.estado(forzar=True)})
                elif accion == "descargar":
                    version = str(d.get("version") or "").strip()
                    actualizaciones.descargar_en_hilo(kori.DATA, version)
                    kori.auditar("actualizacion_descarga", {"version": version or "ultima"})
                    self._json(200, {"descarga": actualizaciones.descarga_estado()})
                elif accion == "aplicar":
                    resultado = actualizaciones.aplicar(kori.DATA, pid=os.getpid())
                    kori.auditar("actualizacion_aplicar", {"version": str(resultado.get("version") or "")})
                    self._json(200, resultado)
                    threading.Thread(target=kori.apagar, daemon=True).start()
                else:
                    raise ErrorHerramienta("Acción de actualización no reconocida; usa buscar, descargar o aplicar.")
            elif ruta == "/api/apagar":
                control_mouse.control.cancelar_todos()
                kori.CONV.detener.set()
                kori._COWORK_CANCELAR.set()
                self._json(200, {"ok": True})
                threading.Thread(target=kori.apagar, daemon=True).start()
            elif ruta == "/api/nueva":
                esperado = self._id_conversacion(d.get("conversacion_id"), requerido=False)
                if not kori.CONV.lock.acquire(blocking=False):
                    self._json(409, {"error": "Espera a que termine el turno antes de crear una conversación."})
                    return
                try:
                    if esperado != kori.CONV.ident and not kori.historial_chat.contiene(kori.DATA, esperado):
                        self._json(409, {"error": "La conversación seleccionada ya no está disponible."})
                        return
                    kori.CONV.abrir_sin_bloqueo(esperado)
                    kori.auditar("conversacion_nueva", {"mensajes": len(kori.CONV.mensajes)})
                    kori.CONV.nueva_sin_bloqueo()
                    self._json(200, {"ok": True, "conversacion_id": kori.CONV.ident})
                finally:
                    kori.CONV.lock.release()
            elif ruta == "/api/respaldos/limpiar":
                kori.validar_permisos("restaurar_respaldo", {})
                kori.auditar("respaldos_limpiados", {"conservar": d.get("conservar", 100)})
                self._json(200, kori.limpiar_respaldos(d.get("conservar", 100)))
            elif ruta == "/api/respaldos/restaurar":
                kori.validar_permisos("restaurar_respaldo", {})
                kori.auditar("respaldo_restauracion_solicitada", {"id": d.get("id") or "ultimo"})
                res_r = kori.restaurar_respaldo_por_id(d.get("id") or "ultimo")
                kori.auditar("respaldo_restaurado", res_r)
                self._json(200, {"ok": True, **res_r})
            elif ruta == "/api/obsidian":
                self._guardar_obsidian(d)
            elif ruta == "/api/config":
                self._guardar_config(d)
            elif ruta == "/api/reglas":
                accion = d.get("accion")
                if accion == "agregar":
                    nuevas, errores = reglas.agregar(kori.DATA, d.get("cuando"),
                                                     d.get("patron"), d.get("texto"))
                elif accion == "quitar":
                    nuevas, errores = reglas.quitar(kori.DATA, d.get("id"))
                else:
                    raise ErrorHerramienta("Acción de reglas desconocida: usa agregar o quitar.")
                kori.auditar("reglas_actualizadas", {"accion": accion, "total": len(nuevas)})
                self._json(200, {"reglas": nuevas, "errores": errores})
            elif ruta == "/api/proyecto/memoria":
                proyecto = kori.buscar_proyecto(d.get("proyecto_id"))
                texto_memoria = d.get("texto")
                if not isinstance(texto_memoria, str) or len(texto_memoria) > 12000:
                    raise ErrorHerramienta("La memoria del proyecto admite hasta 12.000 caracteres.")
                archivo = kori._archivo_notas(proyecto)
                if archivo.is_symlink():
                    raise ErrorHerramienta("La memoria del proyecto apunta a un enlace simbólico y se bloqueó.")
                carpeta = (kori.DATA / "notas").resolve()
                if archivo.parent.resolve() != carpeta or archivo.resolve().parent != carpeta:
                    raise ErrorHerramienta("Ruta interna de memoria inválida.")
                kori.auditar("proyecto_memoria_actualizada", {"proyecto": proyecto["nombre"],
                                                           "caracteres": len(texto_memoria),
                                                           "sha256": hashlib.sha256(texto_memoria.encode()).hexdigest()})
                seguridad.atomico(archivo, texto_memoria.encode("utf-8"))
                self._json(200, {"ok": True})
            elif ruta == "/api/cowork":
                accion = d.get("accion")
                if accion == "guardar_agentes":
                    self._cowork_guardar_agentes(d)
                elif accion == "iniciar":
                    self._cowork_iniciar(d)
                elif accion == "reanudar":
                    self._cowork_iniciar(d, reanudar=True)
                elif accion == "detener":
                    self._cowork_detener()
                elif accion == "eliminar_sesion":
                    self._cowork_eliminar_sesion(d.get("id") or "")
                else:
                    raise ErrorHerramienta("Acción Cowork desconocida.")
            elif ruta == "/api/flujo":
                accion = d.get("accion")
                if accion == "iniciar":
                    resultado = kori.iniciar_flujo(d.get("proyecto_id"), d.get("objetivo"))
                elif accion == "aprobar_plan":
                    resultado = kori._fase_flujo("implementacion", accion)
                elif accion == "iniciar_pruebas":
                    resultado = kori._fase_flujo("pruebas", accion)
                elif accion == "volver_a_edicion":
                    resultado = kori._fase_flujo("implementacion", accion)
                elif accion == "revertir":
                    resultado = kori.revertir_flujo(d.get("confirmar"))
                elif accion == "finalizar":
                    resultado = kori.finalizar_flujo(d.get("resumen"), True)
                elif accion == "finalizar_sin_pruebas":
                    resultado = kori.finalizar_flujo(d.get("resumen"), False)
                else:
                    raise ErrorHerramienta("Acción de flujo desconocida.")
                self._json(200, resultado)
            elif ruta == "/api/proyectos":
                self._guardar_proyecto(d)
            elif ruta == "/api/proyectos/borrar":
                flujo = kori._flujo_actual()
                if flujo and d.get("id") == flujo["proyecto_id"]:
                    raise ErrorHerramienta("No quites el proyecto mientras su flujo seguro esté abierto.")
                objetivo = next((p for p in kori.proyectos() if p["id"] == d.get("id")), None)
                kori.auditar("proyecto_quitado", {"id": d.get("id"), "nombre": objetivo.get("nombre") if objetivo else ""})
                kori.guardar_json("proyectos.json", [p for p in kori.proyectos() if p["id"] != d.get("id")])
                self._json(200, {"ok": True})
            elif ruta == "/api/tareas":
                t = kori.crear_tarea(d.get("titulo"), d.get("proyecto"), d.get("prioridad") or "media", d.get("vence"))
                self._json(200, t)
            elif ruta == "/api/tareas/estado":
                with kori._lock_datos:
                    lista = kori.tareas()
                    for t in lista:
                        if t["id"] == d.get("id"):
                            t["hecha"] = bool(d.get("hecha"))
                    kori.guardar_json("tareas.json", lista)
                self._json(200, {"ok": True})
            elif ruta == "/api/tareas/borrar":
                with kori._lock_datos:
                    kori.guardar_json("tareas.json", [t for t in kori.tareas() if t["id"] != d.get("id")])
                self._json(200, {"ok": True})
            else:
                self._json(404, {"error": "No existe"})
        except CuerpoGrande as e:
            self._json(413, {"error": str(e)})
        except (ErrorHerramienta, ValueError, TypeError, OSError) as e:
            self._json(400, {"error": str(e)})

    def _guardar_config(self, d):
        # No sustituye la coordinación con otras operaciones que modifican config.json.
        with kori._lock_config_api:
            return Manejador._guardar_config_bajo_lock(self, d)

    def _guardar_config_bajo_lock(self, d):
        actual = kori.mezclar(kori.CONFIG_BASE, kori.leer_json("config.json", {}))
        nuevo = json.loads(json.dumps(actual))
        loc = nuevo["local"]
        if isinstance(d.get("sin_internet"), bool):
            nuevo["sin_internet"] = d["sin_internet"]
            if d["sin_internet"]:
                nuevo["cerebro"] = "local"
        if "permisos" in d:
            if d["permisos"] not in {"lectura", "documentos", "desarrollo"}:
                raise ErrorHerramienta("Perfil de permisos inválido.")
            nuevo["permisos"] = d["permisos"]
        if d.get("cerebro") in ("local", "nube", "compatible", "claude_code"):
            nuevo["cerebro"] = d["cerebro"]
        perfil = next((p for p in kori.PERFILES if p["id"] == d.get("perfil")), None)
        if perfil:
            loc["modelo"], loc["contexto"] = perfil["modelo"], perfil["contexto"]
        if isinstance(d.get("modelo_local"), str) and d["modelo_local"].strip():
            loc["modelo"] = d["modelo_local"].strip()
        if d.get("contexto") is not None:
            try:
                ctx = int(d["contexto"])
            except (TypeError, ValueError):
                raise ErrorHerramienta("El contexto debe ser un numero.")
            loc["contexto"] = max(2048, min(ctx, 131072))
        if d.get("hilos") is not None:
            try:
                loc["hilos"] = max(0, min(int(d["hilos"]), os.cpu_count() or 64))
            except (TypeError, ValueError):
                raise ErrorHerramienta("Los hilos deben ser un numero.")
        if d.get("mantener") is not None:
            if str(d["mantener"]) not in kori.MANTENER:
                raise ErrorHerramienta("Valor de 'mantener cargado' invalido.")
            loc["mantener"] = str(d["mantener"])
        # Guardar ajustes de red/interfaz no debe bloquearse esperando a Ollama.
        # La metadata se rellena al abrir Ajustes/modelos; si aún no está en caché,
        # se conserva el límite general y el runtime validará el modelo al usarlo.
        maximo = (kori._cache_info.get(loc["modelo"]) or {}).get("contexto_max")
        if maximo and loc["contexto"] > maximo:
            loc["contexto"] = int(maximo)
        if isinstance(d.get("modelo_nube"), str) and d["modelo_nube"].strip():
            nuevo["nube"]["modelo"] = d["modelo_nube"].strip()
        compatible = nuevo.setdefault("compatible", dict(kori.CONFIG_BASE["compatible"]))
        if not isinstance(compatible, dict):
            compatible = nuevo["compatible"] = dict(kori.CONFIG_BASE["compatible"])
        if isinstance(d.get("compatible_url"), str):
            valor_url = d["compatible_url"].strip()
            url_anterior = str(compatible.get("url") or "").strip().rstrip("/")
            cambio_url = valor_url.rstrip("/") != url_anterior
            if cambio_url and os.environ.get("KORI_OPENAI_COMPAT_API_KEY"):
                raise ErrorHerramienta("Para cambiar de proveedor, elimina primero KORI_OPENAI_COMPAT_API_KEY del entorno y reinicia Kori.")
            # JSON y keyring no forman una transacción conjunta: no cambiar URL y
            # escribir una clave de keyring en el mismo paso podría asociarla a
            # la URL anterior si falla la escritura de config.json.
            if cambio_url and str(d.get("api_key_compatible") or "").strip():
                guardar_segura = d.get("guardar_clave_compatible")
                if guardar_segura is None:
                    guardar_segura = kori.ES_WINDOWS and taller.capacidades()["keyring"]
                if guardar_segura:
                    raise ErrorHerramienta("Para cambiar la URL con almacén seguro, quita primero la clave anterior, guarda la URL sin clave y luego guarda la clave nueva.")
            if cambio_url and kori.api_key_compatible():
                if not str(d.get("api_key_compatible") or "").strip() and not (d.get("quitar_clave_compatible") and d.get("api_key_compatible") == ""):
                    raise ErrorHerramienta("Para cambiar la URL, introduce la clave del nuevo proveedor o quita primero la clave compatible guardada.")
            if valor_url:
                try:
                    compatible["url"] = adaptadores_ia.normalizar_base_url(valor_url)
                except adaptadores_ia.ErrorProveedor as exc:
                    raise ErrorHerramienta(str(exc)) from exc
            else:
                compatible["url"] = ""
        if isinstance(d.get("compatible_modelo"), str):
            modelo_compatible_cfg = d["compatible_modelo"].strip()
            if len(modelo_compatible_cfg) > 200 or any(ord(c) < 32 for c in modelo_compatible_cfg):
                raise ErrorHerramienta("El nombre del modelo compatible es demasiado largo o contiene caracteres de control.")
            compatible["modelo"] = modelo_compatible_cfg
        for campo, opciones in (("idioma_respuesta", kori.IDIOMAS_RESPUESTA),
                                ("detalle_respuesta", kori.DETALLES_RESPUESTA)):
            if campo in d:
                valor = d[campo]
                if not isinstance(valor, str) or valor not in opciones:
                    raise ErrorHerramienta(f"Valor no válido para {campo}.")
                nuevo[campo] = valor
        if isinstance(d.get("modo_tutor"), bool):
            nuevo["modo_tutor"] = d["modo_tutor"]
        if isinstance(d.get("preguntar_modelo"), bool):
            nuevo["preguntar_modelo"] = d["preguntar_modelo"]
        if isinstance(d.get("verificar_actualizacion"), bool):
            nuevo["verificar_actualizacion"] = d["verificar_actualizacion"]
        if isinstance(d.get("auto_aprobar_bajo_riesgo"), bool):
            nuevo["auto_aprobar_bajo_riesgo"] = d["auto_aprobar_bajo_riesgo"]
        if isinstance(d.get("buscar_web"), bool):
            nuevo["nube"]["buscar_web"] = d["buscar_web"]
        if d.get("modo_experto") in ("combinado", "seleccion"):
            nuevo["modo_experto"] = d["modo_experto"]
        if isinstance(d.get("areas_experto"), list):
            limpias = [str(x) for x in d["areas_experto"] if str(x) in kori._ESPECIALIDADES_POR_ID]
            nuevo["areas_experto"] = limpias
            if not limpias:
                nuevo["modo_experto"] = "combinado"
        if isinstance(d.get("proyecto_activo"), str):
            ref_p = d["proyecto_activo"].strip()
            if ref_p and not any(p["id"] == ref_p or p["nombre"].lower() == ref_p.lower() for p in kori.proyectos()):
                raise ErrorHerramienta("Ese proyecto no existe.")
            flujo = kori._flujo_actual()
            if flujo and ref_p.lower() not in {flujo["proyecto_id"].lower(), flujo["proyecto"].lower()}:
                raise ErrorHerramienta("No cambies el proyecto en foco mientras el flujo seguro está abierto.")
            nuevo["proyecto_activo"] = ref_p
        if nuevo.get("sin_internet"):
            nuevo["cerebro"] = "local"
        campos_cambiados = [k for k in ("cerebro", "permisos", "sin_internet", "modo_tutor", "idioma_respuesta", "detalle_respuesta", "modo_experto", "areas_experto", "proyecto_activo", "preguntar_modelo", "verificar_actualizacion", "auto_aprobar_bajo_riesgo")
                            if actual.get(k) != nuevo.get(k)]
        if isinstance(d.get("api_key"), str):
            campos_cambiados.append("api_key_actualizada")
        if actual.get("compatible") != nuevo.get("compatible"):
            campos_cambiados.append("proveedor_compatible_configurado")
        if isinstance(d.get("api_key_compatible"), str):
            campos_cambiados.append("api_key_compatible_actualizada")
        if campos_cambiados:
            kori.auditar("config_actualizada", {"campos": sorted(set(campos_cambiados))})
        # Solo tocar keyring tras validar todos los campos y registrar la intención.
        if isinstance(d.get("api_key_compatible"), str):
            clave_compatible = d["api_key_compatible"].strip()
            if clave_compatible:
                guardar_segura = d.get("guardar_clave_compatible")
                if guardar_segura is None:
                    guardar_segura = kori.ES_WINDOWS and taller.capacidades()["keyring"]
                if guardar_segura:
                    try:
                        import keyring
                        keyring.set_password("kori", "api-compatible", clave_compatible)
                    except Exception as exc:
                        raise ErrorHerramienta("No hay un almacén keyring operativo; no se guardó la clave compatible.") from exc
                    compatible["api_key"] = ""
                else:
                    compatible["api_key"] = clave_compatible
                    if taller.capacidades()["keyring"]:
                        try:
                            import keyring
                            keyring.delete_password("kori", "api-compatible")
                        except keyring.errors.PasswordDeleteError:
                            pass
                        except Exception as exc:
                            raise ErrorHerramienta("No se pudo actualizar la clave del almacén del sistema.") from exc
            elif d.get("quitar_clave_compatible"):
                compatible["api_key"] = ""
                if taller.capacidades()["keyring"]:
                    try:
                        import keyring
                        keyring.delete_password("kori", "api-compatible")
                    except keyring.errors.PasswordDeleteError:
                        pass
                    except Exception as exc:
                        raise ErrorHerramienta("No se pudo quitar la clave del almacén del sistema.") from exc
        if isinstance(d.get("api_key"), str):
            usar_almacen = d.get("guardar_clave_segura")
            if usar_almacen is None:
                usar_almacen = kori.ES_WINDOWS and taller.capacidades()["keyring"]
            if usar_almacen:
                try:
                    import keyring
                    keyring.set_password("kori", "anthropic", d["api_key"].strip())
                except Exception as e:
                    raise ErrorHerramienta("No hay un almacén keyring operativo; no se guardó la clave.") from e
                nuevo["nube"]["api_key"] = ""
            else:
                nuevo["nube"]["api_key"] = d["api_key"].strip()
                if not d["api_key"].strip() and taller.capacidades()["keyring"]:
                    try:
                        import keyring
                        keyring.delete_password("kori", "anthropic")
                    except keyring.errors.PasswordDeleteError:
                        pass
                    except Exception as e:
                        raise ErrorHerramienta("No se pudo borrar la clave del almacén del sistema.") from e
        kori.guardar_json("config.json", nuevo)
        if d.get("eleccion_inicial"):
            kori.ELECCION["hecha"] = True
        if d.get("sin_internet") is True:
            kori.cancelar_descarga_modelo()
            if kori.CONV:
                kori.CONV.detener.set()
        a, n = actual["local"], loc
        cambio_local = any(a.get(k) != n.get(k) for k in ("modelo", "contexto", "hilos", "mantener"))
        aplicando = nuevo["cerebro"] == "local" and (cambio_local or d.get("cerebro") == "local" or bool(d.get("forzar")))
        if aplicando:
            kori.precalentar(anterior=a["modelo"] if a["modelo"] != n["modelo"] else None, forzar=bool(d.get("forzar")))
        self._json(200, {"ok": True, "aplicando": aplicando, "contexto": n["contexto"]})

    def _guardar_obsidian(self, d):
        if "ruta" not in d or not isinstance(d.get("ruta"), str):
            raise ErrorHerramienta("Indica la ruta absoluta del vault o una cadena vacía para desconectarlo.")
        texto = d["ruta"].strip().strip('"')
        ruta = str(kori._ruta_vault_obsidian(texto)) if texto else ""
        actual = kori.mezclar(kori.CONFIG_BASE, kori.leer_json("config.json", {}))
        nuevo = json.loads(json.dumps(actual))
        nuevo["obsidian"] = {"vault": ruta}
        kori.auditar("obsidian_vault_actualizado", {"conectado": bool(ruta), "ruta": ruta})
        kori.guardar_json("config.json", nuevo)
        estado = kori.estado_obsidian()
        self._json(200, {"ok": True, **estado})

    def _guardar_proyecto(self, d):
        nombre = (d.get("nombre") or "").strip()
        if not nombre:
            raise ErrorHerramienta("El proyecto necesita un nombre.")
        ruta = (d.get("ruta") or "").strip().strip('"')
        if ruta:
            ruta = os.path.expandvars(os.path.expanduser(ruta))
            if not Path(ruta).is_dir():
                raise ErrorHerramienta(f"No existe la carpeta: {ruta}")
            ruta = str(Path(ruta).resolve())
        with kori._lock_datos:
            lista = kori.proyectos()
            existente = next((p for p in lista if p["id"] == d.get("id")), None)
            flujo = kori._flujo_actual()
            if flujo and existente and existente["id"] == flujo["proyecto_id"]:
                ruta_nueva = str(Path(ruta).resolve()) if ruta else ""
                if ruta_nueva != flujo["raiz"]:
                    raise ErrorHerramienta("No cambies la carpeta del proyecto mientras su flujo seguro esté abierto.")
            if existente:
                existente.update(nombre=nombre[:80], ruta=ruta, descripcion=(d.get("descripcion") or "")[:300])
            else:
                lista.append({"id": uuid.uuid4().hex[:8], "nombre": nombre[:80], "ruta": ruta,
                              "descripcion": (d.get("descripcion") or "")[:300]})
            kori.auditar("proyecto_guardado", {"id": existente["id"] if existente else lista[-1]["id"],
                                           "nombre": nombre[:80], "ruta": ruta})
            kori.guardar_json("proyectos.json", lista)
        self._json(200, {"ok": True})

    def _comando_chat(self):
        """Comandos locales del chat: sin modelo, sin historial, sin turnos."""
        d = self._cuerpo()
        texto = str(d.get("texto") or "").strip()[:comandos.MAXIMO_TEXTO_ENVIADO]
        if not texto.startswith("/"):
            raise ErrorHerramienta("Ese mensaje no es un comando local (empiezan con /).")
        cfg = kori.config()
        fijo = kori.proyecto_fijado(cfg)
        try:
            estado_mcp = kori.gestor_mcp.estado()
        except Exception:
            estado_mcp = {}
        fuentes = {
            "ayuda": lambda _arg: comandos.AYUDA,
            "estado": lambda _arg: comandos.formato_estado({
                "version": VERSION, "cerebro": cfg.get("cerebro", "?"),
                "sin_internet": bool(cfg.get("sin_internet")), "permisos": cfg.get("permisos", "?"),
                "modelo_local": (cfg.get("local") or {}).get("modelo", ""),
                "proyecto": fijo.get("nombre") if fijo else "",
                "herramientas": len(kori.HERRAMIENTAS),
                "mcp_herramientas": estado_mcp.get("herramientas", 0),
                "ocupado": kori.CONV.lock.locked()}),
            "prueba": lambda _arg: comandos.formato_prueba(
                confianza.informe(kori.ruta_bitacora(), kori.DATA)),
            "diario": lambda arg: comandos.formato_diario(
                (confianza.diario(kori.DATA)).get("dias") or [], arg),
            "reglas": lambda _arg: comandos.formato_reglas(reglas.leer(kori.DATA)),
            "rutinas": lambda _arg: comandos.formato_rutinas(rutinas.leer(kori.DATA)),
            "avisos": lambda _arg: comandos.formato_avisos(kori.avisos_proactivos()),
            "skills": lambda _arg: comandos.formato_skills(
                [{"nombre": k["nombre"], "descripcion": k["descripcion"],
                  "activa": k["nombre"] not in set(cfg.get("skills_off") or [])}
                 for k in kori.skills()]),
        }
        nombre, respuesta = comandos.procesar(texto, fuentes)
        if nombre:
            kori.auditar("comando_chat", {"comando": nombre})
        self._json(200, {"comando": nombre, "respuesta": respuesta,
                         "error": not nombre})

    def _chat(self, d):
        # Compatibilidad con clientes anteriores: si no envían ID, se usa el chat activo.
        conversacion_id = self._id_conversacion(d.get("conversacion_id"), requerido=False)
        editar_mensaje_id = d.get("editar_mensaje_id") or ""
        if editar_mensaje_id and not re.fullmatch(r"[0-9a-f]{32}", editar_mensaje_id):
            raise ErrorHerramienta("El identificador del mensaje que quieres editar no es válido.")
        texto = (d.get("texto") or "").strip()
        archivos_ids = d.get("archivos") or []
        cerebro = d.get("cerebro") if d.get("cerebro") in ("local", "nube", "compatible", "claude_code") else kori.config()["cerebro"]
        cfg = kori.config()
        if cfg.get("sin_internet") and cerebro in {"nube", "claude_code"}:
            raise ErrorHerramienta("Modo sin internet: selecciona Local.")
        if cerebro == "compatible":
            compatible = cfg.get("compatible", {})
            if not compatible.get("url") or not compatible.get("modelo"):
                raise ErrorHerramienta("Configura la URL y el modelo de la API compatible en Ajustes.")
            try:
                adaptadores_ia.normalizar_base_url(compatible["url"], sin_internet=bool(cfg.get("sin_internet")))
            except adaptadores_ia.ErrorProveedor as exc:
                raise ErrorHerramienta(str(exc)) from exc
        if cerebro == "claude_code":
            if not claude_code.ejecutable():
                raise ErrorHerramienta("Claude Code CLI no está instalado o no aparece en PATH.")
            proyecto = kori.proyecto_fijado(cfg)
            if not proyecto or not proyecto.get("ruta") or not Path(proyecto["ruta"]).is_dir():
                raise ErrorHerramienta("Para usar Claude Code, fija un proyecto con una carpeta existente en el selector de arriba.")
        if not texto and archivos_ids:
            texto = "Analiza los archivos adjuntos y ayúdame con su contenido."
        if not texto:
            self._json(400, {"error": "Escribe un mensaje o adjunta al menos un archivo."})
            return
        if len(texto) > 30_000:
            raise ErrorHerramienta("El mensaje admite hasta 30.000 caracteres; divide el contenido y adjúntalo como archivo.")
        contexto_archivos, archivos, fuentes_archivos = taller.Taller(kori.DATA).contexto_chat(
            archivos_ids, 12_000 if cerebro != "local" else 7_000)
        if not kori.CONV.lock.acquire(blocking=False):
            self._json(409, {"error": "Kori todavía está respondiendo otro turno."})
            return
        try:
            if conversacion_id != kori.CONV.ident and not kori.historial_chat.contiene(kori.DATA, conversacion_id):
                self._json(
                    409, {"error": "La conversación de esta pestaña ya no está disponible. Actualiza el historial."}
                )
                return
            try:
                kori.CONV.abrir_sin_bloqueo(conversacion_id)
            except ValueError as e:
                self._json(409, {"error": str(e)})
                return
            corte = None
            if editar_mensaje_id:
                try:
                    conversacion_id, corte = kori.CONV.bifurcar_sin_bloqueo(editar_mensaje_id)
                except ValueError as e:
                    self._json(409, {"error": str(e)})
                    return
            kori.CONV.turno_id = conversacion_id
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Accel-Buffering", "no")
            self.end_headers()

            def emitir(ev):
                try:
                    self.wfile.write((json.dumps(ev, ensure_ascii=False) + "\n").encode("utf-8"))
                    self.wfile.flush()
                except OSError:
                    kori.CONV.detener.set()
                    raise kori.ClienteDesconectado()

            try:
                if corte is not None:
                    emitir({"t": "rama", "conversacion_id": conversacion_id, "corte": corte})
                kori.CONV.conversar(texto, cerebro, emitir, archivos=archivos,
                                contexto_archivos=contexto_archivos, fuentes_archivos=fuentes_archivos)
                emitir({"t": "fin"})
            except kori.ClienteDesconectado:
                pass
        finally:
            kori.CONV.turno_id = ""
            kori.CONV.lock.release()

    def _cowork_guardar_agentes(self, d):
        with kori._lock_cowork:
            if kori._COWORK_ACTIVO.get("id") or kori._COWORK_INICIANDO.is_set():
                raise ErrorHerramienta("No cambies la configuración del equipo mientras Cowork está iniciándose o ejecutándose.")
            datos = kori._datos_cowork()
            try:
                agentes = cowork.validar_agentes(d.get("agentes"), kori._nombres_modelos_nube())
            except ValueError as e:
                raise ErrorHerramienta(str(e)) from e
            kori.auditar("cowork_equipo_actualizado", {
                "agentes": [{"id": a["id"], "rol": a["rol"], "proveedor": a["proveedor"],
                             "modelo": a["modelo"], "enfoque_sha256": hashlib.sha256(a["enfoque"].encode()).hexdigest(),
                             "enfoque_caracteres": len(a["enfoque"])} for a in agentes],
            })
            datos["agentes"] = agentes
            kori._guardar_datos_cowork(datos)
        self._json(200, {"ok": True, "agentes": agentes})

    def _cowork_eliminar_sesion(self, ident):
        with kori._lock_cowork:
            if kori._COWORK_INICIANDO.is_set():
                raise ErrorHerramienta("Espera a que termine la validación inicial antes de eliminar un registro.")
            if ident == kori._COWORK_ACTIVO.get("id"):
                raise ErrorHerramienta("Detén el flujo antes de eliminar su registro.")
            datos = kori._datos_cowork()
            sesion = next((s for s in datos["sesiones"] if s.get("id") == ident), None)
            if not sesion:
                self._json(404, {"error": "No existe esa sesión Cowork."})
                return
            kori.auditar("cowork_sesion_eliminada", {
                "sesion_id": ident, "estado": sesion.get("estado"),
                "objetivo_sha256": hashlib.sha256(str(sesion.get("objetivo") or "").encode()).hexdigest(),
                "pasos": len(sesion.get("pasos") or []),
                "resultado_sha256": sesion.get("resultado_sha256", ""),
            })
            datos["sesiones"] = [s for s in datos["sesiones"] if s.get("id") != ident]
            kori._guardar_datos_cowork(datos)
        self._json(200, {"ok": True})

    def _cowork_detener(self):
        with kori._lock_cowork:
            ident = kori._COWORK_ACTIVO.get("id")
            iniciando = kori._COWORK_INICIANDO.is_set()
            if not ident and not iniciando:
                self._json(200, {"ok": False, "mensaje": "No hay una sesión Cowork ejecutándose."})
                return
            kori._COWORK_CANCELAR.set()
        aviso = ""
        try:
            kori.auditar("cowork_detencion_solicitada", {
                "sesion_id": ident or "", "fase": "preparacion" if iniciando and not ident else "ejecucion"})
        except ErrorHerramienta as e:
            aviso = f"La detención se solicitó, pero no se pudo registrar: {e}"
        mensaje = ("Detención solicitada antes del envío; no se iniciarán pasos." if iniciando and not ident else
                   "Detención solicitada; se aplica al siguiente fragmento del modelo.")
        self._json(200, {"ok": True, "mensaje": mensaje, "aviso": aviso})

    def _cowork_iniciar(self, d, reanudar=False):
        objetivo = ""
        if reanudar:
            ident = d.get("id") or ""
            if not re.fullmatch(r"[0-9a-f]{32}", ident):
                raise ErrorHerramienta("El identificador de la sesión Cowork no es válido.")
        else:
            try:
                objetivo = cowork.validar_objetivo(d.get("objetivo"))
            except ValueError as e:
                raise ErrorHerramienta(str(e)) from e
        if kori.CONV is None:
            raise ErrorHerramienta("El chat de Kori todavía no está inicializado.")

        sesion = None
        datos = None
        ambiguos = []
        with kori._lock_cowork:
            if kori._COWORK_ACTIVO.get("id") or kori._COWORK_INICIANDO.is_set():
                self._json(409, {"error": "Ya hay una sesión Cowork iniciándose o ejecutándose."})
                return
            if reanudar:
                datos = kori._datos_cowork()
                sesion = next((s for s in datos["sesiones"] if s.get("id") == ident), None)
                if not sesion:
                    self._json(404, {"error": "No existe esa sesión Cowork."})
                    return
                if sesion.get("estado") != "interrumpido":
                    self._json(409, {"error": "Solo se pueden reanudar sesiones marcadas como interrumpidas."})
                    return
                ambiguos = [p for p in sesion.get("pasos", []) if p.get("estado") in {"interrumpido", "ejecutando"}]
                if ambiguos and d.get("confirmar_reintento_interrumpido") is not True:
                    nombres = ", ".join(str(p.get("nombre") or "agente") for p in ambiguos)
                    self._json(
                        409,
                        {
                            "error": f"El resultado de {nombres} quedó ambiguo. Confirma si quieres volver a solicitar ese paso."
                        },
                    )
                    return
            if not kori.CONV.lock.acquire(blocking=False):
                self._json(409, {"error": "Kori está ocupado con otra conversación o flujo."})
                return
            kori._COWORK_CANCELAR.clear()
            kori._COWORK_INICIANDO.set()

        try:
            if reanudar:
                pasos_a_ejecutar, ambiguos = kori._validar_reanudacion_cowork(
                    sesion, d.get("confirmar_nube") is True, d.get("confirmar_reintento_interrumpido") is True
                )
                with kori._lock_cowork:
                    sesion.update(estado="ejecutando", actualizado=cowork.ahora(), finalizado="", error="")
                    kori._COWORK_ACTIVO["id"] = sesion["id"]
                    kori.auditar(
                        "cowork_sesion_reanudada",
                        {
                            "sesion_id": sesion["id"],
                            "pasos_completados": sum(p.get("estado") == "completado" for p in sesion["pasos"]),
                            "pasos_pendientes": len(pasos_a_ejecutar),
                            "pasos_ambiguos_reintentados": [p.get("id") for p in ambiguos],
                        },
                    )
                    kori._guardar_datos_cowork(datos)
                    kori._COWORK_INICIANDO.clear()
            else:
                datos = kori._datos_cowork()
                agentes = kori._resolver_agentes_cowork(datos["agentes"], d.get("confirmar_nube") is True)
                sesion = cowork.nueva_sesion(objetivo, agentes)
                sesion["estado"] = "ejecutando"
                with kori._lock_cowork:
                    kori._COWORK_ACTIVO["id"] = sesion["id"]
                    conservar = cowork.MAX_HISTORIAL - 1
                    purgadas = datos["sesiones"][:-conservar] if conservar else list(datos["sesiones"])
                    if purgadas:
                        kori.auditar(
                            "cowork_registros_purgados",
                            {
                                "sesiones_id": [s.get("id") for s in purgadas],
                                "cantidad": len(purgadas),
                                "hashes_objetivo": [
                                    hashlib.sha256(str(s.get("objetivo") or "").encode()).hexdigest() for s in purgadas
                                ],
                            },
                        )
                        datos["sesiones"] = datos["sesiones"][-conservar:]
                    kori.auditar(
                        "cowork_sesion_iniciada",
                        {
                            "sesion_id": sesion["id"],
                            "objetivo_caracteres": len(objetivo),
                            "objetivo_sha256": hashlib.sha256(objetivo.encode("utf-8")).hexdigest(),
                            "agentes": [
                                {
                                    "id": a["agente_id"],
                                    "rol": a["rol"],
                                    "proveedor": a["proveedor"],
                                    "modelo": a["modelo"],
                                }
                                for a in sesion["pasos"]
                            ],
                        },
                    )
                    datos["sesiones"].append(sesion)
                    kori._guardar_datos_cowork(datos)
                    kori._COWORK_INICIANDO.clear()
        except Exception:
            with kori._lock_cowork:
                kori._COWORK_ACTIVO["id"] = ""
                kori._COWORK_INICIANDO.clear()
            kori.CONV.lock.release()
            raise

        try:
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Accel-Buffering", "no")
            self.end_headers()

            def emitir(evento):
                try:
                    self.wfile.write((json.dumps(evento, ensure_ascii=False) + "\n").encode("utf-8"))
                    self.wfile.flush()
                except OSError as e:
                    kori._COWORK_CANCELAR.set()
                    raise kori.ClienteDesconectado() from e

            emitir(
                {"t": "cowork_inicio", "sesion_id": sesion["id"], "total": len(sesion["pasos"]), "reanudada": reanudar}
            )
            kori._ejecutar_cowork(sesion, emitir, reanudar=reanudar)
            emitir({"t": "fin"})
        except kori.ClienteDesconectado:
            kori._COWORK_CANCELAR.set()
            sesion["estado"] = "interrumpido"
            sesion["error"] = "Se perdió la conexión con el navegador durante el flujo."
            sesion["actualizado"] = cowork.ahora()
            sesion["finalizado"] = sesion["actualizado"]
            for paso in sesion.get("pasos", []):
                if paso.get("estado") == "ejecutando":
                    paso.update(estado="interrumpido", fin=sesion["finalizado"])
            try:
                kori.auditar("cowork_cliente_desconectado", {"sesion_id": sesion["id"]})
                kori._persistir_sesion_cowork(sesion)
            except (ErrorHerramienta, OSError):
                pass
        except Exception as e:
            sesion["estado"] = "error"
            sesion["error"] = f"Error inesperado en Cowork ({type(e).__name__})."
            sesion["actualizado"] = cowork.ahora()
            sesion["finalizado"] = sesion["actualizado"]
            try:
                kori._persistir_sesion_cowork(sesion)
                emitir({"t": "cowork_error", "error": sesion["error"]})
                emitir({"t": "cowork_fin", "sesion_id": sesion["id"], "estado": "error",
                        "error": sesion["error"]})
                emitir({"t": "fin"})
            except (OSError, kori.ClienteDesconectado):
                pass
        finally:
            with kori._lock_cowork:
                kori._COWORK_ACTIVO["id"] = ""
                kori._COWORK_INICIANDO.clear()
            kori.CONV.lock.release()
