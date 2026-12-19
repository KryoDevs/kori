---
name: "packet-tracer-archivos"
description: "Abrir, analizar, validar, corregir o editar archivos de Cisco Packet Tracer (.pkt y .pka): convertirlos a XML y de vuelta, listar equipos, enlaces y configuraciones, detectar errores de la topología con un validador, aplicar correcciones y entregar un .pkt nuevo. Usar siempre que el usuario adjunte o mencione un archivo .pkt o .pka."
---

# Archivos de Packet Tracer (.pkt / .pka)

Los `.pkt` y `.pka` son XML comprimido y cifrado con un formato propietario. No se leen ni editan directamente: se convierten a XML, se edita el XML y se vuelve a convertir. Nunca modifiques los bytes del archivo a mano.

Para decidir **qué** corregir en la red (VLANs, OSPF, direccionamiento, pauta de evaluación), aplica la skill ingeniero-redes-packet-tracer. Esta skill cubre **cómo** leer y escribir el archivo sin dañarlo.

## Reglas que no se rompen

1. El original no se toca: trabaja sobre una copia y entrega un archivo nuevo con otro nombre (p. ej. `nombre_corregido.pkt`).
2. Antes de editar, haz el ciclo completo sin cambios (decodificar, codificar, decodificar) y comprueba que los dos XML son idénticos. Si no lo son, no edites: informa y usa la ruta alternativa.
3. Cambios mínimos y acotados, hechos con un script, sobre el texto del XML. No cargues y vuelvas a serializar el documento completo.
4. Después de editar: el XML debe seguir bien formado, el validador no debe mostrar observaciones nuevas y el `.pkt` final, al decodificarlo, debe dar exactamente el XML editado.
5. Di siempre qué se comprobó y qué no. Desde aquí no se ejecuta Packet Tracer: pings, convergencia de OSPF y estado de enlaces los confirma el usuario al abrir el archivo.
6. Si algo falla, dilo; no simules que el archivo fue editado.

## Conversor (`ptcodec.py`)

Implementación propia en Python. Requiere `pip install twofish`. Comprobado con Packet Tracer 8.2.2: lectura, escritura y ciclo completo idéntico.

```python
#!/usr/bin/env python3
# Uso: ptcodec.py d entrada.pkt salida.xml | ptcodec.py e entrada.xml salida.pkt
# Formato: ofuscacion -> Twofish EAX (clave 137 x16, nonce 16 x16) -> ofuscacion -> zlib
import ctypes, glob, site, sys, sysconfig, zlib

# El paquete twofish de PyPI usa el modulo imp (eliminado en Python 3.12+),
# por eso se carga directamente su biblioteca compilada.
_dirs = set(site.getsitepackages() + [site.getusersitepackages(),
            sysconfig.get_paths()['purelib'], sysconfig.get_paths()['platlib']])
_so = [p for d in _dirs for p in glob.glob(d + '/_twofish*')]
if not _so:
    sys.exit('Falta el paquete twofish: pip install twofish')
_lib = ctypes.cdll.LoadLibrary(_so[0])

class _Key(ctypes.Structure):
    _fields_ = [('s', (ctypes.c_uint32 * 4) * 256), ('K', ctypes.c_uint32 * 40)]

_lib.exp_Twofish_initialise.restype = None
_lib.exp_Twofish_prepare_key.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.POINTER(_Key)]
_lib.exp_Twofish_prepare_key.restype = None
_lib.exp_Twofish_encrypt.argtypes = [ctypes.POINTER(_Key), ctypes.c_char_p, ctypes.c_char_p]
_lib.exp_Twofish_encrypt.restype = None
_lib.exp_Twofish_initialise()

KEY, NONCE, BS = bytes([137] * 16), bytes([16] * 16), 16

def _xor(a, b):
    return bytes(x ^ y for x, y in zip(a, b))

def _dbl(block):
    n = int.from_bytes(block, 'big') << 1
    if n >> 128:
        n = (n & ((1 << 128) - 1)) ^ 0x87
    return n.to_bytes(16, 'big')

class EAX:
    def __init__(self, key):
        self.key = _Key()
        _lib.exp_Twofish_prepare_key(key, len(key), ctypes.pointer(self.key))
        self.k1 = _dbl(self._enc(bytes(BS)))
        self.k2 = _dbl(self.k1)

    def _enc(self, block):
        out = ctypes.create_string_buffer(16)
        _lib.exp_Twofish_encrypt(ctypes.pointer(self.key), bytes(block), out)
        return out.raw

    def _cmac(self, msg):
        if msg and len(msg) % BS == 0:
            last, body = _xor(msg[-BS:], self.k1), msg[:-BS]
        else:
            r = len(msg) % BS
            tail = msg[len(msg) - r:] if r else bytes()
            last = _xor(tail + bytes([0x80]) + bytes(BS - r - 1), self.k2)
            body = msg[:len(msg) - r]
        x = bytes(BS)
        for i in range(0, len(body), BS):
            x = self._enc(_xor(x, body[i:i + BS]))
        return self._enc(_xor(x, last))

    def _omac(self, t, msg):
        return self._cmac(bytes(BS - 1) + bytes([t]) + msg)

    def _ctr(self, start, data):
        ctr, out = int.from_bytes(start, 'big'), bytearray()
        for i in range(0, len(data), BS):
            out += _xor(data[i:i + BS], self._enc(ctr.to_bytes(16, 'big')))
            ctr = (ctr + 1) & ((1 << 128) - 1)
        return bytes(out)

    def _tag(self, n, ct):
        return _xor(_xor(n, self._omac(1, bytes())), self._omac(2, ct))

    def encrypt(self, nonce, pt):
        n = self._omac(0, nonce)
        ct = self._ctr(n, pt)
        return ct + self._tag(n, ct)

    def decrypt(self, nonce, data):
        ct, tag = data[:-BS], data[-BS:]
        n = self._omac(0, nonce)
        if self._tag(n, ct) != tag:
            raise ValueError('MAC invalido: formato no soportado o archivo danado')
        return self._ctr(n, ct)

def decode(raw):
    l = len(raw)
    s1 = bytes(raw[l - 1 - i] ^ ((l - i * l) & 0xFF) for i in range(l))
    s2 = EAX(KEY).decrypt(NONCE, s1)
    m = len(s2)
    s3 = bytes(s2[i] ^ ((m - i) & 0xFF) for i in range(m))
    return zlib.decompress(s3[4:])

def encode(xml):
    comp = len(xml).to_bytes(4, 'big') + zlib.compress(xml, -1)
    m = len(comp)
    enc = EAX(KEY).encrypt(NONCE, bytes(comp[i] ^ ((m - i) & 0xFF) for i in range(m)))
    l = len(enc)
    out = bytearray(l)
    for i in range(l):
        out[l - 1 - i] = enc[i] ^ ((l - i * l) & 0xFF)
    return bytes(out)

if __name__ == '__main__':
    mode, src, dst = sys.argv[1:4]
    data = open(src, 'rb').read()
    open(dst, 'wb').write(decode(data) if mode == 'd' else encode(data))
```

Si `decode` lanza el error de MAC, el archivo usa otro formato (versión muy antigua o más nueva): informa y pasa a la ruta alternativa. El XML correcto empieza con la raíz `PACKETTRACER5` e incluye `VERSION`.

Como respaldo existe la herramienta de código abierto pka2xml (https://github.com/mircodz/pka2xml), con `pka2xml -d entrada.pkt salida.xml` y `pka2xml -e entrada.xml salida.pkt`; requiere compilar con CryptoPP y RE2, y en algunos entornos no se permite compilar ni ejecutar código externo, por eso el conversor en Python es el método preferido.

## Validador (`ptcheck.py`)

Lista los errores que más se repiten: IP duplicadas, hosts sin gateway o con gateway inexistente, interfaces que OSPF no cubre, enlaces entre switches sin trunk, VLAN nativa distinta entre extremos, EtherChannel en un solo extremo o mezclando vecinos, VLANs que no existen en ambos switches, router-on-a-stick sin trunk en el switch, extremos de un enlace en subredes distintas y hostnames por defecto. Comprobado con Packet Tracer 8.2.2.

Es una ayuda, no un reemplazo de la revisión: no cubre ACL, NAT, DHCP, STP ni lo que pida la pauta, y una observación puede ser intencional en el diseño. Lee siempre también las configuraciones completas.

```python
#!/usr/bin/env python3
# Uso: ptcheck.py archivo.xml   (XML obtenido con ptcodec.py d)
# Revisa errores tipicos de una topologia de Packet Tracer y los lista.
import ipaddress as ipa, sys
import xml.etree.ElementTree as ET
from collections import defaultdict

net = ET.parse(sys.argv[1]).getroot().find('NETWORK')
dev, issues = {}, []
for d in net.find('DEVICES'):
    e = d.find('ENGINE')
    rc = e.find('RUNNINGCONFIG')
    cfg = [l.text or '' for l in rc.findall('LINE')] if rc is not None else None
    ifs, cur, ospf, sect = defaultdict(list), None, [], None
    for l in cfg or []:
        if not l.startswith(' '):
            sect = l
            cur = l[10:] if l.startswith('interface ') else None
        elif cur:
            ifs[cur].append(l.strip())
        elif sect and sect.startswith('router ospf'):
            w = l.split()
            if w[0] == 'network' and len(w) >= 3:
                ospf.append((int(ipa.ip_address(w[1])), int(ipa.ip_address(w[2]))))
    v = e.find('VLANS')
    vl = {int(x.get('number')) for x in v} if v is not None else None
    host = None
    if cfg is None:
        for p in e.iter('PORT'):
            if p.findtext('IP'):
                host = (p.findtext('IP'), p.findtext('SUBNET'), e.findtext('GATEWAY') or '')
    dev[e.findtext('SAVE_REF_ID')] = dict(name=e.findtext('NAME'), ifs=ifs, ospf=ospf, vlans=vl, host=host, cfg=cfg)

def val(lines, prefix, default=None):
    for l in lines:
        if l.startswith(prefix):
            return l[len(prefix):].split()[0]
    return default

# --- direcciones IP: duplicados, gateways, OSPF ---
owners = defaultdict(list)
for d in dev.values():
    for i, lines in d['ifs'].items():
        a = val(lines, 'ip address ')
        if a and a != 'dhcp':
            mask = [l for l in lines if l.startswith('ip address ')][0].split()[3]
            owners[a].append(d['name'] + ' ' + i)
            if d['ospf'] and 'shutdown' not in lines:
                n = int(ipa.ip_address(a))
                if not any((n & ~w) == (b & ~w) for b, w in d['ospf']):
                    issues.append(f"OSPF: {d['name']} {i} ({a}) no esta cubierta por ningun 'network'")
            d.setdefault('l3', {})[i] = ipa.ip_interface(a + '/' + mask)
    if d['host']:
        owners[d['host'][0]].append(d['name'])
for a, o in owners.items():
    if len(o) > 1:
        issues.append(f"IP duplicada {a}: {', '.join(o)}")
for d in dev.values():
    if d['host']:
        ip, mask, gw = d['host']
        if not gw:
            issues.append(f"Host {d['name']} ({ip}) sin gateway")
        elif ipa.ip_address(gw) not in ipa.ip_interface(ip + '/' + mask).network:
            issues.append(f"Host {d['name']}: gateway {gw} fuera de su subred")
        elif gw not in owners:
            issues.append(f"Host {d['name']}: nadie tiene configurada la IP del gateway {gw}")

# --- enlaces: trunks, nativa, EtherChannel, VLANs, subredes ---
def sw(d, port):
    l = d['ifs'].get(port, [])
    return dict(mode=val(l, 'switchport mode ', 'auto'), native=val(l, 'switchport trunk native vlan ', '1'),
                access=int(val(l, 'switchport access vlan ', '1')), group=val(l, 'channel-group '))

groups = defaultdict(set)
for l in net.find('LINKS'):
    c = l.find('CABLE')
    a, b = dev[c.findtext('FROM')], dev[c.findtext('TO')]
    pa, pb = [p.text for p in c.findall('PORT')]
    tag = f"{a['name']} {pa} <-> {b['name']} {pb}"
    for x, px, y in ((a, pa, b), (b, pb, a)):
        if x['vlans'] is not None:
            s = sw(x, px)
            if s['group']:
                groups[(x['name'], s['group'])].add(y['name'])
            if s['mode'] == 'access' and s['access'] not in x['vlans']:
                issues.append(f"VLAN {s['access']} no existe en {x['name']} (puerto de acceso {px})")
            if y['vlans'] is None and any(i.split('.')[0] == (pb if x is a else pa) for i in y['ifs'] if '.' in i) and s['mode'] != 'trunk':
                issues.append(f"{tag}: el router usa subinterfaces pero {x['name']} {px} no esta en 'switchport mode trunk'")
    if a['vlans'] is not None and b['vlans'] is not None:
        sa, sb = sw(a, pa), sw(b, pb)
        if 'trunk' not in (sa['mode'], sb['mode']) and sa['mode'] != 'access' and sb['mode'] != 'access':
            issues.append(f"{tag}: enlace entre switches sin trunk (ambos en DTP auto)")
        if sa['native'] != sb['native']:
            issues.append(f"{tag}: VLAN nativa distinta ({sa['native']} / {sb['native']})")
        if bool(sa['group']) != bool(sb['group']):
            issues.append(f"{tag}: EtherChannel configurado en un solo extremo")
        diff = (a['vlans'] ^ b['vlans']) - {1002, 1003, 1004, 1005}
        if diff:
            issues.append(f"{tag}: VLANs que no existen en ambos switches: {sorted(diff)}")
    la, lb = a.get('l3', {}).get(pa), b.get('l3', {}).get(pb)
    if la and lb and la.network != lb.network:
        issues.append(f"{tag}: extremos en subredes distintas ({la} / {lb})")
for (name, g), peers in groups.items():
    if len(peers) > 1:
        issues.append(f"{name}: channel-group {g} mezcla enlaces hacia {sorted(peers)}")

# --- routers con subinterfaces: VLAN nativa; hostnames ---
for d in dev.values():
    for i, lines in d['ifs'].items():
        if any(l.startswith('encapsulation dot1Q') and l.endswith('native') for l in lines):
            issues.append(f"{d['name']} {i}: marcada como VLAN nativa; confirmar que coincide con la nativa del trunk del switch")
    if d['cfg'] is not None and d['cfg'] and not any(l.startswith('hostname ') and l.split()[1] not in ('Router', 'Switch') for l in d['cfg']):
        issues.append(f"{d['name']}: hostname por defecto")

print(f"{len(issues)} observaciones")
for i in sorted(set(issues)):
    print(' -', i)
```

## Flujo de trabajo

1. **Copiar** el archivo (adjunto en el chat o desde la carpeta conectada del computador del usuario) a una carpeta de trabajo. Mantén los scripts en una carpeta distinta de la de los datos.
2. **Decodificar** con `ptcodec.py d` y hacer la prueba de ciclo completo sin cambios.
3. **Inspeccionar** con Python (`xml.etree.ElementTree`), sin volcar el XML entero a la conversación: lista de equipos y modelos, tabla de enlaces, running-config de cada router y switch, VLANs de cada switch, e IP, máscara, gateway y DNS de cada host. Busca también notas o instrucciones dentro del archivo.
4. **Validar** con `ptcheck.py` y leer las configuraciones completas.
5. **Entregar el análisis** cuando se pida revisar: inventario, tabla de direccionamiento reconstruida, tabla de enlaces y errores encontrados, cada uno con síntoma y corrección. Si el archivo no trae la pauta ni notas con el enunciado, dilo y corrige según lo que la topología deja ver.
6. **Editar** con un script (ver la sección siguiente).
7. **Comparar** antes y después: muestra las diferencias de configuración por dispositivo y confirma que solo cambió lo previsto.
8. **Validar de nuevo** con `ptcheck.py` sobre el XML editado.
9. **Codificar** con `ptcodec.py e` a un archivo nuevo, decodificarlo otra vez y comparar con el XML editado.
10. **Entregar** el `.pkt` nuevo con el resumen de cambios por dispositivo, lo que quedó sin tocar y por qué, y los comandos `show` que el usuario debe ejecutar para confirmar.

## Cómo guarda Packet Tracer el estado (comprobado en 8.2.2)

- **Estructura**: `PACKETTRACER5 > NETWORK > DEVICES > DEVICE > ENGINE` para cada equipo y `NETWORK > LINKS > LINK > CABLE` para cada cable. Confirma los nombres reales de las etiquetas en el archivo antes de escribir el script, porque cambian entre versiones.
- **Routers y switches**: la configuración se reconstruye desde las líneas `LINE` de `RUNNINGCONFIG`. No hay etiquetas aparte para OSPF, trunks, channel-groups ni port-security: se cambian editando esas líneas. Respeta el formato de IOS (un espacio de sangría dentro de cada bloque, `!` como separador, bloques `interface` en el orden en que IOS los muestra, `Port-channel` antes de las interfaces físicas).
- **VLANs de los switches**: no están en el running-config. Hay dos bloques `VLANS` por switch, uno dentro de `FILE_MANAGER` (el `vlan.dat`, acompañado de `VLAN_COUNT`) y otro directo en `ENGINE`. Deben quedar iguales, con `VLAN_COUNT` igual a la cantidad de entradas.
- **PC y servidores**: el gateway va en `ENGINE/GATEWAY` y en `PORT_GATEWAY` del puerto que tiene la IP; el DNS va en `PORT_DNS` y en `DNS_CLIENT/SERVER_IP`; la IP y la máscara, en `IP` y `SUBNET` del puerto.
- **Enlaces**: `FROM` y `TO` llevan el `SAVE_REF_ID` de cada equipo y los dos `PORT` llevan los nombres de interfaz; en seriales, `DCEDEV` y `DCEPORT` indican el extremo DCE.
- **STARTUPCONFIG** vacío significa que el usuario no guardó: recuérdale ejecutar `copy running-config startup-config` en cada equipo.

## Cómo editar sin dañar el archivo

- Separa el texto en bloques `<DEVICE>...</DEVICE>` e identifica cada uno por su `NAME`. Aplica reemplazos acotados dentro del bloque que corresponde.
- Para el running-config: extrae las líneas, comprueba que reescribirlas sin cambios produce exactamente el mismo texto, modifica la lista y reescribe. Escapa los caracteres especiales de XML.
- Usa aserciones en el script: cada reemplazo debe ocurrir la cantidad exacta de veces esperada; si no, el script se detiene sin escribir nada.
- **Riesgo bajo**: líneas de configuración, VLANs, hostnames, IP, gateway y DNS de hosts.
- **Riesgo alto**: agregar o quitar equipos, módulos o enlaces. Avisa siempre antes de entregar un archivo con este tipo de cambio.

## Crear equipos y enlaces (plantillas)

Cada modelo trae cientos de etiquetas propias, así que no escribas un bloque `DEVICE` de memoria.

- Pide al usuario un `.pkt` de muestra con un equipo de cada modelo que use y un cable de cada tipo ya conectado, sin configurar. De ahí salen las plantillas.
- Para agregar un equipo: copia el bloque `DEVICE` del mismo modelo y cambia `NAME`, `SAVE_REF_ID` (único en el archivo), las direcciones `MACADDRESS` y `BIA` de cada puerto y `BUILD_IN_ADDR` (únicas), el número de serie y las coordenadas del bloque `WORKSPACE/LOGICAL`.
- Para agregar un enlace: copia un `LINK` del mismo tipo y ajusta `FROM`, `TO` y los dos `PORT`; en seriales, también `DCEDEV` y `DCEPORT`.
- Agrega de a pocos y valida en cada paso. Este procedimiento no está comprobado en Packet Tracer: dilo al entregar y pide al usuario confirmar que el archivo abre y que los equipos aparecen conectados. Si no abre, vuelve a la entrega por diagrama, tablas y configuración para pegar.
- Sin archivo de muestra, clona solo modelos que ya existan en el archivo que se está editando.

## Versiones y archivos .pka

- Solo está comprobada la versión 8.2.2. Con cualquier otra (campo `VERSION`), la prueba de ciclo completo decide si se puede editar, y hay que decirle al usuario que esa versión no estaba comprobada.
- Si Packet Tracer avisa que el archivo es de otra versión, no cambies el campo `VERSION` por tu cuenta: informa y deja que el usuario decida.
- Los `.pka` usan el mismo contenedor y además traen el enunciado, la red de respuesta y los ítems de evaluación. Léelos para entender qué se pide y corregir la red del usuario. No modifiques el bloque de la actividad (respuestas, puntajes, bloqueos, contraseña) ni uses herramientas para saltarse el inicio de sesión o marcar actividades como completadas.

## Ruta alternativa (cuando no se puede convertir o editar el archivo)

- Pedir el `show running-config` de cada equipo, o que exporte la configuración desde la pestaña Config de Packet Tracer, y devolver la configuración corregida en bloques para pegar.
- Generar con Python un `.txt` por dispositivo, más la lista de componentes y la tabla de conexiones para armar la topología en el lienzo.
- Si hay acceso al escritorio del usuario y Packet Tracer está abierto, aplicar los cambios en la CLI de cada dispositivo dentro de la aplicación.