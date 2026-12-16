"""La marca naranja «elemento a confirmar» y la revisión de las páginas que la usan.

Todo lo que el agente supone o no pudo comprobar va en naranja, con un
símbolo (el color solo no alcanza para quien no distingue colores) y sin la
etiqueta escrita en cada marca: escrita tantas veces distrae. Qué significa
esa forma de escribir se explica una sola vez, en una leyenda arriba de la
página, y debajo una lista de los elementos agrupada por capítulo (cada `h2`
de la página es un capítulo), con el tema de cada uno, que enlaza a su frase.
Lo primero que se ve es la primera pantalla, el bloque de inicio (qué se propone,
qué decide el lector, qué se le pide); la leyenda y la lista van después.
Una página que presenta una decisión técnica ofrece 2 o 3 opciones: lo básico
en el cuerpo de cada una, el detalle técnico de verdad plegado y qué pasa si
después se cambia; y una recomendación con su porqué.

Generar (para páginas HTML de un solo archivo; `documento` numera las marcas,
arma la leyenda y la lista agrupada, y las pone arriba, después del `h1` si lo hay y
después del bloque de inicio):

    from ingol_kits import marcas
    cuerpo = ("<h1>Propuesta</h1><h2>Plazos</h2>"
              f"<p>Entregamos en {marcas.marca('el plazo de entrega', tema='fecha de entrega')}.</p>")
    pagina = marcas.documento("Propuesta", cuerpo,
                              inicio="<p>Se propone X. Decida Y. Se le pide Z.</p>")

Contenido enriquecido dentro de las opciones de `decision`: el texto común (`str`) siempre se escapa, así
que una marca o un enlace de fuente no se puede pasar como `str`. Lo que arma esta herramienta (`marca`,
`enlace`, `rico`) es `Html`, un `str` marcado como HTML ya armado y de confianza, y `decision` no lo
escapa. `negocio`, `detalle`, `si_se_cambia` y `porque` aceptan un `str`, un `Html` o una lista de partes
(cada `str` se escapa, cada `Html` entra tal cual):

    nota = marcas.enlace("[1]", "#f1")
    opcion = {"id": "o1", "nombre": "Seguir con la planilla",
              "negocio": marcas.rico("Cuesta ", marcas.marca("unos 300 por mes", tema="costo mensual"), " ", nota),
              "detalle": "...", "si_se_cambia": "..."}

Las marcas de las tarjetas se numeran, cuentan y se listan por capítulo igual que las del cuerpo. No hace
falta, ni conviene, escribir marcadores de posición para reemplazar a mano después: `revisar` falla si
queda uno visible (`@@F1@@`). Un `str` que contiene HTML (por ejemplo `f"...{marca(...)}..."`) no es
`Html`: se escapa y se vería la etiqueta escrita, y `revisar` también lo marca. Construir un `Html` a mano
con texto de otro origen (`Html(texto)`) es declarar que ese texto es de confianza: no se escapa.

El bloque de inicio se pasa con `inicio=` (`documento` lo envuelve en
`<div class="inicio">`) o es un elemento `class="inicio"` con que empieza el cuerpo
(después del `h1`); no las dos a la vez, ni en otro lugar del cuerpo.

Revisar (falla con problemas concretos, uno por línea):

    python -m ingol_kits.marcas revisar pagina.html
    python -m ingol_kits.marcas afirmaciones lista.json

`revisar` falla si la leyenda no está una sola vez arriba de la primera marca,
si una marca no trae el símbolo, su `aria-label` y su `title`, o repite a la
vista la etiqueta escrita, o no trae su tema (`data-tema`); si el contador no
coincide con la cantidad de marcas; si la lista no está agrupada por capítulo,
si un elemento de la lista no enlaza a una marca existente, no está en el
capítulo de su marca o no dice su tema, o si una marca no aparece en la lista;
si la leyenda o la lista están antes de un elemento `class="inicio"` (las marcas dentro del
bloque de inicio no cuentan para «arriba de la primera marca»);
si una decisión tiene 1 opción o más de 3, si una opción no tiene su detalle
plegado, o ese detalle es corto o repite el texto de negocio de la opción (el
largo y la comparación se hacen sobre el texto visible, sin etiquetas ni texto
oculto); si falta la recomendación con su porqué o la nota de qué pasa si
después se cambia; si una opción muestra escrita una etiqueta de marca o de enlace
(un `str` con HTML donde iba un `Html`); y si queda a la vista, o en un atributo, un
marcador sin reemplazar del estilo `@@...@@`.

La página es pasiva: sin JavaScript y sin nada que cargue o mande algo a otro lado. `revisar` falla con un
`script`, `iframe`, `object`, `embed`, `form`, `link`, `base`, un `foreignObject` de svg, cualquier atributo
`on...`, un `href`/`action` que no sea `#...` o `http(s)://`, un `src` que no sea una imagen `data:image/...`,
una `meta http-equiv` que no sea la política de seguridad de contenido que pone `documento` (`CSP`) y un estilo
con `@import`, `url()` externo o un escape de CSS. `documento` hace la misma comprobación sobre el cuerpo, el inicio
y `css_extra` antes de devolver la página (`ValueError`). Una página de más de 500 KB, anidada a más de 200
niveles o con un `<` o un comentario sin cerrar no se lee: `revisar` dice por qué y `documento` falla.

`afirmaciones` recibe la lista que devuelve el validador, una afirmación por
objeto con `item`, `clase` y `motivo`, y sale con error si alguna no tiene
fuente ni marca. Las clases que reconoce: `sin_fuente_ni_marca` y
`sin_fuente` (cuentan) y `con_fuente`, `con_marca` y `con_fuente_o_marca`
(no cuentan); una clase que no conoce es un error, no un cero.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import unicodedata
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

ETIQUETA = "elemento a confirmar"
SIMBOLO = "▲"
INICIO = "Al comienzo de la página"
DETALLE_MINIMO = 200
LIMITE_TEXTO = 500_000
LIMITE_PROFUNDIDAD = 200
CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src data:"
META_CSP = f'<meta http-equiv="Content-Security-Policy" content="{CSP}">'
_MARCADOR = re.compile(r"@@[^@\s][^@\n]{0,59}@@")
_ETIQUETA_ESCRITA = re.compile(r"<\s{0,20}(?:mark|a|span)\b[^>]{0,2000}>|data-marca\s{0,20}=")

CSS = """
:root{color-scheme:light dark;--fondo:#fafaf7;--texto:#1d2330;--tenue:#5b6372;--panel:#fff;--linea:#d9dde5;
--acento:#1f5fbf;--barra:#c9d6ee;--cf:#b45300;--cf-fondo:#ffe3c2;--cf-borde:#f0b878}
@media (prefers-color-scheme:dark){:root:not([data-tema="claro"]){--fondo:#12151c;--texto:#e8eaf0;--tenue:#a0a8b8;
--panel:#1b2030;--linea:#2e3548;--acento:#7fb0ff;--barra:#2c3a58;--cf:#ffa94d;--cf-fondo:#4a2d0c;--cf-borde:#7a4a14}}
*{box-sizing:border-box}
body{margin:0;background:var(--fondo);color:var(--texto);font:16px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:46rem;margin:0 auto;padding:16px}
h1{font-size:1.5rem;margin:.4em 0}h2{font-size:1.15rem;margin:1.2em 0 .4em}h3{font-size:1rem;margin:.2em 0}
.tenue{color:var(--tenue)}
.confirmar,.confirmar-muestra{background:var(--cf-fondo);color:var(--texto);border-bottom:2px solid var(--cf);
border-radius:4px;padding:1px 5px}
.confirmar-simbolo{color:var(--cf);margin-right:4px}
.confirmar-resumen{background:var(--cf-fondo);border:1px solid var(--cf-borde);border-radius:10px;padding:4px 14px 10px}
.confirmar-resumen h2{color:var(--cf);margin-top:.6em}
.confirmar-resumen h3{margin-top:.8em}
.confirmar-resumen ul{margin:.2em 0;padding-left:1.2rem}
.confirmar-leyenda{margin:.4em 0}
.inicio{background:var(--panel);border:1px solid var(--linea);border-radius:10px;padding:4px 14px;margin:.6em 0}
.opciones{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(14rem,1fr))}
.opcion{background:var(--panel);border:1px solid var(--linea);border-radius:10px;padding:10px 14px}
.recomendacion{border-left:4px solid var(--acento);padding:6px 12px;background:var(--panel);border-radius:0 8px 8px 0}
details{margin-top:6px}summary{cursor:pointer;color:var(--acento)}
svg{width:100%;height:auto;max-width:100%}
.linea{font-size:1.1rem;font-weight:600}
"""


LEYENDA = (f'<p class="confirmar-leyenda"><strong>Cómo leer esta página:</strong> lo que aparece sobre fondo naranja, '
           f'con el símbolo {SIMBOLO}, es un {ETIQUETA}: algo que se supone o que no se pudo comprobar todavía '
           f'(<span class="confirmar-muestra">{SIMBOLO} así se ve</span>). '
           'Abajo están todos, agrupados por capítulo; cada tema lleva a su frase.</p>')


class Html(str):
    """Un texto que ya es HTML armado y de confianza: `decision` no lo escapa. Todo `str` común sí se escapa.

    Lo devuelven `marca`, `enlace` y `rico`. `Html(texto)` a mano declara que `texto` es de confianza; si viene
    de otro origen, no lo envuelvas. Operar con un `Html` (`+`, f-string, `replace`) devuelve un `str` común:
    para mezclar texto y fragmentos usá `rico`.
    """

    __slots__ = ()


def _parte(parte: Any) -> str:
    if isinstance(parte, Html):
        return str.__str__(parte)
    if isinstance(parte, str):
        return html.escape(parte)
    if isinstance(parte, (list, tuple)):
        return "".join(_parte(p) for p in parte)
    raise TypeError(f"una parte de un texto enriquecido es un str, un Html o una lista de partes, no {type(parte).__name__}")


def rico(*partes: Any) -> Html:
    """Junta partes en un `Html`: cada `str` se escapa, cada `Html` (una marca, un enlace) entra tal cual."""
    return Html("".join(_parte(p) for p in partes))


def enlace(texto: str, href: str) -> Html:
    """Un enlace, por ejemplo una nota de fuente `[1]` que lleva a `#f1`. `href` empieza con `#`, `http://` o `https://`."""
    if not re.fullmatch(r"(?:#|https?://)[\x21-\x7e]*", href):
        raise ValueError(f"el enlace tiene que empezar con #, http:// o https://, y tener sólo caracteres ASCII visibles "
                         f"(sin espacios ni letras con tilde; codificá el resto con %): {href!r}")
    return Html(f'<a href="{html.escape(href, quote=True)}" rel="noopener noreferrer">{html.escape(texto)}</a>')


def marca(texto: str, n: int | None = None, tema: str | None = None) -> Html:
    """Una marca naranja: el símbolo y el texto a confirmar, sin la etiqueta escrita (la explica la leyenda).

    `tema` es lo que dice la lista de arriba: pocas palabras, entendibles sin leer el capítulo (obligatorio
    para que la página pase `revisar`). `n` es su número; `documento` lo reasigna según el orden en la página.
    Devuelve un `Html`: entra tal cual en los textos de las opciones de `decision` (solo o dentro de `rico`).
    """
    ident = f' id="m{n}"' if n is not None else ""
    de_tema = f' data-tema="{html.escape(tema, quote=True)}"' if tema is not None else ""
    return Html(f'<mark class="confirmar"{ident} data-marca="confirmar"{de_tema} title="{ETIQUETA}">'
                f'<span class="confirmar-simbolo" role="img" aria-label="{ETIQUETA}">{SIMBOLO}</span>'
                f'<span class="confirmar-texto">{html.escape(texto)}</span></mark>')


def _resumen(items: list[tuple[str, str]]) -> str:
    """El bloque de arriba: la leyenda, cuántas marcas hay y cuáles, por capítulo (cada tema enlaza a la suya).

    `items` son (capítulo, tema) en el orden de la página; la i-ésima enlaza a `#m{i}`.
    """
    n = len(items)
    if not n:
        return ('<section class="confirmar-resumen" data-cantidad="0">'
                '<h2>Elementos a confirmar: 0</h2><p>Ninguno por ahora.</p></section>')
    grupos: list[tuple[str, list[tuple[int, str]]]] = []
    for i, (capitulo, tema) in enumerate(items, 1):
        if not grupos or grupos[-1][0] != capitulo:
            grupos.append((capitulo, []))
        grupos[-1][1].append((i, tema))
    e = html.escape
    cuerpo = "".join(
        f'<div class="confirmar-capitulo"><h3>{e(capitulo)}</h3><ul>'
        + "".join(f'<li><a href="#m{i}">{e(tema)}</a></li>' for i, tema in lista) + "</ul></div>"
        for capitulo, lista in grupos)
    return (f'<section class="confirmar-resumen" data-cantidad="{n}">'
            f'<h2>Elementos a confirmar: {n}</h2>{LEYENDA}{cuerpo}</section>')


def decision(titulo: str, opciones: list[dict[str, Any]], recomendada: str, porque: Any,
             id_decision: str = "decision") -> str:
    """Una decisión técnica con sus opciones.

    Cada opción: `id`, `nombre`, `negocio` (lo básico, en palabras de negocio: va en el cuerpo), `detalle`
    (técnico de verdad, queda plegado: arquitectura, tecnologías, componentes, formatos, riesgos de operación;
    de `DETALLE_MINIMO` caracteres o más de texto visible y distinto de `negocio`) y `si_se_cambia` (qué pasa
    si después hay que cambiarla). `recomendada` es el `id` de una de ellas.

    `negocio`, `detalle`, `si_se_cambia` y `porque` son un `str` (se escapa), un `Html` (entra tal cual: una
    `marca(...)`, un `enlace(...)`, un `rico(...)`) o una lista de partes de esos tipos. Otro tipo es un
    `TypeError`. `titulo`, `nombre` e `id` son siempre texto común.
    """
    e = html.escape
    tarjetas = "".join(
        f'<article class="opcion" id="{e(o["id"])}"><h3>{e(o["nombre"])}</h3><p class="negocio">{_parte(o["negocio"])}</p>'
        f'<p><strong>Si después hay que cambiarla:</strong> <span class="si-se-cambia">{_parte(o["si_se_cambia"])}</span></p>'
        f'<details><summary>Ver el detalle técnico</summary><p>{_parte(o["detalle"])}</p></details></article>'
        for o in opciones)
    nombre = next((o["nombre"] for o in opciones if o["id"] == recomendada), None)
    if nombre is None:
        raise ValueError(f"la opción recomendada {recomendada!r} no es ninguna de las opciones "
                         f"({', '.join(repr(o['id']) for o in opciones)})")
    return (f'<section class="decision" data-decision="{e(id_decision)}"><h2>{e(titulo)}</h2>'
            f'<div class="opciones">{tarjetas}</div>'
            f'<p class="recomendacion" data-opcion="{e(recomendada)}"><strong>Recomendamos: {e(nombre)}.</strong> '
            f'<span class="porque">{_parte(porque)}</span></p></section>')


_ABRE_MARCA = re.compile(r'<mark class="confirmar"(?: id="[^"]*")? data-marca="confirmar"')
_H1_INICIAL = re.compile(r"\A\s*<h1[ >].*?</h1>", re.S)
_ABRE_INICIO = re.compile(r"""\s*<(?P<tag>[a-zA-Z][a-zA-Z0-9]*)\b[^>]*?\bclass\s*=\s*(?P<q>["'])(?P<c>[^"']*)(?P=q)[^>]*>""")


def _fin_del_inicio(cuerpo: str, desde: int) -> int | None:
    """Dónde termina el elemento `class="inicio"` que abre en `desde` (tras espacios), o None si el cuerpo no empieza así."""
    abre = _ABRE_INICIO.match(cuerpo, desde)
    if not abre or "inicio" not in abre["c"].split():
        return None
    tag, hondo = abre["tag"], 1
    for t in re.finditer(rf"<(/?){tag}\b[^>]*?(/?)>", cuerpo[abre.end():], re.I):
        if t[2]:
            continue
        hondo += -1 if t[1] else 1
        if not hondo:
            return abre.end() + t.end()
    raise ValueError(f"el bloque de inicio abre con <{tag}> y no se cierra")


def _corte(cuerpo: str) -> tuple[int, bool]:
    """Dónde va el resumen: después del `h1` inicial si lo hay y después del bloque de inicio si el cuerpo empieza con uno."""
    h1 = _H1_INICIAL.match(cuerpo)
    corte = h1.end() if h1 else 0
    fin = _fin_del_inicio(cuerpo, corte)
    return (corte if fin is None else fin), fin is not None


def documento(titulo: str, cuerpo: str, css_extra: str = "", inicio: str = "") -> str:
    """Una página de un solo archivo: sin JavaScript, clara u oscura según el aparato, apta para el teléfono.

    Numera las marcas del cuerpo (`m1`, `m2`...) y arma la leyenda y la lista agrupada por capítulo (cada `h2`
    es un capítulo; las marcas anteriores al primero van en «Al comienzo de la página»). Lo primero que se ve
    es la primera pantalla (qué se propone, qué decide el lector, qué se le pide), y recién después la leyenda
    y la lista: van después del `h1` si el cuerpo empieza con uno y después del bloque de inicio, que es
    `inicio` (HTML que `documento` envuelve en `<div class="inicio">`) o, si no se pasa, el elemento con
    `class="inicio"` con que empieza el cuerpo (después del `h1`). Un elemento `class="inicio"` en otro
    lugar del cuerpo, o `inicio` junto a uno en el cuerpo, es un error. Una marca sin tema también: no hay
    con qué listarla.

    La página no tiene JavaScript ni nada activo: `documento` falla (`ValueError`) si el cuerpo, el inicio o
    `css_extra` traen un script, un iframe, un formulario, un manejador de eventos (`onclick`...), un enlace que
    no sea `#...` o `http(s)://`, una imagen que no esté incrustada o un estilo que cargue algo de afuera. Además
    lleva una política de seguridad de contenido (`CSP`) que el navegador hace cumplir aunque algo se haya colado.
    """
    _exigir_css(css_extra)
    for parte, donde in ((cuerpo, "el cuerpo"), (inicio, "el inicio")):
        if parte:
            _exigir_pasivo(parte, donde)
    if inicio:
        if con_clase(arbol(cuerpo), "inicio"):
            raise ValueError("el cuerpo ya trae un elemento class=\"inicio\": pasá el bloque de inicio de una sola manera")
        corte = _corte(cuerpo)[0]
        cuerpo = f'{cuerpo[:corte]}<div class="inicio">{inicio}</div>{cuerpo[corte:]}'
    corte, hay_inicio = _corte(cuerpo)
    if len(con_clase(arbol(cuerpo), "inicio")) != hay_inicio:
        raise ValueError("el bloque class=\"inicio\" tiene que ser lo primero del cuerpo (después del h1) y ser uno solo")
    en_orden = _marcas_con_capitulo(arbol(cuerpo))
    for i, (m, _) in enumerate(en_orden, 1):
        if not (m.attrs.get("data-tema") or "").strip():
            raise ValueError(f"la marca {i} no tiene tema: marca(texto, tema=...)")
    hechas = len(_ABRE_MARCA.findall(cuerpo))
    if hechas > len(en_orden):
        raise ValueError(f"el cuerpo tiene {hechas} marcas hechas con marca() y sólo {len(en_orden)} a la vista: "
                         "alguna está dentro de un comentario o de un estilo, donde no se ve ni se cuenta")
    if hechas < len(en_orden):
        raise ValueError(f"el cuerpo tiene {len(en_orden)} marcas y sólo {hechas} hechas con marca(): usá marca()")
    contador = iter(range(1, hechas + 1))
    cuerpo = _ABRE_MARCA.sub(lambda _: f'<mark class="confirmar" id="m{next(contador)}" data-marca="confirmar"', cuerpo)
    resumen = _resumen([(capitulo, m.attrs["data-tema"].strip()) for m, capitulo in en_orden])
    corte = _corte(cuerpo)[0]  # el cuerpo cambió de largo al numerar las marcas
    return ('<!doctype html>\n<html lang="es"><head><meta charset="utf-8">'
            f'{META_CSP}'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>{html.escape(titulo)}</title><style>{CSS}{css_extra}</style></head>'
            f'<body><main>{cuerpo[:corte]}{resumen}{cuerpo[corte:]}</main></body></html>\n')


# --- Lectura de una página -------------------------------------------------

_VACIOS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class Nodo:
    def __init__(self, tag: str, attrs: dict[str, str | None], orden: int) -> None:
        self.tag, self.attrs, self.orden = tag, attrs, orden
        self.partes: list[str | Nodo] = []

    def clases(self) -> set[str]:
        return set((self.attrs.get("class") or "").split())

    def texto(self) -> str:
        return _plegar(self, lambda hijo: ("", " "))

    def descendientes(self):
        pila = [iter(self.partes)]
        while pila:
            for p in pila[-1]:
                if isinstance(p, Nodo):
                    yield p
                    pila.append(iter(p.partes))
                    break
            else:
                pila.pop()


def _plegar(raiz: Nodo, envolver) -> str:
    """El texto de un nodo, plegado de adentro hacia afuera y sin recursión (una página honda no revienta la pila).

    `envolver(hijo)` dice qué se pega antes y después del texto del hijo, o None para saltearlo.
    """
    pila = [(iter(raiz.partes), [], None)]
    while True:
        partes, acumulado, marco = pila[-1]
        for p in partes:
            if isinstance(p, str):
                acumulado.append(p)
                continue
            alrededor = envolver(p)
            if alrededor is not None:
                pila.append((iter(p.partes), [], alrededor))
                break
        else:
            pila.pop()
            valor = " ".join("".join(acumulado).split())
            if marco is None:
                return valor
            pila[-1][1].append(marco[0] + valor + marco[1])


class _Arbol(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.raiz = Nodo("#raiz", {}, 0)
        self.pila = [self.raiz]
        self.abiertas: dict[str, int] = {}
        self.cuenta = 0

    def _abrir(self, tag, attrs):
        self.cuenta += 1
        nodo = Nodo(tag, dict(attrs), self.cuenta)
        self.pila[-1].partes.append(nodo)
        return nodo

    def handle_starttag(self, tag, attrs):
        nodo = self._abrir(tag, attrs)
        if tag not in _VACIOS:
            if len(self.pila) > LIMITE_PROFUNDIDAD:
                raise ValueError(f"la página está anidada a más de {LIMITE_PROFUNDIDAD} niveles: no se revisa")
            self.pila.append(nodo)
            self.abiertas[tag] = self.abiertas.get(tag, 0) + 1

    def handle_startendtag(self, tag, attrs):
        self._abrir(tag, attrs)

    def handle_endtag(self, tag):
        if not self.abiertas.get(tag):  # un cierre que no cierra nada no recorre la pila
            return
        while True:
            nodo = self.pila.pop()
            self.abiertas[nodo.tag] -= 1
            if nodo.tag == tag:
                return

    def handle_data(self, data):
        self.pila[-1].partes.append(data)


def _acotar(texto: str) -> None:
    """Rechaza, antes de leerla, una página que la lectura no aguanta: demasiado grande, con un comentario o un «<» sin cerrar."""
    if len(texto) > LIMITE_TEXTO:
        raise ValueError(f"la página pesa más de {LIMITE_TEXTO // 1000} KB: no se revisa")
    sin, desde = [], 0
    while True:
        abre = texto.find("<!--", desde)
        if abre < 0:
            sin.append(texto[desde:])
            break
        cierra = texto.find("-->", abre + 4)
        if cierra < 0:
            raise ValueError("hay un comentario «<!--» sin cerrar (falta el «-->»)")
        sin.append(texto[desde:abre])
        desde = cierra + 3
    resto = "".join(sin)
    for m in re.finditer(r"<[^<>]*", resto):
        if resto[m.end():m.end() + 1] != ">":
            raise ValueError("hay un «<» sin cerrar (falta el «>»): un texto con «<» se escribe &lt;")


def arbol(texto_html: str) -> Nodo:
    """Lee una página en un árbol de nodos (etiqueta, atributos, hijos y texto, en orden).

    Una página de más de `LIMITE_TEXTO` caracteres, anidada a más de `LIMITE_PROFUNDIDAD` niveles, con un
    comentario o un «<» sin cerrar es un `ValueError`: leerla costaría un tiempo que no se justifica.
    """
    _acotar(texto_html)
    a = _Arbol()
    a.feed(texto_html)
    a.close()
    return a.raiz


def con_clase(raiz: Nodo, clase: str) -> list[Nodo]:
    return [n for n in raiz.descendientes() if clase in n.clases()]


_EN_LINEA = {"a", "abbr", "b", "bdi", "bdo", "cite", "code", "data", "del", "dfn", "em", "i", "ins", "kbd", "mark", "q",
             "s", "samp", "small", "span", "strong", "sub", "sup", "time", "u", "var", "wbr"}
_OCULTO = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden", re.I)


def _oculto(n: Nodo) -> bool:
    return n.tag in {"script", "style", "template"} or "hidden" in n.attrs or bool(_OCULTO.search(n.attrs.get("style") or ""))


def _visible(nodo: Nodo, saltear: frozenset[str] = frozenset()) -> str:
    """El texto que se ve de un nodo: sin etiquetas ni texto oculto, y con las etiquetas en línea (negrita, enlace,
    marca) pegadas al texto de al lado, para que el largo no dependa de cuántas etiquetas se pusieron."""
    def envolver(p: Nodo):
        if p.tag in saltear or _oculto(p):
            return None
        return ("", "") if p.tag in _EN_LINEA else (" ", " ")
    return _plegar(nodo, envolver)


# --- Contenido activo ----------------------------------------------------------

_ACTIVAS = frozenset({"script", "iframe", "object", "embed", "form", "link", "base", "frame", "frameset", "applet",
                      "foreignobject", "animate", "set"})
_COMO_HREF = frozenset({"href", "action", "formaction", "xlink:href"})
_COMO_SRC = frozenset({"src", "poster", "background"})
_DESTINO_DE_ENLACE = re.compile(r"#|https?://", re.I)
_IMAGEN_INCRUSTADA = re.compile(r"data:image/", re.I)


def _sin_comentarios_css(css: str) -> str:
    partes, desde = [], 0
    while True:
        abre = css.find("/*", desde)
        if abre < 0:
            partes.append(css[desde:])
            return "".join(partes)
        partes.append(css[desde:abre])
        cierra = css.find("*/", abre + 2)
        if cierra < 0:
            return "".join(partes)
        desde = cierra + 2


def _css_inseguro(css: str) -> str | None:
    """Por qué un trozo de CSS carga o ejecuta algo de afuera (None si no): un @import, un url() que no sea una imagen
    incrustada o un destino interno, `expression()`, o un escape que podría esconder cualquiera de ellos."""
    sin = _sin_comentarios_css(css).lower()
    if "\\" in sin:
        return "lleva un escape de CSS (barra invertida), que podría esconder un @import o un url()"
    if "@import" in sin:
        return "lleva un @import"
    if re.search(r"expression\s{0,20}\(|-moz-binding", sin):
        return "lleva una expresión ejecutable"
    for m in re.finditer(r"url\s{0,20}\(", sin):
        destino = sin[m.end():m.end() + 300].split(")", 1)[0].strip().strip("'\"").strip()
        if not (destino.startswith("data:image/") or destino.startswith("#")):
            return "lleva un url() que no es una imagen incrustada ni un destino de la misma página"
    return None


def _exigir_css(css: str) -> None:
    if "<" in css:
        raise ValueError("css_extra no puede llevar «<»: cerraría el estilo de la página")
    motivo = _css_inseguro(css)
    if motivo:
        raise ValueError(f"css_extra {motivo}")


def _corto(valor: Any) -> str:
    return re.sub(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]", "?", str(valor))[:60]


def contenido_activo(raiz: Nodo) -> list[str]:
    """Lo que hace que la página no sea un archivo pasivo (sin JavaScript, sin cargar nada de afuera, sin mandar datos)."""
    cuenta: dict[str, int] = {}

    def anotar(mensaje: str) -> None:
        cuenta[mensaje] = cuenta.get(mensaje, 0) + 1

    for n in raiz.descendientes():
        if n.tag in _ACTIVAS:
            anotar(f"contenido activo: la etiqueta «{n.tag}» no se admite en la página")
        elif n.tag == "meta" and "http-equiv" in n.attrs:
            propia = ((n.attrs["http-equiv"] or "").lower() == "content-security-policy"
                      and (n.attrs.get("content") or "") == CSP)
            if not propia:
                anotar("contenido activo: una meta http-equiv que no es la política de seguridad de la herramienta")
        elif n.tag == "style":
            motivo = _css_inseguro("".join(p for p in n.partes if isinstance(p, str)))
            if motivo:
                anotar(f"contenido activo: un estilo que {motivo}")
        for nombre, valor in n.attrs.items():
            valor = valor or ""
            if nombre.startswith("on"):
                anotar(f"contenido activo: el atributo «{nombre}» (un manejador de eventos)")
            elif nombre == "style":
                motivo = _css_inseguro(valor)
                if motivo:
                    anotar(f"contenido activo: un atributo style que {motivo}")
            elif nombre == "srcset" or nombre == "ping":
                anotar(f"contenido activo: el atributo «{nombre}» no se admite")
            elif nombre in _COMO_HREF:
                if n.tag in ("image", "feimage"):  # una imagen de svg se carga sola: sólo si va incrustada
                    bien, que = _IMAGEN_INCRUSTADA.match(valor), "una imagen incrustada (data:image/)"
                elif n.tag == "use":
                    bien, que = valor.startswith("#"), "un destino de la misma página (#...)"
                else:
                    bien, que = _DESTINO_DE_ENLACE.match(valor), "#... ni http(s)://"
                if not bien:
                    anotar(f"contenido activo: «{nombre}» apunta a «{_corto(valor)}» y no a {que}")
            elif nombre in _COMO_SRC and not _IMAGEN_INCRUSTADA.match(valor):
                anotar(f"contenido activo: «{nombre}» apunta a «{_corto(valor)}» y no es una imagen incrustada (data:image/)")
    problemas = [m if c == 1 else f"{m} ({c} veces)" for m, c in cuenta.items()]
    if len(problemas) > 50:
        problemas = problemas[:50] + [f"contenido activo: y {len(problemas) - 50} problemas más de ese tipo"]
    return problemas


def _exigir_pasivo(texto: str, donde: str) -> None:
    try:
        problemas = contenido_activo(arbol(texto))
    except ValueError as e:
        raise ValueError(f"{donde}: {e}") from e
    if problemas:
        raise ValueError(f"{donde} no es una página pasiva: " + "; ".join(problemas))


def _plano(texto: str) -> str:
    sin_marcas = unicodedata.normalize("NFKD", texto)
    return " ".join("".join(c for c in sin_marcas if not unicodedata.combining(c)).casefold().split())


# --- La revisión -----------------------------------------------------------

def revisar(texto_html: str) -> list[str]:
    """Los problemas de la página (lista vacía si está bien)."""
    try:
        raiz = arbol(texto_html)
    except ValueError as e:  # demasiado grande, honda o con algo sin cerrar: no se lee, y se dice por qué
        return [f"la página no se puede revisar: {e}"]
    problemas: list[str] = contenido_activo(raiz)
    problemas += _revisar_marcas(raiz)
    problemas += _revisar_decisiones(raiz)
    problemas += _revisar_marcadores(raiz)
    return problemas


def _revisar_marcadores(raiz: Nodo) -> list[str]:
    """Un marcador de posición (`@@F1@@`) que nadie reemplazó, a la vista o en un atributo, es un defecto de la página."""
    vistos = dict.fromkeys(_MARCADOR.findall(_visible(raiz)))
    en_atributos = dict.fromkeys(m for n in raiz.descendientes() for v in n.attrs.values() for m in _MARCADOR.findall(v or ""))
    return ([f"texto de marcador sin reemplazar a la vista: «{m}»" for m in vistos]
            + [f"texto de marcador sin reemplazar en un atributo: «{m}»" for m in en_atributos if m not in vistos])


def _marcas_con_capitulo(raiz: Nodo) -> list[tuple[Nodo, str]]:
    """Las marcas de la página en orden, cada una con su capítulo: el último `h2` anterior (fuera del contador)."""
    del_contador = {id(n) for r in con_clase(raiz, "confirmar-resumen") for n in r.descendientes()}
    capitulo, salida = INICIO, []
    for n in raiz.descendientes():
        if n.tag == "h2" and id(n) not in del_contador:
            capitulo = n.texto()
        elif n.attrs.get("data-marca") == "confirmar":
            salida.append((n, capitulo))
    return salida


def _revisar_marcas(raiz: Nodo) -> list[str]:
    problemas = []
    en_orden = _marcas_con_capitulo(raiz)
    marcas = [m for m, _ in en_orden]
    en_inicio = {id(n) for i in con_clase(raiz, "inicio") for n in i.descendientes()}
    debajo = [m for m in marcas if id(m) not in en_inicio]  # las del bloque de inicio van antes que la leyenda
    contadores = con_clase(raiz, "confirmar-resumen")
    if not contadores:
        problemas.append("falta el contador de elementos a confirmar arriba de la página")
    elif len(contadores) > 1:
        problemas.append(f"hay {len(contadores)} contadores de elementos a confirmar, tiene que haber uno")
    else:
        c = contadores[0]
        try:
            dicho = int(c.attrs.get("data-cantidad") or "")
        except ValueError:
            problemas.append("el contador no trae su cantidad (data-cantidad)")
        else:
            if dicho != len(marcas):
                problemas.append(f"el contador dice {dicho} elementos a confirmar y la página tiene {len(marcas)} marcas")
            visible = re.search(r"elementos a confirmar:\s*(\d+)", _plano(c.texto()))
            if not visible:
                problemas.append("el contador no dice a la vista «Elementos a confirmar: N»")
            elif int(visible[1]) != dicho:
                problemas.append(f"el contador dice {visible[1]} a la vista y {dicho} en su cantidad")
            listados = sum(1 for n in c.descendientes() if n.tag == "li")
            if listados != dicho:
                problemas.append(f"el contador lista {listados} elementos y dice {dicho}")
        if debajo and min(m.orden for m in debajo) < c.orden:
            problemas.append("el contador tiene que estar arriba de la primera marca")
        problemas += _revisar_lista(c, en_orden)
    problemas += _revisar_leyenda(raiz, marcas, debajo)
    problemas += _revisar_inicio(raiz)
    for i, m in enumerate(marcas, 1):
        simbolos = [n for n in m.descendientes() if "confirmar-simbolo" in n.clases()]
        if not any(n.texto() for n in simbolos):
            problemas.append(f"la marca {i} no trae el símbolo")
        elif not any(ETIQUETA in _plano(n.attrs.get("aria-label") or "") for n in simbolos):
            problemas.append(f"la marca {i} no trae el aria-label «{ETIQUETA}» en su símbolo")
        if ETIQUETA not in _plano(m.attrs.get("title") or ""):
            problemas.append(f"la marca {i} no trae su title «{ETIQUETA}»")
        if ETIQUETA in _plano(m.texto()):
            problemas.append(f"la marca {i} repite a la vista la etiqueta «{ETIQUETA}»: se explica una sola vez, en la leyenda")
        if not (m.attrs.get("data-tema") or "").strip():
            problemas.append(f"la marca {i} no trae su tema (data-tema)")
    return problemas


def _revisar_inicio(raiz: Nodo) -> list[str]:
    """Lo primero que se ve es el bloque de inicio: ni la leyenda ni la lista pueden estar antes."""
    arriba = [("la leyenda", n) for n in con_clase(raiz, "confirmar-leyenda")]
    arriba += [("la lista de elementos a confirmar", n) for n in con_clase(raiz, "confirmar-resumen")]
    problemas = []
    for i, bloque in enumerate(con_clase(raiz, "inicio"), 1):
        for que, n in arriba:
            if n.orden < bloque.orden:
                problemas.append(f"{que} está antes del bloque de inicio ({i}): lo primero que se ve es qué se propone y qué se le pide")
    return problemas


def _revisar_leyenda(raiz: Nodo, marcas: list[Nodo], debajo: list[Nodo]) -> list[str]:
    leyendas = con_clase(raiz, "confirmar-leyenda")
    if len(leyendas) > 1:
        return [f"la leyenda de qué significa la marca está {len(leyendas)} veces, tiene que estar una sola"]
    if not leyendas:
        return ["falta la leyenda arriba de la página que explica qué significa la marca"] if marcas else []
    problemas = []
    dicho = _plano(leyendas[0].texto())
    if SIMBOLO not in dicho or ETIQUETA not in dicho:
        problemas.append(f"la leyenda no explica el símbolo {SIMBOLO} y qué es un «{ETIQUETA}»")
    if debajo and min(m.orden for m in debajo) < leyendas[0].orden:
        problemas.append("la leyenda tiene que estar arriba de la primera marca")
    return problemas


def _revisar_lista(contador: Nodo, en_orden: list[tuple[Nodo, str]]) -> list[str]:
    """La lista del contador: agrupada por capítulo, un enlace por marca, con el tema de cada una."""
    problemas = []
    grupos = con_clase(contador, "confirmar-capitulo")
    items = [(g, li) for g in grupos for li in g.descendientes() if li.tag == "li"]
    if en_orden and not grupos:
        problemas.append("la lista de elementos a confirmar no está agrupada por capítulo")
    elif sum(1 for li in contador.descendientes() if li.tag == "li") != len(items):
        problemas.append("hay elementos de la lista fuera de un capítulo: la lista tiene que estar agrupada por capítulo")
    por_id: dict[str, tuple[Nodo, str]] = {}
    for i, (m, capitulo) in enumerate(en_orden, 1):
        ident = m.attrs.get("id")
        if not ident:
            problemas.append(f"la marca {i} no tiene id: la lista no puede enlazarla")
        elif ident in por_id:
            problemas.append(f"la marca {i} repite el id «{ident}»")
        else:
            por_id[ident] = (m, capitulo)
    enlazadas: dict[str, int] = {}
    for k, (g, li) in enumerate(items, 1):
        enlaces = [a for a in li.descendientes() if a.tag == "a"]
        destino = (enlaces[0].attrs.get("href") or "") if enlaces else ""
        if not destino.startswith("#") or destino[1:] not in por_id:
            problemas.append(f"el elemento {k} de la lista no enlaza a una marca existente")
            continue
        m, capitulo = por_id[destino[1:]]
        enlazadas[destino[1:]] = enlazadas.get(destino[1:], 0) + 1
        titulo = " ".join(h.texto() for h in g.descendientes() if h.tag == "h3")
        if _plano(titulo) != _plano(capitulo):
            problemas.append(f"el elemento {k} de la lista está en el capítulo «{titulo}» y su marca en «{capitulo}»")
        if _plano(li.texto()) != _plano(m.attrs.get("data-tema") or ""):
            problemas.append(f"el elemento {k} de la lista no dice el tema de su marca (data-tema)")
    for i, (m, _) in enumerate(en_orden, 1):
        veces = enlazadas.get(m.attrs.get("id") or "", 0)
        if m.attrs.get("id") in por_id and veces != 1:
            problemas.append(f"la marca {i} no aparece en la lista" if not veces
                             else f"la marca {i} aparece {veces} veces en la lista")
    return problemas


def _detalle(details: Nodo) -> str:
    """El texto visible de un details sin su título (summary): lo que queda plegado."""
    return _visible(details, frozenset({"summary"}))


def _revisar_detalle(opcion: Nodo, de: str, detalle: str) -> list[str]:
    """Lo único del detalle plegado que una máquina ve: que no sea corto ni repita el cuerpo de la opción."""
    problemas = []
    if len(detalle) < DETALLE_MINIMO:
        problemas.append(f"{de} tiene un detalle técnico de {len(detalle)} caracteres, de {DETALLE_MINIMO} para arriba: "
                         "arquitectura, tecnología, componentes, formatos, riesgos de operación")
    negocio = " ".join(_visible(n) for n in opcion.descendientes() if "negocio" in n.clases())
    if not negocio:
        problemas.append(f"{de} no tiene su texto de negocio en el cuerpo (clase «negocio»)")
    elif _plano(negocio) in _plano(detalle):
        problemas.append(f"{de} repite en el detalle técnico su texto de negocio: lo básico va en el cuerpo y el detalle dice más")
    return problemas


def _revisar_decisiones(raiz: Nodo) -> list[str]:
    problemas = []
    for i, d in enumerate(con_clase(raiz, "decision"), 1):
        nombre = f"la decisión {i}" + (f" ({d.attrs['data-decision']})" if d.attrs.get("data-decision") else "")
        opciones = [n for n in d.descendientes() if "opcion" in n.clases()]
        if _ETIQUETA_ESCRITA.search(_visible(d)):
            problemas.append(f"{nombre} muestra escrita una etiqueta HTML de marca o de enlace: pasá un Html "
                             "(marca, enlace o rico) y no un str con HTML")
        if not 2 <= len(opciones) <= 3:
            problemas.append(f"{nombre} tiene {len(opciones)} opciones, tiene que tener 2 o 3")
        for j, o in enumerate(opciones, 1):
            de = f"la opción {j} de {nombre}"
            plegados = [n for n in o.descendientes() if n.tag == "details"]
            if not plegados:
                problemas.append(f"{de} no tiene su detalle técnico plegado (details)")
            elif not any("open" not in n.attrs and _detalle(n) for n in plegados):
                problemas.append(f"{de} tiene el detalle vacío o abierto: tiene que estar plegado y escrito")
            else:
                escrito = next(_detalle(n) for n in plegados if "open" not in n.attrs and _detalle(n))
                problemas += _revisar_detalle(o, de, escrito)
            if not any("si-se-cambia" in n.clases() and n.texto() for n in o.descendientes()):
                problemas.append(f"{de} no dice qué pasa si después se cambia")
        recomendaciones = [n for n in d.descendientes() if "recomendacion" in n.clases()]
        if len(recomendaciones) != 1:
            problemas.append(f"{nombre} tiene {len(recomendaciones)} recomendaciones, tiene que tener una")
            continue
        r = recomendaciones[0]
        if not any("porque" in n.clases() and n.texto() for n in r.descendientes()):
            problemas.append(f"la recomendación de {nombre} no dice su porqué")
        ids = {o.attrs.get("id") for o in opciones}
        if r.attrs.get("data-opcion") not in ids:
            problemas.append(f"la recomendación de {nombre} no señala ninguna de sus opciones")
    return problemas


# --- Afirmaciones sin fuente ni marca --------------------------------------

CUENTAN = {"sin_fuente_ni_marca", "sin_fuente"}
NO_CUENTAN = {"con_fuente", "con_marca", "con_fuente_o_marca"}


def _clase(valor: Any) -> str:
    return re.sub(r"[\s-]+", "_", _plano(str(valor)))


def afirmaciones_sin_fuente(lista: Any) -> list[dict[str, Any]]:
    """Las afirmaciones de la lista del validador que no tienen fuente ni marca.

    Una lista mal formada, o una clase desconocida, es un error: un contador
    que cuenta cero porque no entendió la lista no sirve.
    """
    if not isinstance(lista, list):
        raise ValueError("la lista del validador tiene que ser una lista de objetos")
    sin = []
    for i, a in enumerate(lista, 1):
        if not isinstance(a, dict):
            raise ValueError(f"la afirmación {i} no es un objeto")
        for campo in ("item", "clase", "motivo"):
            if not isinstance(a.get(campo), str) or not a[campo].strip():
                raise ValueError(f"la afirmación {i} no trae «{campo}»")
        clase = _clase(a["clase"])
        if clase in CUENTAN:
            sin.append(a)
        elif clase not in NO_CUENTAN:
            raise ValueError(f"la afirmación {i} trae una clase que no conozco: «{a['clase']}»")
    return sin


# --- Línea de comandos -----------------------------------------------------

def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="marcas", description="La marca «elemento a confirmar» y la revisión de páginas")
    sub = p.add_subparsers(dest="orden", required=True)
    s = sub.add_parser("marca", help="imprime el fragmento HTML de una marca")
    s.add_argument("texto")
    s.add_argument("--n", type=int, help="su número (documento() lo reasigna al armar la página)")
    s.add_argument("--tema", help="su tema, para la lista de arriba")
    s = sub.add_parser("revisar", help="revisa una página; sale con 1 si tiene problemas")
    s.add_argument("pagina", type=Path)
    s = sub.add_parser("afirmaciones", help="cuenta las afirmaciones sin fuente ni marca; sale con 1 si no es 0")
    s.add_argument("lista", type=Path, help="la lista JSON que devuelve el validador")
    a = p.parse_args(argv)
    try:
        if a.orden == "marca":
            print(marca(a.texto, a.n, a.tema))
            return 0
        if a.orden == "revisar":
            problemas = revisar(a.pagina.read_text(encoding="utf-8"))
            for problema in problemas:
                print(f"{a.pagina}: {problema}")
            if not problemas:
                print(f"{a.pagina}: la página cumple")
            return 1 if problemas else 0
        sin = afirmaciones_sin_fuente(json.loads(a.lista.read_text(encoding="utf-8")))
    except (OSError, ValueError) as e:
        print(f"marcas: {e}", file=sys.stderr)
        return 2
    print(f"afirmaciones sin fuente ni marca: {len(sin)}")
    for x in sin:
        print(f"- {x['item']}: {x['motivo']}")
    return 1 if sin else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
