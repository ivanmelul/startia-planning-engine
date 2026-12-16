"""The timeline of report v3: zoom, colour by status / format / ink sheet, and the lost changeover time with its reason."""
import dataclasses

import pytest

from planning.contract import Block, BlockKind, Calendar, Format, Line, Priority, Problem
from planning.engines.greedy import GreedyEngine
from planning.evaluation import evaluate
from planning.synthetic import generate, scenarios
from planning.synthetic.generator import SHEETS, default_weights
from planning.ui import timeline
import factories as f

E = GreedyEngine()
STD = Format.STANDARD


def view(p, lang="es", traced=True):
    plan, trace = E.plan_with_trace(p)
    return timeline.timeline_view(p, plan, evaluate(p, plan), trace if traced else None, lang), plan, trace


def two_sheets():
    a = dataclasses.replace(f.order("A", hours=10, ship=30, priority=Priority.A), ink_sheet=SHEETS[0])
    b = dataclasses.replace(f.order("B", hours=10, ship=100, priority=Priority.A), ink_sheet=SHEETS[2])
    return Problem((a, b), (Line("L1", frozenset({STD})),), Calendar(), default_weights())


def test_three_zoom_levels_with_a_closer_one_by_default():
    html, _, _ = view(generate(seed=2))
    assert html.count('name="zoom"') == 3 and 'id="z2" name="zoom" checked' in html
    for z in ("z1", "z2", "z3"):
        assert '<label for="%s"' % z in html


def test_three_colour_modes_and_each_bar_carries_its_status_format_and_sheet():
    html, _, _ = view(generate(seed=2))
    assert html.count('name="colour"') == 3 and 'id="cm-status" name="colour" checked' in html
    assert 'class="bar status-good fmt-standard sheet-' in html or 'class="bar status-good fmt-' in html
    assert "fmt-sleek" in html and "fmt-large" in html and "sheet-0" in html


def test_every_changeover_of_the_plan_is_drawn_where_it_happens():
    html, plan, trace = view(scenarios.conflicting_pair())
    assert html.count('<div class="co') == len(trace.changeovers) == 1
    assert 'left:11.905%;width:0.298%' in html                 # 20.0 to 20.5 of 168 hours


def test_hovering_a_changeover_explains_why_with_each_part_and_the_two_values():
    html, _, _ = view(two_sheets())
    tip = html[html.index('<div class="co'):]
    tip = tip[:tip.index(">")]
    for needle in ("B → A", "55 min", "Base de cualquier cambio: +30", "1 estación de tinta cambia",
                   "I1/I2/I4 → I1/I2/I3", "+10", "Barniz: V2 → V1", "+15"):
        assert needle in tip, needle


def test_a_changeover_with_missing_ink_data_says_it_is_a_coarse_estimate():
    a = dataclasses.replace(f.order("A", hours=10, ship=30), ink_sheet=None)
    b = dataclasses.replace(f.order("B", hours=10, ship=100), ink_sheet=SHEETS[0])
    p = Problem((a, b), (Line("L1", frozenset({STD})),), Calendar(), default_weights())
    html, _, _ = view(p)
    assert "falta la ficha de tintas" in html


def test_the_changeover_list_gives_every_reason_without_hovering_and_the_total_lost_time():
    html, plan, trace = view(generate(seed=2))
    total = sum(c.minutes for c in trace.changeovers) / 60
    assert html.count('<tr class="corow">') == len(trace.changeovers)
    assert ("%.1f h" % total) in html and "Tiempo perdido en cambios" in html


def test_without_a_trace_the_timeline_still_draws_the_runs_but_no_changeovers():
    html, _, _ = view(generate(seed=2), traced=False)
    assert 'class="bar ' in html and '<div class="co' not in html and 'class="corow"' not in html


def test_downtime_is_still_drawn():
    p = dataclasses.replace(scenarios.conflicting_pair(),
                            calendar=Calendar(blocks=(Block("L1", 60.0, 66.0, BlockKind.PM),)))
    html, _, _ = view(p)
    assert 'class="block block-pm"' in html


def test_the_timeline_reads_in_english():
    html, _, _ = view(two_sheets(), "en")
    assert "Base (any changeover): +30" in html and "Varnish: V2 → V1" in html and "Colour by" in html


def test_ids_are_escaped_in_the_changeover_tips():
    a = dataclasses.replace(f.order("<i>a</i>", hours=10, ship=30), ink_sheet=SHEETS[0])
    b = dataclasses.replace(f.order("B", hours=10, ship=100), ink_sheet=SHEETS[0])
    p = Problem((a, b), (Line("L1", frozenset({STD})),), Calendar(), default_weights())
    html, _, _ = view(p)
    assert "<i>a</i>" not in html and "&lt;i&gt;a&lt;/i&gt;" in html


def test_each_changeover_is_drawn_once_on_its_own_line():
    html, plan, trace = view(generate(seed=2))
    assert html.count('<div class="co') == len(trace.changeovers)


def test_the_tip_says_the_weights_are_estimated_only_when_they_are():
    p = two_sheets()
    html, _, _ = view(p)
    assert "Pesos estimados, no medidos" in html
    exact = dataclasses.replace(p, weights=dataclasses.replace(p.weights, estimated=False))
    html2, _, _ = view(exact)
    assert "Pesos estimados, no medidos" not in html2


# ---- the explanation shows on hover and on tap, not only as the browser's slow native tooltip -----------------------

def test_changeovers_and_bars_carry_their_explanation_in_a_data_tip_and_can_take_focus():
    html, _, _ = view(two_sheets())
    co = html[html.index('<div class="co'):]
    co = co[:co.index(">")]
    assert 'data-tip="Cambio B → A · 55 min' in co and 'tabindex="0"' in co and " title=" not in co
    bar = html[html.index('<div class="bar '):]
    bar = bar[:bar.index(">")]
    assert 'data-tip="' in bar and " title=" not in bar
