# Contrato del motor

Frontera entre el motor y el resto. Cualquier motor que lo cumpla es intercambiable. Lo que no está acá no es parte del contrato.

## Interfaz

```
plan(problem: Problem) -> Plan
suggest_fix(problem: Problem, plan: Plan, order_id: str) -> Suggestion | None
autofill(problem: Problem, plan: Plan) -> Plan
```

`plan` es «recalcular desde cero». `suggest_fix` sugiere una orden. `autofill` completa un plan parcial. Los tres cubren las acciones profundas del modelo de interacción; ver «Preguntas abiertas».

Ambas son puras: sin red, sin archivos, sin reloj ni azar sin semilla. Misma entrada, misma salida, también en el orden de los resultados.

## Entrada: `Problem`

| Entidad | Campos |
|---|---|
| Order | id, tipo (pedido de cliente o reposición), formato, cantidad en pallets, hora de despacho, prioridad (A a D), horas de corrida, ficha de tintas y barniz |
| Line | id, formatos que admite |
| Calendar | por línea: bloques de parada (PM, conversión) y campaña de formato (solo líneas mixtas) |
| Weights | minutos de cambio (base, tinta, base interna, barniz, tamaño, categoría) y reglas de secuenciación en orden |
| Buffer | stock disponible, de seguridad y demanda semanal por SKU |

Todo valor no medido (pesos de cambio, tonos inferidos, fichas faltantes) llega marcado `estimated`; el plan y los indicadores lo propagan y nunca lo presentan como medido.

La semana va de la hora 0 (lunes 00:00) a la hora 168. Los pedidos sin ficha de tintas llegan marcados, nunca inventados.

## Salida: `Plan`

- Por línea, la lista ordenada de corridas con inicio y fin calculados, y los bloques de cambio con sus minutos y motivos.
- Pedidos sin asignar y pedidos pasados a la semana siguiente.
- Opcional: `conversion_proposals`, lista vacía en un motor que trata el calendario como fijo (ver «Preguntas abiertas»).
- El estado por pedido (crítico, atención o bien) lo deriva el evaluador a partir del plan; el motor no lo calcula.

## Garantías (las pruebas de contrato las verifican en cualquier motor)

El kit `planning.contract.testing` cubre hoy las garantías 1, 2, 5 y 7 y que cada pedido aparezca una sola vez. Las 3, 4 y 6 piden escenarios y llegan con el primer motor real.

1. Ninguna corrida se superpone con otra en su línea, ni cae dentro de un bloque de parada.
2. Todo pedido va a una línea que admite su formato.
3. En líneas mixtas, una corrida sugerida respeta la campaña de su formato.
4. Ningún pedido de cliente es desplazado por una reposición.
5. Determinismo: dos corridas con la misma entrada dan el mismo plan.
6. Una sola función calcula los tiempos: la que busca y la que muestra no pueden divergir.
7. `suggest_fix` y `autofill` nunca dejan el plan peor en cumplimiento de restricciones duras que como lo recibieron.
8. El plan de `plan(problem)` es la **referencia**: el evaluador mide cuánto se aleja cualquier otro plan de ella. El motor no calcula esa distancia.

## Preguntas abiertas (no confirmadas; se resuelven en el relevamiento)

- **Calendario de campañas:** ¿es entrada fija o variable que el motor puede proponer? Hoy es entrada; si pasa a variable, se llena `conversion_proposals` y el planificador decide.
- **Fijar corridas:** ¿se puede fijar una orden a una línea u hora y el motor la respeta? De ser así, `Order` suma `pinned` y toda operación deja las fijadas donde están.

## Fuera del contrato

Indicadores (los calcula el evaluador), la interfaz y el generador de datos.

**La explicación es opcional.** Un motor puede ofrecer `plan_with_trace(problem) -> (Plan, Trace)` (`planning.explain`). Tiene que devolver exactamente el mismo plan que `plan`: el rastro describe lo que el motor hizo, no lo cambia. Un motor que no lo ofrezca sigue cumpliendo el contrato.
