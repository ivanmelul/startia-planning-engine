---
name: ux-ui
description: Revisión y diseño de páginas y pantallas que lee una persona para decidir (un brief, un tablero, un informe vivo, una propuesta, una página de resultados). Primero comprueba que la página dice la verdad y se entiende (rótulos y contadores que cuadran, lo repetido agrupado, lo verificado distinto de lo no verificado, cobertura, jerga); después, un listón de «profesional» que se mira en la página renderizada. Usala antes de crear o cambiar cualquier página HTML o pantalla que va a ver el dueño, un director o un cliente, al revisar una que ya existe, y cuando alguien dice que una página «se ve fea», «no se entiende» o «no sé qué es cierto».
---

# UX y UI: páginas que se entienden y se ven profesionales

Una página puede verse bien y mentir en un contador, o ser correcta en cada dato y no servir. Quien
la lee no programa: juzga por lo que ve. Esta habilidad revisa primero que la página diga la verdad
y se entienda, y después que se vea profesional; lo que cuenta es la página renderizada, no el
código ni las intenciones.

**Qué NO cubre:** si el contenido es verdadero o sirve (`evaluacion-del-resultado`), el diseño de
una aplicación que usa un modelo de IA (`aplicaciones-con-ia`), las entradas armadas a propósito
(`entradas-adversariales`), el formato de los hallazgos (`hallazgos`) ni qué se propone en una
propuesta (`de-la-idea-a-la-solucion`): acá se decide cómo se ve y cómo se lee.

## Cuándo usarla

- Antes de construir una página o pantalla que va a leer alguien que decide: **first a sketch the owner approves, also for each correction; tests and reviews only after the yes** (`D-273`; INGOL's `docs/method/PROJECT_PRACTICES.md`, "Sketch before building").
- En cada cambio que agrega, mueve o renombra algo que el lector ve.
- Al revisar una página que ya existe y al cerrar una etapa que entrega algo.

## Si revisás una página que ya existe

**Orden obligatorio: primero la revisión de contenido y lectura, después la de diseño.** Una página
linda con un contador falso engaña más que una fea. Estas cinco comprobaciones se hacen siempre,
mirando cada número y cada rótulo contra lo que hay debajo (el detalle está en
`revision-de-lectura.md`):

1. **Cada rótulo, título de grupo y contador dice la verdad.** Sumá lo que hay debajo y comparalo
   con lo que anuncia. Buscá un título que agrupa más de lo que dice, columnas o totales que no
   cuadran con los contadores de arriba y un contador o columna que vale siempre lo mismo o repite otro.
2. **Lo repetido está agrupado.** Varios ítems o tarjetas del mismo tema, producto o fuente no
   ocupan lugares separados: van juntos, con cuántos son.
3. **Lo verificado y lo no verificado se ven distintos.** Buscá frases que declaran su propia falta
   de verificación («sé que…», «creo que…», «supongo», «según recuerdo», «sin confirmar») y una
   conclusión firme sobre algo que la propia página dice que no pudo leer o comprobar, con el mismo
   aspecto que lo comprobado (en la voz del dueño no se marca con color: se quita o se le pone fuente).
4. **Cobertura y avisos.** Lo parcial, lo que falló y lo que no se pudo leer no figuran como «bien»:
   se dicen arriba.
5. **Términos sin explicar.** Cada sigla o nombre interno se explica la primera vez o se reemplaza;
   la lista de los que faltan va en lo que se devuelve.

Recién después se pasa el listón de diseño.

## De quién es la voz

Preguntate quién firma lo que la página afirma: eso define qué se permite.

### a) Material de un tercero o de un cliente

Propuestas, informes de revisión, resúmenes hechos con lo que mandó otro: el lector distingue lo
comprobado de lo supuesto sin ejecutar nada. Por eso:

- **Página pasiva:** sin JavaScript, sin formularios y sin nada que cargue de afuera (tampoco
  tipografías: se usan las del sistema, bien elegidas).
- **La marca naranja «elemento a confirmar» va sólo sobre lo no verificado**, con símbolo y texto
  accesible, sin la etiqueta escrita en cada marca; una leyenda arriba, una sola vez, y la lista
  agrupada por capítulo con tema y enlace. Cada cifra comprobada lleva su fuente.
- El listón visual de abajo rige igual: índice fijo con enlaces internos en lugar de menú con
  vistas, el detalle plegado en `details` y el gráfico hecho en HTML y CSS o en SVG incrustado.

Si existe `kits/<lenguaje>/` para el lenguaje del proyecto, su ayudante de páginas arma la leyenda y
la lista (detalle en `material-de-terceros.md`).

### b) La voz del dueño o de la casa

Un brief, un tablero, un informe vivo que el dueño firma. Acá **no se usa la marca naranja de
duda**: sobre la voz del dueño le quita peso a todo. En cambio:

- **Lo que no tiene fuente no se afirma.** Las cifras de terceros llevan su enlace, que abre en otra
  pestaña; las propias dicen de dónde salen.
- Se permiten menú lateral con grupos, vistas, gráficos e interacción con **JavaScript propio y
  mínimo**, sin bibliotecas ni recursos externos fuera de las tipografías. La página tiene que verse
  completa aunque el JavaScript no corra (por ejemplo, al imprimirla).
- Se parte del esqueleto `base-pagina/` en lugar de empezar de cero.

Si la página mezcla las dos voces, la parte ajena se rotula como tal, con su enlace, y la voz del
dueño no lleva marca.

## El listón de «profesional»

Se juzga **después** de las cinco comprobaciones de contenido, punto por punto y mirando las
capturas, no el código: si no pasa, no se entrega.

1. **Identidad.** Paleta de 4 a 6 colores con nombre, 2 o 3 roles tipográficos y una escala fija,
   declarados al comienzo; la marca de la casa arriba.
2. **Navegación.** Menú lateral con grupos que marca dónde está el lector (en la voz de un tercero,
   índice fijo con enlaces): sin menú, el lector se pierde.
3. **Jerarquía.** En la primera pantalla se lee qué es el documento y para qué le sirve al lector;
   qué se le pide sólo si el documento pide algo (una propuesta que se aprueba): un documento que
   informa no inventa un pedido. Un solo título dominante; lo demás está a un toque.
4. **Color con intención.** Un acento para lo actual y lo que se toca; los colores de estado sólo
   para estados; cero color decorativo.
5. **Un visual central donde la información tiene forma.** Un camino o un plan se dibuja por etapas
   y estado, sin escala de tiempo ni fechas (salvo que el dueño o una fuente fechada las pida), con
   un marcador «estamos acá» sobre la etapa en marcha; una cifra que cambia, en un gráfico a escala
   con ejes y rótulos reales. Un párrafo que describe un recorrido es un gráfico que falta.
6. **Interacción útil.** Cada interacción responde una pregunta del lector y anda con teclado; nada
   que haga falta para decidir queda escondido.
7. **Claro y oscuro.** Los dos diseñados, no invertidos, con contraste suficiente; el estado se lee
   por la forma y la palabra, no sólo por el color.
8. **Teléfono.** A 390 px no hay desplazamiento hacia los costados, el menú se usa con el pulgar y
   el gráfico sigue legible.
9. **Enlaces.** Los externos abren en otra pestaña (`target="_blank"` con `rel="noopener
   noreferrer"`) y llevan un símbolo; los internos, en la misma.
10. **Movimiento.** Como mucho una animación, con un propósito, y apagada si la persona pidió menos
    movimiento; foco visible en todo lo que se toca.
11. **Sin clichés ni restos.** Ninguno de los clichés de `pautas-de-diseno.md`; nada de «cargando»,
    marcadores sin reemplazar ni texto de relleno. Error común: lo pospuesto va como parada del
    camino con su estado, no suelto al lado de la leyenda.

## Proceso

1. **Plan en tokens.** La voz (a o b), qué tiene que saber el lector y si se le pide algo, el visual
   central, la paleta con nombres, los roles tipográficos y el concepto de layout (pautas en
   `pautas-de-diseno.md`).
2. **Construir** desde `base-pagina/` (su `README.md` dice cómo adaptarlo) o, en la voz de un
   tercero, con el ayudante de páginas del kit.
3. **Renderizar y mirar.** Capturas a 1440, 1024 y 390 px, en claro y en oscuro, con el ayudante de
   pantallas del kit, `pantallas` (cómo usarlo: la habilidad `prueba-como-usuario`); abrirlas y mirarlas.
4. **Criticar y corregir**, hasta tres vueltas: primero las cinco comprobaciones de contenido y
   `revision-de-lectura.md`, después el listón y las preguntas de director de arte. Cada vuelta
   anota qué se corrigió y qué queda.

## Errores a no repetir

De una página real que pasaba una lista de defectos y el dueño rechazó:

- **Página plana**, sin menú ni vistas; **la marca de duda sobre todo**, también sobre la voz del dueño.
- **Explicar el problema en lugar de lo que se va a hacer**, y listar limitaciones en lugar de decir
  qué es y para qué sirve.
- **Fechas inventadas** para llenar un plan (el camino va por etapas y estado) y **jerga** sin explicar.

## Archivos de esta habilidad

| Archivo | Cuándo leerlo |
|---|---|
| `revision-de-lectura.md` | Al revisar: el detalle de las cinco comprobaciones y de la lectura |
| `pautas-de-diseno.md` | Al hacer el plan en tokens y en cada vuelta de crítica |
| `material-de-terceros.md` | Cuando la página es de la voz de un tercero (uso a) |
| `base-pagina/` | Al construir una página de la voz de la casa (uso b) |

## Qué se devuelve

Cada problema como hallazgo en el formato común (habilidad `hallazgos`), con capacidad `otra` y área
`ux-ui`: qué está mal, dónde se ve y cómo debería ser. Primero los de contenido, con los números
cuyo rótulo no coincide y los términos técnicos sin explicar; después el listón punto por punto. Un
número que dice lo que no es, un fallo ocultado o un punto del listón que no se cumple es como
mínimo P1; lo demás, P2 o P3. Lo bien resuelto también se dice, y lo que no se pudo ver (otro ancho,
otro tema, otra pantalla), como no revisado.
