---
name: evaluacion-del-resultado
description: Evaluación de si el resultado le sirve al usuario, sobre todo en apps que usan IA o que transforman contenido (resúmenes, informes, extracciones, selección de imágenes o fragmentos). Usala en cada cambio que toca qué se le pide al modelo, cómo se valida su respuesta, o qué parte de la entrada llega a la salida; y al cerrar cada etapa.
---

# Evaluación del resultado

Una validación que mira la forma (los títulos están, en orden) acepta un
resultado vacío. Una optimización que corta la entrada pierde contenido
válido sin que nada falle. Ninguna prueba de "que no explote" lo ve: hay que
mirar el resultado contra la fuente.

## Tres capas, de la más barata a la más cara

### 1. Controles mecánicos, en cada cambio, sin IA y sin costo

Se comprueban sobre cada resultado, en la suite del proyecto:

- **Contenido por sección.** Cada sección obligatoria tiene algo escrito.
  "No hubo decisiones" es contenido (decir que no hubo es distinto de dejarlo
  en blanco); una viñeta sin texto no lo es.
- **Trazabilidad.** Cada cifra y cada fecha del resultado está en la fuente.
  La fecha con su año: si la fuente dice un año y el resultado otro, está
  mal; si la fuente no dice año y el resultado lo agrega, es inventado. Las
  cifras se comparan normalizadas (separadores de miles y decimales de los
  dos estilos).
- **Cobertura.** Lo que entra está en lo que sale: ninguna intervención,
  diapositiva, fila o parte de la fuente se pierde, y en especial **el
  final**, que es lo primero que corta un límite mal puesto. Un recorte
  basado en una marca de inicio ("la última intervención empieza acá") no
  sabe dónde termina la fuente.

- **Fidelidad en cada transformación.** Entre la respuesta del modelo (o la
  fuente) y lo que se entrega hay pasos: leer la respuesta, juntar sus
  partes, armar el documento, escribirlo. Cada paso conserva **todo** el
  contenido (todas las partes de una respuesta que llega en varias, no sólo
  la primera) y **el texto literal**: espacios, saltos de línea, símbolos,
  mayúsculas. Se prueba con ida y vuelta: generar el documento final,
  volver a leerlo y comparar con el texto que entró, con casos que tengan
  espacios dobles, saltos, tabulaciones, símbolos y una respuesta en varias
  partes.

Si una validación del proyecto deja pasar algo que estos controles
rechazan, eso es un hallazgo de la validación.

### 2. Un corpus de casos, en cada cambio

Una carpeta de casos, uno por archivo, cada uno con la fuente, una
respuesta, si se espera **aceptar** o **rechazar**, el motivo, y lo que la
respuesta tiene que contener. El corpus no fija el texto exacto (la IA
cambia de redacción): fija **propiedades**.

Tiene que tener, como mínimo:

- respuestas buenas, incluida una que dice explícitamente que algo no hubo;
- respuestas malas armadas a propósito, una por clase: una sección vacía, un
  año cambiado, una cifra inventada, el final perdido, una respuesta cortada
  a la mitad.

La validación del proyecto corre sobre todo el corpus: tiene que rechazar
todas las malas y aceptar todas las buenas. Las respuestas del corpus están
guardadas o armadas a mano: **el corpus no llama a ningún modelo** y no
cuesta nada. Si hace falta generar respuestas reales, eso es aparte y con el
gasto autorizado del proyecto.

Con datos de clientes: el corpus usa casos sintéticos o anonimizados. Una
fuente real de un cliente no se guarda en el repositorio.

### 3. Evaluación humana, al cerrar una etapa (opcional)

La planilla `planilla-humana.md` de esta carpeta: no más de diez minutos por
caso, sobre tres a cinco casos representativos, para alguien que conoce el
negocio y no necesita saber programar. Es la única capa que mide si el
resultado es **bueno**, no sólo si no está roto. Su resultado se guarda como
una corrida más. Como guion fijo es el piso; la forma que se prefiere es la
entrevista adaptativa de «Firmable y la prueba humana adaptativa», más abajo,
y la planilla queda como banco de preguntas.

## El validador: afinar por vueltas

Las tres capas de arriba dicen si el resultado está roto. Esta sección dice si
**sirve**, contra lo que el owner considera excelente, y cuándo dejar de
mejorarlo. Parte de `objetivo-del-resultado.md`, en esta carpeta: las
palabras textuales del owner, los 17 puntos comunes como base (cada uno con
«qué es», «cómo se comprueba» y si es **imprescindible** o **deseable**) y un
espacio para los puntos propios del proyecto. Se copia al proyecto, se
completa y el owner lo aprueba antes de la primera vuelta. Lo que no está en
el objetivo no se mide.

**Quién juzga.** Un subagente aparte, de rol `criterio`, que recibe el
objetivo, el resultado y las fuentes, y **nunca** el razonamiento de quien
construyó ni una lista de defectos conocidos. Corre encerrado y sin escritura:
juzga el resultado, no lo arregla. Construye otro agente, de rol
`construccion`. Quien mejora no se puntúa a sí mismo.

**Dos validadores independientes, no uno.** Un solo validador deja pasar defectos reales
de forma irregular (en las pruebas encontró entre 4 y 5 de 6 conocidos, y no siempre los mismos). El validador corre
**dos veces, de forma independiente** (cada una sin ver a la otra), y se **juntan sus hallazgos** sin duplicados. En
las pruebas, juntar dos corridas encontró los 6 defectos conocidos las dos veces. Juntar suma también los falsos
positivos de las dos: el que lee los hallazgos los revisa antes de actuar.

**Qué devuelve.** Por cada punto del objetivo, cumplido o no, con la frase o
el dato que lo muestra; y por cada afirmación del resultado, si tiene su
fuente, su marca naranja «elemento a confirmar» o ninguna de las dos (las que
no tienen ninguna se cuentan: la meta es cero). El puntaje es «puntos
cumplidos de N», contado aparte para imprescindibles y deseables.

**La regla, por valor y esfuerzo:**

- **Margen de ruido.** Antes del primer cambio se mide **dos veces** la
  versión de partida; la diferencia es el margen de ruido, de 1 punto como
  mínimo. Con una sola corrida no se separa una mejora del ruido del modelo.
  Una suba dentro del margen no cuenta como mejora.
- **Seguir** sólo si falta un imprescindible y la última vuelta mejoró más que
  el margen de ruido.
- **Preguntar al owner** si sólo faltan deseables y cada vuelta rinde menos que
  la anterior, si la próxima vuelta pasaría el tope de costo declarado, o si
  hace falta una decisión suya o un saber que el agente no tiene. Una vuelta
  sin mejora, con un imprescindible pendiente, también se pregunta.
- **Parar** al llegar a la meta (todos los imprescindibles cumplidos), tras
  dos vueltas seguidas sin mejora, o al llegar al freno de seguridad de
  **5 vueltas**. Se entrega la **mejor versión medida, no la última**.
- El freno de 5 vueltas es sólo eso, un freno: la regla es la de arriba.

**Después de cada vuelta**, una línea que se lee sin saber del tema («Subió de
14 a 16 de 18 en 7 minutos; la vuelta anterior había subido 1 en lo mismo;
faltan 2 puntos, ambos deseables») y un gráfico simple con un punto por vuelta
(el puntaje) y el esfuerzo acumulado (minutos). Lo que es proyección («la
próxima vuelta subiría...») va con la marca naranja «elemento a confirmar»:
no se puede saber. Todo en una página de un solo archivo.

**Registro de aprendizaje.** Una fila por vuelta: puntaje por punto, minutos,
uso de modelo, qué decidió el agente y por qué, qué contestó el owner si se
le preguntó, y al final si el resultado se aceptó. Vive **fuera del
repositorio**: en `generated/aprendizaje/registro.jsonl`, que el `.gitignore`
de `ingol init` deja ignorada. Sirve para mejorar el
criterio con datos y no con intuición.

**Propuestas.** Para una propuesta la meta es «aprobable para iniciar», no
«perfecta». Se declara así sólo con **cero dudas abiertas** y con las palabras
textuales del owner anotadas; si no, la vuelta termina en una pregunta.

Si existe `kits/<lenguaje>/` para el lenguaje del proyecto, trae un ayudante
de vueltas que dice seguir, preguntar o parar con su motivo, escribe el
registro y la página de cada vuelta, y recalcula un registro ya hecho: falla
si el agente siguió de más, paró antes, entregó una versión que no era la
mejor, ignoró el tope de costo, dejó una fila incompleta o declaró «aprobable
para iniciar» con dudas abiertas. También trae el revisor de páginas: la
leyenda de qué significa la marca, una sola vez y arriba; cada marca con su
símbolo, su texto accesible y su tema (sin la etiqueta escrita repetida); el
contador y la lista de elementos a confirmar agrupada por capítulo, con el tema
de cada uno y un enlace a su frase; y 2 o 3 opciones con su recomendación y su
detalle técnico plegado, de largo suficiente y que no repita el cuerpo. Que ese
detalle sea técnico de verdad (arquitectura, tecnología, datos, seguridad,
operación, límites) lo juzga quien revisa. Su README dice cómo usarlos. Sin esa
carpeta, se aplican las mismas reglas a mano.

## Firmable y la prueba humana adaptativa

«Firmable» (se lo puedo mostrar al cliente) son **cuatro cosas juntas**:

1. La **regla de mejora cumplida**, sin imprescindibles pendientes.
2. El resultado **alineado con el objetivo** del proyecto.
3. **Pruebas automáticas con agentes** en tres áreas: seguridad, usabilidad y
   objetivo. Hoy: el revisor de seguridad y las pruebas de entradas raras se
   hacen a mano y nada las exige; la usabilidad se revisa contra criterios
   (una revisión de pantallas, no un uso de la aplicación); el objetivo lo juzga el validador.
4. La **prueba de una persona**, la que va a usar el resultado, que deja su
   feedback.

`firmable` **muestra y no frena**: dice cuáles de las cuatro están y cuáles
faltan, y el costo contra el tope, y siempre termina bien. Sin revisión de
seguridad dice «revisión de seguridad: no consta (hoy se hace a mano)». Un
puntaje bajo o un «firmable: no» no bloquea nada: informa al owner, que decide.
La regla de mejora y el costo se calculan del registro y mandan sobre lo que
se diga a mano (si lo contradice, avisa); lo que no sale del registro
(seguridad, usabilidad, prueba humana, alineamiento) se muestra como
«declarado, no verificado».

**No hay un agente que use la aplicación como un usuario** (abrirla y
recorrerla): lo que hay revisa contra criterios. No se promete ni se simula.

**La prueba humana es una entrevista adaptativa**, de a una pregunta:

1. Abre siempre con una pregunta general y abierta: «contame todo lo que te
   pasó al usarlo». La persona pone todo lo que quiera.
2. Con esa respuesta, más lo que el agente ya sabe (los «elementos a
   confirmar» pendientes, los puntos del objetivo, los puntos débiles
   conocidos), arma la lista de preguntas que sigue. La lista **cambia**
   según lo contado: algunas preguntas aparecen, otras desaparecen y otras se
   reformulan.
3. Una pregunta por mensaje. **Lo ya contado no se pregunta otra vez; se puede profundizar.** Profundizar no es
   repetir: es preguntar algo que la persona no dijo (cuál fue, cuándo pasó, qué hizo, qué esperaba). Una pregunta de
   profundización sobre un tema ya contado se marca como tal y dice en su motivo qué información falta.
4. Cada «elemento a confirmar» pendiente termina en una pregunta o en un
   descarte escrito con su motivo (por ejemplo, la persona ya lo contó).
5. Toda respuesta entra al registro de aprendizaje. `planilla-humana.md` queda
   como banco de preguntas para sacar de ahí; no es el guion.

## Qué se reporta

Cada problema como hallazgo en el formato común (habilidad `hallazgos`), con
capacidad `resultado`, el caso exacto que lo muestra y la prueba (o el caso
del corpus) que lo reproduce.

## Herramientas

Si existe `kits/<lenguaje>/` para el lenguaje del proyecto, trae los tres
controles mecánicos, el lector del corpus y la afirmación de que todas las
malas se rechazan y todas las buenas se aceptan; su README dice cómo usarlos.
