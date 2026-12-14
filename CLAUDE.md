# startia-planning-engine

@AGENT_BASE.md

Proyecto construido con INGOL. **Nivel 2: equipo o pyme.** Revisión de seguridad por nivel: **encendida**. Qué es y para quién lo dice la propuesta (`docs/propuesta.md`).

## Zonas

Ninguna todavía: las escribe el primer trabajo después de la propuesta aprobada, cada una como zona y como ruta sensible.

## Comandos

- `ingol doctor`: el proyecto está sano.
- Las pruebas las fija la propuesta; `ingol work lane`, `ingol work new` y `ingol verify run`, como dice `AGENT_BASE.md`.

## Qué pide aprobación

Lo que exige el verificador, para un cambio fuera de toda zona:

| Camino | Qué pide antes de integrar |
|---|---|
| Rápido | Nada más que la CI en verde |
| Normal | revisión de otro agente (`independent_review`) |
| Crítico | revisión del verificador (`checker_workflow_review`), revisión de otro agente (`independent_review`), firma del dueño (`owner_approval`) |

El camino rápido está cerrado hasta que el dueño del proyecto lo abra en `.ingol/policies/fast-lane.yaml`, con un cambio crítico. Un cambio en una zona se juzga al nivel de la zona.
