# Revisión de lectura

La parte de la habilidad `ux-ui` que mira si la página se **entiende**: once
puntos que valen para las dos voces (la de un tercero y la de la casa). El
listón visual del `SKILL.md` dice si se ve profesional; esto dice si el lector
termina sabiendo qué es cierto y qué tiene que hacer. Se pasan con la página
renderizada delante, no con el código.

## 1. Cada rótulo y cada número dicen lo que dicen

Un total tiene que coincidir con lo que rotula. Si un rótulo dice
«descartados» y el número incluye lo que falló o lo que no se pudo leer, la
página miente aunque cada dato sea cierto. Para cada número: ¿de dónde sale?
¿suma lo que el rótulo promete? ¿coincide con la suma de sus partes? Dos
números que no cierran son un hallazgo aunque haya una explicación. En un
gráfico, la escala empieza en cero cuando el largo de la barra es el dato.

## 2. Lo repetido se agrupa

El mismo hecho contado varias veces (la misma novedad por varias fuentes, el
mismo error en varias filas) se muestra **una vez**, con cuántas veces apareció
y dónde. Repetir cansa y hace creer que hay más de lo que hay. Mirá también que
el agrupado no esconda diferencias que importan.

## 3. Lo verificado se separa de lo no verificado

En la voz de un tercero, el lector tiene que distinguir qué está comprobado
contra una fuente y qué no:

- **Separación:** lo no verificado lleva un marcado que no admite confusión,
  no el mismo aspecto que lo comprobado.
- **Marca visible, que no dependa del color:** color **y** un símbolo, con su
  texto accesible. Sólo color no alcanza. La etiqueta escrita no se repite en
  cada marca: una leyenda arriba, una sola vez, explica qué significa.
- Un contador de cuántos elementos están sin verificar, después de la primera
  pantalla, y la lista agrupada por capítulo, con el tema de cada elemento y
  un enlace a su frase.
- Si casi todo está marcado, la marca deja de separar: falta comprobar, no
  marcar más.

En la voz de la casa no hay marca de duda: lo que no tiene fuente no se afirma,
y cada cifra de un tercero lleva su enlace.

## 4. Lo que importa y lo que falló, arriba

Lo primero que se ve es lo que el lector tiene que saber: qué es, para qué le
sirve, qué se le pide, sólo si el documento pide algo, y **lo que salió mal** (una fuente que no se pudo leer, un paso que
falló, datos incompletos). Las fuentes caídas no se entierran en un pie de
página: una página que oculta que le falta una parte parece completa y engaña.
Si todo salió bien, también se dice, arriba y en una línea.

## 5. Qué hacer después

Cada bloque termina en una acción clara: confirmar, decidir, abrir el detalle,
esperar, no hacer nada. «No hace falta hacer nada» es una acción válida y se
escribe.

## 6. Divulgación progresiva

Primero lo que alcanza para decidir; el detalle (cómo se calculó, registros,
identificadores) va **plegado** o en otra vista, y no contiene nada que haga
falta para decidir. Cuando se ofrecen opciones, 2 o 3, con la recomendada
marcada y por qué; lo plegado es técnico de verdad, no una versión corta de lo
básico.

## 7. Primero el teléfono

En el teléfono, una sola columna; nada que obligue a desplazarse hacia los
costados; texto legible sin acercar los dedos; objetivos táctiles cómodos;
tablas y gráficos que se reorganizan en vez de cortarse.

## 8. La jerga se explica la primera vez

Cada término técnico, sigla o nombre interno se explica la primera vez que
aparece, con palabras de todos los días, o se reemplaza. Armá la lista de
términos de la página y buscá cuáles no están explicados: es parte de lo que
se devuelve.

## 9. Contraste y no depender solo del color

Texto con contraste suficiente en claro y en oscuro; toda distinción que hace
el color (hecho, en curso, en riesgo) se repite con forma o texto. Los gráficos
tienen un título que dice qué muestran. Sacale el color a la captura (escala de
grises) y mirá qué se pierde.

## 10. Estados vacíos y de error visibles

Qué ve el lector cuando no hay nada, cuando algo está cargando y cuando falló:
cada estado **existe, se ve y dice qué pasó y qué hacer**. Una lista vacía sin
explicación se lee como un error o como que todo está bien.

## 11. Carga de lectura

Contá cuántos bloques, palabras y datos compiten antes del primer punto de
decisión. Lo importante cabe en una pantalla; lo demás está a un toque.

## Lista de verificación

- [ ] Cada número coincide con su rótulo y con la suma de sus partes.
- [ ] Lo repetido está agrupado, con su cantidad.
- [ ] En la voz de un tercero, lo no verificado lleva color y símbolo, una
      leyenda arriba lo explica una vez y hay contador y lista por capítulo; en
      la voz de la casa, no hay marca de duda y cada cifra ajena tiene enlace.
- [ ] Lo importante y lo que falló están arriba.
- [ ] Cada bloque dice qué hacer después, incluido «nada».
- [ ] El detalle está plegado o en otra vista y no hace falta para decidir.
- [ ] A 390 px se lee sin desplazarse hacia los costados.
- [ ] Cada término técnico está explicado la primera vez que aparece.
- [ ] El contraste alcanza y nada depende sólo del color.
- [ ] Los estados vacío, de carga y de error existen y se explican.
- [ ] Lo necesario para decidir cabe en una pantalla.
