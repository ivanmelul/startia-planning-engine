# Esqueleto de partida

`pagina.html` es una página completa de la voz de la casa (uso b de la
habilidad `ux-ui`): menú lateral con grupos que sigue la lectura, tres vistas
por dirección (`#resumen`, `#camino`, `#numeros`), cifras con pastilla de
estado, un camino por etapas que se puede recorrer, un gráfico de columnas con
su meta, fuentes que abren en otra pestaña y botón de tema claro u oscuro. Un
solo archivo, sin bibliotecas y sin nada que cargue de afuera. Los datos son
inventados: se reemplazan todos.

No sirve para la voz de un tercero (uso a): esa página es pasiva y sale del
ayudante de páginas del kit (ver `../material-de-terceros.md`).

## Cómo adaptarlo

1. **Copiá** `pagina.html` al proyecto con el nombre que corresponda.
2. **Tokens** (bloque 1 del estilo): cambiá la paleta, las tipografías y, si
   hace falta, la escala. Los nombres de los colores son parte del plan; si
   cambiás el papel de un color, cambiale el nombre. Para descargar una
   tipografía, sólo de un servicio de tipografías y con la pila del sistema
   detrás.
3. **Marca**: reemplazá el SVG de la brújula por el de la casa, incrustado y
   con `currentColor`, para que tome el color del tema.
4. **Vistas**: cada `<section class="vista" id="...">` es una vista, y cada
   grupo del menú apunta a una con `data-vista`. Las secciones de una vista son
   los enlaces de su grupo. Tres o cuatro vistas alcanzan; más, y el menú deja
   de orientar.
5. **El camino**: cada etapa es un `li` en el orden en que se hace, con la
   clase de su estado: `parada--hecho`, `parada--curso` (en marcha),
   `parada--siguiente`, `parada--decision` (decisión del dueño) o
   `parada--despues` (más adelante), y `--orden` para la animación. La etapa en
   marcha lleva el marcador `<span class="aqui">Estamos acá</span>`. El detalle
   va en su `div class="detalle"` con `data-titulo` y `data-estado`. Sin
   fechas, meses ni trimestres: el camino no tiene escala de tiempo, salvo que
   el dueño o una fuente fechada pidan una fecha. Lo pospuesto es una etapa
   más, con su estado, no una nota suelta al lado de la leyenda. Si cambia la
   cantidad de etapas, cambiá `--n` en `.paradas`.
6. **Columnas**: `--max` es el tope del eje y cada columna lleva su `--v`; los
   rótulos del eje y el texto de `aria-label` se actualizan con los datos.
7. **Enlaces externos**: siempre `target="_blank"` y `rel="noopener noreferrer"`;
   la flecha ↗ la pone el estilo.
8. **Primera pantalla**: dice qué es la página y para qué le sirve al lector
   (el bloque `clave`, «Para qué sirve»). Si el documento pide algo (una
   aprobación, una respuesta), ese bloque dice «Se pide» y qué; si informa, no
   se inventa un pedido.
9. **Mirá el resultado**: capturas a 1440, 1024 y 390 px, en claro y en
   oscuro, y el listón del `SKILL.md` punto por punto.

## Qué no tocar sin motivo

- Que todo se vea sin JavaScript: el guion sólo agrega la clase `js`, que
  activa las vistas, el seguimiento del menú y la elección de etapa.
- La única animación y su apagado con `prefers-reduced-motion`.
- El estado dicho con forma y palabra, no sólo con color.
