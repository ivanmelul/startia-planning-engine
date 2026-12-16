import pytest

from planning.contract import BlockKind, Format, OrderType, Priority, Tone
from planning.contract.testing import check_engine_contract, hard_violations
from planning.synthetic import generate
from tests_support import SerialEngine, OverlapEngine


def test_the_same_seed_gives_the_same_problem():
    assert generate(seed=7) == generate(seed=7)


def test_different_seeds_give_different_problems():
    assert generate(seed=7) != generate(seed=8)


def test_default_size_has_22_unique_orders_and_6_lines():
    p = generate(seed=1)
    assert len(p.orders) == 22
    assert len({o.id for o in p.orders}) == 22
    assert [l.id for l in p.lines] == ["L1", "L2", "L3", "L4", "L5", "L6"]


def test_lines_follow_the_demo_order_sleek_then_standard_then_swing():
    p = generate(seed=1)
    formats = {l.id: l.formats for l in p.lines}
    assert formats["L1"] == formats["L2"] == frozenset({Format.SLEEK})
    assert formats["L3"] == formats["L4"] == frozenset({Format.STANDARD})
    assert formats["L5"] == formats["L6"] == frozenset({Format.STANDARD, Format.LARGE})


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_every_order_format_is_admitted_by_some_line(seed):
    p = generate(seed=seed)
    admitted = set().union(*[l.formats for l in p.lines])
    assert all(o.format in admitted for o in p.orders)


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_the_shapes_the_rules_need_are_always_present(seed):
    p = generate(seed=seed)
    assert {o.type for o in p.orders} == {OrderType.CUSTOMER, OrderType.REPLENISHMENT}
    assert {o.priority for o in p.orders} == set(Priority)
    assert {o.format for o in p.orders} == set(Format)
    tones = {o.ink_sheet.tone for o in p.orders if o.has_ink_data}
    assert tones == {Tone.LIGHT, Tone.DARK}


def test_exactly_one_order_lacks_ink_data():
    assert sum(not o.has_ink_data for o in generate(seed=1).orders) == 1


def test_replenishment_orders_ship_after_the_week():
    p = generate(seed=1)
    assert all(o.ship_hour > 168 for o in p.orders if o.type is OrderType.REPLENISHMENT)
    assert all(o.ship_hour <= 168 for o in p.orders if o.type is OrderType.CUSTOMER)


def test_calendar_has_a_pm_block_a_conversion_block_and_campaigns_on_one_swing_line_only():
    p = generate(seed=1)
    assert {b.kind for b in p.calendar.blocks} == {BlockKind.PM, BlockKind.CONVERSION}
    assert {c.line_id for c in p.calendar.campaigns} == {"L5"}
    pm = [b for b in p.calendar.blocks if b.kind is BlockKind.PM]
    assert [b.line_id for b in pm] == ["L3"]                 # maintenance on the first standard line


def test_stress_size_is_supported():
    p = generate(seed=1, n_orders=126)
    assert len(p.orders) == 126 and len({o.id for o in p.orders}) == 126


def test_weights_are_marked_estimated():
    assert generate(seed=1).weights.estimated is True


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_generated_problems_are_consumable_by_the_contract_kit(seed):
    check_engine_contract(SerialEngine(), generate(seed=seed))


def test_the_kit_still_fails_on_realistic_data():
    p = generate(seed=1)
    assert hard_violations(p, OverlapEngine().plan(p))
