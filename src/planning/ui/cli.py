"""Command line: plan a generated week with the reference engine and write the report. Composition root only."""
from __future__ import annotations

import argparse
import dataclasses
from typing import Optional, Sequence

from planning.contract import InkSheet, Order, OrderType, Priority, Format
from planning.engines.greedy import GreedyEngine
from planning.engines.greedy.timeline import changeover_between
from planning.synthetic import generate
from planning.synthetic.generator import SHEETS

from .report import TEXT, render_report


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m planning.ui", description="Write an HTML report of a planned week.")
    ap.add_argument("--seed", type=int, default=1, help="seed of the synthetic week (default 1)")
    ap.add_argument("--orders", type=int, default=22, help="number of orders (default 22)")
    ap.add_argument("--lang", choices=sorted(TEXT), default="es", help="language of the report (default es)")
    ap.add_argument("--out", default="plan.html", help="output file (default plan.html)")
    args = ap.parse_args(argv)

    problem = generate(seed=args.seed, n_orders=args.orders)
    plan, trace = GreedyEngine().plan_with_trace(problem)

    def sheet_changeover(a: InkSheet, b: InkSheet) -> float:
        """Minutes to go from sheet a to sheet b on the same can size, using the engine's own rule."""
        def probe(sheet: InkSheet) -> Order:
            return Order(id="x", sku="x", type=OrderType.CUSTOMER, format=Format.STANDARD, pallets=1, ship_hour=1.0,
                         priority=Priority.A, run_hours=1.0, ink_sheet=sheet)
        return changeover_between(probe(a), probe(b), problem.weights).hours * 60

    title = "%s (seed %d)" % (TEXT[args.lang]["title"], args.seed)
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write(render_report(problem, plan, title=title, lang=args.lang, changeover_minutes=sheet_changeover,
                                 sheet_labels={s: "S%d" % (i + 1) for i, s in enumerate(SHEETS)}, trace=trace))
    print("wrote %s" % args.out)
    return 0
