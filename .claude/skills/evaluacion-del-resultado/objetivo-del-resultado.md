# Objetivo del resultado: <nombre del proyecto>

Qué es un resultado excelente, escrito para que alguien distinto de quien lo construye lo pueda medir punto por
punto. Lo usa el validador (habilidad `evaluacion-del-resultado`, sección «El validador: afinar por vueltas»).
Se copia a la carpeta de documentos del proyecto, se completa **antes de la primera vuelta** y lo aprueba el
owner. Lo que acá no está, no se mide.

Cada punto es **imprescindible** o **deseable**, y se marca cumplido o no en cada vuelta. El puntaje es «puntos
cumplidos de N», contado por separado para cada clase. El id de cada punto es `p` y su número con dos cifras
(`p01`); los propios del proyecto siguen la numeración (`p18`, `p19`...).

## Las palabras del owner

Textuales, con sus errores de tipeo: son la fuente de lo que sigue y no se corrigen.

**Sobre qué tiene que pasar para aprobar una propuesta:**

> hay dos partes para esta pregunta y depende de cuanto conozco yo, como owner del proyecto que se va a desarrollar con ingol, sobre el proceso, negocio o materia en general de ese tema. Si conozco poco voy a necesitar mucha ayuda y explicacion de uno de los skills que se deben crear para el proyecto, pero si el proyecto no empezo, probablemente el skill no exista.
> la salida que veo es que exista un entendimiento inicial sin skills, que se presente eso al owner para que evalue y repregunte hasta llegar a algo que le sea "aprobable para iniciar el proyecto". digo esto porque al inicio dificilmente exista una lista especifica de aprobacion.

**Sobre lo que sabe quien contesta:**

> Te lo digo desde mi conocimiento y mi "AI fluency" (en terminos defindos por Anthropic) es elevado. Es decir puedo ir guiando la charla a partir de las interacciones para llegar a un resultado mejor. Pero ese "fluency" mas mi experiencia previa de negocios y tecnologia me permiten contestar sobre la "razonabilidad" de lo que se presenta. Me pregunto si un futuro cliente de ingol tambien tendra ese conocimiento, y no lo puedo asegurar, por lo que me pregunto si podemos agregar como parte de la entrevista inicial de definicion del proyecto, preguntas que ayuden a definir si la persona que esta contestando se va dando cuenta de las capacidades de la IA y la tecnologia; o si por su falta de conocimiento el resultado de la propuesta inicial es mas probable que tenga "huecos" o fallas que puedan ser de conocimiento del negocio o de posibilidades tecnologicas. Por ejemplo si el sistema requiere trabajar con datos, probablemente el owner sepa de excel, y por eso no se imagine que puede tener una arquitectura de base de datos con un server local o en la nube, o archivos json, o alguna otra opcion que el skill de arquitecto pueda sugerir.

**Agregado sobre lo mismo:**

> agrego algo a la pregunta 2. puedo seguir dandote ejemplos que requieran subir ahora skills generales, pero ese no era el objetivo, si no decirte perfiles de owners que nos podemos encontrar y que deberiamos poder descubrir lo antes posible en el proceso de desarrollo para saber cuan certera sera su pedido. No digo preguntar "sabes sobre IA" sino poner preguntas mas generales cuya respuesta no ayuden a inferir el dato. Por ejemplo si hacemos un pedido inicial que diga: "explicame que queres hacer y como lo crearias", podemos analizar la profundidad de la respuesta, si la estructuro bien, explicando objetivos, roles, limitaciones, estructura de sistemas, etc". Si la respuesta es muy vaga sabremos que su "ai fluency" es bajo, y podemos ir guiando con mas profundidad las respuestas, sabiendo tambien que el skill de conocimientos va a ser mas importante en la generacion de opciones y planes de accion.

**Sobre cómo presentar algo que no había imaginado:**

> el agente tiene que explicar opciones para un usuario de negocios con conocimientos basicos de sistemas y ofrecer mas detalle tecnico al owner si lo quiere conocer. Tiene que explicar 2 o 3 opciones y dar su recomendacion y el por que de ella. Siempre tiene que mostrar la infomracion en archivos faciles de leer, en modo visual y dinamico, html es una opcion pero te dejo la definicion de cual es mejor como salida.

**Sobre cómo marcar lo que no está verificado:**

> debe ponerle otro color (naranja?)  y decir algo como "elemento a confirmar" o algo asi

**Ajuste de la marca naranja, tras revisar una propuesta:**

> No hace falta escribir el texto "elemento a confirmar" porque escrito tantas veces distrae. Con dejar el fondo naranja, o escribir las letras en naranja alcanza. Solo hay que explicar al inicio qué significa esa forma de escribir.

> La lista de elementos a confirmar debería estar agrupada por los capítulos en donde se encuentra cada punto. Además el texto de cada elemento tiene sentido dentro del cuerpo del capítulo, pero puesto solo no se entiende. Para la lista debería tener el tema sobre el que se habla, manteniendo el link a la frase resaltada.

**Ajuste de las opciones y de los proveedores, tras revisar una propuesta:**

> El detalle técnico expuesto es muy básico. Ese texto podría estar en el cuerpo. La idea es usar información más técnica en serio sobre la opción, hablando algo de la arquitectura, la tecnología, etc. Algo que alguien con conocimientos adicionales puede entender.

> Puede no ser claro para muchos qué es un proveedor de IA. Quizás conviene preguntar si va a usar ChatGPT, Claude, los dos al mismo tiempo, o algún otro no mencionado. O crear una tabla con los posibles proveedores para que anoten.

**Sobre seguir mejorando, o parar:**

> hay forma de que se pueda estimar la mejora vs el esfuerzo de obtenerla? me parece que la relacion esa es la que yo por sentido comun usaria para definir. A veces supongo que se podra mostrar o contar el resultado al owner y preguntar que hacer, pero otras deberiamos buscar la forma de que se entienda esa capacidad de mejora vs el esfuerzo

> sigamos con la opcion recomendada, pero dejemos registro de que en el futuro podamos aprender de como se trabajo para poder mejorar el criterio

**Sobre qué tiene que cumplir el resultado final para firmarlo:**

> tiene que cumplir con las reglas qeu venimos hablando hasta ahora sobre la posibilidad de mejora y el alineamiento con el objetivo buscado. Tiene que pasar por una etapa de testeo automatico hecho con agentes, tanto de seguridad, de usabilidad y de cumplimiento de objetivos, como por un control y testeo por porte del humano para tener feedback de lo que ve y usa

**Sobre lo que, si faltara, haría que no firme:**

> lo unico que se me ocurre viendo como estamos desarrollando ahora Ingol, es que no tenga espacio en github, o alguna otra cosa que prefiera postergar para no gastar mas dinero

**Sobre la prueba de una persona:**

> que el agente le pregunte de a una cosa, pero empezaria con una pregunta general donde pueda poner todo lo que le paso, y que basado en esa respuesta, mas otras cosas qeu el agente sepa, siga la lista de preguntas donde algunas apareceran, desaparecera o se modificaran, segun la respuesta inicial del owner

## La meta

- Meta de la etapa de propuesta: **«aprobable para iniciar»**, no «perfecta». Se cumple cuando todos los puntos
  imprescindibles están cumplidos.
- Qué hacer con los deseables lo decide el owner en cada proyecto: `imprescindibles` (se para al cumplir los
  imprescindibles) o `todos` (con los imprescindibles cumplidos, el agente le pregunta al owner si vale seguir
  por los deseables). Elegido para este proyecto:
- Tope de costo que acepta el cliente (el mismo que declara la propuesta; unidad y cantidad):

## El margen de ruido

Antes del primer cambio se mide **dos veces** la versión de partida. La diferencia entre las dos medidas es el
margen de ruido, de **1 punto como mínimo**: con una sola corrida no se separa una mejora del ruido del modelo.
Una suba dentro del margen no cuenta como mejora.

## El freno de seguridad

**5 vueltas** como máximo. Es un freno de seguridad y no la regla: la regla es seguir, preguntar o parar según
el valor y el esfuerzo (sección «El validador: afinar por vueltas»).

## Los puntos comunes

La base de todo proyecto. Se confirman con el owner; lo que sobre se saca y lo que falte va en la sección de
puntos propios.

### 1. Cada afirmación tiene su fuente, o está marcada «elemento a confirmar»

- **Id:** p01
- **Clase:** imprescindible
- **Qué es:** Ninguna afirmación de la propuesta queda sin una de las dos cosas. Una afirmación que le atribuye algo a una persona («el dueño eligió», «aprobó», «pidió», «dijo») necesita su cita textual o un registro verificable; si no está a la vista, cuenta como afirmación sin fuente.
- **Cómo se comprueba:** Un conteo (herramienta o revisor aparte) de las afirmaciones sin fuente y sin marca. Tiene que dar 0.

### 2. Nada de lo que pidió el cliente se pierde

- **Id:** p02
- **Clase:** imprescindible
- **Qué es:** Todo lo que pidió el cliente aparece en la propuesta o en «fuera de alcance», con su motivo.
- **Cómo se comprueba:** Un revisor aparte contrasta el pedido y la entrevista con la propuesta. Tiene que dar 0 pedidos perdidos.

### 3. Se entiende sin saber programar

- **Id:** p03
- **Clase:** imprescindible
- **Qué es:** Lenguaje de negocio, para alguien con conocimientos básicos de sistemas. Los términos técnicos se explican la primera vez. «Proveedor de IA» no se da por sabido: se pregunta algo concreto («¿qué asistente de IA usa o quiere usar: uno, varios a la vez o ninguno?») con una tabla de los asistentes que el cliente conoce para que anote cuál.
- **Cómo se comprueba:** El validador lista los términos técnicos que no se explican, y la propuesta trae la pregunta concreta y la tabla en «Proveedores de modelo».
- **Elemento a confirmar:** El conteo de términos sin explicar es una aproximación, no la prueba de que alguien lo entendió.

### 4. Declara su costo y su límite

- **Id:** p04
- **Clase:** imprescindible
- **Qué es:** Qué cuesta construir y mantener (alojamiento, minutos de CI, uso de modelo, suscripciones) y cuál es el tope que el cliente acepta.
- **Cómo se comprueba:** El validador comprueba que existan el costo y el tope. Si algo lo supera, el agente pregunta en vez de seguir.

### 5. Se adapta a quien responde

- **Id:** p05
- **Clase:** imprescindible
- **Qué es:** La entrevista abre con un pedido general y se analiza la profundidad de la respuesta (objetivos, usuarios, limitaciones, estructura, qué sabe y qué supone). Más guía si la respuesta es vaga; el perfil se actualiza durante la charla.
- **Cómo se comprueba:** Respuestas de ejemplo en tres niveles (vaga, media, estructurada), a ciegas: la guía tiene que separarlas.
- **Elemento a confirmar:** Se prueba con respuestas simuladas, no con gente real.

### 6. Ante una decisión técnica que el cliente quizás no imagina, ofrece 2 o 3 opciones

- **Id:** p06
- **Clase:** imprescindible
- **Qué es:** Cada opción en palabras de negocio en el cuerpo (lo básico), una recomendación con su porqué, el detalle técnico plegado y técnico de verdad (arquitectura, tecnología, datos, seguridad, operación, límites, para alguien con conocimientos adicionales; no un resumen de lo básico), y qué pasa si después hay que cambiarla. Por ejemplo, de planilla a base de datos.
- **Cómo se comprueba:** El validador cuenta las opciones (2 o 3), la recomendación con su porqué, el detalle plegado (de al menos 200 caracteres y distinto del texto de negocio) y la nota de qué pasa si se cambia. Un revisor aparte juzga si el detalle es técnico de verdad.
- **Elemento a confirmar:** El largo mínimo es un piso que una máquina puede ver, no la prueba de que el detalle sea técnico.

### 7. Se presenta en un archivo visual, con lo no verificado en naranja

- **Id:** p07
- **Clase:** imprescindible
- **Qué es:** Una página HTML de un solo archivo, de solo lectura (el cliente responde en la conversación con el agente). Cada «elemento a confirmar» va sobre fondo naranja con un símbolo, sin repetir la etiqueta escrita; arriba, una sola vez, una leyenda explica qué significa, y una lista, agrupada por capítulo, dice el tema de cada uno con un enlace a su frase.
- **Cómo se comprueba:** Una herramienta comprueba que la página existe, que la leyenda está una sola vez, que cada marca tiene su símbolo, su texto accesible y su tema, que el contador coincide con las marcas, y que la lista está agrupada por capítulo y cada tema enlaza a una marca existente.

### 8. Las dudas del owner están resueltas

- **Id:** p08
- **Clase:** imprescindible
- **Qué es:** El ciclo propuesta, preguntas del owner, propuesta corregida se repite hasta que el owner diga «aprobable para iniciar». El validador muestra las dudas que quedan abiertas.
- **Cómo se comprueba:** La lista de dudas abiertas está vacía y el owner lo declara con sus palabras. Es una decisión del owner; ninguna herramienta la reemplaza.

### 9. Define qué especialistas hacen falta

- **Id:** p09
- **Clase:** deseable
- **Qué es:** A partir del objetivo, qué especialistas necesita el proyecto y qué juzga cada uno. Se crean después de que el owner apruebe la propuesta.
- **Cómo se comprueba:** Cada especialista tiene «qué juzga», de qué parte del objetivo sale y su fuente. Una propuesta aprobada con poco conocimiento del tema queda marcada «pendiente de validación de especialista».

### 10. Sigue, pregunta o para, según valor y esfuerzo

- **Id:** p10
- **Clase:** imprescindible
- **Qué es:** Sigue solo si falta algo imprescindible y la última vuelta mejoró más que el ruido. Pregunta al owner si lo que falta es deseable y cada vuelta rinde menos, si la próxima vuelta pasaría el tope de costo, o si necesita su decisión o un saber que no tiene. Para al llegar a la meta o tras dos vueltas sin mejora, y entrega la mejor versión medida, no la última.
- **Cómo se comprueba:** Una herramienta recalcula el registro de vueltas y falla si el agente siguió de más, paró antes o entregó una versión que no era la mejor.
- **Elemento a confirmar:** Las proyecciones hacia adelante (cuánto mejoraría la próxima vuelta) no se pueden saber; van marcadas así.

### 11. Después de cada vuelta, una línea en llano y un gráfico

- **Id:** p11
- **Clase:** imprescindible
- **Qué es:** Por ejemplo: «Subió de 14 a 16 de 18 en 7 minutos; la vuelta anterior había subido 1 en lo mismo; faltan 2 puntos, ambos deseables».
- **Cómo se comprueba:** La página de cada vuelta trae la línea, un punto del gráfico por vuelta y el esfuerzo acumulado.

### 12. Deja registro para aprender

- **Id:** p12
- **Clase:** imprescindible
- **Qué es:** Cada vuelta guarda: puntaje por punto, minutos, uso de modelo, qué decidió el agente y por qué, qué respondió el owner, y después si el resultado fue aceptado. Vive fuera del repositorio.
- **Cómo se comprueba:** Cada vuelta tiene su fila completa en el registro.
- **Elemento a confirmar:** Dónde se guarda lo propone quien arma el proyecto (fuera del repositorio): el owner lo confirma o lo cambia.

### 13. Está alineado con el objetivo del proyecto

- **Id:** p13
- **Clase:** imprescindible
- **Qué es:** El validador juzga el resultado contra el objetivo escrito.
- **Cómo se comprueba:** El puntaje del validador llegó a la meta, o se paró por una decisión registrada.

### 14. Pasó una revisión de seguridad

- **Id:** p14
- **Clase:** imprescindible
- **Qué es:** Revisión de seguridad del código y pruebas con entradas raras.
- **Cómo se comprueba:** Existen el revisor de seguridad y las pruebas de entradas raras, pero hoy se hacen a mano y nada las exige; el sistema sólo muestra si se hicieron.
- **Elemento a confirmar:** Falta decidir si se exigen en el resultado final o queda como hoy.

### 15. Pasó una revisión de usabilidad

- **Id:** p15
- **Clase:** imprescindible
- **Qué es:** Una revisión de la pantalla contra criterios pensados para quien no programa.
- **Cómo se comprueba:** La habilidad de pantallas revisa contra criterios. No es un agente que use la aplicación como un usuario.
- **Elemento a confirmar:** El pedido era una prueba automática de usabilidad hecha con agentes que recorran la aplicación. Esa prueba no existe todavía.

### 16. Una persona lo probó y dejó su feedback

- **Id:** p16
- **Clase:** imprescindible
- **Qué es:** Una entrevista adaptativa: abre con «contame todo lo que te pasó al usarlo» y sigue de a una pregunta, con una lista que cambia según lo que contó y lo que el agente ya sabe.
- **Cómo se comprueba:** La primera pregunta es abierta; dos respuestas iniciales distintas dan listas distintas; ningún «elemento a confirmar» pendiente queda sin pregunta o descarte; lo ya contado no se repite (se puede profundizar con una pregunta que pida algo que la persona no dijo, marcada como profundización y con su motivo); todo va al registro.
- **Elemento a confirmar:** Quién hace la prueba no se dijo: se supone que quien va a usar el resultado.

### 17. No supera el límite de costo

- **Id:** p17
- **Clase:** imprescindible
- **Qué es:** El trabajo no choca con un tope de espacio, minutos o gasto que el cliente prefiere no pasar.
- **Cómo se comprueba:** El costo real se compara con el tope declarado en la propuesta.
- **Elemento a confirmar:** Hoy el tope existe sólo para el gasto de modelo; para minutos y espacio de CI no existe todavía.

## Los puntos propios de este proyecto

Los que salen de la propuesta de este proyecto (su materia, sus riesgos, lo que el cliente no negocia). Mismo
formato: id, clase, qué es y cómo se comprueba. Un punto que no se puede comprobar no entra: se reescribe hasta
que se pueda, o va a la propuesta como duda.

### 18. <título>

- **Id:** p18
- **Clase:** imprescindible o deseable
- **Qué es:**
- **Cómo se comprueba:**
