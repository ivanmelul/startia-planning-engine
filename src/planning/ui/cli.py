"""Command line: plan a generated week with the reference engine and write the report. Composition root only."""
from __future__ import annotations

import argparse
from typing import Optional, Sequence

from planning.engines.greedy import GreedyEngine
from planning.synthetic import generate

from .report import render_report


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m planning.ui", description="Write an HTML report of a planned week.")
    ap.add_argument("--seed", type=int, default=1, help="seed of the synthetic week (default 1)")
    ap.add_argument("--orders", type=int, default=22, help="number of orders (default 22)")
    ap.add_argument("--out", default="plan.html", help="output file (default plan.html)")
    args = ap.parse_args(argv)
    problem = generate(seed=args.seed, n_orders=args.orders)
    plan = GreedyEngine().plan(problem)
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write(render_report(problem, plan, title="Weekly production plan (seed %d)" % args.seed))
    print("wrote %s" % args.out)
    return 0
