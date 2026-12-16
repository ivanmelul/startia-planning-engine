"""Controles mecánicos del resultado de una app de IA, y un corpus de casos.

No juzgan si el resultado es bueno: comprueban garantías que se pueden
comprobar sin otra IA y sin costo, y que una validación que sólo mira la
forma deja pasar.

- `revisar_secciones`: cada sección obligatoria tiene contenido, o dice
  explícitamente que no lo hubo.
- `revisar_trazabilidad`: cada cifra y cada fecha del resultado está en la
  fuente, con el año incluido; un año que la fuente no trae es inventado.
- `revisar_cobertura`: lo que tiene que estar, está (por ejemplo, lo que se
  dijo al final de la fuente).

Cada `revisar_*` devuelve una lista de problemas (vacía si está bien). Un
validador es una función `(fuente, respuesta, caso) -> list[str]`; el corpus
comprueba que rechace todas las respuestas malas y acepte todas las buenas.

Formato de un caso del corpus (un .json por caso):

    {"id": "seccion-vacia", "fuente": "...", "respuesta": "...",
     "esperado": "rechazar",            # o "aceptar"
     "motivo": "la sección Decisiones está vacía",
     "debe_contener": ["cierre del trimestre"]}   # opcional, para cobertura
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable

MESES = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7,
    "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11,
    "diciembre": 12, "january": 1, "february": 2, "march": 3, "april": 4, "may": 5,
    "june": 6, "july": 7, "august": 8, "september": 9, "october": 10, "november": 11,
    "december": 12,
}


def _plano(texto: str) -> str:
    sin_marcas = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in sin_marcas if not unicodedata.combining(c)).casefold()


def secciones(texto: str, titulos: Iterable[str]) -> dict[str, str]:
    """Parte el texto por títulos (una línea con el título, con o sin '#')."""
    titulos = list(titulos)
    planos = {_plano(t).strip(): t for t in titulos}
    partes: dict[str, list[str]] = {}
    actual: str | None = None
    for linea in texto.splitlines():
        candidato = _plano(linea).strip().lstrip("#").strip().rstrip(":").strip()
        candidato = re.sub(r"^\*\*(.*)\*\*$", r"\1", candidato).strip()
        if candidato in planos:
            actual = planos[candidato]
            partes.setdefault(actual, [])
            continue
        if actual is not None:
            partes[actual].append(linea)
    return {t: "\n".join(v) for t, v in partes.items()}


def _tiene_contenido(cuerpo: str) -> bool:
    for linea in cuerpo.splitlines():
        limpia = re.sub(r"^[\s\-\*•\d\.\)]+", "", linea).strip()
        if re.search(r"\w", limpia):
            return True
    return False


def revisar_secciones(respuesta: str, titulos: Iterable[str]) -> list[str]:
    """Cada título está y su sección tiene algo escrito.

    "No hubo decisiones" cuenta como contenido: decir que no hubo es
    distinto de dejar la sección en blanco, que es lo que se rechaza.
    """
    titulos = list(titulos)
    partes = secciones(respuesta, titulos)
    problemas = []
    for titulo in titulos:
        if titulo not in partes:
            problemas.append(f"falta la sección \"{titulo}\"")
        elif not _tiene_contenido(partes[titulo]):
            problemas.append(f"la sección \"{titulo}\" está vacía y no dice que no hubo nada")
    return problemas


@dataclass(frozen=True)
class Fecha:
    dia: int
    mes: int
    anio: int | None
    texto: str


def fechas(texto: str) -> list[Fecha]:
    """Fechas en formato ISO, día/mes/año y "2 de octubre de 2025" / "October 2, 2025"."""
    encontradas: list[Fecha] = []
    plano = _plano(texto)
    for m in re.finditer(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", plano):
        encontradas.append(Fecha(int(m[3]), int(m[2]), int(m[1]), m[0]))
    # día/mes con año opcional; con punto o guion el año es obligatorio (3.5 es una cifra)
    for patron in (r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b",
                   r"\b(\d{1,2})[.-](\d{1,2})[.-](\d{4})\b"):
        for m in re.finditer(patron, plano):
            anio = int(m[3]) if m[3] else None
            if anio is not None and anio < 100:
                anio += 2000
            if 1 <= int(m[2]) <= 12 and 1 <= int(m[1]) <= 31:
                encontradas.append(Fecha(int(m[1]), int(m[2]), anio, m[0]))
    meses = "|".join(MESES)
    for m in re.finditer(rf"\b(\d{{1,2}}) de ({meses})(?: de(?:l)? (\d{{4}}))?", plano):
        encontradas.append(Fecha(int(m[1]), MESES[m[2]], int(m[3]) if m[3] else None, m[0]))
    for m in re.finditer(rf"\b({meses}) (\d{{1,2}})(?:,? (\d{{4}}))?", plano):
        encontradas.append(Fecha(int(m[2]), MESES[m[1]], int(m[3]) if m[3] else None, m[0]))
    return encontradas


def cifras(texto: str) -> list[str]:
    """Números con su forma normalizada (sin separador de miles, coma decimal a punto).

    No cuenta los que forman parte de una fecha ni de una hora.
    """
    sin_fechas = texto
    for f in sorted(fechas(texto), key=lambda f: -len(f.texto)):
        sin_fechas = re.sub(re.escape(f.texto), " ", sin_fechas, flags=re.IGNORECASE)
    sin_fechas = re.sub(r"\b\d{1,2}:\d{2}(:\d{2})?\b", " ", sin_fechas)
    salida = []
    for m in re.finditer(r"(?<![\w.,])\d{1,3}(?:[.,\s]\d{3})+(?:[.,]\d+)?|(?<![\w.,])\d+(?:[.,]\d+)?",
                         sin_fechas):
        salida.append(_normalizar_cifra(m[0]))
    return salida


def _normalizar_cifra(texto: str) -> str:
    t = texto.replace(" ", "")
    if re.fullmatch(r"\d{1,3}([.,]\d{3})+", t):
        return re.sub(r"[.,]", "", t)
    if re.fullmatch(r"\d{1,3}(\.\d{3})+,\d+", t):
        return t.replace(".", "").replace(",", ".")
    if re.fullmatch(r"\d{1,3}(,\d{3})+\.\d+", t):
        return t.replace(",", "")
    return t.replace(",", ".")


def revisar_trazabilidad(respuesta: str, fuente: str, ignorar: Iterable[str] = ()) -> list[str]:
    """Cada cifra y fecha de la respuesta está en la fuente; el año también."""
    problemas = []
    ignorar = set(ignorar)
    cifras_fuente = set(cifras(fuente))
    for c in cifras(respuesta):
        if c not in cifras_fuente and c not in ignorar:
            problemas.append(f"la cifra {c} no está en la fuente")
    fechas_fuente = fechas(fuente)
    for f in fechas(respuesta):
        mismas = [g for g in fechas_fuente if (g.dia, g.mes) == (f.dia, f.mes)]
        if not mismas:
            problemas.append(f"la fecha \"{f.texto}\" no está en la fuente")
        elif f.anio is not None and all(g.anio != f.anio for g in mismas):
            con_anio = [g for g in mismas if g.anio is not None]
            if con_anio:
                problemas.append(f"la fecha \"{f.texto}\" tiene otro año que la fuente "
                                 f"(\"{con_anio[0].texto}\")")
            else:
                problemas.append(f"la fecha \"{f.texto}\" trae un año que la fuente no dice")
    return problemas


def revisar_cobertura(respuesta: str, debe_contener: Iterable[str]) -> list[str]:
    """Cada elemento obligatorio aparece en la respuesta (sin mirar acentos ni mayúsculas)."""
    plano = _plano(respuesta)
    return [f"falta \"{e}\"" for e in debe_contener if _plano(e) not in plano]


TEXTO_DIFICIL = "Cifra: 1.250,5  (dos espacios)\nSegunda línea\tcon tab; símbolos < > & \" ' {} %\n  sangría"


def revisar_literal(entregado: str, fragmentos: Iterable[str]) -> list[str]:
    """Cada fragmento aparece en lo entregado tal cual: mismos espacios,
    saltos y símbolos. Para pruebas de ida y vuelta (generar el documento,
    volver a leer su texto y buscar lo que entró)."""
    problemas = []
    for f in fragmentos:
        if f not in entregado:
            parecido = " ".join(f.split()) in " ".join(entregado.split())
            problemas.append(f"no está tal cual: {f!r}"
                             + (" (está con otros espacios o saltos)" if parecido else ""))
    return problemas


Validador = Callable[[str, str, dict[str, Any]], list[str]]


@dataclass(frozen=True)
class Veredicto:
    caso: str
    esperado: str
    obtenido: str
    problemas: tuple[str, ...]

    @property
    def acierta(self) -> bool:
        return self.esperado == self.obtenido


def leer_corpus(carpeta: Path | str) -> list[dict[str, Any]]:
    casos = []
    for archivo in sorted(Path(carpeta).glob("*.json")):
        caso = json.loads(archivo.read_text(encoding="utf-8"))
        for campo in ("id", "fuente", "respuesta", "esperado"):
            if campo not in caso:
                raise ValueError(f"{archivo.name}: falta el campo {campo!r}")
        if caso["esperado"] not in ("aceptar", "rechazar"):
            raise ValueError(f"{archivo.name}: esperado tiene que ser aceptar o rechazar")
        casos.append(caso)
    if not casos:
        raise ValueError(f"el corpus {carpeta} no tiene casos")
    return casos


def correr_corpus(validador: Validador, casos: Iterable[dict[str, Any]]) -> list[Veredicto]:
    veredictos = []
    for caso in casos:
        problemas = tuple(validador(caso["fuente"], caso["respuesta"], caso))
        obtenido = "rechazar" if problemas else "aceptar"
        veredictos.append(Veredicto(caso["id"], caso["esperado"], obtenido, problemas))
    return veredictos


def afirmar_corpus(veredictos: Iterable[Veredicto]) -> None:
    """Todas las malas rechazadas y todas las buenas aceptadas."""
    veredictos = list(veredictos)
    errados = [v for v in veredictos if not v.acierta]
    if errados:
        lineas = [f"{len(errados)} de {len(veredictos)} caso(s) mal juzgados:"]
        for v in errados:
            if v.esperado == "rechazar":
                lineas.append(f"  {v.caso}: una respuesta mala se aceptó")
            else:
                lineas.append(f"  {v.caso}: una respuesta buena se rechazó ({'; '.join(v.problemas)})")
        raise AssertionError("\n".join(lineas))
