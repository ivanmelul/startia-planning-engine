"""A decision of the trace told as the reasoning a person would follow, in English or Spanish.

Every number, id and time comes from the trace and the problem; only the connecting words live here. It knows
no engine: it reads the neutral record in ``planning.explain``.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

from planning.contract import Problem
from planning.explain import CandidateTrace, Decision

from .timefmt import hour_label

TEXT: Dict[str, Dict[str, str]] = {
    "es": {
        "q_customers": "cola de clientes", "q_replenishment": "cola de reposiciones",
        "s_queue": "Fue el n.º %d de la %s (se ordena por prioridad y después por fecha de despacho): "
                   "prioridad %s, despacho %s.",
        "s_lines_ok": "Líneas que admiten el formato %s: %s.", "s_lines_none": "Ninguna línea admite el formato %s.",
        "s_skipped": "Descartadas por formato: %s.", "skipped_one": "%s no admite el formato %s",
        "skipped_many": "%s no admiten el formato %s",
        "s_tried_one": "Se probó 1 posición y se simuló la semana completa para verla.",
        "s_tried_many": "Se probaron %d posiciones (cada hueco de cada línea elegible) y para cada una se simuló "
                        "la semana completa.",
        "s_tried_none": "No había ninguna línea donde probar.",
        "rej_one": "%d posición descartada", "rej_many": "%d posiciones descartadas",
        "rej_ship": "el pedido terminaría después de su despacho (por ejemplo, en %s posición %d terminaría %s y "
                    "despacha %s: %.1f h tarde)",
        "rej_campaign": "rompe una campaña (por ejemplo, en %s posición %d, %s quedaría en una campaña de otro formato)",
        "because": "porque", "all_because": "todas porque",
        "s_rejected": "%s: %s.", "s_rejected_none": "Ninguna posición se descartó.",
        "s_valid_one": "Quedó una única posición válida, así que esa fue la elegida.",
        "s_valid_many": "Quedaron %d posiciones válidas. Se elige con estos criterios, en este orden: 1) mayor nivel de "
                        "servicio; 2) menos violaciones de regla (%s); 3) quedarse en la misma línea; 4) terminar "
                        "antes; 5) si todo empata, la primera generada.",
        "s_none_unassigned": "Ninguna posición lo deja terminar a tiempo: queda sin asignar (sigue en la cola y el "
                             "motor no lo reintenta).",
        "s_none_rolled": "Ninguna posición lo deja terminar a tiempo y es una reposición: pasa a la semana siguiente.",
        "d_service": "Ganó %s porque su nivel de servicio es %.1f%% contra %.1f%% de la segunda mejor (%s)%s.",
        "d_service_hurt": ", que dejaría tarde a %s",
        "d_rule": "Las dos primeras empatan en nivel de servicio (%.1f%%). Las separa la regla «%s»: %d en %s contra "
                  "%d en la segunda mejor (%s).",
        "d_same_line": "Empatan en nivel de servicio y en reglas; gana %s porque el pedido ya estaba en esa línea.",
        "d_earliest": "Empatan en lo anterior; gana %s porque termina antes: %s contra %s.",
        "d_generation": "Empatan en todo, incluso en cuándo terminan; se queda la primera generada (%s) por el orden "
                        "de generación de líneas y posiciones.",
        "pos": "%s, posición %d",
        "e_none": "Efecto sobre otros: no retrasa a ningún otro pedido.", "e_some": "Efecto sobre otros: %s.",
        "e_item": "empuja a %s de terminar %s a %s", "e_late": " y queda tarde (despacho %s)",
        "e_ok": " (sigue a tiempo)", "e_already": " (ya estaba tarde)",
        "e_note": "Es el defecto conocido del motor de referencia: protege solo al pedido que está colocando y no "
                  "mira hacia adelante.",
        "h_placed": "→ %s · %s · termina %s", "h_unassigned": "→ Sin asignar", "h_rolled": "→ Pasado a la semana siguiente",
        "w_alone": "sola en la línea", "w_front": "al frente, antes de %s", "w_end": "al final, después de %s",
        "w_between": "entre %s y %s",
        "r_ink_family": "cambios de tinta (estaciones que cambian)", "r_tone": "tono (oscuro → claro)",
        "r_varnish": "barniz", "r_category": "categoría",
        "rs_ink_family": "tinta", "rs_tone": "tono", "rs_varnish": "barniz", "rs_category": "categoría",
    },
    "en": {
        "q_customers": "queue of customers", "q_replenishment": "queue of replenishments",
        "s_queue": "It was no. %d in the %s (sorted by priority, then by ship date): priority %s, ships %s.",
        "s_lines_ok": "Lines that admit the %s format: %s.", "s_lines_none": "No line admits the %s format.",
        "s_skipped": "Skipped for format: %s.", "skipped_one": "%s does not admit the %s format",
        "skipped_many": "%s do not admit the %s format",
        "s_tried_one": "1 position was tried and the whole week was simulated to see it.",
        "s_tried_many": "%d positions were tried (every gap of every eligible line) and the whole week was simulated "
                        "for each.",
        "s_tried_none": "There was no line to try.",
        "rej_one": "%d position discarded", "rej_many": "%d positions discarded",
        "rej_ship": "the order would finish after its ship date (for example, on %s position %d it would finish %s "
                    "and ships %s: %.1f h late)",
        "rej_campaign": "it breaks a campaign (for example, on %s position %d, %s would fall in a campaign of another "
                        "format)",
        "because": "because", "all_because": "all because",
        "s_rejected": "%s: %s.", "s_rejected_none": "No position was discarded.",
        "s_valid_one": "A single valid position remained, so that one was chosen.",
        "s_valid_many": "%d valid positions remained. They are chosen by these criteria, in this order: 1) highest "
                        "service level; 2) fewest rule violations (%s); 3) staying on the same line; 4) finishing "
                        "earlier; 5) if everything ties, the first one generated.",
        "s_none_unassigned": "No position lets it finish on time: it stays unassigned (it remains in the queue and the "
                             "engine does not retry it).",
        "s_none_rolled": "No position lets it finish on time and it is a replenishment: it rolls to next week.",
        "d_service": "%s won because its service level is %.1f%% against %.1f%% for the runner-up (%s)%s.",
        "d_service_hurt": ", which would make %s late",
        "d_rule": "The top two tie on service level (%.1f%%). The rule «%s» separates them: %d on %s against %d on the "
                  "runner-up (%s).",
        "d_same_line": "They tie on service level and rules; %s wins because the order was already on that line.",
        "d_earliest": "They tie on everything above; %s wins because it finishes earlier: %s against %s.",
        "d_generation": "They tie on everything, even on when they finish; the first one generated (%s) stays, by "
                        "generation order of lines and positions.",
        "pos": "%s, position %d",
        "e_none": "Effect on others: it does not delay any other order.", "e_some": "Effect on others: %s.",
        "e_item": "it pushes %s from finishing %s to %s", "e_late": " and it becomes late (ships %s)",
        "e_ok": " (still on time)", "e_already": " (it was already late)",
        "e_note": "This is the reference engine's known defect: it protects only the order it is placing and does not "
                  "look ahead.",
        "h_placed": "→ %s · %s · ends %s", "h_unassigned": "→ Unassigned", "h_rolled": "→ Rolled to next week",
        "w_alone": "alone on the line", "w_front": "at the front, before %s", "w_end": "at the end, after %s",
        "w_between": "between %s and %s",
        "r_ink_family": "ink changes (stations that change)", "r_tone": "tone (dark → light)",
        "r_varnish": "varnish", "r_category": "category",
        "rs_ink_family": "ink", "rs_tone": "tone", "rs_varnish": "varnish", "rs_category": "category",
    },
}


@dataclass(frozen=True)
class Explanation:
    headline: str
    steps: Tuple[str, ...]


def _t(lang: str) -> Dict[str, str]:
    if lang not in TEXT:
        raise ValueError("unknown language %r (use one of %s)" % (lang, ", ".join(sorted(TEXT))))
    return TEXT[lang]


def _where(c: CandidateTrace, t: Dict[str, str]) -> str:
    if c.after_id is None and c.before_id is None:
        return t["w_alone"]
    if c.after_id is None:
        return t["w_front"] % c.before_id
    if c.before_id is None:
        return t["w_end"] % c.after_id
    return t["w_between"] % (c.after_id, c.before_id)


def _pos(c: CandidateTrace, t: Dict[str, str]) -> str:
    return t["pos"] % (c.line_id, c.index + 1)


def _rejections(d: Decision, problem: Problem, t: Dict[str, str], lang: str) -> Optional[str]:
    rejected = [c for c in d.candidates if c.rejection is not None]
    if not rejected:
        return t["s_rejected_none"]
    ship = [c for c in rejected if c.rejection.kind == "ship_date"]
    camp = [c for c in rejected if c.rejection.kind == "campaign"]
    reasons: List[Tuple[int, str]] = []
    if ship:
        c = ship[0]
        reasons.append((len(ship), t["rej_ship"] % (c.line_id, c.index + 1, hour_label(c.rejection.end, lang),
                                                    hour_label(c.rejection.limit, lang),
                                                    c.rejection.end - c.rejection.limit)))
    if camp:
        c = camp[0]
        reasons.append((len(camp), t["rej_campaign"] % (c.line_id, c.index + 1, c.rejection.order_id)))
    if len(reasons) == 1:
        body = "%s %s" % (t["all_because"] if len(rejected) > 1 else t["because"], reasons[0][1])
    else:
        body = "; ".join("%d %s %s" % (n, t["because"], why) for n, why in reasons)
    head = (t["rej_one"] if len(rejected) == 1 else t["rej_many"]) % len(rejected)
    return t["s_rejected"] % (head, body)


def _decisive(d: Decision, rule_order: Sequence[str], t: Dict[str, str], lang: str) -> Optional[str]:
    if d.winner is None or d.runner_up is None:
        return None
    w, r = d.candidates[d.winner], d.candidates[d.runner_up]
    why = d.decisive or ""
    if why == "service_level":
        hurt = t["d_service_hurt"] % ", ".join(r.newly_late) if r.newly_late else ""
        return t["d_service"] % (_pos(w, t), w.service_level, r.service_level, _pos(r, t), hurt)
    if why.startswith("rule:"):
        key = why[5:]
        return t["d_rule"] % (w.service_level, t["r_" + key], w.metrics[key], _pos(w, t), r.metrics[key], _pos(r, t))
    if why == "same_line":
        return t["d_same_line"] % _pos(w, t)
    if why == "earliest_finish":
        return t["d_earliest"] % (_pos(w, t), hour_label(w.target_end, lang), hour_label(r.target_end, lang))
    return t["d_generation"] % _pos(w, t)


def _effect(d: Decision, t: Dict[str, str], lang: str) -> str:
    if not d.displaced:
        return t["e_none"]
    items: List[str] = []
    for x in d.displaced:
        item = t["e_item"] % (x.order_id, hour_label(x.old_end, lang), hour_label(x.new_end, lang))
        if x.newly_late:
            item += t["e_late"] % hour_label(x.ship_hour, lang)
        else:
            item += t["e_ok"] if x.new_end <= x.ship_hour else t["e_already"]
        items.append(item)
    text = t["e_some"] % "; ".join(items)
    return text + (" " + t["e_note"] if any(x.newly_late for x in d.displaced) else "")


def explain_decision(d: Decision, problem: Problem, rule_order: Sequence[str], lang: str = "es") -> Explanation:
    t = _t(lang)
    order = next(o for o in problem.orders if o.id == d.order_id)
    steps: List[str] = [t["s_queue"] % (d.queue_position, t["q_" + d.queue], order.priority.value,
                                         hour_label(order.ship_hour, lang))]
    admitted = [l.id for l in problem.lines if order.format in l.formats]
    steps.append(t["s_lines_ok"] % (order.format.value, ", ".join(admitted)) if admitted
                 else t["s_lines_none"] % order.format.value)
    if d.skipped_lines:
        names = [line for line, _ in d.skipped_lines]
        steps.append(t["s_skipped"] % (t["skipped_one" if len(names) == 1 else "skipped_many"]
                                       % (", ".join(names), order.format.value)))
    n = len(d.candidates)
    steps.append(t["s_tried_none"] if n == 0 else (t["s_tried_one"] if n == 1 else t["s_tried_many"] % n))
    if n:
        steps.append(_rejections(d, problem, t, lang))

    if d.winner is None:
        steps.append(t["s_none_rolled"] if d.outcome == "rolled" else t["s_none_unassigned"])
        return Explanation(t["h_rolled"] if d.outcome == "rolled" else t["h_unassigned"], tuple(steps))

    if len(d.ranking) == 1:
        steps.append(t["s_valid_one"])
    else:
        steps.append(t["s_valid_many"] % (len(d.ranking), " > ".join(t["rs_" + k] for k in rule_order)))
        steps.append(_decisive(d, rule_order, t, lang))
    steps.append(_effect(d, t, lang))
    w = d.candidates[d.winner]
    return Explanation(t["h_placed"] % (w.line_id, _where(w, t), hour_label(w.target_end, lang)), tuple(steps))
