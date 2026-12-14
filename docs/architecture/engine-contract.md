# Contrato del motor

Frontera entre el motor y el resto. Cualquier motor que lo cumpla es intercambiable. Lo que no está acá no es parte del contrato.

## Interfaz

```
plan(problem: Problem) -> Plan
suggest_fix(problem: Problem, plan: Plan, order_id: str) -> Suggestion | None
```

Ambas son puras: sin red, sin archivos, sin reloj ni azar sin semilla. Misma entrada, misma salida, también en el orden de los resultados.

## Entrada: `Problem`

| Entidad | Campos |
|---|---|
| Order | id, tipo (pedido de cliente o reposición), formato, cantidad en pallets, hora de despacho, prioridad (A a D), horas de corrida, ficha de tintas y barniz |
| Line | id, formatos que admite |
| Calendar | por línea: bloques de parada (PM, conversión) y campaña de formato (solo líneas mixtas) |
| Weights | minutos de cambio (base, tinta, base interna, barniz, tamaño, categoría) y reglas de secuenciación en orden |
| Buffer | stock disponible, de seguridad y demanda semanal por SKU |

La semana va de la hora 0 (lunes 00:00) a la hora 168. Los pedidos sin ficha de tintas llegan marcados, nunca inventados.

## Salida: `Plan`

- Por línea, la lista ordenada de corridas con inicio y fin calculados, y los bloques de cambio con sus minutos y motivos.
- Pedidos sin asignar y pedidos pasados a la semana siguiente.
- Por pedido, estado: crítico (sin asignar o tarde), atención (termina a menos de 6 h del despacho) o bien.

## Garantías (las pruebas de contrato las verifican en cualquier motor)

1. Ninguna corrida se superpone con otra en su línea, ni cae dentro de un bloque de parada.
2. Todo pedido va a una línea que admite su formato.
3. En líneas mixtas, una corrida sugerida respeta la campaña de su formato.
4. Ningún pedido de cliente es desplazado por una reposición.
5. Determinismo: dos corridas con la misma entrada dan el mismo plan.
6. Una sola función calcula los tiempos: la que busca y la que muestra no pueden divergir.

## Fuera del contrato

Indicadores (los calcula el evaluador), la interfaz y el generador de datos.
