"""FND-23: the copy for projects of the compliance measurement measures what INGOL's does, and says "x of n"."""

import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

import medir_cumplimiento as mc

HAS_YAML = importlib.util.find_spec("yaml") is not None


def call(minute, name, args):
    return (f"2026-10-20T10:{minute:02d}:00Z", name, args)


def bash(minute, command):
    return call(minute, "Bash", {"command": command})


def read(minute, path):
    return call(minute, "Read", {"file_path": path})


def registry(trace, trigger=None):
    return {"desde": "2026-10-01", "momentos": [{
        "id": "M1", "nombre": "Push", "disparador": trigger or {"tipo": "herramienta", "herramienta": "Bash", "patron": r"git push"},
        "pasos": [{"id": "M1.P1", "texto": "step", "severidad": "normal", "casa": "command", "atrapado": "never", "huella": trace}]}]}


def results(calls, reg):
    return {e["paso"]: e["resultado"] for e in mc.evaluar_sesion("s1", calls, reg, Path("/project"))}


class Traces(unittest.TestCase):
    def test_reading_before_the_trigger_is_followed_and_reading_after_is_not(self):
        reg = registry({"tipo": "lectura_antes", "archivo": "docs/p.md"})
        self.assertEqual(results([read(1, "docs/p.md"), bash(2, "git push")], reg), {"M1.P1": "cumplido"})
        self.assertEqual(results([bash(1, "git push"), read(2, "docs/p.md")], reg), {"M1.P1": "saltado"})

    def test_a_file_of_another_project_with_the_same_name_does_not_count(self):
        reg = registry({"tipo": "lectura_antes", "archivo": "STATUS.md"})
        self.assertEqual(results([read(1, "C:/other/STATUS.md"), bash(2, "git push")], reg), {"M1.P1": "saltado"})
        self.assertEqual(results([read(1, "/project/STATUS.md"), bash(2, "git push")], reg), {"M1.P1": "cumplido"})

    def test_a_command_before_does_not_follow_a_step_after_nor_the_reverse(self):
        before = registry({"tipo": "comando_antes", "patron": "go test"})
        after = registry({"tipo": "comando_despues", "patron": "go test"})
        self.assertEqual(results([bash(1, "go test ./..."), bash(2, "git push")], before), {"M1.P1": "cumplido"})
        self.assertEqual(results([bash(1, "git push"), bash(2, "go test ./...")], before), {"M1.P1": "saltado"})
        self.assertEqual(results([bash(1, "git push"), bash(2, "go test ./...")], after), {"M1.P1": "cumplido"})
        self.assertEqual(results([bash(1, "go test ./..."), bash(2, "git push")], after), {"M1.P1": "saltado"})

    def test_a_moment_that_does_not_fire_leaves_no_events(self):
        self.assertEqual(results([bash(1, "go test ./...")], registry({"tipo": "comando_antes", "patron": "go test"})), {})

    def test_a_session_without_calls_leaves_no_events(self):
        self.assertEqual(results([], registry({"tipo": "comando_antes", "patron": "x"})), {})

    def test_before_the_date_of_the_registry_does_not_count(self):
        reg = registry({"tipo": "comando_antes", "patron": "x"})
        reg["desde"] = "2026-11-01"
        self.assertEqual(results([bash(1, "git push")], reg), {})


class Summary(unittest.TestCase):
    def test_x_of_n_always_and_a_percentage_only_from_the_threshold(self):
        self.assertEqual(mc.razon(3, 10), {"x": 3, "n": 10, "texto": "3 of 10", "porcentaje": None})
        self.assertEqual(mc.razon(5, 20)["porcentaje"], 25.0)
        self.assertIsNone(mc.razon(19, 19)["porcentaje"])

    def test_a_step_with_no_trace_or_covered_by_another_machine_never_counts_as_followed(self):
        reg = registry({"tipo": "comando_antes", "patron": "x"})
        reg["momentos"][0]["pasos"] += [
            {"id": "M1.P2", "texto": "the CI sees it", "severidad": "normal", "casa": "ci", "atrapado": "pr", "cubierto_por": "ci"},
            {"id": "M1.P3", "texto": "it is decided", "severidad": "killer", "casa": "memory", "atrapado": "never", "porque": "no trace"}]
        events = mc.evaluar_sesion("s1", [bash(1, "x"), bash(2, "git push")], reg, Path("/p"))
        r = mc.resumir(events, reg, mc.razon, 1)
        states = {p["id"]: p["estado"] for p in r["momentos"][0]["pasos"]}
        self.assertEqual(states, {"M1.P1": "medido", "M1.P2": "cubierto_por_maquina", "M1.P3": "no_medible"})
        self.assertEqual(r["totales"], {"pasos": 3, "medidos": 1, "cubiertos_por_maquina": 1, "no_medibles": 1, "killer_no_medibles": 1})

    def test_no_sessions_fails_aloud_instead_of_reporting_zero(self):
        with self.assertRaises(SystemExit):
            mc.medir([], registry({"tipo": "comando_antes", "patron": "x"}))


class SessionsFolder(unittest.TestCase):
    def test_the_folder_is_found_without_telling_the_drive_letter_case_apart(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "my project"
            root.mkdir()
            base = Path(tmp) / "projects"
            name = mc.re.sub(r"[^A-Za-z0-9]", "-", str(root.resolve()))
            self.assertIsNone(mc.carpeta_de_sesiones(root, base))
            (base / name.swapcase()).mkdir(parents=True)
            # The same folder, not the same spelling: on a file system that ignores case (macOS) the exact
            # spelling is found first, and PosixPath compares case-sensitively while WindowsPath does not.
            self.assertTrue(mc.carpeta_de_sesiones(root, base).samefile(base / name.swapcase()))
            if not (base / name).exists():  # on a file system that ignores case it is already there
                (base / name).mkdir()
            self.assertTrue(mc.carpeta_de_sesiones(root, base).samefile(base / name))


REGISTRY_YAML = """schema_version: 1
desde: "2026-10-01"
momentos:
  - id: M1
    nombre: Push
    disparador: {tipo: herramienta, herramienta: Bash, patron: "git push"}
    pasos:
      - {id: M1.P1, texto: "Run the tests", severidad: normal, casa: command, atrapado: never,
         huella: {tipo: comando_antes, patron: "go test"}}
"""


def transcript(*calls):
    lines = []
    for minute, (name, args) in enumerate(calls, 1):
        lines.append(json.dumps({"type": "assistant", "timestamp": f"2026-10-20T10:{minute:02d}:00Z", "message": {"content": [
            {"type": "text", "text": "SECRET OF THE MESSAGE"}, {"type": "tool_use", "name": name, "input": args}]}}))
    return "\n".join(lines) + "\n"


class NoMessageText(unittest.TestCase):
    """Without PyYAML too: what is written about a session never carries the text of a message."""

    def test_the_events_and_the_summary_carry_no_message_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "s1.jsonl"
            path.write_text(transcript(("Bash", {"command": "go test ./..."}), ("Bash", {"command": "git push"})), encoding="utf-8")
            reg = registry({"tipo": "comando_antes", "patron": "go test"})
            events = mc.medir([path], reg, Path(tmp))
            summary = mc.resumir(events, reg, mc.razon, 1)
            self.assertEqual([e["resultado"] for e in events], ["cumplido"])
            for written in (events, summary):
                self.assertNotIn("SECRET", json.dumps(written, ensure_ascii=False))


@unittest.skipUnless(HAS_YAML, "PyYAML is needed to read the registry")
class EndToEnd(unittest.TestCase):
    def run_main(self, tmp, registry_yaml=REGISTRY_YAML, extra=(), with_salida=True, **sessions):
        folder = Path(tmp) / "sessions"
        folder.mkdir()
        for name, text in sessions.items():
            (folder / f"{name}.jsonl").write_text(text, encoding="utf-8")
        reg = Path(tmp) / "momentos.yaml"
        reg.write_text(registry_yaml, encoding="utf-8")
        out_dir = Path(tmp) / "medicion"
        args = ["--registro", str(reg), "--raiz", tmp, "--dir", str(folder), *extra]
        with contextlib.redirect_stdout(io.StringIO()) as out:
            mc.main(args + (["--salida", str(out_dir)] if with_salida else []))
        return Path(tmp) / "medicion", out.getvalue()

    def test_an_unquoted_date_in_the_registry_is_a_date_for_yaml_and_still_measures(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir, _ = self.run_main(tmp, registry_yaml=REGISTRY_YAML.replace('"2026-10-01"', "2026-10-01"),
                                       a=transcript(("Bash", {"command": "go test ./..."}), ("Bash", {"command": "git push"})))
            summary = json.loads((out_dir / "resumen-cumplimiento.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["desde"], "2026-10-01")
            self.assertEqual(summary["momentos"][0]["pasos"][0]["cumplido"]["texto"], "1 of 1")

    def test_a_bad_desde_stops_instead_of_giving_zero_of_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(SystemExit) as e:
                self.run_main(tmp, extra=["--desde", "2026/10/01"], a=transcript(("Bash", {"command": "git push"})))
            self.assertIn("YYYY-MM-DD", str(e.exception))
            self.assertFalse((Path(tmp) / "medicion").exists())

    def test_the_output_goes_under_raiz_unless_salida_says_otherwise(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.run_main(tmp, with_salida=False, a=transcript(("Bash", {"command": "git push"})))
            self.assertTrue((Path(tmp).resolve() / "medicion" / "resumen-cumplimiento.json").is_file())

    def test_it_counts_the_sessions_and_never_copies_the_text_of_a_message(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir, text = self.run_main(
                tmp,
                a=transcript(("Bash", {"command": "go test ./..."}), ("Bash", {"command": "git push"})),
                b=transcript(("Bash", {"command": "git push"})),
                c=transcript(("Bash", {"command": "ls"})))
            summary = json.loads((out_dir / "resumen-cumplimiento.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["momentos"][0]["pasos"][0]["cumplido"]["texto"], "1 of 2")
            self.assertEqual(summary["sesiones_leidas"], 3)
            self.assertEqual(len(summary["saltos"]), 1)
            self.assertIn("1 of 2", text)
            self.assertEqual(sorted(f.name for f in out_dir.iterdir()), ["cumplimiento.json", "resumen-cumplimiento.json"])
            for f in out_dir.iterdir():
                self.assertNotIn("SECRET", f.read_text(encoding="utf-8"))

    def test_a_broken_registry_says_where_and_measures_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            reg = Path(tmp) / "momentos.yaml"
            reg.write_text(REGISTRY_YAML.replace("severidad: normal", "severidad: grave"), encoding="utf-8")
            with self.assertRaises(SystemExit) as e:
                mc.cargar_registro(reg)
            self.assertIn("M1.P1", str(e.exception))

    def test_without_a_sessions_folder_it_asks_for_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            reg = Path(tmp) / "momentos.yaml"
            reg.write_text(REGISTRY_YAML, encoding="utf-8")
            with self.assertRaises(SystemExit) as e:
                mc.main(["--registro", str(reg), "--raiz", tmp, "--dir", str(Path(tmp) / "missing")])
            self.assertIn("--dir", str(e.exception))


if __name__ == "__main__":
    unittest.main()
