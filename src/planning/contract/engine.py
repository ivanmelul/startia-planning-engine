"""The engine interface. Any object that satisfies it can be swapped in; see the contract document."""
from __future__ import annotations

from typing import Optional, Protocol

from .types import Plan, Problem, Suggestion


class Engine(Protocol):
    """Pure and deterministic: no network, no files, no clock, no unseeded randomness."""

    def plan(self, problem: Problem) -> Plan:
        """Recompute the whole plan from scratch."""

    def suggest_fix(self, problem: Problem, plan: Plan, order_id: str) -> Optional[Suggestion]:
        """Suggest where to put one order, or None when nothing feasible exists."""

    def autofill(self, problem: Problem, plan: Plan) -> Plan:
        """Complete a partial plan."""
