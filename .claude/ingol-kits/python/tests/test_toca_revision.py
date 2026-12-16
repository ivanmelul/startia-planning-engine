"""D1-AC04: el aviso de revisión salta con diez cambios o una zona sensible, y no con nueve inocuos."""

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

import toca_revision


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True,
                          text=True).stdout.strip()


class TocaRevision(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        git(self.repo, "init", "-q")
        git(self.repo, "config", "user.email", "kit@ejemplo.invalid")
        git(self.repo, "config", "user.name", "kit")
        git(self.repo, "config", "commit.gpgsign", "false")
        self.cambio("LEEME.md", "inicio")
        self.base = git(self.repo, "rev-parse", "HEAD")

    def tearDown(self):
        self._tmp.cleanup()

    def cambio(self, ruta, texto):
        destino = self.repo / ruta
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(texto, encoding="utf-8")
        git(self.repo, "add", ruta)
        git(self.repo, "commit", "-q", "-m", f"cambio en {ruta}")

    def evaluar(self, desde=None):
        return toca_revision.evaluar(self.repo, desde or self.base, 10,
                                     toca_revision.ZONAS_POR_DEFECTO)

    def test_nueve_cambios_inocuos_no_tocan(self):
        for i in range(9):
            self.cambio(f"docs/nota-{i}.md", str(i))
        r = self.evaluar()
        self.assertFalse(r["toca"], r["motivo"])
        self.assertEqual(r["cambios"], 9)

    def test_diez_cambios_tocan(self):
        for i in range(10):
            self.cambio(f"docs/nota-{i}.md", str(i))
        r = self.evaluar()
        self.assertTrue(r["toca"])
        self.assertIn("10 cambios", r["motivo"])

    def test_un_cambio_en_una_zona_sensible_toca(self):
        self.cambio("app/almacen/store.ext", "x")
        r = self.evaluar()
        self.assertTrue(r["toca"])
        self.assertEqual(r["sensibles"], ["app/almacen/store.ext"])

    def test_sin_revision_previa_toca(self):
        r = toca_revision.evaluar(self.repo, None, 10, toca_revision.ZONAS_POR_DEFECTO)
        self.assertTrue(r["toca"])

    def test_la_ultima_revision_sale_del_registro(self):
        for i in range(5):
            self.cambio(f"docs/nota-{i}.md", str(i))
        medio = git(self.repo, "rev-parse", "HEAD")
        for i in range(5, 14):
            self.cambio(f"docs/nota-{i}.md", str(i))
        registro = self.repo / "registro.json"
        registro.write_text(json.dumps({"proyecto": "p", "hallazgos": [], "corridas": [
            {"id": "a1", "tipo": "arquitectura", "fecha": "2026-10-01", "commit": self.base},
            {"id": "p1", "tipo": "probador", "fecha": "2026-10-02", "commit": self.base},
            {"id": "a2", "tipo": "arquitectura", "fecha": "2026-10-03", "commit": medio}]}),
            encoding="utf-8")
        self.assertEqual(toca_revision.ultima_revision(registro), medio)
        self.assertFalse(self.evaluar(medio)["toca"])
        self.assertTrue(self.evaluar(self.base)["toca"])

    def test_el_proyecto_ajusta_sus_zonas(self):
        (self.repo / "docs" / "hallazgos").mkdir(parents=True)
        (self.repo / "docs" / "hallazgos" / "zonas-sensibles.txt").write_text("# propias\n*facturas*\n",
                                                                   encoding="utf-8")
        zonas = toca_revision.leer_zonas(self.repo, None)
        self.assertEqual(zonas, ["*facturas*"])
        self.cambio("app/store.ext", "x")
        r = toca_revision.evaluar(self.repo, self.base, 10, zonas)
        self.assertFalse(r["toca"], "con zonas propias, store ya no es sensible")


if __name__ == "__main__":
    unittest.main()
