import io
import unittest
from pathlib import Path
from unittest.mock import patch

import documentos
import taller


class TestAdaptadores(unittest.TestCase):
    def test_integraciones_ausentes_dan_error_util(self):
        with patch('taller.shutil.which', return_value=None):
            with self.assertRaisesRegex(ValueError, 'Tesseract'):
                taller.extraer('imagen.png', b'\x89PNG\r\n\x1a\n')
            with self.assertRaisesRegex(ValueError, 'LibreOffice'):
                taller.pdf_local(documentos.crear_docx('Prueba'))

    def test_ocr_local_con_timeout(self):
        def ejecutar(args, **kwargs):
            self.assertEqual(args[-1], 'spa')
            self.assertEqual(kwargs['timeout'], 45)
            Path(args[2] + '.txt').write_text('Medición: dos vecinos', encoding='utf-8')
        with patch('taller.shutil.which', return_value='tesseract'), patch('taller.subprocess.run', side_effect=ejecutar):
            r = taller.extraer('imagen.png', b'\x89PNG\r\n\x1a\n')
            self.assertEqual(r[0]['pagina'], 1)
            self.assertIn('dos vecinos', r[0]['texto'])

    def test_exportar_pdf_adaptador(self):
        def ejecutar(args, **kwargs):
            self.assertEqual(kwargs['timeout'], 60)
            d = args[args.index('--outdir') + 1]
            Path(d, 'informe.pdf').write_bytes(b'%PDF-1.4\n%%EOF')
        with patch('taller.shutil.which', return_value='soffice'), patch('taller.subprocess.run', side_effect=ejecutar):
            self.assertTrue(taller.pdf_local(documentos.crear_docx('Prueba')).startswith(b'%PDF-'))

    def test_languagetool_solo_local_y_sin_proxies(self):
        class Respuesta:
            def __enter__(self):
                return self
            def __exit__(self, *_):
                pass
            def read(self, _):
                return b'{"matches": []}'
        class Opener:
            def open(self, req, timeout):
                self_url = req.full_url
                if self_url != 'http://127.0.0.1:8081/v2/check':
                    raise AssertionError(self_url)
                return Respuesta()
        with patch('taller.urllib.request.build_opener', return_value=Opener()):
            self.assertEqual(taller.gramatica('Texto')['sugerencias'], [])

    @unittest.skipUnless(taller.capacidades()['word_avanzado'], 'Extra python-docx no instalado.')
    def test_word_avanzado_tablas(self):
        from docx import Document
        datos = documentos.crear_docx_avanzado('# Informe\n- Evidencia\n| A | B |\n|---|---|\n| 1 | 2 |')
        doc = Document(io.BytesIO(datos))
        self.assertEqual(len(doc.tables), 1)
        self.assertEqual(doc.tables[0].cell(1, 1).text, '2')

    @unittest.skipUnless(taller.capacidades()['pdf'], 'Extra pypdf no instalado.')
    def test_pdf_sin_texto_requiere_ocr(self):
        from pypdf import PdfWriter
        writer = PdfWriter()
        writer.add_blank_page(width=200, height=200)
        salida = io.BytesIO()
        writer.write(salida)
        with self.assertRaisesRegex(ValueError, 'sin texto'):
            taller.extraer('escaneado.pdf', salida.getvalue())
