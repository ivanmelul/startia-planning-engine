"""Placement search of the reference (greedy) engine: where one order goes, who is worst off, who may yield.

A faithful port of the demo (decision P9 = A): it protects one order at a time, with no look-ahead, and it
reads the live backlog for the service level. The only deliberate difference is in ``apply_shed``, which
restores the state instead of losing an order if the second search fails (a branch the demo cannot reach,
because the first search already proved a placement exists).
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import cmp_to_key
from typing import Dict, FrozenSet, List, Mapping, NamedTuple, Optional, Sequence, Tuple

from planning.contract import Format, Order, OrderType, Priority, Problem
from planning.explain import Rejection

from .timeline import METRIC_KEYS, Context, Sim, simulate

_RANK = {Priority.A: 1, Priority.B: 2, Priority.C: 3, Priority.D: 4}


def rank(priority: Priority) -> int:
    return _RANK[priority]


def reconcile_rule_order(order: Sequence[str]) -> Tuple[str, ...]:
    """Keep known keys in the given order, drop unknown ones and append the missing ones."""
    kept = [k for k in order if k in METRIC_KEYS]
    return tuple(kept + [k for k in METRIC_KEYS if k not in kept])


@dataclass(frozen=True)
class Rules:
    ctx: Context
    lines: Tuple[str, ...]
    formats: Mapping[str, FrozenSet[Format]]
    campaigns: Mapping[str, Tuple[Tuple[float, float, Format], ...]]
    rule_order: Tuple[str, ...]

    @staticmethod
    def from_problem(p: Problem) -> "Rules":
        camp: Dict[str, List[Tuple[float, float, Format]]] = {}
        for c in p.calendar.campaigns:
            camp.setdefault(c.line_id, []).append((c.start, c.end, c.format))
        return Rules(Context.from_problem(p), tuple(l.id for l in p.lines), {l.id: l.formats for l in p.lines},
                     {k: tuple(v) for k, v in camp.items()}, reconcile_rule_order(p.weights.rule_order))


@dataclass
class State:
    schedule: Dict[str, List[str]]
    backlog: List[str]
    rolled: List[str]


@dataclass(frozen=True)
class Worst:
    id: str
    line: Optional[str]
    from_backlog: bool
    over_by: Optional[float] = None


@dataclass(frozen=True)
class Placement:
    line: str
    idx: int
    ids: Tuple[str, ...]
    sim: Optional[Sim]
    same_line: bool = False
    after_id: Optional[str] = None


Candidate = Placement


CRITERIA = ("only_option", "service_level", "rule:<key>", "same_line", "earliest_finish", "generation_order")


def decisive_criterion(a: Candidate, b: Candidate, target_id: str, rule_order: Sequence[str]) -> str:
    """The first criterion that tells two positions apart, in the order the engine applies them."""
    if a.sim.rate != b.sim.rate:
        return "service_level"
    for key in rule_order:
        if a.sim.metrics[key] != b.sim.metrics[key]:
            return "rule:" + key
    if a.same_line != b.same_line:
        return "same_line"
    if a.sim.ends[target_id] != b.sim.ends[target_id]:
        return "earliest_finish"
    return "generation_order"


def sort_candidates(cands: Sequence[Candidate], target_id: str, rule_order: Sequence[str]) -> List[Candidate]:
    """Highest service level, then fewest violations rule by rule, then the same line, then the earliest finish.
    The sort is stable: a full tie keeps generation order (line order, then insertion index)."""
    def cmp(a: Candidate, b: Candidate) -> float:
        crit = decisive_criterion(a, b, target_id, rule_order)
        if crit == "service_level":
            return b.sim.rate - a.sim.rate
        if crit.startswith("rule:"):
            key = crit[5:]
            return a.sim.metrics[key] - b.sim.metrics[key]
        if crit == "same_line":
            return -1 if a.same_line else 1
        if crit == "earliest_finish":
            return a.sim.ends[target_id] - b.sim.ends[target_id]
        return 0
    return sorted(cands, key=cmp_to_key(cmp))


def campaign_format_ok(rules: Rules, line_id: str, fmt: Format, start: float, end: float) -> bool:
    segs = rules.campaigns.get(line_id)
    if not segs:
        return True          # not a swing line, or no campaign data: it never blocks
    return all((s_end <= start or s_start >= end) or s_fmt == fmt for s_start, s_end, s_fmt in segs)


def campaign_offender(rules: Rules, hyp: Mapping[str, Sequence[str]], sim: Sim) -> Optional[Tuple[str, str]]:
    """The first (line, order) whose run breaks its campaign, or None. Every order on every swing line counts,
    not only the one being placed."""
    for line_id in rules.campaigns:
        for oid in hyp.get(line_id, ()):
            s, e = sim.starts.get(oid), sim.ends.get(oid)
            if s is None or e is None:
                continue
            if not campaign_format_ok(rules, line_id, rules.ctx.orders[oid].format, s, e):
                return line_id, oid
    return None


def hyp_campaign_compliant(rules: Rules, hyp: Mapping[str, Sequence[str]], sim: Sim) -> bool:
    return campaign_offender(rules, hyp, sim) is None


@dataclass(frozen=True)
class Evaluation:
    placement: Placement
    rejection: Optional[Rejection]
    newly_late: Tuple[str, ...] = ()


class Evaluated(NamedTuple):
    items: List[Evaluation]
    skipped: List[Tuple[str, str]]       # (line, reason) for lines that do not admit the format
    before_ends: Dict[str, float]        # end of every scheduled order before the placement (with_effects only)


def evaluate_candidates(rules: Rules, st: State, worst: Worst, with_effects: bool = False) -> Evaluated:
    """Try every insertion position of the order on every eligible line, keeping the verdict on each one."""
    target = rules.ctx.orders[worst.id]
    before = simulate(rules.ctx, st.schedule, 0).ends if with_effects else {}
    items: List[Evaluation] = []
    skipped: List[Tuple[str, str]] = []
    for line_id in rules.lines:
        if target.format not in rules.formats[line_id]:
            skipped.append((line_id, "format"))
            continue
        base = [i for i in st.schedule[line_id] if i != worst.id]
        for idx in range(len(base) + 1):
            ids = tuple(base[:idx] + [worst.id] + base[idx:])
            hyp: Dict[str, List[str]] = {}
            for other in rules.lines:
                if other == line_id:
                    hyp[other] = list(ids)
                elif other == worst.line:
                    hyp[other] = [i for i in st.schedule[other] if i != worst.id]
                else:
                    hyp[other] = list(st.schedule[other])
            sim = simulate(rules.ctx, hyp, len(st.backlog))
            end = sim.ends.get(worst.id)
            rejection: Optional[Rejection] = None
            if end is None or end > target.ship_hour:
                rejection = Rejection("ship_date", worst.id, line_id, end, target.ship_hour)
            else:
                offender = campaign_offender(rules, hyp, sim)
                if offender is not None:
                    rejection = Rejection("campaign", offender[1], offender[0])
            late: Tuple[str, ...] = ()
            if with_effects:
                late = tuple(oid for oid, new_end in sim.ends.items()
                             if oid != worst.id and oid in before and before[oid] <= rules.ctx.orders[oid].ship_hour
                             and new_end > rules.ctx.orders[oid].ship_hour)
            items.append(Evaluation(Candidate(line_id, idx, ids, sim, line_id == worst.line,
                                              ids[idx - 1] if idx > 0 else None), rejection, late))
    return Evaluated(items, skipped, before)


def rank_valid(evaluated: Evaluated, target_id: str, rule_order: Sequence[str]) -> List[Evaluation]:
    """The valid positions, best first (the single place where the engine's preference is applied)."""
    valid = [e for e in evaluated.items if e.rejection is None]
    order = sort_candidates([e.placement for e in valid], target_id, rule_order)
    by_placement = {id(e.placement): e for e in valid}
    return [by_placement[id(p)] for p in order]


def find_best_placement(rules: Rules, st: State, worst: Worst) -> Optional[Placement]:
    ranked = rank_valid(evaluate_candidates(rules, st, worst), worst.id, rules.rule_order)
    return ranked[0].placement if ranked else None


def worst_late_order(rules: Rules, st: State) -> Optional[Worst]:
    ends = simulate(rules.ctx, st.schedule, 0).ends
    late: List[Worst] = []
    for line_id, ids in st.schedule.items():
        for oid in ids:
            over = ends[oid] - rules.ctx.orders[oid].ship_hour
            if over > 0:
                late.append(Worst(oid, line_id, False, over))
    late.sort(key=lambda w: -w.over_by)      # stable: ties keep line, then position order
    return late[0] if late else None


def worst_unprotected_order(rules: Rules, st: State) -> Optional[Worst]:
    late = worst_late_order(rules, st)
    if late is not None:
        return late
    if not st.backlog:
        return None
    first = min(st.backlog, key=lambda oid: rules.ctx.orders[oid].ship_hour)   # min keeps the first on ties
    return Worst(first, None, True)


def is_sheddable_for(worst: Order, cand: Order) -> bool:
    if cand.type is OrderType.REPLENISHMENT and worst.type is OrderType.CUSTOMER:
        return True
    if cand.type is not worst.type:
        return False
    return rank(cand.priority) > rank(worst.priority)


@dataclass(frozen=True)
class ShedCandidate:
    id: str
    line: str
    order: Order


def shed_pool(rules: Rules, st: State, worst: Worst) -> List[ShedCandidate]:
    target = rules.ctx.orders[worst.id]
    pool = [ShedCandidate(oid, line_id, rules.ctx.orders[oid])
            for line_id in rules.lines if target.format in rules.formats[line_id]
            for oid in st.schedule[line_id]
            if oid != worst.id and is_sheddable_for(target, rules.ctx.orders[oid])]
    pool.sort(key=lambda c: (0 if c.order.type is OrderType.REPLENISHMENT else 1,
                             -rank(c.order.priority), c.order.run_hours))
    return pool


def find_sheddable_candidate(rules: Rules, st: State, worst: Worst) -> Optional[ShedCandidate]:
    for cand in shed_pool(rules, st, worst):
        saved = list(st.schedule[cand.line])
        st.schedule[cand.line] = [x for x in saved if x != cand.id]
        try:
            plan = find_best_placement(rules, st, worst)
        finally:
            st.schedule[cand.line] = saved
        if plan is not None:
            return cand
    return None


def apply_fix(st: State, worst: Worst, placement: Placement) -> None:
    if worst.from_backlog:
        st.backlog.remove(worst.id)
    else:
        st.schedule[worst.line].remove(worst.id)
    st.schedule[placement.line] = list(placement.ids)


def apply_shed(rules: Rules, st: State, worst: Worst, shed: Order, shed_line: str) -> Optional[Placement]:
    saved = ({k: list(v) for k, v in st.schedule.items()}, list(st.backlog), list(st.rolled))
    st.schedule[shed_line].remove(shed.id)
    st.rolled.append(shed.id)
    if worst.from_backlog:
        st.backlog.remove(worst.id)
    else:
        st.schedule[worst.line].remove(worst.id)
    placement = find_best_placement(rules, st, worst)
    if placement is None:                       # unreachable in the demo's own flow; never lose an order
        st.schedule, st.backlog, st.rolled = saved[0], saved[1], saved[2]
        return None
    st.schedule[placement.line] = list(placement.ids)
    return placement
