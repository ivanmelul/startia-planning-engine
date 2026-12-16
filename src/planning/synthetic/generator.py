"""Deterministic synthetic problems: the same shape as a real week, invented values.

Nothing here comes from a customer. The same seed always gives the same problem, on any machine.
"""
from __future__ import annotations

import random
from typing import List

from planning.contract import (
    Block, BlockKind, Buffer, Calendar, CampaignSegment, Format, InkSheet, Line, Order, OrderType,
    Priority, Problem, Tone, Weights,
)

# Lines in the demo's order: two sleek, two standard, then two swing lines that run standard and large.
LINES = (
    Line(id="L1", formats=frozenset({Format.SLEEK})),
    Line(id="L2", formats=frozenset({Format.SLEEK})),
    Line(id="L3", formats=frozenset({Format.STANDARD})),
    Line(id="L4", formats=frozenset({Format.STANDARD})),
    Line(id="L5", formats=frozenset({Format.STANDARD, Format.LARGE})),
    Line(id="L6", formats=frozenset({Format.STANDARD, Format.LARGE})),
)

# Pallets per hour by format.
RATE = {Format.SLEEK: 2.0, Format.STANDARD: 2.5, Format.LARGE: 1.5}

# Six ink sheets: same set, one station apart, all different; both tones; two varnishes and categories.
SHEETS = (
    InkSheet(("I1", "I2", "I3"), Tone.DARK, "C1", "V1", "beverage"),
    InkSheet(("I1", "I2", "I3"), Tone.LIGHT, "C1", "V1", "beverage"),
    InkSheet(("I1", "I2", "I4"), Tone.DARK, "C1", "V2", "beverage"),
    InkSheet(("I5", "I6", "I7"), Tone.LIGHT, "C2", "V1", "retort"),
    InkSheet(("I5", "I6", "I7"), Tone.DARK, "C2", "V2", "retort"),
    InkSheet(("I8", "I9", "I3"), Tone.LIGHT, "C2", "V2", "beverage"),
)


def default_weights() -> Weights:
    return Weights(baseline_min=30.0, ink_station_min=10.0, inner_coat_min=15.0, varnish_min=15.0,
                   size_min=45.0, category_min=60.0,
                   rule_order=("ink_family", "tone", "varnish", "category"), estimated=True)


def default_calendar() -> Calendar:
    return Calendar(
        blocks=(Block("L3", 60.0, 66.0, BlockKind.PM), Block("L5", 84.0, 96.0, BlockKind.CONVERSION)),
        # L5 converts mid-week; L6 has no campaign data on purpose (it must never block a placement).
        campaigns=(CampaignSegment("L5", 0.0, 84.0, Format.STANDARD),
                   CampaignSegment("L5", 96.0, 168.0, Format.LARGE)),
    )


def _cycle(items: List, n: int, rng: random.Random) -> List:
    out = [items[i % len(items)] for i in range(n)]
    rng.shuffle(out)
    return out


def generate(seed: int, n_orders: int = 22) -> Problem:
    """Build a problem. With 8 or more orders every format, priority, order type and tone is present."""
    rng = random.Random(seed)
    formats = _cycle([Format.STANDARD, Format.SLEEK, Format.LARGE], n_orders, rng)
    priorities = _cycle(list(Priority), n_orders, rng)
    sheets = _cycle(list(SHEETS), n_orders, rng)
    missing = rng.randrange(n_orders)

    orders, buffers = [], []
    for i in range(n_orders):
        fmt = formats[i]
        pallets = rng.randint(8, 60)
        replenishment = i % 4 == 3
        ship = float(rng.randint(30, 168))
        if replenishment:
            ship = 168.0 + rng.randint(24, 120)
        sku = "SKU-%03d" % (i + 1)
        orders.append(Order(
            id="O%03d" % (i + 1), sku=sku,
            type=OrderType.REPLENISHMENT if replenishment else OrderType.CUSTOMER,
            format=fmt, pallets=pallets, ship_hour=ship, priority=priorities[i],
            run_hours=round(pallets / RATE[fmt], 2),
            ink_sheet=None if i == missing else sheets[i]))
        buffers.append(Buffer(sku=sku, on_hand=float(rng.randint(0, 40)), safety=20.0,
                              weekly_demand=float(rng.randint(5, 30))))

    return Problem(orders=tuple(orders), lines=LINES, calendar=default_calendar(),
                   weights=default_weights(), buffers=tuple(buffers))
