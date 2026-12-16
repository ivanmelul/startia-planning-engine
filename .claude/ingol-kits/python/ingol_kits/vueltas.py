"""Afinar un resultado por vueltas: la regla seguir / preguntar / parar, el registro y su página.

Un validador aparte mide el resultado contra el objetivo (cada punto del
objetivo es `imprescindible` o `deseable` y se marca cumplido o no); quien
construye lo mejora; se mide otra vez. Esta herramienta no mide ni construye:
dice qué hacer después de cada medida, deja el registro de aprendizaje y
recalcula un registro ya hecho para ver si se respetó la regla.

Todo es de la biblioteca estándar. El registro es un archivo JSON-lines (una
fila por línea) que pasa quien llama, **fuera del repositorio**. Se escribe en
ASCII (los separadores de línea de Unicode van escapados), se lee con BOM y CRLF
y cada fila se valida antes de calcular con ella; `registrar`, `responder` y
`cerrar` toman un candado (`registro.jsonl.lock`) para no pisarse entre procesos.

    python -m ingol_kits.vueltas registrar --registro R.jsonl --objetivo objetivo.json \\
        --cumplidos p01,p02 --minutos 3 --tokens 12000 --decision seguir --motivo "..."
    python -m ingol_kits.vueltas decidir --registro R.jsonl [--necesita-owner TEXTO] [--costo-proxima N]
    python -m ingol_kits.vueltas responder --registro R.jsonl --texto "lo que contestó el owner"
    python -m ingol_kits.vueltas cerrar --registro R.jsonl --entregada 2 --aceptado si
    python -m ingol_kits.vueltas verificar --registro R.jsonl
    python -m ingol_kits.vueltas pagina --registro R.jsonl --salida vuelta.html [--vuelta N]
    python -m ingol_kits.vueltas firmable [--estado estado.json] [--registro R.jsonl]

`firmable` toma del registro la regla de mejora y el costo: si el estado a mano
los contradice, gana el registro y se avisa. Lo que no sale del registro
(seguridad, usabilidad, prueba humana, alineamiento, prueba del objetivo) se
muestra como «declarado, no verificado».

El archivo del objetivo: `{"puntos": [{"id": "p01", "clase": "imprescindible"}, ...],
"meta": "imprescindibles" o "todos", "tope_costo": {"unidad": "tokens" o "dolares",
"cantidad": 500000} o null, "freno": 5}`. Sólo `puntos` es obligatorio.

La regla (`decidir`), en este orden:

- Antes del primer cambio hay DOS medidas de la versión de partida (vuelta 0);
  su diferencia es el margen de ruido, de 1 punto como mínimo. Una mejora es una
  suba de más que el margen entre una versión y la anterior; una suba dentro del
  margen no cuenta.
- PARAR si se llegó a la meta (todos los imprescindibles cumplidos; con meta
  `todos`, también los deseables), tras dos vueltas seguidas sin mejora, o al
  llegar al freno de seguridad (5 vueltas). Se entrega la MEJOR versión medida,
  no la última.
- PREGUNTAR si el que llama dice que hace falta una decisión del owner o un saber
  que el agente no tiene; si la próxima vuelta pasaría el tope de costo (o el
  uso no permite comprobarlo); si sólo faltan deseables (meta `todos`); o si la
  última vuelta no mejoró y falta un imprescindible (una vuelta sin mejora se
  pregunta, dos se paran).
- SEGUIR sólo si falta un imprescindible y la última vuelta mejoró más que el
  margen (o todavía no hubo ningún cambio).

La versión de partida cuenta con el promedio de sus dos medidas; un punto está
pendiente en ella si falló en alguna. Entre dos versiones con el mismo puntaje
gana la que cumple más imprescindibles y, si siguen iguales, la más temprana.
"""

from __future__ import annotations

import argparse
import contextlib
import html
import json
import math
import os
import re
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import marcas

CLASES = ("imprescindible", "deseable")
DECISIONES = ("seguir", "preguntar", "parar")
METAS = ("imprescindibles", "todos")
UNIDADES = ("tokens", "dolares")
FRENO = 5
MARGEN_MINIMO = 1
MEDIDAS_DE_PARTIDA = 2
ESPERA_CANDADO = 10.0
MARCA_PAGINA = "<!-- ingol-kits vueltas pagina -->"
ERRORES = (OverflowError, RecursionError, TypeError, ValueError, KeyError, OSError)
_CONTROL = re.compile(r"[\x00-\x09\x0b-\x1f\x7f-\x9f\u2028\u2029]")

CAMPOS_FILA = ("tipo", "vuelta", "puntos", "puntaje", "minutos", "uso_modelo", "decision", "motivo",
               "necesita_owner", "costo_proxima", "respuesta_owner", "aceptado")
CAMPOS_OBJETIVO = ("tipo", "puntos", "meta", "tope_costo", "freno")
CAMPOS_CIERRE = ("tipo", "entregada", "aprobable_para_iniciar", "dudas_abiertas", "palabras_owner")


class RegistroInvalido(ValueError):
    """El registro o una fila no tiene la forma que la regla necesita."""


# --- Formas ------------------------------------------------------------------

def _numero(x: Any) -> bool:
    if not isinstance(x, (int, float)) or isinstance(x, bool):
        return False
    try:
        return math.isfinite(x) and x >= 0
    except OverflowError:  # un entero más grande que cualquier decimal
        return False


def _limpio(texto: Any) -> str:
    """Lo que se imprime sin caracteres de control (un archivo ajeno no manda secuencias a la terminal); el salto de línea queda."""
    return _CONTROL.sub("?", str(texto))


def _decir(texto: Any = "", archivo: Any = None) -> None:
    print(_limpio(texto), file=archivo or sys.stdout)


def _texto(x: Any) -> bool:
    return isinstance(x, str) and bool(x.strip())


def _n(x: float) -> str:
    """Un número como se lee en castellano: 14, 14,5."""
    if float(x).is_integer():
        return str(int(x))
    return f"{x:.1f}".replace(".", ",")


def nuevo_objetivo(puntos: list[dict], meta: str = "imprescindibles", tope_costo: dict | None = None,
                   freno: int = FRENO) -> dict:
    lista = puntos if isinstance(puntos, list) else []
    objetivo = {"tipo": "objetivo",
                "puntos": [dict(id=p.get("id"), clase=p.get("clase")) if isinstance(p, dict) else p for p in lista],
                "meta": meta, "tope_costo": tope_costo, "freno": freno}
    problemas = problemas_objetivo(objetivo)
    if problemas:
        raise RegistroInvalido("; ".join(problemas))
    return objetivo


def leer_json(ruta: str | Path) -> Any:
    """Un JSON de un archivo, con o sin BOM y con saltos de línea de Windows; lo que no se puede leer es un `RegistroInvalido`."""
    try:
        return json.loads(Path(ruta).read_bytes().decode("utf-8-sig"))
    except RecursionError as e:
        raise RegistroInvalido(f"{ruta}: el JSON está anidado demasiado hondo") from e
    except ValueError as e:
        raise RegistroInvalido(f"{ruta}: no se puede leer como JSON en UTF-8 ({e})") from e


def leer_objetivo(ruta: str | Path) -> dict:
    """El objetivo de un archivo `{puntos: [...], meta, tope_costo, freno}`, ya validado."""
    datos = leer_json(ruta)
    if not isinstance(datos, dict) or not isinstance(datos.get("puntos"), list):
        raise RegistroInvalido(f"{ruta}: el objetivo es un objeto con «puntos», una lista de {{id, clase}}")
    return nuevo_objetivo(datos["puntos"], datos.get("meta", "imprescindibles"), datos.get("tope_costo"),
                          datos.get("freno", FRENO))


def problemas_objetivo(o: Any) -> list[str]:
    if not isinstance(o, dict) or o.get("tipo") != "objetivo":
        return ["la primera fila del registro tiene que ser el objetivo"]
    problemas = [f"al objetivo le falta «{c}»" for c in CAMPOS_OBJETIVO if c not in o]
    puntos = o.get("puntos")
    if not isinstance(puntos, list) or not puntos:
        problemas.append("el objetivo no tiene puntos")
    else:
        ids = [p.get("id") if isinstance(p, dict) else None for p in puntos]
        if not all(_texto(i) for i in ids) or len(set(ids)) != len(ids):
            problemas.append("cada punto del objetivo necesita un id propio")
        if not all(isinstance(p, dict) and p.get("clase") in CLASES for p in puntos):
            problemas.append("la clase de cada punto es «imprescindible» o «deseable»")
        elif not any(p["clase"] == "imprescindible" for p in puntos):
            problemas.append("el objetivo no tiene ningún imprescindible: la meta se cumpliría sin medir nada")
    if "meta" in o and o["meta"] not in METAS:
        problemas.append(f"la meta es una de {', '.join(METAS)}")
    freno = o.get("freno")
    if "freno" in o and (not isinstance(freno, int) or isinstance(freno, bool) or not 1 <= freno <= FRENO):
        problemas.append(f"el freno de seguridad es un número de vueltas entre 1 y {FRENO}")
    tope = o.get("tope_costo")
    if tope is not None and not (isinstance(tope, dict) and tope.get("unidad") in UNIDADES
                                 and _numero(tope.get("cantidad")) and tope["cantidad"] > 0):
        problemas.append("el tope de costo es null o {unidad: tokens o dolares, cantidad: más que 0}")
    return problemas


def _ids(objetivo: dict) -> list[str]:
    return [p["id"] for p in objetivo["puntos"]]


def _clase_de(objetivo: dict) -> dict[str, str]:
    return {p["id"]: p["clase"] for p in objetivo["puntos"]}


def puntaje(objetivo: dict, puntos: dict[str, Any]) -> dict[str, int]:
    clase = _clase_de(objetivo)
    cumplidos = [i for i, v in puntos.items() if v]
    return {"total": len(cumplidos),
            "imprescindibles": sum(clase[i] == "imprescindible" for i in cumplidos),
            "deseables": sum(clase[i] == "deseable" for i in cumplidos)}


def problemas_fila(objetivo: dict, f: Any) -> list[str]:
    """Lo que le falta o tiene mal una fila de vuelta (lista vacía si está completa)."""
    if not isinstance(f, dict) or f.get("tipo") != "vuelta":
        return ["no es una fila de vuelta"]
    falta = [c for c in CAMPOS_FILA if c not in f]
    if falta:
        return [f"está incompleta, le falta: {', '.join(falta)}"]
    problemas = []
    if not isinstance(f["vuelta"], int) or isinstance(f["vuelta"], bool) or f["vuelta"] < 0:
        problemas.append("la vuelta es un número entero desde 0")
    puntos = f["puntos"]
    if not isinstance(puntos, dict) or set(puntos) != set(_ids(objetivo)):
        problemas.append("los puntos no son los del objetivo, uno por uno")
    elif not all(v in (0, 1) for v in puntos.values()):
        problemas.append("cada punto está cumplido (1) o no (0)")
    elif f["puntaje"] != puntaje(objetivo, puntos):
        problemas.append(f"el puntaje {f['puntaje']} no es el de sus puntos {puntaje(objetivo, puntos)}")
    if not _numero(f["minutos"]):
        problemas.append("los minutos son un número desde 0")
    uso = f["uso_modelo"]
    if uso is not None and not (isinstance(uso, dict) and len(uso) == 1 and set(uso) <= set(UNIDADES)
                                and _numero(next(iter(uso.values())))):
        problemas.append("el uso de modelo es null o {tokens: N} o {dolares: N}")
    if f["decision"] not in DECISIONES:
        problemas.append(f"la decisión es una de {', '.join(DECISIONES)}")
    if not _texto(f["motivo"]):
        problemas.append("falta el motivo de la decisión")
    for campo in ("necesita_owner", "respuesta_owner"):
        if f[campo] is not None and not _texto(f[campo]):
            problemas.append(f"«{campo}» es null o un texto")
    if f["costo_proxima"] is not None and not _numero(f["costo_proxima"]):
        problemas.append("«costo_proxima» es null o un número")
    if f["aceptado"] is not None and not isinstance(f["aceptado"], bool):
        problemas.append("«aceptado» es null hasta el final y después sí o no")
    return problemas


# --- Registro ----------------------------------------------------------------

class Filas(list):
    """Las filas de un registro y, en `lineas`, la línea del archivo donde está cada una."""

    lineas: list[int]


def _donde(filas: list[dict], i: int) -> str:
    """«fila 4 (línea 6)»: la fila `i` (desde 0) de `filas` y, si se sabe, su línea en el archivo."""
    lineas = getattr(filas, "lineas", None)
    return f"fila {i + 1}" + (f" (línea {lineas[i]})" if lineas and i < len(lineas) else "")


def leer_registro(ruta: str | Path) -> list[dict]:
    """Las filas de un registro. Se parte sólo por «\\n» (no por los otros separadores de Unicode) y se admite BOM y CRLF."""
    ruta = Path(ruta)
    filas = Filas()
    filas.lineas = []
    try:
        texto = ruta.read_bytes().decode("utf-8-sig")
    except UnicodeDecodeError as e:
        raise RegistroInvalido(f"{ruta}: no es UTF-8 ({e})") from e
    for n, linea in enumerate(texto.split("\n"), 1):
        linea = linea.rstrip("\r")
        if not linea.strip():
            continue
        try:
            fila = json.loads(linea)
        except RecursionError as e:
            raise RegistroInvalido(f"{ruta} línea {n}: el JSON está anidado demasiado hondo") from e
        except ValueError as e:
            raise RegistroInvalido(f"{ruta} línea {n}: no es JSON ({e})") from e
        if not isinstance(fila, dict):
            raise RegistroInvalido(f"{ruta} línea {n}: no es un objeto")
        filas.append(fila)
        filas.lineas.append(n)
    if not filas:
        raise RegistroInvalido(f"{ruta}: el registro está vacío")
    return filas


def partir(filas: list[dict]) -> tuple[dict, list[dict], dict | None]:
    """El objetivo (primera fila), las filas de vuelta y el cierre, si lo hay (última fila)."""
    objetivo = filas[0]
    problemas = problemas_objetivo(objetivo)
    if problemas:
        raise RegistroInvalido("; ".join(problemas))
    cierre = filas[-1] if len(filas) > 1 and filas[-1].get("tipo") == "cierre" else None
    cuerpo = filas[1:-1] if cierre else filas[1:]
    for n, f in enumerate(cuerpo, 1):
        if not isinstance(f, dict) or f.get("tipo") != "vuelta":
            raise RegistroInvalido(f"{_donde(filas, n)}: tiene que ser una vuelta (el cierre va al final y es uno)")
    return objetivo, cuerpo, cierre


def cargar(ruta: str | Path) -> tuple[dict, list[dict], dict | None, list[dict]]:
    """Lee un registro y exige que cada fila de vuelta esté bien formada antes de calcular nada con ella.

    Devuelve (objetivo, vueltas, cierre, filas); `vueltas` y `filas` comparten las mismas filas.
    """
    filas = leer_registro(ruta)
    objetivo, vueltas, cierre = partir(filas)
    problemas = [f"{_donde(filas, n)}: {x}" for n, f in enumerate(vueltas, 1) for x in problemas_fila(objetivo, f)]
    if problemas:
        raise RegistroInvalido(f"{ruta}: " + "; ".join(problemas))
    return objetivo, vueltas, cierre, filas


def _exigir_filas(objetivo: dict, vueltas: list[dict]) -> None:
    problemas = [f"la vuelta número {n} del registro: {x}" for n, f in enumerate(vueltas, 1) for x in problemas_fila(objetivo, f)]
    if problemas:
        raise RegistroInvalido("; ".join(problemas))


def _escribir(ruta: Path, filas: list[dict], modo: str) -> None:
    # Con salto de línea LF: open(..., "w") en Windows lo pasaría a CRLF.
    # ensure_ascii: U+2028, U+2029 y U+0085 no se escriben crudos, así ningún lector parte una fila por ellos.
    salto = ""
    if modo == "a" and ruta.exists() and ruta.stat().st_size:
        with open(ruta, "rb") as previo:
            previo.seek(-1, os.SEEK_END)
            salto = "" if previo.read(1) == b"\n" else "\n"  # sin salto final, la fila nueva se pegaría a la anterior
    with open(ruta, modo, encoding="utf-8", newline="\n") as f:
        f.write(salto)
        for fila in filas:
            f.write(json.dumps(fila) + "\n")
        f.flush()
        os.fsync(f.fileno())


def _reescribir(ruta: Path, filas: list[dict]) -> None:
    fd, tmp = tempfile.mkstemp(dir=ruta.parent, prefix=ruta.name + ".", suffix=".tmp")
    os.close(fd)
    try:
        _escribir(Path(tmp), filas, "w")
        os.replace(tmp, ruta)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


@contextlib.contextmanager
def _candado(ruta: Path):
    """Un solo proceso a la vez sobre un registro: un archivo `.lock` creado de forma exclusiva, que se borra al salir."""
    candado = ruta.with_name(ruta.name + ".lock")
    limite = time.monotonic() + ESPERA_CANDADO
    while True:
        try:
            os.close(os.open(candado, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            break
        except (FileExistsError, PermissionError):  # en Windows, un archivo que se está borrando da PermissionError
            if time.monotonic() >= limite:
                raise RegistroInvalido(f"el registro está tomado por otro proceso ({candado}): si no hay ninguno "
                                       "trabajando con él, borrá ese archivo") from None
            time.sleep(0.02)
    try:
        yield
    finally:
        candado.unlink(missing_ok=True)


def registrar(ruta: str | Path, *, cumplidos: list[str], minutos: float, decision: str, motivo: str,
              uso_modelo: dict | None = None, necesita_owner: str | None = None,
              costo_proxima: float | None = None, respuesta_owner: str | None = None,
              objetivo: dict | None = None) -> dict:
    """Agrega una fila completa. El registro nuevo necesita su objetivo; uno que ya existe, no."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with _candado(ruta):
        nuevo = not ruta.exists() or ruta.stat().st_size == 0
        if nuevo:
            if objetivo is None:
                raise RegistroInvalido("el registro es nuevo: falta el objetivo")
            problemas = problemas_objetivo(objetivo)
            if problemas:
                raise RegistroInvalido("; ".join(problemas))
            _, vueltas, cierre = partir([objetivo])
        else:
            if objetivo is not None:
                raise RegistroInvalido("el registro ya tiene su objetivo: no se cambia")
            objetivo, vueltas, cierre, _ = cargar(ruta)
        if cierre:
            raise RegistroInvalido("el registro ya está cerrado")
        desconocidos = sorted(set(cumplidos) - set(_ids(objetivo)))
        if desconocidos:
            raise RegistroInvalido(f"puntos que el objetivo no tiene: {', '.join(desconocidos)}")
        puntos = {i: int(i in cumplidos) for i in _ids(objetivo)}
        fila = {"tipo": "vuelta", "vuelta": _numeros_esperados(len(vueltas) + 1)[-1], "puntos": puntos,
                "puntaje": puntaje(objetivo, puntos), "minutos": minutos, "uso_modelo": uso_modelo,
                "decision": decision, "motivo": motivo, "necesita_owner": necesita_owner,
                "costo_proxima": costo_proxima, "respuesta_owner": respuesta_owner, "aceptado": None}
        problemas = problemas_fila(objetivo, fila)
        if problemas:
            raise RegistroInvalido("; ".join(problemas))
        _escribir(ruta, [objetivo, fila] if nuevo else [fila], "a")
    return fila


def responder(ruta: str | Path, texto: str) -> None:
    """Anota lo que contestó el owner en la última fila, que tiene que ser una pregunta."""
    ruta = Path(ruta)
    with _candado(ruta):
        _, vueltas, cierre, filas = cargar(ruta)
        if cierre or not vueltas or vueltas[-1].get("decision") != "preguntar":
            raise RegistroInvalido("la última fila no es una pregunta abierta al owner")
        if not _texto(texto):
            raise RegistroInvalido("falta lo que contestó el owner")
        vueltas[-1]["respuesta_owner"] = texto
        _reescribir(ruta, filas)


def cerrar(ruta: str | Path, *, entregada: int, aceptado: bool, aprobable_para_iniciar: bool = False,
           dudas_abiertas: list[str] | None = None, palabras_owner: str | None = None) -> dict:
    """Cierra el registro: qué versión se entregó, si se aceptó y, en una propuesta, si es «aprobable para iniciar»."""
    ruta = Path(ruta)
    with _candado(ruta):
        _, vueltas, cierre, filas = cargar(ruta)
        if cierre:
            raise RegistroInvalido("el registro ya está cerrado")
        entregadas = [f for f in vueltas if f["vuelta"] == entregada]
        if not entregadas:
            raise RegistroInvalido(f"no hay una versión {entregada} en el registro")
        for f in entregadas:  # la versión de partida tiene dos medidas: las dos llevan el sí o el no
            f["aceptado"] = aceptado
        fila = {"tipo": "cierre", "entregada": entregada, "aprobable_para_iniciar": aprobable_para_iniciar,
                "dudas_abiertas": list(dudas_abiertas or []), "palabras_owner": palabras_owner}
        _reescribir(ruta, filas + [fila])
    return fila


def _numeros_esperados(n: int) -> list[int]:
    """Cómo se numeran `n` filas de vuelta: dos medidas de partida (0, 0) y después 1, 2, 3..."""
    return ([0] * MEDIDAS_DE_PARTIDA + list(range(1, max(n - 1, 1))))[:n]


def _hasta(vueltas: list[dict], hasta: int | None) -> list[dict]:
    return vueltas if hasta is None else [f for f in vueltas if f["vuelta"] <= hasta]


# --- La regla ------------------------------------------------------------------

@dataclass(frozen=True)
class Version:
    """Una versión medida: la de partida (vuelta 0, con sus dos medidas) o el resultado de una vuelta."""
    vuelta: int
    total: float
    imprescindibles_cumplidos: float
    imprescindibles_pendientes: tuple[str, ...]
    deseables_pendientes: tuple[str, ...]
    minutos: float
    medidas: tuple[int, ...]

    @property
    def nombre(self) -> str:
        return "la versión de partida" if self.vuelta == 0 else f"la vuelta {self.vuelta}"


@dataclass(frozen=True)
class Decision:
    decision: str
    motivo: str
    mejor: int
    margen: float


def versiones(objetivo: dict, vueltas: list[dict]) -> list[Version]:
    _exigir_filas(objetivo, vueltas)
    clase = _clase_de(objetivo)
    grupos: dict[int, list[dict]] = {}
    for f in vueltas:
        grupos.setdefault(f["vuelta"], []).append(f)
    if sorted(grupos) != list(range(len(grupos))) or len(grupos.get(0, [])) != MEDIDAS_DE_PARTIDA or \
            any(len(v) != 1 for k, v in grupos.items() if k):
        raise RegistroInvalido("las vueltas tienen que ser: dos medidas de partida (0, 0) y después 1, 2, 3...")
    salida = []
    for k in sorted(grupos):
        filas = grupos[k]
        pendientes = [i for i in _ids(objetivo) if any(not f["puntos"][i] for f in filas)]
        medidas = tuple(f["puntaje"]["total"] for f in filas)
        imp = [f["puntaje"]["imprescindibles"] for f in filas]
        salida.append(Version(
            vuelta=k, total=sum(medidas) / len(medidas), imprescindibles_cumplidos=sum(imp) / len(imp),
            imprescindibles_pendientes=tuple(i for i in pendientes if clase[i] == "imprescindible"),
            deseables_pendientes=tuple(i for i in pendientes if clase[i] == "deseable"),
            minutos=sum(f["minutos"] for f in filas), medidas=medidas))
    return salida


def margen_de_ruido(partida: Version) -> float:
    return max(MARGEN_MINIMO, abs(partida.medidas[0] - partida.medidas[1]))


def mejor_version(vs: list[Version]) -> Version:
    """La mejor versión medida: la que cumple la meta, después el mayor puntaje; ante un empate, la más temprana."""
    return max(vs, key=lambda v: (not v.imprescindibles_pendientes, v.total, v.imprescindibles_cumplidos, -v.vuelta))


def _cumple_meta(objetivo: dict, v: Version) -> bool:
    if objetivo["meta"] == "todos":
        return not v.imprescindibles_pendientes and not v.deseables_pendientes
    return not v.imprescindibles_pendientes


@dataclass(frozen=True)
class Costo:
    """Lo gastado contra el tope y lo que costaría la próxima vuelta; `problema` dice por qué no se puede comprobar."""
    usado: float = 0
    estimado: float = 0
    unidad: str = ""
    problema: str | None = None


def _costo(objetivo: dict, vueltas: list[dict], costo_proxima: float | None) -> Costo | None:
    """El costo contra el tope de costo del objetivo; None si no hay tope."""
    tope = objetivo["tope_costo"]
    if tope is None:
        return None
    unidad = tope["unidad"]
    usos = []
    for f in vueltas:
        uso = (f["uso_modelo"] or {}).get(unidad)
        if uso is None:
            return Costo(problema=f"la medida de la vuelta {f['vuelta']} no trae su uso de modelo en {unidad}")
        usos.append((f["vuelta"], uso))
    cambios = [u for v, u in usos if v > 0]
    estimado = costo_proxima if costo_proxima is not None else (
        cambios[-1] if cambios else sum(u for _, u in usos) / len(usos))
    return Costo(usado=sum(u for _, u in usos), estimado=estimado, unidad=unidad)


def _lista(ids: tuple[str, ...]) -> str:
    return ", ".join(ids)


def decidir(objetivo: dict, vueltas: list[dict], necesita_owner: str | None = None,
            costo_proxima: float | None = None) -> Decision:
    """La decisión después de la última fila de `vueltas`: seguir, preguntar o parar, con su motivo."""
    _exigir_filas(objetivo, vueltas)
    if costo_proxima is not None and not _numero(costo_proxima):
        raise RegistroInvalido("el costo estimado de la próxima vuelta es un número desde 0")
    base = [f for f in vueltas if f["vuelta"] == 0]
    if not base:
        raise RegistroInvalido("no hay ninguna medida de la versión de partida")
    if len(base) < MEDIDAS_DE_PARTIDA:
        if len(vueltas) > 1:
            raise RegistroInvalido("hay un cambio antes de la segunda medida de la versión de partida")
        return Decision("seguir", "falta la segunda medida de la versión de partida: con una sola no se "
                        "separa una mejora del ruido del modelo", 0, MARGEN_MINIMO)
    vs = versiones(objetivo, vueltas)
    margen = margen_de_ruido(vs[0])
    cambios = vs[1:]
    ganancias = [vs[k].total - vs[k - 1].total for k in range(1, len(vs))]
    mejor = mejor_version(vs)
    ultima = vs[-1]
    entrega = f"se entrega la mejor versión medida ({mejor.nombre}), no la última"

    meta = next((v for v in vs if _cumple_meta(objetivo, v)), None)
    if meta is not None:
        faltan = f"; quedan {len(meta.deseables_pendientes)} deseables sin cumplir" if meta.deseables_pendientes else ""
        return Decision("parar", f"se llegó a la meta en {meta.nombre}: todos los imprescindibles cumplidos"
                        f"{faltan}; {entrega}", mejor.vuelta, margen)
    if len(ganancias) >= 2 and all(g <= margen for g in ganancias[-2:]):
        return Decision("parar", f"dos vueltas seguidas sin mejora (cambiaron {_n(ganancias[-2])} y "
                        f"{_n(ganancias[-1])} con un ruido de {_n(margen)}); {entrega}", mejor.vuelta, margen)
    if len(cambios) >= objetivo["freno"]:
        return Decision("parar", f"se llegó al freno de seguridad de {objetivo['freno']} vueltas; {entrega}",
                        mejor.vuelta, margen)

    def preguntar(motivo: str) -> Decision:
        return Decision("preguntar", motivo, mejor.vuelta, margen)

    if necesita_owner:
        return preguntar(f"hace falta una decisión del owner o un saber que el agente no tiene: {necesita_owner}")
    costo = _costo(objetivo, vueltas, costo_proxima)
    if costo is not None and costo.problema:
        return preguntar(f"no se puede comprobar el tope de costo: {costo.problema}")
    if costo is not None:
        tope = objetivo["tope_costo"]["cantidad"]
        if costo.usado + costo.estimado > tope:
            return preguntar(f"la próxima vuelta pasaría el tope de costo: se usaron {_n(costo.usado)} de {_n(tope)} "
                             f"{costo.unidad} y la próxima costaría cerca de {_n(costo.estimado)} (estimado)")
    if not ultima.imprescindibles_pendientes:
        rinde_menos = len(ganancias) >= 2 and all(b < a for a, b in zip(ganancias, ganancias[1:]))
        como = ("cada vuelta rinde menos que la anterior (" + ", ".join(_n(g) for g in ganancias) + ")"
                if rinde_menos else "sigue habiendo ganancia o todavía no hay con qué compararla")
        return preguntar(f"sólo faltan deseables ({_lista(ultima.deseables_pendientes)}) y {como}: "
                         "seguir por ellos es decisión del owner")
    if not ganancias:
        return Decision("seguir", f"falta {len(ultima.imprescindibles_pendientes)} imprescindible(s) "
                        f"({_lista(ultima.imprescindibles_pendientes)}) y todavía no hubo ningún cambio",
                        mejor.vuelta, margen)
    if ganancias[-1] > margen:
        return Decision("seguir", f"faltan imprescindibles ({_lista(ultima.imprescindibles_pendientes)}) y la "
                        f"última vuelta mejoró {_n(ganancias[-1])}, más que el ruido de {_n(margen)}",
                        mejor.vuelta, margen)
    return preguntar(f"la última vuelta no mejoró más que el ruido (cambió {_n(ganancias[-1])} con un ruido de "
                     f"{_n(margen)}) y falta algún imprescindible ({_lista(ultima.imprescindibles_pendientes)}): "
                     "se pregunta antes de otra vuelta; si la siguiente tampoco mejora, se para")


# --- Verificar -----------------------------------------------------------------

def verificar(filas: list[dict]) -> list[str]:
    """Recalcula un registro ya hecho. Lista vacía si se respetó la regla; si no, qué falló."""
    try:
        objetivo, vueltas, cierre = partir(filas)
    except RegistroInvalido as e:
        return [str(e)]
    problemas: list[str] = []
    completas: list[dict] = []
    for n, f in enumerate(vueltas, 1):
        p = problemas_fila(objetivo, f)
        nombre = f"{_donde(filas, n)} (vuelta {f.get('vuelta', '?')})"
        problemas += [f"{nombre}: {x}" for x in p]
        if not p:
            completas.append(f)
    if len(completas) != len(vueltas):
        return problemas
    if [f["vuelta"] for f in vueltas] != _numeros_esperados(len(vueltas)):
        return problemas + ["las vueltas no van en orden: dos medidas de partida (0, 0) y después 1, 2, 3..."]
    if len(vueltas) < 2:
        problemas.append("faltan las dos medidas de la versión de partida")
    for i, f in enumerate(vueltas):
        nombre = f"{_donde(filas, i + 1)} (vuelta {f['vuelta']})"
        try:
            d = decidir(objetivo, vueltas[:i + 1], f["necesita_owner"], f["costo_proxima"])
        except RegistroInvalido as e:
            problemas.append(f"{nombre}: no se puede recalcular la regla ({e})")
            continue
        if f["decision"] != d.decision:
            problemas.append(f"{nombre}: el agente dijo «{f['decision']}» y la regla da «{d.decision}»: {d.motivo}")
        if i == 0:
            continue
        antes = vueltas[i - 1]
        if antes["decision"] == "parar":
            problemas.append(f"{nombre}: se siguió de más, la fila anterior dijo parar")
        elif antes["decision"] == "preguntar" and not antes["respuesta_owner"]:
            problemas.append(f"{nombre}: sigue a una pregunta al owner que no tiene su respuesta anotada")
    if cierre is not None:
        problemas += _verificar_cierre(objetivo, vueltas, cierre)
    return problemas


def _verificar_cierre(objetivo: dict, vueltas: list[dict], cierre: dict) -> list[str]:
    falta = [c for c in CAMPOS_CIERRE if c not in cierre]
    if falta:
        return [f"el cierre está incompleto, le falta: {', '.join(falta)}"]
    problemas = []
    if not vueltas:
        return ["el registro se cerró sin vueltas medidas"]
    ultima = vueltas[-1]
    if ultima["decision"] == "seguir":
        problemas.append("se paró antes: la regla decía seguir y el registro se cerró")
    elif ultima["decision"] == "preguntar" and not ultima["respuesta_owner"]:
        problemas.append("el registro se cerró con una pregunta al owner sin su respuesta")
    if len(vueltas) >= 2:
        mejor = mejor_version(versiones(objetivo, vueltas))
        if cierre["entregada"] != mejor.vuelta:
            problemas.append(f"se entregó la versión {cierre['entregada']} y la mejor medida era la "
                             f"{mejor.vuelta} ({mejor.nombre}, con {_n(mejor.total)})")
    if not any(f["vuelta"] == cierre["entregada"] for f in vueltas):
        problemas.append(f"se entregó la versión {cierre['entregada']}, que no está en el registro")
    elif not all(isinstance(f["aceptado"], bool) for f in vueltas if f["vuelta"] == cierre["entregada"]):
        problemas.append("el cierre no dice si el resultado se aceptó (aceptado)")
    if not isinstance(cierre["aprobable_para_iniciar"], bool) or not isinstance(cierre["dudas_abiertas"], list):
        problemas.append("el cierre dice «aprobable para iniciar» con algo que no es sí o no, o dudas que no son una lista")
    elif cierre["aprobable_para_iniciar"]:
        if cierre["dudas_abiertas"]:
            problemas.append(f"se declaró «aprobable para iniciar» con {len(cierre['dudas_abiertas'])} dudas abiertas")
        if not _texto(cierre["palabras_owner"]):
            problemas.append("se declaró «aprobable para iniciar» sin las palabras del owner anotadas")
    return problemas


# --- La página de una vuelta -------------------------------------------------------

def _plural(n: float, uno: str, varios: str) -> str:
    return f"{_n(n)} {uno if n == 1 else varios}"


def _faltan(objetivo: dict, v: Version) -> str:
    imp, des = len(v.imprescindibles_pendientes), len(v.deseables_pendientes)
    total = imp + des
    if not total:
        return "no falta ningún punto"
    if not imp:
        return f"falta{'n' if des > 1 else ''} {_plural(des, 'punto', 'puntos')}, " + \
            ("ambos deseables" if des == 2 else "todos deseables" if des > 2 else "deseable")
    if not des:
        return f"falta{'n' if imp > 1 else ''} {_plural(imp, 'punto', 'puntos')}, " + \
            ("ambos imprescindibles" if imp == 2 else "todos imprescindibles" if imp > 2 else "imprescindible")
    return (f"falta{'n' if total > 1 else ''} {_plural(total, 'punto', 'puntos')}: "
            f"{_plural(imp, 'imprescindible', 'imprescindibles')} y {_plural(des, 'deseable', 'deseables')}")


def _cambio(g: float) -> str:
    return f"subido {_n(g)}" if g > 0 else f"bajado {_n(-g)}" if g < 0 else "quedado igual"


def linea_en_llano(objetivo: dict, vueltas: list[dict]) -> str:
    """Una línea que se lee sin saber de qué se trata: cuánto cambió, en cuánto tiempo, y qué falta."""
    vs = versiones(objetivo, vueltas)
    k = len(vs) - 1
    n = len(objetivo["puntos"])
    v = vs[-1]
    if k == 0:
        a, b = v.medidas
        return (f"La versión de partida midió {a} y {b} de {n}, así que el ruido es de {_plural(margen_de_ruido(v), 'punto', 'puntos')}; "
                f"{_faltan(objetivo, v)}")
    antes = vs[k - 1]
    d = v.total - antes.total
    primera = (f"Subió de {_n(antes.total)} a {_n(v.total)} de {n}" if d > 0 else
               f"Bajó de {_n(antes.total)} a {_n(v.total)} de {n}" if d < 0 else f"Se quedó en {_n(v.total)} de {n}")
    texto = f"{primera} en {_plural(v.minutos, 'minuto', 'minutos')}"
    if k == 1:
        texto += (f"; la versión de partida había medido {' y '.join(str(m) for m in antes.medidas)}, "
                  f"con un ruido de {_plural(margen_de_ruido(antes), 'punto', 'puntos')}")
    else:
        ant = vs[k - 2]
        igual = f"en lo mismo" if abs(antes.minutos - v.minutos) < 0.05 else \
            f"en {_plural(antes.minutos, 'minuto', 'minutos')}"
        texto += f"; la vuelta anterior había {_cambio(antes.total - ant.total)} {igual}"
    return texto + f"; {_faltan(objetivo, v)}"


def _grafico(objetivo: dict, vs: list[Version]) -> str:
    n = len(objetivo["puntos"])
    ancho, alto, izq, der, arr, aba = 520, 290, 44, 16, 26, 58
    util = alto - arr - aba
    xs = [izq + (ancho - izq - der) * (i / (len(vs) - 1) if len(vs) > 1 else 0.5) for i in range(len(vs))]
    y = lambda valor: arr + util * (1 - valor / n)  # noqa: E731
    acumulado = []
    suma = 0.0
    for v in vs:
        suma += v.minutos
        acumulado.append(suma)
    tope_min = max(acumulado) or 1
    e = html.escape
    partes = [f'<svg class="grafico" viewBox="0 0 {ancho} {alto}" role="img" '
              f'aria-label="Puntaje por vuelta, de 0 a {n}, y esfuerzo acumulado en minutos">'
              f'<title>Puntaje por vuelta y esfuerzo acumulado</title>']
    for valor in sorted({0, n / 2, n}):
        partes.append(f'<line x1="{izq}" x2="{ancho - der}" y1="{y(valor):.1f}" y2="{y(valor):.1f}" '
                      f'stroke="var(--linea)" stroke-width="1"/>'
                      f'<text x="{izq - 6}" y="{y(valor) + 4:.1f}" text-anchor="end" font-size="11" '
                      f'fill="var(--tenue)">{_n(valor)}</text>')
    for v, x, acum in zip(vs, xs, acumulado):
        alto_barra = util * 0.4 * acum / tope_min
        partes.append(f'<rect class="esfuerzo-acumulado" x="{x - 15:.1f}" y="{arr + util - alto_barra:.1f}" '
                      f'width="30" height="{alto_barra:.1f}" fill="var(--barra)">'
                      f'<title>{e(v.nombre)}: {_n(acum)} minutos acumulados</title></rect>')
    puntos = " ".join(f"{x:.1f},{y(v.total):.1f}" for v, x in zip(vs, xs))
    partes.append(f'<polyline class="linea-puntaje" points="{puntos}" fill="none" stroke="var(--acento)" stroke-width="2.5"/>')
    for v, x, acum in zip(vs, xs, acumulado):
        partes.append(f'<circle class="punto-puntaje" cx="{x:.1f}" cy="{y(v.total):.1f}" r="5" fill="var(--acento)">'
                      f'<title>{e(v.nombre)}: {_n(v.total)} de {n}</title></circle>'
                      f'<text x="{x:.1f}" y="{y(v.total) - 10:.1f}" text-anchor="middle" font-size="12" '
                      f'font-weight="700" fill="var(--texto)">{_n(v.total)}</text>'
                      f'<text x="{x:.1f}" y="{alto - aba + 16}" text-anchor="middle" font-size="12" '
                      f'fill="var(--texto)">{"partida" if v.vuelta == 0 else f"vuelta {v.vuelta}"}</text>'
                      f'<text x="{x:.1f}" y="{alto - aba + 32}" text-anchor="middle" font-size="11" '
                      f'fill="var(--tenue)">{_n(acum)} min</text>')
    partes.append("</svg>")
    return "".join(partes)


def pagina_html(objetivo: dict, vueltas: list[dict], hasta: int | None = None) -> str:
    """La página de una vuelta: la línea en llano, el gráfico y la proyección con su marca naranja."""
    vueltas = _hasta(vueltas, hasta)
    vs = versiones(objetivo, vueltas)
    ultima = vueltas[-1]
    d = decidir(objetivo, vueltas, ultima["necesita_owner"], ultima["costo_proxima"])
    cambios = vs[1:]
    proyeccion = ""
    if cambios and d.decision != "parar":
        g = vs[-1].total - vs[-2].total
        efecto = (f"subiría {_plural(g, 'punto', 'puntos')}" if g > 0 else
                  f"bajaría {_plural(-g, 'punto', 'puntos')}" if g < 0 else "no cambiaría el puntaje")
        proyeccion = marcas.marca(f"Si la próxima vuelta rindiera lo mismo que la última, {efecto} en unos "
                                  f"{_plural(cambios[-1].minutos, 'minuto', 'minutos')} (es una proyección, no se puede saber)",
                                  tema="cuánto mejoraría la próxima vuelta")
    e = html.escape
    clase = _clase_de(objetivo)
    pendientes = [i for v in vs[-1:] for i in v.imprescindibles_pendientes + v.deseables_pendientes]
    detalle = ("<ul>" + "".join(f"<li>{e(i)} ({clase[i]})</li>" for i in pendientes) + "</ul>") if pendientes \
        else "<p>No falta ninguno.</p>"
    nombre = "Versión de partida" if vs[-1].vuelta == 0 else f"Vuelta {vs[-1].vuelta}"
    dicho = f"<h2>Qué decidió el agente</h2><p><strong>{e(ultima['decision'].capitalize())}.</strong> {e(ultima['motivo'])}.</p>"
    if ultima["decision"] != d.decision:  # lo registrado y lo que da la regla recalculada no son lo mismo: se ven las dos
        dicho += f"<h2>Qué da la regla recalculada</h2><p><strong>{e(d.decision.capitalize())}.</strong> {e(d.motivo)}.</p>"
    cuerpo = (f"<h1>{e(nombre)}</h1>"
              f'<p class="linea">{e(linea_en_llano(objetivo, vueltas))}.</p>'
              + (f'<p class="proyeccion">{proyeccion}</p>' if proyeccion else "")
              + f"<h2>Puntaje y esfuerzo, vuelta por vuelta</h2>{_grafico(objetivo, vs)}"
              '<p class="tenue">Línea: puntos cumplidos. Barras: minutos acumulados.</p>'
              f"{dicho}"
              f"<details><summary>Qué falta, punto por punto</summary>{detalle}</details>{MARCA_PAGINA}")
    return marcas.documento(f"{nombre}: lo que se mejoró", cuerpo)


def revisar_pagina(texto_html: str, n_versiones: int) -> list[str]:
    """Lo que le falta a la página de una vuelta: la línea, un punto por vuelta, el esfuerzo, la marca de la proyección."""
    raiz = marcas.arbol(texto_html)
    problemas = []
    if not any(n.texto() for n in marcas.con_clase(raiz, "linea")):
        problemas.append("falta la línea en llano")
    puntos = marcas.con_clase(raiz, "punto-puntaje")
    if len(puntos) != n_versiones:
        problemas.append(f"el gráfico tiene {len(puntos)} puntos de puntaje y hay {n_versiones} versiones medidas")
    barras = marcas.con_clase(raiz, "esfuerzo-acumulado")
    if len(barras) != n_versiones:
        problemas.append(f"el gráfico tiene {len(barras)} marcas de esfuerzo acumulado y hay {n_versiones} versiones medidas")
    for p in marcas.con_clase(raiz, "proyeccion"):
        if not any(n.attrs.get("data-marca") == "confirmar" for n in p.descendientes()):
            problemas.append("la proyección no lleva la marca naranja «elemento a confirmar»")
    return problemas + marcas.revisar(texto_html)


def _exigir_salida(salida: Path) -> None:
    """La página se escribe en un .html que no es un enlace simbólico y que no es el de otra cosa: sólo se reemplaza una página propia."""
    if salida.suffix.lower() != ".html":
        raise RegistroInvalido(f"la salida tiene que ser un archivo .html, no {salida.name!r}")
    if salida.is_symlink():
        raise RegistroInvalido(f"{salida} es un enlace simbólico: se escribiría en otro lugar")
    if salida.exists():
        if not salida.is_file():
            raise RegistroInvalido(f"{salida} existe y no es un archivo")
        if MARCA_PAGINA not in salida.read_bytes().decode("utf-8", errors="replace"):
            raise RegistroInvalido(f"{salida} ya existe y no es una página hecha por esta herramienta: no se pisa")


def pagina(ruta_registro: str | Path, salida: str | Path, hasta: int | None = None) -> list[Version]:
    objetivo, vueltas, _, _ = cargar(ruta_registro)
    salida = Path(salida)
    _exigir_salida(salida)
    texto = pagina_html(objetivo, vueltas, hasta)
    vs = versiones(objetivo, _hasta(vueltas, hasta))
    problemas = revisar_pagina(texto, len(vs))
    if problemas:
        raise RegistroInvalido("la página no cumple su forma: " + "; ".join(problemas))
    salida.write_text(texto, encoding="utf-8", newline="\n")
    return vs


# --- Firmable ----------------------------------------------------------------------

def firmable(estado: dict, verificadas: frozenset[str] = frozenset()) -> tuple[list[str], bool]:
    """Muestra cuáles de las cuatro cosas de «firmable» están y cuáles faltan, y el costo contra el tope.

    No frena: devuelve las líneas y si es firmable, y quien llama decide. Lo que no consta es lo que falta.
    `verificadas` son las claves del estado (`regla_de_mejora`, `costo`) que se calcularon de un registro; lo demás
    lo declara quien llama y se muestra como «declarado, no verificado».
    """
    estado = estado if isinstance(estado, dict) else {}
    lineas: list[str] = []
    faltan: list[str] = []
    declarado = " (declarado, no verificado)"

    def ver(listo: bool, si: str, no: str, falta: str, clave: str | None = None) -> None:
        lineas.append(si + (declarado if clave not in verificadas else "") if listo else no)
        if not listo:
            faltan.append(falta)

    mejora = estado.get("regla_de_mejora") if isinstance(estado.get("regla_de_mejora"), dict) else {}
    pend = mejora.get("imprescindibles_pendientes")
    cero = isinstance(pend, int) and not isinstance(pend, bool) and pend == 0
    ok = mejora.get("cumplida") is True and cero
    detalle = f" ({_limpio(mejora['detalle'])})" if _texto(mejora.get("detalle")) else ""
    ver(ok, "regla de mejora: cumplida, sin imprescindibles pendientes",
        (f"regla de mejora: no consta, {pend} imprescindibles pendientes{detalle}"
         if isinstance(pend, int) and not isinstance(pend, bool) and pend else f"regla de mejora: no consta{detalle}"),
        "regla de mejora", "regla_de_mejora")
    ver(estado.get("alineado_con_objetivo") is True, "alineado con el objetivo: consta",
        "alineado con el objetivo: no consta", "alineado con el objetivo")
    auto = estado.get("pruebas_automaticas") if isinstance(estado.get("pruebas_automaticas"), dict) else {}
    ver(auto.get("seguridad") is True, "revisión de seguridad: consta",
        "revisión de seguridad: no consta (hoy se hace a mano)", "revisión de seguridad")
    ux = auto.get("usabilidad") is True
    ver(ux, "revisión de usabilidad (ux-ui): hecha; la prueba con un agente que use la aplicación no existe en D4b",
        "revisión de usabilidad (ux-ui): no consta; la prueba con un agente que use la aplicación no existe en D4b",
        "revisión de usabilidad")
    ver(auto.get("objetivo") is True, "prueba automática del objetivo (validador): consta",
        "prueba automática del objetivo (validador): no consta", "prueba automática del objetivo")
    ver(estado.get("prueba_humana") is True, "prueba de una persona: consta",
        "prueba de una persona: no consta (falta la entrevista con quien va a usar el resultado)",
        "prueba de una persona")
    costo = estado.get("costo") if isinstance(estado.get("costo"), dict) else {}
    usado, tope = costo.get("usado"), costo.get("tope")
    u = f" {_limpio(costo['unidad'])}" if _texto(costo.get("unidad")) else ""
    if not _numero(tope):
        ver(False, "", "costo: no hay un tope declarado para compararlo", "tope de costo")
    elif not _numero(usado):
        ver(False, "", f"costo: no consta cuánto se usó (el tope es {_n(tope)}{u})", "costo")
    elif usado > tope:
        ver(False, "", f"costo: pasa el tope, {_n(usado)} de {_n(tope)}{u}", "costo dentro del tope")
    else:
        ver(True, f"costo: {_n(usado)} de {_n(tope)}{u}, dentro del tope", "", "", "costo")
    lineas.append("firmable: sí" if not faltan else "firmable: no. Falta: " + "; ".join(faltan))
    return lineas, not faltan


def estado_del_registro(filas: list[dict]) -> dict:
    """De un registro: la regla de mejora y el costo contra el tope. Lo demás lo trae quien llama."""
    objetivo, vueltas, cierre = partir(filas)
    problemas = verificar(filas)
    estado: dict[str, Any] = {}
    if len(vueltas) >= 2 and not any(problemas_fila(objetivo, f) for f in vueltas):
        vs = versiones(objetivo, vueltas)
        entregada = next((v for v in vs if cierre and v.vuelta == cierre["entregada"]), mejor_version(vs))
        pendientes = len(entregada.imprescindibles_pendientes)
        razon = "" if cierre and not problemas else \
            ("el registro no pasa la verificación" if problemas else "el registro no está cerrado")
        estado["regla_de_mejora"] = {"cumplida": bool(cierre) and not problemas,
                                     "imprescindibles_pendientes": pendientes, "detalle": razon}
        tope = objetivo["tope_costo"]
        if tope is not None:
            usos = [(f["uso_modelo"] or {}).get(tope["unidad"]) for f in vueltas]
            estado["costo"] = {"tope": tope["cantidad"], "unidad": tope["unidad"],
                               "usado": None if any(u is None for u in usos) else sum(usos)}
    else:
        estado["regla_de_mejora"] = {"cumplida": False, "imprescindibles_pendientes": None,
                                     "detalle": "el registro no tiene sus medidas completas"}
    return estado


def combinar_estado(a_mano: dict, calculado: dict) -> tuple[dict, list[str]]:
    """El estado que se evalúa: lo calculado del registro gana; si lo dicho a mano lo contradice, se avisa."""
    estado = dict(a_mano)
    avisos = []
    for clave, valor in calculado.items():
        previo = estado.get(clave)
        if clave in estado and (not isinstance(previo, dict)
                                or any(k in previo and previo[k] != v for k, v in valor.items() if k != "detalle")):
            avisos.append(f"aviso: el estado a mano dice {clave} = {json.dumps(previo)} y el registro da "
                          f"{json.dumps(valor)}: se toma lo que da el registro")
        estado[clave] = valor
    return estado, avisos


# --- Línea de comandos ----------------------------------------------------------------

def _decision_dicha(d: Decision) -> str:
    return f"decisión: {d.decision}\nmotivo: {d.motivo}\nmejor versión medida: {d.mejor}\nmargen de ruido: {_n(d.margen)}"


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="vueltas", description="Afinar por vueltas: regla, registro y página")
    sub = p.add_subparsers(dest="orden", required=True)

    def con_registro(s):
        s.add_argument("--registro", type=Path, required=True, help="archivo JSON-lines, fuera del repositorio")
        return s

    s = con_registro(sub.add_parser("registrar", help="agrega la fila de una vuelta"))
    s.add_argument("--objetivo", type=Path, help="el objetivo (JSON), sólo al crear el registro")
    s.add_argument("--cumplidos", required=True, help="ids de los puntos cumplidos, separados por coma (vacío: ninguno)")
    s.add_argument("--minutos", type=float, required=True)
    uso = s.add_mutually_exclusive_group()
    uso.add_argument("--tokens", type=float)
    uso.add_argument("--dolares", type=float)
    s.add_argument("--decision", choices=DECISIONES, required=True)
    s.add_argument("--motivo", required=True)
    s.add_argument("--necesita-owner")
    s.add_argument("--costo-proxima", type=float)
    s.add_argument("--respuesta-owner")
    s = con_registro(sub.add_parser("decidir", help="dice seguir, preguntar o parar, con el motivo"))
    s.add_argument("--necesita-owner", help="una decisión del owner o un saber que el agente no tiene")
    s.add_argument("--costo-proxima", type=float, help="lo que costaría la próxima vuelta (si no, se estima)")
    s.add_argument("--json", action="store_true")
    s = con_registro(sub.add_parser("responder", help="anota lo que contestó el owner a la última pregunta"))
    s.add_argument("--texto", required=True)
    s = con_registro(sub.add_parser("cerrar", help="cierra el registro: qué se entregó y si se aceptó"))
    s.add_argument("--entregada", type=int, required=True, help="la vuelta entregada (0: la de partida)")
    s.add_argument("--aceptado", choices=("si", "no"), required=True)
    s.add_argument("--aprobable-para-iniciar", action="store_true")
    s.add_argument("--duda-abierta", action="append", default=[])
    s.add_argument("--palabras-owner")
    s = con_registro(sub.add_parser("verificar", help="recalcula el registro; sale con 1 si no se respetó la regla"))
    s = con_registro(sub.add_parser("pagina", help="escribe la página HTML de una vuelta"))
    s.add_argument("--salida", type=Path, required=True)
    s.add_argument("--vuelta", type=int, help="hasta qué vuelta (por defecto, la última)")
    s = sub.add_parser("firmable", help="muestra qué está y qué falta para firmar; siempre sale con 0")
    s.add_argument("--estado", type=Path, help="JSON con regla_de_mejora, alineado_con_objetivo, pruebas_automaticas, "
                                              "prueba_humana y costo")
    s.add_argument("--registro", type=Path, help="completa la regla de mejora y el costo desde el registro")
    a = p.parse_args(argv)

    if a.orden == "firmable":  # muestra, no frena: nada de lo que falte o venga roto cambia la salida
        return _firmable_cli(a.estado, a.registro)
    try:
        return _ejecutar(a)
    except (OSError, ValueError, KeyError) as e:
        _decir(f"vueltas: {e}", sys.stderr)
        return 2
    except (OverflowError, RecursionError, TypeError) as e:
        _decir(f"vueltas: error inesperado ({type(e).__name__}: {e})", sys.stderr)
        return 1


def _firmable_cli(ruta_estado: Path | None, ruta_registro: Path | None) -> int:
    estado: dict = {}
    if ruta_estado:
        try:
            leido = leer_json(ruta_estado)
            if isinstance(leido, dict):
                estado = leido
            else:
                _decir("el estado no es un objeto: se toma como vacío")
        except ERRORES as e:
            _decir(f"no se pudo leer el estado ({e}): se toma como vacío")
    calculado: dict = {}
    if ruta_registro:
        try:
            calculado = estado_del_registro(leer_registro(ruta_registro))
        except ERRORES as e:
            _decir(f"no se pudo leer el registro ({e})")
    try:
        estado, avisos = combinar_estado(estado, calculado)
        for aviso in avisos:
            _decir(aviso)
        lineas, _ = firmable(estado, frozenset(calculado))
    except ERRORES as e:
        _decir(f"no se pudo evaluar el estado ({type(e).__name__}: {e})")
        lineas = ["firmable: no. Falta: que el estado se pueda evaluar"]
    _decir("\n".join(lineas))
    return 0


def _ejecutar(a: argparse.Namespace) -> int:
    if a.orden == "registrar":
        objetivo = leer_objetivo(a.objetivo) if a.objetivo else None
        usado = {"tokens": a.tokens} if a.tokens is not None else {"dolares": a.dolares} if a.dolares is not None else None
        fila = registrar(a.registro, cumplidos=[c.strip() for c in a.cumplidos.split(",") if c.strip()],
                         minutos=a.minutos, decision=a.decision, motivo=a.motivo, uso_modelo=usado,
                         necesita_owner=a.necesita_owner, costo_proxima=a.costo_proxima,
                         respuesta_owner=a.respuesta_owner, objetivo=objetivo)
        _decir(f"registrada la vuelta {fila['vuelta']}: {fila['puntaje']['total']} puntos, decisión {fila['decision']}")
        try:  # se relee lo escrito: una fila que quedó mal no se deja pasar
            obj, vueltas, _, _ = cargar(a.registro)
            regla = decidir(obj, vueltas, fila["necesita_owner"], fila["costo_proxima"])
        except ERRORES as e:
            _decir(f"vueltas: la fila se escribió pero el registro no pasa la verificación posterior: {e}", sys.stderr)
            return 3
        if regla.decision != fila["decision"]:
            _decir(f"aviso: la regla da «{regla.decision}», no «{fila['decision']}»: {regla.motivo}", sys.stderr)
    elif a.orden == "decidir":
        obj, vueltas, _, _ = cargar(a.registro)
        d = decidir(obj, vueltas, a.necesita_owner, a.costo_proxima)
        _decir(json.dumps(d.__dict__) if a.json else _decision_dicha(d))
    elif a.orden == "responder":
        responder(a.registro, a.texto)
        _decir("respuesta anotada")
    elif a.orden == "cerrar":
        cerrar(a.registro, entregada=a.entregada, aceptado=a.aceptado == "si",
               aprobable_para_iniciar=a.aprobable_para_iniciar, dudas_abiertas=a.duda_abierta,
               palabras_owner=a.palabras_owner)
        _decir("registro cerrado")
    elif a.orden == "verificar":
        try:
            problemas = verificar(leer_registro(a.registro))
        except RegistroInvalido as e:
            problemas = [str(e)]
        for problema in problemas:
            _decir(f"{a.registro}: {problema}")
        if not problemas:
            _decir(f"{a.registro}: se respetó la regla")
        return 1 if problemas else 0
    else:
        vs = pagina(a.registro, a.salida, a.vuelta)
        _decir(f"página escrita en {a.salida} ({len(vs)} versiones)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
