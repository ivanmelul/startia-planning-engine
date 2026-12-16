"""Report v3 views: one order list in the real placement order, and the problems of the plan, explained.

Reads the problem, the plan, the evaluator's report and (optionally) the neutral trace; imports no engine.
"""
from __future__ import annotations

from html import escape
from typing import Dict, List, Mapping, Optional, Tuple

from planning.contract import InkSheet, Order, OrderType, Plan, Problem
from planning.evaluation import Report, Status
from planning.explain import Displacement, Trace

from .timefmt import hour_label

PALETTE_SIZE = 12

TEXT: Dict[str, Dict[str, str]] = {
    "es": {
        "list_note": "Este es el orden que importa: el motor coloca primero los pedidos de cliente (por prioridad y "
                     "después por despacho) y después las reposiciones. La cola inicial (por despacho) solo desempata.",
        "th_n": "#", "th_order": "Pedido", "th_type": "Tipo", "th_prio": "Prio", "th_format": "Formato",
        "th_sheet": "Ficha", "th_inks": "Tintas", "th_coat": "Capa", "th_varnish": "Barniz", "th_cat": "Categoría",
        "th_run": "Corrida (h)", "th_ship": "Despacho", "th_line": "Línea", "th_start": "Empieza", "th_end": "Termina",
        "th_slack": "Holgura (h)", "th_status": "Estado",
        "customer": "Cliente", "replenishment": "Reposición",
        "good": "Bien", "warn": "Atención", "critical": "Crítico", "rolled": "Pasado", "unassigned": "Sin asignar",
        "p_late": "Pedidos que terminan tarde", "p_late_item": "termina %s, despacho %s · %.1f h tarde",
        "p_late_who": "quedó tarde cuando %s se metió delante (paso %d)",
        "p_late_own": "ya se colocó tarde: era la única opción para el resto",
        "p_unassigned": "Pedidos sin asignar",
        "p_unassigned_item": "ninguna posición lo dejaba terminar a tiempo (despacho %s)",
        "p_rolled": "Reposiciones pasadas a la semana siguiente",
        "p_rolled_item": "no entraron esta semana: el motor las pasa a la siguiente",
        "p_after": "Corridas que terminan después de la semana",
        "p_after_note": "El motor de referencia no tiene límite de fin de semana: estas corridas terminan en la semana "
                        "siguiente aunque el pedido llegue a tiempo.",
        "p_after_item": "termina %s",
        "p_hard": "Restricciones duras",
        "p_hard_ok": "Sin problemas de restricciones duras: una corrida no se superpone con otra en su línea, cada "
                     "pedido está en una línea que admite su formato y ninguna corrida cae dentro de una parada.",
        "p_hard_bad": "El plan rompe restricciones que nunca deberían romperse:",
        "p_none": "Sin pedidos tarde, sin asignar ni pasados a la semana siguiente.",
        "see_card": "ver por qué",
    },
    "en": {
        "list_note": "This is the order that matters: the engine places customer orders first (by priority, then ship "
                     "date) and then replenishments. The initial queue (by ship date) only breaks ties.",
        "th_n": "#", "th_order": "Order", "th_type": "Type", "th_prio": "Prio", "th_format": "Format",
        "th_sheet": "Sheet", "th_inks": "Inks", "th_coat": "Coat", "th_varnish": "Varnish", "th_cat": "Category",
        "th_run": "Run (h)", "th_ship": "Ships", "th_line": "Line", "th_start": "Starts", "th_end": "Ends",
        "th_slack": "Slack (h)", "th_status": "Status",
        "customer": "Customer", "replenishment": "Replenishment",
        "good": "Good", "warn": "Attention", "critical": "Critical", "rolled": "Rolled", "unassigned": "Unassigned",
        "p_late": "Orders that finish late", "p_late_item": "ends %s, ships %s · %.1f h late",
        "p_late_who": "became late when %s went in front of it (step %d)",
        "p_late_own": "it was placed late already: it was the only option left",
        "p_unassigned": "Unassigned orders",
        "p_unassigned_item": "no position let it finish on time (ships %s)",
        "p_rolled": "Replenishments rolled to next week",
        "p_rolled_item": "they did not fit this week: the engine rolls them to the next",
        "p_after": "Runs that end after the week",
        "p_after_note": "The reference engine has no end-of-week limit: these runs end in the following week even "
                        "when the order is on time.",
        "p_after_item": "ends %s",
        "p_hard": "Hard constraints",
        "p_hard_ok": "No hard-constraint problems: a run does not overlap another on its line, every order is on a "
                     "line that admits its format and no run falls inside a downtime.",
        "p_hard_bad": "The plan breaks constraints that must never break:",
        "p_none": "No late, unassigned or rolled orders.",
        "see_card": "see why",
    },
}


def _t(lang: str) -> Dict[str, str]:
    if lang not in TEXT:
        raise ValueError("unknown language %r (use one of %s)" % (lang, ", ".join(sorted(TEXT))))
    return TEXT[lang]


def _e(value: object) -> str:
    return escape(str(value), quote=True)


def sheet_labels(problem: Problem, given: Optional[Mapping[InkSheet, str]] = None) -> Dict[InkSheet, str]:
    """Label each ink sheet the orders use: the caller's labels when given, else by first appearance."""
    labels: Dict[InkSheet, str] = {}
    for o in problem.orders:
        if o.ink_sheet is not None and o.ink_sheet not in labels:
            labels[o.ink_sheet] = given[o.ink_sheet] if given and o.ink_sheet in given else "S%d" % (len(labels) + 1)
    return labels


def sheet_class(problem: Problem, sheet: Optional[InkSheet]) -> str:
    """A stable colour class per ink sheet, by first appearance; 'sheet-none' without one."""
    if sheet is None:
        return "sheet-none"
    seen: List[InkSheet] = []
    for o in problem.orders:
        if o.ink_sheet is not None and o.ink_sheet not in seen:
            seen.append(o.ink_sheet)
    return "sheet-%d" % (seen.index(sheet) % PALETTE_SIZE)


def pushed_by(trace: Optional[Trace]) -> Dict[str, List[Tuple[int, str, Displacement]]]:
    """For each order, every later placement that pushed it: (step, who, displacement), in step order."""
    out: Dict[str, List[Tuple[int, str, Displacement]]] = {}
    if trace is None:
        return out
    for step, d in enumerate(trace.decisions, 1):
        for x in d.displaced:
            out.setdefault(x.order_id, []).append((step, d.order_id, x))
    return out


def _status_word(status: Status, t: Dict[str, str]) -> str:
    return t[status.value]


def _order_cells(o: Order, labels: Dict[InkSheet, str], problem: Problem, t: Dict[str, str], lang: str) -> str:
    kind = "customer" if o.type is OrderType.CUSTOMER else "replenishment"
    s = o.ink_sheet
    sheet = ('<span class="swatch %s"></span>%s' % (sheet_class(problem, s), _e(labels[s]))) if s else "—"
    cells = ['<span class="chip t-%s">%s</span>' % (kind, t[kind]),
             '<span class="chip prio prio-%s">%s</span>' % (o.priority.value, o.priority.value),
             '<span class="chip fmt fmt-%s">%s</span>' % (o.format.value, _e(o.format.value)), sheet,
             _e("/".join(s.inks)) if s else "—", _e(s.inner_coat) if s else "—", _e(s.outer_varnish) if s else "—",
             _e(s.category) if s else "—", "%.1f" % o.run_hours, hour_label(o.ship_hour, lang)]
    return "".join("<td>%s</td>" % c for c in cells)


def order_list(problem: Problem, plan: Plan, report: Report, trace: Optional[Trace], lang: str = "es",
               given_labels: Optional[Mapping[InkSheet, str]] = None) -> str:
    t = _t(lang)
    labels = sheet_labels(problem, given_labels)
    by_id = {o.id: o for o in problem.orders}
    order_ids = [d.order_id for d in trace.decisions] if trace is not None else [o.id for o in problem.orders]
    runs = {r.order_id: r for r in plan.runs}
    rolled = set(plan.rolled)
    head = "<tr>%s</tr>" % "".join("<th>%s</th>" % t[k] for k in (
        "th_n", "th_order", "th_type", "th_prio", "th_format", "th_sheet", "th_inks", "th_coat", "th_varnish",
        "th_cat", "th_run", "th_ship", "th_line", "th_start", "th_end", "th_slack", "th_status"))
    rows: List[str] = []
    for n, oid in enumerate(order_ids, 1):
        o = by_id[oid]
        name = '<a href="#why-%s">%s</a>' % (_e(oid), _e(oid)) if trace is not None else _e(oid)
        run = runs.get(oid)
        if run is not None:
            status = report.statuses[oid]
            result = "<td>%s</td><td>%s</td><td>%s</td><td>%.1f</td><td><span class=\"chip st-%s\">%s</span></td>" % (
                _e(run.line_id), hour_label(run.start, lang), hour_label(run.end, lang), o.ship_hour - run.end,
                status.value, _status_word(status, t))
        else:
            word, css = (t["rolled"], "rolled") if oid in rolled else (t["unassigned"], "critical")
            result = '<td colspan="4">—</td><td><span class="chip st-%s">%s</span></td>' % (css, word)
        rows.append('<tr class="ord fmt-%s t-%s" id="row-%s"><td>%d</td><td><b>%s</b></td>%s%s</tr>' % (
            o.format.value, o.type.value, _e(oid), n, name, _order_cells(o, labels, problem, t, lang), result))
    return '<p class="note-line">%s</p><div class="scroll"><table class="orders">%s%s</table></div>' % (
        t["list_note"], head, "".join(rows))


def _item(oid: str, text: str, linked: bool, t: Dict[str, str]) -> str:
    link = ' · <a href="#why-%s">%s</a>' % (_e(oid), t["see_card"]) if linked else ""
    return "<li><b>%s</b> · %s%s</li>" % (_e(oid), text, link)


def problems_panel(problem: Problem, plan: Plan, report: Report, trace: Optional[Trace], lang: str = "es") -> str:
    t = _t(lang)
    by_id = {o.id: o for o in problem.orders}
    linked = trace is not None
    pushes = pushed_by(trace)
    late = [r for r in plan.runs if r.order_id in by_id and r.end > by_id[r.order_id].ship_hour]
    blocks: List[str] = []

    if late:
        items = []
        for r in late:
            o = by_id[r.order_id]
            text = t["p_late_item"] % (hour_label(r.end, lang), hour_label(o.ship_hour, lang), r.end - o.ship_hour)
            culprit = next(((step, who) for step, who, x in pushes.get(r.order_id, []) if x.newly_late), None)
            if culprit is not None:
                text += " · " + t["p_late_who"] % (culprit[1], culprit[0])
            elif linked:
                text += " · " + t["p_late_own"]
            items.append(_item(r.order_id, text, linked, t))
        blocks.append('<div class="prob crit"><h3>%s</h3><ul>%s</ul></div>' % (t["p_late"], "".join(items)))
    if plan.unassigned:
        items = [_item(oid, t["p_unassigned_item"] % hour_label(by_id[oid].ship_hour, lang), linked, t)
                 for oid in plan.unassigned if oid in by_id]
        blocks.append('<div class="prob crit"><h3>%s</h3><ul>%s</ul></div>' % (t["p_unassigned"], "".join(items)))
    if plan.rolled:
        items = [_item(oid, t["p_rolled_item"], linked, t) for oid in plan.rolled]
        blocks.append('<div class="prob warn"><h3>%s</h3><ul>%s</ul></div>' % (t["p_rolled"], "".join(items)))
    if report.after_week:
        ends = {r.order_id: r.end for r in plan.runs}
        items = [_item(oid, t["p_after_item"] % hour_label(ends[oid], lang), linked, t) for oid in report.after_week]
        blocks.append('<div class="prob warn"><h3>%s</h3><p>%s</p><ul>%s</ul></div>' % (
            t["p_after"], t["p_after_note"], "".join(items)))
    if not (late or plan.unassigned or plan.rolled):
        blocks.append('<p class="ok">✓ %s</p>' % t["p_none"])
    if report.violations:
        blocks.append('<div class="prob crit"><h3>%s</h3><p>%s</p><ul>%s</ul></div>' % (
            t["p_hard"], t["p_hard_bad"], "".join("<li>%s</li>" % _e(v) for v in report.violations)))
    else:
        blocks.append('<p class="ok">✓ %s</p>' % t["p_hard_ok"])

    crit = len(late) + len(plan.unassigned)
    warn = len(plan.rolled) + len(report.after_week)
    badges = '<div class="badges"><span class="badge crit">%d</span><span class="badge warn">%d</span></div>' % (crit, warn)
    return badges + "".join(blocks)
