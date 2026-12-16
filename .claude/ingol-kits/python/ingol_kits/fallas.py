"""Cortar una operación en cada una de sus fronteras de escritura.

Uso típico, en una prueba:

    from ingol_kits import fallas

    def preparar(carpeta):            # estado inicial, en una carpeta nueva
        Almacen(carpeta).guardar({"nombre": "existente"})

    def operacion(carpeta):           # lo que se corta
        Almacen(carpeta).guardar({"nombre": "nuevo"})

    def verificar(carpeta):           # lo que tiene que valer siempre
        registros = Almacen(carpeta).listar()      # no puede romperse
        assert {"nombre": "existente"} in registros  # lo de antes sigue

    fallas.afirmar_sin_problemas(
        fallas.cortar_en_cada_frontera(preparar, operacion, verificar))

Cómo funciona: corre la operación una vez para contar sus fronteras de
escritura (abrir para escribir, cerrar, reemplazar, renombrar, borrar, crear
carpetas) bajo la carpeta. Después, por cada frontera y cada modo, arranca de
una carpeta nueva, corre la operación cortándola en esa frontera y llama a
`verificar`. Un `verificar` que lanza cualquier excepción es un problema.

Modos:
- "error": la frontera lanza OSError (disco lleno). El código bajo prueba
  puede atraparlo y deshacer; se prueba si lo deshace bien.
- "corte": la frontera lanza CorteSimulado, que no es Exception: saltea los
  `except Exception` como lo haría un proceso que muere. Los `finally` sí
  corren (en un proceso muerto no correrían): el corte es una aproximación.
En una frontera "cerrar", los dos modos dejan el archivo escrito a medias.
"""

from __future__ import annotations

import errno
import gc
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable

from ._instrumento import Operacion, dejar_a_medias, vigilar

MODOS = ("error", "corte")


class FallaInyectada(OSError):
    """La falla que pone la herramienta; parece un disco lleno."""


class CorteSimulado(BaseException):
    """Un proceso que muere: no lo atrapa un `except Exception`."""


@dataclass(frozen=True)
class Frontera:
    numero: int
    tipo: str
    ruta: str


@dataclass(frozen=True)
class Resultado:
    frontera: Frontera
    modo: str
    alcanzada: bool
    problema: str | None


def _carpeta_nueva() -> Path:
    return Path(tempfile.mkdtemp(prefix="kit-fallas-"))


def _borrar(carpeta: Path) -> None:
    gc.collect()  # cierra archivos que un corte dejó abiertos (Windows no borra abiertos)
    shutil.rmtree(carpeta, ignore_errors=True)


def contar_fronteras(preparar: Callable[[Path], Any],
                     operacion: Callable[[Path], Any]) -> list[Frontera]:
    """Corre la operación una vez, sin cortar, y devuelve sus fronteras de escritura."""
    carpeta = _carpeta_nueva()
    vistas: list[Frontera] = []

    def gancho(op: Operacion) -> Any:
        if op.escribe:
            vistas.append(Frontera(len(vistas) + 1, op.tipo, op.ruta))
        return op.hacer()

    try:
        preparar(carpeta)
        with vigilar(carpeta, gancho):
            operacion(carpeta)
    finally:
        _borrar(carpeta)
    return vistas


def cortar_en_cada_frontera(preparar: Callable[[Path], Any],
                            operacion: Callable[[Path], Any],
                            verificar: Callable[[Path], Any],
                            modos: Iterable[str] = MODOS) -> list[Resultado]:
    """Corta `operacion` en cada frontera de escritura, con cada modo, y verifica."""
    modos = tuple(modos)
    for modo in modos:
        if modo not in MODOS:
            raise ValueError(f"modo desconocido: {modo!r} (válidos: {MODOS})")
    fronteras = contar_fronteras(preparar, operacion)
    if not fronteras:
        raise AssertionError("la operación no escribe nada bajo la carpeta: no hay dónde cortar")
    resultados = []
    for frontera in fronteras:
        for modo in modos:
            resultados.append(_cortar_una(preparar, operacion, verificar, frontera, modo))
    return resultados


def _cortar_una(preparar: Callable[[Path], Any], operacion: Callable[[Path], Any],
                verificar: Callable[[Path], Any], frontera: Frontera, modo: str) -> Resultado:
    carpeta = _carpeta_nueva()
    cuenta = 0
    alcanzada = False

    def gancho(op: Operacion) -> Any:
        nonlocal cuenta, alcanzada
        if not op.escribe:
            return op.hacer()
        cuenta += 1
        if cuenta != frontera.numero:
            return op.hacer()
        alcanzada = True
        if op.tipo == "cerrar":
            dejar_a_medias(op)
        falla: BaseException
        if modo == "error":
            falla = FallaInyectada(errno.ENOSPC, f"falla inyectada en {op.tipo}", op.ruta)
        else:
            falla = CorteSimulado(f"corte simulado en {op.tipo} de {op.ruta}")
        raise falla

    try:
        preparar(carpeta)
        with vigilar(carpeta, gancho):
            try:
                operacion(carpeta)
            except (Exception, CorteSimulado):
                pass  # la operación puede fallar; lo que importa es el estado que deja
        problema = None
        try:
            verificar(carpeta)
        except Exception as e:  # noqa: BLE001 - cualquier excepción es un problema
            problema = f"{type(e).__name__}: {e}"
        if not alcanzada:
            problema = (problema + "; " if problema else "") + "no se llegó a esta frontera al repetir"
        return Resultado(frontera, modo, alcanzada, problema)
    finally:
        _borrar(carpeta)


def problemas(resultados: Iterable[Resultado]) -> list[Resultado]:
    return [r for r in resultados if r.problema is not None]


def afirmar_sin_problemas(resultados: Iterable[Resultado]) -> None:
    """Lanza AssertionError con una línea por cada corte que dejó un estado roto."""
    malos = problemas(resultados)
    if malos:
        lineas = [f"{len(malos)} corte(s) dejan el estado roto:"]
        for r in malos:
            nombre = Path(r.frontera.ruta).name
            lineas.append(f"  frontera {r.frontera.numero} ({r.frontera.tipo} {nombre}), "
                          f"modo {r.modo}: {r.problema}")
        raise AssertionError("\n".join(lineas))
