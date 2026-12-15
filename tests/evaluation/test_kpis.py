"""The evaluator judges a problem and a plan; it never runs an engine. Plans here are built by hand."""
import dataclasses
import pathlib

import pytest

from planning.contract import (
    Block, BlockKind, Calendar, Changeover, Format, Line, OrderType, Plan, Priority, Problem, Run,
)
from planning.evaluation import (
    Band, Status, distance, evaluate, meets_baseline, order_status, service_band, validate,
)
from planning.synthetic.generator import default_weights
import factories as f

STD = Format.STANDARD


def mk(orders, blocks=()):
    lines = (Line(id="L1", formats=frozenset({STD})), Line(id="L2", formats=frozenset({STD})))
    return Problem(orders=tuple(orders), lines=lines, calendar=Calendar(blocks=tuple(blocks)),
                   weights=default_weights())


def plan(runs=(), unassigned=(), rolled=(), changeovers=()):
    return Plan(runs=tuple(runs), changeovers=tuple(changeovers), unassigned=tuple(unassigned), rolled=tuple(rolled))


def run(oid, line, start, end):
    return Run(order_id=oid, line_id=line, start=start, end=end)


# ---- one order's status --------------------------------------------------------------------------------------------

@pytest.mark.parametrize("end,expected", [
    (10.0, Status.GOOD),         # 10 hours of slack
    (13.99, Status.GOOD),        # slack 6.01
    (14.0, Status.WARN),         # slack exactly 6 hours
    (20.0, Status.WARN),         # finishes exactly on its ship date: not late, but no slack
    (20.01, Status.CRITICAL)])   # one hundredth late
def test_order_status_boundaries(end, expected):
    o = f.order("A", ship=20.0)
    assert order_status(o, run("A", "L1", end - 5.0, end), rolled=False) is expected


def test_an_unassigned_order_is_critical_and_a_rolled_one_is_neither_good_nor_bad():
    o = f.order("A", ship=20.0)
    assert order_status(o, None, rolled=False) is Status.CRITICAL
    assert order_status(o, None, rolled=True) is Status.ROLLED


# ---- the service level ------------------------------------------------------------------------------------------------

def _mixed():
    orders = [f.order("A", ship=20), f.order("B", ship=30), f.order("C", ship=50), f.order("D", ship=60),
              f.order("E", ship=35)]
    p = mk(orders)
    pl = plan(runs=[run("A", "L1", 0, 10), run("B", "L1", 10.5, 25), run("E", "L2", 20, 40)],
              unassigned=["C"], rolled=["D"])
    return p, pl


def test_service_level_counts_scheduled_and_unassigned_orders_and_leaves_rolled_ones_out():
    r = evaluate(*_mixed())
    assert (r.on_time, r.counted) == (2, 4)           # A and B on time; E late; C unassigned; D excluded
    assert r.service_level == 50.0


def test_status_counts_cover_every_order_once():
    r = evaluate(*_mixed())
    assert r.status_counts == {Status.GOOD: 1, Status.WARN: 1, Status.CRITICAL: 2, Status.ROLLED: 1}
    assert r.statuses == {"A": Status.GOOD, "B": Status.WARN, "C": Status.CRITICAL, "D": Status.ROLLED,
                          "E": Status.CRITICAL}


def test_an_empty_week_has_a_full_service_level():
    r = evaluate(mk([]), plan())
    assert r.service_level == 100.0 and r.band is Band.GOOD


def test_the_unassigned_orders_are_not_counted_twice_unlike_the_reference_engines_search():
    p = mk([f.order("A", ship=100)])
    assert evaluate(p, plan(runs=[run("A", "L1", 0, 10)])).service_level == 100.0


@pytest.mark.parametrize("rate,band", [(100.0, Band.GOOD), (98.0, Band.GOOD), (97.99, Band.WARN),
                                       (95.0, Band.WARN), (94.99, Band.CRITICAL), (0.0, Band.CRITICAL)])
def test_service_level_bands(rate, band):
    assert service_band(rate) is band


# ---- changeovers, lines and the estimated flag -----------------------------------------------------------------------

def _co(line, minutes, estimated=False):
    return Changeover(line_id=line, before_id="A", after_id="B", minutes=minutes, reasons=(), estimated=estimated)


def test_changeover_hours_are_summed_and_flagged_estimated_when_any_input_is_a_guess():
    exact = dataclasses.replace(default_weights(), estimated=False)
    p = dataclasses.replace(mk([f.order("A"), f.order("B")]), weights=exact)
    sure = evaluate(p, plan(runs=[run("A", "L1", 0, 10), run("B", "L1", 10.5, 20)],
                            changeovers=[_co("L1", 30.0), _co("L2", 90.0)]))
    assert sure.changeover_hours == 2.0 and sure.changeover_estimated is False
    guessed = evaluate(p, plan(changeovers=[_co("L1", 30.0, estimated=True)]))
    assert guessed.changeover_estimated is True
    assert evaluate(mk([]), plan()).changeover_estimated is True         # synthetic weights are estimated


def test_each_line_reports_run_changeover_and_blocked_hours_and_its_utilization():
    p = mk([f.order("A"), f.order("B")], blocks=[Block("L1", 60.0, 66.0, BlockKind.PM),
                                                    Block("L1", 160.0, 180.0, BlockKind.CONVERSION)])
    r = evaluate(p, plan(runs=[run("A", "L1", 0, 10), run("B", "L1", 10.5, 25)], changeovers=[_co("L1", 30.0)]))
    l1, l2 = r.lines["L1"], r.lines["L2"]
    assert (l1.run_hours, l1.changeover_hours) == (24.5, 0.5)
    assert l1.blocked_hours == 6.0 + 8.0                        # the second block is cut at the end of the week
    assert l1.utilization == pytest.approx((24.5 + 0.5) / (168 - 14))
    assert (l2.run_hours, l2.utilization) == (0.0, 0.0)


def test_lines_running_counts_lines_with_at_least_one_run():
    r = evaluate(mk([f.order("A")]), plan(runs=[run("A", "L2", 0, 10)]))
    assert r.lines_running == 1


# ---- hard constraints ----------------------------------------------------------------------------------------------------

def test_validate_reports_the_hard_constraints_the_contract_names():
    p = mk([f.order("A"), f.order("B")])
    assert validate(p, plan(runs=[run("A", "L1", 0, 10), run("B", "L1", 10.5, 20)])) == []
    overlapping = plan(runs=[run("A", "L1", 0, 10), run("B", "L1", 5, 15)])
    assert any(v.startswith("overlap: ") for v in validate(p, overlapping))
    assert evaluate(p, overlapping).violations == validate(p, overlapping)


# ---- distance between two plans (the reference) ----------------------------------------------------------------------------

def _three():
    return mk([f.order("A"), f.order("B"), f.order("C")])


def test_identical_plans_are_at_distance_zero():
    pl = plan(runs=[run("A", "L1", 0, 10), run("B", "L1", 10.5, 20), run("C", "L2", 0, 10)])
    assert distance(_three(), pl, pl) == 0.0


def test_an_order_counts_as_moved_when_its_line_or_its_predecessor_differs_or_it_is_unassigned_in_one():
    base = plan(runs=[run("A", "L1", 0, 10), run("B", "L1", 10.5, 20), run("C", "L2", 0, 10)])
    swapped = plan(runs=[run("B", "L1", 0, 10), run("A", "L1", 10.5, 20), run("C", "L2", 0, 10)])
    assert distance(_three(), base, swapped) == pytest.approx(2 / 3)      # A and B changed place; C did not
    dropped = plan(runs=[run("A", "L1", 0, 10), run("B", "L1", 10.5, 20)], unassigned=["C"])
    assert distance(_three(), base, dropped) == pytest.approx(1 / 3)
    other_line = plan(runs=[run("A", "L2", 0, 10), run("B", "L1", 0, 10), run("C", "L2", 10.5, 20)])
    assert distance(_three(), base, other_line) == pytest.approx(3 / 3)   # A moved line, B lost its predecessor, C too


def test_distance_on_an_empty_problem_is_zero():
    assert distance(mk([]), plan(), plan()) == 0.0


# ---- the pilot's success criterion ------------------------------------------------------------------------------------------

def test_a_candidate_meets_the_baseline_if_it_is_valid_and_its_service_level_is_at_least_as_high():
    p = mk([f.order("A", ship=15), f.order("B", ship=15)])
    base = evaluate(p, plan(runs=[run("A", "L1", 0, 10), run("B", "L2", 0, 10)]))          # 100%
    worse = evaluate(p, plan(runs=[run("A", "L1", 0, 10)], unassigned=["B"]))              # 50%
    equal = evaluate(p, plan(runs=[run("A", "L2", 0, 10), run("B", "L1", 0, 10)]))         # 100%
    invalid = evaluate(p, plan(runs=[run("A", "L1", 0, 10), run("B", "L1", 5, 12)]))       # 100% but overlaps
    assert meets_baseline(equal, base) is True
    assert meets_baseline(worse, base) is False
    assert meets_baseline(base, worse) is True
    assert meets_baseline(invalid, base) is False


# ---- independence ----------------------------------------------------------------------------------------------------------------

def test_the_evaluator_does_not_import_any_engine():
    src = pathlib.Path(__file__).resolve().parents[2] / "src" / "planning" / "evaluation"
    text = "\n".join(p.read_text() for p in src.glob("*.py"))
    assert "planning.engines" not in text and "from ..engines" not in text and "greedy" not in text


def test_finishing_exactly_on_the_ship_date_counts_as_on_time_in_the_service_level():
    p = mk([f.order("A", ship=10.0)])
    assert evaluate(p, plan(runs=[run("A", "L1", 0, 10.0)])).service_level == 100.0


def test_blocked_hours_are_cut_at_the_start_of_the_week_and_overlapping_blocks_count_once():
    p = mk([], blocks=[Block("L1", -5.0, 10.0, BlockKind.PM),
                       Block("L2", 10.0, 20.0, BlockKind.PM), Block("L2", 15.0, 30.0, BlockKind.CONVERSION)])
    r = evaluate(p, plan())
    assert r.lines["L1"].blocked_hours == 10.0
    assert r.lines["L2"].blocked_hours == 20.0           # 10..30, not 10 + 15


def test_lines_running_counts_a_line_once_however_many_runs_it_has():
    p = mk([f.order("A"), f.order("B")])
    assert evaluate(p, plan(runs=[run("A", "L1", 0, 10), run("B", "L1", 10.5, 20)])).lines_running == 1


def test_if_a_broken_plan_lists_an_order_twice_its_first_run_is_the_one_judged():
    p = mk([f.order("A", ship=20.0)])
    r = evaluate(p, plan(runs=[run("A", "L1", 0, 10), run("A", "L2", 30, 40)]))
    assert r.statuses["A"] is Status.GOOD and r.violations           # the duplicate is reported as a violation


def test_orders_that_end_after_the_week_are_reported_and_ending_exactly_at_the_end_is_not():
    p = mk([f.order("A", ship=500), f.order("B", ship=500), f.order("C", ship=500)])
    r = evaluate(p, plan(runs=[run("A", "L1", 150, 168.0), run("B", "L1", 168.5, 180), run("C", "L2", 100, 170)]))
    assert r.after_week == ("B", "C")           # in the order of the problem; A ends exactly at hour 168


def test_a_plan_inside_the_week_reports_nothing_after_it():
    assert evaluate(*(mk([f.order("A")]), plan(runs=[run("A", "L1", 0, 10)]))).after_week == ()
