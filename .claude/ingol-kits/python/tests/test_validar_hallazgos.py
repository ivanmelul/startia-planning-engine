"""D1-AC10, lado Python: el validador acepta los válidos y rechaza los inválidos de los ejemplos."""

import importlib.util
import unittest
from pathlib import Path

import validar_hallazgos

EJEMPLOS = Path(__file__).resolve().parents[2] / "testdata" / "hallazgos"


def esperado(nombre):
    """Por el nombre: -valido pasa; -invalido falla (incluido -invalido-solo-validador)."""
    return "-invalido" not in nombre


class Ejemplos(unittest.TestCase):
    def test_cada_ejemplo_da_lo_esperado(self):
        archivos = sorted(EJEMPLOS.glob("*.json"))
        if importlib.util.find_spec("yaml") is not None:
            archivos += sorted(EJEMPLOS.glob("*.yaml"))
        self.assertGreaterEqual(len(archivos), 10)
        for archivo in archivos:
            with self.subTest(archivo=archivo.name):
                problemas = validar_hallazgos.validar(validar_hallazgos.leer(archivo))
                self.assertEqual(not problemas, esperado(archivo.name), problemas)

    def test_los_rechazos_nombran_el_campo(self):
        leer = lambda n: validar_hallazgos.validar(validar_hallazgos.leer(EJEMPLOS / n))  # noqa: E731
        self.assertIn("severidad", " ".join(leer("registro-sin-severidad-invalido.json")))
        self.assertIn("estado", " ".join(leer("registro-sin-estado-invalido.json")))
        self.assertIn("evidencia", " ".join(leer("registro-sin-evidencia-invalido.json")))
        self.assertIn("prob-9", " ".join(leer("registro-corrida-inexistente-invalido-solo-validador.json")))

    def test_la_linea_de_comandos_sale_con_1_si_alguno_es_invalido(self):
        self.assertEqual(validar_hallazgos.main([str(EJEMPLOS / "registro-valido.json")]), 0)
        self.assertEqual(validar_hallazgos.main([str(EJEMPLOS / "registro-valido.json"),
                                                 str(EJEMPLOS / "registro-sin-estado-invalido.json")]), 1)


@unittest.skipIf(importlib.util.find_spec("yaml") is None, "sin PyYAML")
class YamlRoto(unittest.TestCase):
    """S3.5: un YAML roto se informa con el nombre del archivo; no tira el validador."""

    def test_un_yaml_roto_sale_con_1_sin_traza(self):
        import contextlib
        import io
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            carpeta = Path(tmp)
            (carpeta / "A-1.yaml").write_text("proyecto: demo\ncorridas: [\n", encoding="utf-8")
            for argumento in (carpeta / "A-1.yaml", carpeta):
                with self.subTest(argumento=argumento.name):
                    salida = io.StringIO()
                    with contextlib.redirect_stdout(salida):
                        codigo = validar_hallazgos.main([str(argumento)])
                    self.assertEqual(codigo, 1)
                    self.assertIn("A-1.yaml", salida.getvalue())
                    self.assertIn("no es YAML", salida.getvalue())


if __name__ == "__main__":
    unittest.main()
