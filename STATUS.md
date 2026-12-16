# startia-planning-engine: dónde estamos

**Actualizado:** 2026-12-14. Proyecto del piloto de INGOL (nivel 2, español, público). `main` protegido; PR #1 mergeado.

## Dónde estamos

Propuesta, arquitectura y contrato del motor están en `main`. **La propuesta está aprobada** (2026-12-15, `docs/propuesta.md`); la arquitectura y el contrato del motor, también (2026-12-15).

## Decisiones que necesito del dueño (una por una)

Contestá en una sola línea cada una. Tus palabras se copian tal cual en la sección «Aprobación» del documento que corresponda.

1. ~~**Propuesta**~~ Aprobada (2026-12-15).
2. ~~**P9**~~ Resuelta (2026-12-15): el motor de referencia copia los defectos del greedy (A).
3. **P8**: ¿qué entiende el director por «sirve»: tiempo, errores, venta o equipo? Define los criterios de `docs/piloto-ingol.md`.
4. ~~**Arquitectura**~~ Aprobada (2026-12-15).
5. **Invitar al director** (`diegomondrik`) al repositorio: ¿ahora o cuando tenga que aprobar algo?

Cómo registrar una respuesta: una rama nueva, el cambio en el documento y un PR. Lo aprueba la otra cuenta (`ivomelul`) y `bootstrap` tiene que pasar; si falló antes de la aprobación, se vuelve a correr.

## Qué sigue

1. Acordar con el director los criterios de `docs/piloto-ingol.md`.
2. Hecho: trabajo 1 (zonas, PR #7) y trabajo 2 (contrato y modelo, PR #8 y #9) y trabajo 3 (datos sintéticos, PR #10). Trabajo 4, motor de referencia (greedy): tiempos y cambios (PR #11), búsqueda y desalojo (PR #12) y el motor completo con sugerir y auto-fill (este PR). Trabajo 5, evaluador de planes (PR #14). Trabajo 6, informe HTML del plan (PR #15), ahora en español con los datos de entrada, la matriz de cambios y una guía de lectura (PR #16). El informe ahora explica por qué cada pedido quedó donde quedó (PR #17 a #21; pieza `explain` aprobada en la arquitectura) y, desde la versión 3 (PR #23 a #26), sirve para comparar contra la demo: una sola lista de pedidos en el orden real con todas sus características, el panel de problemas del plan, la línea de tiempo con zoom y el tiempo perdido en cada cambio con su porqué al pasar el mouse, y paneles colapsables: `python -m planning.ui --seed 2 --out plan.html` (`--lang en` para inglés). Comparación contra el auto-fill de la demo: hecha, 3 de 3 semanas idénticas pedido por pedido (arnés fuera de este repositorio, porque la demo tiene datos reales).

## Qué está bloqueado

Nada bloquea el trabajo en curso. Pendiente de decidir: P8, P10, P11, e invitar a `diegomondrik` al repositorio antes de que tenga que aprobar algo.

## Decisiones ya tomadas

Repositorio público, sin nada de cliente. Aprobadores: `ivanmelul` (autor), `ivomelul` y `diegomondrik`. Primera tanda: greedy de la demo detrás de un motor intercambiable; segunda: CP-SAT.

## Para arrancar la próxima sesión

> Leé `STATUS.md`, `docs/propuesta.md`, `docs/architecture/` y `docs/piloto-ingol.md`. Preguntale al dueño las «Decisiones que necesito», de a una, y registrá cada respuesta con sus palabras en un PR. No construyas nada hasta que la propuesta esté aprobada. Este repositorio es público: ningún dato, nombre ni cifra de cliente entra. Para `ingol` hace falta compilarlo con `go build ./cmd/ingol` en un clon limpio de INGOL (desde una sesión sin `ingol`, solo se decide y se registra).
