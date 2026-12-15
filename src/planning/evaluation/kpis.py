"""The evaluator: indicators and validation of a plan, independent of any engine.

It receives a problem and a plan and nothing else, so any two engines (or a human's plan) are judged by the
same rules. Where it differs from an engine's internal numbers it says so (for example the service level never
counts an unassigned order twice).
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Dict, List, Optional, Tuple

from planning.contract import WEEK_HOURS, Order, Plan, Problem, Run
from planning.contract.testing import hard_violations

TARGET = 98.0       # service level at or above which the week is good
AMBER = 95.0        # at or above: attention; below: critical
SLACK_WARN_HOURS = 6.0


class Status(Enum):
    GOOD = "good"
    WARN = "warn"
    CRITICAL = "critical"
    ROLLED = "rolled"


class Band(Enum):
    GOOD = "good"
    WARN = "warn"
    CRITICAL = "critical"


@dataclass(frozen=True)
class LineStats:
    run_hours: float
    changeover_hours: float
    blocked_hours: float
    utilization: float      # (run + changeover) / (week - blocked); this evaluator's own definition


@dataclass(frozen=True)
class Report:
    service_level: float
    band: Band
    on_time: int
    counted: int
    statuses: Dict[str, Status]
    status_counts: Dict[Status, int]
    changeover_hours: float
    changeover_estimated: bool
    lines: Dict[str, LineStats]
    lines_running: int
    after_week: Tuple[str, ...]      # orders whose run ends after hour 168 (the contract sets no week limit)
    violations: List[str]


def order_status(order: Order, run: Optional[Run], rolled: bool) -> Status:
    if rolled:
        return Status.ROLLED
    if run is None or run.end > order.ship_hour:
        return Status.CRITICAL
    if order.ship_hour - run.end <= SLACK_WARN_HOURS:
        return Status.WARN
    return Status.GOOD


def service_band(rate: float) -> Band:
    if rate >= TARGET:
        return Band.GOOD
    if rate >= AMBER:
        return Band.WARN
    return Band.CRITICAL


def validate(problem: Problem, plan: Plan) -> List[str]:
    """Hard-constraint breaches, from the single definition in the contract kit."""
    return hard_violations(problem, plan)


def _blocked_hours(problem: Problem, line_id: str) -> float:
    spans = sorted((b.start, min(WEEK_HOURS, b.end)) for b in problem.calendar.blocks
                   if b.line_id == line_id and b.end > 0 and b.start < WEEK_HOURS)
    total, cursor = 0.0, 0.0        # the cursor also cuts anything before hour 0
    for start, end in spans:
        start = max(start, cursor)
        if end > start:
            total += end - start
            cursor = end
    return total


def evaluate(problem: Problem, plan: Plan) -> Report:
    runs: Dict[str, Run] = {}
    for r in plan.runs:
        runs.setdefault(r.order_id, r)
    rolled = set(plan.rolled)

    statuses: Dict[str, Status] = {}
    on_time = counted = 0
    for o in problem.orders:
        st = order_status(o, runs.get(o.id), o.id in rolled)
        statuses[o.id] = st
        if st is Status.ROLLED:
            continue
        counted += 1
        if o.id in runs and runs[o.id].end <= o.ship_hour:
            on_time += 1
    rate = on_time / counted * 100 if counted else 100.0

    counts = {s: 0 for s in Status}
    for st in statuses.values():
        counts[st] += 1

    co_by_line: Dict[str, float] = {}
    for co in plan.changeovers:
        co_by_line[co.line_id] = co_by_line.get(co.line_id, 0.0) + co.minutes / 60
    lines: Dict[str, LineStats] = {}
    for line in problem.lines:
        run_h = sum(r.end - r.start for r in plan.runs if r.line_id == line.id)
        co_h = co_by_line.get(line.id, 0.0)
        blocked = _blocked_hours(problem, line.id)
        available = WEEK_HOURS - blocked
        lines[line.id] = LineStats(run_h, co_h, blocked, (run_h + co_h) / available if available > 0 else 0.0)

    return Report(
        service_level=rate, band=service_band(rate), on_time=on_time, counted=counted, statuses=statuses,
        status_counts=counts, changeover_hours=sum(co_by_line.values()),
        changeover_estimated=problem.weights.estimated or any(c.estimated for c in plan.changeovers),
        lines=lines, lines_running=len({x.line_id for x in plan.runs}),
        after_week=tuple(o.id for o in problem.orders if o.id in runs and runs[o.id].end > WEEK_HOURS),
        violations=validate(problem, plan))


def _positions(plan: Plan) -> Dict[str, Tuple[str, Optional[str]]]:
    by_line: Dict[str, List[Run]] = {}
    for r in plan.runs:
        by_line.setdefault(r.line_id, []).append(r)
    out: Dict[str, Tuple[str, Optional[str]]] = {}
    for line_id, rs in by_line.items():
        previous = None
        for r in sorted(rs, key=lambda x: (x.start, x.end)):
            out.setdefault(r.order_id, (line_id, previous))
            previous = r.order_id
    return out


def distance(problem: Problem, a: Plan, b: Plan) -> float:
    """Fraction of orders whose place differs: another line, another predecessor, or unassigned in one plan only."""
    if not problem.orders:
        return 0.0
    pa, pb = _positions(a), _positions(b)
    moved = sum(1 for o in problem.orders if pa.get(o.id) != pb.get(o.id))
    return moved / len(problem.orders)


def meets_baseline(candidate: Report, baseline: Report) -> bool:
    """The pilot's quality bar: a valid plan whose service level equals or beats the baseline's."""
    return not candidate.violations and candidate.service_level >= baseline.service_level
