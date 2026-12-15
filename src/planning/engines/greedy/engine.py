"""The reference engine: the demo's greedy behind the engine contract (decision P9 = A, defects included).

Pure and deterministic. The plan is held as a state (schedule per line, backlog, rolled); every run time comes
from ``timeline.layout_line``, the same function the search uses (contract guarantee 6).
"""
from __future__ import annotations

from typing import Dict, List, Optional

from planning.contract import Changeover, OrderType, Plan, Problem, Run, Suggestion

from . import search
from .search import Rules, State, Worst
from .timeline import METRIC_KEYS, layout_line


def _reasons(metrics: Dict[str, int], estimated_by_missing_data: bool) -> tuple:
    out = tuple("%s=%d" % (k, metrics[k]) for k in METRIC_KEYS if metrics[k])
    return out or (("ink_data_missing",) if estimated_by_missing_data else ())


def _to_plan(rules: Rules, st: State) -> Plan:
    runs: List[Run] = []
    changeovers: List[Changeover] = []
    for line_id in rules.lines:
        lay = layout_line(rules.ctx, line_id, st.schedule[line_id])
        runs.extend(Run(oid, line_id, lay.starts[oid], lay.ends[oid]) for oid in st.schedule[line_id])
        for before, after, co in lay.changeovers:
            changeovers.append(Changeover(line_id, before, after, co.hours * 60, _reasons(co.metrics, co.estimated),
                                          co.estimated or rules.ctx.weights.estimated))
    return Plan(runs=tuple(runs), changeovers=tuple(changeovers), unassigned=tuple(st.backlog),
                rolled=tuple(st.rolled))


def _from_plan(rules: Rules, plan: Plan) -> State:
    schedule: Dict[str, List[str]] = {line_id: [] for line_id in rules.lines}
    for run in sorted(plan.runs, key=lambda r: (r.start, r.end)):
        if run.line_id not in schedule:
            raise ValueError("unknown line %s in the plan" % run.line_id)
        schedule[run.line_id].append(run.order_id)
    return State(schedule, list(plan.unassigned), list(plan.rolled))


def _autofill(rules: Rules, st: State) -> None:
    orders = rules.ctx.orders

    def key(oid: str):
        return (search.rank(orders[oid].priority), orders[oid].ship_hour)

    customers = sorted([i for i in st.backlog if orders[i].type is OrderType.CUSTOMER], key=key)
    replenishment = sorted([i for i in st.backlog if orders[i].type is OrderType.REPLENISHMENT], key=key)
    for oid in customers:
        placement = search.find_best_placement(rules, st, Worst(oid, None, True))
        if placement is None:
            continue                       # stays in the backlog; the demo never retries it
        st.backlog.remove(oid)
        st.schedule[placement.line] = list(placement.ids)
    for oid in replenishment:
        placement = search.find_best_placement(rules, st, Worst(oid, None, True))
        st.backlog.remove(oid)
        if placement is None:
            st.rolled.append(oid)          # a replenishment that does not fit rolls to next week
            continue
        st.schedule[placement.line] = list(placement.ids)


class GreedyEngine:
    """Implements the engine contract (`planning.contract.Engine`)."""

    def plan(self, problem: Problem) -> Plan:
        rules = Rules.from_problem(problem)
        backlog = sorted((o.id for o in problem.orders),
                         key=lambda oid: (rules.ctx.orders[oid].ship_hour, search.rank(rules.ctx.orders[oid].priority)))
        st = State({line_id: [] for line_id in rules.lines}, backlog, [])
        _autofill(rules, st)
        return _to_plan(rules, st)

    def autofill(self, problem: Problem, plan: Plan) -> Plan:
        rules = Rules.from_problem(problem)
        st = _from_plan(rules, plan)
        _autofill(rules, st)
        return _to_plan(rules, st)

    def suggest_fix(self, problem: Problem, plan: Plan, order_id: str) -> Optional[Suggestion]:
        rules = Rules.from_problem(problem)
        if order_id not in rules.ctx.orders:
            return None
        st = _from_plan(rules, plan)
        if order_id in st.backlog:
            worst = Worst(order_id, None, True)
        else:
            line_id = next((l for l, ids in st.schedule.items() if order_id in ids), None)
            if line_id is None:
                return None                # rolled orders are not part of this week
            worst = Worst(order_id, line_id, False)
        placement = search.find_best_placement(rules, st, worst)
        if placement is not None:
            search.apply_fix(st, worst, placement)
            return Suggestion(_to_plan(rules, st), order_id, None)
        shed = search.find_sheddable_candidate(rules, st, worst)
        if shed is not None and search.apply_shed(rules, st, worst, shed.order, shed.line) is not None:
            return Suggestion(_to_plan(rules, st), order_id, shed.id)
        return None

    def worst_unprotected_order(self, problem: Problem, plan: Plan) -> Optional[str]:
        """The order the demo would try to fix first: the most overrunning one, else the earliest-shipping unassigned."""
        rules = Rules.from_problem(problem)
        worst = search.worst_unprotected_order(rules, _from_plan(rules, plan))
        return worst.id if worst else None
