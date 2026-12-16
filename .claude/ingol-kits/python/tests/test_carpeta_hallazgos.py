"""S3.5 AC5 and AC6: toca_revision and validar_hallazgos accept a folder of findings files.

Written by another agent from docs/roadmap/S3_SHARED_FILES_DESIGN.md alone, before the code
existed, and seen failing first against main 40b9ab9. A folder holds one register per work item
(.yaml, .yml or .json, any case); other entries (zonas-sensibles.txt, a subfolder) are not read.
"""

import contextlib
import importlib.util
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

import toca_revision
import validar_hallazgos


def registro(prefijo, corridas, hallazgos=None):
    """A valid register whose run and finding ids start with the work item id."""
    if hallazgos is None:
        hallazgos = [{"id": f"{prefijo}-H1", "severidad": "P2", "título": "t", "evidencia": "e",
                      "ejecutado_o_leido": "ejecutado", "estado": "abierto", "capacidad": "otra",
                      "corrida": corridas[0]["id"], "fecha": corridas[0]["fecha"]}]
    return {"proyecto": "p", "corridas": corridas, "hallazgos": hallazgos}


def corrida(id_, tipo, fecha, commit):
    return {"id": id_, "tipo": tipo, "fecha": fecha, "commit": commit}


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True,
                          text=True).stdout.strip()


class Carpeta(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.raiz = Path(self._tmp.name)
        self.carpeta = self.raiz / "hallazgos"
        self.carpeta.mkdir()

    def tearDown(self):
        self._tmp.cleanup()

    def escribir(self, nombre, datos):
        ruta = self.carpeta / nombre
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(datos if isinstance(datos, str) else json.dumps(datos, ensure_ascii=False),
                        encoding="utf-8")
        return ruta

    def validar(self, *args):
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida):
            codigo = validar_hallazgos.main([str(a) for a in args])
        return codigo, salida.getvalue()


class S35AC5TocaRevision(Carpeta):
    """AC5: the last architecture run across the folder's files, by date."""

    def test_S35AC5_la_ultima_por_fecha_y_no_por_nombre(self):
        # Catches: the last file in name order taken, or the last run of the last file.
        self.escribir("WI-A.json", registro("WI-A", [
            corrida("WI-A-R1", "arquitectura", "2026-10-01", "aaa1"),
            corrida("WI-A-R2", "arquitectura", "2026-10-09", "aaa2"),
            corrida("WI-A-R3", "probador", "2026-10-20", "aaa3")]))
        self.escribir("WI-B.json", registro("WI-B", [
            corrida("WI-B-R1", "arquitectura", "2026-10-05", "bbb1")]))
        self.escribir("zonas-sensibles.txt", "*store*\n*auth*\n")
        self.escribir("viejo/WI-Z.json", registro("WI-Z", [
            corrida("WI-Z-R1", "arquitectura", "2026-12-31", "zzz1")]))
        self.assertEqual(toca_revision.ultima_revision(self.carpeta), "aaa2")

    def test_S35AC5_empate_de_fecha_gana_el_archivo_posterior_y_luego_el_ultimo_de_la_lista(self):
        # Catches: a tie broken by the first file read, or by the first run of the list.
        self.escribir("WI-A.json", registro("WI-A", [
            corrida("WI-A-R1", "arquitectura", "2026-10-07", "aaa1")]))
        self.escribir("WI-B.json", registro("WI-B", [
            corrida("WI-B-R1", "arquitectura", "2026-10-07", "bbb1"),
            corrida("WI-B-R2", "arquitectura", "2026-10-07", "bbb2"),
            corrida("WI-B-R3", "arquitectura", "2026-10-02", "bbb3")]))
        self.assertEqual(toca_revision.ultima_revision(self.carpeta), "bbb2")

    @unittest.skipUnless(importlib.util.find_spec("yaml"), "PyYAML is not installed")
    def test_S35AC5_lee_yaml_yml_y_json_en_cualquier_caso(self):
        # Catches: only .json read, or the extension compared with its case.
        self.escribir("registro.yaml", "proyecto: p\ncorridas:\n"
                      "  - {id: R1, tipo: arquitectura, fecha: '2026-10-01', commit: reg1}\nhallazgos: []\n")
        self.escribir("WI-A.YML", "proyecto: p\ncorridas:\n"
                      "  - {id: WI-A-R1, tipo: arquitectura, fecha: '2026-10-08', commit: yml1}\nhallazgos: []\n")
        self.escribir("WI-B.Json", registro("WI-B", [corrida("WI-B-R1", "arquitectura", "2026-10-04", "jsn1")]))
        self.assertEqual(toca_revision.ultima_revision(self.carpeta), "yml1")

    def test_S35AC5_un_informe_en_la_carpeta_para_el_script_nombrandolo(self):
        # Catches: a report (a list, not a register) skipped silently or crashing without its name.
        self.escribir("WI-A.json", registro("WI-A", [corrida("WI-A-R1", "arquitectura", "2026-10-01", "aaa1")]))
        self.escribir("WI-B.json", [{"id": "H1", "severidad": "P1", "título": "t", "evidencia": "e",
                                     "ejecutado_o_leido": "leído"}])
        with self.assertRaises(SystemExit) as salida:
            toca_revision.ultima_revision(self.carpeta)
        self.assertIn("WI-B.json", str(salida.exception.code))

    def test_S35AC5_la_linea_de_comandos_con_registro_carpeta(self):
        # Catches: --registro still opening its argument as one file.
        repo = self.raiz / "repo"
        repo.mkdir()
        git(repo, "init", "-q")
        git(repo, "config", "user.email", "kit@ejemplo.invalid")
        git(repo, "config", "user.name", "kit")
        git(repo, "config", "commit.gpgsign", "false")
        commits = []
        for i in range(3):
            (repo / f"nota-{i}.md").write_text(str(i), encoding="utf-8")
            git(repo, "add", f"nota-{i}.md")
            git(repo, "commit", "-q", "-m", f"nota {i}")
            commits.append(git(repo, "rev-parse", "HEAD"))
        self.escribir("WI-A.json", registro("WI-A", [corrida("WI-A-R1", "arquitectura", "2026-10-09", commits[1])]))
        self.escribir("WI-B.json", registro("WI-B", [corrida("WI-B-R1", "arquitectura", "2026-10-01", commits[0])]))
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida):
            codigo = toca_revision.main(["--repo", str(repo), "--registro", str(self.carpeta), "--json"])
        self.assertEqual(codigo, 0)
        r = json.loads(salida.getvalue())
        self.assertEqual(r["desde"], commits[1])
        self.assertEqual(r["cambios"], 1)


class S35AC6Validar(Carpeta):
    """AC6: a folder passes when each file is valid and no id repeats; empty or repeated fails."""

    def dos_validos(self):
        self.escribir("WI-A.json", registro("WI-A", [corrida("WI-A-R1", "arquitectura", "2026-10-01", "a")]))
        self.escribir("WI-B.json", registro("WI-B", [corrida("WI-B-R1", "probador", "2026-10-02", "b")]))

    def test_S35AC6_una_carpeta_valida_pasa(self):
        # Catches: the folder opened as a file; a .txt or a subfolder validated as a register.
        self.dos_validos()
        self.escribir("zonas-sensibles.txt", "*store*\n")
        self.escribir("viejo/roto.json", "{no es json")
        codigo, salida = self.validar(self.carpeta)
        self.assertEqual(codigo, 0, salida)

    def test_S35AC6_un_hallazgo_repetido_entre_archivos_falla_nombrando_ambos(self):
        # Catches: each file validated alone and the cross-file repeat missed.
        self.dos_validos()
        self.assertEqual(self.validar(self.carpeta)[0], 0)
        datos = registro("WI-C", [corrida("WI-C-R1", "revisor", "2026-10-03", "c")])
        datos["hallazgos"][0]["id"] = "WI-A-H1"
        self.escribir("WI-C.json", datos)
        codigo, salida = self.validar(self.carpeta)
        self.assertEqual(codigo, 1, salida)
        self.assertIn("WI-A.json", salida)
        self.assertIn("WI-C.json", salida)
        self.assertIn("WI-A-H1", salida)

    def test_S35AC6_una_corrida_repetida_entre_archivos_falla_nombrando_ambos(self):
        # Catches: only finding ids compared across files, not run ids.
        self.dos_validos()
        self.assertEqual(self.validar(self.carpeta)[0], 0)
        self.escribir("WI-C.json", registro("WI-C", [corrida("WI-B-R1", "revisor", "2026-10-03", "c")]))
        codigo, salida = self.validar(self.carpeta)
        self.assertEqual(codigo, 1, salida)
        self.assertIn("WI-B.json", salida)
        self.assertIn("WI-C.json", salida)
        self.assertIn("WI-B-R1", salida)

    def test_S35AC6_una_carpeta_vacia_falla(self):
        # Catches: an empty folder (or one holding only a .txt) reported as valid.
        self.escribir("WI-A.json", registro("WI-A", [corrida("WI-A-R1", "arquitectura", "2026-10-01", "a")]))
        self.assertEqual(self.validar(self.carpeta)[0], 0)
        (self.carpeta / "WI-A.json").unlink()
        self.escribir("zonas-sensibles.txt", "*store*\n")
        self.assertEqual(self.validar(self.carpeta)[0], 1)
        (self.carpeta / "zonas-sensibles.txt").unlink()
        self.assertEqual(self.validar(self.carpeta)[0], 1)

    def test_S35AC6_un_archivo_invalido_falla_nombrandolo(self):
        # Catches: a bad file inside the folder skipped.
        self.dos_validos()
        self.assertEqual(self.validar(self.carpeta)[0], 0)
        datos = registro("WI-C", [corrida("WI-C-R1", "revisor", "2026-10-03", "c")])
        datos["hallazgos"][0]["severidad"] = "P7"
        self.escribir("WI-C.json", datos)
        codigo, salida = self.validar(self.carpeta)
        self.assertEqual(codigo, 1, salida)
        self.assertIn("WI-C.json", salida)


class RevisionS35(unittest.TestCase):
    """Agregadas después de la revisión de S3.5 (revisor-criterio, P3)."""

    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self.carpeta = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def correr(self):
        import contextlib
        import io
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida):
            codigo = validar_hallazgos.main([str(self.carpeta)])
        return codigo, salida.getvalue()

    def test_una_carpeta_llamada_yaml_adentro_falla(self):
        (self.carpeta / "x.yaml").mkdir()
        codigo, salida = self.correr()
        self.assertEqual(codigo, 1)
        self.assertIn("x.yaml", salida)

    def test_un_nombre_que_es_solo_la_extension_no_cuenta(self):
        (self.carpeta / ".yaml").write_text("no: [es un registro", encoding="utf-8")
        self.assertEqual(validar_hallazgos.archivos_de_carpeta(self.carpeta), [])
        self.assertTrue(validar_hallazgos.es_registro("a.YML"))
        self.assertFalse(validar_hallazgos.es_registro(".json"))

    def test_los_registros_juntos_pasan_el_tope_del_tablero(self):
        relleno = "#" + "x" * 1023 + "\n"
        for nombre in ("A.yaml", "B.yaml"):
            (self.carpeta / nombre).write_text(relleno * (4608), encoding="utf-8")  # 4.5 MiB cada uno
        codigo, salida = self.correr()
        self.assertEqual(codigo, 1)
        self.assertIn("8 MiB", salida)


if __name__ == "__main__":
    unittest.main()
