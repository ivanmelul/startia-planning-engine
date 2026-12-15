import dataclasses
import pytest

from planning.contract import (
    Block, BlockKind, Calendar, Format, Line, Order, OrderType, Plan, Priority, Problem, Run,
)
from factories import order, problem, weights


def test_problem_rejects_duplicate_order_ids():
    with pytest.raises(ValueError, match="duplicate order id"):
        problem(orders=[order("A"), order("A")])


def test_order_rejects_non_positive_run_hours():
    with pytest.raises(ValueError, match="run_hours"):
        order("A", hours=0.0)


def test_order_rejects_non_positive_pallets():
    with pytest.raises(ValueError, match="pallets"):
        Order(id="A", sku="S", type=OrderType.CUSTOMER, format=Format.STANDARD, pallets=0,
              ship_hour=10.0, priority=Priority.A, run_hours=1.0, ink_sheet=None)


def test_order_without_ink_sheet_is_marked_estimated_not_invented():
    o = order("A", ink=False)
    assert o.ink_sheet is None
    assert o.has_ink_data is False
    assert order("B").has_ink_data is True


def test_block_must_end_after_it_starts():
    with pytest.raises(ValueError, match="end"):
        Block(line_id="L1", start=10.0, end=10.0, kind=BlockKind.PM)


def test_line_rejects_an_empty_format_set():
    with pytest.raises(ValueError, match="formats"):
        Line(id="L1", formats=frozenset())


def test_weights_carry_the_estimated_flag():
    assert weights(estimated=True).estimated is True
    assert weights(estimated=False).estimated is False


def test_problem_is_immutable():
    p = problem()
    with pytest.raises(dataclasses.FrozenInstanceError):
        p.orders = ()


def test_plan_and_run_are_immutable():
    r = Run(order_id="A", line_id="L1", start=0.0, end=1.0)
    with pytest.raises(dataclasses.FrozenInstanceError):
        r.start = 5.0
    plan = Plan(runs=(r,), changeovers=(), unassigned=(), rolled=())
    with pytest.raises(dataclasses.FrozenInstanceError):
        plan.runs = ()


def test_plan_has_no_conversion_proposals_by_default():
    assert Plan(runs=(), changeovers=(), unassigned=(), rolled=()).conversion_proposals == ()


def test_run_rejects_end_before_start():
    with pytest.raises(ValueError, match="end"):
        Run(order_id="A", line_id="L1", start=5.0, end=4.0)
