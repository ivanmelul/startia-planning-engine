"""Hand-computed expectations for the greedy placement search (synthetic weights 30/10/15/15/45/60)."""
import dataclasses

import pytest

from planning.contract import (
    Block, BlockKind, Calendar, CampaignSegment, Format, Line, OrderType, Priority, Problem,
)
from planning.engines.greedy import search as s
from planning.engines.greedy.timeline import Sim
from planning.synthetic.generator import SHEETS, default_weights
import factories as f

STD, SLEEK, LARGE = Format.STANDARD, Format.SLEEK, Format.LARGE
RULES4 = ("ink_family", "tone", "varnish", "category")


def o(oid, hours=10.0, ship=100.0, fmt=STD, otype=OrderType.CUSTOMER, prio=Priority.A, sheet=0):
    base = f.order(oid, fmt=fmt, hours=hours, ship=ship, otype=otype, priority=prio)
    return dataclasses.replace(base, ink_sheet=SHEETS[sheet] if sheet is not None else None)


def line(lid, *formats):
    return Line(id=lid, formats=frozenset(formats))


def mk(orders, lines, blocks=(), campaigns=()):
    return Problem(orders=tuple(orders), lines=tuple(lines),
                   calendar=Calendar(blocks=tuple(blocks), campaigns=tuple(campaigns)), weights=default_weights())


def state(problem, schedule=None, backlog=(), rolled=()):
    sched = {l.id: [] for l in problem.lines}
    sched.update(schedule or {})
    return s.State(schedule=sched, backlog=list(backlog), rolled=list(rolled))


# ---- rule order -----------------------------------------------------------------------------------------------

def test_reconcile_rule_order_drops_unknown_keys_and_appends_missing_ones():
    assert s.reconcile_rule_order(("tone", "nope", "ink_family")) == ("tone", "ink_family", "varnish", "category")
    assert s.reconcile_rule_order(()) == RULES4


# ---- candidate ordering ---------------------------------------------------------------------------------------

def cand(line_id, idx, rate, same=False, end=10.0, **metrics):
    m = {"ink_family": 0, "tone": 0, "varnish": 0, "category": 0}
    m.update(metrics)
    sim = Sim(rate, 0, 0, {}, {"T": end}, 0.0, m)
    return s.Candidate(line_id, idx, ("T",), sim, same, None)


def order_of(cands, rule_order=RULES4):
    return [(c.line, c.idx) for c in s.sort_candidates(cands, "T", rule_order)]


def test_higher_service_level_wins_before_anything_else():
    assert order_of([cand("L1", 0, 50.0, ink_family=0), cand("L1", 1, 60.0, ink_family=9)]) == [("L1", 1), ("L1", 0)]


def test_rule_order_is_lexicographic_and_follows_the_configured_order():
    a = cand("L1", 0, 50.0, ink_family=1, tone=0)
    b = cand("L1", 1, 50.0, ink_family=0, tone=1)
    assert order_of([a, b], RULES4) == [("L1", 1), ("L1", 0)]
    assert order_of([a, b], ("tone", "ink_family", "varnish", "category")) == [("L1", 0), ("L1", 1)]


def test_the_same_line_wins_a_tie_then_the_earliest_finish_then_generation_order():
    assert order_of([cand("L2", 0, 50.0, same=False), cand("L1", 0, 50.0, same=True)]) == [("L1", 0), ("L2", 0)]
    assert order_of([cand("L1", 0, 50.0, end=9.0), cand("L1", 1, 50.0, end=8.0)]) == [("L1", 1), ("L1", 0)]
    assert order_of([cand("L1", 0, 50.0), cand("L1", 1, 50.0), cand("L2", 0, 50.0)]) == [("L1", 0), ("L1", 1), ("L2", 0)]


# ---- campaigns --------------------------------------------------------------------------------------------------

def rules_for(problem):
    return s.Rules.from_problem(problem)


SWING = line("L5", STD, LARGE)
CAMP = [CampaignSegment("L5", 0.0, 40.0, STD), CampaignSegment("L5", 40.0, 168.0, LARGE)]


def test_a_line_without_campaign_data_never_blocks():
    r = rules_for(mk([o("A")], [line("L1", STD)]))
    assert s.campaign_format_ok(r, "L1", LARGE, 0.0, 10.0) is True


def test_a_run_must_match_every_campaign_segment_it_overlaps_and_touching_is_not_overlapping():
    r = rules_for(mk([o("A")], [SWING], campaigns=CAMP))
    assert s.campaign_format_ok(r, "L5", STD, 0.0, 40.0) is True      # touches the boundary only
    assert s.campaign_format_ok(r, "L5", STD, 30.0, 41.0) is False    # 1 hour into the large campaign
    assert s.campaign_format_ok(r, "L5", LARGE, 40.0, 50.0) is True


# ---- finding the best placement ---------------------------------------------------------------------------------

def test_the_greedy_protects_only_the_order_it_places_so_the_earlier_order_pays():
    p = mk([o("P1", hours=20, ship=24), o("P2", hours=20, ship=30)], [line("L1", STD)])
    r, st = rules_for(p), state(p, {"L1": ["P1"]}, backlog=["P2"])
    plan = s.find_best_placement(r, st, s.Worst("P2", None, True))
    assert plan.line == "L1" and plan.ids == ("P2", "P1")     # idx 1 would finish P2 at 40.5 > 30: filtered out


def test_nothing_is_offered_when_the_order_cannot_make_its_date_anywhere():
    p = mk([o("X", hours=30, ship=20)], [line("L1", STD)])
    assert s.find_best_placement(rules_for(p), state(p, backlog=["X"]), s.Worst("X", None, True)) is None


def test_finishing_exactly_on_the_ship_date_is_allowed():
    p = mk([o("X", hours=20, ship=20)], [line("L1", STD)])
    assert s.find_best_placement(rules_for(p), state(p, backlog=["X"]), s.Worst("X", None, True)) is not None


def test_a_line_that_does_not_admit_the_format_is_never_a_candidate():
    p = mk([o("X", fmt=LARGE)], [line("L1", STD)])
    assert s.find_best_placement(rules_for(p), state(p, backlog=["X"]), s.Worst("X", None, True)) is None


def test_an_equal_choice_goes_to_the_first_line_in_problem_order():
    p = mk([o("X")], [line("L1", STD), line("L2", STD)])
    plan = s.find_best_placement(rules_for(p), state(p, backlog=["X"]), s.Worst("X", None, True))
    assert (plan.line, plan.idx) == ("L1", 0)


def test_a_placement_that_pushes_another_order_into_the_wrong_campaign_is_rejected():
    p = mk([o("T", hours=10, ship=50), o("R", hours=30, ship=400, otype=OrderType.REPLENISHMENT)],
           [SWING], campaigns=CAMP)
    r, st = rules_for(p), state(p, {"L5": ["R"]}, backlog=["T"])
    assert s.find_best_placement(r, st, s.Worst("T", None, True)) is None    # R would end at 40.5, in "large"


def test_the_denominator_counts_the_live_backlog_even_for_the_order_being_placed():
    p = mk([o("X", hours=5, ship=50)], [line("L1", STD)])
    plan = s.find_best_placement(rules_for(p), state(p, backlog=["X"]), s.Worst("X", None, True))
    assert (plan.sim.on_time, plan.sim.total) == (1, 2)       # X is on the line AND still in the backlog count


# ---- the worst orders ---------------------------------------------------------------------------------------------

def test_the_worst_late_order_is_the_one_overrunning_the_most_with_ties_in_line_then_position_order():
    p = mk([o("A", hours=10, ship=5), o("B", hours=10, ship=5), o("C", hours=10, ship=100)],
           [line("L1", STD), line("L2", STD)])
    r, st = rules_for(p), state(p, {"L1": ["A", "B"], "L2": ["C"]})
    assert s.worst_late_order(r, st).id == "B"         # B ends at 20.5 (15.5 over), A at 10 (5 over)


def test_with_nothing_late_the_worst_unprotected_is_the_earliest_shipping_backlog_order():
    p = mk([o("A", ship=100), o("B", ship=60), o("C", ship=60)], [line("L1", STD)])
    r, st = rules_for(p), state(p, backlog=["A", "B", "C"])
    w = s.worst_unprotected_order(r, st)
    assert (w.id, w.line, w.from_backlog) == ("B", None, True)


def test_a_late_scheduled_order_comes_before_any_backlog_order():
    p = mk([o("A", hours=10, ship=5), o("B", ship=10)], [line("L1", STD)])
    w = s.worst_unprotected_order(rules_for(p), state(p, {"L1": ["A"]}, backlog=["B"]))
    assert (w.id, w.line, w.from_backlog) == ("A", "L1", False)


def test_nothing_to_protect_returns_none():
    p = mk([o("A")], [line("L1", STD)])
    assert s.worst_unprotected_order(rules_for(p), state(p, {"L1": ["A"]})) is None


# ---- shedding -------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("cand_type,cand_prio,worst_type,worst_prio,expected", [
    (OrderType.REPLENISHMENT, Priority.A, OrderType.CUSTOMER, Priority.A, True),    # replenishment always yields
    (OrderType.CUSTOMER, Priority.D, OrderType.REPLENISHMENT, Priority.A, False),   # never a customer for a replenishment
    (OrderType.CUSTOMER, Priority.C, OrderType.CUSTOMER, Priority.B, True),         # strictly lower class
    (OrderType.CUSTOMER, Priority.B, OrderType.CUSTOMER, Priority.B, False),        # equal does not yield
    (OrderType.CUSTOMER, Priority.A, OrderType.CUSTOMER, Priority.B, False),        # higher does not yield
    (OrderType.REPLENISHMENT, Priority.C, OrderType.REPLENISHMENT, Priority.B, True)])
def test_who_may_yield_to_whom(cand_type, cand_prio, worst_type, worst_prio, expected):
    assert s.is_sheddable_for(o("W", otype=worst_type, prio=worst_prio), o("C", otype=cand_type, prio=cand_prio)) is expected


def _shed_problem():
    orders = [o("T", hours=10, ship=50), o("R1", hours=30, ship=400, otype=OrderType.REPLENISHMENT)]
    return mk(orders, [SWING], campaigns=CAMP)


def test_the_replenishment_that_blocks_the_slot_is_the_one_offered_for_shedding():
    p = _shed_problem()
    r, st = rules_for(p), state(p, {"L5": ["R1"]}, backlog=["T"])
    assert s.find_sheddable_candidate(r, st, s.Worst("T", None, True)).id == "R1"


def test_looking_for_a_shed_candidate_never_leaves_the_state_changed():
    p = _shed_problem()
    r, st = rules_for(p), state(p, {"L5": ["R1"]}, backlog=["T"])
    s.find_sheddable_candidate(r, st, s.Worst("T", None, True))
    assert st.schedule == {"L5": ["R1"]} and st.backlog == ["T"] and st.rolled == []


def test_no_candidate_is_offered_when_nobody_may_yield():
    p = mk([o("T", hours=10, ship=50), o("K", hours=30, ship=400)], [SWING], campaigns=CAMP)
    r, st = rules_for(p), state(p, {"L5": ["K"]}, backlog=["T"])
    assert s.find_sheddable_candidate(r, st, s.Worst("T", None, True)) is None


def test_the_shed_pool_is_ordered_replenishment_first_then_worst_class_then_shortest_run():
    orders = [o("T", hours=10, ship=50, prio=Priority.A),
              o("C_B", hours=5, ship=400, prio=Priority.D),
              o("R_LONG", hours=30, ship=400, otype=OrderType.REPLENISHMENT, prio=Priority.B),
              o("R_SHORT", hours=20, ship=400, otype=OrderType.REPLENISHMENT, prio=Priority.B)]
    p = mk(orders, [SWING], campaigns=CAMP)
    st = state(p, {"L5": ["C_B", "R_LONG", "R_SHORT"]}, backlog=["T"])
    assert [c.id for c in s.shed_pool(rules_for(p), st, s.Worst("T", None, True))] == ["R_SHORT", "R_LONG", "C_B"]


# ---- applying ---------------------------------------------------------------------------------------------------------

def test_apply_fix_moves_an_order_from_the_backlog_or_from_its_line():
    p = mk([o("A"), o("B")], [line("L1", STD), line("L2", STD)])
    st = state(p, {"L1": ["A"]}, backlog=["B"])
    s.apply_fix(st, s.Worst("B", None, True), s.Placement("L2", 0, ("B",), None))
    assert st.schedule == {"L1": ["A"], "L2": ["B"]} and st.backlog == []
    s.apply_fix(st, s.Worst("A", "L1", False), s.Placement("L2", 1, ("B", "A"), None))
    assert st.schedule == {"L1": [], "L2": ["B", "A"]}


def test_apply_shed_rolls_the_shed_order_and_places_the_target():
    p = _shed_problem()
    r, st = rules_for(p), state(p, {"L5": ["R1"]}, backlog=["T"])
    placed = s.apply_shed(r, st, s.Worst("T", None, True), p_order(p, "R1"), "L5")
    assert placed is not None
    assert st.schedule == {"L5": ["T"]} and st.backlog == [] and st.rolled == ["R1"]


def p_order(p, oid):
    return next(x for x in p.orders if x.id == oid)


def test_apply_shed_restores_everything_if_the_second_search_fails(monkeypatch):
    # The demo cannot reach this branch, but the contract says an order must never be lost.
    p = _shed_problem()
    r, st = rules_for(p), state(p, {"L5": ["R1"]}, backlog=["T"])
    monkeypatch.setattr(s, "find_best_placement", lambda *a, **k: None)
    assert s.apply_shed(r, st, s.Worst("T", None, True), p_order(p, "R1"), "L5") is None
    assert st.schedule == {"L5": ["R1"]} and st.backlog == ["T"] and st.rolled == []


def test_moving_an_order_that_is_already_on_a_line_counts_it_once_and_names_the_order_before_it():
    p = mk([o("B", hours=20, ship=100), o("A", hours=10, ship=25)], [line("L1", STD), line("L2", STD)],
           blocks=[Block("L1", 0.0, 30.0, BlockKind.PM)])
    r, st = rules_for(p), state(p, {"L1": ["B", "A"]})
    plan = s.find_best_placement(r, st, s.Worst("A", "L1", False))
    assert (plan.line, plan.ids) == ("L2", ("A",))        # on L1 it would end after hour 40
    assert (plan.sim.on_time, plan.sim.total) == (2, 2)   # A is not counted again on its old line


def test_the_same_line_move_and_the_order_before_the_insertion_point_are_reported():
    p = mk([o("P1", hours=20, ship=24), o("P2", hours=20, ship=30)], [line("L1", STD)])
    plan = s.find_best_placement(rules_for(p), state(p, {"L1": ["P2", "P1"]}), s.Worst("P1", "L1", False))
    assert (plan.idx, plan.ids, plan.after_id, plan.same_line) == (0, ("P1", "P2"), None, True)
    p2 = mk([o("A", hours=10, ship=15), o("B", hours=10, ship=100)], [line("L1", STD)])
    plan2 = s.find_best_placement(rules_for(p2), state(p2, {"L1": ["A"]}, backlog=["B"]), s.Worst("B", None, True))
    assert (plan2.idx, plan2.after_id) == (1, "A")


def test_an_order_that_finishes_exactly_on_its_ship_date_is_not_late():
    p = mk([o("A", hours=10, ship=10.0)], [line("L1", STD)])
    assert s.worst_late_order(rules_for(p), state(p, {"L1": ["A"]})) is None


def test_among_replenishment_orders_the_worst_class_is_offered_first_even_if_its_run_is_longer():
    orders = [o("T", hours=10, ship=50),
              o("R_D", hours=30, ship=400, otype=OrderType.REPLENISHMENT, prio=Priority.D),
              o("R_B", hours=5, ship=400, otype=OrderType.REPLENISHMENT, prio=Priority.B)]
    p = mk(orders, [SWING], campaigns=CAMP)
    st = state(p, {"L5": ["R_B", "R_D"]}, backlog=["T"])
    assert [c.id for c in s.shed_pool(rules_for(p), st, s.Worst("T", None, True))] == ["R_D", "R_B"]


def test_an_order_with_no_computed_times_never_fails_the_campaign_check():
    p = mk([o("A")], [SWING], campaigns=CAMP)
    empty = Sim(0.0, 0, 0, {}, {}, 0.0, {})
    assert s.hyp_campaign_compliant(rules_for(p), {"L5": ["A"]}, empty) is True
