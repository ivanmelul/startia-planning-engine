# Propuesta: startia-planning-engine

Fuentes: `[análisis externo]` (la demo y su documentación, fuera de este repositorio), `[P1]` a `[Pn]`,
`[supuesto]`. Lo que no tiene fuente dice `[supuesto]`. Este repositorio es público: no lleva nombres de
clientes, de plantas ni de SKUs, ni cifras reales (datos de prueba inventados, con la misma forma que los reales).

## 1. El pedido

Reconstruir el **motor de planificación semanal** de las líneas decoradoras de una planta de latas, que hoy existe
solo como demo de navegador, para que sea una pieza **reemplazable** y medible. Lo pide el dueño del proyecto
(P1, P2). Es además el **piloto de INGOL** en un caso real con equipo (`docs/piloto-ingol.md`).

## 2. La solución

Una biblioteca en Python que recibe un problema (órdenes, líneas, calendario, maestros de tinta y de stock) y
devuelve un plan semanal con sus conflictos y sus indicadores. El motor es una **pieza aparte con entrada y salida
definidas**: hoy es el greedy de la demo; después se puede cambiar por un solver (CP-SAT) sin tocar el resto. Una
interfaz mínima muestra el plan. `[análisis externo]`

## 3. Entregables y plazos

| Entregable | Orden y tamaño | Fuente |
|---|---|---|
| Contrato del motor y modelo de datos (plan, sugerir una orden, auto-fill) | 1.º, chico | P3 |
| Generador de datos sintéticos (misma forma, valores inventados) | 2.º, chico | P4 |
| Motor de referencia: el greedy de la demo, extraído tal cual | 3.º, mediano | P5 |
| Evaluador independiente del motor (indicadores) | 4.º, chico | `[supuesto]` |
| Interfaz mínima que muestra el plan | 5.º, mediano | P6 |
| Segundo motor (CP-SAT) detrás del mismo contrato | 2.ª tanda | P7 |

Plazos: `[supuesto]` ninguno fijado; el piloto fija el orden, no las fechas.

## 4. Herramientas y datos

- Con qué se hace: Python y pytest. `[supuesto]`
- Datos: solo sintéticos, generados por el proyecto, con una semilla fija. Ningún dato de cliente entra al repositorio.
- Efectos externos: ninguno. El motor no usa red ni modelos de lenguaje.

| Efecto | Detalle | Fuente |
|---|---|---|
| Lectura por la red | Ninguna | |
| Proveedor de modelo | Ninguno | |
| Clave | Solo `INGOL_TRUSTED_READ_TOKEN` (CI, ya cargada) | |
| Tope de gasto por corrida | Ninguno: sin servicios de pago | |

## 5. Plan

| # | Trabajo | Superficies | Lo que dice `ingol work lane` |
|---|---|---|---|
| 1 | Zonas y rutas sensibles (parte 9) | `.ingol/policies/project-level.yaml`, `.ingol/policies/fast-lane.yaml` | crítico |
| 2 | Contrato y modelo de datos | `src/planning/contract/**`, `tests/contract/**` | por derivar |
| 3 | Datos sintéticos | `src/planning/synthetic/**`, `tests/synthetic/**` | por derivar |
| 4 | Motor de referencia (greedy) | `src/planning/engines/greedy/**` | por derivar |
| 5 | Evaluador | `src/planning/evaluation/**` | por derivar |
| 6 | Interfaz mínima | `src/planning/ui/**` | por derivar |

## 6. Riesgos y supuestos

- `[supuesto]` El greedy de la demo se puede reproducir sin el HTML original, solo con su descripción y datos de prueba.
- El greedy tiene debilidades conocidas (sin mirada hacia adelante, planifica desde la hora 0, un solo objetivo por vez).
  El motor de referencia las **conserva** para que sea una línea base honesta; las mejoras van en el segundo motor.
- Dos implementaciones del cálculo de tiempos (la que busca y la que muestra) pueden divergir: el contrato exige una sola.
- Las restricciones reales de la planta aún no están validadas; el motor las trata como parámetros, no como verdad.

## 7. Fuera de alcance

- Datos reales de cualquier cliente y conexión con sistemas existentes.
- Varias semanas a la vez y reglas nuevas de negocio.
- Usar un modelo de lenguaje para planificar (las sugerencias las resuelven algoritmos).

## 8. Qué falta del cliente

- P8: ¿qué entiende el dueño del proyecto por «sirve» para el piloto: tiempo, errores, venta o equipo?
- P9 (resuelta el 2026-12-15): el motor de referencia copia también los defectos del greedy (opción A). Sus palabras: «hace eso que es lo recomendado».
- P10: ¿el calendario de campañas es entrada fija o variable que el motor puede proponer? Cambia la salida del contrato (`conversion_proposals`).
- P11: ¿se pueden fijar corridas a una línea u hora, y el motor las respeta? Cambia la entrada (`pinned`).

## 9. Nivel y zonas

- Nivel 2 (equipo o pyme): proyecto de G7 sin datos de cliente en el repositorio. `[supuesto]`
- Zonas: `src/planning/contract/**` (crítica: es la frontera entre piezas), `docs/architecture/**` (crítica).
- Rutas sensibles: las mismas dos carpetas.

## 10. Opciones

**Qué hace el motor de referencia con los defectos del greedy.**
(A) Copiarlos fielmente: es una línea base exacta, pero es una vara baja. (B) Corregirlos: la comparación pierde
sentido. **Recomiendo A**: lo que se mide es «igualar o superar al greedy de la demo»; corregirlo cambia la vara.

## 11. Costo y límite

- Costo de construir: `[supuesto]` sin gasto externo; el costo es tiempo y cuota de sesiones (se registra por trabajo).
- Tope aceptado: lo fija el dueño por trabajo, en % de la ventana de 5 horas.

## 12. Proveedores de modelo

Ninguno en el producto. En el desarrollo: asistentes de IA que ya usa el dueño. `[supuesto]`

## 13. Especialistas

| Especialista | Qué va a hacer | Por qué lo necesita | Habilidad a crear |
|---|---|---|---|
| Planificación de producción | Validar las reglas de secuenciación y los indicadores | Las reglas de planta no se infieren del código | pendiente de validación de especialista |

## Preguntas y respuestas

| # | Pregunta | Respuesta, con sus palabras |
|---|---|---|
| P1 | ¿Qué se construye? | «el motor de optimizacion de STARTIA-Prod-Planning» |
| P2 | ¿Para qué se hace en paralelo? | «quiero probar si INGOL "sirve" con el piloto» |
| P3 | ¿El motor debe poder reemplazarse? | «deberiamos dejar bien aislado el motor para poder reemplazarlo» |
| P4 | ¿Con qué datos se prueba? | «Los genero yo con la misma forma, valores inventados» |
| P5 | ¿Cuál es la primera implementación? | «hagamos con greedy la primera» |
| P6 | ¿Hay interfaz? | «Motor y una interfaz mínima» |
| P7 | ¿Y el solver? | CP-SAT en la segunda tanda, detrás del mismo contrato |

## Aprobación

Aprobada por una persona. Las preguntas abiertas de la parte 8 (P8 a P11) siguen abiertas y no bloquean el trabajo 1.

- Quién: Ivan Melul (`ivanmelul`), dueño del proyecto
- Fecha: 2026-12-15
- Sus palabras: «ya mire la propuesta. La apruebo»
