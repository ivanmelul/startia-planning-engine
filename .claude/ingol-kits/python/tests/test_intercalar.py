"""D1-AC01, segunda mitad: el planificador encuentra el identificador sin reservar."""

import threading
import unittest
from pathlib import Path

from ingol_kits import intercalar

from juguetes import AlmacenCorrecto, AlmacenIngenuo


def caso(clase):
    def preparar(carpeta: Path) -> None:
        pass

    def guardar_a(carpeta: Path) -> int:
        return clase(carpeta).guardar({"cliente": "A"})

    def guardar_b(carpeta: Path) -> int:
        return clase(carpeta).guardar({"cliente": "B"})

    def verificar(carpeta: Path, a, b) -> None:
        assert a.error is None and b.error is None, f"falló un guardado: {a.error or b.error}"
        assert a.valor != b.valor, f"los dos guardados recibieron el identificador {a.valor}"
        clientes = sorted(r["cliente"] for r in clase(carpeta).listar())
        assert clientes == ["A", "B"], f"quedaron {clientes}: se perdió un guardado"

    return preparar, guardar_a, guardar_b, verificar


class Intercalaciones(unittest.TestCase):
    def test_el_identificador_sin_reservar_se_pisa(self):
        resultados = intercalar.explorar(*caso(AlmacenIngenuo))
        malos = [r for r in resultados if r.problema]
        self.assertTrue(malos, "el planificador no encontró el guardado perdido")
        self.assertTrue(any("mismo" in r.problema or "identificador" in r.problema for r in malos))
        # el orden serial nunca falla: el defecto sólo aparece intercalando
        serial = [r for r in resultados if r.orden[0][1] == 0]
        self.assertTrue(serial and all(r.problema is None for r in serial))

    def test_la_reserva_exclusiva_aguanta_todos_los_ordenes(self):
        resultados = intercalar.explorar(*caso(AlmacenCorrecto))
        self.assertGreater(len(resultados), 4)
        intercalar.afirmar_sin_problemas(resultados)

    def test_los_ordenes_cubren_uno_y_dos_cambios_desde_cada_lado(self):
        planes = intercalar.ordenes(2, 3)
        self.assertIn([("a", 1), ("b", None), ("a", None)], planes)
        self.assertIn([("b", 2), ("a", None), ("b", None)], planes)
        self.assertIn([("a", 1), ("b", 2), ("a", None), ("b", None)], planes)
        self.assertEqual(len(planes), 2 + 3 + 1 * 2 + 2 * 1)

    def test_un_lock_real_no_cuelga_ni_es_un_problema(self):
        candado = threading.Lock()

        def guardar(nombre):
            def op(carpeta: Path):
                with candado:
                    return AlmacenIngenuo(carpeta).guardar({"cliente": nombre})
            return op

        _, _, _, verificar = caso(AlmacenIngenuo)
        resultados = intercalar.explorar(lambda c: None, guardar("A"), guardar("B"),
                                         verificar, espera=0.1)
        intercalar.afirmar_sin_problemas(resultados)
        self.assertTrue(any(r.bloqueos for r in resultados), "se esperaba ver el lock")


if __name__ == "__main__":
    unittest.main()
