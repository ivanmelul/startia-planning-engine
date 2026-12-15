"""A plan as one self-contained HTML page: a timeline per line, the indicators and the order table.

Pure: a problem and a plan in, a string out. No network, no external assets, no engine. It opens by
double-click and reads on a phone (responsive, light and dark). Colour is never the only signal: every status
also appears as a word.
"""
from __future__ import annotations

from html import escape
from typing import Dict, List, Optional

from planning.contract import WEEK_HOURS, Plan, Problem
from planning.evaluation import Band, Report, Status, distance, evaluate, meets_baseline, order_status

DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
STATUS_WORD = {Status.GOOD: "Good", Status.WARN: "Attention", Status.CRITICAL: "Critical", Status.ROLLED: "Rolled"}
BAND_WORD = {Band.GOOD: "Good", Band.WARN: "Attention", Band.CRITICAL: "Critical"}

CSS = """
:root{--bg:#f6f7f9;--fg:#1b1f24;--mute:#5b6570;--card:#fff;--line:#d9dee4;--good:#1f8a4c;--warn:#b7791f;--crit:#c0392b;--block:#8a94a0}
@media (prefers-color-scheme: dark){:root{--bg:#14171a;--fg:#e8ecef;--mute:#9aa5b0;--card:#1d2226;--line:#2f373d;--good:#3fb27a;--warn:#e0a63b;--crit:#ef6b5b;--block:#6b7580}}
*{box-sizing:border-box}body{margin:0;padding:16px;background:var(--bg);color:var(--fg);font:15px/1.45 system-ui,sans-serif}
h1{font-size:1.3rem;margin:0 0 12px}h2{font-size:1.05rem;margin:22px 0 8px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 12px}
.card b{display:block;font-size:1.5rem}.card span{color:var(--mute);font-size:.85rem}
.good{color:var(--good)}.warn{color:var(--warn)}.critical{color:var(--crit)}
.scroll{overflow-x:auto;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:8px}
.timeline{min-width:880px}.ticks,.row{position:relative;height:30px;margin-left:34px}.ticks{height:22px;color:var(--mute);font-size:.75rem}.lane{position:absolute;left:0;right:0;top:0;bottom:0}
.tick{position:absolute;top:0;border-left:1px solid var(--line);padding-left:4px;height:100%}
.row{margin:4px 0;border-top:1px solid var(--line)}.rowname{position:absolute;left:-34px;top:5px;font-weight:600;font-size:.8rem}
.bar,.block{position:absolute;top:3px;height:24px;border-radius:4px;overflow:hidden;font-size:.7rem;line-height:24px;padding:0 3px;white-space:nowrap;color:#fff}
.bar.status-good{background:var(--good)}.bar.status-warn{background:var(--warn)}.bar.status-critical{background:var(--crit)}
.block{background:repeating-linear-gradient(45deg,var(--block),var(--block) 4px,transparent 4px,transparent 8px);opacity:.7}
table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line)}
th,td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line);font-size:.85rem}th{color:var(--mute);font-weight:600}
.legend{color:var(--mute);font-size:.8rem;margin-top:6px}.note{background:var(--card);border-left:4px solid var(--warn);padding:8px 12px;border-radius:6px;margin:12px 0}
ul{margin:4px 0;padding-left:20px}
"""


def hour_label(hour: float) -> str:
    """Hours from Monday 00:00 as a weekday and a clock time; the week ends at 'Sun 24:00'."""
    if hour == WEEK_HOURS:
        return "Sun 24:00"
    day = int(hour // 24)
    rem = hour - day * 24
    hh, mm = int(rem), int(round((rem - int(rem)) * 60))
    if mm == 60:
        hh, mm = hh + 1, 0
    if hh == 24:
        day, hh = day + 1, 0
    weeks = day // 7
    return "%s %02d:%02d%s" % (DAYS[day % 7], hh, mm, " (+%dw)" % weeks if weeks else "")


def _pos(start: float, end: float) -> str:
    start = max(0.0, start)
    end = min(WEEK_HOURS, end)
    return "left:%.3f%%;width:%.3f%%" % (start / WEEK_HOURS * 100, max(0.0, end - start) / WEEK_HOURS * 100)


def _e(value: object) -> str:
    return escape(str(value), quote=True)


def _cards(r: Report) -> str:
    c = r.status_counts
    items = [
        ('<b class="%s">%.1f%%</b><span>Service level · %s</span>' % (r.band.value if r.band is not Band.WARN else "warn",
                                                                     r.service_level, BAND_WORD[r.band])),
        '<b>%d / %d</b><span>On time / counted</span>' % (r.on_time, r.counted),
        '<b>%d</b><span>Good · %d attention · %d critical</span>' % (c[Status.GOOD], c[Status.WARN], c[Status.CRITICAL]),
        '<b>%.1f h</b><span>Changeover time</span>' % r.changeover_hours,
        '<b>%d</b><span>Lines running</span>' % r.lines_running,
    ]
    return '<div class="cards">%s</div>' % "".join('<div class="card">%s</div>' % i for i in items)


def _timeline(problem: Problem, plan: Plan, r: Report) -> str:
    orders = {o.id: o for o in problem.orders}
    ticks = "".join('<div class="tick" style="left:%.3f%%">%s</div>' % (i * 100 / 7, DAYS[i]) for i in range(7))
    rows = ['<div class="ticks">%s</div>' % ticks]
    for line in problem.lines:
        parts = []
        for b in problem.calendar.blocks:
            if b.line_id == line.id:
                parts.append('<div class="block block-%s" style="%s" title="%s %s to %s"></div>' % (
                    b.kind.value, _pos(b.start, b.end), _e(b.kind.value.upper()), hour_label(b.start), hour_label(b.end)))
        for run in sorted((x for x in plan.runs if x.line_id == line.id), key=lambda x: x.start):
            o = orders.get(run.order_id)
            status = r.statuses.get(run.order_id, Status.CRITICAL)
            title = "%s · %s to %s" % (run.order_id, hour_label(run.start), hour_label(run.end))
            if o is not None:
                title += " · ships %s · %s" % (hour_label(o.ship_hour), STATUS_WORD[status])
            parts.append('<div class="bar status-%s" style="%s" title="%s">%s</div>' % (
                status.value, _pos(run.start, run.end), _e(title), _e(run.order_id)))
        rows.append('<div class="row"><div class="rowname">%s</div><div class="lane">%s</div></div>' % (
            _e(line.id), "".join(parts)))
    legend = ('<div class="legend">Bars: green good · amber attention (6 h of slack or less) · red late. '
              'Hatched: planned downtime. Hover or tap a bar for its times. Swipe sideways to see the whole week.</div>')
    return '<div class="scroll"><div class="timeline">%s</div></div>%s' % ("".join(rows), legend)


def _table(problem: Problem, plan: Plan, r: Report) -> str:
    orders = {o.id: o for o in problem.orders}
    head = "<tr><th>Order</th><th>Status</th><th>Line</th><th>Starts</th><th>Ends</th><th>Ships</th><th>Slack (h)</th></tr>"
    rows: List[str] = []
    for run in sorted(plan.runs, key=lambda x: (x.line_id, x.start)):
        o = orders.get(run.order_id)
        if o is None:
            continue
        rows.append("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%.1f</td></tr>" % (
            _e(o.id), STATUS_WORD[r.statuses[o.id]], _e(run.line_id), hour_label(run.start), hour_label(run.end),
            hour_label(o.ship_hour), o.ship_hour - run.end))
    return '<div class="scroll"><table>%s%s</table></div>' % (head, "".join(rows))


def _id_list(title: str, ids) -> str:
    if not ids:
        return ""
    return "<h2>%s</h2><ul>%s</ul>" % (title, "".join("<li>%s</li>" % _e(i) for i in ids))


def _violations(r: Report) -> str:
    if not r.violations:
        return "<h2>Hard constraints</h2><p>No hard-constraint violations.</p>"
    return "<h2>Hard constraints</h2><ul>%s</ul>" % "".join("<li>%s</li>" % _e(v) for v in r.violations)


def _reference(problem: Problem, plan: Plan, reference: Plan, r: Report) -> str:
    ref = evaluate(problem, reference)
    verdict = "Meets the baseline" if meets_baseline(r, ref) else "Does not meet the baseline"
    return ("<h2>Against the reference</h2><div class=\"cards\"><div class=\"card\"><b>%.0f%%</b><span>Orders in a different place</span></div>"
            "<div class=\"card\"><b>%.1f%% vs %.1f%%</b><span>Service level, this plan vs the reference</span></div>"
            "<div class=\"card\"><b>%s</b><span>Valid plan with a service level at least the reference's</span></div></div>") % (
        distance(problem, plan, reference) * 100, r.service_level, ref.service_level, verdict)


def render_report(problem: Problem, plan: Plan, reference: Optional[Plan] = None,
                  title: str = "Weekly production plan") -> str:
    r = evaluate(problem, plan)
    parts: List[str] = [_cards(r)]
    if r.changeover_estimated:
        parts.append('<div class="note">Estimated: some inputs are guesses (changeover weights or missing ink data), '
                     "so changeover figures are approximate.</div>")
    parts += ["<h2>Timeline</h2>", _timeline(problem, plan, r)]
    if reference is not None:
        parts.append(_reference(problem, plan, reference, r))
    parts += [_violations(r), _id_list("Runs that end after the week", r.after_week),
              _id_list("Unassigned", plan.unassigned), _id_list("Rolled to next week", plan.rolled),
              "<h2>Orders</h2>", _table(problem, plan, r)]
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            "<title>%s</title><style>%s</style></head><body><h1>%s</h1>%s</body></html>") % (
        _e(title), CSS, _e(title), "".join(parts))
