# Crear la habilidad de un especialista del proyecto

Esta guía dice cómo se crea, cuando un proyecto la pide, la habilidad de un especialista (por ejemplo un controller, un
experto en datos o uno del rubro del cliente). Se usa **después** de que el dueño aprobó la propuesta, con la fila del
especialista que está en su parte «Especialistas». La habilidad nace y vive **en el proyecto**, nunca en INGOL.

## Cuándo se crea una

- Cuando la propuesta aprobada tiene una fila de especialista con «habilidad a crear». Se crea una por fila, ni una más.
- Si durante el trabajo aparece una necesidad que la propuesta no preveía (algo que ninguna habilidad existente cubre),
  no se improvisa: se agrega la fila a «Especialistas», se le explica al dueño (sección siguiente) y se crea con este
  mismo proceso solo cuando la aprueba. No se crea una habilidad para algo que una habilidad general de INGOL ya cubre.

## Qué se sabe y qué no se sabe (lo que se midió)

En las pruebas de INGOL, un modelo sin habilidad ya encontraba los errores de manual de una materia conocida y ya sabía
qué preguntar en dos países muy presentes en lo que sabe el modelo. **Escribir una habilidad con el conocimiento general
de una profesión no mejora al modelo.** Lo que una habilidad de especialista sí puede aportar es:

1. **El método para ubicar el marco** de ese proyecto: país, normas, criterios de la empresa, y qué se pregunta para
   descubrirlo, solo sobre lo que afecta al proyecto.
2. **Lo propio de este cliente**, que el modelo no puede saber: sus reglas, sus políticas, sus formatos, sus términos.
   Esto sale de las respuestas del cliente, no de la memoria del modelo.
3. **Una frontera honesta:** qué se puede comprobar con lo que el proyecto tiene y qué se marca «elemento a confirmar» y
   se deriva a un profesional (contador, abogado, médico, ingeniero) que lo valide.

Si la materia es poco conocida (un país, un oficio o una norma poco comunes), el modelo puede no saber qué preguntar:
ahí el método y la validación humana pesan más. Esto no se midió: se mira en cada proyecto.

## Qué se le explica al dueño antes de crearla

Una habilidad es una instrucción permanente para los agentes del proyecto: cambia cómo trabajan. Por eso la aprueba el
dueño, y para aprobarla tiene que entenderla sin saber de programación. Se le explica, en palabras de negocio:

- **Cuál es y qué va a hacer:** qué va a revisar o preguntar y qué va a devolver.
- **Por qué la necesita el proyecto:** qué parte del pedido o del objetivo la exige (con sus palabras) y qué pasaría
  sin ella.
- **Qué no va a hacer,** y quién valida lo que no puede comprobar.

Se cierra con una pregunta concreta: «¿esto coincide con lo que querés del proyecto?». La respuesta, con sus palabras,
queda en el registro de aprendizaje. Sirve también de control: si el dueño dice que un especialista no encaja o que
falta otro, el desvío está en cómo se entendió el objetivo, y se corrige la propuesta antes de escribir la habilidad.
No se crea ninguna sin esa respuesta.

## Cómo se crea

1. **Quién la escribe.** Un agente de rol `construccion`, distinto del que después la usa para juzgar. Escribe en
   `.claude/skills/<nombre>/SKILL.md` del proyecto. Como `.claude/**` es ruta sensible, la escribe el primer trabajo del
   proyecto después de la aprobación, que ya lleva la firma del dueño; una habilidad nueva a mitad de camino pide otra.
2. **Qué lee.** La fila del especialista, el pedido y la propuesta del proyecto, y las respuestas del cliente. No copia
   texto de otros proyectos ni de otro cliente.
3. **Qué lleva** (la plantilla de abajo): cuándo usarla; qué no cubre; ubicar el marco; qué mirar; lista de verificación;
   qué devuelve; y una sección «Lo propio de este proyecto» con lo que dijo el cliente, cada dato con su fuente (la
   respuesta del cliente) o marcado «elemento a confirmar».
4. **Qué no lleva.** Datos personales ni secretos del cliente; cifras inventadas; nombres de modelos de IA ni de
   proveedores; un país o una norma fijos como si fueran para siempre (se marca la fecha de lo que se supone vigente).
5. **Cómo se valida.** No hace falta una comparación con y sin habilidad. Alcanza con: (a) una lectura del dueño o, si
   existe, de un profesional de la materia del cliente, que confirma o corrige «Lo propio de este proyecto» y los
   elementos a confirmar; (b) una corrida del validador del resultado con la habilidad sobre la propuesta del proyecto,
   leída por quien la creó para ver que no marque de más ni se salga del proyecto. Mientras nadie la validó, la
   propuesta sigue marcada **«pendiente de validación de especialista»**.
6. **Cómo se mantiene.** Si el cliente corrige algo, se corrige la sección «Lo propio de este proyecto» y se anota la
   fecha. Una habilidad que ya no sirve se borra del proyecto; no sube a INGOL.

## Review the finished result, not only the design

A specialist is not only asked while something is designed. When the contract of a work item (in an acceptance criterion; the contract has no separate field) or the proposal's «Especialistas» table lists a specialist for the *finished* result, the skill carries the fixed questions it asks of what was built (taken from its checklist, not invented per work item), and it returns its findings in the common format of `hallazgos`. Add that part to the skill under "Qué se devuelve" (see the template). Naming it in the contract is what makes the review happen, so the owner does not have to remember to ask. One pass per work item.

## Eficiencia: crearla barato y que cueste poco usarla

El dueño de INGOL lo pidió así: lo que importa es que el proceso de crear la habilidad de un proyecto y la habilidad
resultante sean **eficientes**. Un archivo larguísimo no se puede leer ni usar con eficiencia, y una habilidad entra
entera al contexto del agente cada vez que se usa.

- **Tope de largo.** El cuerpo de la habilidad no pasa de unas **150 líneas**. Lo que no entra va en archivos aparte que
  el cuerpo nombra y dice cuándo leer. Una propuesta o un informe que lee el dueño, igual: no pasa de unas 1.500
  palabras visibles (se cuenta, no se estima).
- **Un solo pasaje para escribirla y uno para revisarla.** Quien la escribe usa esta guía y las respuestas del
  cliente; no se rehace de cero. Si la revisión encuentra algo, se corrige ese punto.
- **Medirlo.** Al terminar se anotan, en el registro de aprendizaje, las líneas de la habilidad, los minutos y los
  tokens que costó crearla. En las pruebas de INGOL, una habilidad de este tipo se escribió en unos 55 mil tokens y 139
  líneas la primera vez, y en unos 70 mil tokens y 170 líneas al reescribirla con un método de preguntas: el segundo
  intento pasó el tope, y es una señal para recortar.
- **Que se use poco.** La habilidad dice cuándo usarla y cuándo no, para que el agente no la cargue sin necesidad.

## Lo que enseña la herramienta del proveedor para crear habilidades

Si el proveedor de IA que usa el proyecto ofrece una herramienta para crear habilidades, se puede usar como ayuda;
INGOL no depende de ella, porque tiene que servir con cualquier proveedor. El método que suelen traer coincide con
esta guía y suma tres cosas que se toman prestadas aunque no se use la herramienta:

1. **La descripción es lo que hace que la habilidad se use.** El agente decide si consulta una habilidad por su
   descripción. Una descripción tímida hace que no se use cuando serviría: debe decir qué hace **y** en qué situaciones
   usarla, incluso cuando quien pide no nombra la materia. Se prueba con unas pocas frases reales de quien la va a usar,
   algunas que deben activarla y otras parecidas que no.
2. **Se mantiene corta y por niveles.** El cuerpo de la habilidad se mantiene por debajo de unas 500 líneas; lo largo
   va en archivos aparte que el cuerpo nombra y dice cuándo leer. Se explica el porqué de cada instrucción en lugar de
   escribir órdenes secas.
3. **Si el trabajo se repite, se guarda.** Si al usarla el agente rehace cada vez el mismo script o el mismo
   procedimiento, ese script va dentro de la habilidad.

La herramienta también propone comparar la habilidad contra el mismo trabajo sin ella y revisar los resultados con una
persona. Se hace cuando conviene: en INGOL no se exige para cada especialista, porque la prueba que se hizo no mostró
ventaja en materias conocidas. En una materia poco conocida o de mucho riesgo, la comparación vale la pena.

## Plantilla

```
---
name: <nombre-del-especialista>
description: <una línea: qué revisa y cuándo usarla en ESTE proyecto>
---

# <Especialista>

## Cuándo usarla
<una línea: cuándo, dentro de este proyecto>

## Qué NO cubre
<una línea: qué cubren otras habilidades>

## Ubicar el marco
<qué se pregunta, en orden de peso y máximo 10 preguntas, para descubrir país, normas y criterios de la empresa que
cambian lo que este especialista juzga; cada pregunta dice qué cambia según la respuesta; solo lo que afecta al
proyecto; no se repite lo que ya contestó el pedido o la propuesta>

## Qué mirar
<el método del oficio, aplicado a este proyecto>

## Lista de verificación
<puntos accionables>

## Qué se devuelve
<hallazgos: dónde se ve, qué está mal, cómo se corrige; y las preguntas y los «elementos a confirmar» aparte>

## Revisión del resultado terminado
<las preguntas fijas con que revisa lo ya construido, no sólo el diseño; el contrato del trabajo la nombra; hallazgos en el formato de `hallazgos`>

## Lo propio de este proyecto
<lo que dijo el cliente, con su fuente o «elemento a confirmar»; fecha de la última revisión>
```
