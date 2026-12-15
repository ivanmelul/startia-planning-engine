"""Data model of the engine contract (docs/architecture/engine-contract.md).

Everything is immutable. Time is measured in hours from Monday 00:00 (hour 0) to Sunday 24:00 (hour 168).
Values that were not measured are never invented: a missing ink sheet is ``None`` and weights carry an
``estimated`` flag.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import FrozenSet, Optional, Tuple

WEEK_HOURS = 168.0


class Format(Enum):
    SLEEK = "sleek"
    STANDARD = "standard"
    LARGE = "large"


class Priority(Enum):
    A = "A"
    B = "B"
    C = "C"
    D = "D"


class OrderType(Enum):
    CUSTOMER = "customer"
    REPLENISHMENT = "replenishment"


class Tone(Enum):
    LIGHT = "light"
    DARK = "dark"


class BlockKind(Enum):
    PM = "pm"
    CONVERSION = "conversion"


@dataclass(frozen=True)
class InkSheet:
    inks: Tuple[str, ...]
    tone: Tone
    inner_coat: str
    outer_varnish: str
    category: str


@dataclass(frozen=True)
class Order:
    id: str
    sku: str
    type: OrderType
    format: Format
    pallets: int
    ship_hour: float
    priority: Priority
    run_hours: float
    ink_sheet: Optional[InkSheet] = None

    def __post_init__(self) -> None:
        if self.pallets <= 0:
            raise ValueError("pallets must be positive")
        if self.run_hours <= 0:
            raise ValueError("run_hours must be positive")

    @property
    def has_ink_data(self) -> bool:
        return self.ink_sheet is not None


@dataclass(frozen=True)
class Line:
    id: str
    formats: FrozenSet[Format]

    def __post_init__(self) -> None:
        if not self.formats:
            raise ValueError("a line needs at least one format in formats")


@dataclass(frozen=True)
class Block:
    line_id: str
    start: float
    end: float
    kind: BlockKind

    def __post_init__(self) -> None:
        if self.end <= self.start:
            raise ValueError("a block must have its end after its start")


@dataclass(frozen=True)
class CampaignSegment:
    line_id: str
    start: float
    end: float
    format: Format


@dataclass(frozen=True)
class Calendar:
    blocks: Tuple[Block, ...] = ()
    campaigns: Tuple[CampaignSegment, ...] = ()


@dataclass(frozen=True)
class Weights:
    baseline_min: float
    ink_station_min: float
    inner_coat_min: float
    varnish_min: float
    size_min: float
    category_min: float
    rule_order: Tuple[str, ...]
    estimated: bool


@dataclass(frozen=True)
class Buffer:
    sku: str
    on_hand: float
    safety: float
    weekly_demand: float


@dataclass(frozen=True)
class Problem:
    orders: Tuple[Order, ...]
    lines: Tuple[Line, ...]
    calendar: Calendar
    weights: Weights
    buffers: Tuple[Buffer, ...] = ()

    def __post_init__(self) -> None:
        ids = [o.id for o in self.orders]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate order id")
        line_ids = [l.id for l in self.lines]
        if len(set(line_ids)) != len(line_ids):
            raise ValueError("duplicate line id")


@dataclass(frozen=True)
class Run:
    order_id: str
    line_id: str
    start: float
    end: float

    def __post_init__(self) -> None:
        if self.end < self.start:
            raise ValueError("a run must have its end after its start")


@dataclass(frozen=True)
class Changeover:
    line_id: str
    before_id: str
    after_id: str
    minutes: float
    reasons: Tuple[str, ...]
    estimated: bool


@dataclass(frozen=True)
class ConversionProposal:
    line_id: str
    hour: float
    format: Format


@dataclass(frozen=True)
class Plan:
    runs: Tuple[Run, ...]
    changeovers: Tuple[Changeover, ...]
    unassigned: Tuple[str, ...]
    rolled: Tuple[str, ...]
    conversion_proposals: Tuple[ConversionProposal, ...] = ()


@dataclass(frozen=True)
class Suggestion:
    plan: Plan
    order_id: str
    shed_order_id: Optional[str] = None
