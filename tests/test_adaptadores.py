import io
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import documentos
import taller
import adaptadores_ia


class TestAdaptadores(unittest.TestCase):
    def test_validar_url_compatible_y_modo_sin_internet(self):
        self.assertEqual(adaptadores_ia.normalizar_base_url('http://localhost:1234/v1/'),
                         'http://localhost:1234/v1')
        self.assertEqual(adaptadores_ia.normalizar_base_url('http://127.0.0.2:1234/v1', sin_internet=True),
                         'http://127.0.0.2:1234/v1')
        self.assertEqual(adaptadores_ia.normalizar_base_url('https://api.example.com/v1'),
                         'https://api.example.com/v1')
        for url in ('http://api.example.com/v1', 'https://usuario:clave@example.com/v1',
                    'https://example.com:puerto/v1', 'https://example.com/a/%2e%2e/b',
                    'file:///etc/passwd'):
            with self.subTest(url=url), self.assertRaises(adaptadores_ia.ErrorProveedor):
                adaptadores_ia.normalizar_base_url(url)
        with self.assertRaisesRegex(adaptadores_ia.ErrorProveedor, 'localhost'):
            adaptadores_ia.normalizar_base_url('https://api.example.com/v1', sin_internet=True)

    def test_chat_compatible_stream_y_herramientas(self):
        eventos = [
            {"choices": [{"delta": {"content": "Hola "}}]},
            {"choices": [{"delta": {"tool_calls": [{"index": 0, "id": "call-1",
                "function": {"name": "leer_", "arguments": "{\"ruta\":"}}]}}]},
            {"choices": [{"delta": {"tool_calls": [{"index": 0,
                "function": {"name": "archivo", "arguments": "\"nota.md\"}"}}]}}]},
            {"choices": [{"delta": {"content": "mundo."}}]},
        ]
        respuesta = b"".join(b"data: " + json.dumps(e).encode() + b"\n\n" for e in eventos) + b"data: [DONE]\n\n"
        peticion = {}

        def abrir(req, timeout):
            peticion.update(url=req.full_url, cuerpo=json.loads(req.data), timeout=timeout,
                            autorizacion=req.get_header('Authorization'))
            return io.BytesIO(respuesta)

        tokens = []
        texto, llamadas, uso = adaptadores_ia.chat_completions(
            base_url='http://localhost:1234/v1', clave='prueba', modelo='modelo', mensajes=[],
            herramientas=[{"type": "function"}], emitir=lambda e: tokens.append(e['v']),
            cancelado=lambda: False, abrir=abrir)
        self.assertEqual(texto, 'Hola mundo.')
        self.assertEqual(tokens, ['Hola ', 'mundo.'])
        self.assertEqual(llamadas, [{"id": "call-1", "name": "leer_archivo", "args": {"ruta": "nota.md"}}])
        self.assertEqual(uso, {})
        self.assertEqual(peticion['url'], 'http://localhost:1234/v1/chat/completions')
        self.assertEqual(peticion['cuerpo']['stream'], True)
        self.assertEqual(peticion['autorizacion'], 'Bearer prueba')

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
