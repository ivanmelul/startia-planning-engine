"""A plan as one self-contained HTML page: a timeline per line, the indicators, the order table and the input data.

Pure: a problem and a plan in, a string out. No network, no external assets, no engine. It opens by
double-click and reads on a phone (responsive, light and dark). Colour is never the only signal: every status
also appears as a word. Texts exist in English and Spanish; the changeover matrix needs the rule that computes
it, which the caller passes in (the report never imports an engine).
"""
from __future__ import annotations

from html import escape
from typing import Callable, Dict, List, Mapping, Optional

from planning.contract import WEEK_HOURS, InkSheet, OrderType, Plan, Problem
from planning.evaluation import Band, Report, Status, distance, evaluate, meets_baseline

DAYS = {"en": ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"), "es": ("Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom")}

TEXT: Dict[str, Dict[str, str]] = {
    "en": {
        "title": "Weekly production plan", "good": "Good", "warn": "Attention", "critical": "Critical", "rolled": "Rolled",
        "card_service": "Service level · %s", "card_ontime": "On time / counted",
        "card_status": "Good · %d attention · %d critical", "card_changeover": "Changeover time",
        "card_lines": "Lines running",
        "estimated_note": "Estimated: some inputs are guesses (changeover weights or missing ink data), "
                          "so changeover figures are approximate.",
        "h_timeline": "Timeline",
        "legend": "Bars: green good · amber attention (6 h of slack or less) · red late. Hatched: planned downtime. "
                  "Hover or tap a bar for its times. Swipe sideways to see the whole week.",
        "to": "to", "week_suffix": " (+%dw)", "ships": "ships",
        "h_constraints": "Hard constraints", "no_violations": "No hard-constraint violations.",
        "h_after_week": "Runs that end after the week", "h_unassigned": "Unassigned",
        "h_rolled": "Rolled to next week", "h_orders": "Orders",
        "th_order": "Order", "th_status": "Status", "th_line": "Line", "th_starts": "Starts", "th_ends": "Ends",
        "th_ships": "Ships", "th_slack": "Slack (h)",
        "h_reference": "Against the reference", "ref_moved": "Orders in a different place",
        "ref_service": "Service level, this plan vs the reference", "ref_meets": "Meets the baseline",
        "ref_fails": "Does not meet the baseline",
        "ref_explain": "Valid plan with a service level at least the reference's",
        "h_inputs": "Input data", "inputs_intro": "Everything below is what the engine received. It is invented data "
                                                  "with the shape of a real week, generated from a seed.",
        "h_input_orders": "Orders, in the order they were generated", "th_sku": "SKU", "th_type": "Type",
        "th_format": "Format", "th_pallets": "Pallets", "th_runh": "Run (h)", "th_prio": "Priority",
        "th_sheet": "Ink sheet", "type_customer": "Customer", "type_replenishment": "Replenishment",
        "h_lines": "Lines and downtime", "th_formats": "Formats", "th_stops": "Downtime", "th_campaign": "Campaign",
        "h_weights": "Changeover weights (minutes)", "w_baseline": "Base (any changeover)",
        "w_ink": "Per ink station that differs", "w_inner": "Inner coat differs", "w_varnish": "Outer varnish differs",
        "w_size": "Can size changes", "w_category": "Category changes", "w_rules": "Priority of the rules",
        "w_estimated": "These weights are estimated, not measured.", "w_measured": "These weights are measured.",
        "h_sheets": "Ink sheets", "th_inks": "Inks (by station)", "th_tone": "Tone", "th_inner": "Inner coat",
        "th_varnish": "Varnish", "th_category": "Category",
        "h_matrix": "Changeover matrix (minutes)",
        "matrix_note": "Row = the sheet that ends, column = the sheet that starts, same can size. Changing the can size "
                       "adds the size weight. It is computed by rule from the weights and the sheets; it is not a "
                       "stored table.",
        "h_guide": "How to read this screen",
        "guide": ("<b>Service level</b>: orders that finish on or before their ship date, divided by the orders counted "
                  "(scheduled plus unassigned; orders rolled to next week are left out). Green from 98%, amber from 95%, "
                  "red below.|"
                  "<b>Status of an order</b>: Good (more than 6 h of slack), Attention (6 h of slack or less), Critical "
                  "(late or unassigned).|"
                  "<b>Slack</b> = ship date minus the end of the run. Negative means late.|"
                  "<b>Hours</b> run from Monday 00:00 (hour 0) to Sunday 24:00 (hour 168). \"(+1w)\" means the run falls "
                  "in the following week.|"
                  "<b>Changeover time</b>: hours between two consecutive orders on a line (inks, varnish, size...). It is "
                  "computed from the matrix rule, not given as data.|"
                  "<b>Estimated</b>: the weights behind the changeovers are assumptions until they are measured.|"
                  "<b>Hatched bars</b>: planned downtime (maintenance or a format conversion).|"
                  "<b>The reference engine</b> places one order at a time and protects only the order it is placing, with "
                  "no look-ahead. That is why it can leave an earlier order late. It is the baseline on purpose.|"
                  "<b>Unassigned</b>: no position makes that order on time. <b>Rolled</b>: replenishment orders that did "
                  "not fit.|"
                  "<b>Data</b>: invented, with the shape of a real week. Nothing comes from a customer."),
    },
    "es": {
        "title": "Plan semanal de producción", "good": "Bien", "warn": "Atención", "critical": "Crítico", "rolled": "Pasado",
        "card_service": "Nivel de servicio · %s", "card_ontime": "A tiempo / contados",
        "card_status": "Bien · %d atención · %d críticos", "card_changeover": "Tiempo de cambios",
        "card_lines": "Líneas en marcha",
        "estimated_note": "Estimado: algunas entradas son supuestos (pesos de cambio o fichas de tinta faltantes), "
                          "por eso los tiempos de cambio son aproximados.",
        "h_timeline": "Línea de tiempo",
        "legend": "Barras: verde bien · ámbar atención (6 h de holgura o menos) · rojo tarde. Rayado: parada programada. "
                  "Pasá el mouse o tocá una barra para ver sus horarios. Deslizá hacia los costados para ver toda la semana.",
        "to": "a", "week_suffix": " (+%d sem)", "ships": "despacho",
        "h_constraints": "Restricciones duras", "no_violations": "Sin violaciones de restricciones duras.",
        "h_after_week": "Corridas que terminan después de la semana", "h_unassigned": "Sin asignar",
        "h_rolled": "Pasados a la semana siguiente", "h_orders": "Pedidos",
        "th_order": "Pedido", "th_status": "Estado", "th_line": "Línea", "th_starts": "Empieza", "th_ends": "Termina",
        "th_ships": "Despacho", "th_slack": "Holgura (h)",
        "h_reference": "Contra la referencia", "ref_moved": "Pedidos en otro lugar",
        "ref_service": "Nivel de servicio, este plan vs la referencia", "ref_meets": "Cumple la línea base",
        "ref_fails": "No cumple la línea base",
        "ref_explain": "Plan válido con un nivel de servicio al menos igual al de la referencia",
        "h_inputs": "Datos de entrada", "inputs_intro": "Todo lo de abajo es lo que recibió el motor. Son datos "
                                                      "inventados con la forma de una semana real, generados a partir "
                                                      "de una semilla.",
        "h_input_orders": "Pedidos, en el orden en que se generaron", "th_sku": "SKU", "th_type": "Tipo",
        "th_format": "Formato", "th_pallets": "Pallets", "th_runh": "Corrida (h)", "th_prio": "Prioridad",
        "th_sheet": "Ficha de tintas", "type_customer": "Cliente", "type_replenishment": "Reposición",
        "h_lines": "Líneas y paradas", "th_formats": "Formatos", "th_stops": "Paradas", "th_campaign": "Campaña",
        "h_weights": "Pesos de cambio (minutos)", "w_baseline": "Base (cualquier cambio)",
        "w_ink": "Por estación de tinta que cambia", "w_inner": "Cambia la capa interna",
        "w_varnish": "Cambia el barniz exterior", "w_size": "Cambia el tamaño de lata",
        "w_category": "Cambia la categoría", "w_rules": "Prioridad de las reglas",
        "w_estimated": "Estos pesos son estimados, no medidos.", "w_measured": "Estos pesos son medidos.",
        "h_sheets": "Fichas de tinta", "th_inks": "Tintas (por estación)", "th_tone": "Tono", "th_inner": "Capa interna",
        "th_varnish": "Barniz", "th_category": "Categoría",
        "h_matrix": "Matriz de cambios (minutos)",
        "matrix_note": "Fila = la ficha que termina, columna = la ficha que empieza, mismo tamaño de lata. Si cambia el "
                       "tamaño se suma el peso de tamaño. Se calcula por regla a partir de los pesos y las fichas; no "
                       "es una tabla guardada.",
        "h_guide": "Cómo leer esta pantalla",
        "guide": ("<b>Nivel de servicio</b>: pedidos que terminan en su fecha de despacho o antes, sobre los pedidos "
                  "contados (programados más sin asignar; los pasados a la semana siguiente no cuentan). Verde desde "
                  "98 %, ámbar desde 95 %, rojo por debajo.|"
                  "<b>Estado de un pedido</b>: Bien (más de 6 h de holgura), Atención (6 h de holgura o menos), Crítico "
                  "(tarde o sin asignar).|"
                  "<b>Holgura</b> = fecha de despacho menos el fin de la corrida. Negativa quiere decir tarde.|"
                  "<b>Las horas</b> van desde el lunes 00:00 (hora 0) hasta el domingo 24:00 (hora 168). «(+1 sem)» "
                  "quiere decir que la corrida cae en la semana siguiente.|"
                  "<b>Tiempo de cambios</b>: horas entre dos pedidos seguidos en una línea (tintas, barniz, tamaño...). "
                  "Se calcula con la regla de la matriz, no viene como dato.|"
                  "<b>Estimado</b>: los pesos detrás de los cambios son supuestos hasta que se midan.|"
                  "<b>Barras rayadas</b>: parada programada (mantenimiento o conversión de formato).|"
                  "<b>El motor de referencia</b> coloca un pedido por vez y protege solo al que está colocando, sin mirar "
                  "hacia adelante. Por eso puede dejar tarde a un pedido anterior. Es la línea base a propósito.|"
                  "<b>Sin asignar</b>: ninguna posición hace llegar a tiempo a ese pedido. <b>Pasado</b>: reposiciones "
                  "que no entraron.|"
                  "<b>Datos</b>: inventados, con la forma de una semana real. Nada viene de un cliente."),
    },
}

CSS = """
:root{--bg:#f6f7f9;--fg:#1b1f24;--mute:#5b6570;--card:#fff;--line:#d9dee4;--good:#1f8a4c;--warn:#b7791f;--crit:#c0392b;--block:#8a94a0}
@media (prefers-color-scheme: dark){:root{--bg:#14171a;--fg:#e8ecef;--mute:#9aa5b0;--card:#1d2226;--line:#2f373d;--good:#3fb27a;--warn:#e0a63b;--crit:#ef6b5b;--block:#6b7580}}
*{box-sizing:border-box}body{margin:0;padding:16px;background:var(--bg);color:var(--fg);font:15px/1.45 system-ui,sans-serif}
h1{font-size:1.3rem;margin:0 0 12px}h2{font-size:1.05rem;margin:22px 0 8px}h3{font-size:.95rem;margin:16px 0 6px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 12px}
.card b{display:block;font-size:1.5rem}.card span{color:var(--mute);font-size:.85rem}
.good{color:var(--good)}.warn{color:var(--warn)}.critical{color:var(--crit)}
.scroll{overflow-x:auto;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:8px}
.timeline{min-width:880px}.ticks,.row{position:relative;height:30px;margin-left:34px}.ticks{height:22px;color:var(--mute);font-size:.75rem}.lane{position:absolute;left:0;right:0;top:0;bottom:0}
.tick{position:absolute;top:0;border-left:1px solid var(--line);padding-left:4px;height:100%}
.row{margin:4px 0 4px 34px;border-top:1px solid var(--line)}.rowname{position:absolute;left:-34px;top:5px;font-weight:600;font-size:.8rem}
.bar,.block{position:absolute;top:3px;height:24px;border-radius:4px;overflow:hidden;font-size:.7rem;line-height:24px;padding:0 3px;white-space:nowrap;color:#fff}
.bar.status-good{background:var(--good)}.bar.status-warn{background:var(--warn)}.bar.status-critical{background:var(--crit)}
.block{background:repeating-linear-gradient(45deg,var(--block),var(--block) 4px,transparent 4px,transparent 8px);opacity:.7}
table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line)}
th,td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line);font-size:.85rem}th{color:var(--mute);font-weight:600}
.legend{color:var(--mute);font-size:.8rem;margin-top:6px}.note{background:var(--card);border-left:4px solid var(--warn);padding:8px 12px;border-radius:6px;margin:12px 0}
ul{margin:4px 0;padding-left:20px}details{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:8px 12px;margin:14px 0}
summary{cursor:pointer;font-weight:600}.mat td,.mat th{text-align:right}
"""


def _t(lang: str) -> Dict[str, str]:
    if lang not in TEXT:
        raise ValueError("unknown language %r (use one of %s)" % (lang, ", ".join(sorted(TEXT))))
    return TEXT[lang]


def hour_label(hour: float, lang: str = "en") -> str:
    """Hours from Monday 00:00 as a weekday and a clock time; the week ends at 'Sun 24:00'."""
    t, days = _t(lang), DAYS[lang]
    if hour == WEEK_HOURS:
        return "%s 24:00" % days[6]
    day = int(hour // 24)
    rem = hour - day * 24
    hh, mm = int(rem), int(round((rem - int(rem)) * 60))
    if mm == 60:
        hh, mm = hh + 1, 0
    if hh == 24:
        day, hh = day + 1, 0
    weeks = day // 7
    return "%s %02d:%02d%s" % (days[day % 7], hh, mm, t["week_suffix"] % weeks if weeks else "")


def _pos(start: float, end: float) -> str:
    start = max(0.0, start)
    end = min(WEEK_HOURS, end)
    return "left:%.3f%%;width:%.3f%%" % (start / WEEK_HOURS * 100, max(0.0, end - start) / WEEK_HOURS * 100)


def _e(value: object) -> str:
    return escape(str(value), quote=True)


def _cards(r: Report, t: Dict[str, str]) -> str:
    c = r.status_counts
    band = {Band.GOOD: "good", Band.WARN: "warn", Band.CRITICAL: "critical"}[r.band]
    items = [
        '<b class="%s">%.1f%%</b><span>%s</span>' % (band, r.service_level, t["card_service"] % t[band]),
        '<b>%d / %d</b><span>%s</span>' % (r.on_time, r.counted, t["card_ontime"]),
        '<b>%d</b><span>%s</span>' % (c[Status.GOOD], t["card_status"] % (c[Status.WARN], c[Status.CRITICAL])),
        '<b>%.1f h</b><span>%s</span>' % (r.changeover_hours, t["card_changeover"]),
        '<b>%d</b><span>%s</span>' % (r.lines_running, t["card_lines"]),
    ]
    return '<div class="cards">%s</div>' % "".join('<div class="card">%s</div>' % i for i in items)


def _status_word(status: Status, t: Dict[str, str]) -> str:
    return t[{Status.GOOD: "good", Status.WARN: "warn", Status.CRITICAL: "critical", Status.ROLLED: "rolled"}[status]]


def _timeline(problem: Problem, plan: Plan, r: Report, t: Dict[str, str], lang: str) -> str:
    orders = {o.id: o for o in problem.orders}
    ticks = "".join('<div class="tick" style="left:%.3f%%">%s</div>' % (i * 100 / 7, DAYS[lang][i]) for i in range(7))
    rows = ['<div class="ticks">%s</div>' % ticks]
    for line in problem.lines:
        parts: List[str] = []
        for b in problem.calendar.blocks:
            if b.line_id == line.id:
                parts.append('<div class="block block-%s" style="%s" title="%s %s %s %s"></div>' % (
                    b.kind.value, _pos(b.start, b.end), _e(b.kind.value.upper()), hour_label(b.start, lang),
                    t["to"], hour_label(b.end, lang)))
        for run in sorted((x for x in plan.runs if x.line_id == line.id), key=lambda x: x.start):
            o = orders.get(run.order_id)
            status = r.statuses.get(run.order_id, Status.CRITICAL)
            title = "%s · %s %s %s" % (run.order_id, hour_label(run.start, lang), t["to"], hour_label(run.end, lang))
            if o is not None:
                title += " · %s %s · %s" % (t["ships"], hour_label(o.ship_hour, lang), _status_word(status, t))
            parts.append('<div class="bar status-%s" style="%s" title="%s">%s</div>' % (
                status.value, _pos(run.start, run.end), _e(title), _e(run.order_id)))
        rows.append('<div class="row"><div class="rowname">%s</div><div class="lane">%s</div></div>' % (
            _e(line.id), "".join(parts)))
    return '<div class="scroll"><div class="timeline">%s</div></div><div class="legend">%s</div>' % (
        "".join(rows), t["legend"])


def _table(problem: Problem, plan: Plan, r: Report, t: Dict[str, str], lang: str) -> str:
    orders = {o.id: o for o in problem.orders}
    head = "<tr>%s</tr>" % "".join("<th>%s</th>" % t[k] for k in (
        "th_order", "th_status", "th_line", "th_starts", "th_ends", "th_ships", "th_slack"))
    rows: List[str] = []
    for run in sorted(plan.runs, key=lambda x: (x.line_id, x.start)):
        o = orders.get(run.order_id)
        if o is None:
            continue
        rows.append("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%.1f</td></tr>" % (
            _e(o.id), _status_word(r.statuses[o.id], t), _e(run.line_id), hour_label(run.start, lang),
            hour_label(run.end, lang), hour_label(o.ship_hour, lang), o.ship_hour - run.end))
    return '<div class="scroll"><table>%s%s</table></div>' % (head, "".join(rows))


def _id_list(title: str, ids) -> str:
    if not ids:
        return ""
    return "<h2>%s</h2><ul>%s</ul>" % (title, "".join("<li>%s</li>" % _e(i) for i in ids))


def _violations(r: Report, t: Dict[str, str]) -> str:
    if not r.violations:
        return "<h2>%s</h2><p>%s</p>" % (t["h_constraints"], t["no_violations"])
    return "<h2>%s</h2><ul>%s</ul>" % (t["h_constraints"], "".join("<li>%s</li>" % _e(v) for v in r.violations))


def _reference(problem: Problem, plan: Plan, reference: Plan, r: Report, t: Dict[str, str]) -> str:
    ref = evaluate(problem, reference)
    verdict = t["ref_meets"] if meets_baseline(r, ref) else t["ref_fails"]
    return ('<h2>%s</h2><div class="cards"><div class="card"><b>%.0f%%</b><span>%s</span></div>'
            '<div class="card"><b>%.1f%% vs %.1f%%</b><span>%s</span></div>'
            '<div class="card"><b>%s</b><span>%s</span></div></div>') % (
        t["h_reference"], distance(problem, plan, reference) * 100, t["ref_moved"], r.service_level,
        ref.service_level, t["ref_service"], verdict, t["ref_explain"])


def _simple_table(head: List[str], rows: List[List[str]], css: str = "") -> str:
    h = "<tr>%s</tr>" % "".join("<th>%s</th>" % c for c in head) if any(head) else ""
    body = "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % c for c in row) for row in rows)
    return '<div class="scroll"><table%s>%s%s</table></div>' % (' class="%s"' % css if css else "", h, body)


def _sheet_labels(problem: Problem, given: Optional[Mapping[InkSheet, str]]) -> Dict[InkSheet, str]:
    """Label each sheet the orders use: the caller's labels when given, else by first appearance."""
    labels: Dict[InkSheet, str] = {}
    for o in problem.orders:
        if o.ink_sheet is not None and o.ink_sheet not in labels:
            labels[o.ink_sheet] = given[o.ink_sheet] if given and o.ink_sheet in given else "S%d" % (len(labels) + 1)
    return labels


def _inputs(problem: Problem, t: Dict[str, str], lang: str,
            changeover_minutes: Optional[Callable[[InkSheet, InkSheet], float]],
            sheet_labels: Optional[Mapping[InkSheet, str]]) -> str:
    labels = _sheet_labels(problem, sheet_labels)
    out: List[str] = ["<h2>%s</h2><p>%s</p>" % (t["h_inputs"], t["inputs_intro"]),
                      "<h3>%s</h3>" % t["h_input_orders"]]
    out.append(_simple_table(
        [t[k] for k in ("th_order", "th_sku", "th_type", "th_format", "th_pallets", "th_runh", "th_ships", "th_prio",
                        "th_sheet")],
        [[_e(o.id), _e(o.sku), t["type_customer"] if o.type is OrderType.CUSTOMER else t["type_replenishment"],
          _e(o.format.value), "%d" % o.pallets, "%.1f" % o.run_hours, hour_label(o.ship_hour, lang),
          _e(o.priority.value), labels.get(o.ink_sheet, "—") if o.ink_sheet is not None else "—"]
         for o in problem.orders]))

    out.append("<h3>%s</h3>" % t["h_lines"])
    rows = []
    for line in problem.lines:
        stops = "; ".join("%s %s %s %s" % (b.kind.value.upper(), hour_label(b.start, lang), t["to"],
                                           hour_label(b.end, lang))
                          for b in problem.calendar.blocks if b.line_id == line.id)
        camp = "; ".join("%s: %s %s %s" % (c.format.value, hour_label(c.start, lang), t["to"], hour_label(c.end, lang))
                         for c in problem.calendar.campaigns if c.line_id == line.id)
        rows.append([_e(line.id), _e(", ".join(sorted(f.value for f in line.formats))), _e(stops or "—"),
                     _e(camp or "—")])
    out.append(_simple_table([t["th_line"], t["th_formats"], t["th_stops"], t["th_campaign"]], rows))

    w = problem.weights
    out.append("<h3>%s</h3>" % t["h_weights"])
    out.append(_simple_table(["", ""], [
        [t["w_baseline"], "%g" % w.baseline_min], [t["w_ink"], "%g" % w.ink_station_min],
        [t["w_inner"], "%g" % w.inner_coat_min], [t["w_varnish"], "%g" % w.varnish_min],
        [t["w_size"], "%g" % w.size_min], [t["w_category"], "%g" % w.category_min],
        [t["w_rules"], _e(" > ".join(w.rule_order))]]))
    out.append("<p>%s</p>" % (t["w_estimated"] if w.estimated else t["w_measured"]))

    if labels:
        out.append("<h3>%s</h3>" % t["h_sheets"])
        out.append(_simple_table(
            [t["th_sheet"], t["th_inks"], t["th_tone"], t["th_inner"], t["th_varnish"], t["th_category"]],
            [[label, _e("/".join(s.inks)), _e(s.tone.value), _e(s.inner_coat), _e(s.outer_varnish), _e(s.category)]
             for s, label in labels.items()]))
        if changeover_minutes is not None:
            out.append("<h3>%s</h3>" % t["h_matrix"])
            sheets = list(labels)
            out.append(_simple_table(
                [""] + list(labels.values()),
                [[labels[a]] + ["%.0f" % changeover_minutes(a, b) for b in sheets] for a in sheets], css="mat"))
            out.append('<div class="legend">%s</div>' % t["matrix_note"])
    return "".join(out)


def _guide(t: Dict[str, str]) -> str:
    items = "".join("<li>%s</li>" % i for i in t["guide"].split("|"))
    return "<details><summary>%s</summary><ul>%s</ul></details>" % (t["h_guide"], items)


def render_report(problem: Problem, plan: Plan, reference: Optional[Plan] = None, title: Optional[str] = None,
                  lang: str = "en", changeover_minutes: Optional[Callable[[InkSheet, InkSheet], float]] = None,
                  sheet_labels: Optional[Mapping[InkSheet, str]] = None) -> str:
    t = _t(lang)
    title = title or t["title"]
    r = evaluate(problem, plan)
    parts: List[str] = [_cards(r, t), _guide(t)]
    if r.changeover_estimated:
        parts.append('<div class="note">%s</div>' % t["estimated_note"])
    parts += ["<h2>%s</h2>" % t["h_timeline"], _timeline(problem, plan, r, t, lang)]
    if reference is not None:
        parts.append(_reference(problem, plan, reference, r, t))
    parts += [_violations(r, t), _id_list(t["h_after_week"], r.after_week), _id_list(t["h_unassigned"], plan.unassigned),
              _id_list(t["h_rolled"], plan.rolled), "<h2>%s</h2>" % t["h_orders"], _table(problem, plan, r, t, lang),
              _inputs(problem, t, lang, changeover_minutes, sheet_labels)]
    return ('<!doctype html><html lang="%s"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            "<title>%s</title><style>%s</style></head><body><h1>%s</h1>%s</body></html>") % (
        lang, _e(title), CSS, _e(title), "".join(parts))
