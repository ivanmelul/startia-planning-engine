# startia-planning-engine: dónde estamos

**Actualizado:** 2026-12-14. Proyecto del piloto de INGOL (nivel 2, español, público). `main` protegido; PR #1 mergeado.

## Dónde estamos

Propuesta, arquitectura y contrato del motor escritos en la rama `docs/proposal-and-architecture`, **sin aprobar**. Nada se construye antes de la aprobación (`docs/propuesta.md`).

## Qué sigue

1. Aprobar la propuesta y la arquitectura (el dueño, con sus palabras en la sección Aprobación).
2. Acordar con el director los criterios de `docs/piloto-ingol.md`.
3. Trabajo 1: zonas y rutas sensibles. Después contrato, datos sintéticos y motor de referencia.

## Qué está bloqueado

- Construir: falta la aprobación de la propuesta.
- Invitar a `diegomondrik` al repositorio antes de que tenga que aprobar algo.

## Decisiones ya tomadas

Repositorio público, sin nada de cliente. Aprobadores: `ivanmelul` (autor), `ivomelul` y `diegomondrik`. Primera tanda: greedy de la demo detrás de un motor intercambiable; segunda: CP-SAT.

## Para arrancar la próxima sesión

> Leé `STATUS.md`, `docs/propuesta.md` y `docs/architecture/`. Si la propuesta está aprobada, seguí con el trabajo 1 del plan. Para `ingol` hace falta compilarlo con `go build ./cmd/ingol` en un clon limpio de INGOL.
