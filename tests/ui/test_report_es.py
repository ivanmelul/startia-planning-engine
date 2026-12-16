"""Spanish report, the input data behind the plan, and the reading guide."""
import dataclasses

import pytest

from planning.contract import Calendar, Format, InkSheet, Line, Plan, Problem, Run, Tone
from planning.synthetic.generator import SHEETS, default_weights
from planning.ui import hour_label, main, render_report
from planning.ui import report as report_module
import factories as f

STD = Format.STANDARD


def mk(orders, blocks=()):
    lines = (Line(id="L1", formats=frozenset({STD})), Line(id="L2", formats=frozenset({STD})))
    return Problem(orders=tuple(orders), lines=lines, calendar=Calendar(blocks=tuple(blocks)),
                   weights=default_weights())


def plan(runs=(), unassigned=(), rolled=()):
    return Plan(runs=tuple(runs), changeovers=(), unassigned=tuple(unassigned), rolled=tuple(rolled))


def run(oid, line, start, end):
    return Run(order_id=oid, line_id=line, start=start, end=end)


def with_sheet(order, sheet):
    return dataclasses.replace(order, ink_sheet=sheet)


def good():
    p = mk([f.order("A", ship=100), f.order("B", ship=100)])
    return p, plan(runs=[run("A", "L1", 0, 10), run("B", "L2", 0, 10)])


# ---- Spanish ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("hour,label", [(25.5, "Mar 01:30"), (168.0, "Dom 24:00"), (200.0, "Mar 08:00 (+1 sem)"),
                                         (0.0, "Lun 00:00")])
def test_hour_label_in_spanish(hour, label):
    assert hour_label(hour, "es") == label


def test_the_spanish_report_speaks_spanish_end_to_end():
    html = render_report(*good(), lang="es")
    assert '<html lang="es">' in html
    for phrase in ("Nivel de servicio", "Línea de tiempo", "Problemas del plan",
                   "Sin problemas de restricciones duras", "Pedido", "Estado", "Holgura (h)", "Bien"):
        assert phrase in html, phrase
    for english in ("Service level", "Timeline", "Hard constraints", "Slack"):
        assert english not in html, english


def test_the_spanish_report_translates_the_lists_the_reference_and_the_estimated_note():
    p = mk([f.order("U1"), f.order("R1"), f.order("W", ship=500)])
    better = plan(runs=[run("U1", "L2", 0, 10), run("W", "L1", 0, 10)], rolled=["R1"])     # 100% on time
    html = render_report(p, plan(runs=[run("W", "L1", 170, 180)], unassigned=["U1"], rolled=["R1"]),
                         reference=better, lang="es")
    for phrase in ("Sin asignar", "Reposiciones pasadas a la semana siguiente", "Corridas que terminan después de la semana",
                   "Contra la referencia", "No cumple la línea base", "Estimado:", "Pedidos en otro lugar"):
        assert phrase in html, phrase


def test_an_unknown_language_is_rejected():
    with pytest.raises(ValueError, match="language"):
        render_report(*good(), lang="fr")


def test_both_languages_define_exactly_the_same_texts():
    assert set(report_module.TEXT["es"]) == set(report_module.TEXT["en"])


# ---- the input data behind the plan -------------------------------------------------------------------------------

def _inputs_problem():
    orders = [with_sheet(f.order("A", ship=100), SHEETS[0]), with_sheet(f.order("B", ship=100), SHEETS[3]),
              with_sheet(f.order("C", ship=100), None)]
    return mk(orders), plan(runs=[run("A", "L1", 0, 10), run("B", "L2", 0, 10), run("C", "L1", 11, 21)])


def test_the_input_orders_are_listed_in_the_order_they_were_generated_with_all_their_fields():
    p, pl = _inputs_problem()
    html = render_report(p, pl, lang="es")
    assert "Datos de entrada" in html
    for cell in ("SKU-A", "SKU-B", "SKU-C", "Cliente", "standard", ">10.0<", "Vie 04:00"):
        assert cell in html, cell
    assert html.index("SKU-A") < html.index("SKU-B") < html.index("SKU-C")


def test_the_input_section_has_its_english_title_too():
    assert "Input data" in render_report(*_inputs_problem(), lang="en")


def test_each_ink_sheet_gets_a_label_and_an_order_without_one_shows_a_dash():
    p, pl = _inputs_problem()
    html = render_report(p, pl, lang="es")
    assert "<td>S1</td>" in html and "<td>S2</td>" in html and "<td>—</td>" in html
    assert "I1/I2/I3" in html and "I5/I6/I7" in html


def test_the_changeover_weights_and_the_estimated_flag_are_shown():
    p, pl = _inputs_problem()
    es = render_report(p, pl, lang="es")
    assert "Pesos de cambio" in es and ">30<" in es and ">45<" in es and ">60<" in es
    exact = dataclasses.replace(p, weights=dataclasses.replace(p.weights, estimated=False))
    assert "medidos" in render_report(exact, pl, lang="es")


def test_the_changeover_matrix_uses_the_given_rule_and_is_left_out_without_one():
    p, pl = _inputs_problem()
    html = render_report(p, pl, lang="es", changeover_minutes=lambda a, b: 1.0 if a == b else 7.0)
    assert "Matriz de cambios" in html and ">7<" in html and ">1<" in html
    assert "Matriz de cambios" not in render_report(p, pl, lang="es")


def test_the_matrix_lists_only_the_sheets_the_orders_use():
    p, pl = _inputs_problem()
    html = render_report(p, pl, lang="en", changeover_minutes=lambda a, b: 5.0)
    assert "Changeover matrix" in html
    assert html.count("<th>S1</th>") >= 1 and html.count("<th>S2</th>") >= 1 and "<th>S3</th>" not in html


def test_input_tables_escape_what_they_print():
    p = mk([dataclasses.replace(f.order("A"), sku="<b>x</b>")])
    html = render_report(p, plan(runs=[run("A", "L1", 0, 10)]), lang="es")
    assert "<b>x</b>" not in html and "&lt;b&gt;x&lt;/b&gt;" in html


def test_lines_downtime_and_campaigns_are_listed():
    from planning.contract import Block, BlockKind, CampaignSegment
    p = dataclasses.replace(mk([f.order("A")], blocks=[Block("L1", 60.0, 66.0, BlockKind.PM)]),
                            calendar=Calendar(blocks=(Block("L1", 60.0, 66.0, BlockKind.PM),),
                                              campaigns=(CampaignSegment("L2", 0.0, 84.0, STD),)))
    html = render_report(p, plan(runs=[run("A", "L1", 0, 10)]), lang="es")
    assert "Líneas y paradas" in html
    assert "Mié 12:00" in html and "Mié 18:00" in html     # the stop: hours 60 to 66
    assert "Jue 12:00" in html                              # the campaign on L2 ends at hour 84


# ---- the reading guide --------------------------------------------------------------------------------------------

def test_the_reading_guide_explains_the_screen_in_both_languages():
    es = render_report(*good(), lang="es")
    assert "Cómo leer esta pantalla" in es and "98" in es and "6 h" in es and "Holgura" in es
    en = render_report(*good(), lang="en")
    assert "How to read this screen" in en and "98" in en and "6 h" in en and "Slack" in en


# ---- the command ----------------------------------------------------------------------------------------------------

def test_the_command_writes_spanish_by_default_with_the_inputs_and_the_matrix(tmp_path):
    out = tmp_path / "semana.html"
    assert main(["--seed", "2", "--out", str(out)]) == 0
    text = out.read_text()
    assert "Nivel de servicio" in text and "Matriz de cambios" in text and "SKU-022" in text and "S6" in text


def test_the_command_can_still_write_english(tmp_path):
    out = tmp_path / "week.html"
    main(["--seed", "2", "--lang", "en", "--out", str(out)])
    assert "Changeover matrix" in out.read_text()


def test_the_caller_can_fix_the_ink_sheet_labels_so_they_match_the_data_source():
    p, pl = _inputs_problem()
    labels = {SHEETS[0]: "S1", SHEETS[3]: "S4"}
    html = render_report(p, pl, lang="es", changeover_minutes=lambda a, b: 5.0, sheet_labels=labels)
    assert "<td>S4</td>" in html and "<th>S4</th>" in html and "<th>S2</th>" not in html


def test_without_labels_they_follow_the_first_appearance_in_the_orders():
    p, pl = _inputs_problem()
    assert "<th>S2</th>" in render_report(p, pl, lang="es", changeover_minutes=lambda a, b: 5.0)


def test_the_weights_table_has_no_empty_header_row():
    p, pl = _inputs_problem()
    assert "<tr><th></th><th></th></tr>" not in render_report(p, pl, lang="es")


def test_the_command_labels_the_sheets_like_the_generator(tmp_path):
    from planning.synthetic import generate
    out = tmp_path / "w.html"
    main(["--seed", "2", "--out", str(out)])
    text = out.read_text()
    first = generate(seed=2).orders[1]                      # O002 uses the generator's sheet number 5
    from planning.synthetic.generator import SHEETS as ALL
    assert "<td>O002</td>" in text and ("S%d" % (ALL.index(first.ink_sheet) + 1)) == "S5"
    assert "<td>SKU-002</td><td>Cliente</td><td>standard</td><td>39</td><td>15.6</td><td>Dom 14:00</td><td>D</td><td>S5</td>" in text


def test_a_replenishment_order_is_labelled_as_such_in_the_inputs():
    from planning.contract import OrderType
    p = mk([dataclasses.replace(f.order("R1"), type=OrderType.REPLENISHMENT)])
    assert "<td>Reposición</td>" in render_report(p, plan(unassigned=["R1"]), lang="es")
    assert "<td>Replenishment</td>" in render_report(p, plan(unassigned=["R1"]), lang="en")


def test_the_weights_text_says_exactly_whether_they_are_estimated_or_measured():
    p, pl = _inputs_problem()
    exact = dataclasses.replace(p, weights=dataclasses.replace(p.weights, estimated=False))
    assert "Estos pesos son medidos." in render_report(exact, pl, lang="es")
    assert "Estos pesos son estimados, no medidos." not in render_report(exact, pl, lang="es")
    assert "Estos pesos son estimados, no medidos." in render_report(p, pl, lang="es")


def test_each_line_shows_its_formats_and_its_downtime_and_the_rule_priority_is_listed():
    from planning.contract import Block, BlockKind
    p = mk([f.order("A")], blocks=[Block("L1", 60.0, 66.0, BlockKind.PM)])
    html = render_report(p, plan(runs=[run("A", "L1", 0, 10)]), lang="es")
    assert "<td>L1</td><td>standard</td><td>PM Mié 12:00 a Mié 18:00</td><td>—</td>" in html
    assert "ink_family &gt; tone &gt; varnish &gt; category" in html
