# Herramientas de los kits para proyectos en Python

Python 3.11 o más nuevo; sólo la biblioteca estándar (PyYAML, si está, para
leer registros en YAML). Las instrucciones de qué probar y por qué están en
`../skills/`; esto es la parte que ahorra escribir las pruebas.

## Cómo usarlas desde la suite de un proyecto

Agregá esta carpeta al camino de importación al correr las pruebas, sin
copiarla al proyecto:

    PYTHONPATH=<ruta-a>/kits/python python -m unittest discover -s tests

(en PowerShell: `$env:PYTHONPATH = "<ruta-a>\kits\python"`). Instaladas, las
herramientas están en `~/.claude/ingol-kits/python`.

| Módulo | Para qué | Lo principal |
|---|---|---|
| `ingol_kits.fallas` | Cortar una operación en cada frontera de escritura | `cortar_en_cada_frontera(preparar, operacion, verificar)`, `afirmar_sin_problemas` |
| `ingol_kits.intercalar` | Forzar dos operaciones a intercalarse en cada orden; estado compartido en memoria | `explorar(preparar, op_a, op_b, verificar)`, `afirmar_sin_problemas`, `afirmar_sin_fuga`, `afirmar_nombres_distintos` |
| `ingol_kits.variantes` | Formas equivalentes, entradas hostiles y valores chicos | `de_texto`, `hostiles_de_texto`, `con_entidades`, `con_basura`, `zip_que_se_infla`, `afirmar_equivalentes`, `afirmar_sin_caidas`, `afirmar_rechazados` |
| `ingol_kits.resultado` | Controles mecánicos del resultado, fidelidad literal y corpus | `revisar_secciones`, `revisar_trazabilidad`, `revisar_cobertura`, `revisar_literal` (con `TEXTO_DIFICIL`), `leer_corpus`, `correr_corpus`, `afirmar_corpus` |
| `ingol_kits.vueltas` | Afinar por vueltas: la regla seguir / preguntar / parar, el registro de aprendizaje, la página de cada vuelta y «firmable» | `decidir`, `registrar`, `verificar`, `pagina_html`, `firmable` (y línea de comandos) |
| `ingol_kits.marcas` | La marca naranja «elemento a confirmar» (símbolo y tema, sin etiqueta escrita), la leyenda y la lista por capítulo que arma `documento` (después del bloque de inicio: `inicio=` o un elemento `class="inicio"` al comienzo del cuerpo), y la revisión de páginas (leyenda, marcas, lista, opciones con detalle técnico, marcador `@@...@@` sin reemplazar). Dentro de las opciones de `decision` entran marcas y notas de fuente: un `str` se escapa, un `Html` (lo que devuelven `marca`, `enlace` y `rico`) entra tal cual y sus marcas se numeran y se listan como las del cuerpo | `marca`, `enlace`, `rico`, `Html`, `decision`, `documento`, `revisar`, `afirmaciones_sin_fuente` (y línea de comandos) |

Cada módulo trae en su docstring un ejemplo completo.

## Scripts

    python validar_hallazgos.py docs/hallazgos/registro.yaml
    python toca_revision.py --repo . --registro docs/hallazgos/registro.yaml

`validar_hallazgos.py` aplica el formato común (`../hallazgos.schema.json`).
`toca_revision.py` dice si toca la revisión de arquitectura (diez cambios o
una zona sensible desde la última); con `--falla-si-toca` sale con 3.

    python medir_cumplimiento.py --registro momentos.yaml [--raiz .] [--desde AAAA-MM-DD] [--dir CARPETA]

`medir_cumplimiento.py` (FND-23) is the project copy of INGOL's compliance measurement: it reads the Claude
Code sessions of the project (only the names and arguments of the tool calls, never a message) against the
project's own registry of moments, and says for each step in how many sessions where its moment came it left
its trace ("x of n"). A step that leaves no trace, or that another machine checks, is listed as such and never
counts as followed. It needs PyYAML to read the registry and writes `medicion/cumplimiento.json` and
`medicion/resumen-cumplimiento.json` (`--salida` changes the folder). Its measuring functions are the same as
the source's in INGOL's workspace; a test there compares them, so a change goes to both.

    python pantallas.py STEPS.yaml [--out DIR] [--browser auto|chromium|msedge|chrome]

`pantallas.py` (plan v3 S3.6, the skill `prueba-como-usuario`) runs each acceptance criterion's user steps in a
browser at 1440, 1024 and 390 px, light and dark, and writes one screen per capture, `report.json` and
`report.html` to `generated/pantallas/<work item>/`. It exits 1 when a check fails (sideways scroll, console
error, element not visible or outside the window, text cut, contrast) and 2 on an invalid steps file or when no
browser starts. It needs Playwright and a browser: installing them in a project is an external effect, listed in
its proposal. The steps format is in its docstring; the sample is `../testdata/pantallas/`.

`vueltas` y `marcas` también son líneas de comandos (`python -m ingol_kits.vueltas ...`, con `PYTHONPATH`
como arriba); cada subcomando y el formato del registro están en su docstring:

    python -m ingol_kits.vueltas registrar|decidir|responder|cerrar|verificar|pagina|firmable ...
    python -m ingol_kits.marcas marca|revisar|afirmaciones ...

El registro de aprendizaje (un archivo JSON-lines) lo pasa quien llama y **vive fuera del repositorio**: la
herramienta no elige la ruta ni comprueba que esté ignorada. `verificar` y `revisar` salen con 1 si algo
falla; `firmable` sale siempre con 0 (muestra, no frena); `registrar` sale con 3 si lo que escribió no pasa la
verificación posterior. Un error de uso o un archivo roto sale con 2, nunca con un traceback.

## Límites conocidos

- `vueltas`: `registrar`, `responder` y `cerrar` toman un candado (`registro.jsonl.lock`, creado de forma exclusiva y
  borrado al terminar; espera hasta 10 segundos). Si un proceso muere con el candado puesto, el error dice qué
  archivo borrar. `firmable` toma del registro la regla de mejora y el costo, y lo demás (seguridad, usabilidad,
  prueba humana, alineamiento) lo muestra como «declarado, no verificado».
- `marcas`: `documento` y `revisar` rechazan una página con contenido activo (script, iframe, formulario,
  manejadores `on...`, enlaces que no sean `#...` o `http(s)://`, imágenes que no estén incrustadas, estilos que
  carguen algo) y la página lleva una política de seguridad de contenido. No leen una página de más de 500 KB, anidada
  a más de 200 niveles o con un `<` o un comentario sin cerrar: dicen por qué y no la analizan. La lectura es la de
  `html.parser`, que no es la de un navegador: la política de contenido es la defensa de fondo.
- `vueltas`: el tope de costo es el del encabezado del registro; si el owner acepta pasarlo, la regla sigue
  preguntando en cada vuelta hasta que se abra otro registro con el tope nuevo. La proyección de la página
  repite lo que rindió la última vuelta: es una estimación, y por eso va en naranja.
- `fallas` e `intercalar` ven las operaciones de archivos hechas desde Python
  (`open`, `pathlib`, `os.replace`, `os.open`, listar, `stat`...). No ven
  nombres importados antes de empezar (`from os import replace`), código
  nativo que escribe por su cuenta, ni bases de datos: para una base, la
  frontera es la transacción y se corta con el mismo patrón a mano.
- El modo "corte" de `fallas` saltea los `except Exception` pero no los
  `finally`: un proceso muerto de verdad tampoco correría esos.
- `intercalar` cambia de hilo sólo en los accesos a archivos bajo la carpeta.
  Una carrera en memoria (dos hilos sobre la misma lista) necesita su propia
  prueba.

## Instalación de los kits

    python instalar_kits.py            # copia habilidades, puestos y herramientas
    python instalar_kits.py --simular  # muestra qué copiaría

Copia `../skills/*` a `~/.claude/skills/`, `../agents/*` a `~/.claude/agents/`
y la carpeta entera de los kits a `~/.claude/ingol-kits/`, para que cualquier
proyecto los vea. `--destino` cambia la carpeta de configuración (por ejemplo
la de otra cuenta). No pisa un archivo distinto sin `--forzar`.

## Pruebas propias

    PYTHONPATH=".;tests" python -m unittest discover -s tests   # en Windows
    PYTHONPATH=".:tests" python -m unittest discover -s tests   # en Linux y Mac

Cada herramienta se prueba sobre un par de juguete (`tests/juguetes.py`): la
versión con el defecto que la herramienta existe para encontrar tiene que dar
rojo y la correcta, verde. INGOL las corre en su CI desde `kits/kits_test.go`.
