"""D1-AC01, primera mitad: el cortador de fallas distingue el almacén roto del correcto."""

import unittest
from pathlib import Path

from ingol_kits import fallas

from juguetes import AlmacenCorrecto, AlmacenIngenuo


def caso(clase):
    def preparar(carpeta: Path) -> None:
        clase(carpeta).guardar({"nombre": "existente"})

    def operacion(carpeta: Path) -> None:
        clase(carpeta).guardar({"nombre": "nuevo"})

    def verificar(carpeta: Path) -> None:
        registros = clase(carpeta).listar()
        assert {"nombre": "existente"} in registros, "se perdió el registro que ya estaba"

    return preparar, operacion, verificar


class CortadorDeFallas(unittest.TestCase):
    def test_cuenta_las_fronteras_de_una_escritura_atomica(self):
        preparar, operacion, _ = caso(AlmacenCorrecto)
        tipos = [f.tipo for f in fallas.contar_fronteras(preparar, operacion)]
        # la reserva prueba primero el 1, que ya está tomado: también es una frontera
        self.assertEqual(tipos, ["abrir_bajo_escritura", "abrir_bajo_escritura",
                                 "abrir_escritura", "cerrar", "reemplazar"])

    def test_el_almacen_que_escribe_directo_queda_roto(self):
        resultados = fallas.cortar_en_cada_frontera(*caso(AlmacenIngenuo))
        malos = fallas.problemas(resultados)
        self.assertTrue(malos, "el cortador no encontró el registro escrito a medias")
        self.assertTrue(all(r.frontera.tipo == "cerrar" for r in malos))
        self.assertIn("JSONDecodeError", malos[0].problema)
        with self.assertRaises(AssertionError) as error:
            fallas.afirmar_sin_problemas(resultados)
        self.assertIn("cerrar", str(error.exception))

    def test_el_almacen_atomico_aguanta_todos_los_cortes(self):
        resultados = fallas.cortar_en_cada_frontera(*caso(AlmacenCorrecto))
        self.assertEqual(len(resultados), 5 * len(fallas.MODOS))
        self.assertTrue(all(r.alcanzada for r in resultados))
        fallas.afirmar_sin_problemas(resultados)

    def test_el_corte_saltea_los_except_exception(self):
        def preparar(carpeta):
            pass

        def operacion(carpeta):
            destino = carpeta / "dato.txt"
            try:
                destino.write_text("hola", encoding="utf-8")
            except Exception:
                destino.unlink(missing_ok=True)  # el "deshacer" de un error común

        def verificar(carpeta):
            assert not (carpeta / "dato.txt").exists(), "quedó un archivo a medias"

        resultados = fallas.cortar_en_cada_frontera(preparar, operacion, verificar)
        por_modo = {(r.frontera.tipo, r.modo): r.problema for r in resultados}
        self.assertIsNone(por_modo[("cerrar", "error")], "el error común se deshace")
        self.assertIsNotNone(por_modo[("cerrar", "corte")], "un proceso muerto no deshace")

    def test_una_operacion_que_no_escribe_no_se_puede_cortar(self):
        with self.assertRaises(AssertionError):
            fallas.cortar_en_cada_frontera(lambda c: None, lambda c: None, lambda c: None)

    def test_un_modo_desconocido_se_rechaza(self):
        with self.assertRaises(ValueError):
            fallas.cortar_en_cada_frontera(*caso(AlmacenCorrecto), modos=("apagon",))


if __name__ == "__main__":
    unittest.main()
