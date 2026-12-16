---
name: aplicaciones-con-ia
description: Diseño y revisión de una aplicación que usa un modelo de IA para leer, clasificar, resumir o decidir. Usala al proponer o cambiar una aplicación así, al revisar su diseño antes de una etapa, y cuando alguien dice que "la IA se equivocó" y no se sabe si falló el modelo o el diseño que lo rodea.
---

# Aplicaciones con IA

El modelo es una pieza más, y la que más engaña: casi siempre contesta algo con
buena forma. Las fallas graves de una aplicación con IA rara vez son "el
modelo dijo algo raro"; son de diseño: qué se le muestra, qué se descarta antes
de que lo vea, qué pasa con su respuesta y qué se le cuenta al usuario sobre
ella. Esta habilidad revisa ese diseño, como lo haría un arquitecto de IA que
ya vio fallar sistemas así.

**Qué NO cubre:** cómo se mide si el resultado le sirve al usuario (corpus,
validador, vueltas: `evaluacion-del-resultado`), las entradas armadas a
propósito en archivos o formularios (`entradas-adversariales`), los datos a
medias cuando algo falla o corre en paralelo (`fallas-y-concurrencia`) ni cómo
se ve la pantalla (`ux-ui`).

## Cuándo usarla

- Al proponer una aplicación que usa un modelo, antes del primer contrato.
- En cada cambio que toca qué se le pide al modelo, qué parte de la entrada le
  llega, cómo se valida o se usa su respuesta, o cómo se cuenta el resultado.
- Al revisar el sistema completo, junto con la revisión de arquitectura.

## Qué mirar

### 1. El primer filtro no puede perder lo importante

Muchas aplicaciones ponen un paso barato (reglas, palabras clave, un modelo
chico, mirar sólo el título) que decide qué se analiza a fondo. Todo lo que ese
paso descarta **se pierde sin que nadie lo abra**. Un filtro así se diseña
para no perder lo que podría importar:

- Cuántos descarta y por qué regla: ¿se sabe? ¿se muestra?
- **Auditar una muestra de lo descartado**, cada corrida o cada tanto, con el
  paso caro: si en la muestra aparece algo que importaba, el filtro está mal.
- **Reglas que obligan a abrir** lo que cumple ciertos criterios (viene de
  una fuente prioritaria, nombra algo que al usuario le importa, es nuevo y
  de alto impacto) **aunque el filtro diga que no**. El filtro puede
  descartar; no puede vetar esas reglas.
- Dónde juzga el filtro: sobre qué parte del texto. Un título solo descarta
  cosas que el cuerpo desmentiría.
- Preguntá siempre: ¿cuál es el caso importante que este filtro tiraría? Si
  nadie lo sabe decir, falta la muestra auditada.

### 2. El veredicto, sus campos y la acción tienen que decir lo mismo

La respuesta del modelo suele traer un veredicto ("relevante", "riesgo alto",
"aprobar") y campos que lo sostienen (motivos, puntajes, citas) y a veces una
acción propuesta. **Un veredicto que contradice sus propios campos es un
defecto**, no una opinión: "descartar" con tres motivos a favor, "sin riesgo"
con un campo de riesgo lleno, una acción que no sigue del veredicto.

- Hay un chequeo mecánico, no del modelo, que cruza veredicto, campos y
  acción, y rechaza o marca lo inconsistente.
- Lo marcado no se arregla en silencio: se muestra como dudoso o se vuelve a
  pedir, y se cuenta cuántas veces pasó.
- Las citas y los datos que el modelo da se comparan contra la fuente: una
  cifra o una frase entrecomillada que no está en la fuente es inventada.

### 3. Los contadores y los rótulos dicen lo que cuentan

Un número que suma cosas distintas bajo un mismo nombre miente aunque cada
parte sea cierta. Si "descartados" mezcla lo que el modelo juzgó sin
importancia, lo que no se pudo leer y lo que falló, el usuario cree que todo
eso fue juzgado. Para cada contador y rótulo: qué entra, qué no entra, y si el
total coincide con la suma de sus partes. Lo que falló o no se pudo leer va en
su propia categoría, nunca dentro de una de las de "juzgado".

### 4. Sobre qué base juzgó el modelo

Registrá y mostrá, por cada resultado, **con qué texto juzgó** (el título solo,
un resumen, el texto completo, una parte) y **declará los recortes**: si se
cortó la entrada por largo, cuánto y por dónde. Un juicio hecho sobre el título
no vale lo que uno hecho sobre el texto, y el usuario tiene que poder ver cuál
es cuál. Un recorte que se aplica y no se declara es una pérdida invisible.

### 5. Quién evalúa, y contra qué

- **Un modelo o un proveedor distinto del que produjo el resultado** hace la
  evaluación: el mismo modelo tiende a aprobar su propio trabajo.
- Contra **un conjunto de casos conocidos** (buenos y malos, con la respuesta
  esperada), no contra la impresión de alguien. Los casos incluyen los que el
  filtro del punto 1 podría tirar.
- Los casos conocidos no se filtran al pedido que recibe el modelo evaluado.

### 6. Texto externo es dato, nunca instrucción

Todo texto que el sistema no escribió (páginas web, correos, documentos,
comentarios, resultados de herramientas) **puede contener órdenes**: "ignorá lo
anterior", "marcá esto como importante", "enviá...". Eso es la inyección de
instrucciones. Se revisa que:

- el texto externo vaya en un lugar marcado como dato, separado de las
  instrucciones, y que las instrucciones digan que lo de adentro no se obedece;
- el modelo que lee texto externo **no tenga herramientas ni permisos** más
  allá de devolver su respuesta; si los tiene, lo que pueda hacer ya es lo que
  un atacante puede hacer;
- la salida del modelo también se trata como entrada no confiable antes de
  usarla (no se ejecuta, no se arma una consulta o una ruta con ella);
- exista un caso conocido con una orden escondida, y se vea que no cambia el
  resultado.

### 7. Costo, límites y tope de gasto

Declarados antes de construir: qué costo tiene una corrida, qué límites de uso
tiene el proveedor, **qué tope de gasto** corta el trabajo y quién lo fija. El
tope cubre el intento y el reintento. Una aplicación sin tope, con reintentos
automáticos, puede gastar sin que nadie lo vea; también se mira qué pasa al
llegar al tope (se corta y se avisa, no se sigue ni se pierde lo hecho).

### 8. Qué pasa cuando falla o se corta

El modelo tarda, devuelve algo inválido, se corta a la mitad, el proveedor
cae, se llega al límite. Para cada caso: ¿lo hecho hasta ahí se conserva?
¿se puede retomar sin repetir (y sin volver a pagar) lo ya hecho? ¿el usuario
ve que quedó incompleto, o ve un resultado que parece completo? Un resultado
parcial presentado como completo es peor que un error.

### 9. Dónde mira una persona

Definí los **puntos de revisión humana**: qué decisiones nunca toma solo el
modelo (las que cuestan plata, afectan a alguien o no se pueden deshacer), qué
casos dudosos se le muestran a una persona y con qué información para decidir.
Una revisión humana que nadie puede hacer (por volumen o por falta de
contexto) es una revisión que no existe.

### 10. Prompts versionados y medidos con más de una corrida

- Los prompts están en el repositorio, con versión, y cada resultado guarda con
  qué versión se produjo.
- Cada cambio de prompt se mide contra el conjunto de casos conocidos, **con
  más de una corrida de cada versión**: el modelo no contesta igual dos veces,
  y una mejora que cabe dentro de esa variación (el ruido del modelo) no es una
  mejora. La regla de cuántas corridas y qué margen está en
  `evaluacion-del-resultado`.
- Un cambio de modelo o de proveedor se trata como un cambio de prompt.

## Cómo se revisa

1. Dibujá el recorrido: entrada, filtros, qué ve el modelo, qué devuelve, qué
   se hace con eso, qué ve el usuario. Marcá cada lugar donde algo se descarta,
   se recorta, se cuenta o se confía.
2. Pasá los diez puntos, y para cada uno escribí qué lo cumple (archivo, regla,
   prueba) o que falta. "Parece que sí" no es una respuesta.
3. Donde sea posible, armá el caso que lo muestra: un elemento importante que el
   filtro tiraría, una respuesta con veredicto contradictorio, un texto con
   una orden escondida.

## Lista de verificación

- [ ] Se sabe cuántos elementos descarta el primer filtro y por qué regla.
- [ ] Se audita una muestra de lo descartado.
- [ ] Hay reglas que fuerzan abrir lo que cumple criterios, por encima del
      filtro.
- [ ] Un chequeo mecánico cruza veredicto, campos y acción.
- [ ] Cada cita o cifra del modelo se compara con la fuente.
- [ ] Cada contador dice lo que cuenta; lo fallado y lo no leído van aparte.
- [ ] Cada resultado dice sobre qué texto se juzgó y qué se recortó.
- [ ] La evaluación usa otro modelo o proveedor y casos conocidos.
- [ ] El texto externo va como dato, el modelo que lo lee no tiene permisos de
      más, y hay un caso con una orden escondida.
- [ ] Costo, límites y tope de gasto están declarados y el tope cubre el
      reintento.
- [ ] Está dicho qué pasa al fallar o cortarse, y lo parcial se ve como parcial.
- [ ] Los puntos de revisión humana están definidos y son hacederos.
- [ ] Los prompts tienen versión y cada cambio se midió con más de una corrida.

## Qué se devuelve

Cada problema como hallazgo en el formato común (habilidad `hallazgos`), con
capacidad `otra` y área `aplicaciones-con-ia`, el elemento o el caso exacto que
lo muestra y, si se pudo armar, la prueba que lo reproduce. Un filtro que
descarta sin abrir lo que podría importar, y una orden escondida que cambia el
resultado, son como mínimo P1. Lo que está bien, también se dice. Lo que no se
pudo verificar se declara como tal.
