"""Hand-computed expectations for the greedy engine's time math (weights: 30/10/15/15/45/60 minutes)."""
import dataclasses

import pytest

from planning.contract import Block, BlockKind, Calendar, Format, InkSheet, Priority, Problem, Tone
from planning.engines.greedy.timeline import (
    Context, changeover_between, layout_line, next_available_start, simulate,
)
from planning.synthetic.generator import SHEETS, default_weights
from planning.synthetic import scenarios
import factories as f  # tests/contract/factories.py via conftest path


W = default_weights()


def _o(oid, sheet, fmt=Format.STANDARD, hours=10.0, ship=100.0):
    o = f.order(oid, fmt=fmt, hours=hours, ship=ship)
    return dataclasses.replace(o, ink_sheet=sheet)


def co(prev, nxt):
    return changeover_between(prev, nxt, W)


def test_no_previous_order_means_no_changeover():
    r = co(None, _o("A", SHEETS[0]))
    assert r.hours == 0 and r.estimated is False
    assert r.metrics == {"ink_family": 0, "tone": 0, "varnish": 0, "category": 0}


def test_identical_orders_cost_only_the_baseline():
    r = co(_o("A", SHEETS[0]), _o("B", SHEETS[0]))
    assert r.hours == pytest.approx(30 / 60)
    assert all(v == 0 for v in r.metrics.values())


def test_one_ink_station_and_the_varnish_change():
    r = co(_o("A", SHEETS[0]), _o("B", SHEETS[2]))      # (I1,I2,I3,V1) -> (I1,I2,I4,V2)
    assert r.hours == pytest.approx((30 + 10 + 15) / 60)
    assert r.metrics == {"ink_family": 1, "tone": 0, "varnish": 1, "category": 0}


def test_dark_to_light_is_a_violation_that_costs_no_time():
    r = co(_o("A", SHEETS[0]), _o("B", SHEETS[1]))
    assert r.hours == pytest.approx(30 / 60)
    assert r.metrics["tone"] == 1


def test_light_to_dark_is_not_a_violation():
    assert co(_o("A", SHEETS[1]), _o("B", SHEETS[0])).metrics["tone"] == 0


def test_inner_coat_stations_tone_and_category_together():
    r = co(_o("A", SHEETS[0]), _o("B", SHEETS[3]))       # 3 stations, inner coat, dark->light, category
    assert r.hours == pytest.approx((30 + 30 + 15 + 60) / 60)
    assert r.metrics == {"ink_family": 3, "tone": 1, "varnish": 0, "category": 1}


def test_format_swing_costs_time_only_when_the_can_size_changes():
    std, sleek, large = Format.STANDARD, Format.SLEEK, Format.LARGE
    base = 30 / 60
    assert co(_o("A", SHEETS[0], std), _o("B", SHEETS[0], sleek)).hours == pytest.approx(base)
    assert co(_o("A", SHEETS[0], std), _o("B", SHEETS[0], large)).hours == pytest.approx(base + 45 / 60)


def test_ink_stations_are_compared_by_position():
    swapped = InkSheet(("I2", "I1", "I3"), Tone.DARK, "C1", "V1", "beverage")
    assert co(_o("A", SHEETS[0]), _o("B", swapped)).metrics["ink_family"] == 2


def test_a_missing_station_counts_as_empty_so_a_shorter_sheet_differs_by_the_extra_station():
    # The demo compares at least 3 positions, but positions missing on both sides are equal, so that minimum
    # never changes a result (an equivalent mutant: it is not pinned by a test on purpose).
    short = InkSheet(("I1", "I2"), Tone.DARK, "C1", "V1", "beverage")
    assert co(_o("A", short), _o("B", short)).metrics["ink_family"] == 0
    assert co(_o("A", short), _o("B", SHEETS[0])).metrics["ink_family"] == 1


@pytest.mark.parametrize("a,b,hours", [
    (Format.STANDARD, Format.STANDARD, 0.5), (Format.STANDARD, Format.SLEEK, 0.75),
    (Format.STANDARD, Format.LARGE, 2.0), (Format.SLEEK, Format.LARGE, 2.0)])
def test_missing_ink_data_on_either_side_uses_the_coarse_estimate(a, b, hours):
    for missing_first in (True, False):
        pa, pb = (None, SHEETS[0]) if missing_first else (SHEETS[0], None)
        r = co(_o("A", pa, a), _o("B", pb, b))
        assert r.hours == pytest.approx(hours) and r.estimated is True
        assert all(v == 0 for v in r.metrics.values())


def test_next_available_start_without_blocks_is_the_cursor():
    assert next_available_start([], 5.0, 3.0) == 5.0


def test_a_run_that_overlaps_a_block_moves_to_its_end():
    assert next_available_start([(10.0, 20.0)], 8.0, 5.0) == 20.0


def test_touching_a_block_is_allowed_on_both_sides():
    assert next_available_start([(10.0, 20.0)], 5.0, 5.0) == 5.0
    assert next_available_start([(10.0, 20.0)], 20.0, 5.0) == 20.0


def test_blocks_are_chased_in_list_order_until_nothing_overlaps():
    assert next_available_start([(30.0, 40.0), (10.0, 20.0), (20.0, 30.0)], 8.0, 5.0) == 40.0


def test_a_zero_duration_item_strictly_inside_a_block_is_pushed():
    assert next_available_start([(10.0, 20.0)], 15.0, 0.0) == 20.0


def _ctx(orders, blocks=()):
    p = Problem(orders=tuple(orders), lines=(f.problem().lines[0],), calendar=Calendar(blocks=tuple(blocks)),
                weights=W)
    return Context.from_problem(p)


def test_the_first_order_starts_at_hour_zero_and_runs_are_back_to_back_after_changeovers():
    ctx = _ctx([_o("A", SHEETS[0], hours=10), _o("B", SHEETS[0], hours=4)])
    lay = layout_line(ctx, "L1", ["A", "B"])
    assert (lay.starts["A"], lay.ends["A"]) == (0.0, 10.0)
    assert lay.starts["B"] == pytest.approx(10.5) and lay.ends["B"] == pytest.approx(14.5)
    assert lay.changeover_hours == pytest.approx(0.5)


def test_a_changeover_cannot_straddle_a_block_and_the_wait_is_not_counted():
    ctx = _ctx([_o("A", SHEETS[0], hours=10), _o("B", SHEETS[0], hours=4)],
               blocks=[Block("L1", 10.0, 12.0, BlockKind.PM)])
    lay = layout_line(ctx, "L1", ["A", "B"])
    assert lay.starts["B"] == pytest.approx(12.5)
    assert lay.changeover_hours == pytest.approx(0.5)


def test_the_first_run_is_pushed_past_a_block_that_covers_hour_zero():
    ctx = _ctx([_o("A", SHEETS[0], hours=4)], blocks=[Block("L1", 0.0, 6.0, BlockKind.PM)])
    assert layout_line(ctx, "L1", ["A"]).starts["A"] == 6.0


def test_simulate_counts_on_time_with_the_boundary_inclusive_and_unassigned_as_never_on_time():
    ctx = _ctx([_o("A", SHEETS[0], hours=10, ship=10.0), _o("B", SHEETS[0], hours=4, ship=14.0)])
    sim = simulate(ctx, {"L1": ["A", "B"]}, backlog_len=0)
    assert (sim.on_time, sim.total) == (1, 2)           # B ends at 14.5 > 14.0
    assert sim.rate == 1 / 2 * 100
    assert simulate(ctx, {"L1": ["A"]}, backlog_len=2).total == 3
    assert simulate(ctx, {"L1": ["A"]}, backlog_len=2).rate == 1 / 3 * 100


def test_simulate_with_nothing_scheduled_is_a_full_service_level():
    assert simulate(_ctx([]), {"L1": []}, backlog_len=0).rate == 100.0


def test_simulate_sums_the_rule_metrics_over_every_line():
    ctx = _ctx([_o("A", SHEETS[0]), _o("B", SHEETS[3]), _o("C", SHEETS[3])])
    sim = simulate(ctx, {"L1": ["A", "B", "C"]}, backlog_len=0)
    assert sim.metrics["ink_family"] == 3 and sim.metrics["category"] == 1


# ---- what each changeover is made of, and when it happens (for the explanation, not for the decision) -----------------

def test_a_changeover_lists_its_parts_with_their_minutes():
    r = co(_o("A", SHEETS[0]), _o("B", SHEETS[3]))       # 3 stations, inner coat, dark -> light, category
    assert r.parts == (("baseline", 1, 30.0), ("ink_family", 3, 30.0), ("inner_coat", 1, 15.0),
                       ("category", 1, 60.0), ("tone", 1, 0.0))
    assert sum(m for _, _, m in r.parts) == pytest.approx(r.hours * 60)


def test_varnish_and_can_size_are_parts_too():
    r = co(_o("A", SHEETS[0], Format.STANDARD), _o("B", SHEETS[2], Format.LARGE))
    assert r.parts == (("baseline", 1, 30.0), ("ink_family", 1, 10.0), ("varnish", 1, 15.0), ("size", 1, 45.0))


def test_identical_orders_have_only_the_baseline_part_and_the_first_order_has_none():
    assert co(_o("A", SHEETS[0]), _o("B", SHEETS[0])).parts == (("baseline", 1, 30.0),)
    assert co(None, _o("A", SHEETS[0])).parts == ()


@pytest.mark.parametrize("a,b,key,minutes", [
    (Format.STANDARD, Format.STANDARD, "estimated_same_format", 30.0),
    (Format.STANDARD, Format.SLEEK, "estimated_same_size", 45.0),
    (Format.STANDARD, Format.LARGE, "estimated_other_size", 120.0)])
def test_a_coarse_estimate_is_a_single_part_that_says_which_estimate(a, b, key, minutes):
    r = co(_o("A", None, a), _o("B", SHEETS[0], b))
    assert r.parts == ((key, 1, minutes),)


def test_the_layout_records_when_each_changeover_starts_and_ends_even_when_pushed_past_a_block():
    ctx = _ctx([_o("A", SHEETS[0], hours=10), _o("B", SHEETS[0], hours=4)],
               blocks=[Block("L1", 10.0, 12.0, BlockKind.PM)])
    lay = layout_line(ctx, "L1", ["A", "B"])
    (before, after, change, start, end), = lay.changeovers
    assert (before, after, start, end) == ("A", "B", 12.0, 12.5) and change.hours == pytest.approx(0.5)
