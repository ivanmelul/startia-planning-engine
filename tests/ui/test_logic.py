"""The logic section: every step the reference engine takes, quoting this week's numbers."""
import dataclasses

import pytest

from planning.synthetic.generator import default_weights
from planning.ui import logic

W = dataclasses.replace(default_weights(), baseline_min=7.0, ink_station_min=11.0, inner_coat_min=13.0,
                        varnish_min=17.0, size_min=19.0, category_min=23.0,
                        rule_order=("tone", "ink_family", "varnish", "category"))


def test_the_logic_quotes_the_weights_and_the_rule_priority_of_this_week():
    html = logic.logic_section(W, "es")
    for n in (7, 11, 13, 17, 19, 23):
        assert "<b>%d</b>" % n in html, n
    assert "tono > tinta > barniz > categoría" in html


def test_the_logic_walks_through_every_step_the_engine_takes():
    html = logic.logic_section(W, "es")
    for phrase in ("Cola inicial", "Auto-fill", "Posiciones candidatas", "Cómo se simula una semana", "Filtros duros",
                   "Cómo se elige", "Si ninguna posición sirve", "Sugerir un arreglo", "Defectos conocidos"):
        assert phrase in html, phrase


def test_the_known_defects_are_listed_one_by_one():
    assert logic.logic_section(W, "es").count('<li class="defect">') == 6


def test_the_logic_says_whether_the_weights_are_estimated():
    assert "estimados" in logic.logic_section(dataclasses.replace(W, estimated=True), "es")
    assert "medidos" in logic.logic_section(dataclasses.replace(W, estimated=False), "es")


def test_the_logic_reads_in_english_and_both_languages_define_the_same_texts():
    assert "Known defects" in logic.logic_section(W, "en") and "Initial queue" in logic.logic_section(W, "en")
    assert set(logic.TEXT["es"]) == set(logic.TEXT["en"])


def test_an_unknown_language_is_rejected_by_the_logic():
    with pytest.raises(ValueError, match="language"):
        logic.logic_section(W, "fr")


def test_the_logic_says_the_initial_queue_only_breaks_ties():
    assert "solo sirve de desempate" in logic.logic_section(W, "es")
    assert "only breaks ties" in logic.logic_section(W, "en")


def test_the_weights_sentence_has_each_number_next_to_its_own_meaning():
    html = logic.logic_section(W, "es")
    assert ("<b>7</b> base + <b>11</b> por cada estación de tinta que cambia + <b>13</b> si cambia la capa interna + "
            "<b>17</b> si cambia el barniz + <b>19</b> si cambia el tamaño de lata + <b>23</b> si cambia la categoría") in html


def test_the_weights_note_is_exact_for_estimated_and_for_measured():
    est = logic.logic_section(dataclasses.replace(W, estimated=True), "es")
    mea = logic.logic_section(dataclasses.replace(W, estimated=False), "es")
    assert "Estos pesos son estimados, no medidos." in est and "Estos pesos son medidos." not in est
    assert "Estos pesos son medidos." in mea and "estimados, no medidos" not in mea
