"""Toy engines: some honour the contract, some break exactly one guarantee on purpose."""
from planning.contract import Plan, Run


class _Base:
    def suggest_fix(self, problem, plan, order_id):
        return None

    def autofill(self, problem, plan):
        return plan


def _empty(problem):
    return Plan(runs=(), changeovers=(), unassigned=tuple(o.id for o in problem.orders), rolled=())


class UnassignedEngine(_Base):
    """Honest and useless: leaves everything unassigned."""
    def plan(self, problem):
        return _empty(problem)


class SerialEngine(_Base):
    """Honest: one order after another on the first eligible line, skipping blocked windows."""
    def plan(self, problem):
        cursor = {line.id: 0.0 for line in problem.lines}
        runs, unassigned = [], []
        for o in problem.orders:
            line = next((l for l in problem.lines if o.format in l.formats), None)
            if line is None:
                unassigned.append(o.id)
                continue
            start = cursor[line.id]
            moved = True
            while moved:
                moved = False
                for b in problem.calendar.blocks:
                    if b.line_id == line.id and start < b.end and start + o.run_hours > b.start:
                        start, moved = b.end, True
            runs.append(Run(order_id=o.id, line_id=line.id, start=start, end=start + o.run_hours))
            cursor[line.id] = start + o.run_hours
        return Plan(runs=tuple(runs), changeovers=(), unassigned=tuple(unassigned), rolled=())


class OverlapEngine(_Base):
    """Breaks guarantee 1: every order starts at hour 0 on the same line."""
    def plan(self, problem):
        line = problem.lines[0]
        runs = tuple(Run(order_id=o.id, line_id=line.id, start=0.0, end=o.run_hours) for o in problem.orders)
        return Plan(runs=runs, changeovers=(), unassigned=(), rolled=())


class BlockedWindowEngine(_Base):
    """Breaks guarantee 1: ignores the calendar blocks."""
    def plan(self, problem):
        line = problem.lines[0]
        t, runs = 0.0, []
        for o in problem.orders:
            runs.append(Run(order_id=o.id, line_id=line.id, start=t, end=t + o.run_hours))
            t += o.run_hours
        return Plan(runs=tuple(runs), changeovers=(), unassigned=(), rolled=())


class WrongFormatEngine(_Base):
    """Breaks guarantee 2: puts every order on the first line, whatever its format."""
    def plan(self, problem):
        line = problem.lines[0]
        t, runs = 0.0, []
        for o in problem.orders:
            runs.append(Run(order_id=o.id, line_id=line.id, start=t, end=t + o.run_hours))
            t += o.run_hours
        return Plan(runs=tuple(runs), changeovers=(), unassigned=(), rolled=())


class NondeterministicEngine(_Base):
    """Breaks guarantee 5: the plan changes between two calls with the same input."""
    def __init__(self):
        self.calls = 0

    def plan(self, problem):
        self.calls += 1
        if self.calls % 2:
            return _empty(problem)
        return SerialEngine().plan(problem)


class WorseningAutofillEngine(SerialEngine):
    """Breaks guarantee 7: autofill returns a plan that violates a hard constraint."""
    def autofill(self, problem, plan):
        return OverlapEngine().plan(problem)
