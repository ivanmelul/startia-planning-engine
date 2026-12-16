# Arquitectura del proyecto

La arquitectura que comparten todos los que trabajan en este proyecto. Se escribe a partir de la propuesta aprobada, antes del primer trabajo que construye; la redacta el rol `criterio` con el agente `arquitecto` y la aprueba quien decide. Corta: lo que no cabe en una página va en un documento aparte de esta carpeta.

## Para qué

Planificar la semana de las líneas decoradoras con un motor **reemplazable**, y medirlo con un evaluador que no depende de él. Propuesta: `docs/propuesta.md` (sin aprobar todavía).

## Piezas y cómo se hablan

- **Contrato** (`src/planning/contract`): el modelo de datos y la interfaz del motor. Es la frontera; ninguna otra pieza se conoce entre sí.
- **Motores** (`src/planning/engines/*`): cada uno implementa el contrato. Primero `greedy` (el de la demo), después `cpsat`.
- **Evaluador** (`src/planning/evaluation`): recibe problema y plan, calcula indicadores y valida restricciones duras. No importa ningún motor.
- **Datos sintéticos** (`src/planning/synthetic`): genera problemas con semilla fija.
- **Explicación** (`src/planning/explain`): el registro neutral de cómo decidió un motor cada pedido: posiciones probadas, descartes con su motivo, ranking y el criterio que desempató. Lo producen los motores que quieran explicarse y lo lee la interfaz; ninguna de las dos piezas importa a la otra. Es opcional y no forma parte del contrato.
- **Interfaz** (`src/planning/ui`): muestra un plan y, si hay un registro de explicación, el porqué de cada pedido. El informe no importa ningún motor; solo el comando (`python -m planning.ui`) arma el motor concreto.

Se pasan estructuras de datos del contrato, en memoria. Sin red ni archivos compartidos.

## Tecnología

Python y pytest. Motores y evaluador son funciones puras y deterministas: misma entrada, mismo plan. El motor expone tres operaciones: recalcular desde cero, sugerir una orden y auto-fill. `ortools` entra solo con el motor `cpsat`.

## Datos compartidos

Los tipos del contrato y, para explicar, el registro de `planning.explain`. Cambiarlos es un cambio crítico: lo ven todas las piezas. Detalle completo en `docs/architecture/engine-contract.md`.

## Accesos y secretos

Sin accesos ni secretos en el producto. En CI: `INGOL_TRUSTED_READ_TOKEN`, nunca en el repositorio.

## Conexiones con los sistemas que la empresa ya tiene

Ninguna. Fuera de alcance de esta etapa.

## Límites

- Una semana por vez; sin reglas nuevas de negocio ni datos reales.
- El motor de referencia conserva las debilidades conocidas del greedy a propósito (línea base honesta).
- El tiempo de cálculo debe caber en el tope del CI (15 minutos por corrida) incluso con `cpsat`.

## Cómo cambia

Cambiar este documento (o cualquier archivo de `docs/architecture/`) es un cambio crítico: un trabajo propio, aprobado por quien decide, que se avisa a las áreas que toca.

Las áreas, sus carpetas y sus interfaces están en `.ingol/policies/distribution.yaml` (el plan de áreas); acá va el porqué de la división. Las pruebas de cada interfaz viven en la carpeta de la interfaz.

## Aprobación

Aprobada por una persona, junto con `docs/architecture/engine-contract.md` (su sección «Preguntas abiertas» sigue abierta: no son decisiones).

- Quién: Ivan Melul (`ivanmelul`), dueño del proyecto
- Fecha: 2026-12-15
- Sus palabras: «ya supervise ambos: architecture y engine contraxt. Los apruebo.»

### Actualización: pieza opcional `explain` (2026-12-16)

Se agrega al diseño la pieza opcional **Explicación** (`src/planning/explain`) y, en `engine-contract.md`, el `plan_with_trace` opcional. El resto de este documento sigue aprobado como estaba.

- Quién: Ivan Melul (`ivanmelul`), dueño del proyecto
- Fecha: 2026-12-16
- Sus palabras: «ya lo leí, apruebo la pieza explain»
