"""Small hand-built problems, each made to exercise one rule. All values are invented."""
from __future__ import annotations

from planning.contract import (
    Calendar, CampaignSegment, Format, Line, Order, OrderType, Priority, Problem,
)
from .generator import SHEETS, default_weights

_ONE_STANDARD = (Line(id="L1", formats=frozenset({Format.STANDARD})),)


def _order(oid, hours, ship, fmt=Format.STANDARD, otype=OrderType.CUSTOMER, priority=Priority.A):
    return Order(id=oid, sku="SKU-" + oid, type=otype, format=fmt, pallets=10, ship_hour=ship,
                 priority=priority, run_hours=hours, ink_sheet=SHEETS[0])


def _problem(orders, lines=_ONE_STANDARD, calendar=None):
    return Problem(orders=tuple(orders), lines=tuple(lines), calendar=calendar or Calendar(),
                   weights=default_weights())


def infeasible_by_construction() -> Problem:
    """One order whose run is longer than the time left before its ship date."""
    return _problem([_order("X1", hours=30.0, ship=20.0)])


def conflicting_pair() -> Problem:
    """Two orders that each fit alone on the only line, but cannot both be on time."""
    return _problem([_order("P1", hours=20.0, ship=24.0), _order("P2", hours=20.0, ship=30.0)])


def slack_problem(slack: float) -> Problem:
    """One order that, started at hour 0, finishes exactly `slack` hours before its ship date."""
    return _problem([_order("S1", hours=10.0, ship=10.0 + slack)])


def no_eligible_line() -> Problem:
    """A large-format order when no line admits large formats."""
    return _problem([_order("N1", hours=10.0, ship=100.0, fmt=Format.LARGE)])


def replenishment_vs_customer() -> Problem:
    """A customer order and a replenishment order competing for one line."""
    return _problem([
        _order("C1", hours=20.0, ship=30.0, priority=Priority.A),
        _order("R1", hours=20.0, ship=400.0, otype=OrderType.REPLENISHMENT, priority=Priority.C),
    ])


def campaign_mismatch() -> Problem:
    """A large-format order on a swing line whose campaign runs only the standard format all week."""
    swing = (Line(id="L5", formats=frozenset({Format.STANDARD, Format.LARGE})),)
    cal = Calendar(campaigns=(CampaignSegment("L5", 0.0, 168.0, Format.STANDARD),))
    return _problem([_order("M1", hours=10.0, ship=100.0, fmt=Format.LARGE)], lines=swing, calendar=cal)
