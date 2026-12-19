"""El arranque automático solo se permite para hosts locales exactos."""
import unittest
from unittest.mock import patch
import kori


class ArranqueOllamaTests(unittest.TestCase):
    def test_host_remoto_con_localhost_en_url_no_arranca_proceso(self):
        for url in ('http://localhost.ejemplo.test:11434', 'http://ejemplo.test/localhost',
                    'http://localhost@ejemplo.test:11434', 'http://[malformado'):
            with self.subTest(url=url), patch.object(kori, 'estado_local', return_value={'ok': False}), \
                    patch.object(kori, 'config', return_value={'local': {'url': url}}), \
                    patch.object(kori, 'ruta_ollama', return_value='ollama'), \
                    patch.object(kori.subprocess, 'Popen') as proceso:
                self.assertFalse(kori.despertar_ollama())
                proceso.assert_not_called()
