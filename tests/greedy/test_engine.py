"""The reference engine end to end: hand-computed plans, the contract kit, and the guarantees the kit cannot see."""
import dataclasses

import pytest

from planning.contract import (
    Calendar, CampaignSegment, Format, Line, OrderType, Plan, Priority, Problem, Run,
)
from planning.contract.testing import check_engine_contract, hard_violations
from planning.engines.greedy import GreedyEngine
from planning.engines.greedy.search import campaign_format_ok, Rules
from planning.synthetic import generate, scenarios
from planning.synthetic.generator import SHEETS, default_weights
import factories as f

STD, SLEEK, LARGE = Format.STANDARD, Format.SLEEK, Format.LARGE
E = GreedyEngine()


def o(oid, hours=10.0, ship=100.0, fmt=STD, otype=OrderType.CUSTOMER, prio=Priority.A, sheet=0):
    base = f.order(oid, fmt=fmt, hours=hours, ship=ship, otype=otype, priority=prio)
    return dataclasses.replace(base, ink_sheet=SHEETS[sheet] if sheet is not None else None)


def mk(orders, lines, campaigns=(), weights=None):
    return Problem(orders=tuple(orders), lines=tuple(lines), calendar=Calendar(campaigns=tuple(campaigns)),
                   weights=weights or default_weights())


def runs(plan):
    return [(r.line_id, r.order_id, r.start, r.end) for r in plan.runs]


L1 = Line(id="L1", formats=frozenset({STD}))
SWING = Line(id="L5", formats=frozenset({STD, LARGE}))
CAMP = [CampaignSegment("L5", 0.0, 40.0, STD), CampaignSegment("L5", 40.0, 168.0, LARGE)]


# ---- plan: recompute from scratch ----------------------------------------------------------------------------

def test_plan_protects_the_order_it_is_placing_so_the_earlier_one_ends_up_late():
    plan = E.plan(scenarios.conflicting_pair())
    assert runs(plan) == [("L1", "P2", 0.0, 20.0), ("L1", "P1", 20.5, 40.5)]     # P1 ships at 24: late
    assert plan.unassigned == () and plan.rolled == ()


def test_an_order_that_cannot_make_its_date_stays_unassigned():
    assert E.plan(scenarios.infeasible_by_construction()).unassigned == ("X1",)


def test_a_customer_order_with_no_eligible_line_stays_unassigned_and_a_replenishment_one_is_rolled():
    cust = E.plan(scenarios.no_eligible_line())
    assert cust.unassigned == ("N1",) and cust.rolled == ()
    p = mk([o("R", fmt=LARGE, otype=OrderType.REPLENISHMENT, ship=400)], [L1])
    plan = E.plan(p)
    assert plan.unassigned == () and plan.rolled == ("R",)


def test_customer_orders_go_first_and_the_replenishment_fits_around_them():
    plan = E.plan(scenarios.replenishment_vs_customer())
    assert runs(plan) == [("L1", "C1", 0.0, 20.0), ("L1", "R1", 20.5, 40.5)]


def test_a_large_order_is_never_placed_on_a_swing_line_whose_campaign_runs_standard():
    assert E.plan(scenarios.campaign_mismatch()).unassigned == ("M1",)


def test_service_level_outranks_the_earliest_slot_when_the_orders_are_placed():
    # Queue: SOON, LATE, LOW. LOW in front would push SOON past its date, so it goes last: all three on time.
    p = mk([o("LOW", ship=100, prio=Priority.C), o("LATE", ship=90, prio=Priority.A),
            o("SOON", ship=30, prio=Priority.A)], [L1])
    assert [r.order_id for r in E.plan(p).runs] == ["LATE", "SOON", "LOW"]


def test_customers_are_queued_by_priority_but_the_last_placed_wins_a_contested_slot():
    # Only one of the two can finish by hour 10. The high-priority order is placed first; the low-priority one,
    # placed second, takes the slot because the search protects only the order it is placing (a known defect).
    p = mk([o("HIGH", hours=10, ship=10, prio=Priority.A), o("LOW", hours=10, ship=10, prio=Priority.C)], [L1])
    assert [r.order_id for r in E.plan(p).runs] == ["LOW", "HIGH"]


# ---- changeovers in the plan ---------------------------------------------------------------------------------

def test_the_plan_reports_each_changeover_with_its_minutes_reasons_and_estimated_flag():
    exact = dataclasses.replace(default_weights(), estimated=False)
    p = mk([o("A", ship=100, sheet=0), o("B", ship=110, sheet=2)], [L1], weights=exact)
    (co,) = E.plan(p).changeovers
    # Both orders fit either way and the changeover is symmetric; B is placed second and takes the earliest slot.
    assert (co.line_id, co.before_id, co.after_id, co.minutes) == ("L1", "B", "A", 55.0)
    assert co.reasons == ("ink_family=1", "varnish=1") and co.estimated is False


def test_a_changeover_is_estimated_when_ink_data_is_missing_or_the_weights_are_estimated():
    exact = dataclasses.replace(default_weights(), estimated=False)
    missing = mk([o("A", ship=100, sheet=0), o("B", ship=110, sheet=None)], [L1], weights=exact)
    assert E.plan(missing).changeovers[0].estimated is True
    guessed = mk([o("A", ship=100), o("B", ship=110)], [L1])          # default weights are marked estimated
    assert E.plan(guessed).changeovers[0].estimated is True


# ---- autofill ----------------------------------------------------------------------------------------------------

def test_autofill_completes_a_partial_plan_to_the_same_result_as_planning_from_scratch():
    p = scenarios.conflicting_pair()
    partial = Plan(runs=(Run("P1", "L1", 0.0, 20.0),), changeovers=(), unassigned=("P2",), rolled=())
    assert runs(E.autofill(p, partial)) == runs(E.plan(p))


def test_autofill_never_sheds_and_rolls_only_replenishment_orders():
    plan = E.autofill(scenarios.replenishment_vs_customer(), Plan((), (), ("C1", "R1"), ()))
    assert plan.rolled == ()


# ---- suggest_fix -----------------------------------------------------------------------------------------------------

def test_suggest_fix_moves_a_late_order_to_where_it_makes_its_date():
    p = scenarios.conflicting_pair()
    s = E.suggest_fix(p, E.plan(p), "P1")
    assert [r.order_id for r in s.plan.runs] == ["P1", "P2"] and s.shed_order_id is None and s.order_id == "P1"


def test_suggest_fix_sheds_a_replenishment_order_when_that_is_the_only_way():
    p = mk([o("T", hours=10, ship=50), o("R1", hours=30, ship=400, otype=OrderType.REPLENISHMENT)],
           [SWING], campaigns=CAMP)
    current = Plan(runs=(Run("R1", "L5", 0.0, 30.0),), changeovers=(), unassigned=("T",), rolled=())
    s = E.suggest_fix(p, current, "T")
    assert s.shed_order_id == "R1"
    assert runs(s.plan) == [("L5", "T", 0.0, 10.0)] and s.plan.rolled == ("R1",) and s.plan.unassigned == ()


def test_suggest_fix_returns_none_when_nothing_helps_or_the_order_is_unknown():
    p = scenarios.infeasible_by_construction()
    assert E.suggest_fix(p, E.plan(p), "X1") is None
    assert E.suggest_fix(p, E.plan(p), "NOPE") is None


def test_suggest_fix_does_not_change_the_plan_it_was_given():
    p = scenarios.conflicting_pair()
    plan = E.plan(p)
    E.suggest_fix(p, plan, "P1")
    assert runs(plan) == [("L1", "P2", 0.0, 20.0), ("L1", "P1", 20.5, 40.5)]


def test_the_worst_unprotected_order_helper_names_the_order_to_fix():
    p = scenarios.conflicting_pair()
    assert E.worst_unprotected_order(p, E.plan(p)) == "P1"
    assert E.worst_unprotected_order(scenarios.slack_problem(20.0), E.plan(scenarios.slack_problem(20.0))) is None


# ---- the contract kit and the guarantees it cannot see --------------------------------------------------------------

@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
def test_the_engine_passes_the_contract_kit_on_generated_problems(seed):
    check_engine_contract(E, generate(seed=seed))


@pytest.mark.parametrize("build", [scenarios.infeasible_by_construction, scenarios.conflicting_pair,
                                   scenarios.no_eligible_line, scenarios.replenishment_vs_customer,
                                   scenarios.campaign_mismatch, lambda: scenarios.slack_problem(6.0)])
def test_the_engine_passes_the_contract_kit_on_every_scenario(build):
    check_engine_contract(E, build())


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_guarantee_3_no_run_on_a_swing_line_breaks_its_campaign(seed):
    p = generate(seed=seed)
    rules = Rules.from_problem(p)
    for r in E.plan(p).runs:
        fmt = rules.ctx.orders[r.order_id].format
        assert campaign_format_ok(rules, r.line_id, fmt, r.start, r.end), (r, fmt)


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_guarantee_4_a_customer_order_is_never_rolled_in_favour_of_a_replenishment(seed):
    p = generate(seed=seed)
    plan = E.plan(p)
    by_id = {x.id: x for x in p.orders}
    assert all(by_id[i].type is OrderType.REPLENISHMENT for i in plan.rolled)


@pytest.mark.parametrize("seed", [1, 2])
def test_guarantee_6_the_runs_in_the_plan_are_the_ones_the_search_judged(seed):
    # The plan is built by the same layout the search uses, so re-planning from its own runs is a fixed point.
    p = generate(seed=seed)
    plan = E.plan(p)
    assert runs(E.autofill(p, plan)) == runs(plan)


def test_a_larger_week_still_plans_and_satisfies_the_kit():
    p = generate(seed=1, n_orders=60)
    plan = E.plan(p)
    assert hard_violations(p, plan) == []
    assert len(plan.runs) + len(plan.unassigned) + len(plan.rolled) == 60


def test_a_partial_plan_with_runs_listed_out_of_order_is_read_by_start_time():
    p = mk([o("A", hours=10, ship=100), o("B", hours=10, ship=100), o("C", hours=10, ship=100)], [L1])
    shuffled = Plan(runs=(Run("B", "L1", 10.5, 20.5), Run("A", "L1", 0.0, 10.0)), changeovers=(),
                    unassigned=("C",), rolled=())
    out = E.autofill(p, shuffled)
    assert [r.order_id for r in out.runs][-1] != "A"           # A stays first in the line it was already in
    assert {r.order_id for r in out.runs} == {"A", "B", "C"}
    first_two = sorted(out.runs, key=lambda r: r.start)
    assert [r.order_id for r in first_two if r.order_id != "C"] == ["A", "B"]


def test_a_plan_that_names_a_line_the_problem_does_not_have_is_rejected():
    p = mk([o("A")], [L1])
    with pytest.raises(ValueError, match="unknown line"):
        E.autofill(p, Plan(runs=(Run("A", "L9", 0.0, 10.0),), changeovers=(), unassigned=(), rolled=()))


def test_a_changeover_with_missing_ink_data_says_why_it_is_estimated():
    exact = dataclasses.replace(default_weights(), estimated=False)
    p = mk([o("A", ship=100, sheet=0), o("B", ship=110, sheet=None)], [L1], weights=exact)
    assert E.plan(p).changeovers[0].reasons == ("ink_data_missing",)


def test_the_queue_follows_priority_even_when_a_lower_priority_order_ships_earlier():
    # LOW ships at 10 and HIGH at 11; only one can finish by its date. HIGH is queued first (priority), then LOW
    # takes the contested slot. Queuing by ship date would give HIGH, LOW instead.
    p = mk([o("HIGH", hours=10, ship=11, prio=Priority.A), o("LOW", hours=10, ship=10, prio=Priority.C)], [L1])
    assert [r.order_id for r in E.plan(p).runs] == ["LOW", "HIGH"]


def test_an_order_rolled_to_next_week_is_not_part_of_this_weeks_suggestions():
    p = mk([o("A")], [L1])
    rolled = Plan(runs=(), changeovers=(), unassigned=(), rolled=("A",))
    assert E.suggest_fix(p, rolled, "A") is None
