---
name: "telecomunicaciones-avanzadas"
description: "Telecomunicaciones y redes más allá de Cisco básico: equivalencias de comandos con MikroTik, Huawei y Juniper, cálculos de radioenlace, presupuesto óptico GPON/FTTH, ancho de banda VoIP y Erlang, diseño Wi-Fi, cableado estructurado, normativa, IPv6, SD-WAN, VXLAN, nube, automatización con Ansible y NETCONF, monitoreo, hardening y auditoría de equipos, y análisis de capturas de Wireshark (.pcap)."
---

# Telecomunicaciones avanzadas

Complementa a la skill ingeniero-redes-packet-tracer con los temas que van más allá de Cisco y Packet Tracer. Responde en español, a nivel de ingeniero, con resultados aplicables.

## Regla de exactitud

Estos temas dependen de versiones, hojas de datos y normas que cambian, así que:

- **Todo cálculo se hace con Python**, mostrando fórmula, datos de entrada con unidades y resultado. Nada de aritmética de memoria.
- **Valores del equipo real primero**: potencia, ganancia, sensibilidad, pérdidas y presupuesto óptico salen de la hoja de datos cuando el usuario la tiene. Los valores típicos de esta skill son para cuando no la tiene, y hay que decir que son típicos.
- **Sintaxis de fabricante**: lo que pase de lo básico se confirma en la documentación oficial de la versión que use el usuario antes de entregarlo. Pregunta la versión cuando la respuesta dependa de ella.
- **Normas y regulación**: el texto exacto de un estándar o de una norma chilena (SUBTEL, bandas, potencias permitidas) se busca y se cita; no se cita de memoria.
- Separa siempre lo calculado, lo supuesto y lo que falta medir en terreno.

## Otros fabricantes

Equivalencias básicas. La sintaxis cambia entre versiones, sobre todo RouterOS 6 frente a 7 y Junos con o sin ELS.

| Tarea | Cisco IOS | MikroTik RouterOS 7 | Huawei VRP | Juniper Junos |
|---|---|---|---|---|
| Ver configuración | `show running-config` | `/export` | `display current-configuration` | `show configuration` |
| Guardar | `copy running-config startup-config` | se guarda sola | `save` | `commit` |
| IP en interfaz | `ip address 10.0.0.1 255.255.255.0` | `/ip address add address=10.0.0.1/24 interface=ether1` | `ip address 10.0.0.1 24` | `set interfaces ge-0/0/0 unit 0 family inet address 10.0.0.1/24` |
| Ruta por defecto | `ip route 0.0.0.0 0.0.0.0 10.0.0.254` | `/ip route add dst-address=0.0.0.0/0 gateway=10.0.0.254` | `ip route-static 0.0.0.0 0 10.0.0.254` | `set routing-options static route 0.0.0.0/0 next-hop 10.0.0.254` |
| Crear VLAN | `vlan 10` | `/interface vlan add name=vlan10 vlan-id=10 interface=bridge1` | `vlan batch 10 20` | `set vlans V10 vlan-id 10` |
| Puerto trunk | `switchport mode trunk` | bridge con `vlan-filtering=yes` y entradas en `/interface bridge vlan` | `port link-type trunk` y `port trunk allow-pass vlan 10 20` | `set interfaces ge-0/0/1 unit 0 family ethernet-switching interface-mode trunk vlan members [V10 V20]` |
| OSPF | `router ospf 1` y `network ... area 0` | `/routing ospf instance`, `area` e `interface-template` | `ospf 1`, `area 0`, `network 10.0.0.0 0.0.0.255` | `set protocols ospf area 0.0.0.0 interface ge-0/0/0.0` |
| Tabla de rutas | `show ip route` | `/ip route print` | `display ip routing-table` | `show route` |
| Vecinos OSPF | `show ip ospf neighbor` | `/routing ospf neighbor print` | `display ospf peer` | `show ospf neighbor` |

Diferencias de modelo que conviene explicar:

- **Junos**: configuración candidata que se aplica con `commit`; `commit confirmed` revierte sola si se pierde el acceso; `rollback` vuelve a versiones anteriores.
- **MikroTik**: los cambios se aplican al instante; las VLANs se manejan sobre un bridge; el modo seguro (Safe Mode) deshace los cambios si se cae la sesión.
- **Huawei**: `undo` en vez de `no`, `quit` en vez de `exit`, `system-view` en vez de `configure terminal`, y hay que ejecutar `save`.

## Radioenlaces

- Pérdida en espacio libre: `FSPL(dB) = 92,45 + 20·log10(f en GHz) + 20·log10(d en km)`.
- Potencia recibida: `Prx(dBm) = Ptx + Gtx + Grx − FSPL − pérdidas de cables y conectores`.
- Margen de desvanecimiento: `Prx − sensibilidad del receptor` para la modulación objetivo. Como referencia de diseño se buscan 15 a 20 dB o más en enlaces largos; el valor exigido depende de la disponibilidad pedida.
- Radio de la primera zona de Fresnel en un punto: `r(m) = 17,32·raiz(d1·d2 / (f·D))`, con distancias en km y f en GHz; en el punto medio queda `17,32·raiz(D / (4·f))`. Debe quedar despejado al menos el 60 %.
- En enlaces largos suma la curvatura terrestre al calcular la altura de las antenas, y verifica la PIRE contra el límite legal de la banda.
- Lo calculado es teórico: la línea de vista y los obstáculos se confirman con perfil de terreno o visita.

## Fibra óptica y GPON

- Pérdida total: `atenuación·longitud + splitters + conectores + empalmes + margen de seguridad`.
- Valores típicos: 0,35 dB/km a 1310 nm y 0,25 dB/km a 1490 y 1550 nm; conector 0,5 dB; empalme por fusión 0,1 dB; margen 3 dB.
- Splitters (típico): 1:2 ≈ 3,5 dB; 1:4 ≈ 7 dB; 1:8 ≈ 10,5 dB; 1:16 ≈ 14 dB; 1:32 ≈ 17,5 dB; 1:64 ≈ 21 dB.
- El total debe quedar dentro del rango de la clase óptica: B+ entre 13 y 28 dB, C+ entre 17 y 32 dB. Bajo el mínimo se satura el receptor y hace falta atenuador.
- Calcula el sentido ascendente (1310 nm), que es el más exigente, y el alcance lógico según el equipo.

## VoIP y dimensionamiento de tráfico

- Ancho de banda por llamada y por sentido: `(carga útil + 40 bytes de IP/UDP/RTP + cabecera de capa 2) × 8 × paquetes por segundo`.
- Con paquetes de 20 ms (50 por segundo) sobre Ethernet (18 bytes): G.711 lleva 160 bytes de carga, 87,2 kbps; G.729 lleva 20 bytes, 31,2 kbps.
- Tráfico en Erlang: `A = llamadas en la hora cargada × duración media en horas`.
- Canales necesarios con Erlang B, calculado de forma recursiva: `B(0) = 1`, `B(n) = A·B(n−1) / (n + A·B(n−1))`, aumentando n hasta que B quede bajo la probabilidad de bloqueo pedida (1 % si no se indica).
- Calidad: retardo de ida bajo 150 ms, jitter bajo 30 ms y pérdida bajo 1 % como objetivos habituales; QoS con marcado EF para la voz.

## Wi-Fi

- En 2,4 GHz solo los canales 1, 6 y 11 no se solapan; usa ancho de 20 MHz en esa banda.
- Diseña para −67 dBm o mejor donde haya voz y −70 dBm para datos, con solapamiento de celdas del orden de 15 a 20 % para el roaming.
- Dimensiona por cantidad de clientes y tráfico por AP, no solo por cobertura; baja la potencia antes que subirla cuando hay muchos AP.
- La cobertura real se confirma con un estudio en sitio; lo calculado es una estimación.

## Cableado estructurado

- Cobre: enlace permanente de hasta 90 m y canal de hasta 100 m (TIA-568 / ISO/IEC 11801).
- Categoría según velocidad: Cat 6 para 1 Gb/s a 100 m (10 Gb/s solo en tramos cortos), Cat 6A para 10 Gb/s a 100 m.
- Fibra para troncales entre edificios y distancias mayores; monomodo para distancias largas.
- En un proyecto entrega: plano o esquema de recorridos, tabla de puntos por área, rotulación, lista de materiales y pruebas de certificación a realizar.

## IPv6 y arquitecturas modernas

- **IPv6**: /64 por segmento y /127 en punto a punto; SLAAC frente a DHCPv6; link-local como siguiente salto; OSPFv3; doble pila y mecanismos de transición.
- **SD-WAN, VXLAN con EVPN en spine-leaf, VRF, MPLS y nube** (VPC, subredes, tablas de rutas, VPN sitio a sitio, enlaces dedicados): explica el diseño y sus razones; los detalles de producto se verifican en la documentación vigente porque cambian rápido.
- **Redes de acceso**: xDSL, HFC, FTTH y enlaces inalámbricos fijos; compara por alcance, capacidad y costo según el caso.
- Estos temas no se pueden practicar en Packet Tracer: recomienda GNS3, EVE-NG, Cisco Modeling Labs o los entornos de prueba del fabricante.

## Automatización y monitoreo

- Netmiko y NAPALM para CLI, Ansible para despliegues repetibles, NETCONF/RESTCONF con modelos YANG, plantillas Jinja2 y control de versiones de las configuraciones.
- Entrega código completo, di contra qué se puede probar (equipo real, GNS3, EVE-NG o entorno de prueba del fabricante) y qué parte no fue ejecutada. Las credenciales nunca van escritas en el código.
- Monitoreo: SNMP v3 antes que v2c, Syslog, NetFlow, NTP como requisito, y herramientas como Zabbix, LibreNMS o Grafana. Define qué se mide y qué umbral dispara una alerta.

## Hardening y auditoría

Orientado a defender y auditar redes propias o de laboratorio.

- **Acceso**: `enable secret`, usuarios locales con secreto o AAA, SSH v2 con dominio y claves RSA de 2048 bits, `transport input ssh`, ACL en las VTY, `exec-timeout`, banner legal, `service password-encryption`.
- **Capa 2**: puertos sin uso apagados y en una VLAN sin uso, VLAN nativa distinta de la 1 y sin hosts, port-security, DHCP snooping, inspección dinámica de ARP, BPDU guard y PortFast en puertos de acceso, DTP desactivado en puertos de usuario.
- **Servicios**: desactivar los que no se usan (servidor HTTP, CDP hacia redes externas), NTP autenticado, Syslog centralizado, SNMP v3.
- **Red**: segmentación por zonas, ACL con el criterio de menor privilegio, firewall con estado, VPN IPsec y DMZ para servicios publicados.
- En una auditoría entrega una tabla **Control | Estado | Evidencia | Corrección**, basada solo en la configuración que entregó el usuario.

## Capturas de Wireshark (.pcap / .pcapng)

- Analízalas con `tshark` o Scapy, no a ojo. Empieza por un resumen: protocolos, conversaciones, duración y volumen.
- Filtra según el síntoma: retransmisiones y ventana cero en TCP, ARP sin respuesta, DHCP incompleto (falta Offer o Ack), DNS sin respuesta o con error, ICMP unreachable, saludos OSPF con parámetros distintos, tormentas de broadcast.
- Entrega el diagnóstico con los números de trama que lo respaldan y el filtro de Wireshark para que el usuario lo vea por sí mismo.
- Una captura muestra lo que pasó en un punto de la red: di qué no se puede concluir desde ese punto.