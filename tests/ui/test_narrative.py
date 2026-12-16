"""A decision of the trace, told as the reasoning a person would follow. Numbers come from the trace, not from prose."""
import dataclasses
import pathlib

import pytest

from planning.contract import Format, Line, OrderType, Priority
from planning.engines.greedy import GreedyEngine
from planning.explain import CandidateTrace, Decision, Displacement, Rejection
from planning.synthetic import generate, scenarios
from planning.synthetic.generator import SHEETS
from planning.ui import narrative
from planning.ui.narrative import explain_decision
import factories as f

E = GreedyEngine()
RULES = ("ink_family", "tone", "varnish", "category")


def run_trace(problem):
    plan, trace = E.plan_with_trace(problem)
    return trace


def explain(problem, trace, oid, lang="es"):
    d = next(x for x in trace.decisions if x.order_id == oid)
    return explain_decision(d, problem, trace.rule_order, lang)


def text(expl):
    return expl.headline + "\n" + "\n".join(expl.steps)


# ---- a real decision, told in Spanish ---------------------------------------------------------------------------------

def test_the_first_order_says_where_it_stands_in_the_queue_and_that_it_had_one_option():
    p = scenarios.conflicting_pair()
    ex = explain(p, run_trace(p), "P1")
    t = text(ex)
    assert "n.º 1" in t and "cola de clientes" in t and "prioridad A" in t and "Mar 00:00" in t
    assert "una única posición válida" in t
    assert ex.headline.startswith("→ L1") and "sola en la línea" in ex.headline and "Lun 20:00" in ex.headline


def test_a_rejected_position_is_explained_with_the_two_dates_that_prove_it():
    p = scenarios.conflicting_pair()
    t = text(explain(p, run_trace(p), "P2"))
    assert "1 posición descartada" in t and "Mar 16:30" in t and "Mar 06:00" in t     # ends at 40.5, ships at 30


def test_the_effect_on_other_orders_names_who_becomes_late():
    p = scenarios.conflicting_pair()
    t = text(explain(p, run_trace(p), "P2"))
    assert "P1" in t and "queda tarde" in t and "protege solo" in t


def test_an_order_that_hurts_nobody_says_so():
    p = scenarios.conflicting_pair()
    assert "no retrasa a ningún otro pedido" in text(explain(p, run_trace(p), "P1")).lower()


def test_an_unassigned_order_says_that_no_position_made_its_date():
    p = scenarios.infeasible_by_construction()
    ex = explain(p, run_trace(p), "X1")
    assert ex.headline == "→ Sin asignar" and "ninguna posición" in text(ex).lower()


def test_a_line_that_does_not_admit_the_format_is_reported_as_skipped():
    p = scenarios.no_eligible_line()
    t = text(explain(p, run_trace(p), "N1"))
    assert "L1" in t and "no admite" in t and "large" in t


def test_a_rolled_replenishment_says_it_goes_to_next_week():
    import dataclasses as dc
    from planning.contract import Calendar, Problem
    from planning.synthetic.generator import default_weights
    o = dc.replace(f.order("R", fmt=Format.LARGE, ship=400), type=OrderType.REPLENISHMENT)
    p = Problem((o,), (Line("L1", frozenset({Format.STANDARD})),), Calendar(), default_weights())
    ex = explain(p, run_trace(p), "R")
    assert ex.headline == "→ Pasado a la semana siguiente" and "cola de reposiciones" in text(ex)


def test_a_campaign_rejection_names_the_order_and_the_line():
    p = scenarios.campaign_mismatch()
    t = text(explain(p, run_trace(p), "M1"))
    assert "campaña" in t and "M1" in t and "L5" in t


def test_a_service_level_win_shows_both_percentages_and_who_the_runner_up_would_hurt():
    import dataclasses as dc
    from planning.contract import Calendar, Problem
    from planning.synthetic.generator import default_weights
    mk = lambda i, p_: dc.replace(f.order(i, hours=20, ship=24, priority=p_), ink_sheet=SHEETS[0])
    p = Problem((mk("P1", Priority.A), mk("Q", Priority.C)),
                (Line("L1", frozenset({Format.STANDARD})), Line("L2", frozenset({Format.STANDARD}))),
                Calendar(), default_weights())
    t = text(explain(p, run_trace(p), "Q"))
    assert "nivel de servicio" in t and "66.7" in t and "33.3" in t and "P1" in t


def test_two_identical_lines_are_settled_by_generation_order():
    import dataclasses as dc
    from planning.contract import Calendar, Problem
    from planning.synthetic.generator import default_weights
    p = Problem((dc.replace(f.order("X"), ink_sheet=SHEETS[0]),),
                (Line("L1", frozenset({Format.STANDARD})), Line("L2", frozenset({Format.STANDARD}))),
                Calendar(), default_weights())
    t = text(explain(p, run_trace(p), "X"))
    assert "orden de generación" in t and "L1" in t


# ---- the criteria that real runs rarely hit, with hand-made decisions ------------------------------------------------

def cand(line, idx, rate, metrics=None, same=False, end=10.0, after=None, before=None, late=()):
    m = {"ink_family": 0, "tone": 0, "varnish": 0, "category": 0}
    m.update(metrics or {})
    return CandidateTrace(line, idx, after, before, end, None, rate, 1, 1, m, same, tuple(late))


def made(winner, runner, decisive):
    return Decision("T", "customers", 1, "placed", (), (winner, runner), (0, 1), 0, 1, decisive, ())


def problem_with_target():
    return dataclasses.replace(scenarios.slack_problem(50.0), orders=(f.order("T", ship=100.0),))


@pytest.mark.parametrize("decisive,metrics_w,metrics_r,needle", [
    ("rule:ink_family", {"ink_family": 0}, {"ink_family": 3}, "cambios de tinta"),
    ("rule:tone", {"tone": 0}, {"tone": 1}, "tono"),
    ("rule:varnish", {"varnish": 0}, {"varnish": 1}, "barniz"),
    ("rule:category", {"category": 0}, {"category": 1}, "categoría")])
def test_a_rule_that_breaks_a_tie_is_named_with_both_values(decisive, metrics_w, metrics_r, needle):
    d = made(cand("L1", 0, 50.0, metrics_w), cand("L1", 1, 50.0, metrics_r), decisive)
    t = text(explain_decision(d, problem_with_target(), RULES, "es"))
    assert "empatan en nivel de servicio" in t and needle in t


def test_the_same_line_criterion_says_the_order_was_already_there():
    d = made(cand("L1", 0, 50.0, same=True), cand("L2", 0, 50.0), "same_line")
    assert "ya estaba en esa línea" in text(explain_decision(d, problem_with_target(), RULES, "es"))


def test_the_earliest_finish_criterion_shows_both_finishing_times():
    d = made(cand("L1", 0, 50.0, end=9.0), cand("L1", 1, 50.0, end=20.0), "earliest_finish")
    t = text(explain_decision(d, problem_with_target(), RULES, "es"))
    assert "termina antes" in t and "Lun 09:00" in t and "Lun 20:00" in t


def test_the_position_is_described_by_its_neighbours():
    cases = [(cand("L1", 0, 50.0), "sola en la línea"), (cand("L1", 0, 50.0, before="B"), "al frente, antes de B"),
             (cand("L1", 1, 50.0, after="A"), "al final, después de A"),
             (cand("L1", 1, 50.0, after="A", before="B"), "entre A y B")]
    for winner, phrase in cases:
        d = Decision("T", "customers", 1, "placed", (), (winner,), (0,), 0, None, "only_option", ())
        assert phrase in explain_decision(d, problem_with_target(), RULES, "es").headline


# ---- English and form -----------------------------------------------------------------------------------------------

def test_the_same_decision_reads_in_english():
    p = scenarios.conflicting_pair()
    ex = explain(p, run_trace(p), "P2", "en")
    t = text(ex)
    assert "queue of customers" in t and "1 position discarded" in t and "becomes late" in t
    assert ex.headline.startswith("→ L1")


def test_both_languages_define_the_same_texts():
    assert set(narrative.TEXT["es"]) == set(narrative.TEXT["en"])


def test_an_unknown_language_is_rejected():
    p = scenarios.conflicting_pair()
    with pytest.raises(ValueError, match="language"):
        explain(p, run_trace(p), "P1", "fr")


@pytest.mark.parametrize("seed", [1, 2, 3])
@pytest.mark.parametrize("lang", ["es", "en"])
def test_every_decision_of_a_generated_week_can_be_told(seed, lang):
    p = generate(seed=seed)
    trace = run_trace(p)
    for d in trace.decisions:
        ex = explain_decision(d, p, trace.rule_order, lang)
        assert ex.headline.startswith("→") and len(ex.steps) >= 3 and all(s.strip() for s in ex.steps)


def test_the_narrative_does_not_import_any_engine():
    src = (pathlib.Path(__file__).resolve().parents[2] / "src" / "planning" / "ui" / "narrative.py").read_text()
    assert "engines" not in src and "greedy" not in src


def test_a_single_discard_reads_without_repeating_the_count_and_a_uniform_batch_says_all():
    p = scenarios.conflicting_pair()
    one = text(explain(p, run_trace(p), "P2"))
    assert "1 posición descartada: porque el pedido terminaría después de su despacho" in one
    big = generate(seed=2)
    t = text(explain(big, run_trace(big), "O018"))
    assert "6 posiciones descartadas: todas porque el pedido terminaría después de su despacho" in t


def test_discards_of_two_kinds_are_counted_separately():
    ship = CandidateTrace("L1", 0, None, None, 40.0, Rejection("ship_date", "T", "L1", 40.0, 30.0), 0.0, 0, 1,
                          {}, False, ())
    camp = CandidateTrace("L5", 1, None, None, 10.0, Rejection("campaign", "X", "L5"), 0.0, 0, 1, {}, False, ())
    d = Decision("T", "customers", 1, "unassigned", (), (ship, camp), (), None, None, None, ())
    t = text(explain_decision(d, problem_with_target(), RULES, "es"))
    assert "2 posiciones descartadas: 1 porque el pedido terminaría" in t and "; 1 porque rompe una campaña" in t


def test_several_lines_that_do_not_admit_the_format_are_listed_once_in_the_plural():
    import dataclasses as dc
    from planning.contract import Calendar, Problem
    from planning.synthetic.generator import default_weights
    p = Problem((f.order("N", fmt=Format.LARGE),), tuple(Line(i, frozenset({Format.STANDARD})) for i in ("L1", "L2")),
                Calendar(), default_weights())
    t = text(explain(p, run_trace(p), "N"))
    assert "L1, L2 no admiten el formato large" in t


def test_a_discarded_position_says_how_many_hours_late_it_would_be():
    p = scenarios.conflicting_pair()
    assert "10.5 h tarde" in text(explain(p, run_trace(p), "P2"))                 # ends at 40.5, ships at 30
    assert "10.5 h late" in text(explain(p, run_trace(p), "P2", "en"))


# ---- the exact numbers and wording the first version left loose --------------------------------------------------------

def test_the_first_order_counts_its_single_position_and_says_nothing_was_discarded():
    p = scenarios.conflicting_pair()
    t = text(explain(p, run_trace(p), "P1"))
    assert "Se probó 1 posición" in t and "Ninguna posición se descartó." in t


def test_the_second_order_counts_two_positions_and_names_the_discarded_one_with_its_lateness():
    p = scenarios.conflicting_pair()
    t = text(explain(p, run_trace(p), "P2"))
    assert "Se probaron 2 posiciones" in t
    assert "en L1 posición 2 terminaría Mar 16:30 y despacha Mar 06:00: 10.5 h tarde" in t
    assert "empuja a P1 de terminar Lun 20:00 a Mar 16:30 y queda tarde (despacho Mar 00:00)" in t


def test_an_order_with_no_line_to_try_says_so_and_does_not_claim_a_discard():
    p = scenarios.no_eligible_line()
    t = text(explain(p, run_trace(p), "N1"))
    assert "No había ninguna línea donde probar." in t and "Ninguna línea admite el formato large." in t
    assert "Ninguna posición se descartó." not in t


def test_only_the_lines_that_admit_the_format_are_listed_as_admitting_it():
    big = generate(seed=2)
    assert "Líneas que admiten el formato large: L5, L6." in text(explain(big, run_trace(big), "O019"))


def test_a_rolled_replenishment_explains_the_roll():
    import dataclasses as dc
    from planning.contract import Calendar, Problem
    from planning.synthetic.generator import default_weights
    o = dc.replace(f.order("R", fmt=Format.LARGE, ship=400), type=OrderType.REPLENISHMENT)
    p = Problem((o,), (Line("L1", frozenset({Format.STANDARD})),), Calendar(), default_weights())
    assert "pasa a la semana siguiente" in text(explain(p, run_trace(p), "R"))


def test_the_rule_priority_is_listed_in_the_configured_order():
    big = generate(seed=2)
    assert "tinta > tono > barniz > categoría" in text(explain(big, run_trace(big), "O014"))


def test_an_order_pushed_further_when_already_late_and_one_that_stays_on_time_are_told_apart():
    p = dataclasses.replace(scenarios.conflicting_pair(),
                            orders=scenarios.conflicting_pair().orders + (f.order("R", hours=5, ship=100, priority=Priority.C),))
    t = text(explain(p, run_trace(p), "R"))
    assert "empuja a P1 de terminar Mar 16:30 a Mar 22:00 (ya estaba tarde)" in t
    assert "empuja a P2 de terminar Lun 20:00 a Mar 01:30 (sigue a tiempo)" in t
    assert "protege solo" not in t                       # nobody became newly late, so no note about the defect


def test_the_values_in_a_rule_tie_break_and_an_earliest_finish_are_in_the_right_places():
    d = made(cand("L1", 0, 50.0, {"ink_family": 0}), cand("L1", 1, 50.0, {"ink_family": 3}), "rule:ink_family")
    assert "0 en L1, posición 1 contra 3 en la segunda mejor (L1, posición 2)" in \
        text(explain_decision(d, problem_with_target(), RULES, "es"))
    e = made(cand("L1", 0, 50.0, end=9.0), cand("L1", 1, 50.0, end=20.0), "earliest_finish")
    assert "Lun 09:00 contra Lun 20:00" in text(explain_decision(e, problem_with_target(), RULES, "es"))


def test_positions_are_numbered_from_one():
    d = made(cand("L2", 0, 66.7), cand("L1", 0, 33.3), "service_level")
    assert "Ganó L2, posición 1" in text(explain_decision(d, problem_with_target(), RULES, "es"))
