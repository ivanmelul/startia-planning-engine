"""Segunda vuelta de D1-AC06: estado compartido, valores chicos y fidelidad literal."""

import unittest

from ingol_kits import intercalar, resultado, variantes

from juguetes import (armar_pedido_compartido, armar_pedido_nuevo, escribir_parrafo_fiel,
                      escribir_parrafo_normalizado, leer_hora_entera, leer_hora_por_prefijo,
                      nombre_aleatorio, nombre_por_hora)


class EstadoCompartido(unittest.TestCase):
    def test_la_lista_por_defecto_reutilizada_se_detecta(self):
        with self.assertRaises(AssertionError) as error:
            intercalar.afirmar_sin_fuga(armar_pedido_compartido, "reunion-A", "reunion-B")
        self.assertIn("comparten un objeto", str(error.exception))

    def test_un_objeto_nuevo_por_llamada_pasa(self):
        intercalar.afirmar_sin_fuga(armar_pedido_nuevo, "reunion-A", "reunion-B", marca_de_a="reunion-A")

    def test_el_nombre_por_hora_se_repite_con_el_reloj_fijo(self):
        with self.assertRaises(AssertionError):
            intercalar.afirmar_nombres_distintos(nombre_por_hora)
        intercalar.afirmar_nombres_distintos(nombre_aleatorio)


class ValoresChicos(unittest.TestCase):
    def test_la_validacion_por_prefijo_acepta_basura(self):
        with self.assertRaises(AssertionError) as error:
            variantes.afirmar_rechazados(leer_hora_por_prefijo, variantes.con_basura("12:30"),
                                         errores_aceptados=(ValueError,))
        self.assertIn("basura al final", str(error.exception))

    def test_la_validacion_entera_rechaza_todo(self):
        self.assertEqual(leer_hora_entera("12:30"), (12, 30))
        variantes.afirmar_rechazados(leer_hora_entera, variantes.con_basura("12:30"),
                                     errores_aceptados=(ValueError,))


class FidelidadLiteral(unittest.TestCase):
    def test_colapsar_espacios_se_detecta_y_se_dice(self):
        problemas = resultado.revisar_literal(escribir_parrafo_normalizado(resultado.TEXTO_DIFICIL),
                                              [resultado.TEXTO_DIFICIL])
        self.assertEqual(len(problemas), 1)
        self.assertIn("otros espacios", problemas[0])

    def test_la_escritura_fiel_pasa(self):
        self.assertEqual(resultado.revisar_literal(escribir_parrafo_fiel(resultado.TEXTO_DIFICIL),
                                                   [resultado.TEXTO_DIFICIL]), [])


if __name__ == "__main__":
    unittest.main()
