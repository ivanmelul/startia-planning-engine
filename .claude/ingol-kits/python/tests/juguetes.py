"""Implementaciones de juguete para probar las herramientas.

Cada par tiene una versión con el defecto que la herramienta existe para
encontrar y una correcta. Si la herramienta no distingue una de otra, no
sirve.
"""

from __future__ import annotations

import json
import os
import re
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path


# --- Almacenes de registros en archivos JSON -----------------------------

class AlmacenIngenuo:
    """Escribe directo al destino y elige el identificador sin reservarlo."""

    def __init__(self, carpeta: Path) -> None:
        self.carpeta = Path(carpeta)

    def _siguiente(self) -> int:
        numeros = [int(p.stem) for p in self.carpeta.iterdir() if p.suffix == ".json"]
        return max(numeros, default=0) + 1

    def guardar(self, registro: dict) -> int:
        numero = self._siguiente()
        with open(self.carpeta / f"{numero}.json", "w", encoding="utf-8") as f:
            json.dump(registro, f)
        return numero

    def listar(self) -> list[dict]:
        return [json.loads(p.read_text(encoding="utf-8"))
                for p in sorted(self.carpeta.iterdir()) if p.suffix == ".json"]


class AlmacenCorrecto:
    """Reserva el identificador con creación exclusiva y escribe atómicamente."""

    def __init__(self, carpeta: Path) -> None:
        self.carpeta = Path(carpeta)

    def _reservar(self) -> int:
        numero = 1
        while True:
            try:
                fd = os.open(self.carpeta / f"{numero}.reserva", os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except FileExistsError:
                numero += 1
                continue
            os.close(fd)
            return numero

    def guardar(self, registro: dict) -> int:
        numero = self._reservar()
        temporal = self.carpeta / f"{numero}.{uuid.uuid4().hex}.tmp"
        with open(temporal, "w", encoding="utf-8") as f:
            json.dump(registro, f)
        os.replace(temporal, self.carpeta / f"{numero}.json")
        return numero

    def listar(self) -> list[dict]:
        return [json.loads(p.read_text(encoding="utf-8"))
                for p in sorted(self.carpeta.iterdir()) if p.suffix == ".json"]


# --- Lectores de texto con marcas de tiempo --------------------------------

TURNO = re.compile(r"^(\d{2}):(\d{2}):(\d{2}) (.+)$")


class EntradaInvalida(ValueError):
    """El error claro con el que el lector rechaza lo que no puede leer."""


def leer_turnos_ingenuo(datos: bytes) -> list[tuple[int, str]]:
    """Decodifica como utf-8 a secas y parte por '\\n': el BOM y el CR rompen."""
    turnos = []
    for linea in datos.decode("utf-8").split("\n"):
        m = TURNO.match(linea)
        if m:
            turnos.append((int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3]), m[4]))
    if not turnos:
        raise ValueError("no hay marcas de tiempo")
    return turnos


def _decodificar(datos: bytes) -> str:
    try:
        if datos.startswith((b"\xff\xfe", b"\xfe\xff")):
            return datos.decode("utf-16")
        try:
            return datos.decode("utf-8-sig")
        except UnicodeDecodeError:
            return datos.decode("cp1252")
    except UnicodeDecodeError as e:
        raise EntradaInvalida(f"no es texto en una codificación conocida: {e}") from e


def leer_turnos_correcto(datos: bytes) -> list[tuple[int, str]]:
    import unicodedata
    texto = unicodedata.normalize("NFC", _decodificar(datos))
    turnos = []
    for linea in texto.splitlines():
        m = TURNO.match(linea.strip())
        if m:
            turnos.append((int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3]), m[4]))
    if not turnos:
        raise EntradaInvalida("no hay marcas de tiempo")
    return turnos


# --- Filtros de configuración en XML ---------------------------------------

PROHIBIDA = "borrar"


def filtro_de_bytes(xml: bytes) -> bool:
    """Acepta si no ve la acción prohibida en los bytes: una entidad la esconde."""
    return re.search(rb'accion="borrar"', xml) is None


def filtro_interpretado(xml: bytes) -> bool:
    """Interpreta el XML y mira el valor ya decodificado."""
    raiz = ET.fromstring(xml)
    return all(e.get("accion") != PROHIBIDA for e in raiz.iter())


# --- Validadores de resúmenes ----------------------------------------------

TITULOS = ["Resumen", "Decisiones", "Pendientes"]


def validador_de_forma(fuente: str, respuesta: str, caso: dict) -> list[str]:
    """Sólo mira que los títulos estén y en orden: deja pasar lo vacío."""
    posiciones = [respuesta.find(t) for t in TITULOS]
    if -1 in posiciones or posiciones != sorted(posiciones):
        return ["faltan títulos o están desordenados"]
    return []


def validador_completo(fuente: str, respuesta: str, caso: dict) -> list[str]:
    from ingol_kits import resultado
    problemas = validador_de_forma(fuente, respuesta, caso)
    problemas += resultado.revisar_secciones(respuesta, TITULOS)
    problemas += resultado.revisar_trazabilidad(respuesta, fuente)
    problemas += resultado.revisar_cobertura(respuesta, caso.get("debe_contener", []))
    return problemas


# --- Estado compartido entre pedidos ---------------------------------------

def armar_pedido_compartido(etiqueta: str, partes: list = []) -> dict:  # noqa: B006 - el defecto
    """Reutiliza la lista por defecto: el pedido anterior cambia con el siguiente."""
    partes[:] = [{"texto": "instrucciones"}, {"texto": etiqueta}]
    return {"partes": partes}


def armar_pedido_nuevo(etiqueta: str) -> dict:
    return {"partes": [{"texto": "instrucciones"}, {"texto": etiqueta}]}


def nombre_por_hora(sufijo: str = ".bin") -> str:
    import time
    return f"{time.time_ns() // 1_000_000:x}{sufijo}"


def nombre_aleatorio(sufijo: str = ".bin") -> str:
    return f"{uuid.uuid4().hex}{sufijo}"


# --- Valores chicos ---------------------------------------------------------

HORA = re.compile(r"(\d{1,2}):(\d{2})")


def leer_hora_por_prefijo(valor: str):
    m = HORA.match(valor.strip())
    return (int(m[1]), int(m[2])) if m else None


def leer_hora_entera(valor: str):
    m = HORA.fullmatch(valor.strip(" \t"))
    return (int(m[1]), int(m[2])) if m else None


# --- Transformación al documento entregado ---------------------------------

def escribir_parrafo_normalizado(texto: str) -> str:
    """Colapsa espacios y saltos 'para que quede prolijo': altera lo literal."""
    return " ".join(texto.split())


def escribir_parrafo_fiel(texto: str) -> str:
    return texto
