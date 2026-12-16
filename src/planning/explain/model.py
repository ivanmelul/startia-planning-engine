"""A neutral record of how an engine decided where each order goes.

Engines produce it; the report reads it. Neither imports the other. Everything is immutable. It carries facts
only (numbers, ids, the criterion that decided); the words that explain them live in the interface.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Optional, Tuple


@dataclass(frozen=True)
class Rejection:
    kind: str                     # "ship_date": the order would finish after its ship date; "campaign": wrong format
    order_id: str                 # the order that breaks the rule (the target, or another one pushed into a campaign)
    line_id: str
    end: Optional[float] = None   # ship_date: when the order would finish
    limit: Optional[float] = None  # ship_date: its ship date


@dataclass(frozen=True)
class Displacement:
    order_id: str
    old_end: float
    new_end: float
    ship_hour: float
    newly_late: bool              # on time before, late now


@dataclass(frozen=True)
class CandidateTrace:
    line_id: str
    index: int                    # insertion position in the line, 0 = first
    after_id: Optional[str]       # the order that would come right before
    before_id: Optional[str]      # the order that would come right after
    target_end: Optional[float]
    rejection: Optional[Rejection]
    service_level: float
    on_time: int
    counted: int
    metrics: Mapping[str, int]
    same_line: bool              # the order was already on this line
    newly_late: Tuple[str, ...]   # other orders that would go from on time to late

    @property
    def valid(self) -> bool:
        return self.rejection is None


@dataclass(frozen=True)
class QueueItem:
    order_id: str
    position: int                 # 1-based
    sort_values: Tuple[Tuple[str, object], ...]


@dataclass(frozen=True)
class Decision:
    order_id: str
    queue: str                    # "customers" or "replenishment"
    queue_position: int
    outcome: str                  # "placed", "unassigned" or "rolled"
    skipped_lines: Tuple[Tuple[str, str], ...]     # lines that do not admit the order's format: (line, reason)
    candidates: Tuple[CandidateTrace, ...]         # every position tried, in generation order
    ranking: Tuple[int, ...]      # indices into `candidates` of the valid ones, best first
    winner: Optional[int]
    runner_up: Optional[int]
    decisive: Optional[str]       # why the winner beat the runner-up (see planning.engines.greedy.search.CRITERIA)
    displaced: Tuple[Displacement, ...]            # orders the winning position pushes later


@dataclass(frozen=True)
class ChangeoverTrace:
    """One changeover of the final plan: when it happens and what it is made of."""
    line_id: str
    before_id: str
    after_id: str
    start: float
    end: float
    minutes: float
    parts: Tuple[Tuple[str, int, float], ...]   # (what, how many, minutes), e.g. ("varnish", 1, 15.0)
    estimated: bool


@dataclass(frozen=True)
class Trace:
    engine: str
    initial_queue: Tuple[QueueItem, ...]
    queues: Tuple[Tuple[str, Tuple[QueueItem, ...]], ...]
    decisions: Tuple[Decision, ...]
    rule_order: Tuple[str, ...]
    changeovers: Tuple[ChangeoverTrace, ...] = ()
