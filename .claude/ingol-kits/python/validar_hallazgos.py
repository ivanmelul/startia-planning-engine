"""Valida un informe o un registro de hallazgos contra el formato común de los kits.

    python validar_hallazgos.py ARCHIVO_O_CARPETA [ARCHIVO_O_CARPETA ...]

Sale con 0 si todos son válidos y con 1 si alguno no lo es, con una línea
por problema. Lee .json siempre y .yaml/.yml si está instalado PyYAML.

Una carpeta (`docs/hallazgos/`, un registro por trabajo) se valida archivo por
archivo (los .yaml, .yml y .json que tiene adentro, sin entrar a subcarpetas) y
después entera: un id de corrida o de hallazgo no se repite entre dos archivos,
y una carpeta sin registros no es válida. Es lo mismo que exige el tablero.

Aplica las mismas reglas que `kits/hallazgos.schema.json` (una prueba de
INGOL comprueba que coinciden en cada ejemplo) y una más que un esquema no
puede expresar: cada hallazgo del registro nombra una corrida que existe.
"""

from __future__ import annotations

import datetime
import json
import re
import sys
from pathlib import Path
from typing import Any

SEVERIDADES = {"P0", "P1", "P2", "P3"}
TIPOS_DE_CORRIDA = {"arquitectura", "probador", "juez-externo", "revisor", "otro"}
ESTADOS = {"abierto", "cerrado", "aceptado"}
CAPACIDADES = {"arquitectura", "fallas", "concurrencia", "entradas", "resultado", "otra"}
FECHA = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
EJECUTADO = re.compile(r"^([Ee]jecutado|[Ll]e[íi]do|[Ii]nferido)")


def leer(ruta: Path) -> Any:
    if ruta.suffix.lower() in (".yaml", ".yml"):
        try:
            import yaml  # type: ignore[import-untyped]
        except ImportError as e:
            raise SystemExit(f"{ruta}: para leer YAML hace falta PyYAML ({e})") from e
        try:
            return _fechas_a_texto(yaml.safe_load(ruta.read_text(encoding="utf-8")))
        except yaml.YAMLError as e:
            raise ValueError(f"no es YAML válido: {e}") from e
    return json.loads(ruta.read_text(encoding="utf-8"))


def _fechas_a_texto(valor: Any) -> Any:
    if isinstance(valor, (datetime.date, datetime.datetime)):
        return valor.isoformat()[:10]
    if isinstance(valor, dict):
        return {k: _fechas_a_texto(v) for k, v in valor.items()}
    if isinstance(valor, list):
        return [_fechas_a_texto(v) for v in valor]
    return valor


def _texto(valor: Any) -> bool:
    return isinstance(valor, str) and valor.strip() != ""


def _hallazgo(h: Any, donde: str) -> list[str]:
    if not isinstance(h, dict):
        return [f"{donde}: no es un objeto"]
    problemas = []
    for campo in ("id", "título", "evidencia"):
        if not _texto(h.get(campo)):
            problemas.append(f"{donde}: falta {campo}")
    if h.get("severidad") not in SEVERIDADES:
        problemas.append(f"{donde}: severidad tiene que ser P0, P1, P2 o P3")
    if not isinstance(h.get("ejecutado_o_leido"), str) or not EJECUTADO.match(h["ejecutado_o_leido"]):
        problemas.append(f"{donde}: ejecutado_o_leido tiene que empezar por ejecutado, leído o inferido")
    if "línea" in h and h["línea"] is not None and (not isinstance(h["línea"], int) or isinstance(h["línea"], bool)):
        problemas.append(f"{donde}: línea tiene que ser un número entero")
    problemas += _opcionales_de_texto(h, ("área", "archivo", "commit"), donde)
    return problemas


def _opcionales_de_texto(objeto: dict, campos: tuple[str, ...], donde: str) -> list[str]:
    return [f"{donde}: {campo} tiene que ser texto" for campo in campos
            if campo in objeto and not isinstance(objeto[campo], str)]


def validar(datos: Any) -> list[str]:
    if isinstance(datos, list):
        problemas = []
        for i, h in enumerate(datos):
            problemas += _hallazgo(h, f"hallazgo {i + 1} ({h.get('id', '?') if isinstance(h, dict) else '?'})")
        return problemas
    if not isinstance(datos, dict):
        return ["no es ni un informe (lista de hallazgos) ni un registro (objeto con corridas)"]
    problemas = []
    if not _texto(datos.get("proyecto")):
        problemas.append("registro: falta proyecto")
    corridas = datos.get("corridas")
    hallazgos = datos.get("hallazgos")
    if not isinstance(corridas, list):
        problemas.append("registro: falta la lista de corridas")
        corridas = []
    if not isinstance(hallazgos, list):
        problemas.append("registro: falta la lista de hallazgos")
        hallazgos = []
    ids = set()
    for i, c in enumerate(corridas):
        donde = f"corrida {i + 1}"
        if not isinstance(c, dict):
            problemas.append(f"{donde}: no es un objeto")
            continue
        for campo in ("id", "commit"):
            if not _texto(c.get(campo)):
                problemas.append(f"{donde}: falta {campo}")
        if c.get("tipo") not in TIPOS_DE_CORRIDA:
            problemas.append(f"{donde}: tipo tiene que ser uno de {sorted(TIPOS_DE_CORRIDA)}")
        if not isinstance(c.get("fecha"), str) or not FECHA.match(c["fecha"]):
            problemas.append(f"{donde}: fecha tiene que ser AAAA-MM-DD")
        if "duracion_min" in c and (not isinstance(c["duracion_min"], (int, float))
                                    or isinstance(c["duracion_min"], bool) or c["duracion_min"] < 0):
            problemas.append(f"{donde}: duracion_min tiene que ser un número no negativo")
        problemas += _opcionales_de_texto(c, ("modelo", "esfuerzo", "cuenta"), donde)
        ids.add(c.get("id"))
    for i, h in enumerate(hallazgos):
        donde = f"hallazgo {i + 1} ({h.get('id', '?') if isinstance(h, dict) else '?'})"
        problemas += _hallazgo(h, donde)
        if not isinstance(h, dict):
            continue
        if h.get("estado") not in ESTADOS:
            problemas.append(f"{donde}: estado tiene que ser abierto, cerrado o aceptado")
        if h.get("capacidad") not in CAPACIDADES:
            problemas.append(f"{donde}: capacidad tiene que ser una de {sorted(CAPACIDADES)}")
        if not isinstance(h.get("fecha"), str) or not FECHA.match(h["fecha"]):
            problemas.append(f"{donde}: fecha tiene que ser AAAA-MM-DD")
        problemas += _opcionales_de_texto(h, ("prueba",), donde)
        if not _texto(h.get("corrida")):
            problemas.append(f"{donde}: falta corrida")
        elif h["corrida"] not in ids:
            problemas.append(f"{donde}: la corrida {h['corrida']!r} no está en el registro")
        if h.get("estado") == "cerrado" and not _texto(h.get("cerrado_por")):
            problemas.append(f"{donde}: un hallazgo cerrado dice con qué se cerró (cerrado_por)")
        if h.get("estado") == "aceptado" and not _texto(h.get("decision")):
            problemas.append(f"{donde}: un hallazgo aceptado dice quién lo aceptó (decision)")
    return problemas


EXTENSIONES = (".yaml", ".yml", ".json")
TOPE_DE_CARPETA = 8 << 20  # el mismo tope del tablero (dashboardFileMax)


def es_registro(nombre: str) -> bool:
    """Algo y después .yaml, .yml o .json, sin distinguir mayúsculas; «.yaml» solo no cuenta (igual que el tablero)."""
    bajo = nombre.lower()
    return any(bajo.endswith(e) and len(bajo) > len(e) for e in EXTENSIONES)


def archivos_de_carpeta(carpeta: Path) -> list[Path]:
    """Los registros de una carpeta, en orden de nombre."""
    return sorted((p for p in carpeta.iterdir() if es_registro(p.name)), key=lambda p: p.name)


def validar_carpeta(carpeta: Path) -> list[str]:
    archivos = archivos_de_carpeta(carpeta)
    if not archivos:
        return [f"{carpeta}: la carpeta no tiene ningún registro (.yaml, .yml o .json)"]
    problemas: list[str] = []
    comunes = [r for r in archivos if not r.is_symlink() and r.is_file()]
    if sum(r.stat().st_size for r in comunes) > TOPE_DE_CARPETA:
        problemas.append(f"{carpeta}: los registros juntos pasan de {TOPE_DE_CARPETA} bytes (8 MiB), el tope del tablero")
    duenos: dict[tuple[str, str], str] = {}
    for ruta in archivos:
        if ruta.is_symlink() or not ruta.is_file():
            problemas.append(f"{ruta}: no es un archivo común (un enlace o una carpeta no se lee)")
            continue
        try:
            datos = leer(ruta)
        except (OSError, ValueError) as e:
            problemas.append(f"{ruta}: no se pudo leer: {e}")
            continue
        if not isinstance(datos, dict):
            problemas.append(f"{ruta}: es un informe, no un registro con corridas")
            continue
        propios = validar(datos)
        if propios:
            problemas += [f"{ruta}: {p}" for p in propios]
            continue
        for clave, lista in (("corrida", datos["corridas"]), ("hallazgo", datos["hallazgos"])):
            for item in lista:
                otro = duenos.setdefault((clave, item["id"]), ruta.name)
                if otro != ruta.name:
                    problemas.append(f"{carpeta}: el id de {clave} {item['id']!r} está en {otro} y en {ruta.name}")
    return problemas


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__.strip().splitlines()[2].strip())
        return 2
    malos = 0
    for nombre in argv:
        ruta = Path(nombre)
        if ruta.is_dir():
            problemas = validar_carpeta(ruta)
            if problemas:
                malos += 1
                for p in problemas:
                    print(p)
            else:
                print(f"{ruta}: válida ({len(archivos_de_carpeta(ruta))} registros)")
            continue
        try:
            problemas = validar(leer(ruta))
        except (OSError, ValueError) as e:
            problemas = [f"no se pudo leer: {e}"]
        if problemas:
            malos += 1
            for p in problemas:
                print(f"{ruta}: {p}")
        else:
            print(f"{ruta}: válido")
    return 1 if malos else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
