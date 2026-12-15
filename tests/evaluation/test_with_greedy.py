"""The evaluator against real engine output. Only the tests import the engine; the evaluator never does."""
import pytest

from planning.contract import Plan
from planning.engines.greedy import GreedyEngine
from planning.evaluation import Status, distance, evaluate, meets_baseline
from planning.synthetic import generate, scenarios

E = GreedyEngine()


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_a_greedy_plan_is_valid_and_every_order_has_exactly_one_status(seed):
    p = generate(seed=seed)
    r = evaluate(p, E.plan(p))
    assert r.violations == []
    assert sum(r.status_counts.values()) == len(p.orders) == len(r.statuses)


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_the_service_level_matches_an_independent_recount(seed):
    p = generate(seed=seed)
    plan = E.plan(p)
    by_id = {o.id: o for o in p.orders}
    on = sum(1 for run in plan.runs if run.end <= by_id[run.order_id].ship_hour)
    counted = len(p.orders) - len(plan.rolled)
    assert evaluate(p, plan).service_level == on / counted * 100


def test_the_late_order_of_the_conflicting_pair_is_critical():
    p = scenarios.conflicting_pair()
    r = evaluate(p, E.plan(p))
    assert r.statuses == {"P1": Status.CRITICAL, "P2": Status.GOOD}      # P2 ends at 20 (ship 30); P1 at 40.5 (ship 24)
    assert r.service_level == 50.0


def test_a_plan_is_at_distance_zero_from_itself_and_meets_its_own_baseline():
    p = generate(seed=1)
    plan = E.plan(p)
    assert distance(p, plan, plan) == 0.0
    assert meets_baseline(evaluate(p, plan), evaluate(p, plan))


def test_an_empty_plan_does_not_meet_the_baseline_of_a_good_one():
    p = generate(seed=1)
    nothing = Plan(runs=(), changeovers=(), unassigned=tuple(o.id for o in p.orders), rolled=())
    assert not meets_baseline(evaluate(p, nothing), evaluate(p, E.plan(p)))
    assert evaluate(p, nothing).service_level == 0.0
