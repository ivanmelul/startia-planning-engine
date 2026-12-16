"""The report is a pure function: problem + plan (+ optional reference) in, one self-contained HTML string out."""
import dataclasses
import pathlib
from html.parser import HTMLParser

import pytest

from planning.contract import Block, BlockKind, Calendar, Changeover, Format, Line, Plan, Problem, Run
from planning.synthetic.generator import default_weights
from planning.ui import hour_label, main, render_report
import factories as f

STD = Format.STANDARD


def mk(orders, blocks=()):
    lines = (Line(id="L1", formats=frozenset({STD})), Line(id="L2", formats=frozenset({STD})))
    return Problem(orders=tuple(orders), lines=lines, calendar=Calendar(blocks=tuple(blocks)),
                   weights=default_weights())


def plan(runs=(), unassigned=(), rolled=(), changeovers=()):
    return Plan(runs=tuple(runs), changeovers=tuple(changeovers), unassigned=tuple(unassigned), rolled=tuple(rolled))


def run(oid, line, start, end):
    return Run(order_id=oid, line_id=line, start=start, end=end)


# ---- hour labels --------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("hour,label", [(0.0, "Mon 00:00"), (25.5, "Tue 01:30"), (167.99, "Sun 23:59"),
                                         (168.0, "Sun 24:00"), (200.0, "Tue 08:00 (+1w)")])
def test_hour_label(hour, label):
    assert hour_label(hour) == label


# ---- content --------------------------------------------------------------------------------------------------------

def _good():
    p = mk([f.order("A", ship=100), f.order("B", ship=100)])
    return p, plan(runs=[run("A", "L1", 0, 10), run("B", "L2", 0, 10)])


def test_the_report_shows_the_service_level_with_its_band_in_words():
    html = render_report(*_good())
    assert "100.0%" in html and "Good" in html


def test_every_run_is_a_bar_positioned_by_its_share_of_the_168_hour_week_and_labelled_by_status():
    p = mk([f.order("A", ship=100), f.order("B", ship=10)])
    html = render_report(p, plan(runs=[run("A", "L1", 0, 84), run("B", "L2", 84, 100)]))
    assert 'left:0.000%;width:50.000%' in html
    assert 'class="bar status-good"' in html or 'status-good' in html
    assert "status-critical" in html                      # B ends at 100 and ships at 10
    assert "B" in html and "Critical" in html


def test_blocked_windows_are_drawn_with_their_own_class_and_position():
    p = mk([f.order("A")], blocks=[Block("L1", 84.0, 168.0, BlockKind.PM)])
    html = render_report(p, plan(runs=[run("A", "L1", 0, 10)]))
    assert 'class="block block-pm"' in html and "left:50.000%;width:50.000%" in html


def test_unassigned_and_rolled_orders_are_listed_by_id():
    p = mk([f.order("U1"), f.order("R1")])
    html = render_report(p, plan(unassigned=["U1"], rolled=["R1"]))
    assert "Unassigned orders" in html and "U1" in html and "Replenishments rolled to next week" in html and "R1" in html


def test_an_order_table_gives_the_times_in_words_and_the_slack():
    p = mk([f.order("A", ship=24.0)])
    html = render_report(p, plan(runs=[run("A", "L1", 0, 10)]))
    assert "Mon 00:00" in html and "Mon 10:00" in html and "Tue 00:00" in html and "14.0" in html


def test_violations_are_listed_when_the_plan_breaks_a_hard_constraint():
    p = mk([f.order("A"), f.order("B")])
    html = render_report(p, plan(runs=[run("A", "L1", 0, 10), run("B", "L1", 5, 15)]))
    assert "overlap: " in html and "Hard constraints" in html


def test_a_clean_plan_says_so():
    assert "No hard-constraint problems" in render_report(*_good())


def test_the_estimated_note_appears_only_when_an_input_is_a_guess():
    exact = dataclasses.replace(default_weights(), estimated=False)
    p, pl = _good()
    p_exact = dataclasses.replace(p, weights=exact)
    assert "some inputs are guesses" not in render_report(p_exact, pl)
    assert "some inputs are guesses" in render_report(p, pl)


# ---- reference comparison ---------------------------------------------------------------------------------------------

def test_with_a_reference_the_report_shows_the_distance_and_whether_it_meets_the_baseline():
    p = mk([f.order("A", ship=100), f.order("B", ship=100)])
    candidate = plan(runs=[run("A", "L1", 0, 10), run("B", "L2", 0, 10)])
    reference = plan(runs=[run("A", "L2", 0, 10), run("B", "L1", 0, 10)])
    html = render_report(p, candidate, reference=reference)
    assert "Against the reference" in html and "100%" in html and "Meets the baseline" in html


def test_without_a_reference_there_is_no_comparison_block():
    assert "Against the reference" not in render_report(*_good())


def test_a_candidate_below_the_reference_is_reported_as_not_meeting_the_baseline():
    p = mk([f.order("A", ship=100), f.order("B", ship=100)])
    good = plan(runs=[run("A", "L1", 0, 10), run("B", "L2", 0, 10)])
    bad = plan(runs=[run("A", "L1", 0, 10)], unassigned=["B"])
    assert "Does not meet the baseline" in render_report(p, bad, reference=good)


# ---- safety and form ---------------------------------------------------------------------------------------------------------

def test_ids_are_escaped_so_a_hostile_order_id_cannot_inject_markup():
    p = mk([f.order("<script>alert(1)</script>")])
    html = render_report(p, plan(runs=[run("<script>alert(1)</script>", "L1", 0, 10)]))
    assert "<script>alert" not in html and "&lt;script&gt;" in html


def test_the_report_is_self_contained():
    html = render_report(*_good()).lower()
    for needle in ("http://", "https://", "<link", " src=", "@import", "url("):
        assert needle not in html


def test_the_report_is_mobile_ready_and_has_both_color_schemes():
    html = render_report(*_good())
    assert '<meta name="viewport" content="width=device-width, initial-scale=1">' in html
    assert "prefers-color-scheme: dark" in html and '<html lang="en">' in html


class _Balance(HTMLParser):
    VOID = {"meta", "br", "hr", "img", "input", "link"}

    def __init__(self):
        super().__init__()
        self.stack, self.errors = [], []

    def handle_starttag(self, tag, attrs):
        if tag not in self.VOID:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if not self.stack or self.stack[-1] != tag:
            self.errors.append(tag)
        else:
            self.stack.pop()


def test_the_markup_is_balanced():
    p = mk([f.order("A", ship=10), f.order("B")], blocks=[Block("L1", 50.0, 60.0, BlockKind.PM)])
    html = render_report(p, plan(runs=[run("A", "L1", 0, 20)], unassigned=["B"],
                                 changeovers=[Changeover("L1", "A", "B", 30.0, (), True)]))
    b = _Balance()
    b.feed(html)
    assert b.errors == [] and b.stack == []


def test_an_empty_week_renders():
    html = render_report(mk([]), plan())
    assert "100.0%" in html


def test_the_report_module_does_not_import_any_engine():
    src = pathlib.Path(__file__).resolve().parents[2] / "src" / "planning" / "ui" / "report.py"
    assert "engines" not in src.read_text() and "greedy" not in src.read_text()


# ---- the command line ----------------------------------------------------------------------------------------------------------

def test_the_command_writes_a_report_for_a_generated_week(tmp_path):
    out = tmp_path / "week.html"
    assert main(["--seed", "1", "--lang", "en", "--out", str(out)]) == 0
    text = out.read_text()
    assert "Service level" in text and "O001" in text


def test_the_command_can_size_the_week(tmp_path):
    out = tmp_path / "week.html"
    main(["--seed", "2", "--orders", "10", "--out", str(out)])
    assert "O010" in out.read_text() and "O011" not in out.read_text()


def test_runs_that_end_after_the_week_are_called_out_instead_of_silently_clipped():
    p = mk([f.order("LATEWEEK", ship=500), f.order("OK", ship=500)])
    html = render_report(p, plan(runs=[run("OK", "L1", 0, 10), run("LATEWEEK", "L1", 170, 180)]))
    assert "Runs that end after the week" in html and "LATEWEEK" in html


def test_a_plan_inside_the_week_has_no_after_the_week_section():
    assert "Runs that end after the week" not in render_report(*_good())


def test_bars_sit_in_a_lane_that_leaves_room_for_the_line_name():
    html = render_report(*_good())
    assert 'class="lane"' in html and 'class="rowname"' in html


def test_the_status_is_the_second_column_so_it_stays_visible_on_a_phone():
    html = render_report(*_good())
    assert html.index("<th>Order</th><th>Status</th><th>Type</th>") > 0


def test_the_timeline_says_it_can_be_swiped():
    assert "Swipe" in render_report(*_good())


@pytest.mark.parametrize("hour,label", [(9.9999, "Mon 10:00"), (23.9999, "Tue 00:00"), (167.9999, "Mon 00:00 (+1w)")])
def test_hour_label_carries_rounded_minutes_into_the_hour_and_the_day(hour, label):
    assert hour_label(hour) == label


def test_bars_and_blocks_are_clipped_to_the_week():
    p = mk([f.order("A", ship=500)], blocks=[Block("L1", -84.0, 84.0, BlockKind.PM)])
    html = render_report(p, plan(runs=[run("A", "L2", 126.0, 210.0)]))
    assert "left:0.000%;width:50.000%" in html            # the block starts before the week: cut at hour 0
    assert "left:75.000%;width:25.000%" in html           # the run ends after the week: cut at hour 168


def test_the_distance_card_shows_the_share_of_orders_in_a_different_place():
    p = mk([f.order("A", ship=100), f.order("B", ship=100)])
    candidate = plan(runs=[run("A", "L1", 0, 10), run("B", "L2", 0, 10)])
    reference = plan(runs=[run("A", "L2", 0, 10), run("B", "L1", 0, 10)])
    assert "<b>100%</b><span>Orders in a different place" in render_report(p, candidate, reference=reference)
    assert "<b>0%</b><span>Orders in a different place" in render_report(p, candidate, reference=candidate)


def test_a_block_tells_its_kind_and_its_times_when_hovered():
    p = mk([f.order("A")], blocks=[Block("L1", 10.0, 20.0, BlockKind.PM)])
    assert 'data-tip="PM Mon 10:00 to Mon 20:00"' in render_report(p, plan(runs=[run("A", "L1", 0, 5)]))
