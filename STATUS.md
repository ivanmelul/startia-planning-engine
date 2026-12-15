# startia-planning-engine: dónde estamos

**Actualizado:** 2026-12-14. Proyecto del piloto de INGOL (nivel 2, español, público). `main` protegido; PR #1 mergeado.

## Dónde estamos

Propuesta, arquitectura y contrato del motor están en `main`. **La propuesta está aprobada** (2026-12-15, `docs/propuesta.md`); la arquitectura sigue sin aprobar.

## Decisiones que necesito del dueño (una por una)

Contestá en una sola línea cada una. Tus palabras se copian tal cual en la sección «Aprobación» del documento que corresponda.

1. ~~**Propuesta**~~ Aprobada (2026-12-15).
2. **P9**: ¿el motor de referencia copia también los defectos del greedy (A, lo recomiendo, porque corregirlos cambia la vara) o solo su comportamiento correcto (B)?
3. **P8**: ¿qué entiende el director por «sirve»: tiempo, errores, venta o equipo? Define los criterios de `docs/piloto-ingol.md`.
4. **Arquitectura** (`docs/architecture/`): ¿la aprobás? Es un cambio crítico: va con su propio PR y la aprobación de la otra cuenta.
5. **Invitar al director** (`diegomondrik`) al repositorio: ¿ahora o cuando tenga que aprobar algo?

Cómo registrar una respuesta: una rama nueva, el cambio en el documento y un PR. Lo aprueba la otra cuenta (`ivomelul`) y `bootstrap` tiene que pasar; si falló antes de la aprobación, se vuelve a correr.

## Qué sigue

1. Aprobar la arquitectura (el dueño, con sus palabras en la sección Aprobación).
2. Acordar con el director los criterios de `docs/piloto-ingol.md`.
3. Trabajo 1 (zonas y rutas sensibles): puede arrancar con la propuesta aprobada; contrato y motor esperan la arquitectura. Después contrato, datos sintéticos y motor de referencia.

## Qué está bloqueado

- Construir contrato y motor: falta la aprobación de la arquitectura.
- Invitar a `diegomondrik` al repositorio antes de que tenga que aprobar algo.

## Decisiones ya tomadas

Repositorio público, sin nada de cliente. Aprobadores: `ivanmelul` (autor), `ivomelul` y `diegomondrik`. Primera tanda: greedy de la demo detrás de un motor intercambiable; segunda: CP-SAT.

## Para arrancar la próxima sesión

> Leé `STATUS.md`, `docs/propuesta.md`, `docs/architecture/` y `docs/piloto-ingol.md`. Preguntale al dueño las «Decisiones que necesito», de a una, y registrá cada respuesta con sus palabras en un PR. No construyas nada hasta que la propuesta esté aprobada. Este repositorio es público: ningún dato, nombre ni cifra de cliente entra. Para `ingol` hace falta compilarlo con `go build ./cmd/ingol` en un clon limpio de INGOL (desde una sesión sin `ingol`, solo se decide y se registra).
