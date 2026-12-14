# Forma de trabajo

Lo que `AGENT_BASE.md` no repite en cada arranque. Se lee al abrir una sesión y antes de cerrar un paso. Los documentos de INGOL que se nombran acá (`PROJECT_PRACTICES.md`, `AUTHORIZATION.md`, `DATOS_Y_RESPALDOS.md`, todos en `docs/method/`) no están en este proyecto: los tiene el dueño de INGOL, y se le piden a él.

## Contexto y estado

- `STATUS.md` del proyecto se mantiene en unas 300 palabras: dónde está, qué sigue, qué está bloqueado. Si crece, se recorta; el detalle va a otro archivo.
- Se corta al 70 % de uso: el dueño ve el medidor y el agente no, así que se lo avisás de antemano. Se corta en un punto limpio, con todo commiteado y el prompt de la próxima sesión escrito en `STATUS.md`.
- Con varias personas en paralelo (el plan de áreas, `.ingol/policies/distribution.yaml`), cada área lleva su estado y el prompt de su próxima sesión en `docs/status/<área>.md`, con el id del área. Una sesión de un área escribe sólo ese archivo; `STATUS.md` queda como la página del proyecto y la escribe el dueño del proyecto o quien lleva el área compartida. Así dos sesiones no chocan al integrar.
- Los hallazgos de una revisión van al registro del trabajo, `docs/hallazgos/<id del trabajo>.yaml`, no a un archivo común (habilidad `hallazgos`).
- Con un plan de áreas en `main`, el control automático (TP-06) frena el pull request que toca archivos de otra área, y el que no abre el dueño del área de su trabajo (`ingol work new --area`). Tocar un archivo compartido (fuera de toda área) o una interfaz que tu área provee pide aprobación (carril controlado). Las pruebas de una interfaz viven en la carpeta de la interfaz: son del área que la provee y cambian sólo con aprobación.

## Pruebas en cada pull request

- `.github/workflows/tests.yml` corre `ci/run-tests.sh` en cada pull request. El primer trabajo reemplaza ese script por el comando de pruebas del proyecto, escrito ahí mismo (no un enlace a otro archivo); después, cualquier cambio bajo `ci/` pide aprobación (carril controlado). Lo que ese comando lee fuera de `ci/` (la configuración de pruebas, las pruebas mismas) cambia con un pull request normal: lo mira la revisión.
- Con el repositorio en GitHub, el dueño hace obligatorios los dos checks y exige ramas al día, así una prueba que falla frena el merge. Primero se mira cómo está protegida la rama: `gh api repos/<dueño>/<repo>/rulesets` lista los rulesets; el que importa es el de `source_type` Repository y `target` branch cuyo `conditions.ref_name.include` cubre `main` (`~DEFAULT_BRANCH` o `refs/heads/main`). Uno heredado de la organización se cambia en la organización, no acá.
  - Sin ruleset (protección clásica de rama): `gh api -X PATCH repos/<dueño>/<repo>/branches/main/protection/required_status_checks -F strict=true -f "contexts[]=bootstrap" -f "contexts[]=tests"` (si la rama no tenía protección, se crea antes desde la configuración del repositorio).
  - Con ruleset (ahí el comando anterior da 404), en Bash (en Windows PowerShell 5.1, `>` escribe UTF-16 y GitHub lo rechaza), con el archivo en la carpeta temporal y no en el repositorio: `gh api repos/<dueño>/<repo>/rulesets/<id> --jq '{name,target,enforcement,conditions,bypass_actors,rules}' > "${TMPDIR:-/tmp}/regla.json"`; en `rules`, la regla `required_status_checks` lleva `"strict_required_status_checks_policy": true` y los checks `{"context": "bootstrap", "integration_id": 15368}` y `{"context": "tests", "integration_id": 15368}` (15368 es GitHub Actions); se completa la que ya está o se suma; y se manda con `gh api -X PUT repos/<dueño>/<repo>/rulesets/<id> --input "${TMPDIR:-/tmp}/regla.json"`, y después se borra el archivo. El PUT reemplaza la lista entera de reglas: van todas, no solo la nueva.

## Aprobaciones

- Un registro de aprobación a nombre de otro necesita el «sí» explícito del dueño, en el chat, después del veredicto final.
- Cita una decisión solo si su alcance es exactamente el aprobado. Una condición puesta a una aprobación forma parte de lo entregado.
- Si el proyecto tiene `.ingol/policies/approvers.yaml`, la aprobación de lo que ahí figura es una revisión APROBADA en GitHub, sobre el último commit del pull request, de alguien de esa lista que no sea quien abrió el pull request: la revisión de quien lo abrió nunca cuenta, y cualquier commit nuevo la vuelve vieja. Sin esa política, rige el registro de aprobación de siempre. Para activarla hacen falta dos personas (`ingol init --person login:Name`).
- Detalle: AUTHORIZATION.md de INGOL, «Approval records and conditions».

## Cuidar la máquina y el trabajo

- Cerrá lo que abrís: ninguna ventana ni proceso en segundo plano queda en la máquina del dueño. Para reiniciar algo, parás antes el anterior.
- Guardá antes de una prueba manual: commit local antes de mutar algo a mano. Se deshace desde una copia explícita, nunca con `git checkout -- <archivo>` sobre trabajo sin commitear.
- Antes de cerrar una corrección que propuso una revisión, buscá si una decisión del dueño ya cubre ese comportamiento: un arreglo puede pisar una decisión.
- Esperas: decí cuánto debería tardar lo que corre en segundo plano. Si se pasa, mirá la salida e informá sin que te lo pidan.

## Arquitectura

La arquitectura del proyecto vive en `docs/architecture/ARCHITECTURE.md`. Se completa desde la propuesta aprobada antes del primer trabajo que construye, y se lee antes de cada trabajo. Cambiar cualquier archivo de `docs/architecture/` es un cambio crítico que aprueba quien decide.

## Boceto antes de construir (D-273)

La construcción a fondo (pruebas, revisiones, integración) sobre algo mal entendido es el desperdicio más caro. Por eso:

1. Antes de tocar nada, unas líneas: qué entendiste, qué no se va a tocar, cómo va a saber el dueño que está bien.
2. Si el resultado es algo que el dueño ve, o el pedido se puede leer de dos maneras: un boceto (un HTML estático marcado **BOCETO**, con datos de muestra o reales, sin pruebas ni revisiones). En una corrección, el boceto muestra el antes y el después de la parte que cambia.
3. Solo si un boceto no puede mostrarlo: una versión que anda, sin la pasada pesada.
4. La construcción a fondo, solo sobre lo que el dueño aprobó. Sus palabras quedan escritas en el contrato.

Un cambio chico y sin ambigüedad (una palabra, un color) se hace directo y se muestra, pero la pasada pesada espera el «sí». Detalle: PROJECT_PRACTICES.md de INGOL, «Sketch before building».

## Reutilizar antes de escribir

Antes de escribir una función, buscá en el código si ya existe una que sirva. Si dos lugares hacen lo mismo con otros valores, una función con parámetros y no una copia con valores fijos. La revisión lo mira.

## Revisión: cómo se lanza

- El agente `revisor-criterio` trae su modelo fijado en su definición. Es de los kits de INGOL y `ingol init` no lo instala: lo instala el dueño de INGOL con el instalador de los kits. Solo tiene herramientas de lectura (sin Edit ni Write).
- Un subagente lanzado con un tipo genérico y sin `model` corre con el modelo de la sesión, no con el del rol. Sin el agente fijado o sin `model` resuelto desde el rol, no es una revisión de ese rol.
- El registro de la revisión (en el texto del PR) lleva el identificador de modelo que informa el subagente, no el rol.

## Modelos por rol

| Rol | Para qué | Claude (alias) |
|---|---|---|
| `criterio` | Donde un error cuesta un ciclo: revisiones, decidir un hallazgo grave, la arquitectura | `opus` |
| `construccion` | Construir, corregir hallazgos, mantener registros y documentos | `sonnet` |
| `mecanico` | Extraer, inventariar, normalizar: mucho volumen y fácil de verificar | `haiku` |

- Al lanzar un subagente genérico, pasá el `model` de su rol; los agentes de los kits (`revisor-criterio`, `arquitecto`, `probador`) ya lo traen fijado y no se cambia. Si elegís otro rol, decilo en una línea y por qué.
- El alias lo resuelve Claude Code a la última versión; el registro lleva el identificador que informa el subagente. Qué familia va en cada rol lo decide INGOL (MODEL_SELECTION.md de INGOL); si cambia, llega como actualización de esta guía.
- `.ingol/policies/routing.yaml` nombra `different-model-family-for-independent-review`: vale para los gates propios de INGOL (saltear el adaptador, el de dogfooding, lo comercial), no para el trabajo del proyecto. Una revisión común no pide otra familia: un subagente con contexto nuevo alcanza, y otra familia (Codex) se suma solo cuando el dueño la pide, para el riesgo más alto (PROJECT_PRACTICES.md de INGOL, «Who reviews, and the record»). Una revisión Claude sobre Claude no es un desvío.

## Volver a INGOL

- Las mejoras de forma de trabajo (cómo se arranca, cómo se controla, cómo se maneja el contexto) se dejan como un archivo en la bandeja de mejoras de INGOL, `docs/mejoras-entrantes/` de INGOL, que tiene su `LEEME.md` con el formato. Lo propio de la aplicación se resuelve acá y no se lleva.
- La tabla de datos de pruebas (solo números, nunca nombres, rutas ni descripciones) se deja desde el primer trabajo que use la regla y a más tardar cada cinco. Qué lleva y cómo se calibra: PROJECT_PRACTICES.md de INGOL, «Returning data to INGOL». Si el cliente pide que nada salga del proyecto, no se deja y se anota como preferencia.

## Lo que vive fuera del repositorio

Los datos de la aplicación, las transcripciones y todo lo que el repositorio no guarda se inventarían en `docs/inventario-de-archivos.md` (dónde está cada cosa) y se respaldan: la copia se cifra antes de salir de la máquina y se restaura para probarla antes de darla por buena, como hace INGOL (DATOS_Y_RESPALDOS.md de INGOL, «Los respaldos»). Los temporales van a la carpeta temporal del sistema y los borra quien los crea, también si se interrumpe una corrida.
