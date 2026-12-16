# Kits de INGOL para encontrar lo que importa

Etapa D1 de la fase "INGOL para desarrollar" (`D-204`, `D-213`). Cuatro
capacidades que la revisión por cambio no tenía, y que son las que habrían
encontrado los defectos graves de una aplicación real antes de que los
encontrara una revisión externa. La etapa D4 sumó la quinta, la última fila,
que trabaja antes del código:

| Kit | Qué encuentra | Cuándo se usa |
|---|---|---|
| `skills/revision-de-arquitectura/` | Garantías repartidas entre capas, decisiones locales que se anulan entre sí | Antes de cada etapa, al cerrarla, cada diez cambios o cuando se toca una zona sensible |
| `skills/fallas-y-concurrencia/` | Datos a medias o perdidos cuando algo falla o dos cosas pasan a la vez | Cada cambio que guarda datos, corre trabajos a la vez o hace algo que cuesta plata o tiempo |
| `skills/entradas-adversariales/` | Lo que se rompe o se evade con una entrada rara o armada | Cada cambio que lee algo que trae el usuario o un tercero |
| `skills/evaluacion-del-resultado/` | Un resultado peor sin que nada falle | Cada cambio en una app que usa IA o que transforma contenido |
| `skills/de-la-idea-a-la-solucion/` | Lo que se construye sin que nadie lo pidiera, y lo pedido que se pierde; trae la plantilla de la propuesta de una página | Al empezar un proyecto o un pedido grande, antes del primer contrato |
| `skills/prueba-como-usuario/` | A screen that breaks at a width or in a theme, or a promised element a user cannot see (plan v3 S3.6) | Every change that alters a screen a person sees, before it is integrated |

Más:

- `skills/hallazgos/`: el formato común de los hallazgos, que todos los kits,
  los revisores y el juez externo usan, y que lee el tablero del proyecto
  (`D-212`). El esquema está en `hallazgos.schema.json`.
- `agents/arquitecto.md`, `agents/probador.md` y `agents/revisor-criterio.md`:
  los puestos. El arquitecto mira el sistema entero y no edita; el probador
  convierte cada hallazgo en una prueba que falla, en un clon descartable; el
  revisor de criterio hace la revisión independiente y la de seguridad de un
  cambio, sin Edit ni Write. Los tres traen su modelo fijado en
  su definición (`ingol init` no instala puestos: salen con el instalador de abajo).
- `agents/probador-de-pantallas.md` (S3.6): writes the user steps of each criterion
  of a change that alters a screen, runs the screens helper and reports with the
  screens; it writes no product code, and pins the `construccion` role's model.

## Instrucciones y herramientas

Las **instrucciones** (todo lo que está fuera de las carpetas de un lenguaje)
valen para cualquier proyecto y cualquier lenguaje: dicen qué buscar, cómo
armar la prueba, qué garantía exigir y cómo reportar. Una prueba automática de
INGOL falla si alguna depende de un lenguaje o nombra un proyecto concreto.

Las **herramientas** ahorran escribir esas pruebas desde cero. Viven en una
carpeta por lenguaje (`kits/<lenguaje>/`), cada una con su propio README. Si
el proyecto está en un lenguaje sin carpeta, el agente sigue las mismas
instrucciones y escribe las pruebas con lo que ese lenguaje trae.

## Instalación

Los kits se usan como habilidades y puestos del agente. Se copian a la
configuración del usuario (para que los vea cualquier proyecto) con el
instalador de la carpeta de herramientas; ver su README.

## Lo que los kits no hacen

- No le agregan al owner ninguna aprobación por cambio ni ningún documento
  por cambio: las pruebas que producen van a la suite del proyecto, y los
  hallazgos, al registro común.
- No llaman a ningún servicio pago. La evaluación del resultado trabaja sobre
  respuestas guardadas o armadas a mano.
- No arreglan nada: encuentran y reproducen. Arreglar es del que construye.
