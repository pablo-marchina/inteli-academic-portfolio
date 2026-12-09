import unittest
from pathlib import Path
from catalogo import public_path, render, MARKER

class CatalogTest(unittest.TestCase):
    def test_normalization(self):
        a = Path('acervo/2026-1a-in01-17a1091c0e/unidade-01/exercicio-1234567890/arquivos/original.zip')
        b = Path('acervo/01-jogos-digitais/unidade-01/exercicio-1234567890/arquivos/outro.zip')
        h = 'a'*64
        expected = Path('portfolio/01-jogos-digitais/unidade-01/exercicio-1234567890/arquivo-compactado-aaaaaaaaaaaaaaaa.zip')
        self.assertEqual(public_path(a,h), expected)
        self.assertEqual(public_path(b,h), expected)
    def test_catalog_and_record(self):
        p = 'portfolio/01-jogos-digitais/unidade-01/desafio-01-vetores-1234567890/registro-'+MARKER[:16]+'.txt'
        docs = render({p:MARKER})
        self.assertEqual(len(docs),4)
        self.assertIn('1 registros apenas de realização em sala',docs['portfolio/README.md'])
        self.assertIn('Registro de realização em sala',docs[str(Path(p).parent/'README.md')])
        self.assertIn('Desafio 01: vetores',docs['portfolio/01-jogos-digitais/README.md'])
    def test_invalid_manifest(self):
        with self.assertRaises(ValueError):render({'portfolio/../private.txt':'a'*64})

if __name__ == '__main__':unittest.main()
