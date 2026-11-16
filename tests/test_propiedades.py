"""Pruebas generativas opcionales; instaladas en CI con requirements-dev.txt."""
import unittest

import documentos

try:
    from hypothesis import given, settings, strategies as st
except ImportError:
    given = None


if given is not None:
    class TestPropiedades(unittest.TestCase):
        @settings(max_examples=40, deadline=None)
        @given(st.text(alphabet=st.characters(blacklist_categories=('Cs', 'Cc'), blacklist_characters='\ufffe\uffff'), min_size=1, max_size=120).filter(lambda x: bool(x.strip())))
        def test_campo_se_conserva(self, texto):
            original = documentos.crear_docx('{{campo}}')
            nuevo = documentos.rellenar_docx(original, {'campo': texto})
            self.assertEqual(documentos.leer_docx(nuevo), texto)

        @settings(max_examples=30, deadline=None)
        @given(st.sampled_from(['utf-8', 'utf-16-le', 'utf-16-be']), st.text(alphabet='abc', max_size=30))
        def test_dtd_siempre_prohibida(self, encoding, contenido):
            xml = f'<!DOCTYPE a [<!ENTITY e "{contenido}">]><a>&e;</a>'.encode(encoding)
            with self.assertRaises(ValueError):
                documentos.xml_seguro(xml)
else:
    @unittest.skip('Instala requirements-dev.txt para pruebas generativas.')
    class TestPropiedades(unittest.TestCase):
        def test_hypothesis_opcional(self):
            pass
