import json
import tempfile
import unittest
from pathlib import Path

from bombando import marcas


class TestMarcas(unittest.TestCase):
    def test_feito_grava_e_tirar_remove(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            marcas.alterar('abc', 'feito', raiz, projeto='kit-x', url='https://exemplo.org/kit-x/')
            fonte = json.loads((raiz / 'dados' / 'marcas.json').read_text())
            self.assertEqual(fonte['abc']['estado'], 'feito')
            self.assertEqual(fonte['abc']['projeto'], 'kit-x')
            marcas.alterar('abc', 'tirar', raiz)
            self.assertEqual(marcas.ler(raiz), {})

    def test_estado_invalido_recusa(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                marcas.alterar('abc', 'qualquer', Path(d))

    def test_ler_ignora_lixo(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            (raiz / 'dados').mkdir()
            (raiz / 'dados' / 'marcas.json').write_text('{"a": {"estado": "x"}, "b": {"estado": "oculto"}, "c": 3}')
            self.assertEqual(list(marcas.ler(raiz)), ['b'])


if __name__ == '__main__':
    unittest.main()
