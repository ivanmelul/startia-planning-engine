"""The contract kit must be able to FAIL: each broken engine is caught by exactly the guarantee it breaks."""
import pytest

from planning.contract.testing import check_engine_contract, hard_violations
from factories import order, pm_block, problem
from planning.contract import Format
import stub_engines as stubs


def _mixed():
    return problem(orders=[order("A"), order("B", fmt=Format.LARGE), order("C")],
                   blocks=[pm_block("L1", 5.0, 8.0)])


@pytest.mark.parametrize("engine", [stubs.UnassignedEngine(), stubs.SerialEngine()])
def test_honest_engines_pass_the_contract(engine):
    check_engine_contract(engine, _mixed())


def test_overlapping_runs_are_rejected():
    with pytest.raises(AssertionError, match="overlap: "):
        check_engine_contract(stubs.OverlapEngine(), problem())


def test_a_run_inside_a_blocked_window_is_rejected():
    with pytest.raises(AssertionError, match="blocked: "):
        check_engine_contract(stubs.BlockedWindowEngine(), problem(blocks=[pm_block("L1", 5.0, 8.0)]))


def test_a_run_on_a_line_that_does_not_admit_its_format_is_rejected():
    with pytest.raises(AssertionError, match="format: "):
        check_engine_contract(stubs.WrongFormatEngine(), _mixed())


def test_a_nondeterministic_engine_is_rejected():
    with pytest.raises(AssertionError, match="determinis"):
        check_engine_contract(stubs.NondeterministicEngine(), _mixed())


def test_autofill_that_breaks_a_hard_constraint_is_rejected():
    with pytest.raises(AssertionError, match="autofill"):
        check_engine_contract(stubs.WorseningAutofillEngine(), _mixed())


def test_hard_violations_is_empty_for_a_valid_plan_and_names_each_breach():
    p = _mixed()
    assert hard_violations(p, stubs.SerialEngine().plan(p)) == []
    assert any(v.startswith("overlap: ") for v in hard_violations(p, stubs.OverlapEngine().plan(p)))
    assert any(v.startswith("format: ") for v in hard_violations(p, stubs.WrongFormatEngine().plan(p)))
