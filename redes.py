#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Herramientas de cálculo y diagnóstico de redes y telecomunicaciones."""
import ipaddress
import math
import platform
import re
import shutil
import socket
import subprocess
import time

from errores import ErrorHerramienta
from texto import sin_tildes as _sin_tildes

ES_WINDOWS = platform.system() == "Windows"

def _ejecutar_fijo(args, limite=90):
    """Ejecuta un programa del sistema con argumentos en lista (sin shell)."""
    try:
        r = subprocess.run(args, capture_output=True, timeout=limite, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise ErrorHerramienta(f"{args[0]} supero los {limite} segundos.")
    except OSError as e:
        raise ErrorHerramienta(f"No se pudo ejecutar {args[0]}: {e}")
    codif = "oem" if ES_WINDOWS else "utf-8"   # ping/tracert/arp de Windows escriben en la pagina OEM
    salida = (r.stdout + r.stderr).decode(codif, errors="replace")
    return "\n".join(l.rstrip() for l in salida.splitlines() if l.strip())


def _interfaz(texto):
    texto = re.sub(r"\s+", " ", str(texto or "").strip())
    if not texto:
        raise ErrorHerramienta("Falta la red. Ejemplos: 192.168.1.10/26 o 192.168.1.10 255.255.255.192")
    partes = texto.replace(" /", "/").split(" ")
    try:
        if len(partes) == 2:
            return ipaddress.ip_interface(f"{partes[0]}/{partes[1]}")
        return ipaddress.ip_interface(partes[0])
    except ValueError:
        raise ErrorHerramienta(f"'{texto}' no es una red valida. Ejemplos: 192.168.1.10/26 o "
                               "192.168.1.10 255.255.255.192")


def _hosts_utiles(net):
    if net.version == 4 and net.prefixlen == 31:
        return 2
    if net.version == 4 and net.prefixlen == 32:
        return 1
    return net.num_addresses - 2


def h_calcular_subred(a):
    iface = _interfaz(a.get("red"))
    net = iface.network
    if net.version != 4:
        return (f"Red IPv6 {net} (prefijo /{net.prefixlen}). Direcciones en el bloque: {net.num_addresses}.")
    hosts = list(net.hosts()) if net.num_addresses <= 4 else None
    primero = hosts[0] if hosts else net.network_address + 1
    ultimo = hosts[-1] if hosts else net.broadcast_address - 1
    priv = "privada (RFC 1918)" if net.is_private else "publica"
    primer_octeto = int(str(net.network_address).split(".")[0])
    clase = "A" if primer_octeto < 128 else "B" if primer_octeto < 192 else "C" if primer_octeto < 224 else "D/E"
    return "\n".join([
        f"Direccion consultada: {iface.ip}",
        "| Dato | Valor |", "|---|---|",
        f"| Red | {net.network_address}/{net.prefixlen} |",
        f"| Mascara | {net.netmask} |",
        f"| Wildcard (para ACL y OSPF) | {net.hostmask} |",
        f"| Broadcast | {net.broadcast_address} |",
        f"| Primer host | {primero} |",
        f"| Ultimo host | {ultimo} |",
        f"| Hosts utiles | {_hosts_utiles(net)} |",
        f"| Tipo | {priv}, clase {clase} |",
    ])


def _requisitos(valor):
    """Acepta 'VENTAS:50, RRHH:20, 10', una lista de numeros o una lista de {nombre, hosts}."""
    salida = []
    if isinstance(valor, str):
        trozos = [t for t in re.split(r"[,;\n]+", valor) if t.strip()]
        for i, t in enumerate(trozos, 1):
            m = re.match(r"^\s*(.*?)\s*[:=]?\s*(\d+)\s*(?:hosts?)?\s*$", t, re.I)
            if not m:
                raise ErrorHerramienta(f"No entiendo '{t.strip()}'. Usa el formato VENTAS:50, RRHH:20")
            salida.append((m.group(1).strip(" :=") or f"Subred {i}", int(m.group(2))))
    elif isinstance(valor, list):
        for i, v in enumerate(valor, 1):
            if isinstance(v, dict):
                salida.append((str(v.get("nombre") or f"Subred {i}"), int(v.get("hosts") or 0)))
            else:
                salida.append((f"Subred {i}", int(v)))
    if not salida:
        raise ErrorHerramienta("Faltan los requisitos. Ejemplo: VENTAS:50, RRHH:20, ENLACE:2")
    for nombre, h in salida:
        if h < 1:
            raise ErrorHerramienta(f"La subred {nombre} debe pedir al menos 1 host.")
    return salida


def h_calcular_vlsm(a):
    net = _interfaz(a.get("red")).network
    if net.version != 4:
        raise ErrorHerramienta("VLSM solo esta implementado para IPv4.")
    try:
        reqs = _requisitos(a.get("hosts"))
    except (TypeError, ValueError) as e:
        if isinstance(e, ErrorHerramienta):
            raise
        raise ErrorHerramienta("Los hosts deben ser numeros. Ejemplo: VENTAS:50, RRHH:20")
    reqs.sort(key=lambda r: -r[1])   # de mayor a menor: asi cada bloque queda alineado
    filas = ["| Subred | Pedidos | Utiles | Red | Mascara | Primer host | Ultimo host | Broadcast |",
             "|---|---|---|---|---|---|---|---|"]
    actual = int(net.network_address)
    fin = int(net.broadcast_address)
    for nombre, h in reqs:
        bits = max(2, math.ceil(math.log2(h + 2)))
        prefijo = 32 - bits
        if prefijo < net.prefixlen:
            raise ErrorHerramienta(f"{nombre} pide {h} hosts y no cabe ni en toda la red {net}.")
        sub = ipaddress.ip_network(f"{ipaddress.ip_address(actual)}/{prefijo}")
        if int(sub.broadcast_address) > fin:
            usados = actual - int(net.network_address)
            raise ErrorHerramienta(
                f"No alcanza: al llegar a {nombre} ({h} hosts) ya se usaron {usados} de "
                f"{net.num_addresses} direcciones de {net}. Usa una red mas grande o pide menos hosts.")
        filas.append(f"| {nombre} | {h} | {_hosts_utiles(sub)} | {sub.network_address}/{prefijo} | "
                     f"{sub.netmask} | {sub.network_address + 1} | {sub.broadcast_address - 1} | "
                     f"{sub.broadcast_address} |")
        actual = int(sub.broadcast_address) + 1
    libre = fin - actual + 1
    pie = (f"\nQuedan libres {libre} direcciones desde {ipaddress.ip_address(actual)}."
           if libre > 0 else "\nLa red quedo usada completa.")
    return f"VLSM sobre {net} (subredes ordenadas de mayor a menor):\n" + "\n".join(filas) + pie


def _iface_router(modelo):
    m = str(modelo or "2911").lower()
    if any(x in m for x in ("1841", "2811", "2621", "2620")):
        return "FastEthernet0/0"
    if any(x in m for x in ("4321", "4331", "4221", "isr4")):
        return "GigabitEthernet0/0/0"
    return "GigabitEthernet0/0"


def _puertos_switch(modelo):
    m = str(modelo or "2960").lower()
    if "3650" in m or "9200" in m or "9300" in m:
        return [f"GigabitEthernet1/0/{i}" for i in range(1, 24)], "GigabitEthernet1/0/24", False
    return [f"FastEthernet0/{i}" for i in range(1, 25)], "GigabitEthernet0/1", "3560" in m


def h_generar_router_on_a_stick(a):
    base = _interfaz(a.get("red")).network
    if base.version != 4:
        raise ErrorHerramienta("Solo IPv4.")
    vlans = []
    for i, t in enumerate([x for x in re.split(r"[,;\n]+", str(a.get("vlans") or "")) if x.strip()], 1):
        partes = [x.strip() for x in t.split(":")]
        if len(partes) < 2 or not partes[1].isdigit():
            raise ErrorHerramienta(f"No entiendo '{t.strip()}'. Formato: NOMBRE:ID o NOMBRE:ID:HOSTS, ej: VENTAS:10:50")
        nombre = re.sub(r"[^A-Za-z0-9_-]", "_", partes[0])[:30] or f"VLAN{partes[1]}"
        vid = int(partes[1])
        hosts = int(partes[2]) if len(partes) > 2 and partes[2].isdigit() else None
        if not 2 <= vid <= 4094:
            raise ErrorHerramienta(f"La VLAN {vid} no es valida para usuarios (usa 2-4094; la 1 es la de fabrica).")
        vlans.append({"nombre": nombre.upper(), "id": vid, "hosts": hosts})
    if not vlans:
        raise ErrorHerramienta("Faltan las VLAN. Ejemplo: VENTAS:10:50, RRHH:20:20")
    try:
        nativa = int(a.get("nativa") if a.get("nativa") is not None else 99)
    except (TypeError, ValueError):
        nativa = 99
    ids = [v["id"] for v in vlans]
    if len(set(ids)) != len(ids) or nativa in ids:
        raise ErrorHerramienta("Hay IDs de VLAN repetidos (o iguales a la VLAN nativa).")
    try:
        por_vlan = max(1, min(int(a.get("puertos_por_vlan") or 4), 20))
    except (TypeError, ValueError):
        por_vlan = 4
    # direccionamiento: VLSM si dieron hosts para todas, si no partes iguales
    if all(v["hosts"] for v in vlans):
        actual, fin = int(base.network_address), int(base.broadcast_address)
        for v in sorted(vlans, key=lambda x: -x["hosts"]):
            pref = 32 - max(2, math.ceil(math.log2(v["hosts"] + 2)))
            sub = ipaddress.ip_network(f"{ipaddress.ip_address(actual)}/{pref}")
            if pref < base.prefixlen or int(sub.broadcast_address) > fin:
                raise ErrorHerramienta(f"No alcanza la red {base} para {v['nombre']} ({v['hosts']} hosts).")
            v["red"] = sub
            actual = int(sub.broadcast_address) + 1
    else:
        bits = math.ceil(math.log2(len(vlans))) if len(vlans) > 1 else 0
        subs = list(base.subnets(prefixlen_diff=bits))
        for v, sub in zip(vlans, subs):
            v["red"] = sub
    acceso, uplink, necesita_encap = _puertos_switch(a.get("switch"))
    if por_vlan * len(vlans) > len(acceso):
        raise ErrorHerramienta(f"El switch tiene {len(acceso)} puertos de acceso; pide menos puertos por VLAN.")
    r_if = _iface_router(a.get("router"))
    for i, v in enumerate(vlans):
        n = v["red"]
        v["gw"] = n.network_address + 1
        v["pc"] = n.network_address + 2
        v["ultimo"] = n.broadcast_address - 1
        v["puertos"] = acceso[i * por_vlan:(i + 1) * por_vlan]

    def rango(ps):
        a0, a1 = ps[0], ps[-1]
        return a0 if a0 == a1 else f"{a0} - {a1.rsplit('/', 1)[1]}"

    t1 = ["| VLAN | Nombre | Red | Máscara | Gateway (router) | Hosts para PCs | Puertos del switch |",
          "|---|---|---|---|---|---|---|"]
    for v in vlans:
        t1.append(f"| {v['id']} | {v['nombre']} | {v['red']} | {v['red'].netmask} | {v['gw']} | "
                  f"{v['pc']} – {v['ultimo']} | {rango(v['puertos'])} |")
    t2 = ["| Dispositivo | Interfaz | IP | Máscara | Gateway |", "|---|---|---|---|---|"]
    for v in vlans:
        t2.append(f"| R1 | {r_if}.{v['id']} | {v['gw']} | {v['red'].netmask} | — |")
    for v in vlans:
        t2.append(f"| PC-{v['nombre']} | NIC ({v['puertos'][0]}) | {v['pc']} | {v['red'].netmask} | {v['gw']} |")
    todas = ",".join(str(x) for x in ids + ([nativa] if nativa else []))
    sw = ["enable", "configure terminal", "hostname SW1"]
    for v in vlans:
        sw += [f"vlan {v['id']}", f" name {v['nombre']}"]
    if nativa:
        sw += [f"vlan {nativa}", " name NATIVA"]
    for v in vlans:
        sw += [f"interface range {rango(v['puertos'])}", " switchport mode access",
               f" switchport access vlan {v['id']}", " no shutdown"]
    sw += [f"interface {uplink}", " description Trunk hacia R1"]
    if necesita_encap:
        sw.append(" switchport trunk encapsulation dot1q")
    sw += [" switchport mode trunk"]
    if nativa:
        sw.append(f" switchport trunk native vlan {nativa}")
    sw += [f" switchport trunk allowed vlan {todas}", " no shutdown", "end", "write memory"]
    rt = ["enable", "configure terminal", "hostname R1", f"interface {r_if}", " description Trunk hacia SW1",
          " no ip address", " no shutdown"]
    for v in vlans:
        rt += [f"interface {r_if}.{v['id']}", f" description {v['nombre']}", f" encapsulation dot1Q {v['id']}",
               f" ip address {v['gw']} {v['red'].netmask}"]
    if nativa:
        rt += [f"interface {r_if}.{nativa}", " description NATIVA", f" encapsulation dot1Q {nativa} native"]
    rt += ["end", "write memory"]
    ver = ["SW1# show vlan brief", "SW1# show interfaces trunk", "R1# show ip interface brief",
           f"PC-{vlans[0]['nombre']}> ping {vlans[-1]['pc']}"]
    notas = [f"- Conecta {uplink} del switch a {r_if} del router (cable directo)."]
    if nativa:
        notas.append(f"- VLAN nativa {nativa} en el trunk (no la 1): mismo valor en switch y router.")
    if not all(v["hosts"] for v in vlans):
        notas.append(f"- No se dieron hosts por VLAN: {base} se dividió en partes iguales.")
    return "\n".join([
        f"Router-on-a-stick sobre {base} (switch {a.get('switch') or '2960'}, router {a.get('router') or '2911'})",
        "", "**VLANs y direccionamiento**", *t1, "", "**Tabla de direccionamiento**", *t2,
        "", "**Switch SW1**", "```", *sw, "```", "", "**Router R1**", "```", *rt, "```",
        "", "**Verificación**", "```", *ver, "```", "", *notas])


_PUERTOS = {"http": 80, "https": 443, "ssh": 22, "telnet": 23, "ftp": 21, "dns": 53, "smtp": 25, "rdp": 3389}


def h_generar_acl(a):
    """ACL extendida nombrada para impedir trafico de una red a otra, aplicada cerca del origen."""
    org = _interfaz(a.get("origen")).network
    dst = _interfaz(a.get("destino")).network
    if org.version != 4 or dst.version != 4:
        raise ErrorHerramienta("Solo IPv4.")
    if org.overlaps(dst):
        raise ErrorHerramienta("El origen y el destino se solapan; revisa las redes.")
    servicio = str(a.get("servicio") or "todo").strip().lower()
    if servicio in ("todo", "ip", "todo el trafico", ""):
        regla, desc = "ip", "todo el tráfico"
    elif servicio in ("ping", "icmp"):
        regla, desc = "icmp", "ping (ICMP)"
    elif servicio in _PUERTOS or servicio.isdigit():
        puerto = _PUERTOS.get(servicio) or int(servicio)
        if not 1 <= puerto <= 65535:
            raise ErrorHerramienta("Puerto invalido.")
        regla, desc = "tcp", f"{servicio.upper() if not servicio.isdigit() else 'TCP'} (puerto {puerto})"
    else:
        raise ErrorHerramienta("servicio debe ser: todo, ping, http, https, ssh, telnet, ftp, dns, smtp, rdp o un puerto.")
    sufijo = f" eq {_PUERTOS.get(servicio) or servicio}" if regla == "tcp" else ""
    nombre = re.sub(r"[^A-Za-z0-9_-]", "_", str(a.get("nombre") or "BLOQUEO"))[:30].upper()
    iface = str(a.get("interfaz") or "").strip()
    if iface and not re.match(r"^[A-Za-z]+[0-9/.:]+$", iface):
        raise ErrorHerramienta("Interfaz invalida, ej: GigabitEthernet0/0.20")
    cfg = ["enable", "configure terminal", f"ip access-list extended {nombre}",
           f" remark Bloquea {_sin_tildes(desc)} de {org} hacia {dst}",   # IOS: solo ASCII
           f" deny {regla} {org.network_address} {org.hostmask} {dst.network_address} {dst.hostmask}{sufijo}",
           " permit ip any any"]
    if iface:
        cfg += [f"interface {iface}", f" ip access-group {nombre} in"]
    cfg += ["end", "write memory"]
    notas = [
        "- ACL **extendida**: se aplica lo más cerca posible del **origen**, en sentido **in**"
        + (f" (aquí, en {iface}, la subinterfaz/puerta de enlace de la red origen)." if iface else
           ": en la interfaz o subinterfaz que es la puerta de enlace de la red origen."),
        "- Sin el `permit ip any any` final, el deny implícito bloquearía todo lo demás.",
        "- Verifica con `show access-lists` (los contadores suben con cada coincidencia) y un ping o "
        "acceso desde la red origen.",
    ]
    if not iface:
        notas.append("- Falta la interfaz: indícala para obtener la línea `ip access-group`.")
    return "\n".join([f"ACL extendida {nombre}: bloquea {desc} de {org} a {dst}", "", "```", *cfg, "```", "", *notas])


_RE_DESTINO = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.\-:]{0,252}$")


def h_probar_conexion(a):
    destino = str(a.get("destino") or "").strip()
    if not _RE_DESTINO.match(destino):
        raise ErrorHerramienta("Destino invalido: usa una IP o un nombre como google.com.")
    tipo = str(a.get("tipo") or "ping").lower()
    if tipo == "traceroute":
        args = (["tracert", "-d", "-h", "20", "-w", "800", destino] if ES_WINDOWS
                else ["traceroute", "-n", "-m", "20", "-w", "1", destino])
        return "Traceroute:\n" + _ejecutar_fijo(args, 120)[-4000:]
    if tipo != "ping":
        raise ErrorHerramienta("tipo debe ser ping o traceroute.")
    try:
        n = max(1, min(int(a.get("cantidad") or 4), 10))
    except (TypeError, ValueError):
        n = 4
    args = ["ping", "-n" if ES_WINDOWS else "-c", str(n), destino]
    return "Ping:\n" + _ejecutar_fijo(args, 60)[-3000:]


def _equipos_red():
    salida = _ejecutar_fijo(["arp", "-a"] if ES_WINDOWS else ["ip", "neigh"], 20)
    filas = []
    for linea in salida.splitlines():
        m = re.match(r"^\s*(\d+\.\d+\.\d+\.\d+)\s+([0-9a-fA-F]{2}(?:[-:][0-9a-fA-F]{2}){5})", linea)
        if m:
            ip, mac = m.group(1), m.group(2).lower().replace(":", "-")
            if ip.startswith(("224.", "239.")) or ip.endswith(".255") or mac == "ff-ff-ff-ff-ff-ff":
                continue
            filas.append(f"- {ip}  MAC {mac}")
    if not filas:
        return "Equipos vistos en la red local: ninguno en la tabla ARP."
    return ("Equipos vistos recientemente en la red local (tabla ARP; solo los que han tenido trafico "
            "con este PC, no es un escaneo completo):\n" + "\n".join(filas[:60]))


def h_diagnosticar_red(a):
    modo = str(a.get("modo") or "dns").strip().lower()
    destino = str(a.get("destino") or "").strip()
    if modo == "dns":
        if not _RE_DESTINO.match(destino):
            raise ErrorHerramienta("Indica un dominio o IP valido en 'destino', ej: vercel.com o 8.8.8.8")
        v4, v6, ptr = [], [], ""
        try:
            for fam, _, _, _, sockaddr in socket.getaddrinfo(destino, None):
                ip = sockaddr[0]
                if fam == socket.AF_INET and ip not in v4:
                    v4.append(ip)
                elif fam == socket.AF_INET6 and ip not in v6:
                    v6.append(ip)
        except socket.gaierror as e:
            raise ErrorHerramienta(f"No se pudo resolver DNS para '{destino}': {e}")
        ip_ref = v4[0] if v4 else (v6[0] if v6 else "")
        if ip_ref:
            try:
                ptr = socket.gethostbyaddr(ip_ref)[0]
            except OSError:
                ptr = "(sin registro PTR)"
        lineas = [f"Resolucion DNS de `{destino}`:",
                  f"- IPv4 (A): {', '.join(v4) or '(ninguna)'}",
                  f"- IPv6 (AAAA): {', '.join(v6) or '(ninguna)'}",
                  f"- DNS inverso (PTR): {ptr or '(no disponible)'}"]
        return "\n".join(lineas)
    if modo == "puertos_remotos":
        if not _RE_DESTINO.match(destino):
            raise ErrorHerramienta("Indica un host o IP en 'destino'.")
        bruto = str(a.get("puertos") or "22,80,443").strip()
        lista_p = []
        for p_txt in re.split(r"[,;\s]+", bruto):
            if not p_txt:
                continue
            if not p_txt.isdigit() or not (1 <= int(p_txt) <= 65535):
                raise ErrorHerramienta(f"Puerto invalido: {p_txt}")
            if int(p_txt) not in lista_p:
                lista_p.append(int(p_txt))
        if not lista_p or len(lista_p) > 12:
            raise ErrorHerramienta("Indica entre 1 y 12 puertos TCP separados por coma, ej: 22,80,443,3000,5432")
        filas = [f"Prueba TCP hacia `{destino}`:", "| Puerto | Estado | Latencia TCP |", "|---|---|---|"]
        for p in lista_p:
            t0 = time.perf_counter()
            try:
                with socket.create_connection((destino, p), timeout=2.2):
                    ms = round((time.perf_counter() - t0) * 1000, 1)
                    filas.append(f"| {p}/tcp | **ABIERTO** | {ms} ms |")
            except socket.timeout:
                filas.append(f"| {p}/tcp | FILTRADO / TIMEOUT | >2200 ms |")
            except OSError:
                filas.append(f"| {p}/tcp | CERRADO | — |")
        return "\n".join(filas)
    if modo == "puertos_locales":
        if ES_WINDOWS:
            cmd = ("Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | "
                   "Select-Object LocalAddress,LocalPort,OwningProcess,"
                   "@{n='Proceso';e={(Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue).ProcessName}} | "
                   "Sort-Object LocalPort -Unique | Select-Object -First 35 | Format-Table -AutoSize | Out-String")
            return "Puertos TCP escuchando en este PC:\n" + _ejecutar_fijo(["powershell", "-NoProfile", "-NonInteractive", "-Command", cmd], 20)
        comando = ["ss", "-tulpn"] if shutil.which("ss") else ["netstat", "-tulpn"]
        salida = _ejecutar_fijo(comando, 20)
        return "Puertos TCP escuchando en este PC:\n" + "\n".join(salida.splitlines()[:35])
    if modo == "rutas":
        if ES_WINDOWS:
            cmd = ("Get-NetRoute -AddressFamily IPv4 | Where-Object { $_.NextHop -ne '0.0.0.0' -or $_.DestinationPrefix -eq '0.0.0.0/0' } | "
                   "Select-Object -First 25 DestinationPrefix,NextHop,InterfaceAlias,RouteMetric | Format-Table -AutoSize | Out-String")
            return "Tabla de rutas IPv4:\n" + _ejecutar_fijo(["powershell", "-NoProfile", "-NonInteractive", "-Command", cmd], 20)
        comando = ["ip", "route"] if shutil.which("ip") else ["netstat", "-rn"]
        salida = _ejecutar_fijo(comando, 20)
        return "Tabla de rutas:\n" + "\n".join(salida.splitlines()[:30])
    raise ErrorHerramienta("modo debe ser: dns, puertos_remotos, puertos_locales o rutas.")


def _kv_params(valor):
    """Acepta dict o cadena tipo 'frecuencia=5.8, distancia=12, ptx=20'."""
    if isinstance(valor, dict):
        return {str(k).strip().lower(): v for k, v in valor.items()}
    out = {}
    for trozo in re.split(r"[,;\n]+", str(valor or "")):
        if "=" in trozo or ":" in trozo:
            sep = "=" if "=" in trozo else ":"
            k, v = trozo.split(sep, 1)
            out[k.strip().lower()] = v.strip()
    return out


def _num_p(d, claves, defecto=None, nombre=""):
    for k in (claves if isinstance(claves, (list, tuple)) else [claves]):
        if k in d and str(d[k]).strip() != "":
            try:
                return float(str(d[k]).strip().replace(",", ".").split()[0])
            except ValueError:
                raise ErrorHerramienta(f"Valor numerico invalido en '{k}': {d[k]}")
    if defecto is not None:
        return float(defecto)
    raise ErrorHerramienta(f"Falta el parametro '{nombre or claves[0]}'.")


def h_calcular_telecom(a):
    tipo = str(a.get("tipo") or "").strip().lower()
    p = {**_kv_params(a.get("parametros")), **{k.lower(): v for k, v in a.items() if k != "parametros"}}
    if tipo == "radioenlace":
        f_ghz = _num_p(p, ("frecuencia_ghz", "frecuencia", "f"), None, "frecuencia_ghz (ej: 5.8)")
        d_km = _num_p(p, ("distancia_km", "distancia", "d"), None, "distancia_km (ej: 8.5)")
        if f_ghz <= 0 or d_km <= 0:
            raise ErrorHerramienta("La frecuencia y la distancia deben ser mayores a 0.")
        ptx = _num_p(p, ("ptx_dbm", "ptx"), 20.0)
        gtx = _num_p(p, ("gtx_dbi", "gtx"), 23.0)
        grx = _num_p(p, ("grx_dbi", "grx"), gtx)
        perd = _num_p(p, ("perdidas_db", "perdidas"), 2.0)
        sens = _num_p(p, ("sensibilidad_dbm", "sensibilidad"), -75.0)
        fspl = 92.45 + 20.0 * math.log10(f_ghz) + 20.0 * math.log10(d_km)
        pire = ptx + gtx - (perd / 2.0)
        prx = ptx + gtx + grx - fspl - perd
        margen = prx - sens
        fresnel_m = 17.32 * math.sqrt(d_km / (4.0 * f_ghz))
        fresnel_60 = fresnel_m * 0.60
        curvatura_m = (d_km ** 2) / (8.0 * (4.0 / 3.0) * 6371.0) * 1000.0   # K=4/3 en el punto medio
        estado = ("VIABLE (margen holgado >= 15 dB)" if margen >= 15
                  else "AJUSTADO (margen entre 10 y 15 dB: sensible a lluvia/interferencia)" if margen >= 10
                  else "CRITICO / NO VIABLE (margen < 10 dB o bajo sensibilidad)")
        return "\n".join([
            f"**Cálculo de Radioenlace** ({f_ghz} GHz a {d_km} km)",
            "| Parámetro | Valor | Fórmula / Referencia |",
            "|---|---|---|",
            f"| Pérdida en espacio libre (FSPL) | **{fspl:.2f} dB** | `92.45 + 20·log10({f_ghz}) + 20·log10({d_km})` |",
            f"| PIRE estimada (EIRP) | {pire:.2f} dBm | Verificar límite SUBTEL de la banda |",
            f"| Potencia recibida (Prx) | **{prx:.2f} dBm** | `{ptx} + {gtx} + {grx} - {fspl:.2f} - {perd}` |",
            f"| Sensibilidad objetivo Rx | {sens:.1f} dBm | Hoja de datos / modulación objetivo |",
            f"| Margen de desvanecimiento | **{margen:.2f} dB** | {estado} |",
            f"| Radio 1ª Zona de Fresnel (centro) | **{fresnel_m:.2f} m** | 60% libre exigido: **{fresnel_60:.2f} m** |",
            f"| Abultamiento terrestre (K=4/3, centro) | {curvatura_m:.2f} m | Sumar al despeje de torres |",
        ])
    if tipo == "gpon":
        d_km = _num_p(p, ("distancia_km", "distancia", "d"), None, "distancia_km")
        split_txt = str(p.get("splitters") or p.get("splitter") or "1:32").strip()
        tabla_sp = {2: 3.5, 4: 7.0, 8: 10.5, 16: 14.0, 32: 17.5, 64: 21.0, 128: 24.5}
        perd_split, detalle_sp = 0.0, []
        for s in re.split(r"[+,;\s]+", split_txt):
            if not s:
                continue
            m = re.match(r"^(?:1[:/])?(\d+)$", s.strip())
            if not m or int(m.group(1)) not in tabla_sp:
                raise ErrorHerramienta(f"Splitter '{s}' no reconocido. Usa ej: 1:32 o cascada 1:8+1:8")
            n_sp = int(m.group(1))
            perd_split += tabla_sp[n_sp]
            detalle_sp.append(f"1:{n_sp} ({tabla_sp[n_sp]} dB)")
        conectores = int(_num_p(p, ("conectores",), 4))
        empalmes = int(_num_p(p, ("empalmes",), max(1, math.ceil(d_km / 2.0))))
        margen = _num_p(p, ("margen_db", "margen"), 3.0)
        p_1310 = d_km * 0.35 + perd_split + conectores * 0.5 + empalmes * 0.1 + margen
        p_1490 = d_km * 0.25 + perd_split + conectores * 0.5 + empalmes * 0.1 + margen

        def eval_clase(nombre_c, pmin, pmax):
            if p_1310 < pmin:
                return f"Satura receptor (< {pmin} dB; requiere atenuador óptico)"
            if p_1310 <= pmax:
                return f"**CUMPLE {nombre_c}** (holgura de {pmax - p_1310:.2f} dB en 1310 nm)"
            return f"NO CUMPLE (excede {pmax} dB por {p_1310 - pmax:.2f} dB)"

        return "\n".join([
            f"**Presupuesto Óptico FTTH / GPON** ({d_km} km, splitters {' + '.join(detalle_sp)})",
            "| Componente | Detalle | Atenuación |",
            "|---|---|---|",
            f"| Fibra ascendente (1310 nm) | {d_km} km × 0.35 dB/km | {d_km * 0.35:.2f} dB |",
            f"| Fibra descendente (1490 nm) | {d_km} km × 0.25 dB/km | {d_km * 0.25:.2f} dB |",
            f"| Splitters ópticos | {' + '.join(detalle_sp)} | {perd_split:.2f} dB |",
            f"| Conectores y empalmes | {conectores} conect. (0.5 dB) + {empalmes} fusión (0.1 dB) | {conectores * 0.5 + empalmes * 0.1:.2f} dB |",
            f"| Margen de diseño/envejecimiento | Seguridad | {margen:.2f} dB |",
            f"| **Pérdida Total 1310 nm (peor caso)** | Sentido ONU → OLT | **{p_1310:.2f} dB** |",
            f"| **Pérdida Total 1490 nm** | Sentido OLT → ONU | **{p_1490:.2f} dB** |",
            f"| Evaluación SFP **Clase B+ (13–28 dB)** | Estándar ITU-T G.984.2 | {eval_clase('Clase B+', 13.0, 28.0)} |",
            f"| Evaluación SFP **Clase C+ (17–32 dB)** | Mayor alcance/split | {eval_clase('Clase C+', 17.0, 32.0)} |",
        ])
    if tipo == "voip":
        codec = str(p.get("codec") or "g711").lower().replace(".", "").replace("-", "")
        codecs = {"g711": ("G.711 (64 kbps)", 160, 50), "g729": ("G.729 (8 kbps)", 20, 50),
                  "g722": ("G.722 HD (64 kbps)", 160, 50), "opus": ("Opus voz (24 kbps aprox.)", 60, 50)}
        if codec not in codecs:
            raise ErrorHerramienta("codec debe ser: g711, g729, g722 u opus.")
        nom_c, payload, pps = codecs[codec]
        vlan_tag = str(p.get("vlan") or "si").lower() in ("si", "true", "1", "802.1q")
        cab_l2 = 22 if vlan_tag else 18   # Ethernet 18B o 802.1Q 22B
        kbps_llamada = ((payload + 40 + cab_l2) * 8 * pps) / 1000.0
        llamadas = int(_num_p(p, ("llamadas", "canales"), 20))
        erlangs = _num_p(p, ("erlangs",), 0.0)
        bloqueo_obj = _num_p(p, ("bloqueo_pct", "bloqueo"), 1.0) / 100.0
        fila_erlang = ""
        if erlangs > 0:
            b, canales_erl = 1.0, 0
            while b > bloqueo_obj and canales_erl < 2000:
                canales_erl += 1
                b = (erlangs * b) / (canales_erl + erlangs * b)
            llamadas = canales_erl
            fila_erlang = f"| Dimensionamiento Erlang B | {erlangs} Erlangs (bloqueo ≤ {bloqueo_obj * 100:.1f}%) -> **{canales_erl} canales** (B real = {b * 100:.2f}%) |\n"
        total_mbps = (kbps_llamada * llamadas) / 1000.0
        return (
            f"**Dimensionamiento VoIP** ({nom_c}, {'Ethernet 802.1Q' if vlan_tag else 'Ethernet estándar'})\n"
            "| Métrica | Valor |\n|---|---|\n"
            f"| Paquetización | {payload} B carga + 40 B IP/UDP/RTP + {cab_l2} B Capa 2 @ {pps} pps |\n"
            f"| Ancho de banda por llamada (1 sentido) | **{kbps_llamada:.1f} kbps** |\n"
            f"{fila_erlang}"
            f"| Llamadas simultáneas consideradas | {llamadas} |\n"
            f"| **Ancho de banda total por sentido** | **{kbps_llamada * llamadas:.1f} kbps ({total_mbps:.2f} Mbps)** |\n"
            f"| Recomendación QoS | Cola prioritaria LLQ (`priority`), marcado **DSCP EF (46)**, RTT < 150 ms, jitter < 30 ms |"
        )
    if tipo == "sumarizar":
        bruto = str(a.get("redes") or p.get("redes") or "").strip()
        trozos = [t.strip() for t in re.split(r"[,;\s\n]+", bruto) if t.strip()]
        if len(trozos) < 2:
            raise ErrorHerramienta("Indica al menos 2 redes en 'redes' separadas por coma, ej: 192.168.0.0/24, 192.168.1.0/24")
        redes = [ipaddress.ip_network(t, strict=False) for t in trozos]
        versiones = {r.version for r in redes}
        if len(versiones) > 1:
            raise ErrorHerramienta("No se pueden mezclar redes IPv4 e IPv6 en la misma sumarizacion.")
        colapsadas = list(ipaddress.collapse_addresses(redes))
        min_ip = min(int(r.network_address) for r in redes)
        max_ip = max(int(r.broadcast_address) for r in redes)
        bits_tot = 32 if redes[0].version == 4 else 128
        xor = min_ip ^ max_ip
        pref_comun = bits_tot - (xor.bit_length() if xor else 0)
        superred = ipaddress.ip_network(f"{ipaddress.ip_address(min_ip)}/{pref_comun}", strict=False)
        exacta = len(colapsadas) == 1 and colapsadas[0] == superred
        lineas = [
            f"**Sumarización CIDR** ({len(redes)} redes de entrada)",
            f"- Bloques contiguos exactos (`collapse_addresses`): **{', '.join(str(c) for c in colapsadas)}**",
            f"- Ruta sumarizada única que cubre todas: **{superred}**"
            + (f" (máscara `{superred.netmask}`, wildcard `{superred.hostmask}`)" if superred.version == 4 else ""),
            f"- Precisión: {'Exacta (sin direcciones extra incluidas)' if exacta else 'Incluye espacio adicional no listado (cuidado con solapamientos en otros routers)'}",
        ]
        if superred.version == 4:
            lineas.append(f"- Ruta estática sumarizada IOS: `ip route {superred.network_address} {superred.netmask} <next-hop>`")
        return "\n".join(lineas)
    raise ErrorHerramienta("tipo debe ser: radioenlace, gpon, voip o sumarizar.")


def h_generar_servicios_red(a):
    serv = str(a.get("servicio") or "").strip().lower()
    if serv == "ospf":
        pid = max(1, int(a.get("proceso") or 1))
        area = int(a.get("area") or 0)
        rid = str(a.get("router_id") or "").strip()
        redes_txt = [x.strip() for x in re.split(r"[,;\n]+", str(a.get("redes") or "")) if x.strip()]
        if not redes_txt:
            raise ErrorHerramienta("Indica las redes a publicar en 'redes', ej: 192.168.10.0/24, 10.0.0.0/30")
        cfg = ["enable", "configure terminal", f"router ospf {pid}"]
        if rid:
            ipaddress.IPv4Address(rid)
            cfg.append(f" router-id {rid}")
        for r_t in redes_txt:
            partes = r_t.split(":")
            net = _interfaz(partes[0]).network
            ar = int(partes[1]) if len(partes) > 1 and partes[1].isdigit() else area
            cfg.append(f" network {net.network_address} {net.hostmask} area {ar}")
        for pas in [x.strip() for x in re.split(r"[,;]+", str(a.get("pasivas") or "")) if x.strip()]:
            cfg.append(f" passive-interface {pas}")
        if a.get("ruta_defecto"):
            cfg.append(" default-information originate")
        cfg += ["end", "write memory"]
        ver = ["show ip ospf neighbor", "show ip protocols", "show ip route ospf"]
        return f"**Configuración OSPF (Proceso {pid})**\n\n```\n" + "\n".join(cfg) + "\n```\n\n**Verificación:** `" + "` · `".join(ver) + "`"

    if serv == "dhcp":
        net = _interfaz(a.get("red")).network
        if net.version != 4 or net.prefixlen > 30:
            raise ErrorHerramienta("Se requiere una red IPv4 con prefijo /30 o menor, ej: 192.168.10.0/24")
        gw = str(a.get("gateway") or (net.network_address + 1)).strip()
        dns = str(a.get("dns") or "8.8.8.8").strip()
        excl_fin = net.network_address + min(10, max(1, _hosts_utiles(net) // 5))
        nombre = re.sub(r"[^A-Za-z0-9_-]", "_", str(a.get("nombre") or "POOL_LAN"))[:30].upper()
        cfg = [
            "enable", "configure terminal",
            f"ip dhcp excluded-address {net.network_address + 1} {excl_fin}",
            f"ip dhcp pool {nombre}",
            f" network {net.network_address} {net.netmask}",
            f" default-router {gw}",
            f" dns-server {dns}",
            "end", "write memory",
        ]
        return (f"**Servidor DHCP Cisco IOS ({nombre} sobre {net})**\n\n```\n" + "\n".join(cfg) +
                "\n```\n- Si el servidor DHCP está en otra subred/VLAN, agrega `ip helper-address <IP_ROUTER_DHCP>` en la subinterfaz/SVI de los clientes.\n- Verifica con `show ip dhcp binding` y `show ip dhcp pool`.")

    if serv == "nat":
        redes_in = [_interfaz(x.strip()).network for x in re.split(r"[,;\n]+", str(a.get("redes_internas") or a.get("red") or "")) if x.strip()]
        if not redes_in:
            raise ErrorHerramienta("Indica las redes internas en 'redes_internas', ej: 192.168.10.0/24")
        if_out = str(a.get("interfaz_wan") or "GigabitEthernet0/1").strip()
        ifs_in = [x.strip() for x in re.split(r"[,;]+", str(a.get("interfaces_lan") or "GigabitEthernet0/0")) if x.strip()]
        cfg = ["enable", "configure terminal", "ip access-list standard NAT_LAN"]
        for n in redes_in:
            cfg.append(f" permit {n.network_address} {n.hostmask}")
        cfg.append(" exit")
        for i_in in ifs_in:
            cfg += [f"interface {i_in}", " ip nat inside"]
        cfg += [f"interface {if_out}", " ip nat outside", " exit",
                f"ip nat inside source list NAT_LAN interface {if_out} overload", "end", "write memory"]
        return ("**NAT con Sobrecarga (PAT / Overload)**\n\n```\n" + "\n".join(cfg) +
                "\n```\n- Verifica tráfico real desde una PC interna y revisa `show ip nat translations` y `show ip nat statistics`.")

    if serv == "ssh":
        host = re.sub(r"[^A-Za-z0-9-]", "", str(a.get("hostname") or "R1"))[:25] or "R1"
        dom = str(a.get("dominio") or "kryo.local").strip()
        usr = re.sub(r"[^A-Za-z0-9_-]", "", str(a.get("usuario") or "admin"))[:25] or "admin"
        clave = str(a.get("clave") or "Cisco1234!").strip()
        cfg = [
            "enable", "configure terminal",
            f"hostname {host}",
            "service password-encryption",
            f"enable secret {clave}",
            f"ip domain-name {dom}",
            f"username {usr} privilege 15 secret {clave}",
            "crypto key generate rsa general-keys modulus 2048",
            "ip ssh version 2",
            "ip ssh time-out 60",
            "ip ssh authentication-retries 3",
            "line vty 0 15",
            " login local",
            " transport input ssh",
            " exec-timeout 10 0",
            "end", "write memory",
        ]
        return f"**Hardening SSHv2 en Cisco IOS ({host}.{dom})**\n\n```\n" + "\n".join(cfg) + "\n```\n- Verifica con `show ip ssh` y `ssh -l " + usr + " <IP_EQUIPO>`."

    if serv == "svi":
        base = _interfaz(a.get("red") or "192.168.10.0/24").network
        partes_v = [x.strip() for x in re.split(r"[,;\n]+", str(a.get("vlans") or "")) if x.strip()]
        if not partes_v:
            raise ErrorHerramienta("Indica las VLANs en 'vlans', ej: VENTAS:10, RRHH:20")
        bits = math.ceil(math.log2(len(partes_v))) if len(partes_v) > 1 else 0
        subs = list(base.subnets(prefixlen_diff=bits))
        cfg = ["enable", "configure terminal", "hostname MLS1", "ip routing"]
        filas = ["| VLAN | Nombre | Subred | SVI Gateway |", "|---|---|---|---|"]
        for t_v, sub in zip(partes_v, subs):
            trozos = [z.strip() for z in t_v.split(":")]
            if len(trozos) < 2 or not trozos[1].isdigit():
                raise ErrorHerramienta(f"Formato de VLAN invalido '{t_v}'. Usa NOMBRE:ID, ej: VENTAS:10")
            nom, vid = re.sub(r"[^A-Za-z0-9_-]", "_", trozos[0]).upper(), int(trozos[1])
            gw = sub.network_address + 1
            filas.append(f"| {vid} | {nom} | {sub} | {gw} |")
            cfg += [f"vlan {vid}", f" name {nom}", f"interface Vlan{vid}",
                    f" description Gateway_{nom}", f" ip address {gw} {sub.netmask}", " no shutdown"]
        cfg += ["end", "write memory"]
        return "**Inter-VLAN con Switch Multicapa (SVI + ip routing)**\n\n" + "\n".join(filas) + "\n\n```\n" + "\n".join(cfg) + "\n```"

    raise ErrorHerramienta("servicio debe ser: ospf, dhcp, nat, ssh o svi.")


