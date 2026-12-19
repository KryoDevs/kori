"""La clasificación es solo informativa: ninguna prueba implica seguridad."""
import unittest

import kori
import riesgos_comandos


class RiesgosComandosTests(unittest.TestCase):
    def test_avisos_compatibles(self):
        for comando, esperado in [('rm archivo', 'puede borrar archivos'),
                                  ('git push origin rama', 'publica cambios en internet'),
                                  ('shutdown /s', 'apaga o reinicia el PC')]:
            with self.subTest(comando=comando):
                self.assertIn(esperado, riesgos_comandos.riesgos_de(comando))
                self.assertEqual(kori.riesgos_de(comando), riesgos_comandos.riesgos_de(comando))

    def test_ausencia_de_aviso_no_implica_ausencia_de_riesgo(self):
        self.assertEqual(riesgos_comandos.riesgos_de('python script.py'), [])
        self.assertEqual(riesgos_comandos.riesgos_de(''), [])
        self.assertEqual(riesgos_comandos.riesgos_de(None), [])


if __name__ == '__main__':
    unittest.main()
