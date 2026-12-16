"""Report v3 views: one order list in the real placement order, the problems of the plan, cards with the final place."""
import dataclasses

import pytest

from planning.contract import Calendar, Format, Line, OrderType, Plan, Priority, Problem, Run
from planning.engines.greedy import GreedyEngine
from planning.evaluation import evaluate
from planning.synthetic import generate, scenarios
from planning.synthetic.generator import SHEETS, default_weights
from planning.ui import cards, views
import factories as f

E = GreedyEngine()
STD, SLEEK, LARGE = Format.STANDARD, Format.SLEEK, Format.LARGE


def run_all(p):
    plan, trace = E.plan_with_trace(p)
    return plan, trace, evaluate(p, plan)


def week2():
    return run_all(generate(seed=2)) + (generate(seed=2),)


# ---- one list, in the order that really matters (S7, S8, S2) ---------------------------------------------------------

def test_the_list_follows_the_placement_order_customers_then_replenishments():
    plan, trace, rep, p = week2()
    html = views.order_list(p, plan, rep, trace, "es")
    ids = [d.order_id for d in trace.decisions]
    positions = [html.index('id="row-%s"' % oid) for oid in ids]
    assert positions == sorted(positions)
    assert html.count('<tr class="ord ') == len(p.orders)


def test_each_row_carries_type_priority_format_ink_sheet_varnish_coat_and_category():
    plan, trace, rep, p = week2()
    html = views.order_list(p, plan, rep, trace, "es")
    o = next(x for x in p.orders if x.type is OrderType.REPLENISHMENT and x.ink_sheet is not None)
    row = html[html.index('id="row-%s"' % o.id):]
    row = row[:row.index("</tr>")]
    for needle in ("Reposición", "prio-%s" % o.priority.value, "fmt-%s" % o.format.value, o.format.value,
                   o.ink_sheet.outer_varnish, o.ink_sheet.inner_coat, o.ink_sheet.category, "/".join(o.ink_sheet.inks)):
        assert needle in row, needle


def test_rows_are_coloured_by_format_and_the_ink_sheet_has_a_swatch():
    plan, trace, rep, p = week2()
    html = views.order_list(p, plan, rep, trace, "es")
    assert 'class="ord fmt-sleek' in html and 'class="ord fmt-standard' in html and 'class="ord fmt-large' in html
    assert 'class="swatch sheet-' in html


def test_each_row_shows_the_result_and_links_to_its_card():
    plan, trace, rep, p = week2()
    html = views.order_list(p, plan, rep, trace, "es")
    row = html[html.index('id="row-O019"'):]
    row = row[:row.index("</tr>")]
    assert "L6" in row and "Mié 06:02 (+1 sem)" in row and "-152.0" in row and "Crítico" in row
    assert 'href="#why-O019"' in row


def test_an_unassigned_order_says_so_in_the_list():
    plan, trace, rep, p = week2()
    row = views.order_list(p, plan, rep, trace, "es")
    row = row[row.index('id="row-O018"'):]
    assert "Sin asignar" in row[:row.index("</tr>")]


def test_the_list_explains_which_order_matters_in_one_line():
    plan, trace, rep, p = week2()
    html = views.order_list(p, plan, rep, trace, "es")
    assert "primero los pedidos de cliente" in html and "solo desempata" in html


def test_without_a_trace_the_list_keeps_the_problem_order():
    p = generate(seed=2)
    plan = E.plan(p)
    html = views.order_list(p, plan, evaluate(p, plan), None, "es")
    positions = [html.index('id="row-%s"' % o.id) for o in p.orders]
    assert positions == sorted(positions)


def test_the_list_reads_in_english():
    plan, trace, rep, p = week2()
    html = views.order_list(p, plan, rep, trace, "en")
    assert "Replenishment" in html and "customer orders first" in html


# ---- the problems of the plan, explained (S6) --------------------------------------------------------------------------

def test_late_orders_are_explained_with_their_numbers_and_who_made_them_late():
    plan, trace, rep, p = week2()
    html = views.problems_panel(p, plan, rep, trace, "es")
    assert "O019" in html and "152.0 h tarde" in html and "Mié 22:00" in html
    assert "quedó tarde cuando O013 se metió delante" in html
    assert 'href="#why-O019"' in html


def test_unassigned_orders_are_explained_and_linked():
    plan, trace, rep, p = week2()
    html = views.problems_panel(p, plan, rep, trace, "es")
    assert "O018" in html and "ninguna posición lo dejaba terminar a tiempo" in html and 'href="#why-O018"' in html


def test_runs_after_the_week_are_explained():
    plan, trace, rep, p = week2()
    html = views.problems_panel(p, plan, rep, trace, "es")
    assert "no tiene límite de fin de semana" in html and "O012" in html


def test_a_clean_plan_says_what_was_checked_instead_of_an_empty_heading():
    p = scenarios.slack_problem(20.0)
    plan, trace, rep = run_all(p)
    html = views.problems_panel(p, plan, rep, trace, "es")
    assert "Sin problemas" in html and "no se superpone" in html


def test_hard_constraint_breaches_are_listed_when_there_are_some():
    p = Problem((f.order("A"), f.order("B")), (Line("L1", frozenset({STD})),), Calendar(), default_weights())
    bad = Plan(runs=(Run("A", "L1", 0, 10), Run("B", "L1", 5, 15)), changeovers=(), unassigned=(), rolled=())
    html = views.problems_panel(p, bad, evaluate(p, bad), None, "es")
    assert "overlap: " in html


def test_the_problem_counts_are_shown_as_badges():
    plan, trace, rep, p = week2()
    html = views.problems_panel(p, plan, rep, trace, "es")
    assert 'class="badge crit">2<' in html          # two critical orders: one late, one unassigned


# ---- the card follows the order after it was placed (S9) ------------------------------------------------------------------

def test_the_card_headline_shows_the_final_place_not_the_moment_it_was_placed():
    plan, trace, rep, p = week2()
    html = cards.order_cards(trace, p, "es", plan=plan, report=rep)
    card = html[html.index('id="why-O019"'):]
    card = card[:card.index("</summary>")]
    assert "Mié 06:02 (+1 sem)" in card and "Crítico" in card and "Lun 10:40" not in card


def test_the_card_lists_every_order_that_pushed_it_and_marks_when_it_became_late():
    plan, trace, rep, p = week2()
    html = cards.order_cards(trace, p, "es", plan=plan, report=rep)
    card = html[html.index('id="why-O019"'):html.index('id="why-', html.index('id="why-O019"') + 5)]
    for who in ("O021", "O013", "O006", "O012", "O020", "O016", "O008"):
        assert who in card, who
    assert card.count('class="pushed late"') == 1 and "Después de colocarse" in card
    assert "Al colocarse" in card and "Lun 10:40" in card


def test_an_order_nobody_moved_says_so():
    p = scenarios.slack_problem(20.0)
    plan, trace, rep = run_all(p)
    html = cards.order_cards(trace, p, "es", plan=plan, report=rep)
    assert "Nadie la movió después" in html


def test_cards_still_work_without_the_plan():
    plan, trace, rep, p = week2()
    assert 'id="why-O019"' in cards.order_cards(trace, p, "es")


# ---- what the first mutation round left loose ---------------------------------------------------------------------

def test_a_rolled_replenishment_says_rolled_in_the_list():
    o = dataclasses.replace(f.order("R", fmt=LARGE, ship=400), type=OrderType.REPLENISHMENT)
    p = Problem((o,), (Line("L1", frozenset({STD})),), Calendar(), default_weights())
    plan, trace, rep = run_all(p)
    row = views.order_list(p, plan, rep, trace, "es")
    assert 'class="chip st-rolled">Pasado<' in row and "Sin asignar" not in row


def test_different_ink_sheets_get_different_colours_and_the_same_sheet_the_same_one():
    a = dataclasses.replace(f.order("A"), ink_sheet=SHEETS[0])
    b = dataclasses.replace(f.order("B"), ink_sheet=SHEETS[1])
    c = dataclasses.replace(f.order("C"), ink_sheet=SHEETS[0])
    p = Problem((a, b, c), (Line("L1", frozenset({STD})),), Calendar(), default_weights())
    assert views.sheet_class(p, SHEETS[0]) == "sheet-0" and views.sheet_class(p, SHEETS[1]) == "sheet-1"
    assert views.sheet_class(p, None) == "sheet-none"


def test_the_hours_late_are_positive_and_follow_the_ship_date():
    plan, trace, rep, p = week2()
    assert "despacho Mié 22:00 · 152.0 h tarde" in views.problems_panel(p, plan, rep, trace, "es")


def test_the_card_says_the_final_position_in_its_line():
    plan, trace, rep, p = week2()
    html = cards.order_cards(trace, p, "es", plan=plan, report=rep)
    card = html[html.index('id="why-O019"'):]
    assert "posición 8 de 8" in card[:card.index("</summary>")]
