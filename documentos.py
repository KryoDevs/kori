"""Documentos locales sin dependencias. No ejecuta macros ni relaciones externas."""
import html
import io
import re
import unicodedata
import zipfile
from xml.etree import ElementTree as ET
from xml.dom import minidom
from seguridad import validar_xml

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
NS = {'w': W}
CAMPO = re.compile(r'\{\{\s*([^{}]+?)\s*\}\}')


def paquete_docx(datos):
    try:
        z = zipfile.ZipFile(io.BytesIO(datos))
        infos = z.infolist()
        if len(infos) > 2000 or sum(i.file_size for i in infos) > 20_000_000:
            z.close()
            raise ValueError('Word descomprimido demasiado grande (máximo 20 MB / 2000 entradas).')
        if len({i.filename for i in infos}) != len(infos):
            z.close()
            raise ValueError('Word con entradas duplicadas.')
        if 'word/document.xml' not in z.namelist():
            z.close()
            raise ValueError('No es un documento Word válido.')
        for info in infos:
            nombre = info.filename.lower()
            if 'vbaproject' in nombre or nombre.startswith('word/embeddings/'):
                z.close()
                raise ValueError('No se admiten macros ni objetos incrustados ejecutables.')
            if nombre.endswith('.xml') or nombre.endswith('.rels'):
                contenido = z.read(info)
                try:
                    validar_xml(contenido)
                    if nombre.endswith('.rels'):
                        raiz = ET.fromstring(contenido)
                        for relacion in raiz:
                            if relacion.get('TargetMode') == 'External' and not relacion.get('Type', '').endswith('/hyperlink'):
                                raise ValueError('Recursos externos de Word bloqueados (excepto hipervínculos).')
                except (ValueError, ET.ParseError):
                    z.close()
                    raise
        return z
    except zipfile.BadZipFile as e:
        raise ValueError('Archivo DOCX inválido.') from e


def xml_seguro(datos):
    validar_xml(datos)
    try:
        return ET.fromstring(datos)
    except ET.ParseError as e:
        raise ValueError('XML de Word inválido.') from e


def partes(z):
    return [n for n in z.namelist() if re.fullmatch(
        r'word/(document|header\d+|footer\d+)\.xml', n)]


def texto_xml(root):
    return '\n'.join(''.join('\n' if t.tag == f'{{{W}}}br' else (t.text or '') for t in p.iter() if t.tag in {f'{{{W}}}t', f'{{{W}}}br'})
                     for p in root.iter(f'{{{W}}}p'))


def leer_docx(datos):
    with paquete_docx(datos) as z:
        return '\n'.join(texto_xml(xml_seguro(z.read(n))) for n in partes(z))


def rellenar_docx(datos, campos):
    """DOM conserva declaraciones y ámbitos de namespaces de la plantilla original."""
    salida = io.BytesIO()
    encontrados = set()
    with paquete_docx(datos) as z, zipfile.ZipFile(salida, 'w', zipfile.ZIP_DEFLATED) as out:
        for info in z.infolist():
            contenido = z.read(info.filename)
            if info.filename in partes(z):
                validar_xml(contenido)
                dom = minidom.parseString(contenido)
                try:
                    for p in dom.getElementsByTagNameNS(W, 'p'):
                        nodos = list(p.getElementsByTagNameNS(W, 't'))
                        valores = [''.join(c.data for c in n.childNodes if c.nodeType in (c.TEXT_NODE, c.CDATA_SECTION_NODE)) for n in nodos]
                        texto = ''.join(valores)
                        for m in reversed(list(CAMPO.finditer(texto))):
                            clave = m.group(1).strip()
                            encontrados.add(clave)
                            if clave not in campos or not isinstance(campos[clave], str) or not campos[clave].strip():
                                raise ValueError(f'Falta completar el campo obligatorio: {clave}')
                            inicio = 0
                            for i, valor in enumerate(valores):
                                fin = inicio + len(valor)
                                if inicio < m.end() and fin > m.start():
                                    izq = max(0, m.start() - inicio)
                                    der = min(len(valor), m.end() - inicio)
                                    inserto = campos[clave] if inicio <= m.start() < fin else ''
                                    valores[i] = valor[:izq] + inserto + valor[der:]
                                inicio = fin
                        for nodo, valor in zip(nodos, valores):
                            for c in list(nodo.childNodes):
                                nodo.removeChild(c)
                                c.unlink()
                            lineas = valor.split('\n')
                            nodo.setAttribute('xml:space', 'preserve')
                            nodo.appendChild(dom.createTextNode(lineas[0]))
                            ultimo = nodo
                            prefijo = (nodo.prefix + ':') if nodo.prefix else ''
                            for linea in lineas[1:]:
                                br = dom.createElementNS(W, prefijo + 'br')
                                t = dom.createElementNS(W, prefijo + 't')
                                t.setAttribute('xml:space', 'preserve')
                                t.appendChild(dom.createTextNode(linea))
                                padre = nodo.parentNode
                                padre.insertBefore(br, ultimo.nextSibling)
                                padre.insertBefore(t, br.nextSibling)
                                ultimo = t
                    contenido = dom.toxml(encoding='utf-8')
                    validar_xml(contenido)
                finally:
                    dom.unlink()
            out.writestr(info, contenido)
    if not encontrados:
        raise ValueError('La plantilla no contiene campos {{nombre}}. No se modificó el archivo.')
    resultado = salida.getvalue()
    leer_docx(resultado)
    return resultado


def crear_docx(texto):
    root = ET.Element(f'{{{W}}}document')
    body = ET.SubElement(root, f'{{{W}}}body')
    for linea in texto.splitlines():
        p = ET.SubElement(body, f'{{{W}}}p')
        nivel = re.match(r'^(#{1,3})\s+', linea)
        if nivel:
            props = ET.SubElement(p, f'{{{W}}}pPr')
            ET.SubElement(props, f'{{{W}}}outlineLvl', {f'{{{W}}}val': str(len(nivel[1]) - 1)})
            linea = linea[nivel.end():]
        run = ET.SubElement(p, f'{{{W}}}r')
        if nivel:
            ET.SubElement(ET.SubElement(run, f'{{{W}}}rPr'), f'{{{W}}}b')
        ET.SubElement(run, f'{{{W}}}t', {'{http://www.w3.org/XML/1998/namespace}space': 'preserve'}).text = linea
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
        z.writestr('_rels/.rels', '<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        z.writestr('word/document.xml', ET.tostring(root, encoding='utf-8', xml_declaration=True))
    return salida.getvalue()


def crear(texto, extension):
    if extension == '.docx':
        return crear_docx(texto)
    if extension == '.html':
        bloques = []
        for linea in texto.splitlines():
            h = re.match(r'^(#{1,3})\s+(.*)', linea)
            bloques.append(f'<h{len(h[1])}>{html.escape(h[2])}</h{len(h[1])}>' if h else f'<p>{html.escape(linea)}</p>')
        texto = '<!doctype html><html lang="es"><meta charset="utf-8"><title>Informe</title><style>body{font:12pt Georgia;line-height:1.5;max-width:800px;margin:3rem auto;padding:2rem}@media print{body{margin:0}}</style><body>' + '\n'.join(bloques) + '</body></html>'
    elif extension not in {'.md', '.txt'}:
        raise ValueError('Formatos admitidos: .docx, .md, .txt y .html.')
    return texto.encode('utf-8')


def revisar(texto, requisitos):
    normalizado = normalizar(texto)
    faltan = [r for r in requisitos if normalizar(r) not in normalizado]
    pendientes = re.findall(r'\{\{[^{}]+\}\}|\[(?:pendiente|completar|falta)[^\]]*\]|\bTODO\s*:', texto, re.I)
    return {'palabras': len(texto.split()), 'requisitos_no_encontrados': faltan,
            'marcadores_pendientes': pendientes[:30],
            'alcance': 'Comprobación textual, no certifica ortografía, veracidad, APA ni cumplimiento semántico. La IA debe revisar redacción y cada criterio con evidencia.'}


def normalizar(texto):
    return ''.join(c for c in unicodedata.normalize('NFD', texto.lower()) if unicodedata.category(c) != 'Mn')


def crear_docx_avanzado(texto):
    """Mejora opcional: estilos, márgenes, tablas y listas; fallback sin dependencias."""
    try:
        from docx import Document
        from docx.shared import Cm, Pt
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
    except ImportError:
        return crear_docx(texto)
    doc = Document()
    seccion = doc.sections[0]
    seccion.top_margin = seccion.bottom_margin = Cm(2.5)
    seccion.left_margin = seccion.right_margin = Cm(2.5)
    normal = doc.styles['Normal']
    normal.font.name = 'Calibri'
    normal.font.size = Pt(11)
    normal.paragraph_format.line_spacing = 1.5
    pagina = seccion.footer.paragraphs[0]
    pagina.alignment = 2
    campo = OxmlElement('w:fldSimple')
    campo.set(qn('w:instr'), 'PAGE')
    pagina._p.append(campo)
    lineas = texto.splitlines()
    i = 0
    codigo = False
    while i < len(lineas):
        linea = lineas[i]
        if linea.strip().startswith('```'):
            codigo = not codigo
            i += 1
            continue
        if codigo:
            p = doc.add_paragraph()
            r = p.add_run(linea)
            r.font.name = 'Consolas'
            r.font.size = Pt(9)
        elif re.match(r'^#{1,3}\s+', linea):
            h = re.match(r'^(#{1,3})\s+(.*)', linea)
            doc.add_heading(h[2], level=len(h[1]))
        elif linea.startswith('|') and i + 1 < len(lineas) and re.fullmatch(r'[| :\-]+', lineas[i + 1]):
            celdas = lambda t: [c.strip() for c in t.strip().strip('|').split('|')]
            cabecera = celdas(linea)
            tabla = doc.add_table(rows=1, cols=len(cabecera))
            tabla.style = 'Table Grid'
            for celda, valor in zip(tabla.rows[0].cells, cabecera):
                celda.text = valor
            i += 2
            while i < len(lineas) and lineas[i].startswith('|'):
                for celda, valor in zip(tabla.add_row().cells, celdas(lineas[i])):
                    celda.text = valor
                i += 1
            continue
        elif re.match(r'^[-*]\s+', linea):
            doc.add_paragraph(linea[2:], style='List Bullet')
        elif re.match(r'^\d+[.)]\s+', linea):
            doc.add_paragraph(re.sub(r'^\d+[.)]\s+', '', linea), style='List Number')
        else:
            doc.add_paragraph(linea)
        i += 1
    salida = io.BytesIO()
    doc.save(salida)
    datos = salida.getvalue()
    leer_docx(datos)
    return datos
