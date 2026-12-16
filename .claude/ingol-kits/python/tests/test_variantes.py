"""D1-AC02: las formas equivalentes y las entradas hostiles distinguen lo roto de lo correcto."""

import tempfile
import unittest
import zipfile
from pathlib import Path

from ingol_kits import variantes

from juguetes import (EntradaInvalida, filtro_de_bytes, filtro_interpretado, leer_turnos_correcto,
                      leer_turnos_ingenuo)

TEXTO = "00:00:01 Ana: abrimos la revisión\n00:01:00 Luis: cerramos el año\n"


class FormasEquivalentes(unittest.TestCase):
    def test_el_lector_que_ignora_el_bom_da_otro_resultado(self):
        with self.assertRaises(AssertionError) as error:
            variantes.afirmar_equivalentes(leer_turnos_ingenuo, variantes.de_texto(TEXTO))
        mensaje = str(error.exception)
        self.assertIn("utf-8 con BOM", mensaje)
        self.assertIn("utf-16 LE con BOM", mensaje)

    def test_las_formas_son_las_del_catalogo(self):
        self.assertEqual(set(variantes.de_texto(TEXTO)), {
            "utf-8", "utf-8 con BOM", "utf-16 LE con BOM", "utf-16 BE con BOM",
            "saltos de Windows (CRLF)", "saltos de Mac viejo (CR)", "utf-8 con BOM y CRLF",
            "acentos descompuestos (NFD)", "sin salto de línea final", "cp1252 (Windows occidental)"})

    def test_el_lector_correcto_da_lo_mismo_con_todas_las_formas(self):
        formas = variantes.de_texto(TEXTO)
        self.assertGreaterEqual(len(formas), 9)
        variantes.afirmar_equivalentes(leer_turnos_correcto, formas)

    def test_como_archivo_pasa_una_ruta(self):
        variantes.afirmar_equivalentes(lambda ruta: leer_turnos_correcto(ruta.read_bytes()),
                                       variantes.de_texto(TEXTO), como_archivo=True)

    def test_el_filtro_de_bytes_se_evade_con_una_entidad(self):
        formas = {nombre: f'<cfg><paso accion="{palabra}"/></cfg>'.encode("utf-8")
                  for nombre, palabra in variantes.con_entidades("borrar").items()}
        with self.assertRaises(AssertionError):
            variantes.afirmar_equivalentes(filtro_de_bytes, formas)
        variantes.afirmar_equivalentes(filtro_interpretado, formas)
        self.assertTrue(all(not filtro_interpretado(x) for x in formas.values()))

    def test_otro_prefijo_es_el_mismo_documento(self):
        xml = '<w:doc xmlns:w="urn:x"><w:p w:val="1">hola</w:p></w:doc>'
        otro = variantes.con_otro_prefijo(xml, "w", "q")
        self.assertEqual(otro, '<q:doc xmlns:q="urn:x"><q:p q:val="1">hola</q:p></q:doc>')


class EntradasHostiles(unittest.TestCase):
    def test_el_lector_ingenuo_rompe_con_un_error_no_esperado(self):
        with self.assertRaises(AssertionError) as error:
            variantes.afirmar_sin_caidas(leer_turnos_ingenuo, variantes.hostiles_de_texto(),
                                         errores_aceptados=(EntradaInvalida,))
        self.assertIn("UnicodeDecodeError", str(error.exception))

    def test_el_lector_correcto_rechaza_con_un_error_claro(self):
        variantes.afirmar_sin_caidas(leer_turnos_correcto, variantes.hostiles_de_texto(),
                                     errores_aceptados=(EntradaInvalida,))

    def test_una_funcion_que_se_cuelga_se_reporta(self):
        import time
        with self.assertRaises(AssertionError) as error:
            variantes.afirmar_sin_caidas(lambda datos: time.sleep(5), {"lenta": b"x"},
                                         errores_aceptados=(EntradaInvalida,), tiempo_max=0.2)
        self.assertIn("no terminó", str(error.exception))

    def test_el_zip_que_se_infla_es_chico_y_descomprime_grande(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = variantes.zip_que_se_infla(Path(carpeta) / "bomba.zip", tamano=50_000_000)
            self.assertLess(ruta.stat().st_size, 200_000)
            with zipfile.ZipFile(ruta) as z:
                self.assertEqual(z.infolist()[0].file_size, 50_000_000)

    def test_los_nombres_hostiles_incluyen_los_reservados_y_la_subida(self):
        nombres = variantes.nombres_de_archivo_hostiles()
        for esperado in ("../fuera.txt", "CON", "nul.txt", "a:b"):
            self.assertIn(esperado, nombres)

    def test_el_paquete_office_minimo_se_abre(self):
        datos = variantes.docx_minimo("<doc/>")
        with zipfile.ZipFile(__import__("io").BytesIO(datos)) as z:
            self.assertEqual(z.read("word/document.xml"), b"<doc/>")


if __name__ == "__main__":
    unittest.main()
