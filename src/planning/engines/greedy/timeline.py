"""Time math of the reference (greedy) engine: changeovers, layout of a line and simulation of a plan.

A faithful port of the demo's behaviour, quirks included (decision P9 = A). The single place where run times
are computed is ``layout_line``: the search and the final plan both use it (contract guarantee 6).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

from planning.contract import Format, Order, Problem, Weights

METRIC_KEYS = ("ink_family", "tone", "varnish", "category")


def _zero_metrics() -> Dict[str, int]:
    return {k: 0 for k in METRIC_KEYS}


def size_code(fmt: Format) -> str:
    """Standard and sleek cans share a size; large cans do not."""
    return "large" if fmt is Format.LARGE else "regular"


@dataclass(frozen=True)
class Changeover:
    hours: float
    metrics: Dict[str, int]
    estimated: bool
    parts: Tuple[Tuple[str, int, float], ...] = ()   # (what, how many, minutes): for the explanation only


def changeover_between(prev: Optional[Order], nxt: Order, w: Weights) -> Changeover:
    if prev is None:
        return Changeover(0.0, _zero_metrics(), False)
    if prev.ink_sheet is None or nxt.ink_sheet is None:
        if prev.format is nxt.format:
            hours, why = 0.5, "estimated_same_format"
        elif size_code(prev.format) == size_code(nxt.format):
            hours, why = 0.75, "estimated_same_size"
        else:
            hours, why = 2.0, "estimated_other_size"
        return Changeover(hours, _zero_metrics(), True, ((why, 1, hours * 60),))

    a, b = prev.ink_sheet, nxt.ink_sheet
    stations = sum(
        1 for i in range(max(len(a.inks), len(b.inks), 3))
        if (a.inks[i] if i < len(a.inks) else None) != (b.inks[i] if i < len(b.inks) else None))
    minutes = w.baseline_min + stations * w.ink_station_min
    parts: List[Tuple[str, int, float]] = [("baseline", 1, w.baseline_min)]
    if stations:
        parts.append(("ink_family", stations, stations * w.ink_station_min))
    tone = 1 if (a.tone.value == "dark" and b.tone.value == "light") else 0   # a violation that costs no time
    if a.inner_coat != b.inner_coat:
        minutes += w.inner_coat_min
        parts.append(("inner_coat", 1, w.inner_coat_min))
    varnish = int(a.outer_varnish != b.outer_varnish)
    if varnish:
        minutes += w.varnish_min
        parts.append(("varnish", 1, w.varnish_min))
    if size_code(prev.format) != size_code(nxt.format):
        minutes += w.size_min
        parts.append(("size", 1, w.size_min))
    category = int(a.category != b.category)
    if category:
        minutes += w.category_min
        parts.append(("category", 1, w.category_min))
    if tone:
        parts.append(("tone", 1, 0.0))
    return Changeover(minutes / 60, {"ink_family": stations, "tone": tone, "varnish": varnish,
                                     "category": category}, False, tuple(parts))


def next_available_start(blocks: Sequence[Tuple[float, float]], cursor: float, duration: float) -> float:
    """Push `cursor` past every block the item would overlap. Blocks are half-open and chased in list order."""
    start, moved = cursor, True
    while moved:
        moved = False
        for b_start, b_end in blocks:
            if start < b_end and start + duration > b_start:
                start, moved = b_end, True
    return start


@dataclass(frozen=True)
class Context:
    orders: Mapping[str, Order]
    blocks: Mapping[str, Tuple[Tuple[float, float], ...]]
    weights: Weights

    @staticmethod
    def from_problem(p: Problem) -> "Context":
        blocks: Dict[str, List[Tuple[float, float]]] = {}
        for b in p.calendar.blocks:
            blocks.setdefault(b.line_id, []).append((b.start, b.end))
        return Context({o.id: o for o in p.orders}, {k: tuple(v) for k, v in blocks.items()}, p.weights)


@dataclass(frozen=True)
class LineLayout:
    starts: Dict[str, float]
    ends: Dict[str, float]
    changeovers: Tuple[Tuple[str, str, Changeover, float, float], ...]   # (before, after, changeover, start, end)
    changeover_hours: float
    metrics: Dict[str, int]


def layout_line(ctx: Context, line_id: str, ids: Sequence[str]) -> LineLayout:
    blocks = ctx.blocks.get(line_id, ())
    cursor, prev = 0.0, None
    starts: Dict[str, float] = {}
    ends: Dict[str, float] = {}
    cos: List[Tuple[str, str, Changeover, float, float]] = []
    co_hours, metrics = 0.0, _zero_metrics()
    for oid in ids:
        o = ctx.orders[oid]
        if prev is not None:
            co = changeover_between(prev, o, ctx.weights)
            cursor = next_available_start(blocks, cursor, co.hours)   # the changeover must fit in one gap
            co_start = cursor
            cursor += co.hours
            co_hours += co.hours
            for k in METRIC_KEYS:
                metrics[k] += co.metrics[k]
            cos.append((prev.id, o.id, co, co_start, cursor))
        cursor = next_available_start(blocks, cursor, o.run_hours)
        starts[oid], ends[oid] = cursor, cursor + o.run_hours
        cursor = ends[oid]
        prev = o
    return LineLayout(starts, ends, tuple(cos), co_hours, metrics)


@dataclass(frozen=True)
class Sim:
    rate: float
    on_time: int
    total: int
    starts: Dict[str, float]
    ends: Dict[str, float]
    changeover_hours: float
    metrics: Dict[str, int]


def simulate(ctx: Context, hyp: Mapping[str, Sequence[str]], backlog_len: int) -> Sim:
    """Lay out every line of a hypothetical plan. `backlog_len` is read by the caller from the live state,
    never from `hyp`: unassigned orders count in the denominator and are never on time (a demo quirk)."""
    starts: Dict[str, float] = {}
    ends: Dict[str, float] = {}
    co_hours, metrics = 0.0, _zero_metrics()
    for line_id, ids in hyp.items():
        lay = layout_line(ctx, line_id, ids)
        starts.update(lay.starts)
        ends.update(lay.ends)
        co_hours += lay.changeover_hours
        for k in METRIC_KEYS:
            metrics[k] += lay.metrics[k]
    total = on = 0
    for ids in hyp.values():
        for oid in ids:
            total += 1
            if ends.get(oid) is not None and ends[oid] <= ctx.orders[oid].ship_hour:
                on += 1
    total += backlog_len
    rate = on / total * 100 if total else 100.0
    return Sim(rate, on, total, starts, ends, co_hours, metrics)
