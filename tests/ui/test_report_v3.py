"""How report v3 is assembled: collapsible panels in a useful order, the new views, a livelier guide, no old noise."""
import pytest

from planning.engines.greedy import GreedyEngine
from planning.synthetic import generate, scenarios
from planning.ui import render_report

E = GreedyEngine()


def full(lang="es", **kw):
    p = generate(seed=2)
    plan, trace = E.plan_with_trace(p)
    return render_report(p, plan, lang=lang, trace=trace, **kw)


SECTIONS = ("resumen", "problemas", "linea", "pedidos", "porque", "logica", "datos")


def test_the_sections_come_in_this_order_and_each_has_a_link_in_the_navigation():
    html = full()
    positions = [html.index('<section id="%s">' % s) for s in SECTIONS]
    assert positions == sorted(positions)
    for s in SECTIONS:
        assert 'href="#%s"' % s in html


def test_every_section_is_a_collapsible_panel_and_the_long_reference_ones_start_closed():
    html = full()
    assert html.count('<details class="panel"') == len(SECTIONS)
    for s in ("resumen", "problemas", "linea", "pedidos", "porque"):
        start = html.index('<section id="%s">' % s)
        assert html.startswith('<section id="%s"><details class="panel" open>' % s, start)
    for s in ("logica", "datos"):
        start = html.index('<section id="%s">' % s)
        assert html.startswith('<section id="%s"><details class="panel">' % s, start)


def test_the_old_queue_columns_and_the_bare_order_table_are_gone():
    html = full()
    assert 'class="queue-box"' not in html and 'id="cola"' not in html
    assert html.count('<table class="orders">') == 1


def test_the_new_views_are_in_place():
    html = full()
    assert 'class="badge crit"' in html                       # problems of the plan
    assert 'name="zoom"' in html and '<div class="co' in html  # timeline with changeovers
    assert 'id="row-O019"' in html                           # one order list
    card = html[html.index('id="why-O019"'):]
    assert "Mié 06:02 (+1 sem)" in card[:card.index("</summary>")]   # the card shows the final place


def test_the_guide_is_a_grid_of_tiles_with_an_icon_each():
    html = full()
    guide = html[html.index('class="guide"'):]
    guide = guide[:guide.index("</details>")]
    assert guide.count('class="tile"') == 10 and guide.count("<svg") == 10


def test_the_data_note_replaces_the_synthetic_wording_in_the_header_and_the_guide():
    html = full(data_note="Datos de la demo, con los nombres cambiados")
    assert "Motor de referencia (greedy) · Datos de la demo, con los nombres cambiados" in html
    assert "inventados, con la forma de una semana real" not in html
    assert "Datos de la demo, con los nombres cambiados" in html[html.index('class="guide"'):]


def test_without_a_trace_there_are_no_story_panels_but_the_rest_works():
    p = scenarios.conflicting_pair()
    html = render_report(p, E.plan(p), lang="es")
    assert 'id="porque"' not in html and 'id="logica"' not in html
    for s in ("resumen", "problemas", "linea", "pedidos", "datos"):
        assert '<section id="%s">' % s in html


def test_the_english_report_has_the_same_structure():
    html = full("en")
    assert html.count('<details class="panel"') == len(SECTIONS) and "Problems of the plan" in html


def test_links_use_the_theme_colour_so_they_read_in_dark_mode():
    assert "a{color:var(--accent)" in full()


def test_the_report_carries_one_small_inline_script_that_shows_the_tips_and_no_external_code():
    html = full()
    assert html.count("<script>") == 1 and "data-tip" in html[html.index("<script>"):]
    assert ".tipbox{" in html and " src=" not in html.lower()
