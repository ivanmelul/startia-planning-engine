"""The story of the decisions as HTML: the flow, the queues and a card per order with its candidate table."""
from __future__ import annotations

from html import escape
from typing import Dict, List, Sequence, Tuple

from planning.contract import Problem
from planning.explain import CandidateTrace, Decision, QueueItem, Trace

from .narrative import explain_decision
from .timefmt import hour_label

SHOWN_VALID = 8
SHOWN_REJECTED = 6

TEXT: Dict[str, Dict[str, str]] = {
    "es": {
        "flow1": "Ordenar la cola", "flow1d": "Clientes primero, por prioridad y fecha de despacho",
        "flow2": "Probar posiciones", "flow2d": "Cada línea que admite el formato × cada hueco; se simula la semana",
        "flow3": "Descartar", "flow3d": "Si termina después de su despacho o rompe una campaña",
        "flow4": "Elegir", "flow4d": "Mayor nivel de servicio; después reglas, línea y fin más temprano",
        "h_queues": "La cola de colocación",
        "q_initial": "Cola inicial (por despacho y prioridad)", "q_customers": "Clientes (por prioridad y despacho)",
        "q_replenishment": "Reposiciones (por prioridad y despacho)", "empty": "Vacía",
        "sv_priority": "prioridad %s", "sv_ship": "despacho %s",
        "out_placed": "Colocado", "out_unassigned": "Sin asignar", "out_rolled": "Pasado",
        "f_tried_one": "%d probada", "f_tried_many": "%d probadas", "f_rej_one": "%d descartada",
        "f_rej_many": "%d descartadas", "f_valid_one": "%d válida", "f_valid_many": "%d válidas", "f_win": "1 ganadora",
        "th_pos": "Línea · posición", "th_end": "Termina", "th_service": "Nivel de servicio", "th_ink": "Tinta",
        "th_tone": "Tono", "th_varnish": "Barniz", "th_category": "Categoría", "th_state": "Estado",
        "st_win": "Ganadora", "st_valid": "Válida (n.º %d)",
        "st_ship": "Descartada: terminaría %s y despacha %s", "st_campaign": "Descartada: %s rompe la campaña de %s",
        "more": "… y %d posiciones más",
        "note": "Nivel de servicio: el de la semana completa simulada con el pedido en esa posición. Al principio es "
                "bajo porque los pedidos que todavía no se colocaron cuentan como no cumplidos. Tinta, tono, barniz y "
                "categoría suman las violaciones de esa regla en toda la semana simulada: menos es mejor.",
    },
    "en": {
        "flow1": "Sort the queue", "flow1d": "Customers first, by priority and ship date",
        "flow2": "Try positions", "flow2d": "Every line that admits the format × every gap; the week is simulated",
        "flow3": "Discard", "flow3d": "If it finishes after its ship date or breaks a campaign",
        "flow4": "Choose", "flow4d": "Highest service level; then rules, line and earliest finish",
        "h_queues": "The placement queue",
        "q_initial": "Initial queue (by ship date and priority)", "q_customers": "Customers (by priority and ship date)",
        "q_replenishment": "Replenishments (by priority and ship date)", "empty": "Empty",
        "sv_priority": "priority %s", "sv_ship": "ships %s",
        "out_placed": "Placed", "out_unassigned": "Unassigned", "out_rolled": "Rolled",
        "f_tried_one": "%d tried", "f_tried_many": "%d tried", "f_rej_one": "%d discarded",
        "f_rej_many": "%d discarded", "f_valid_one": "%d valid", "f_valid_many": "%d valid", "f_win": "1 winner",
        "th_pos": "Line · position", "th_end": "Ends", "th_service": "Service level", "th_ink": "Ink",
        "th_tone": "Tone", "th_varnish": "Varnish", "th_category": "Category", "th_state": "Status",
        "st_win": "Winner", "st_valid": "Valid (no. %d)",
        "st_ship": "Discarded: would finish %s and ships %s", "st_campaign": "Discarded: %s breaks the campaign of %s",
        "more": "… and %d more positions",
        "note": "Service level: that of the whole simulated week with the order in that position. It starts low because "
                "orders not yet placed count as not met. Ink, tone, varnish and category add up that rule's "
                "violations over the whole simulated week: fewer is better.",
    },
}


def _t(lang: str) -> Dict[str, str]:
    if lang not in TEXT:
        raise ValueError("unknown language %r (use one of %s)" % (lang, ", ".join(sorted(TEXT))))
    return TEXT[lang]


def _e(value: object) -> str:
    return escape(str(value), quote=True)


def flow(lang: str = "es") -> str:
    t = _t(lang)
    steps = "".join('<div class="flow-step"><span class="n">%d</span><b>%s</b><span>%s</span></div>' % (
        i, t["flow%d" % i], t["flow%dd" % i]) for i in range(1, 5))
    return '<div class="flow">%s</div>' % steps


def _sort_values(values: Tuple[Tuple[str, object], ...], t: Dict[str, str], lang: str) -> str:
    out = []
    for name, value in values:
        out.append(t["sv_priority"] % value if name == "priority" else t["sv_ship"] % hour_label(float(value), lang))
    return " · ".join(out)


def _queue(title: str, items: Sequence[QueueItem], t: Dict[str, str], lang: str) -> str:
    if not items:
        return '<div class="queue-box"><h3>%s</h3><p class="mute">%s</p></div>' % (title, t["empty"])
    lis = "".join('<li><b>%s</b><span>%s</span></li>' % (_e(q.order_id), _sort_values(q.sort_values, t, lang))
                  for q in items)
    return '<div class="queue-box"><h3>%s</h3><ol class="queue">%s</ol></div>' % (title, lis)


def queues_section(trace: Trace, problem: Problem, lang: str = "es") -> str:
    t = _t(lang)
    named = dict(trace.queues)
    boxes = [_queue(t["q_initial"], trace.initial_queue, t, lang),
             _queue(t["q_customers"], named.get("customers", ()), t, lang),
             _queue(t["q_replenishment"], named.get("replenishment", ()), t, lang)]
    return '<div class="queues">%s</div>' % "".join(boxes)


def _plural(n: int, one: str, many: str) -> str:
    return (one if n == 1 else many) % n


def _funnel(d: Decision, t: Dict[str, str]) -> str:
    tried = len(d.candidates)
    rej = sum(1 for c in d.candidates if c.rejection is not None)
    valid = tried - rej
    chips = [_plural(tried, t["f_tried_one"], t["f_tried_many"]), _plural(rej, t["f_rej_one"], t["f_rej_many"]),
             _plural(valid, t["f_valid_one"], t["f_valid_many"])]
    if d.winner is not None:
        chips.append(t["f_win"])
    return '<div class="funnel">%s</div>' % '<span class="arrow">→</span>'.join('<span class="fchip">%s</span>' % c
                                                                              for c in chips)


def _state(d: Decision, i: int, c: CandidateTrace, t: Dict[str, str], lang: str) -> str:
    if c.rejection is None:
        return t["st_win"] if i == d.winner else t["st_valid"] % (d.ranking.index(i) + 1)
    r = c.rejection
    if r.kind == "ship_date":
        return t["st_ship"] % (hour_label(r.end, lang), hour_label(r.limit, lang))
    return t["st_campaign"] % (_e(r.order_id), _e(r.line_id))


def _candidates_table(d: Decision, t: Dict[str, str], lang: str) -> str:
    if not d.candidates:
        return ""
    ranked = list(d.ranking)
    rejected = [i for i, c in enumerate(d.candidates) if c.rejection is not None]
    shown = ranked[:SHOWN_VALID] + rejected[:SHOWN_REJECTED]
    rows = []
    for i in shown:
        c = d.candidates[i]
        css = "win" if i == d.winner else ("ok" if c.rejection is None else "rej")
        m = c.metrics
        rows.append('<tr class="cand %s"><td>%s · %d</td><td>%s</td><td>%.1f%%</td><td>%d</td><td>%d</td><td>%d</td>'
                    "<td>%d</td><td>%s</td></tr>" % (
                        css, _e(c.line_id), c.index + 1, hour_label(c.target_end, lang) if c.target_end is not None
                        else "—", c.service_level, m.get("ink_family", 0), m.get("tone", 0), m.get("varnish", 0),
                        m.get("category", 0), _state(d, i, c, t, lang)))
    left = len(d.candidates) - len(shown)
    if left > 0:
        rows.append('<tr><td colspan="8" class="mute">%s</td></tr>' % (t["more"] % left))
    head = "<tr>%s</tr>" % "".join("<th>%s</th>" % t[k] for k in (
        "th_pos", "th_end", "th_service", "th_ink", "th_tone", "th_varnish", "th_category", "th_state"))
    return '<div class="scroll"><table class="cands">%s%s</table></div><div class="legend">%s</div>' % (
        head, "".join(rows), t["note"])


def order_cards(trace: Trace, problem: Problem, lang: str = "es") -> str:
    t = _t(lang)
    out: List[str] = []
    for seq, d in enumerate(trace.decisions, 1):
        ex = explain_decision(d, problem, trace.rule_order, lang)
        steps = "".join("<li>%s</li>" % _e(s) for s in ex.steps)
        out.append(
            '<details class="why" id="why-%s"><summary><span class="seq">%d</span><b>%s</b>'
            '<span class="chip out-%s">%s</span><span class="headline">%s</span></summary>%s<ol class="steps">%s</ol>%s'
            "</details>" % (_e(d.order_id), seq, _e(d.order_id), d.outcome, t["out_" + d.outcome], _e(ex.headline),
                            _funnel(d, t), steps, _candidates_table(d, t, lang)))
    return "".join(out)
