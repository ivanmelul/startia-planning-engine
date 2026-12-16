"""The parts of the report that tell the story of the decisions: the flow, the queues and a card per order."""
import dataclasses

import pytest

from planning.contract import Format, Line, OrderType, Priority
from planning.engines.greedy import GreedyEngine
from planning.explain import CandidateTrace, Decision, Rejection, Trace
from planning.synthetic import generate, scenarios
from planning.synthetic.generator import SHEETS, default_weights
from planning.ui import cards
from planning.ui import render_report
import factories as f

E = GreedyEngine()


def traced(problem):
    plan, trace = E.plan_with_trace(problem)
    return plan, trace


# ---- the logic, with this week's numbers ----------------------------------------------------------------------------















# ---- the flow and the queues ------------------------------------------------------------------------------------------

def test_the_flow_has_four_numbered_steps():
    html = cards.flow("es")
    assert html.count('class="flow-step"') == 4 and "Ordenar la cola" in html and "Elegir" in html


def test_the_queues_are_listed_with_their_sort_values():
    p = scenarios.replenishment_vs_customer()
    _, t = traced(p)
    html = cards.queues_section(t, p, "es")
    assert "Cola inicial" in html and "Clientes" in html and "Reposiciones" in html
    assert "C1" in html and "R1" in html and "prioridad A" in html and "despacho Mar 06:00" in html


# ---- a card per order ----------------------------------------------------------------------------------------------------

def test_every_order_gets_a_card_with_its_headline_and_its_reasoning():
    p = scenarios.conflicting_pair()
    _, t = traced(p)
    html = cards.order_cards(t, p, "es")
    assert html.count('class="why"') == 2 and 'id="why-P1"' in html and 'id="why-P2"' in html
    assert "→ L1" in html and "Fue el n.º 1 de la cola de clientes" in html and "queda tarde" in html


def test_the_card_shows_the_funnel_from_positions_tried_to_the_winner():
    p = scenarios.conflicting_pair()
    _, t = traced(p)
    html = cards.order_cards(t, p, "es")
    assert "2 probadas" in html and "1 descartada" in html and "1 válida" in html


def test_the_candidate_table_lists_the_winner_first_and_explains_each_discard():
    p = scenarios.conflicting_pair()
    _, t = traced(p)
    html = cards.order_cards(t, p, "es")
    assert "Ganadora" in html and "Descartada" in html
    assert html.index("Ganadora") < html.index("Descartada")
    assert "terminaría Mar 16:30 y despacha Mar 06:00" in html


def test_the_table_has_the_rule_metrics_of_each_position():
    p = scenarios.conflicting_pair()
    _, t = traced(p)
    html = cards.order_cards(t, p, "es")
    for head in ("Línea · posición", "Termina", "Nivel de servicio", "Tinta", "Tono", "Barniz", "Categoría", "Estado"):
        assert head in html, head


def test_a_long_candidate_list_is_cut_and_says_how_many_are_left_out():
    def cand(i, ok):
        rej = None if ok else Rejection("ship_date", "T", "L1", 50.0, 40.0)
        return CandidateTrace("L1", i, None, None, 10.0, rej, 50.0, 1, 1,
                              {"ink_family": 0, "tone": 0, "varnish": 0, "category": 0}, False, ())
    items = tuple(cand(i, i < 10) for i in range(20))            # 10 valid, 10 discarded
    d = Decision("T", "customers", 1, "placed", (), items, tuple(range(10)), 0, 1, "generation_order", ())
    t = Trace("greedy", (), (), (d,), ("ink_family", "tone", "varnish", "category"))
    p = dataclasses.replace(scenarios.slack_problem(50.0), orders=(f.order("T", ship=100.0),))
    html = cards.order_cards(t, p, "es")
    assert "y 6 posiciones más" in html          # shows 8 valid and 6 discarded; 20 - 14 = 6 left out
    assert html.count("<tr class=\"cand") == 14


def test_ids_are_escaped_in_the_cards():
    p = dataclasses.replace(scenarios.conflicting_pair(),
                            orders=(f.order("<i>x</i>", hours=20, ship=24), f.order("P2", hours=20, ship=30)))
    _, t = traced(p)
    html = cards.order_cards(t, p, "es")
    assert "<i>x</i>" not in html and "&lt;i&gt;x&lt;/i&gt;" in html


def test_the_cards_read_in_english():
    p = scenarios.conflicting_pair()
    _, t = traced(p)
    html = cards.order_cards(t, p, "en")
    assert "Winner" in html and "Discarded" in html and "2 tried" in html


# ---- inside the report ------------------------------------------------------------------------------------------------------

def test_with_a_trace_the_report_gains_the_story_sections_and_a_navigation_bar():
    p = scenarios.conflicting_pair()
    plan, t = traced(p)
    html = render_report(p, plan, lang="es", trace=t)
    for anchor in ("resumen", "cola", "porque", "logica", "datos"):
        assert 'id="%s"' % anchor in html and 'href="#%s"' % anchor in html, anchor
    assert "Por qué quedó cada pedido ahí" in html and "Cómo decide el motor" in html


def test_without_a_trace_the_report_is_what_it_was_before():
    p = scenarios.conflicting_pair()
    plan, _ = traced(p)
    html = render_report(p, plan, lang="es")
    assert 'id="porque"' not in html and "Por qué quedó cada pedido ahí" not in html


def test_the_report_with_a_trace_is_still_self_contained():
    p = scenarios.conflicting_pair()
    plan, t = traced(p)
    html = render_report(p, plan, lang="es", trace=t).lower()
    for needle in ("http://", "https://", "<link", " src=", "@import", "url("):
        assert needle not in html


def test_the_candidate_table_explains_what_its_numbers_are():
    p = scenarios.conflicting_pair()
    _, t = traced(p)
    es = cards.order_cards(t, p, "es")
    assert "semana completa simulada" in es and "todavía no se colocaron cuentan como no cumplidos" in es
    assert "menos es mejor" in es
    en = cards.order_cards(t, p, "en")
    assert "whole simulated week" in en and "not yet placed count as not met" in en and "fewer is better" in en


def test_an_order_with_no_positions_has_no_table_and_so_no_note():
    p = scenarios.no_eligible_line()
    _, t = traced(p)
    assert "menos es mejor" not in cards.order_cards(t, p, "es")




# ---- exact wording, numbering and styling: what the first round of tests left loose -------------------------------------

def _q_problem():
    from planning.contract import Calendar, Problem
    mk = lambda i, p_: dataclasses.replace(f.order(i, hours=20, ship=24, priority=p_), ink_sheet=SHEETS[0])
    return Problem((mk("P1", Priority.A), mk("Q", Priority.C)),
                   (Line("L1", frozenset({Format.STANDARD})), Line("L2", frozenset({Format.STANDARD}))),
                   Calendar(), default_weights())


def _card(html, oid):
    start = html.index('id="why-%s"' % oid)
    end = html.find('<details class="why"', start + 1)
    return html[start:end if end != -1 else len(html)]






def test_a_card_without_a_cut_does_not_claim_positions_were_left_out():
    p = scenarios.conflicting_pair()
    _, t = traced(p)
    assert "posiciones más" not in cards.order_cards(t, p, "es")


def test_the_funnel_uses_the_singular_and_counts_zero():
    p = scenarios.conflicting_pair()
    _, t = traced(p)
    p1 = _card(cards.order_cards(t, p, "es"), "P1")
    assert ">1 probada<" in p1 and ">0 descartadas<" in p1 and ">1 válida<" in p1 and ">1 ganadora<" in p1


def test_an_unassigned_order_has_no_winner_chip_and_says_unassigned_in_its_chip():
    p = scenarios.infeasible_by_construction()
    _, t = traced(p)
    card = cards.order_cards(t, p, "es")
    assert ">1 ganadora<" not in card and 'out-unassigned">Sin asignar<' in card


def test_a_rolled_order_has_its_own_chip():
    from planning.contract import Calendar, Problem
    o = dataclasses.replace(f.order("R", fmt=Format.LARGE, ship=400), type=OrderType.REPLENISHMENT)
    p = Problem((o,), (Line("L1", frozenset({Format.STANDARD})),), Calendar(), default_weights())
    _, t = traced(p)
    assert 'out-rolled">Pasado<' in cards.order_cards(t, p, "es")


def test_the_runner_up_is_numbered_two_and_rows_are_styled_by_their_verdict():
    p = _q_problem()
    _, t = traced(p)
    card = _card(cards.order_cards(t, p, "es"), "Q")
    assert "Válida (n.º 2)" in card
    assert card.count('<tr class="cand win">') == 1 and card.count('<tr class="cand ok">') == 1
    assert card.count('<tr class="cand rej">') == 1
    assert card.index("cand win") < card.index("cand ok") < card.index("cand rej")      # winner, other valid, discarded


def test_cards_are_numbered_in_placement_order_starting_at_one():
    p = scenarios.conflicting_pair()
    _, t = traced(p)
    html = cards.order_cards(t, p, "es")
    assert '<span class="seq">1</span><b>P1</b>' in html and '<span class="seq">2</span><b>P2</b>' in html


def test_an_empty_queue_says_it_is_empty():
    p = scenarios.conflicting_pair()
    _, t = traced(p)
    assert "Vacía" in cards.queues_section(t, p, "es")                # there is no replenishment in this week


def test_the_hero_names_the_engine_the_trace_came_from_and_stays_generic_without_one():
    p = scenarios.conflicting_pair()
    plan, t = traced(p)
    assert "Motor de referencia (greedy) · datos sintéticos" in render_report(p, plan, lang="es", trace=t)
    assert "<p>Datos sintéticos</p>" in render_report(p, plan, lang="es")


def test_each_indicator_card_has_its_own_icon():
    from planning.ui import report
    p = scenarios.conflicting_pair()
    plan, _ = traced(p)
    html = render_report(p, plan, lang="es")
    assert len(set(report.ICONS)) == 5
    positions = [html.index(icon) for icon in report.ICONS]
    assert positions == sorted(positions)


def test_replenishment_bars_are_marked_and_the_lines_show_their_formats():
    p = scenarios.replenishment_vs_customer()
    plan, _ = traced(p)
    html = render_report(p, plan, lang="es")
    assert 'class="bar status-good type-replenishment"' in html and 'class="bar status-good type-customer"' in html
    assert 'title="L1: standard"' in html
    assert "Borde punteado: pedido de reposición." in html
    assert "Dashed edge: replenishment order." in render_report(p, plan, lang="en")
