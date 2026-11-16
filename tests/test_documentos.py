import io
import tempfile
import unittest
import zipfile
from pathlib import Path

import documentos
import kori


class TestDocumentos(unittest.TestCase):
    def test_word_y_unicode(self):
        texto = '# Informe técnico\nIntroducción\nTexto con ñ y <datos> & símbolos.'
        leido = documentos.leer_docx(documentos.crear_docx(texto))
        self.assertIn('Informe técnico', leido)
        self.assertIn('<datos> & símbolos.', leido)

    def test_plantilla_runs_y_preservacion(self):
        original = documentos.crear_docx('{{titulo}} / {{autor}}')
        salida = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(original)) as z, zipfile.ZipFile(salida, 'w') as out:
            for n in z.namelist():
                datos = z.read(n)
                if n == 'word/document.xml':
                    datos = datos.replace(b'{{titulo}}', b'{{ti</ns0:t></ns0:r><ns0:r><ns0:t>tulo}}')
                out.writestr(n, datos)
            out.writestr('word/media/logo.png', b'logo original')
        resultado = documentos.rellenar_docx(salida.getvalue(), {'titulo': 'Redes\nResultados', 'autor': 'José'})
        self.assertEqual(documentos.leer_docx(resultado), 'Redes\nResultados / José')
        with zipfile.ZipFile(io.BytesIO(resultado)) as z:
            self.assertEqual(z.read('word/media/logo.png'), b'logo original')
        with self.assertRaises(ValueError):
            documentos.rellenar_docx(original, {'titulo': 'Incompleto'})
        with self.assertRaises(ValueError):
            documentos.rellenar_docx(documentos.crear_docx('Sin campos'), {})

    def test_revision_no_promete_semantica(self):
        r = documentos.revisar('INTRODUCCION\n[PENDIENTE: medición]', ['Introducción', 'Conclusiones'])
        self.assertEqual(r['requisitos_no_encontrados'], ['Conclusiones'])
        self.assertTrue(r['marcadores_pendientes'])

    def test_html_escapa_y_formatos(self):
        html = documentos.crear('# Título\n<script>alert(1)</script>', '.html').decode()
        self.assertIn('<h1>Título</h1>', html)
        self.assertNotIn('<script>', html)
        with self.assertRaises(ValueError):
            documentos.crear('texto', '.pdf')
        with self.assertRaises(ValueError):
            documentos.leer_docx(b'no es zip')

    def test_herramientas_y_seguridad(self):
        self.assertTrue(kori.necesita_confirmacion('crear_documento', {}))
        with tempfile.TemporaryDirectory() as carpeta:
            destino = Path(carpeta) / 'informe.docx'
            args = {'ruta': str(destino), 'contenido': '# Informe\nIntroducción\nConclusiones'}
            preview = kori.detalle_confirmacion('crear_documento', args)
            self.assertFalse(destino.exists())
            self.assertIn('Informe', preview['vista_previa'])
            ok, resultado = kori.ejecutar_herramienta('crear_documento', args)
            self.assertTrue(ok, resultado)
            self.assertTrue(destino.exists())
            ok, texto = kori.ejecutar_herramienta('leer_documento', {'ruta': str(destino)})
            self.assertTrue(ok, texto)
            self.assertIn('Conclusiones', texto)
        ok, _ = kori.ejecutar_herramienta('crear_documento', {'ruta': str(kori.BASE / 'intruso.docx'), 'contenido': 'no'})
        self.assertFalse(ok)
        nombres = {e['function']['name'] for e in kori._esquemas_ollama([])}
        self.assertTrue({'leer_documento', 'crear_documento', 'revisar_documento'} <= nombres)


if __name__ == '__main__':
    unittest.main()
