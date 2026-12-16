"""D1-AC03: el corpus rechaza todas las respuestas malas y acepta todas las buenas."""

import unittest
from pathlib import Path

from ingol_kits import resultado

from juguetes import TITULOS, validador_completo, validador_de_forma

CORPUS = Path(__file__).parent / "corpus_juguete"


class Corpus(unittest.TestCase):
    def setUp(self):
        self.casos = resultado.leer_corpus(CORPUS)

    def test_el_corpus_tiene_malas_de_cada_clase_y_buenas(self):
        ids = {c["id"] for c in self.casos}
        for clase in ("seccion-vacia", "anio-cambiado", "cifra-inventada", "final-perdido"):
            self.assertIn(clase, ids)
        self.assertGreaterEqual(sum(c["esperado"] == "aceptar" for c in self.casos), 2)

    def test_el_validador_de_forma_deja_pasar_las_malas(self):
        veredictos = resultado.correr_corpus(validador_de_forma, self.casos)
        aceptadas_malas = {v.caso for v in veredictos if v.esperado == "rechazar" and v.obtenido == "aceptar"}
        self.assertEqual(aceptadas_malas,
                         {"seccion-vacia", "anio-cambiado", "cifra-inventada", "final-perdido"})
        with self.assertRaises(AssertionError):
            resultado.afirmar_corpus(veredictos)

    def test_el_validador_completo_acierta_en_todos(self):
        resultado.afirmar_corpus(resultado.correr_corpus(validador_completo, self.casos))


class Controles(unittest.TestCase):
    def test_decir_que_no_hubo_es_contenido(self):
        texto = "Resumen\nSe revisó el año.\nDecisiones\nNo hubo decisiones.\nPendientes\n- llamar al proveedor\n"
        self.assertEqual(resultado.revisar_secciones(texto, TITULOS), [])

    def test_una_viñeta_sin_texto_no_es_contenido(self):
        texto = "Resumen\nalgo\nDecisiones\n- \n*\nPendientes\nalgo\n"
        self.assertEqual(resultado.revisar_secciones(texto, TITULOS),
                         ['la sección "Decisiones" está vacía y no dice que no hubo nada'])

    def test_las_fechas_conservan_el_año(self):
        f = resultado.fechas("vence el 2 de octubre de 2025 y el 2030-10-02")
        self.assertEqual({(x.dia, x.mes, x.anio) for x in f}, {(2, 10, 2025), (2, 10, 2030)})

    def test_un_año_que_la_fuente_no_trae_es_inventado(self):
        problemas = resultado.revisar_trazabilidad("vence el 02/10/2026", "vence el 2 de octubre")
        self.assertEqual(problemas, ['la fecha "02/10/2026" trae un año que la fuente no dice'])

    def test_las_cifras_se_comparan_normalizadas(self):
        self.assertEqual(resultado.revisar_trazabilidad("ventas por 1.250.000 y 3,5 %",
                                                        "vendimos 1,250,000 con 3.5 % de margen"), [])
        self.assertEqual(resultado.revisar_trazabilidad("ventas por 1.300.000", "vendimos 1.250.000"),
                         ["la cifra 1300000 no está en la fuente"])

    def test_la_cobertura_no_mira_acentos_ni_mayusculas(self):
        self.assertEqual(resultado.revisar_cobertura("Cierre del AÑO", ["cierre del año"]), [])
        self.assertEqual(resultado.revisar_cobertura("nada", ["cierre"]), ['falta "cierre"'])

    def test_un_caso_sin_esperado_se_rechaza(self):
        import json
        import tempfile
        with tempfile.TemporaryDirectory() as carpeta:
            Path(carpeta, "a.json").write_text(json.dumps({"id": "x", "fuente": "", "respuesta": ""}),
                                               encoding="utf-8")
            with self.assertRaises(ValueError):
                resultado.leer_corpus(carpeta)


if __name__ == "__main__":
    unittest.main()
