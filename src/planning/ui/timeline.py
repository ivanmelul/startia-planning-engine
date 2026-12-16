"""The report's timeline: zoom, colour by status / format / ink sheet, and the lost changeover time with its reason.

Self-contained HTML and CSS (no script): zoom and colour mode are radio buttons the stylesheet reacts to. The
changeover blocks come from the optional trace; without one the runs are still drawn.
"""
from __future__ import annotations

from html import escape
from typing import Dict, List, Optional

from planning.contract import WEEK_HOURS, Order, Plan, Problem
from planning.evaluation import Report, Status
from planning.explain import ChangeoverTrace, Trace

from .timefmt import DAYS, hour_label
from .views import sheet_class

TEXT: Dict[str, Dict[str, str]] = {
    "es": {
        "zoom": "Zoom", "colour": "Colorear por", "c_status": "estado", "c_format": "formato", "c_sheet": "ficha de tintas",
        "head": "Cambio %s → %s · %g min (%s a %s)", "to": "a",
        "baseline": "Base de cualquier cambio: +%g",
        "ink_one": "%d estación de tinta cambia (%s → %s): +%g", "ink_many": "%d estaciones de tinta cambian (%s → %s): +%g",
        "inner_coat": "Capa interna: %s → %s: +%g", "varnish": "Barniz: %s → %s: +%g",
        "size": "Tamaño de lata: %s → %s: +%g", "category": "Categoría: %s → %s: +%g",
        "tone": "Tono oscuro → claro: no suma minutos, cuenta como violación de la regla de tono",
        "estimated_same_format": "Estimado grueso porque falta la ficha de tintas; mismo formato: +%g",
        "estimated_same_size": "Estimado grueso porque falta la ficha de tintas; cambia el formato pero no el tamaño de "
                               "lata: +%g",
        "estimated_other_size": "Estimado grueso porque falta la ficha de tintas; cambia el tamaño de lata: +%g",
        "est_weights": "Pesos estimados, no medidos",
        "lost": "Tiempo perdido en cambios: %.1f h en %d cambios",
        "th_line": "Línea", "th_change": "Cambio", "th_when": "Cuándo", "th_min": "Min", "th_why": "Por qué",
        "legend": "Pasá el mouse (o tocá) una barra o un cambio (la franja rayada entre dos pedidos) para ver el "
                  "detalle. Rayado: parada programada. Borde punteado: reposición. Deslizá hacia los costados para ver toda "
                  "la semana.",
        "lg_status": "Estado: verde bien · ámbar atención · rojo tarde.",
        "lg_format": "Formato:", "lg_sheet": "Ficha de tintas: cada color es una ficha.",
    },
    "en": {
        "zoom": "Zoom", "colour": "Colour by", "c_status": "status", "c_format": "format", "c_sheet": "ink sheet",
        "head": "Changeover %s → %s · %g min (%s to %s)", "to": "to",
        "baseline": "Base (any changeover): +%g",
        "ink_one": "%d ink station changes (%s → %s): +%g", "ink_many": "%d ink stations change (%s → %s): +%g",
        "inner_coat": "Inner coat: %s → %s: +%g", "varnish": "Varnish: %s → %s: +%g",
        "size": "Can size: %s → %s: +%g", "category": "Category: %s → %s: +%g",
        "tone": "Tone dark → light: adds no minutes, counts as a violation of the tone rule",
        "estimated_same_format": "Coarse estimate because the ink sheet is missing; same format: +%g",
        "estimated_same_size": "Coarse estimate because the ink sheet is missing; the format changes but not the can "
                               "size: +%g",
        "estimated_other_size": "Coarse estimate because the ink sheet is missing; the can size changes: +%g",
        "est_weights": "Estimated weights, not measured",
        "lost": "Time lost in changeovers: %.1f h in %d changeovers",
        "th_line": "Line", "th_change": "Changeover", "th_when": "When", "th_min": "Min", "th_why": "Why",
        "legend": "Hover (or tap) a bar or a changeover (the striped strip between two orders) to see the detail. Hatched: "
                  "planned downtime. Dashed edge: replenishment. Swipe sideways to see the whole week.",
        "lg_status": "Status: green good · amber attention · red late.",
        "lg_format": "Format:", "lg_sheet": "Ink sheet: each colour is one sheet.",
    },
}

ZOOMS = (("z1", "1×", False), ("z2", "3×", True), ("z3", "6×", False))
COLOURS = (("cm-status", "c_status", True), ("cm-format", "c_format", False), ("cm-sheet", "c_sheet", False))

TIMELINE_CSS = """
.tl input[type=radio]{position:absolute;opacity:0;pointer-events:none}
.tl-controls{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:0 0 8px}
.tl-controls span{color:var(--mute);font-size:.8rem;margin-left:6px}
.tl-controls label{cursor:pointer;border:1px solid var(--line);border-radius:999px;padding:2px 10px;font-size:.8rem;background:var(--card)}
#z1:checked~.tl-controls label[for=z1],#z2:checked~.tl-controls label[for=z2],#z3:checked~.tl-controls label[for=z3],
#cm-status:checked~.tl-controls label[for=cm-status],#cm-format:checked~.tl-controls label[for=cm-format],
#cm-sheet:checked~.tl-controls label[for=cm-sheet]{background:var(--accent);color:#fff;border-color:var(--accent)}
.tl .timeline{min-width:2700px}#z1:checked~.scroll .timeline{min-width:900px}#z3:checked~.scroll .timeline{min-width:5400px}
.tick.minor{color:var(--mute);opacity:.7;font-size:.65rem}#z1:checked~.scroll .tick.minor{display:none}
.co{position:absolute;top:1px;height:28px;min-width:3px;background:repeating-linear-gradient(90deg,#1b1f24,#1b1f24 2px,#6b7280 2px,#6b7280 4px);border-radius:2px;cursor:help;z-index:2;opacity:.85}
.co:hover,.co:focus{opacity:1;outline:2px solid var(--accent)}
.tipbox{position:fixed;z-index:100;display:none;max-width:440px;background:var(--card);color:var(--fg);border:1px solid var(--accent);border-radius:10px;padding:8px 11px;box-shadow:var(--shadow);font-size:.82rem;line-height:1.45;white-space:pre-line;pointer-events:none}
:root{--f-sleek:#0ea5e9;--f-standard:#8b5cf6;--f-large:#f97316}
#cm-format:checked~.scroll .bar.fmt-sleek{background:var(--f-sleek)}#cm-format:checked~.scroll .bar.fmt-standard{background:var(--f-standard)}
#cm-format:checked~.scroll .bar.fmt-large{background:var(--f-large)}
.sheet-0{--s:#e11d48}.sheet-1{--s:#2563eb}.sheet-2{--s:#16a34a}.sheet-3{--s:#d97706}.sheet-4{--s:#7c3aed}.sheet-5{--s:#0891b2}
.sheet-6{--s:#db2777}.sheet-7{--s:#65a30d}.sheet-8{--s:#9333ea}.sheet-9{--s:#ea580c}.sheet-10{--s:#0d9488}.sheet-11{--s:#4f46e5}.sheet-none{--s:#6b7280}
#cm-sheet:checked~.scroll .bar{background:var(--s)}
.swatch{display:inline-block;width:11px;height:11px;border-radius:3px;background:var(--s);margin-right:5px;vertical-align:-1px}
.fmtdot{display:inline-block;width:11px;height:11px;border-radius:50%;margin:0 4px 0 8px;vertical-align:-1px}
"""


def _t(lang: str) -> Dict[str, str]:
    if lang not in TEXT:
        raise ValueError("unknown language %r (use one of %s)" % (lang, ", ".join(sorted(TEXT))))
    return TEXT[lang]


def _e(value: object) -> str:
    return escape(str(value), quote=True)


def _pos(start: float, end: float) -> str:
    start = max(0.0, start)
    end = min(WEEK_HOURS, end)
    return "left:%.3f%%;width:%.3f%%" % (start / WEEK_HOURS * 100, max(0.0, end - start) / WEEK_HOURS * 100)


def why(c: ChangeoverTrace, before: Optional[Order], after: Optional[Order], t: Dict[str, str]) -> List[str]:
    """One line per part of the changeover, with the two values that differ when there are some."""
    a = before.ink_sheet if before is not None else None
    b = after.ink_sheet if after is not None else None
    lines: List[str] = []
    for key, count, minutes in c.parts:
        if key == "baseline":
            lines.append(t["baseline"] % minutes)
        elif key == "ink_family":
            lines.append(t["ink_one" if count == 1 else "ink_many"] % (
                count, "/".join(a.inks) if a else "?", "/".join(b.inks) if b else "?", minutes))
        elif key in ("inner_coat", "varnish", "category"):
            attr = {"inner_coat": "inner_coat", "varnish": "outer_varnish", "category": "category"}[key]
            lines.append(t[key] % (getattr(a, attr, "?"), getattr(b, attr, "?"), minutes))
        elif key == "size":
            lines.append(t["size"] % (before.format.value if before else "?", after.format.value if after else "?",
                                      minutes))
        elif key == "tone":
            lines.append(t["tone"])
        else:
            lines.append(t[key] % minutes)
    if c.estimated:
        lines.append(t["est_weights"])
    return lines


def timeline_view(problem: Problem, plan: Plan, report: Report, trace: Optional[Trace], lang: str = "es") -> str:
    t = _t(lang)
    orders = {o.id: o for o in problem.orders}
    days = DAYS[lang]
    ticks: List[str] = []
    for i in range(7):
        ticks.append('<div class="tick" style="left:%.3f%%">%s</div>' % (i * 100 / 7, days[i]))
        for h in (6, 12, 18):
            ticks.append('<div class="tick minor" style="left:%.3f%%">%02d</div>' % ((i * 24 + h) / WEEK_HOURS * 100, h))
    rows = ['<div class="ticks">%s</div>' % "".join(ticks)]
    changes = trace.changeovers if trace is not None else ()
    for line in problem.lines:
        parts: List[str] = []
        for blk in problem.calendar.blocks:
            if blk.line_id == line.id:
                parts.append('<div class="block block-%s" style="%s" data-tip="%s %s %s %s"></div>' % (
                    blk.kind.value, _pos(blk.start, blk.end), _e(blk.kind.value.upper()), hour_label(blk.start, lang),
                    t["to"], hour_label(blk.end, lang)))
        for run in sorted((x for x in plan.runs if x.line_id == line.id), key=lambda x: x.start):
            o = orders.get(run.order_id)
            status = report.statuses.get(run.order_id, Status.CRITICAL)
            fmt = o.format.value if o is not None else "unknown"
            kind = o.type.value if o is not None else "customer"
            sheet = sheet_class(problem, o.ink_sheet) if o is not None else "sheet-none"
            title = "%s · %s · %s %s %s" % (run.order_id, fmt, hour_label(run.start, lang), t["to"],
                                            hour_label(run.end, lang))
            parts.append('<div class="bar status-%s fmt-%s %s type-%s" style="%s" data-tip="%s" tabindex="0">%s</div>' % (
                status.value, fmt, sheet, kind, _pos(run.start, run.end), _e(title), _e(run.order_id)))
        for c in changes:
            if c.line_id == line.id:
                tip = [t["head"] % (c.before_id, c.after_id, c.minutes, hour_label(c.start, lang),
                                    hour_label(c.end, lang))]
                tip += ["· " + x for x in why(c, orders.get(c.before_id), orders.get(c.after_id), t)]
                text = _e("\n".join(tip))
                parts.append('<div class="co%s" style="%s" data-tip="%s" tabindex="0" aria-label="%s"></div>' % (
                    " est" if c.estimated else "", _pos(c.start, c.end), text, text))
        rows.append('<div class="row"><div class="rowname" title="%s">%s</div><div class="lane">%s</div></div>' % (
            _e("%s: %s" % (line.id, ", ".join(sorted(f.value for f in line.formats)))), _e(line.id), "".join(parts)))

    radios = "".join('<input type="radio" id="%s" name="zoom"%s>' % (z, " checked" if on else "") for z, _, on in ZOOMS)
    radios += "".join('<input type="radio" id="%s" name="colour"%s>' % (c, " checked" if on else "")
                      for c, _, on in COLOURS)
    controls = '<div class="tl-controls"><span>%s</span>%s<span>%s</span>%s</div>' % (
        t["zoom"], "".join('<label for="%s">%s</label>' % (z, lbl) for z, lbl, _ in ZOOMS),
        t["colour"], "".join('<label for="%s">%s</label>' % (c, t[k]) for c, k, _ in COLOURS))
    formats = "".join('<span class="fmtdot" style="background:var(--f-%s)"></span>%s' % (f, f)
                      for f in ("sleek", "standard", "large"))
    legend = '<div class="legend">%s<br>%s %s %s<br>%s</div>' % (
        t["legend"], t["lg_status"], t["lg_format"], formats, t["lg_sheet"])
    body = '<div class="tl">%s%s<div class="scroll"><div class="timeline">%s</div></div>%s%s</div>' % (
        radios, controls, "".join(rows), legend, _changeover_list(changes, orders, t, lang))
    return body


def _changeover_list(changes, orders, t: Dict[str, str], lang: str) -> str:
    if not changes:
        return ""
    rows = "".join('<tr class="corow"><td>%s</td><td>%s → %s</td><td>%s</td><td>%g</td><td>%s</td></tr>' % (
        _e(c.line_id), _e(c.before_id), _e(c.after_id), hour_label(c.start, lang), c.minutes,
        "<br>".join(_e(x) for x in why(c, orders.get(c.before_id), orders.get(c.after_id), t))) for c in changes)
    head = "<tr>%s</tr>" % "".join("<th>%s</th>" % t[k] for k in ("th_line", "th_change", "th_when", "th_min", "th_why"))
    total = sum(c.minutes for c in changes) / 60
    return '<details class="colist"><summary>%s</summary><div class="scroll"><table>%s%s</table></div></details>' % (
        t["lost"] % (total, len(changes)), head, rows)


# Shows the data-tip of what is under the mouse, or of what was tapped or focused, in a box that follows the pointer.
# Inline and dependency-free, so the page stays a single self-contained file.
TIP_SCRIPT = """<script>
(function(){
  var box=document.createElement('div');box.className='tipbox';document.body.appendChild(box);
  function place(x,y){var w=box.offsetWidth,h=box.offsetHeight,l=Math.min(x+14,window.innerWidth-w-8),t=y+16;
    if(t+h>window.innerHeight-8){t=y-h-12;} box.style.left=Math.max(8,l)+'px';box.style.top=Math.max(8,t)+'px';}
  function show(el,x,y){box.textContent=el.getAttribute('data-tip');box.style.display='block';place(x,y);}
  function hide(){box.style.display='none';}
  document.addEventListener('mouseover',function(e){var el=e.target.closest('[data-tip]');if(el){show(el,e.clientX,e.clientY);}else{hide();}});
  document.addEventListener('mousemove',function(e){if(box.style.display==='block'&&e.target.closest('[data-tip]')){place(e.clientX,e.clientY);}});
  document.addEventListener('click',function(e){var el=e.target.closest('[data-tip]');if(el){var r=el.getBoundingClientRect();show(el,r.left,r.bottom);}else{hide();}});
  document.addEventListener('focusin',function(e){var el=e.target.closest('[data-tip]');if(el){var r=el.getBoundingClientRect();show(el,r.left,r.bottom);}});
  window.addEventListener('scroll',hide,true);
})();
</script>"""
