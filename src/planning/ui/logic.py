"""The reference engine's whole logic, step by step, quoting the numbers this week actually uses."""
from __future__ import annotations

from typing import Dict

from planning.contract import Weights

from .narrative import TEXT as NARRATIVE

TEXT: Dict[str, Dict[str, str]] = {
    "es": {
        "title": "Toda la lógica del motor de referencia, paso a paso",
        "intro": "Es el greedy de la demo, portado tal cual. Decide un pedido por vez y no mira hacia adelante. Estos "
                 "son todos los pasos, con los números que usa esta semana.",
        "h1": "1. Cola inicial",
        "p1": "Se ordenan todos los pedidos por fecha de despacho y, si empatan, por prioridad (A antes que B, C y D). "
              "Es el punto de partida: todos están sin asignar. No decide el orden de colocación (el auto-fill arma "
              "sus propias colas): solo sirve de desempate cuando dos pedidos empatan en prioridad y en despacho.",
        "h2": "2. Auto-fill: dos colas",
        "p2": "Con los pedidos sin asignar se arman dos colas: primero los pedidos de cliente y después las "
              "reposiciones. Cada cola se ordena por prioridad (A primero) y, si empatan, por fecha de despacho. Se "
              "procesa un pedido por vez, de arriba hacia abajo.",
        "h3": "3. Posiciones candidatas",
        "p3": "Para el pedido que toca se prueban todas las líneas que admiten su formato y, en cada una, todos los "
              "huecos posibles: antes del primero, entre cada par y después del último. Por cada posición se simula "
              "la semana completa con el pedido insertado.",
        "h4": "4. Cómo se simula una semana",
        "l4a": "Cada línea arranca en la hora 0 (lunes 00:00) y los pedidos van uno tras otro, sin huecos.",
        "l4b": "Entre dos pedidos hay un cambio. Su duración, en minutos: <b>%g</b> base + <b>%g</b> por cada estación "
               "de tinta que cambia + <b>%g</b> si cambia la capa interna + <b>%g</b> si cambia el barniz + <b>%g</b> "
               "si cambia el tamaño de lata + <b>%g</b> si cambia la categoría. Pasar de oscuro a claro no suma "
               "minutos: solo cuenta como violación de la regla «tono».",
        "l4c": "Si falta la ficha de tintas de alguno de los dos pedidos, el cambio se estima grueso: 0.5 h si es el "
               "mismo formato, 0.75 h si cambia el formato pero no el tamaño de lata, 2 h si cambia el tamaño.",
        "l4d": "Ni una corrida ni un cambio pueden cruzar una parada (mantenimiento o conversión): si caerían encima, "
               "se corren al final de la parada.",
        "l4e": "Nivel de servicio simulado = pedidos que terminan a tiempo ÷ (pedidos en las líneas + pedidos que "
               "todavía están sin asignar). El pedido que se está colocando cuenta dos veces en el denominador: una en "
               "la línea y otra en la lista de sin asignar.",
        "w_estimated": "Estos pesos son estimados, no medidos.", "w_measured": "Estos pesos son medidos.",
        "h5": "5. Filtros duros",
        "p5": "Una posición se descarta si: a) el pedido terminaría después de su fecha de despacho (terminar justo en "
              "la fecha sirve); b) alguna corrida en una línea con campaña caería en un tramo de otro formato (cuenta "
              "cualquier pedido de esa línea, no solo el que se coloca).",
        "h6": "6. Cómo se elige entre las que quedan",
        "l6a": "Mayor nivel de servicio simulado.",
        "l6b": "Menos violaciones de regla, en este orden de prioridad: <b>%s</b>. La tinta cuenta estaciones que "
               "cambian; tono, barniz y categoría cuentan 0 o 1 por cambio.",
        "l6c": "Quedarse en la misma línea donde el pedido ya estaba.",
        "l6d": "Terminar antes.",
        "l6e": "Si todo empata: la primera generada (líneas en el orden del problema, posiciones de izquierda a derecha).",
        "h7": "7. Si ninguna posición sirve",
        "p7": "Un pedido de cliente queda sin asignar y el motor no lo vuelve a intentar. Una reposición pasa a la "
              "semana siguiente.",
        "h8": "8. Sugerir un arreglo (solo cuando se pide)",
        "p8": "Se toma el pedido que más se pasa de su despacho o, si ninguno está tarde, el sin asignar que despacha "
              "antes, y se busca su mejor posición con los pasos 3 a 6. Si no hay ninguna, se busca un pedido que "
              "pueda ceder su lugar: una reposición siempre cede ante un pedido de cliente; entre pedidos del mismo "
              "tipo cede el de prioridad más baja (estrictamente). Se prueban primero las reposiciones, después las de "
              "peor prioridad y, entre iguales, la corrida más corta; el primero que libera un lugar válido se pasa a "
              "la semana siguiente. Un pedido de cliente nunca cede ante una reposición.",
        "h9": "9. Defectos conocidos (se conservan a propósito)",
        "d1": "No mira hacia adelante: protege solo al pedido que está colocando, aunque eso deje tarde a uno colocado "
              "antes.",
        "d2": "El último pedido colocado gana un lugar disputado: uno de prioridad baja, colocado después, puede "
              "desplazar a uno de prioridad alta.",
        "d3": "El nivel de servicio simulado cuenta dos veces al pedido que se coloca (paso 4).",
        "d4": "No hay límite de fin de semana: una línea puede planificar corridas después de la hora 168.",
        "d5": "Pasar de oscuro a claro no cuesta tiempo; solo cuenta como violación.",
        "d6": "Cada pedido se decide una sola vez: si después queda tarde, el motor no lo corrige salvo que se pida "
              "sugerir un arreglo.",
    },
    "en": {
        "title": "The reference engine's whole logic, step by step",
        "intro": "This is the demo's greedy, ported as it was. It decides one order at a time and does not look ahead. "
                 "These are all the steps, with the numbers it uses this week.",
        "h1": "1. Initial queue",
        "p1": "All orders are sorted by ship date and, on a tie, by priority (A before B, C and D). It is the starting "
              "point: everything is unassigned. It does not decide the placement order (auto-fill builds its own "
              "queues): it only breaks ties when two orders tie on priority and ship date.",
        "h2": "2. Auto-fill: two queues",
        "p2": "The unassigned orders form two queues: customer orders first, then replenishments. Each queue is sorted "
              "by priority (A first) and, on a tie, by ship date. One order is handled at a time, top to bottom.",
        "h3": "3. Candidate positions",
        "p3": "For the order at hand, every line that admits its format is tried and, on each, every possible gap: "
              "before the first order, between each pair and after the last. For each position the whole week is "
              "simulated with the order inserted.",
        "h4": "4. How a week is simulated",
        "l4a": "Each line starts at hour 0 (Monday 00:00) and the orders run one after another, with no gaps.",
        "l4b": "Between two orders there is a changeover. Its length in minutes: <b>%g</b> base + <b>%g</b> per ink "
               "station that changes + <b>%g</b> if the inner coat changes + <b>%g</b> if the varnish changes + "
               "<b>%g</b> if the can size changes + <b>%g</b> if the category changes. Going from dark to light adds "
               "no minutes: it only counts as a violation of the «tone» rule.",
        "l4c": "If either order has no ink sheet, the changeover is a coarse estimate: 0.5 h for the same format, "
               "0.75 h when the format changes but not the can size, 2 h when the size changes.",
        "l4d": "Neither a run nor a changeover can cross a downtime (maintenance or conversion): if it would land on "
               "one, it is moved to the end of the downtime.",
        "l4e": "Simulated service level = orders on time ÷ (orders on the lines + orders still unassigned). The order "
               "being placed counts twice in the denominator: once on the line and once in the unassigned list.",
        "w_estimated": "These weights are estimated, not measured.", "w_measured": "These weights are measured.",
        "h5": "5. Hard filters",
        "p5": "A position is discarded if: a) the order would finish after its ship date (finishing exactly on the "
              "date is fine); b) any run on a line with a campaign would fall in a stretch of another format (every "
              "order on that line counts, not only the one being placed).",
        "h6": "6. How the remaining positions are chosen",
        "l6a": "Highest simulated service level.",
        "l6b": "Fewest rule violations, in this priority order: <b>%s</b>. Ink counts the stations that change; tone, "
               "varnish and category count 0 or 1 per changeover.",
        "l6c": "Staying on the line the order was already on.",
        "l6d": "Finishing earlier.",
        "l6e": "If everything ties: the first one generated (lines in the problem's order, positions left to right).",
        "h7": "7. If no position works",
        "p7": "A customer order is left unassigned and the engine does not retry it. A replenishment rolls to next "
              "week.",
        "h8": "8. Suggest a fix (only when asked)",
        "p8": "The order that overruns its ship date the most is taken or, if none is late, the unassigned one that "
              "ships first, and its best position is searched with steps 3 to 6. If there is none, an order that can "
              "give up its place is searched: a replenishment always yields to a customer order; among orders of the "
              "same type the one with the strictly lower priority yields. Replenishments are tried first, then the "
              "worst priority and, among equals, the shortest run; the first one that frees a valid place is rolled "
              "to next week. A customer order never yields to a replenishment.",
        "h9": "9. Known defects (kept on purpose)",
        "d1": "It does not look ahead: it protects only the order it is placing, even if that leaves an earlier one "
              "late.",
        "d2": "The last order placed wins a contested slot: a low-priority one placed later can displace a "
              "high-priority one.",
        "d3": "The simulated service level counts the order being placed twice (step 4).",
        "d4": "There is no end-of-week limit: a line can schedule runs after hour 168.",
        "d5": "Going from dark to light costs no time; it only counts as a violation.",
        "d6": "Each order is decided once: if it ends up late afterwards, the engine does not fix it unless a fix is "
              "requested.",
    },
}


def logic_section(weights: Weights, lang: str = "es", with_title: bool = True) -> str:
    if lang not in TEXT:
        raise ValueError("unknown language %r (use one of %s)" % (lang, ", ".join(sorted(TEXT))))
    t, n = TEXT[lang], NARRATIVE[lang]
    rules = " > ".join(n["rs_" + k] for k in weights.rule_order)

    def step(heading: str, body: str) -> str:
        return '<div class="logic-step"><h3>%s</h3>%s</div>' % (heading, body)

    weights_args = (weights.baseline_min, weights.ink_station_min, weights.inner_coat_min, weights.varnish_min,
                    weights.size_min, weights.category_min)
    four = ('<ul><li>%s</li><li>%s</li><li>%s</li><li>%s</li><li>%s</li></ul><p>%s</p>' % (
        t["l4a"], t["l4b"] % weights_args, t["l4c"], t["l4d"], t["l4e"],
        t["w_estimated"] if weights.estimated else t["w_measured"]))
    six = "<ol><li>%s</li><li>%s</li><li>%s</li><li>%s</li><li>%s</li></ol>" % (
        t["l6a"], t["l6b"] % rules, t["l6c"], t["l6d"], t["l6e"])
    defects = "<ul>%s</ul>" % "".join('<li class="defect">%s</li>' % t["d%d" % i] for i in range(1, 7))
    parts = [
        ("<h2>%s</h2>" % t["title"] if with_title else "") + "<p>%s</p>" % t["intro"],
        step(t["h1"], "<p>%s</p>" % t["p1"]), step(t["h2"], "<p>%s</p>" % t["p2"]),
        step(t["h3"], "<p>%s</p>" % t["p3"]), step(t["h4"], four), step(t["h5"], "<p>%s</p>" % t["p5"]),
        step(t["h6"], six), step(t["h7"], "<p>%s</p>" % t["p7"]), step(t["h8"], "<p>%s</p>" % t["p8"]),
        step(t["h9"], defects),
    ]
    return "".join(parts)
