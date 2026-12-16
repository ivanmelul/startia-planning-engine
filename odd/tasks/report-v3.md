# Feature: report v3 — compare the plan against the demo, order by order

Make the HTML report the tool the owner uses to compare the engine with the demo: the demo's dataset as a page, every
order's characteristics, the lost changeover time on the timeline with its reason, and less noise. The engine's
placement logic does not change (S10). Owner's words are quoted verbatim below (Spanish).

## Specs

- S1: "poder ver el set de datos de la demo en html." The demo data is real customer data: the page is generated
  locally, with the names changed, and never enters this public repository.
- S2: "en cada orden no me dice las caracteristicas. Pintame del mismo color las que son del mismo formato, o agregame
  una columna."
- S3: "el calendario esta muy zoom out y no me muestra los \"tiempos que se pierden\" o changeover entra distintos
  productos ya sea por color, por formato, etc etc etc. Quiero pasar el mouse y que me explique \"por que?\" se agrega
  ese tiempo."
- S4: "Los paneles deberian tener un boton para colapsar y que no ocupen lugar a lo largo."
- S5 (screenshot 1, the reading guide): "Ponele algo de onda. Texto plano y feo me cuesta leerlo y me aburre. Tampoco
  tanto, un poco."
- S6 (screenshot 2, hard constraints / after the week / unassigned): "esa parte, si no se explica bien no sirve. Le das
  importancia o ni la pones."
- S7 (screenshot 3, the order table): "Es la lista de ordenes pelada, le falta data clave como el tipo de orden, etc. Yo
  sacaria esa seccion porque despues ordenas y como que no te importa mucho la lista inicial."
- S8 (screenshot 4, the queues): "no entiendo cual es el orden que importa. Ademas en las columnas 1 y 2 repetis las
  ordenes pero ordenadas distintas. Pero en el panel 3 son ordenes aparte. Esta raro eso no? Yo armaria algo potente con
  esta forma de ordenar, pero dejaria la que va realmente. Separaria por colores, agregaria tipos. Pondria todas las
  ordenes en una solo lista, diferenciando los tipos, las prioridades, colores de disenio, barniz, etc, etc, etc, etc"
- S9 (screenshot 5, the per-order card): "Solo faltaria que vuelva a actualizarse cada vez que otra orden la mueve de
  lugar. Sino solo te queda la version primera que fue cuando la ubico, pero las otras ordenes la mueven."
- S10: "no quiero que cambies nada de logica del motor. Justamente quiero que refleje exacto lo que refleja la demo."

## Tasks

| ID | Specs | Task | Route | Commit |
|---|---|---|---|---|
| T1 | S3, S10 | The engine reports each changeover of the final plan in the trace: line, the two orders, start, end, minutes and its parts (base, ink stations, inner coat, varnish, can size, category, tone, coarse estimate). No placement change: the demo comparison stays identical 3/3. | inline | pending |
| T2 | S2-S9 | Report redesign: one order list in the real placement order with characteristics and colours; "problems of the plan" panel; zoomable timeline with changeover blocks and their reason on hover; colour by status / format / ink sheet; collapsible panels; livelier reading guide; cards that show the order's final place and who pushed it later. | inline | cbd/ce040f8 (local) |
| T3 | S1 | Local page of the demo's dataset (anonymised JSON from the comparison harness), outside the repository. | inline | outside git (inputs/comparacion/render_demo.py) |
| T4 | all | Look at it rendered (desktop and phone, light and dark), mutation check, then ask the owner before publishing. | inline | pending |

## Log

- L1 (owner, verbatim): "quiero 2 cosas: 1. poder ver el set de datos de la demo en html. 2. arreglar el html para
  poder comparar, le falta data importante y le sobra data molesta: [...] la 5ta no esta tan mal pensada. Solo faltaria
  que vuelva a actualizarse cada vez que otra orden la mueve de lugar."
- L2: decided with the owner's lean (S7, S8): the order table and the three queue columns are replaced by one list in the
  real placement order (customers by priority then ship date, then replenishments); the initial queue becomes a one-line
  note (it only breaks ties). S6: kept and given importance as a "problems of the plan" panel.
- L3: changeover timing and parts are not in the contract's `Changeover`; they go in the optional trace (`explain`
  piece, approved in PR #17), so the contract zone is not touched.
- L4 (evidence): T1 re-ran the demo comparison after the change: 3/3 identical; 12/12 mutants killed. T2: 28/28 mutants
  killed on views, timeline, cards and assembly after a second round (6 loose tests tightened); 418 tests pass. Seen
  rendered on the demo week and a synthetic week, 1440 px dark and 390 px light: no horizontal overflow, no JS errors;
  one defect found by eye and fixed (links in the browser's default blue, unreadable in dark mode).
