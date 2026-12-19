"""Primitivas compartidas de integridad, XML y política de red."""
import hashlib
import http.client
import ipaddress
import os
import socket
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path
from xml.parsers import expat


def atomico(ruta, datos):
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    nombre = None
    try:
        with tempfile.NamedTemporaryFile(dir=ruta.parent, prefix='.kori-', delete=False) as f:
            nombre = f.name
            if ruta.exists():
                os.chmod(nombre, ruta.stat().st_mode & 0o777)
            f.write(datos)
            f.flush()
            os.fsync(f.fileno())
        os.replace(nombre, ruta)
        nombre = None
    finally:
        if nombre is not None:
            Path(nombre).unlink(missing_ok=True)


def huella(ruta, limite=25_000_000):
    ruta = Path(ruta)
    if not ruta.exists():
        return 'ausente'
    if not ruta.is_file() or ruta.stat().st_size > limite:
        raise ValueError('Archivo no regular o supera el límite de integridad.')
    digest = hashlib.sha256()
    with ruta.open('rb') as f:
        for bloque in iter(lambda: f.read(1_048_576), b''):
            digest.update(bloque)
    return digest.hexdigest()


def validar_xml(datos):
    """Expat reconoce codificaciones; prohíbe DTD antes de expandir entidades."""
    def prohibido(*_):
        raise ValueError('DTD y entidades XML no permitidas.')
    p = expat.ParserCreate()
    p.StartDoctypeDeclHandler = prohibido
    p.EntityDeclHandler = prohibido
    p.ExternalEntityRefHandler = prohibido
    try:
        p.Parse(datos, True)
    except expat.ExpatError as e:
        raise ValueError('XML inválido.') from e


def validar_url(url, permitir_local=False, puerto_kori=8765, devolver_destinos=False):
    p = urllib.parse.urlsplit(url)
    if p.scheme not in {'http', 'https'} or not p.hostname or p.username or p.password:
        raise ValueError('Solo HTTP(S), sin credenciales en URL.')
    puerto = p.port or (443 if p.scheme == 'https' else 80)
    try:
        ips = {ipaddress.ip_address(i[4][0]) for i in socket.getaddrinfo(p.hostname, puerto, type=socket.SOCK_STREAM)}
    except (OSError, ValueError) as e:
        raise ValueError('No se pudo resolver el destino.') from e
    for ip in ips:
        ip = ip.ipv4_mapped if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped else ip
        if ip.is_link_local or ip.is_multicast or ip.is_unspecified or str(ip) == '100.100.100.200':
            raise ValueError('Destino de red sensible bloqueado.')
        if ip.is_loopback and puerto in {puerto_kori, int(os.environ.get('KORI_PUERTO') or puerto_kori)}:
            raise ValueError('Puerto interno de Kori bloqueado.')
        if not ip.is_global and not permitir_local:
            raise ValueError('La red privada requiere permitir_local y aprobación explícita.')
    return (puerto, sorted(str(ip) for ip in ips)) if devolver_destinos else url


class RedireccionesSeguras(urllib.request.HTTPRedirectHandler):
    max_redirections = 4
    max_repeats = 2

    def __init__(self, validar):
        self.validar = validar

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        self.validar(newurl)
        # No reenviar secretos a otra autoridad.
        if urllib.parse.urlsplit(req.full_url).netloc != urllib.parse.urlsplit(newurl).netloc:
            raise ValueError('Redirección a otra autoridad bloqueada; consulta la URL final explícitamente.')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def abridor_seguro(permitir_local=False, puerto_kori=8765):
    """Fija la IP validada para la conexión; HTTPS conserva Host y SNI originales."""
    validar = lambda url: validar_url(url, permitir_local, puerto_kori)
    def conexion(clase, esquema):
        def crear(host, **kwargs):
            instancia = clase(host, **kwargs)
            def conectar(_direccion, timeout=socket._GLOBAL_DEFAULT_TIMEOUT, source_address=None):
                puerto, destinos = validar_url(esquema + '://' + host, permitir_local, puerto_kori, True)
                ultimo = None
                for ip in destinos:
                    try:
                        return socket.create_connection((ip, puerto), timeout, source_address)
                    except OSError as e:
                        ultimo = e
                raise ultimo or OSError('Sin destinos válidos.')
            instancia._create_connection = conectar
            return instancia
        return crear
    class HTTPFijo(urllib.request.HTTPHandler):
        def http_open(self, req):
            return self.do_open(conexion(http.client.HTTPConnection, 'http'), req)
    class HTTPSFijo(urllib.request.HTTPSHandler):
        def https_open(self, req):
            return self.do_open(conexion(http.client.HTTPSConnection, 'https'), req, context=self._context)
    return urllib.request.build_opener(urllib.request.ProxyHandler({}), HTTPFijo(), HTTPSFijo(), RedireccionesSeguras(validar))
