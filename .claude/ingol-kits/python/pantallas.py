"""The screens helper (plan v3 S3.6): drives a browser through the steps of each acceptance
criterion, takes one screen per capture, width and theme, and runs the checks that need no
judgement. What looks wrong but is structurally fine is left to the person who looks at the
screens: there is no pixel comparison (it breaks on fonts and anti-aliasing between machines).

    python pantallas.py STEPS.yaml [--out DIR] [--browser auto|chromium|msedge|chrome]

A steps file:

    work_item: 01M8...
    base: site/                  # a folder next to this file, served on 127.0.0.1, or an http(s) URL
    widths: [1440, 1024, 390]    # the default
    themes: [light, dark]        # the default
    min_contrast: 4.5            # the default
    criteria:
      - id: AC1
        title: The home screen shows the month's total
        steps:
          - open: index.html
          - expect_visible: "#total"
          - capture: home

Steps: open, click, type ({selector, text}), wait_for, expect_visible, capture. Checks, as the
report names them: overflow and console (at each capture); visible, in-viewport, text-cut and
contrast (at each expect_visible); wait_for and step (a wait ran out, a step could not run).

Output in DIR (default generated/pantallas/<work_item>/ under the current folder): one PNG per
capture, <criterion>/<capture>-<width>-<theme>.png, report.json and report.html.
Exit code: 0 every check passed, 1 one failed, 2 invalid steps file or no browser.

Installing Playwright and a browser in a project is an external effect: it goes in the
project's proposal, never assumed. Widths are set as Playwright's viewport, which lays a page out
at 390 px (a headless browser started with a window size does not go under about 500 px).
"""

import argparse
import functools
import html
import http.server
import json
import re
import sys
import threading
from pathlib import Path
from urllib.parse import urljoin

DEFAULT_WIDTHS = [1440, 1024, 390]
DEFAULT_THEMES = ["light", "dark"]
DEFAULT_MIN_CONTRAST = 4.5
WINDOW_HEIGHT = 900
WAIT_MS = 5000
STEP_MS = 10000
MARKER = ".pantallas-output"  # written in the output folder; only a folder carrying it is cleaned

STEP_KINDS = ("open", "click", "type", "wait_for", "expect_visible", "capture")
CAPTURE_NAME = re.compile(r"^[a-z0-9-]+$")
SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
BROWSERS = ("auto", "chromium", "msedge", "chrome")
NO_BROWSER = ("no browser could start. Installing Playwright and a browser in a project is an "
              "external effect: list it in the project's proposal and have it authorized there.")


class StepsError(ValueError):
    """The steps file is invalid; the message names the field."""


# ---------------------------------------------------------------- the steps file

def _read_document(path):
    text = Path(path).read_text(encoding="utf-8")
    try:
        import yaml  # type: ignore[import-untyped]
    except ImportError:
        try:
            return json.loads(text)
        except ValueError as exc:
            raise StepsError(f"file: PyYAML is not installed and the file is not JSON ({exc})") from exc
    try:
        return yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise StepsError(f"file: not valid YAML ({exc})") from exc


def _text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise StepsError(f"{field}: must be a non-empty text")
    return value


def _step(raw, field):
    if not isinstance(raw, dict) or len(raw) != 1:
        raise StepsError(f"{field}: a step is a mapping with exactly one key ({', '.join(STEP_KINDS)})")
    (kind, value), = raw.items()
    if kind not in STEP_KINDS:
        raise StepsError(f"{field}: unknown step {kind!r} ({', '.join(STEP_KINDS)})")
    if kind == "type":
        if not isinstance(value, dict):
            raise StepsError(f"{field}.type: must be a mapping with selector and text")
        _text(value.get("selector"), f"{field}.type.selector")
        if not isinstance(value.get("text"), str):
            raise StepsError(f"{field}.type.text: must be a text")
        return {"type": {"selector": value["selector"], "text": value["text"]}}
    _text(value, f"{field}.{kind}")
    if kind == "capture" and not CAPTURE_NAME.match(value):
        raise StepsError(f"{field}.capture: {value!r} is not a name of a-z, 0-9 and -")
    return {kind: value}


def load_steps(path):
    """Reads and checks a steps file; returns it with the defaults filled in and `base`
    resolved (an absolute folder, or the URL as given; `base_is_url` says which).
    Raises StepsError naming the field."""
    path = Path(path)
    try:
        doc = _read_document(path)
    except OSError as exc:
        raise StepsError(f"file: cannot read {path} ({exc})") from exc
    if not isinstance(doc, dict):
        raise StepsError("file: the top level must be a mapping")

    work_item = _text(doc.get("work_item"), "work_item")
    if not SAFE_ID.match(work_item):
        raise StepsError("work_item: letters, digits, '.', '_' and '-' only (it names the output folder)")

    base = _text(doc.get("base"), "base")
    base_is_url = base.startswith(("http://", "https://"))
    if not base_is_url:
        folder = Path(base)
        if not folder.is_absolute():
            folder = path.parent / folder
        if not folder.is_dir():
            raise StepsError(f"base: {base!r} is not a folder (relative to the steps file) nor an http(s) URL")
        base = str(folder.resolve())

    widths = doc.get("widths", DEFAULT_WIDTHS)
    if (not isinstance(widths, list) or not widths
            or not all(isinstance(w, int) and not isinstance(w, bool) and 200 <= w <= 4000 for w in widths)):
        raise StepsError("widths: a non-empty list of whole numbers between 200 and 4000")

    themes = doc.get("themes", DEFAULT_THEMES)
    if not isinstance(themes, list) or not themes or not all(t in DEFAULT_THEMES for t in themes):
        raise StepsError("themes: a non-empty list of light and dark")

    min_contrast = doc.get("min_contrast", DEFAULT_MIN_CONTRAST)
    if (isinstance(min_contrast, bool) or not isinstance(min_contrast, (int, float))
            or not 1 <= min_contrast <= 21):
        raise StepsError("min_contrast: a number between 1 and 21")

    raw_criteria = doc.get("criteria")
    if not isinstance(raw_criteria, list) or not raw_criteria:
        raise StepsError("criteria: a non-empty list")
    criteria, seen = [], set()
    for i, raw in enumerate(raw_criteria):
        field = f"criteria[{i}]"
        if not isinstance(raw, dict):
            raise StepsError(f"{field}: must be a mapping with id, title and steps")
        cid = _text(raw.get("id"), f"{field}.id")
        if not SAFE_ID.match(cid):
            raise StepsError(f"{field}.id: letters, digits, '.', '_' and '-' only (it names a folder)")
        if cid in seen:
            raise StepsError(f"{field}.id: {cid!r} is repeated")
        seen.add(cid)
        title = _text(raw.get("title"), f"{field}.title")
        steps = raw.get("steps")
        if not isinstance(steps, list) or not steps:
            raise StepsError(f"{field}.steps: a non-empty list")
        steps = [_step(s, f"{field}.steps[{j}]") for j, s in enumerate(steps)]
        if not any("capture" in s for s in steps):
            raise StepsError(f"{field}.steps: no capture, so nobody sees what the user would see")
        criteria.append({"id": cid, "title": title, "steps": steps})

    return {"work_item": work_item, "base": base, "base_is_url": base_is_url, "widths": list(widths),
            "themes": list(themes), "min_contrast": float(min_contrast), "criteria": criteria}


# ---------------------------------------------------------------- colour

_RGB = re.compile(r"^rgba?\(\s*([^)]*)\)$")


def parse_color(css):
    """Parses a computed colour, rgb() or rgba(), commas or spaces, into (r, g, b, a)."""
    m = _RGB.match(css.strip().lower())
    if not m:
        raise ValueError(f"not an rgb() or rgba() colour: {css!r}")
    parts = [p for p in re.split(r"[,\s/]+", m.group(1)) if p]
    if len(parts) not in (3, 4):
        raise ValueError(f"not an rgb() or rgba() colour: {css!r}")

    def channel(p):
        return float(p[:-1]) * 2.55 if p.endswith("%") else float(p)

    r, g, b = (max(0.0, min(255.0, channel(p))) for p in parts[:3])
    a = 1.0
    if len(parts) == 4:
        a = float(parts[3][:-1]) / 100 if parts[3].endswith("%") else float(parts[3])
        a = max(0.0, min(1.0, a))
    return (r, g, b, a)


def _luminance(rgb):
    def lin(c):
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(c) for c in rgb[:3])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(fg, bg):
    """WCAG 2 contrast ratio between two (r, g, b) colours of 0-255: 1 to 21."""
    a, b = _luminance(fg), _luminance(bg)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)


def _over(top, bottom):
    """Composites an (r, g, b, a) colour over an opaque (r, g, b) one."""
    a = top[3]
    return tuple(top[i] * a + bottom[i] * (1 - a) for i in range(3))


def _effective_contrast(color, backgrounds, canvas):
    """Text colour against the backgrounds from the element up (innermost first)."""
    bottom = canvas
    for bg in reversed([parse_color(b) for b in backgrounds]):
        if bg[3] > 0:
            bottom = _over(bg, bottom)
    return contrast_ratio(_over(parse_color(color), bottom), bottom), bottom


# ---------------------------------------------------------------- the report

def _result(criterion, width, theme, step, check, selector, ok, detail=""):
    return {"criterion": criterion, "width": width, "theme": theme, "step": step, "check": check,
            "selector": selector, "ok": bool(ok), "detail": detail}


_REPORT_CSS = """
:root{color-scheme:light dark;--bg:#fff;--fg:#1a1a1a;--muted:#5a5a5a;--line:#d8d8d8;--card:#f6f6f6;--ok:#1b6e2a;--bad:#a4262c}
@media (prefers-color-scheme:dark){:root{--bg:#121212;--fg:#ececec;--muted:#b4b4b4;--line:#3a3a3a;--card:#1c1c1c;--ok:#7bd389;--bad:#ff8a80}}
*{box-sizing:border-box}body{margin:0;padding:16px;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,sans-serif}
main{max-width:1100px;margin:0 auto}h1{font-size:1.5rem;margin:.2em 0}h2{font-size:1.15rem;margin:0}
.muted{color:var(--muted)}.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:16px;margin:16px 0}
.ok{color:var(--ok);font-weight:600}.bad{color:var(--bad);font-weight:600}
.table{overflow-x:auto}table{border-collapse:collapse;width:100%;margin-top:8px}
th,td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line);vertical-align:top}
code{font-family:ui-monospace,Consolas,monospace;font-size:.92em;overflow-wrap:anywhere}
.shots{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:12px;margin-top:12px}
.shots figure{margin:0}.shots a{display:block;max-height:200px;overflow:hidden;border:1px solid var(--line);border-radius:4px}
.shots img{display:block;width:100%;height:auto}.shots .fail a{border:3px solid var(--bad)}
.shots figcaption{font-size:.85em;color:var(--muted);overflow-wrap:anywhere}.shots .fail figcaption{color:var(--bad);font-weight:600}
"""


def _shot_key(shot):
    """(width, theme) of a screen named <capture>-<width>-<theme>.png."""
    parts = shot.stem.rsplit("-", 2)
    return (parts[1], parts[2]) if len(parts) == 3 else ("", "")


def _shot_order(shot):
    """Capture order kept by name, then the widest first, light before dark."""
    capture = shot.stem.rsplit("-", 2)[0]
    width, theme = _shot_key(shot)
    return (capture, -int(width) if width.isdigit() else 0, theme != "light")


def _criteria_ids(results, criteria):
    ids = [c["id"] for c in criteria] if criteria else []
    for r in results:
        if r["criterion"] not in ids:
            ids.append(r["criterion"])
    return ids


def write_report(out_dir, work_item, results, criteria=None):
    """Writes report.json and report.html in out_dir and returns whether every check passed.
    `criteria` (the steps file's, with id and title) gives the titles and the order; the
    screens are the PNGs found in out_dir/<criterion>/. No result at all is not a pass."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    results = list(results)
    passed = bool(results) and all(r["ok"] for r in results)
    (out / "report.json").write_text(
        json.dumps({"work_item": work_item, "passed": passed, "results": results}, indent=2) + "\n",
        encoding="utf-8")

    titles = {c["id"]: c.get("title", "") for c in (criteria or [])}
    failed_total = sum(1 for r in results if not r["ok"])
    e = html.escape
    parts = [
        "<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
        f"<title>Screens report</title>\n<style>{_REPORT_CSS}</style>\n</head>\n<body>\n<main>\n",
        f"<h1>Screens report</h1>\n<p class=\"muted\">Work item <code>{e(work_item)}</code>. "
        f"{len(results)} machine checks run, {failed_total} failed. "
        "The checks are structural (sideways scroll, console errors, element visible and inside the window, "
        "text cut, contrast); what looks wrong but passes them is for the person who looks at the screens.</p>\n",
        f"<p class=\"{'ok' if passed else 'bad'}\">{'✓ Passed' if passed else '✗ Failed'}</p>\n",
    ]
    for cid in _criteria_ids(results, criteria):
        mine = [r for r in results if r["criterion"] == cid]
        bad = [r for r in mine if not r["ok"]]
        ok = bool(mine) and not bad
        mark = "✓ Passed" if ok else ("✗ Failed" if bad else "– No check ran")
        title = titles.get(cid, "")
        parts.append(f"<section class=\"card\">\n<h2>{e(cid)}{': ' + e(title) if title else ''}</h2>\n"
                     f"<p class=\"{'ok' if ok else 'bad'}\">{mark}</p>\n"
                     f"<p class=\"muted\">{len(mine)} checks, {len(bad)} failed.</p>\n")
        if bad:
            parts.append("<div class=\"table\"><table>\n<tr><th>Width</th><th>Theme</th><th>Step</th>"
                         "<th>Check</th><th>Element</th><th>What happened</th></tr>\n")
            for r in bad:
                parts.append(f"<tr><td>{e(str(r['width']))} px</td><td>{e(str(r['theme']))}</td>"
                             f"<td>{e(str(r['step']))}</td><td>{e(str(r['check']))}</td>"
                             f"<td><code>{e(str(r['selector'] or '—'))}</code></td><td>{e(str(r['detail']))}</td></tr>\n")
            parts.append("</table></div>\n")
        shots = sorted((out / cid).glob("*.png"), key=_shot_order) if (out / cid).is_dir() else []
        if shots:
            broken = {(str(r["width"]), str(r["theme"])) for r in bad}
            parts.append("<div class=\"shots\">\n")
            for shot in shots:
                rel = f"{cid}/{shot.name}"
                fails = _shot_key(shot) in broken
                parts.append(f"<figure{' class=\"fail\"' if fails else ''}><a href=\"{e(rel)}\">"
                             f"<img src=\"{e(rel)}\" alt=\"{e(cid)} {e(shot.stem)}\" loading=\"lazy\"></a>"
                             f"<figcaption>{e(shot.stem)}{' — failed a check' if fails else ''}</figcaption></figure>\n")
            parts.append("</div>\n")
        parts.append("</section>\n")
    parts.append("</main>\n</body>\n</html>\n")
    (out / "report.html").write_text("".join(parts), encoding="utf-8")
    return passed


# ---------------------------------------------------------------- the browser

_ELEMENT_JS = """(sel) => {
  const el = document.querySelector(sel);
  if (!el) return {found: false};
  const cs = getComputedStyle(el);
  const r = el.getBoundingClientRect();
  // Any computed colour (rgb, oklch, lab, color()) drawn on a 1x1 canvas comes back as sRGB.
  const c = document.createElement('canvas'); c.width = c.height = 1;
  const ctx = c.getContext('2d', {willReadFrequently: true});
  const rgba = (css) => { ctx.clearRect(0, 0, 1, 1); ctx.fillStyle = '#000'; ctx.fillStyle = css;
    ctx.fillRect(0, 0, 1, 1); const d = ctx.getImageData(0, 0, 1, 1).data;
    return `rgba(${d[0]}, ${d[1]}, ${d[2]}, ${(d[3] / 255).toFixed(3)})`; };
  // The canvas the browser paints under the page, for the colour scheme it uses (CSS or meta tag).
  const probe = document.createElement('div');
  probe.style.cssText = 'position:absolute;width:0;height:0;background-color:Canvas';
  document.documentElement.appendChild(probe);
  const canvas = rgba(getComputedStyle(probe).backgroundColor);
  probe.remove();
  let opacity = 1, node = el, hidden = cs.display === 'none';
  const backgrounds = [];
  while (node && node.nodeType === 1) {
    const s = getComputedStyle(node);
    opacity *= parseFloat(s.opacity);
    backgrounds.push(rgba(s.backgroundColor));
    node = node.parentElement;
  }
  return {found: true, hidden, visibility: cs.visibility, opacity,
          left: r.left, right: r.right, width: r.width, height: r.height,
          vw: document.documentElement.clientWidth,
          overflowX: cs.overflowX, overflowY: cs.overflowY,
          scrollW: el.scrollWidth, clientW: el.clientWidth, scrollH: el.scrollHeight, clientH: el.clientHeight,
          color: rgba(cs.color), backgrounds, canvas};
}"""

_PAGE_JS = """() => {
  const se = document.scrollingElement || document.documentElement;
  const vw = se.clientWidth;
  const out = [];
  if (se.scrollWidth > vw + 1) {
    for (const el of document.body ? document.body.querySelectorAll('*') : []) {
      const r = el.getBoundingClientRect();
      if (r.width === 0 || r.right <= vw + 1) continue;
      const p = el.parentElement && el.parentElement.getBoundingClientRect();
      if (p && p.right > vw + 1 && el.parentElement !== document.body) continue;
      let name = el.tagName.toLowerCase();
      if (el.id) name += '#' + el.id;
      else if (el.classList.length) name += '.' + el.classList[0];
      out.push({name, right: Math.round(r.right)});
      if (out.length === 3) break;
    }
  }
  return {scrollW: se.scrollWidth, clientW: vw, culprits: out};
}"""


def _launch(p, choice):
    tries = {"chromium": [{}], "msedge": [{"channel": "msedge"}], "chrome": [{"channel": "chrome"}]}
    order = tries[choice] if choice != "auto" else tries["chromium"] + tries["msedge"] + tries["chrome"]
    for kwargs in order:
        try:
            return p.chromium.launch(**kwargs)
        except Exception:  # noqa: BLE001 - a browser that does not start: try the next one
            continue
    return None


class _Server:
    """Serves a folder on 127.0.0.1 at a free port for the length of a run."""

    def __init__(self, folder):
        handler = functools.partial(_QuietHandler, directory=folder)
        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}/"
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.httpd.shutdown()
        self.httpd.server_close()


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        # Some browsers ask for /favicon.ico on their own; a folder without one is not a page error.
        if self.path.split("?")[0] == "/favicon.ico" and not (Path(self.directory) / "favicon.ico").is_file():
            self.send_response(204)
            self.end_headers()
            return
        super().do_GET()


def _console_error(errors, message):
    """Keeps a console error, except the browser's own request for a missing favicon."""
    if message.type != "error":
        return
    url = (message.location or {}).get("url", "")
    if url.split("?")[0].endswith("/favicon.ico"):
        return
    errors.append(message.text)


def _element_checks(info, sel, theme, min_contrast, at):
    """The four checks of expect_visible from what the page measured."""
    if not info.get("found"):
        return [at("visible", sel, False, "no element matches the selector")]
    if info["hidden"] or info["visibility"] == "hidden" or info["opacity"] <= 0 \
            or info["width"] <= 0 or info["height"] <= 0:
        why = ("display:none" if info["hidden"] else "visibility:hidden" if info["visibility"] == "hidden"
               else "opacity 0" if info["opacity"] <= 0 else "its box is empty")
        return [at("visible", sel, False, f"not visible: {why}")]
    out = [at("visible", sel, True)]
    inside = info["left"] >= -1 and info["right"] <= info["vw"] + 1
    out.append(at("in-viewport", sel, inside, "" if inside else
                  f"spans {round(info['left'])} to {round(info['right'])} px in a window {info['vw']} px wide"))
    clips = (info["overflowX"] != "visible" and info["scrollW"] > info["clientW"] + 1) or \
            (info["overflowY"] != "visible" and info["scrollH"] > info["clientH"] + 1)
    out.append(at("text-cut", sel, not clips, "" if not clips else
                  f"clips its content: {info['scrollW']}x{info['scrollH']} px of content in a "
                  f"{info['clientW']}x{info['clientH']} px box"))
    try:
        canvas = parse_color(info["canvas"])[:3]
        ratio, bottom = _effective_contrast(info["color"], info["backgrounds"], canvas)
    except ValueError as exc:
        out.append(at("contrast", sel, False, f"colour not measurable: {exc}"))
        return out
    good = ratio >= min_contrast
    out.append(at("contrast", sel, good, f"{ratio:.2f}:1" + ("" if good else
               f", under {min_contrast:g}:1 (text {info['color']} on rgb{tuple(round(c) for c in bottom)})")))
    return out


def _run_one(browser, cfg, base_url, criterion, width, theme, out):
    """One criterion at one width and theme; returns its results."""
    cid = criterion["id"]
    ctx = browser.new_context(viewport={"width": width, "height": WINDOW_HEIGHT}, color_scheme=theme)
    ctx.set_default_timeout(STEP_MS)
    page = ctx.new_page()
    errors = []
    page.on("console", lambda m: _console_error(errors, m))
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    target = page
    results = []
    try:
        for n, step in enumerate(criterion["steps"], start=1):
            (kind, value), = step.items()

            def at(check, sel, ok, detail="", n=n):
                return _result(cid, width, theme, n, check, sel, ok, detail)

            try:
                if kind == "open":
                    target.goto(urljoin(base_url, value), wait_until="load")
                elif kind in ("click", "type"):
                    sel = value if kind == "click" else value["selector"]
                    if target.query_selector(sel) is None:
                        results.append(at("step", sel, False, f"{kind}: no element matches the selector"))
                        break
                    if kind == "click":
                        target.click(sel)
                    else:
                        target.fill(sel, value["text"])
                    target.wait_for_load_state("load")
                elif kind == "wait_for":
                    try:
                        target.wait_for_selector(value, state="visible", timeout=WAIT_MS)
                    except Exception:  # noqa: BLE001 - Playwright's timeout error
                        results.append(at("wait_for", value, False, f"not visible after {WAIT_MS // 1000} s"))
                        break
                    results.append(at("wait_for", value, True))
                elif kind == "expect_visible":
                    info = target.evaluate(_ELEMENT_JS, value)
                    results.extend(_element_checks(info, value, theme, cfg["min_contrast"], at))
                elif kind == "capture":
                    shot = out / cid / f"{value}-{width}-{theme}.png"
                    shot.parent.mkdir(parents=True, exist_ok=True)
                    measured = target.evaluate(_PAGE_JS)
                    page.screenshot(path=str(shot), full_page=True)
                    sideways = measured["scrollW"] > measured["clientW"] + 1
                    culprit = ", ".join(c["name"] for c in measured["culprits"]) or None
                    results.append(at("overflow", culprit, not sideways, "" if not sideways else
                                      f"capture {value}: the page scrolls sideways, {measured['scrollW']} px of "
                                      f"content in a window {measured['clientW']} px wide"))
                    results.append(at("console", None, not errors, "" if not errors else
                                      f"capture {value}: {len(errors)} error(s); first: {errors[0][:300]}"))
            except Exception as exc:  # noqa: BLE001 - a step the browser could not run
                shown = value["selector"] if kind == "type" else value  # the typed text stays out
                results.append(at("step", None, False, f"{kind} {shown!r}: {str(exc).splitlines()[0][:300]}"))
                break
    finally:
        ctx.close()
    return results


_SHOT_NAME = re.compile(r"^[a-z0-9-]+-\d+-(light|dark)\.png$")


def _clean_previous(out):
    """Removes what an earlier run of this helper left in out, and nothing else: only in a folder
    carrying the helper's marker, only screens named as the helper names them, in the folders of
    the criteria its last report names, never through a link."""
    if not (out / MARKER).is_file():
        return
    try:
        old = json.loads((out / "report.json").read_text(encoding="utf-8"))
        criteria = {r["criterion"] for r in old["results"]}
    except (OSError, ValueError, KeyError, TypeError):
        criteria = set()
    for cid in criteria:
        folder = out / str(cid)
        if not SAFE_ID.match(str(cid)) or folder.is_symlink() or not folder.is_dir():
            continue
        for shot in folder.iterdir():
            if _SHOT_NAME.match(shot.name) and shot.is_file() and not shot.is_symlink():
                shot.unlink()
    for name in ("report.json", "report.html"):
        if (out / name).is_file() and not (out / name).is_symlink():
            (out / name).unlink()


def run(cfg, out, browser_choice="auto"):
    """Runs every criterion at every width and theme; returns the exit code."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print(f"pantallas: Playwright is not installed: {NO_BROWSER}", file=sys.stderr)
        return 2
    out = Path(out)
    with sync_playwright() as p:
        browser = _launch(p, browser_choice)
        if browser is None:
            print(f"pantallas: {NO_BROWSER}", file=sys.stderr)
            return 2
        out.mkdir(parents=True, exist_ok=True)
        _clean_previous(out)
        (out / MARKER).write_text("written by the screens helper (pantallas); its next run cleans its own "
                                  "screens and reports here\n", encoding="utf-8")
        results = []
        server = None
        try:
            if cfg["base_is_url"]:
                base_url = cfg["base"] if cfg["base"].endswith("/") else cfg["base"] + "/"
            else:
                server = _Server(cfg["base"]).__enter__()
                base_url = server.url
            for criterion in cfg["criteria"]:
                for width in cfg["widths"]:
                    for theme in cfg["themes"]:
                        try:
                            results.extend(_run_one(browser, cfg, base_url, criterion, width, theme, out))
                        except Exception as exc:  # noqa: BLE001 - the browser failed outside a step
                            results.append(_result(criterion["id"], width, theme, 0, "step", None, False,
                                                   f"the browser failed: {str(exc).splitlines()[0][:300]}"))
        finally:
            if server is not None:
                server.__exit__(None, None, None)
            browser.close()
    passed = write_report(out, cfg["work_item"], results, cfg["criteria"])
    failed = sum(1 for r in results if not r["ok"])
    print(f"pantallas: {len(results)} checks, {failed} failed; report: {out / 'report.html'}")
    return 0 if passed else 1


def main(argv=None):
    parser = argparse.ArgumentParser(prog="pantallas", description=__doc__.split("\n\n")[0])
    parser.add_argument("steps", help="the steps file (YAML or JSON)")
    parser.add_argument("--out", help="output folder (default generated/pantallas/<work_item>/)")
    parser.add_argument("--browser", choices=BROWSERS, default="auto")
    args = parser.parse_args(argv)
    try:
        cfg = load_steps(args.steps)
    except StepsError as exc:
        print(f"pantallas: steps file: {exc}", file=sys.stderr)
        return 2
    out = Path(args.out) if args.out else Path.cwd() / "generated" / "pantallas" / cfg["work_item"]
    return run(cfg, out, args.browser)


if __name__ == "__main__":
    sys.exit(main())
