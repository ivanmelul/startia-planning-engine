"""The decision trace: what the engine tried for each order, what it threw away, and why one position won."""
import dataclasses

import pytest

from planning.contract import (
    Calendar, CampaignSegment, Format, Line, OrderType, Priority, Problem,
)
from planning.engines.greedy import GreedyEngine
from planning.engines.greedy import search as s
from planning.synthetic import generate, scenarios
from planning.synthetic.generator import SHEETS, default_weights
import factories as f

STD, LARGE = Format.STANDARD, Format.LARGE
E = GreedyEngine()


def o(oid, hours=10.0, ship=100.0, fmt=STD, otype=OrderType.CUSTOMER, prio=Priority.A, sheet=0):
    base = f.order(oid, fmt=fmt, hours=hours, ship=ship, otype=otype, priority=prio)
    return dataclasses.replace(base, ink_sheet=SHEETS[sheet] if sheet is not None else None)


def mk(orders, lines, campaigns=()):
    return Problem(orders=tuple(orders), lines=tuple(lines), calendar=Calendar(campaigns=tuple(campaigns)),
                   weights=default_weights())


def line(lid, *fmts):
    return Line(id=lid, formats=frozenset(fmts))


def decision(trace, oid):
    return next(d for d in trace.decisions if d.order_id == oid)


# ---- the trace never changes the plan -----------------------------------------------------------------------

@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
def test_tracing_returns_exactly_the_plan_the_engine_would_have_returned(seed):
    p = generate(seed=seed)
    plan, _ = E.plan_with_trace(p)
    assert plan == E.plan(p)


@pytest.mark.parametrize("build", [scenarios.infeasible_by_construction, scenarios.conflicting_pair,
                                   scenarios.no_eligible_line, scenarios.replenishment_vs_customer,
                                   scenarios.campaign_mismatch])
def test_tracing_matches_the_plan_on_every_scenario(build):
    p = build()
    assert E.plan_with_trace(p)[0] == E.plan(p)


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_every_placed_decision_names_the_line_the_order_really_got(seed):
    p = generate(seed=seed)
    plan, trace = E.plan_with_trace(p)
    line_of = {r.order_id: r.line_id for r in plan.runs}
    placed = [d for d in trace.decisions if d.outcome == "placed"]
    assert placed and all(line_of[d.order_id] == d.candidates[d.winner].line_id for d in placed)


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_every_order_has_exactly_one_decision_and_its_outcome_matches_the_plan(seed):
    p = generate(seed=seed)
    plan, trace = E.plan_with_trace(p)
    assert sorted(d.order_id for d in trace.decisions) == sorted(o.id for o in p.orders)
    assert {d.order_id for d in trace.decisions if d.outcome == "unassigned"} == set(plan.unassigned)
    assert {d.order_id for d in trace.decisions if d.outcome == "rolled"} == set(plan.rolled)


# ---- the queues -----------------------------------------------------------------------------------------------

def test_the_initial_queue_and_the_two_placement_queues_are_recorded_with_their_sort_values():
    p = mk([o("LATER", ship=90, prio=Priority.A), o("SOON", ship=30, prio=Priority.C),
            o("R", ship=400, otype=OrderType.REPLENISHMENT, prio=Priority.B)], [line("L1", STD)])
    _, t = E.plan_with_trace(p)
    assert [q.order_id for q in t.initial_queue] == ["SOON", "LATER", "R"]          # by ship date, then priority
    assert t.initial_queue[0].sort_values == (("ship_hour", 30.0), ("priority", "C"))
    queues = dict(t.queues)
    assert [q.order_id for q in queues["customers"]] == ["LATER", "SOON"]          # by priority, then ship date
    assert queues["customers"][0].sort_values == (("priority", "A"), ("ship_hour", 90.0))
    assert [q.order_id for q in queues["replenishment"]] == ["R"]
    assert [d.order_id for d in t.decisions] == ["LATER", "SOON", "R"]            # customers first, then replenishment
    assert (decision(t, "SOON").queue, decision(t, "SOON").queue_position) == ("customers", 2)
    assert (decision(t, "R").queue, decision(t, "R").queue_position) == ("replenishment", 1)


def test_the_rule_order_in_force_is_recorded():
    _, t = E.plan_with_trace(scenarios.conflicting_pair())
    assert t.rule_order == ("ink_family", "tone", "varnish", "category") and t.engine == "greedy"


# ---- one order's candidates ------------------------------------------------------------------------------------

def test_the_first_order_has_a_single_valid_position_and_it_wins_because_it_is_the_only_option():
    _, t = E.plan_with_trace(scenarios.conflicting_pair())
    d = decision(t, "P1")
    assert d.outcome == "placed" and len(d.candidates) == 1 and d.ranking == (0,) and d.winner == 0
    c = d.candidates[0]
    assert (c.line_id, c.index, c.after_id, c.before_id, c.target_end) == ("L1", 0, None, None, 20.0)
    assert d.decisive == "only_option" and d.runner_up is None and d.displaced == ()


def test_a_position_that_makes_the_order_late_is_thrown_away_with_the_numbers_that_prove_it():
    _, t = E.plan_with_trace(scenarios.conflicting_pair())
    d = decision(t, "P2")
    assert len(d.candidates) == 2
    first, second = d.candidates
    assert first.valid and (first.index, first.target_end) == (0, 20.0)
    assert not second.valid
    r = second.rejection
    assert (r.kind, r.order_id, r.line_id, r.end, r.limit) == ("ship_date", "P2", "L1", 40.5, 30.0)
    assert d.winner == 0 and d.decisive == "only_option"


def test_the_winning_position_records_who_it_pushes_later_and_who_goes_from_on_time_to_late():
    _, t = E.plan_with_trace(scenarios.conflicting_pair())
    d = decision(t, "P2")
    assert d.candidates[0].newly_late == ("P1",)
    (x,) = d.displaced
    assert (x.order_id, x.old_end, x.new_end, x.ship_hour, x.newly_late) == ("P1", 20.0, 40.5, 24.0, True)


def test_an_order_that_fits_nowhere_is_unassigned_and_every_position_is_rejected():
    _, t = E.plan_with_trace(scenarios.infeasible_by_construction())
    d = decision(t, "X1")
    assert d.outcome == "unassigned" and d.winner is None and d.ranking == () and d.decisive is None
    assert all(c.rejection.kind == "ship_date" for c in d.candidates)
    assert d.candidates[0].rejection.end == 30.0 and d.candidates[0].rejection.limit == 20.0


def test_a_line_that_does_not_admit_the_format_is_listed_as_skipped_and_no_position_is_tried_on_it():
    _, t = E.plan_with_trace(scenarios.no_eligible_line())
    d = decision(t, "N1")
    assert d.outcome == "unassigned" and d.candidates == () and d.skipped_lines == (("L1", "format"),)


def test_a_position_that_breaks_a_campaign_is_rejected_naming_the_order_and_the_line():
    _, t = E.plan_with_trace(scenarios.campaign_mismatch())
    d = decision(t, "M1")
    (c,) = d.candidates
    assert c.rejection.kind == "campaign" and (c.rejection.order_id, c.rejection.line_id) == ("M1", "L5")


def test_a_replenishment_that_fits_nowhere_is_rolled():
    p = mk([o("R", fmt=LARGE, otype=OrderType.REPLENISHMENT, ship=400)], [line("L1", STD)])
    assert decision(E.plan_with_trace(p)[1], "R").outcome == "rolled"


# ---- why this position and not the next one ----------------------------------------------------------------------

def test_two_equal_lines_are_decided_by_generation_order():
    p = mk([o("X")], [line("L1", STD), line("L2", STD)])
    d = decision(E.plan_with_trace(p)[1], "X")
    assert d.candidates[d.winner].line_id == "L1" and d.decisive == "generation_order"
    assert d.candidates[d.runner_up].line_id == "L2"


def test_a_better_service_level_beats_a_position_that_makes_another_order_late():
    # P1 (run 20, ship 24) is already on L1. Q has the same numbers: in front of P1 it would make P1 late; on the
    # empty line L2 nobody is hurt.
    p = mk([o("P1", hours=20, ship=24, prio=Priority.A), o("Q", hours=20, ship=24, prio=Priority.C)],
           [line("L1", STD), line("L2", STD)])
    d = decision(E.plan_with_trace(p)[1], "Q")
    best = d.candidates[d.winner]
    assert best.line_id == "L2" and d.decisive == "service_level"
    runner = d.candidates[d.runner_up]
    assert runner.line_id == "L1" and runner.newly_late == ("P1",) and runner.service_level < best.service_level


def test_the_ranking_lists_only_valid_positions_best_first():
    p = mk([o("P1", hours=20, ship=24), o("Q", hours=20, ship=24, prio=Priority.C)], [line("L1", STD), line("L2", STD)])
    d = decision(E.plan_with_trace(p)[1], "Q")
    assert all(d.candidates[i].valid for i in d.ranking) and d.ranking[0] == d.winner
    rates = [d.candidates[i].service_level for i in d.ranking]
    assert rates == sorted(rates, reverse=True)


# ---- the criterion that decides between two positions ---------------------------------------------------------------

def _p(rate=50.0, metrics=None, same=False, end=10.0):
    from planning.engines.greedy.timeline import Sim
    m = {"ink_family": 0, "tone": 0, "varnish": 0, "category": 0}
    m.update(metrics or {})
    return s.Placement("L1", 0, ("T",), Sim(rate, 0, 0, {}, {"T": end}, 0.0, m), same, None)


RULES = ("ink_family", "tone", "varnish", "category")


@pytest.mark.parametrize("a,b,expected", [
    (_p(rate=60.0), _p(rate=50.0), "service_level"),
    (_p(metrics={"ink_family": 1}), _p(metrics={"ink_family": 2}), "rule:ink_family"),
    (_p(metrics={"tone": 0}), _p(metrics={"tone": 1}), "rule:tone"),
    (_p(metrics={"varnish": 0}), _p(metrics={"varnish": 1}), "rule:varnish"),
    (_p(metrics={"category": 0}), _p(metrics={"category": 1}), "rule:category"),
    (_p(same=True), _p(same=False), "same_line"),
    (_p(end=9.0), _p(end=10.0), "earliest_finish"),
    (_p(), _p(), "generation_order")])
def test_the_decisive_criterion_is_the_first_one_that_tells_two_positions_apart(a, b, expected):
    assert s.decisive_criterion(a, b, "T", RULES) == expected


def test_the_decisive_criterion_follows_the_configured_rule_order():
    a, b = _p(metrics={"ink_family": 1, "tone": 0}), _p(metrics={"ink_family": 0, "tone": 1})
    assert s.decisive_criterion(a, b, "T", ("tone", "ink_family", "varnish", "category")) == "rule:tone"
    assert s.decisive_criterion(a, b, "T", RULES) == "rule:ink_family"


def test_every_criterion_is_listed_for_the_interface():
    assert s.CRITERIA == ("only_option", "service_level", "rule:<key>", "same_line", "earliest_finish", "generation_order")


def test_each_position_names_the_order_before_it_and_the_order_after_it():
    _, t = E.plan_with_trace(scenarios.conflicting_pair())
    first, second = decision(t, "P2").candidates        # P1 is already on L1
    assert (first.index, first.after_id, first.before_id) == (0, None, "P1")
    assert (second.index, second.after_id, second.before_id) == (1, "P1", None)


def test_an_order_that_was_already_late_is_pushed_later_but_is_not_newly_late():
    # P1 and P2 conflict as before: after both are placed the line is [P2, P1] and P1 ends at 40.5 (ship 24): late.
    # R (run 5, lowest priority) then goes to the front; P1 ends at 46.0, later still, but it was already late.
    p = mk([o("P1", hours=20, ship=24), o("P2", hours=20, ship=30), o("R", hours=5, ship=100, prio=Priority.C)],
           [line("L1", STD)])
    _, t = E.plan_with_trace(p)
    r = decision(t, "R")
    assert r.candidates[r.winner].index == 0 and r.candidates[r.winner].newly_late == ()
    moved = {x.order_id: x for x in r.displaced}
    assert (moved["P1"].old_end, moved["P1"].new_end, moved["P1"].newly_late) == (40.5, 46.0, False)
    assert (moved["P2"].old_end, moved["P2"].new_end, moved["P2"].newly_late) == (20.0, 25.5, False)   # still on time


def test_finishing_exactly_on_the_ship_date_after_being_pushed_is_not_newly_late():
    # P1 (run 10, ship 20) ends at 10. Q (run 9.5) in front adds the 0.5 h baseline changeover: P1 ends at 20 exactly.
    p = mk([o("P1", hours=10, ship=20, prio=Priority.A), o("Q", hours=9.5, ship=100, prio=Priority.C)], [line("L1", STD)])
    _, t = E.plan_with_trace(p)
    q = decision(t, "Q")
    assert q.candidates[q.winner].index == 0 and q.candidates[q.winner].newly_late == ()
    (x,) = q.displaced
    assert (x.order_id, x.old_end, x.new_end, x.ship_hour, x.newly_late) == ("P1", 10.0, 20.0, 20.0, False)


def test_the_replenishment_queue_records_its_own_sort_values():
    p = mk([o("R", ship=400, otype=OrderType.REPLENISHMENT, prio=Priority.B)], [line("L1", STD)])
    queues = dict(E.plan_with_trace(p)[1].queues)
    assert queues["replenishment"][0].sort_values == (("priority", "B"), ("ship_hour", 400.0))


# ---- the changeovers of the final plan, in the trace -------------------------------------------------------------------

def test_the_trace_lists_every_changeover_of_the_final_plan_with_its_time_and_parts():
    _, t = E.plan_with_trace(scenarios.conflicting_pair())
    (c,) = t.changeovers
    assert (c.line_id, c.before_id, c.after_id, c.start, c.end, c.minutes) == ("L1", "P2", "P1", 20.0, 20.5, 30.0)
    assert c.parts == (("baseline", 1, 30.0),) and c.estimated is True        # synthetic weights are estimated


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_the_traced_changeovers_are_exactly_the_plans_changeovers(seed):
    p = generate(seed=seed)
    plan, t = E.plan_with_trace(p)
    assert [(c.line_id, c.before_id, c.after_id, c.minutes) for c in t.changeovers] == \
        [(c.line_id, c.before_id, c.after_id, c.minutes) for c in plan.changeovers]
    runs = {r.order_id: r for r in plan.runs}
    for c in t.changeovers:
        assert runs[c.before_id].end <= c.start and c.end <= runs[c.after_id].start + 1e-9


def test_without_a_trace_request_the_plan_has_no_trace_and_is_unchanged():
    p = generate(seed=2)
    assert E.plan(p) == E.plan_with_trace(p)[0]
