import pytest

from planning.contract import Format, OrderType
from planning.synthetic import scenarios


def _admitting(p, o):
    return [l for l in p.lines if o.format in l.formats]


def test_infeasible_by_construction_has_an_order_that_cannot_make_its_date():
    p = scenarios.infeasible_by_construction()
    assert any(o.run_hours > o.ship_hour for o in p.orders)


def test_conflicting_pair_is_feasible_alone_but_not_together_on_its_only_line():
    p = scenarios.conflicting_pair()
    a, b = p.orders
    assert len(p.lines) == 1
    assert a.run_hours <= a.ship_hour and b.run_hours <= b.ship_hour
    assert a.run_hours + b.run_hours > max(a.ship_hour, b.ship_hour)


@pytest.mark.parametrize("slack", [5.0, 6.0, 7.0])
def test_slack_problem_leaves_exactly_the_requested_slack(slack):
    p = scenarios.slack_problem(slack)
    (o,) = p.orders
    assert o.ship_hour - o.run_hours == slack


def test_no_eligible_line_has_an_order_no_line_admits():
    p = scenarios.no_eligible_line()
    assert any(not _admitting(p, o) for o in p.orders)


def test_replenishment_vs_customer_compete_for_one_line():
    p = scenarios.replenishment_vs_customer()
    assert len(p.lines) == 1
    assert {o.type for o in p.orders} == {OrderType.CUSTOMER, OrderType.REPLENISHMENT}
    assert sum(o.run_hours for o in p.orders) > min(o.ship_hour for o in p.orders if o.type is OrderType.CUSTOMER)


def test_campaign_mismatch_has_a_large_order_on_a_swing_line_that_only_runs_standard():
    p = scenarios.campaign_mismatch()
    (o,) = p.orders
    assert o.format is Format.LARGE
    (line,) = p.lines
    assert o.format in line.formats
    assert {c.format for c in p.calendar.campaigns} == {Format.STANDARD}
