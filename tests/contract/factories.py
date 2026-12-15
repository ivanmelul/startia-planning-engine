"""Small builders for synthetic problems used by the contract tests (invented values)."""
from planning.contract import (
    Block, BlockKind, Calendar, Format, InkSheet, Line, Order, OrderType,
    Priority, Problem, Tone, Weights,
)


def sheet(inks=("I1", "I2", "I3"), tone=Tone.DARK):
    return InkSheet(inks=tuple(inks), tone=tone, inner_coat="C1", outer_varnish="V1", category="beverage")


def order(oid, fmt=Format.STANDARD, hours=10.0, ship=100.0, otype=OrderType.CUSTOMER,
          priority=Priority.A, ink=True):
    return Order(id=oid, sku="SKU-" + oid, type=otype, format=fmt, pallets=10, ship_hour=ship,
                 priority=priority, run_hours=hours, ink_sheet=sheet() if ink else None)


def weights(estimated=True):
    return Weights(baseline_min=30.0, ink_station_min=10.0, inner_coat_min=15.0, varnish_min=15.0,
                   size_min=45.0, category_min=60.0, rule_order=("ink_family", "tone"), estimated=estimated)


def problem(orders=None, blocks=()):
    lines = (Line(id="L1", formats=frozenset({Format.STANDARD})),
             Line(id="L2", formats=frozenset({Format.STANDARD, Format.LARGE})))
    return Problem(orders=tuple(orders if orders is not None else (order("A"), order("B"), order("C"))),
                   lines=lines, calendar=Calendar(blocks=tuple(blocks)), weights=weights())


def pm_block(line_id, start, end):
    return Block(line_id=line_id, start=start, end=end, kind=BlockKind.PM)
