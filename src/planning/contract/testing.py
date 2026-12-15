"""Contract test kit: run it against any engine to check the guarantees of the contract.

Covers guarantees 1, 2, 5 and 7, plus the rule that every order appears exactly once. Guarantees 3 and 4
need scenario datasets and arrive with the first real engine.
"""
from __future__ import annotations

from typing import Dict, List

from .types import Plan, Problem

_EPS = 1e-9


def hard_violations(problem: Problem, plan: Plan) -> List[str]:
    """Return one message per breach of a hard constraint; an empty list means the plan is valid."""
    out: List[str] = []
    orders = {o.id: o for o in problem.orders}
    lines = {l.id: l for l in problem.lines}

    seen: Dict[str, int] = {}
    for oid in [r.order_id for r in plan.runs] + list(plan.unassigned) + list(plan.rolled):
        seen[oid] = seen.get(oid, 0) + 1
    for oid in orders:
        if seen.get(oid, 0) != 1:
            out.append("partition: order %s appears %d times" % (oid, seen.get(oid, 0)))
    for oid in seen:
        if oid not in orders:
            out.append("partition: unknown order %s" % oid)

    by_line: Dict[str, list] = {}
    for run in plan.runs:
        line = lines.get(run.line_id)
        order = orders.get(run.order_id)
        if line is None:
            out.append("unknown line %s" % run.line_id)
            continue
        if order is not None and order.format not in line.formats:
            out.append("format: order %s (%s) is not admitted on line %s" % (order.id, order.format.value, line.id))
        for b in problem.calendar.blocks:
            if b.line_id == run.line_id and run.start < b.end - _EPS and run.end > b.start + _EPS:
                out.append("blocked: run of %s on %s overlaps a %s block" % (run.order_id, run.line_id, b.kind.value))
        by_line.setdefault(run.line_id, []).append(run)

    for line_id, runs in by_line.items():
        runs = sorted(runs, key=lambda r: (r.start, r.end))
        for prev, nxt in zip(runs, runs[1:]):
            if nxt.start < prev.end - _EPS:
                out.append("overlap: %s and %s on line %s" % (prev.order_id, nxt.order_id, line_id))
    return out


def check_engine_contract(engine, problem: Problem) -> None:
    """Raise AssertionError naming the guarantee an engine breaks on this problem."""
    first = engine.plan(problem)
    second = engine.plan(problem)
    assert first == second, "determinism: two calls with the same input returned different plans"

    violations = hard_violations(problem, first)
    assert not violations, "plan breaks hard constraints: " + "; ".join(violations)

    before = len(violations)
    filled = engine.autofill(problem, first)
    after = hard_violations(problem, filled)
    assert len(after) <= before, "autofill left the plan worse on hard constraints: " + "; ".join(after)

    for order in problem.orders:
        suggestion = engine.suggest_fix(problem, first, order.id)
        if suggestion is None:
            continue
        worse = hard_violations(problem, suggestion.plan)
        assert len(worse) <= before, "suggest_fix(%s) left the plan worse on hard constraints: %s" % (
            order.id, "; ".join(worse))
