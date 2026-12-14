# Pautas de diseño

Lo que la habilidad `ux-ui` pide para que una página se vea hecha por alguien
que sabe. Ninguna depende de una herramienta ni de un proveedor: son decisiones
que se toman antes de escribir y se comprueban mirando la página renderizada.

## Plan en tokens

Antes de la primera línea, se escribe en el comienzo del estilo:

- **Paleta de 4 a 6 colores con nombre propio** (no `azul1`, `gris2`): un
  fondo, una superficie, la tinta, un texto secundario, un acento y los estados
  que la página de verdad tiene. Cada color tiene un trabajo; si dos hacen lo
  mismo, sobra uno.
- **2 o 3 roles tipográficos**: títulos, texto y cifras. Una escala fija (por
  ejemplo 12, 14, 16, 20, 26, 36, 48) y nada fuera de ella.
- **Concepto de layout** en una frase: «menú lateral con tres vistas y un
  camino por etapas en la segunda», no «una página linda».
- **Un detalle propio del tema**: algo que sólo tendría esta página (la
  cuadrícula de plano en un informe técnico, las etapas numeradas como en una
  hoja de ruta). Es lo que hace que no parezca una plantilla.

## Tipografía

- Personalidad en los títulos, sobriedad en el texto. Las cifras en una letra
  de ancho fijo y con números tabulares, para que se alineen.
- Siempre con respaldo: una pila de tipografías del sistema que se vea bien
  si la primera no está. En la voz de un tercero no se descarga ninguna; en la
  de la casa se puede descargar una o dos, y la pila de respaldo tiene que
  aguantar sola.
- Líneas de 60 a 75 caracteres en el texto corrido; interlineado amplio en el
  texto y apretado en los títulos.

## Color

- **Neutros elegidos**, no el gris por defecto: un fondo un poco frío o un poco
  cálido, nunca blanco puro con negro puro.
- **Un acento** para lo actual, lo seleccionado y lo que se toca. Los colores de
  estado (hecho, en curso, en riesgo) sólo para estados.
- **Claro y oscuro diseñados**: el oscuro no es el claro invertido; los acentos
  se aclaran y las superficies se separan por luminosidad, no por sombra. Los
  dos con contraste suficiente para el texto chico.
- El estado se dice con **forma y palabra** además del color: círculo lleno
  para hecho, medio lleno para en curso, aro vacío para próximo, rombo para en
  riesgo.

## Layout

- `grid` y `flex` con `gap`; nada de márgenes sueltos para separar.
- Un gutter mínimo de 16 px en el teléfono; a 390 px no hay desplazamiento
  hacia los costados (`minmax(0, 1fr)` en las columnas que tienen texto largo).
- Tarjetas con borde y relleno **sólo** donde agrupan algo que se lee junto;
  el resto respira sobre el fondo. No todo va en una caja.
- No todo centrado: el texto se alinea a la izquierda y el ojo sigue una
  columna.
- Radios y sombras con intención: uno chico para controles, uno grande para
  bloques; no el mismo en todo.

## Gráficos

- **A escala**: el largo o la altura es el dato, con ejes y rótulos reales
  (meses, cantidades), la escala desde cero y la referencia que importa (la
  meta, el promedio) dibujada.
- Rótulo directo sobre la marca en vez de leyenda cuando se puede; título que
  dice qué muestra y de dónde sale el dato.
- Un camino o un plan se dibuja por etapas, sin escala de tiempo, sin fechas,
  meses, trimestres ni estimaciones, salvo que el dueño o una fuente fechada
  las pida: una fecha que nadie dio se lee como compromiso y casi siempre
  envejece mal. Cada etapa con su estado (hecho, en marcha, siguiente, decisión
  del dueño, más adelante) y qué entrega, y un marcador «estamos acá» sobre la
  etapa en marcha. Lo pospuesto también es una etapa, con su estado.
- «A escala» es para los gráficos de números: el largo de la barra es el dato.
- En el teléfono, el gráfico se reorganiza (rótulos arriba de la barra, el camino
  en vertical) en lugar de achicarse hasta no leerse.
- Proyecciones y estimaciones con otro trazo (rayado, punteado) y dicho en el
  título.

## Movimiento e interacción

- La página está **completa en reposo**: sin «cargando», sin contenido que
  aparece sólo al desplazarse, legible sin JavaScript y al imprimir.
- **Una sola animación orquestada**, con un propósito: por ejemplo, las etapas
  del camino aparecen en orden al entrar a la vista. Con
  `prefers-reduced-motion`, no se mueve nada.
- Foco visible en todo lo que se toca; todo lo que se hace con el ratón se hace
  con el teclado; los botones dicen qué hacen (también para un lector de
  pantalla).
- El tema elegido se recuerda si el navegador lo permite, y la página funciona
  igual si no.

## Clichés del diseño generado

Delatan una página hecha sin criterio. Ninguno entra:

- Crema con serif y terracota.
- Negro con un único acento verde ácido.
- Degradé violeta a azul.
- Emoji como viñetas o como iconos.
- Todo centrado, en una sola columna angosta, en el escritorio.
- El mismo radio y la misma sombra en cada elemento.
- Un naranja de alerta en cosas que no son una alerta.

## Preguntas de director de arte

En cada vuelta, frente a las capturas:

1. Si tapo el texto, ¿se entiende qué es lo más importante de cada pantalla?
2. ¿Hay algo que sólo esta página tendría, o podría ser de cualquiera?
3. ¿Cada color está haciendo un trabajo? ¿Cuál sobra?
4. ¿El visual central explica algo que el texto no explicaba?
5. ¿Qué se rompe a 390 px y en oscuro?
6. ¿Qué le daría vergüenza mostrar a un diseñador senior? Eso se corrige
   primero.
