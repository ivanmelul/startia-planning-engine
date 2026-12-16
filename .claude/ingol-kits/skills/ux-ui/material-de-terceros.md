# Páginas con material de un tercero o de un cliente

La voz a) de la habilidad `ux-ui`: propuestas, informes de revisión y
resúmenes armados con lo que mandó otro. Este contrato ya está probado y no
cambia; lo que se suma es el listón visual del `SKILL.md`.

## Por qué la página es pasiva

El lector tiene que poder abrirla en cualquier lado y confiar en que no hace
nada más que mostrarse: sin JavaScript, sin formularios, sin `iframe`, sin
manejadores `on...`, sin imágenes ni estilos que carguen algo de afuera. Los
enlaces van a `#...` o a `http(s)://`. La página lleva una política de
seguridad de contenido que lo impide también en el navegador. Las respuestas
del lector se dan en la conversación con el agente, no en la página.

Consecuencia de diseño: **tampoco se cargan tipografías**. Se eligen pilas del
sistema con carácter (ver `pautas-de-diseno.md`) y se prueba cómo caen en las
dos plataformas más probables del lector.

## La marca naranja «elemento a confirmar»

- Va **sólo** sobre lo que el agente supuso o no pudo comprobar, nunca como
  decoración ni sobre títulos.
- Fondo naranja **y** un símbolo ▲, con su texto accesible; sin la etiqueta
  escrita en cada marca.
- Una leyenda arriba, una sola vez, después del bloque de inicio (qué se
  propone, qué decide el lector, qué se le pide).
- Un contador y la lista agrupada por capítulo, con el tema de cada marca
  (entendible fuera de su capítulo) y un enlace a la frase.
- Cada afirmación comprobada lleva su fuente; las notas de fuente enlazan a la
  lista de fuentes del final.

Si existe `kits/<lenguaje>/` para el lenguaje del proyecto, su ayudante de
páginas numera las marcas y arma la leyenda y la lista, y su revisor comprueba
todo lo anterior y rechaza el contenido activo. La página sale de ahí; no se
arma la marca a mano.

## Qué del listón cambia en esta voz

| Punto del listón | Cómo se cumple sin JavaScript |
|---|---|
| Navegación | Índice fijo al costado (`position: sticky`) con enlaces a los capítulos; en el teléfono, el índice va arriba y plegado en un `details` |
| Interacción útil | `details` para el detalle técnico y para cada opción; `:target` para resaltar el capítulo al que se saltó |
| Claro y oscuro | Siguen la preferencia del sistema (`prefers-color-scheme`); no hay botón |
| Visual central | Diagrama en HTML y CSS o SVG incrustado, a escala, con rótulos reales; sin interacción |
| Movimiento | Una transición en CSS si aporta; muchas veces, ninguna |
| Enlaces | Los externos con `target="_blank"` y `rel="noopener noreferrer"`, igual que en la otra voz |

El naranja de la marca queda reservado para la marca: el acento de la página
se elige en otra familia de color para que la marca siga diciendo «esto falta
confirmar» y nada más.
