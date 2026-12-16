"""The reference engine: the demo's greedy behind the engine contract (decision P9 = A, defects included).

Pure and deterministic. The plan is held as a state (schedule per line, backlog, rolled); every run time comes
from ``timeline.layout_line``, the same function the search uses (contract guarantee 6).
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from planning.contract import Changeover, OrderType, Plan, Problem, Run, Suggestion
from planning.explain import CandidateTrace, ChangeoverTrace, Decision, Displacement, QueueItem, Trace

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
        for before, after, co, _, _ in lay.changeovers:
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


class _Recorder:
    """Collects what the engine tried, in the order it tried it. Passing none costs nothing."""

    def __init__(self) -> None:
        self.decisions: List[Decision] = []
        self.queues: List[Tuple[str, Tuple[QueueItem, ...]]] = []


def _items(rules: Rules, ids: List[str], names: Tuple[str, ...]) -> Tuple[QueueItem, ...]:
    def values(oid: str):
        o = rules.ctx.orders[oid]
        known = {"priority": o.priority.value, "ship_hour": o.ship_hour}
        return tuple((n, known[n]) for n in names)
    return tuple(QueueItem(oid, i + 1, values(oid)) for i, oid in enumerate(ids))


def _decision(rules: Rules, oid: str, queue: str, position: int, ev: search.Evaluated,
              ranked: List[search.Evaluation]) -> Decision:
    candidates = []
    for e in ev.items:
        p = e.placement
        after = p.ids[p.idx + 1] if p.idx + 1 < len(p.ids) else None
        candidates.append(CandidateTrace(p.line, p.idx, p.after_id, after, p.sim.ends.get(oid), e.rejection,
                                         p.sim.rate, p.sim.on_time, p.sim.total, dict(p.sim.metrics), p.same_line,
                                         e.newly_late))
    where = {id(e): i for i, e in enumerate(ev.items)}
    ranking = tuple(where[id(e)] for e in ranked)
    winner = ranking[0] if ranking else None
    runner_up = ranking[1] if len(ranking) > 1 else None
    decisive = None
    displaced: List[Displacement] = []
    if winner is not None:
        decisive = ("only_option" if runner_up is None else
                    search.decisive_criterion(ranked[0].placement, ranked[1].placement, oid, rules.rule_order))
        for other, new_end in ranked[0].placement.sim.ends.items():
            old_end = ev.before_ends.get(other)
            if other != oid and old_end is not None and new_end > old_end + 1e-9:
                ship = rules.ctx.orders[other].ship_hour
                displaced.append(Displacement(other, old_end, new_end, ship, old_end <= ship < new_end))
    outcome = "placed" if winner is not None else ("rolled" if queue == "replenishment" else "unassigned")
    return Decision(oid, queue, position, outcome, tuple(ev.skipped), tuple(candidates), ranking, winner, runner_up,
                    decisive, tuple(displaced))


def _place(rules: Rules, st: State, oid: str, rec: Optional[_Recorder], queue: str, position: int):
    """The engine's choice for one unassigned order; the same code path whether or not it is being recorded."""
    ev = search.evaluate_candidates(rules, st, Worst(oid, None, True), with_effects=rec is not None)
    ranked = search.rank_valid(ev, oid, rules.rule_order)
    if rec is not None:
        rec.decisions.append(_decision(rules, oid, queue, position, ev, ranked))
    return ranked[0].placement if ranked else None


def _autofill(rules: Rules, st: State, rec: Optional[_Recorder] = None) -> None:
    orders = rules.ctx.orders

    def key(oid: str):
        return (search.rank(orders[oid].priority), orders[oid].ship_hour)

    customers = sorted([i for i in st.backlog if orders[i].type is OrderType.CUSTOMER], key=key)
    replenishment = sorted([i for i in st.backlog if orders[i].type is OrderType.REPLENISHMENT], key=key)
    if rec is not None:
        rec.queues = [("customers", _items(rules, customers, ("priority", "ship_hour"))),
                      ("replenishment", _items(rules, replenishment, ("priority", "ship_hour")))]
    for position, oid in enumerate(customers, 1):
        placement = _place(rules, st, oid, rec, "customers", position)
        if placement is None:
            continue                       # stays in the backlog; the demo never retries it
        st.backlog.remove(oid)
        st.schedule[placement.line] = list(placement.ids)
    for position, oid in enumerate(replenishment, 1):
        placement = _place(rules, st, oid, rec, "replenishment", position)
        st.backlog.remove(oid)
        if placement is None:
            st.rolled.append(oid)          # a replenishment that does not fit rolls to next week
            continue
        st.schedule[placement.line] = list(placement.ids)


def _changeover_trace(rules: Rules, st: State) -> Tuple[ChangeoverTrace, ...]:
    out: List[ChangeoverTrace] = []
    for line_id in rules.lines:
        for before, after, co, start, end in layout_line(rules.ctx, line_id, st.schedule[line_id]).changeovers:
            out.append(ChangeoverTrace(line_id, before, after, start, end, co.hours * 60, co.parts,
                                       co.estimated or rules.ctx.weights.estimated))
    return tuple(out)


class GreedyEngine:
    """Implements the engine contract (`planning.contract.Engine`)."""

    def plan(self, problem: Problem) -> Plan:
        return self._plan(problem, None)[0]

    def plan_with_trace(self, problem: Problem) -> Tuple[Plan, Trace]:
        """The same plan `plan` returns, plus a record of every position tried for every order and why one won."""
        plan, trace = self._plan(problem, _Recorder())
        return plan, trace

    def _plan(self, problem: Problem, rec: Optional[_Recorder]) -> Tuple[Plan, Optional[Trace]]:
        rules = Rules.from_problem(problem)
        backlog = sorted((o.id for o in problem.orders),
                         key=lambda oid: (rules.ctx.orders[oid].ship_hour, search.rank(rules.ctx.orders[oid].priority)))
        st = State({line_id: [] for line_id in rules.lines}, list(backlog), [])
        _autofill(rules, st, rec)
        trace = None if rec is None else Trace(
            "greedy", _items(rules, backlog, ("ship_hour", "priority")), tuple(rec.queues), tuple(rec.decisions),
            rules.rule_order, _changeover_trace(rules, st))
        return _to_plan(rules, st), trace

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
