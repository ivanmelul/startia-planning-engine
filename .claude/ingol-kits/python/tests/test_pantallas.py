"""S3.6: the screens helper, written from the design (docs/roadmap/S3_6_DESIGN.md, "The helper's
interface") before the helper exists.

Three groups:

- what needs no browser and runs everywhere: the steps file (load_steps, StepsError), the colour and
  contrast formula (parse_color, contrast_ratio), the report from a hand-made list of results
  (write_report) and the exit code of an invalid steps file;
- the sample of kits/testdata/pantallas (AC1, AC2 of the design): the clean version passes with one
  PNG per capture, width and theme; each planted break exits 1 and names criterion, width, theme and
  element;
- small planted pages for the checks the sample does not exercise (visible, in-viewport, text-cut,
  contrast against the page canvas, console, page error, wait_for, step).

The browser groups skip when no browser starts, and fail instead when INGOL_PANTALLAS_REQUIRE=1.
Whether a browser starts is decided here, by launching Playwright directly, not by asking the helper.
"""

import contextlib
import html
import io
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import pantallas

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / "pantallas.py"
SAMPLE = HERE.parents[1] / "testdata" / "pantallas"

REQUIRE = os.environ.get("INGOL_PANTALLAS_REQUIRE") == "1"
RUN_TIMEOUT = 600

DEFAULT_WIDTHS = [1440, 1024, 390]
DEFAULT_THEMES = ["light", "dark"]
CHECKS_OF_EXPECT_VISIBLE = {"visible", "in-viewport", "text-cut", "contrast"}
CHECKS_OF_CAPTURE = {"overflow", "console"}
RESULT_KEYS = {"criterion", "width", "theme", "step", "check", "selector", "ok", "detail"}


def have_yaml():
    try:
        import yaml  # noqa: F401
    except ImportError:
        return False
    return True


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return path


def run_helper(steps, out, *extra, cwd=None):
    """Runs the helper as the design's command line does; returns the finished process."""
    return subprocess.run([sys.executable, str(SCRIPT), str(steps), "--out", str(out), *extra],
                          capture_output=True, text=True, encoding="utf-8", errors="replace",
                          cwd=str(cwd or Path(out).parent), timeout=RUN_TIMEOUT)


def describe(proc):
    return f"exit {proc.returncode}\nstdout:\n{proc.stdout[-2000:]}\nstderr:\n{proc.stderr[-2000:]}"


def png_width(path):
    data = Path(path).read_bytes()[:24]
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return struct.unpack(">I", data[16:20])[0]


def select(results, **match):
    return [r for r in results if all(r.get(k) == v for k, v in match.items())]


def minimal_steps(**over):
    data = {
        "work_item": "wi-test",
        "base": "site",
        "criteria": [{"id": "AC1", "title": "The page opens",
                      "steps": [{"open": "index.html"}, {"capture": "home"}]}],
    }
    data.update(over)
    return data


# --------------------------------------------------------------------------------------------------
# Steps file


class LoadSteps(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        (self.dir / "site").mkdir()
        (self.dir / "site" / "index.html").write_text("<p>hi</p>", encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def load(self, data):
        return pantallas.load_steps(str(write_json(self.dir / "steps.json", data)))

    def rejected(self, data, *fields):
        """load_steps raises StepsError and its message names every one of the fields."""
        with self.assertRaises(pantallas.StepsError) as caught:
            self.load(data)
        message = str(caught.exception)
        for field in fields:
            self.assertRegex(message, field, f"the error does not name {field!r}: {message!r}")
        return message

    def test_defaults_are_filled(self):
        steps = self.load(minimal_steps())
        self.assertEqual(steps["work_item"], "wi-test")
        self.assertEqual(list(steps["widths"]), DEFAULT_WIDTHS)
        self.assertEqual(list(steps["themes"]), DEFAULT_THEMES)
        self.assertEqual(steps["min_contrast"], 4.5)
        self.assertEqual(len(steps["criteria"]), 1)
        self.assertEqual(steps["criteria"][0]["id"], "AC1")

    def test_given_values_are_kept(self):
        steps = self.load(minimal_steps(widths=[800], themes=["dark"], min_contrast=7))
        self.assertEqual(list(steps["widths"]), [800])
        self.assertEqual(list(steps["themes"]), ["dark"])
        self.assertEqual(steps["min_contrast"], 7)

    @unittest.skipUnless(have_yaml(), "PyYAML is not installed: the YAML sample cannot be read")
    def test_the_sample_loads_with_its_two_criteria(self):
        steps = pantallas.load_steps(str(SAMPLE / "steps.yaml"))
        self.assertEqual(steps["work_item"], "sample-screens")
        self.assertEqual([c["id"] for c in steps["criteria"]], ["AC1", "AC2"])
        self.assertEqual(list(steps["widths"]), DEFAULT_WIDTHS)

    def test_missing_work_item(self):
        data = minimal_steps()
        del data["work_item"]
        self.rejected(data, "work_item")

    def test_missing_base(self):
        data = minimal_steps()
        del data["base"]
        self.rejected(data, "base")

    def test_empty_criteria(self):
        self.rejected(minimal_steps(criteria=[]), "criteria")

    def test_missing_criteria(self):
        data = minimal_steps()
        del data["criteria"]
        self.rejected(data, "criteria")

    def test_a_step_with_two_keys(self):
        data = minimal_steps()
        data["criteria"][0]["steps"] = [{"open": "index.html", "click": "#a"}]
        self.rejected(data, "(?i)step")

    def test_a_criterion_with_no_capture(self):
        # Settled in the design in session 188: the skill calls it an error, so the validator enforces it.
        data = minimal_steps()
        data["criteria"][0]["steps"] = [{"open": "index.html"}, {"expect_visible": "#a"}]
        self.rejected(data, "capture")

    def test_an_unknown_step(self):
        data = minimal_steps()
        data["criteria"][0]["steps"] = [{"open": "index.html"}, {"hover": "#a"}]
        self.rejected(data, "hover")

    def test_a_capture_name_outside_the_allowed_letters(self):
        for name in ["Home", "home page", "../home", "home_1", ""]:
            with self.subTest(name=name):
                data = minimal_steps()
                data["criteria"][0]["steps"] = [{"open": "index.html"}, {"capture": name}]
                self.rejected(data, "capture")

    def test_a_type_step_without_selector_or_text(self):
        for value, field in [({"text": "Ana"}, "selector"), ({"selector": "#name"}, "text")]:
            with self.subTest(missing=field):
                data = minimal_steps()
                data["criteria"][0]["steps"] = [{"open": "index.html"}, {"type": value}]
                self.rejected(data, "type", field)

    def test_a_file_that_is_not_yaml_raises_steps_error(self):
        path = self.dir / "steps.yaml"
        path.write_text("work_item: [unclosed\n  base: : :\n", encoding="utf-8")
        with self.assertRaises(pantallas.StepsError):
            pantallas.load_steps(str(path))

    # Beyond the letter of the design (it only says "invalid"): values that cannot drive a run.
    def test_widths_and_themes_that_cannot_be_run(self):
        for over, field in [({"widths": [0]}, "widths"), ({"widths": ["wide"]}, "widths"),
                            ({"themes": ["sepia"]}, "themes"), ({"min_contrast": "high"}, "min_contrast")]:
            with self.subTest(**{field: over[field]}):
                self.rejected(minimal_steps(**over), field)

    # Beyond the letter of the design: the criterion id names a folder of the output
    # (<criterion>/<capture>-<width>-<theme>.png) and the work item names the default --out
    # folder. Capture names are restricted for that reason; these two are not, so a steps file
    # could write outside the output folder.
    def test_names_that_become_folders_cannot_leave_the_output(self):
        for over, field in [({"criteria": [{"id": "../../escaped", "title": "t",
                                            "steps": [{"open": "index.html"}]}]}, "id"),
                            ({"work_item": "../../escaped"}, "work_item")]:
            with self.subTest(field=field):
                self.rejected(minimal_steps(**over), field)


# --------------------------------------------------------------------------------------------------
# Colour and contrast


class ColourAndContrast(unittest.TestCase):
    def assertColour(self, got, want):
        self.assertEqual(len(got), 4, got)
        for g, w in zip(got, want):
            self.assertAlmostEqual(float(g), float(w), places=3, msg=f"{got} != {want}")

    def test_parse_rgb_and_rgba(self):
        self.assertColour(pantallas.parse_color("rgb(255, 0, 0)"), (255, 0, 0, 1))
        self.assertColour(pantallas.parse_color("rgb(18, 18, 18)"), (18, 18, 18, 1))
        self.assertColour(pantallas.parse_color("rgba(0, 0, 0, 0)"), (0, 0, 0, 0))
        self.assertColour(pantallas.parse_color("rgba(27, 110, 42, 0.5)"), (27, 110, 42, 0.5))

    def test_black_on_white_is_21(self):
        self.assertAlmostEqual(pantallas.contrast_ratio((0, 0, 0), (255, 255, 255)), 21.0, places=2)

    def test_the_ratio_does_not_depend_on_the_order(self):
        self.assertAlmostEqual(pantallas.contrast_ratio((255, 255, 255), (0, 0, 0)), 21.0, places=2)
        self.assertAlmostEqual(pantallas.contrast_ratio((119, 119, 119), (255, 255, 255)),
                               pantallas.contrast_ratio((255, 255, 255), (119, 119, 119)), places=6)

    def test_equal_colours_are_1(self):
        for c in [(0, 0, 0), (18, 18, 18), (255, 255, 255), (27, 110, 42)]:
            with self.subTest(colour=c):
                self.assertAlmostEqual(pantallas.contrast_ratio(c, c), 1.0, places=6)

    def test_mid_values_on_both_sides_of_4_5(self):
        # By hand, WCAG 2: L(#777777) = ((119/255 + 0.055) / 1.055) ** 2.4 = 0.1845, and
        # (1 + 0.05) / (0.1845 + 0.05) = 4.48 (under AA). #767676 gives 4.54 (over AA).
        self.assertAlmostEqual(pantallas.contrast_ratio((119, 119, 119), (255, 255, 255)), 4.48, delta=0.01)
        self.assertAlmostEqual(pantallas.contrast_ratio((118, 118, 118), (255, 255, 255)), 4.54, delta=0.01)

    def test_the_planted_dark_label_is_near_1(self):
        # broken-dark: #status is #141414 on the dark background #121212.
        self.assertLess(pantallas.contrast_ratio((20, 20, 20), (18, 18, 18)), 1.1)


# --------------------------------------------------------------------------------------------------
# The report from a list of results


def result(criterion, width, theme, check, selector, ok, step="expect_visible", detail=""):
    return {"criterion": criterion, "width": width, "theme": theme, "step": step, "check": check,
            "selector": selector, "ok": ok, "detail": detail}


class ConsoleFilter(unittest.TestCase):
    """Added by the builder (session 188): Edge asks for /favicon.ico on its own and logs its 404."""

    class Message:
        def __init__(self, kind, url, text="Failed to load resource: 404"):
            self.type, self.location, self.text = kind, {"url": url}, text

    def test_the_favicon_404_is_not_a_page_error(self):
        errors = []
        pantallas._console_error(errors, self.Message("error", "http://127.0.0.1:5000/favicon.ico"))
        self.assertEqual(errors, [])

    def test_any_other_404_and_any_script_error_are_kept(self):
        errors = []
        pantallas._console_error(errors, self.Message("error", "http://127.0.0.1:5000/favicon.ico.png"))
        pantallas._console_error(errors, self.Message("error", "http://127.0.0.1:5000/logo.png"))
        pantallas._console_error(errors, self.Message("error", "", "Uncaught TypeError"))
        pantallas._console_error(errors, self.Message("warning", "http://127.0.0.1:5000/x.js", "a warning"))
        self.assertEqual(len(errors), 3)


class CleanPrevious(unittest.TestCase):
    """Added after the independent review (session 188): cleaning an old run deleted any PNG under a
    folder that happened to hold a report.json."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.out = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def put(self, rel, text="x"):
        path = self.out / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_a_folder_without_the_marker_is_left_alone(self):
        report = self.put("report.json", json.dumps({"work_item": "x", "results": [{"criterion": "assets"}]}))
        logo = self.put("assets/logo-1-light.png")
        pantallas._clean_previous(self.out)
        self.assertTrue(logo.exists() and report.exists())

    def test_only_the_screens_of_the_last_report_go(self):
        self.put(pantallas.MARKER)
        self.put("report.json", json.dumps({"work_item": "x", "results": [{"criterion": "AC1"}]}))
        self.put("report.html")
        old_shot = self.put("AC1/home-390-dark.png")
        notes = self.put("AC1/notes.png")
        other = self.put("assets/diagram-1-light.png")
        pantallas._clean_previous(self.out)
        self.assertFalse(old_shot.exists())
        self.assertFalse((self.out / "report.json").exists() or (self.out / "report.html").exists())
        self.assertTrue(notes.exists(), "a PNG the helper does not name that way was deleted")
        self.assertTrue(other.exists(), "a PNG outside the report's criteria was deleted")


class WriteReport(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.out = Path(self._tmp.name) / "out"
        self.out.mkdir()

    def tearDown(self):
        self._tmp.cleanup()

    def test_no_result_at_all_is_not_a_pass(self):
        # Added by the builder (session 188): a run where no check ran proves nothing.
        self.assertIs(pantallas.write_report(str(self.out), "wi-empty", []), False)
        report = json.loads((self.out / "report.json").read_text(encoding="utf-8"))
        self.assertIs(report["passed"], False)

    def test_all_passed(self):
        results = [result("AC1", 1440, "light", "visible", "#total", True),
                   result("AC1", 1440, "light", "overflow", None, True, step="capture")]
        self.assertIs(pantallas.write_report(str(self.out), "wi-ok", results), True)
        report = json.loads((self.out / "report.json").read_text(encoding="utf-8"))
        self.assertEqual(report["work_item"], "wi-ok")
        self.assertIs(report["passed"], True)
        self.assertEqual(report["results"], results)
        page = (self.out / "report.html").read_text(encoding="utf-8")
        self.assertIn("AC1", page)

    def test_one_failure_fails_the_report_and_is_named_in_the_page(self):
        results = [
            result("AC1", 1440, "light", "visible", "#total", True),
            result("AC7", 1440, "dark", "visible", "#ok-elsewhere", True),
            result("AC7", 777, "dark", "contrast", "#zz-planted", False, detail="1.02 < 4.5"),
        ]
        self.assertIs(pantallas.write_report(str(self.out), "wi-fail", results), False)
        report = json.loads((self.out / "report.json").read_text(encoding="utf-8"))
        self.assertEqual(set(report), {"work_item", "passed", "results"})
        self.assertIs(report["passed"], False)
        self.assertEqual(len(report["results"]), 3)
        for r in report["results"]:
            self.assertEqual(set(r), RESULT_KEYS)
        page = html.unescape((self.out / "report.html").read_text(encoding="utf-8"))
        for named in ["AC1", "AC7", "777", "dark", "#zz-planted", "contrast"]:
            self.assertIn(named, page, f"the page does not name {named!r}")

    def test_text_from_the_page_is_escaped_in_the_report(self):
        # detail and selector carry text from the application under test (a console message, a
        # selector from the steps file): the report page must show it, not run it.
        planted = "<img src=x onerror=alert(1)>"
        results = [result("AC1", 1024, "light", "console", "<script>alert(2)</script>", False,
                          step="capture", detail=planted)]
        pantallas.write_report(str(self.out), "wi-escape", results)
        raw = (self.out / "report.html").read_text(encoding="utf-8")
        self.assertNotIn(planted, raw)
        self.assertNotIn("<script>alert(2)</script>", raw)
        self.assertIn(planted, html.unescape(raw), "the failure's detail is not shown at all")


# --------------------------------------------------------------------------------------------------
# Exit code of an invalid steps file


class InvalidStepsExitCode(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        (self.dir / "site").mkdir()

    def tearDown(self):
        self._tmp.cleanup()

    def test_missing_work_item_exits_2_and_names_it(self):
        data = minimal_steps()
        del data["work_item"]
        proc = run_helper(write_json(self.dir / "steps.json", data), self.dir / "out")
        self.assertEqual(proc.returncode, 2, describe(proc))
        self.assertIn("work_item", proc.stderr, describe(proc))
        self.assertNotIn("Traceback", proc.stderr, describe(proc))
        self.assertFalse((self.dir / "out" / "report.json").exists())

    def test_unknown_step_exits_2_and_names_it(self):
        data = minimal_steps()
        data["criteria"][0]["steps"] = [{"hover": "#a"}]
        proc = run_helper(write_json(self.dir / "steps.json", data), self.dir / "out")
        self.assertEqual(proc.returncode, 2, describe(proc))
        self.assertIn("hover", proc.stderr, describe(proc))
        self.assertNotIn("Traceback", proc.stderr, describe(proc))

    def test_main_returns_2_for_an_invalid_file(self):
        # main(argv) -> int; whether argv carries the program name is not fixed by the design,
        # so only the steps path and --out are given, as the command line would after the name.
        data = minimal_steps()
        del data["base"]
        steps = write_json(self.dir / "steps.json", data)
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = pantallas.main([str(steps), "--out", str(self.dir / "out")])
        self.assertEqual(code, 2)
        self.assertIn("base", err.getvalue())


# --------------------------------------------------------------------------------------------------
# Browser: does one start here?

_BROWSER = None


def browser_here():
    """(True, how) when Playwright launches a browser here, (False, why) when not. Tried in the
    design's order for --browser auto: bundled Chromium, installed Edge, installed Chrome."""
    global _BROWSER
    if _BROWSER is not None:
        return _BROWSER
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as e:
        _BROWSER = (False, f"Playwright is not installed ({e})")
        return _BROWSER
    why = []
    try:
        with sync_playwright() as p:
            for channel in [None, "msedge", "chrome"]:
                try:
                    browser = p.chromium.launch(channel=channel) if channel else p.chromium.launch()
                    browser.close()
                    _BROWSER = (True, channel or "bundled chromium")
                    return _BROWSER
                except Exception as e:  # noqa: BLE001 - any failure to launch means "not this one"
                    why.append(f"{channel or 'bundled chromium'}: {str(e).splitlines()[0]}")
    except Exception as e:  # noqa: BLE001
        why.append(f"Playwright did not start: {e}")
    _BROWSER = (False, "; ".join(why))
    return _BROWSER


class BrowserCase(unittest.TestCase):
    """Skips when no browser starts here (or PyYAML is missing for the YAML sample), unless
    INGOL_PANTALLAS_REQUIRE=1: then every test of the class fails with the reason."""

    needs_yaml = False
    proc = None

    @classmethod
    def setUpClass(cls):
        ok, why = browser_here()
        if ok and cls.needs_yaml and not have_yaml():
            ok, why = False, "PyYAML is not installed: the sample's steps.yaml cannot be read"
        cls.unavailable = None if ok else why
        if cls.unavailable:
            if not REQUIRE:
                raise unittest.SkipTest(f"no browser: {why}")
            return
        cls._tmp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls._tmp.name)
        cls.out = cls.dir / "out"
        cls.proc = cls.run_once()
        report = cls.out / "report.json"
        cls.report = json.loads(report.read_text(encoding="utf-8")) if report.exists() else None

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, "_tmp", None):
            cls._tmp.cleanup()

    @classmethod
    def run_once(cls):
        raise NotImplementedError

    def setUp(self):
        if self.unavailable:
            self.fail(f"INGOL_PANTALLAS_REQUIRE=1 and no browser starts: {self.unavailable}")

    def results(self):
        self.assertIsNotNone(self.report, f"no report.json was written\n{describe(self.proc)}")
        return self.report["results"]

    def assertExit(self, code):
        self.assertEqual(self.proc.returncode, code, describe(self.proc))

    def page_text(self):
        page = self.out / "report.html"
        self.assertTrue(page.exists(), f"no report.html was written\n{describe(self.proc)}")
        return html.unescape(page.read_text(encoding="utf-8"))


def sample_variant_steps(cls, variant):
    """The sample's steps.yaml with base pointing at a copy of the variant beside a JSON steps file."""
    import yaml
    data = yaml.safe_load((SAMPLE / "steps.yaml").read_text(encoding="utf-8"))
    shutil.copytree(SAMPLE / variant, cls.dir / "site")
    data["base"] = "site"
    return write_json(cls.dir / "steps.json", data)


# --------------------------------------------------------------------------------------------------
# AC1: the clean sample passes


class SampleClean(BrowserCase):
    needs_yaml = True

    @classmethod
    def run_once(cls):
        # The sample as it is in the repository: base "clean", relative to the steps file.
        return run_helper(SAMPLE / "steps.yaml", cls.out, cwd=cls.dir)

    def test_exits_0_and_the_report_passes(self):
        self.assertExit(0)
        self.assertIs(self.report["passed"], True)
        self.assertEqual(self.report["work_item"], "sample-screens")
        failed = [r for r in self.results() if not r["ok"]]
        self.assertEqual(failed, [])

    def test_one_png_per_capture_width_and_theme(self):
        self.assertExit(0)
        want = {f"{c}/{n}-{w}-{t}.png" for c, n in [("AC1", "home"), ("AC2", "detail")]
                for w in DEFAULT_WIDTHS for t in DEFAULT_THEMES}
        got = {p.relative_to(self.out).as_posix() for p in self.out.rglob("*.png")}
        self.assertEqual(got, want)
        for name in sorted(want):
            width = png_width(self.out / name)
            self.assertIsNotNone(width, f"{name} is not a PNG")
            w = int(name.rsplit("-", 2)[1])
            # Settled in session 188: every width is Playwright's viewport, 390 included.
            self.assertEqual(width, w, f"{name} is {width} px wide")

    def test_every_check_ran_at_every_width_and_theme(self):
        results = self.results()
        for r in results:
            self.assertEqual(set(r), RESULT_KEYS, r)
        for criterion, selector in [("AC1", "#total"), ("AC2", "#status")]:
            for w in DEFAULT_WIDTHS:
                for t in DEFAULT_THEMES:
                    with self.subTest(criterion=criterion, width=w, theme=t):
                        ran = {r["check"] for r in select(results, criterion=criterion, width=w, theme=t)}
                        self.assertLessEqual(CHECKS_OF_EXPECT_VISIBLE | CHECKS_OF_CAPTURE, ran)
                        on_element = {r["check"] for r in select(results, criterion=criterion, width=w,
                                                                 theme=t, selector=selector)}
                        self.assertLessEqual(CHECKS_OF_EXPECT_VISIBLE, on_element)

    def test_the_page_names_each_criterion_and_links_the_pngs_by_relative_path(self):
        self.assertExit(0)
        page = self.page_text()
        for named in ["AC1", "The home screen shows the month's total",
                      "AC2", "The detail screen shows the items and their status"]:
            self.assertIn(named, page)
        self.assertIn("AC1/home-1440-light.png", page)
        self.assertIn("AC2/detail-390-dark.png", page)
        self.assertNotIn(str(self.out), page)
        self.assertNotIn(self.out.as_posix(), page)


# --------------------------------------------------------------------------------------------------
# AC2: each planted break exits 1 and names criterion, width, theme and element


class SampleBrokenOverflow(BrowserCase):
    needs_yaml = True

    @classmethod
    def run_once(cls):
        return run_helper(sample_variant_steps(cls, "broken-overflow"), cls.out, cwd=cls.dir)

    def test_exits_1_and_the_report_fails(self):
        self.assertExit(1)
        self.assertIs(self.report["passed"], False)

    def test_overflow_fails_for_ac1_at_390_and_passes_at_1440(self):
        results = self.results()
        at_390 = select(results, criterion="AC1", width=390, check="overflow", ok=False)
        self.assertTrue(at_390, "no failed overflow for AC1 at 390")
        self.assertEqual({r["theme"] for r in at_390}, set(DEFAULT_THEMES))
        at_1440 = select(results, criterion="AC1", width=1440, check="overflow")
        self.assertTrue(at_1440, "the overflow check did not run at 1440")
        self.assertTrue(all(r["ok"] for r in at_1440), at_1440)

    def test_nothing_else_is_reported_broken(self):
        failed = [r for r in self.results() if not r["ok"]]
        self.assertTrue(failed)
        for r in failed:
            self.assertEqual((r["criterion"], r["width"], r["check"]), ("AC1", 390, "overflow"), r)

    def test_the_page_names_the_failure(self):
        page = self.page_text()
        for named in ["AC1", "390", "overflow", "light", "dark"]:
            self.assertIn(named, page)


class SampleBrokenDark(BrowserCase):
    needs_yaml = True

    @classmethod
    def run_once(cls):
        return run_helper(sample_variant_steps(cls, "broken-dark"), cls.out, cwd=cls.dir)

    def test_exits_1_and_the_report_fails(self):
        self.assertExit(1)
        self.assertIs(self.report["passed"], False)

    def test_contrast_fails_for_status_in_dark_only(self):
        results = self.results()
        dark = select(results, criterion="AC2", selector="#status", check="contrast", theme="dark")
        self.assertEqual({r["width"] for r in dark}, set(DEFAULT_WIDTHS), dark)
        self.assertTrue(all(not r["ok"] for r in dark), dark)
        light = select(results, criterion="AC2", selector="#status", check="contrast", theme="light")
        self.assertTrue(light, "the contrast check did not run in light")
        self.assertTrue(all(r["ok"] for r in light), light)

    def test_nothing_else_is_reported_broken(self):
        failed = [r for r in self.results() if not r["ok"]]
        self.assertTrue(failed)
        for r in failed:
            self.assertEqual((r["criterion"], r["check"], r["selector"], r["theme"]),
                             ("AC2", "contrast", "#status", "dark"), r)

    def test_the_page_names_the_failure(self):
        page = self.page_text()
        for named in ["AC2", "#status", "contrast", "dark", "1440", "1024", "390"]:
            self.assertIn(named, page)


# --------------------------------------------------------------------------------------------------
# Planted pages for the other checks

HEAD = '<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{t}</title>{s}</head><body>'

PLANTED = {
    "ok.html": HEAD.format(t="ok", s="") +
    '<p id="here">Here</p><label>Name <input id="name"></label></body></html>',
    "hidden.html": HEAD.format(t="hidden", s="<style>#gone{display:none}#ghost{visibility:hidden}"
                               "#clear{opacity:0}</style>") +
    '<p id="gone">gone</p><p id="ghost">ghost</p><p id="clear">clear</p><p id="shown">shown</p></body></html>',
    "far.html": HEAD.format(t="far", s="<style>#far{position:fixed;left:5000px;top:0}</style>") +
    '<p id="near">near</p><p id="far">far away</p></body></html>',
    "cut.html": HEAD.format(t="cut", s="<style>#cut{width:60px;overflow:hidden;white-space:nowrap}"
                            "#fits{width:600px;overflow:hidden}</style>") +
    '<div id="cut">A long label that does not fit in its box</div><div id="fits">short</div></body></html>',
    "canvas.html": HEAD.format(t="canvas", s="<style>:root{color-scheme:light dark}"
                               "#pale{color:#eeeeee}</style>") +
    '<p id="pale">Pale text with no background of its own</p></body></html>',
    # Added after the independent review (session 188): the scheme declared by the meta tag, and a
    # colour the browser keeps in a modern space.
    "meta.html": HEAD.format(t="meta", s='<meta name="color-scheme" content="light dark">'
                             "<style>#faint{color:#333333}</style>") +
    '<p id="faint">Dark grey text with no background of its own</p></body></html>',
    "darkonly.html": HEAD.format(t="darkonly", s="<style>:root{color-scheme:dark}#ink{color:#111111}</style>") +
    '<p id="ink">Near-black text on a page that is dark in every theme</p></body></html>',
    "oklch.html": HEAD.format(t="oklch", s="<style>body{background:#ffffff}"
                              "#modern{color:oklch(0.21 0.034 264.665)}</style>") +
    '<p id="modern">Text coloured in oklch</p></body></html>',
    "console.html": HEAD.format(t="console", s="") +
    '<script>console.error("planted console error")</script><p>console</p></body></html>',
    "missing.html": HEAD.format(t="missing", s="") +
    '<img src="not-there.png" alt="x"><p>missing</p></body></html>',
    "pageerror.html": HEAD.format(t="pageerror", s="") +
    '<script>throw new Error("planted page error")</script><p>page error</p></body></html>',
}

PLANTED_STEPS = {
    "work_item": "planted-checks",
    "base": "site",
    "widths": [1024],
    "themes": ["light", "dark"],
    "criteria": [
        {"id": "OK1", "title": "A page with nothing wrong", "steps": [
            {"open": "ok.html"}, {"type": {"selector": "#name", "text": "Ana"}},
            {"expect_visible": "#here"}, {"capture": "ok"}]},
        {"id": "V1", "title": "Hidden elements", "steps": [
            {"open": "hidden.html"}, {"expect_visible": "#gone"}, {"expect_visible": "#ghost"},
            {"expect_visible": "#clear"}, {"expect_visible": "#shown"}, {"capture": "hidden"}]},
        {"id": "I1", "title": "An element outside the viewport", "steps": [
            {"open": "far.html"}, {"expect_visible": "#near"}, {"expect_visible": "#far"}, {"capture": "far"}]},
        {"id": "T1", "title": "Cut text", "steps": [
            {"open": "cut.html"}, {"expect_visible": "#cut"}, {"expect_visible": "#fits"}, {"capture": "cut"}]},
        {"id": "K1", "title": "Text on the page canvas", "steps": [
            {"open": "canvas.html"}, {"expect_visible": "#pale"}, {"capture": "canvas"}]},
        {"id": "K2", "title": "The scheme declared by the meta tag", "steps": [
            {"open": "meta.html"}, {"expect_visible": "#faint"}, {"capture": "meta"}]},
        {"id": "K3", "title": "A page dark in every theme", "steps": [
            {"open": "darkonly.html"}, {"expect_visible": "#ink"}, {"capture": "darkonly"}]},
        {"id": "K4", "title": "A colour in oklch", "steps": [
            {"open": "oklch.html"}, {"expect_visible": "#modern"}, {"capture": "oklch"}]},
        {"id": "C1", "title": "A console error", "steps": [
            {"open": "console.html"}, {"capture": "console"}]},
        {"id": "C2", "title": "An uncaught page error", "steps": [
            {"open": "pageerror.html"}, {"capture": "pageerror"}]},
        {"id": "C3", "title": "A resource that is not there", "steps": [
            {"open": "missing.html"}, {"capture": "missing"}]},
        {"id": "S1", "title": "A click on a missing element", "steps": [
            {"open": "ok.html"}, {"click": "#missing"}, {"capture": "never"}]},
        {"id": "S2", "title": "Typing into a missing element", "steps": [
            {"open": "ok.html"}, {"type": {"selector": "#nope", "text": "x"}}, {"capture": "never"}]},
        {"id": "W1", "title": "A wait that runs out", "steps": [
            {"open": "ok.html"}, {"wait_for": "#never"}, {"capture": "never"}]},
    ],
}


class PlantedChecks(BrowserCase):
    @classmethod
    def run_once(cls):
        site = cls.dir / "site"
        site.mkdir()
        for name, text in PLANTED.items():
            (site / name).write_text(text, encoding="utf-8")
        return run_helper(write_json(cls.dir / "steps.json", PLANTED_STEPS), cls.out, cwd=cls.dir)

    def failed(self, **match):
        return select(self.results(), ok=False, **match)

    def assertFailsInBothThemes(self, **match):
        got = self.failed(**match)
        self.assertEqual({r["theme"] for r in got}, {"light", "dark"},
                         f"no failed result {match} in each theme; failed ones: "
                         f"{[r for r in self.results() if not r['ok']]}")

    def test_exits_1(self):
        self.assertExit(1)
        self.assertIs(self.report["passed"], False)

    def test_a_page_with_nothing_wrong_passes(self):
        ran = select(self.results(), criterion="OK1")
        self.assertLessEqual(CHECKS_OF_EXPECT_VISIBLE | CHECKS_OF_CAPTURE, {r["check"] for r in ran})
        self.assertEqual([r for r in ran if not r["ok"]], [])

    def test_visible_fails_for_display_none_visibility_hidden_and_opacity_0(self):
        for selector in ["#gone", "#ghost", "#clear"]:
            with self.subTest(selector=selector):
                self.assertFailsInBothThemes(criterion="V1", check="visible", selector=selector)
        self.assertEqual(self.failed(criterion="V1", selector="#shown"), [])

    def test_in_viewport_fails_for_an_element_beyond_the_width(self):
        self.assertFailsInBothThemes(criterion="I1", check="in-viewport", selector="#far")
        self.assertEqual(self.failed(criterion="I1", check="visible", selector="#far"), [])
        self.assertEqual(self.failed(criterion="I1", selector="#near"), [])

    def test_text_cut_fails_for_an_element_clipping_its_text(self):
        self.assertFailsInBothThemes(criterion="T1", check="text-cut", selector="#cut")
        self.assertEqual(self.failed(criterion="T1", check="text-cut", selector="#fits"), [])

    def test_contrast_reads_the_scheme_from_the_meta_tag_too(self):
        # #333 with no background: readable on white (light), about 1.4:1 on the dark canvas the
        # meta tag gives in dark. Before the review the helper assumed white and passed it.
        light = select(self.results(), criterion="K2", check="contrast", theme="light")
        dark = select(self.results(), criterion="K2", check="contrast", theme="dark")
        self.assertTrue(light and dark, "the contrast check did not run in both themes")
        self.assertTrue(all(r["ok"] for r in light), light)
        self.assertTrue(all(not r["ok"] for r in dark), dark)

    def test_a_page_dark_in_every_theme_is_measured_on_its_dark_canvas(self):
        self.assertFailsInBothThemes(criterion="K3", check="contrast", selector="#ink")

    def test_a_colour_in_oklch_is_measured(self):
        got = select(self.results(), criterion="K4", check="contrast", selector="#modern")
        self.assertEqual(len(got), 2, got)
        self.assertTrue(all(r["ok"] for r in got), got)

    def test_contrast_measures_against_the_canvas_of_each_theme(self):
        # #eeeeee with no background up its ancestors, on a page that declares color-scheme dark:
        # against white (light) it fails; against #121212 (dark) it passes.
        light = select(self.results(), criterion="K1", check="contrast", selector="#pale", theme="light")
        dark = select(self.results(), criterion="K1", check="contrast", selector="#pale", theme="dark")
        self.assertTrue(light and dark, "the contrast check did not run in both themes")
        self.assertTrue(all(not r["ok"] for r in light), light)
        self.assertTrue(all(r["ok"] for r in dark), dark)

    def test_console_fails_for_a_console_error_and_for_an_uncaught_error(self):
        self.assertFailsInBothThemes(criterion="C1", check="console")
        self.assertFailsInBothThemes(criterion="C2", check="console")

    def test_console_fails_for_a_resource_that_is_not_there(self):
        # The favicon is forgiven (the browser asks for it on its own); any other 404 is not.
        self.assertFailsInBothThemes(criterion="C3", check="console")

    def test_step_fails_for_a_click_or_a_type_on_a_missing_selector(self):
        self.assertFailsInBothThemes(criterion="S1", check="step", selector="#missing")
        self.assertFailsInBothThemes(criterion="S2", check="step", selector="#nope")

    def test_wait_for_fails_when_the_wait_runs_out(self):
        self.assertFailsInBothThemes(criterion="W1", check="wait_for", selector="#never")

    def test_the_page_names_each_failed_element(self):
        page = self.page_text()
        for named in ["V1", "#gone", "T1", "#cut", "I1", "#far", "C1", "C2", "S1", "#missing", "W1", "#never"]:
            self.assertIn(named, page)


if __name__ == "__main__":
    unittest.main()
