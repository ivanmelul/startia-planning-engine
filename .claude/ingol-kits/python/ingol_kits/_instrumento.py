"""Intercepta las operaciones de archivos de un proceso Python.

Es la base común de `fallas` y `intercalar`: cada operación sobre una ruta
bajo la carpeta vigilada pasa por un gancho antes de ejecutarse. El gancho
puede dejarla correr (llamando a `op.hacer()`), demorarla o reemplazarla por
una falla.

Qué se ve:
- abrir un archivo (open, io.open y Path.open/write_text/write_bytes, que
  usan io.open), para leer o para escribir; el cierre de un archivo abierto
  para escribir;
- os.open (la apertura de bajo nivel que usan tempfile y las reservas
  exclusivas);
- reemplazar, renombrar, borrar, borrar un árbol, crear carpetas;
- leer el estado: listar, scandir, stat, exists, isfile, isdir, getsize.

Qué no se ve (límites conocidos): nombres importados con
`from os import replace` o `from os.path import exists` antes de entrar al
contexto; el cierre de archivos abiertos por os.open o por tempfile; código
nativo que escribe sin pasar por Python; otros procesos.
"""

from __future__ import annotations

import builtins
import contextlib
import io
import os
import shutil
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterator

ESCRITURAS = frozenset(
    {"abrir_escritura", "cerrar", "abrir_bajo_escritura", "reemplazar", "renombrar",
     "borrar", "borrar_arbol", "crear_carpeta"}
)
LECTURAS = frozenset({"abrir_lectura", "abrir_bajo_lectura", "listar", "estado"})


@dataclass
class Operacion:
    """Una operación interceptada, antes de ejecutarse."""

    tipo: str
    ruta: str
    hacer: Callable[[], Any]
    archivo: Any = field(default=None, repr=False)  # el archivo real, en "cerrar"
    hilo: str = ""

    @property
    def escribe(self) -> bool:
        return self.tipo in ESCRITURAS


_local = threading.local()


def _ruta(valor: Any) -> str | None:
    if isinstance(valor, int):
        return None
    try:
        return os.path.abspath(os.fspath(valor))
    except TypeError:
        return None


def _bajo(ruta: str | None, raiz: str) -> bool:
    if ruta is None:
        return False
    ruta_n = os.path.normcase(ruta)
    raiz_n = os.path.normcase(raiz)
    return ruta_n == raiz_n or ruta_n.startswith(raiz_n.rstrip("\\/") + os.sep)


class _ArchivoVigilado:
    """Un archivo abierto para escribir: su cierre también es una frontera."""

    def __init__(self, real: Any, ruta: str, vigia: "_Vigia") -> None:
        self._real = real
        self._ruta = ruta
        self._vigia = vigia
        self._cerrado = False

    def __getattr__(self, nombre: str) -> Any:
        return getattr(self._real, nombre)

    def __iter__(self) -> Iterator[Any]:
        return iter(self._real)

    def __enter__(self) -> "_ArchivoVigilado":
        return self

    def __exit__(self, *exc: Any) -> bool:
        self.close()
        return False

    def close(self) -> None:
        if self._cerrado:
            return
        self._cerrado = True
        self._vigia.pasar("cerrar", self._ruta, self._real.close, archivo=self._real)

    @property
    def closed(self) -> bool:
        return self._real.closed


class _Vigia:
    def __init__(self, raiz: str, gancho: Callable[[Operacion], Any],
                 hilos: Callable[[], bool]) -> None:
        self.raiz = raiz
        self.gancho = gancho
        self.hilos = hilos

    def pasar(self, tipo: str, ruta: str | None, hacer: Callable[[], Any],
              archivo: Any = None) -> Any:
        if getattr(_local, "adentro", False) or not _bajo(ruta, self.raiz) or not self.hilos():
            return hacer()
        op = Operacion(tipo, ruta or "", hacer, archivo, threading.current_thread().name)
        # El gancho y la operación real corren sin vigilancia: lo que hagan
        # por dentro (un stat, el cierre real) no es otra frontera.
        _local.adentro = True
        try:
            return self.gancho(op)
        finally:
            _local.adentro = False


def _modo_escribe(modo: str) -> bool:
    return any(c in modo for c in "wax+")


@contextlib.contextmanager
def vigilar(raiz: os.PathLike[str] | str, gancho: Callable[[Operacion], Any],
            hilos: Callable[[], bool] = lambda: True) -> Iterator[None]:
    """Mientras dura el contexto, cada operación bajo `raiz` pasa por `gancho`.

    `gancho(op)` tiene que devolver lo que devuelve `op.hacer()` (o lanzar).
    `hilos()` decide, en el hilo que hace la operación, si se vigila.
    """
    vigia = _Vigia(os.path.abspath(os.fspath(raiz)), gancho, hilos)
    reales: dict[tuple[Any, str], Any] = {}

    def parchar(modulo: Any, nombre: str, nuevo: Any) -> None:
        reales[(modulo, nombre)] = getattr(modulo, nombre)
        setattr(modulo, nombre, nuevo)

    real_open = builtins.open

    def open_vigilado(file: Any, mode: str = "r", *args: Any, **kwargs: Any) -> Any:
        ruta = _ruta(file)
        hacer = lambda: real_open(file, mode, *args, **kwargs)  # noqa: E731
        if _modo_escribe(mode):
            real = vigia.pasar("abrir_escritura", ruta, hacer)
            if _bajo(ruta, vigia.raiz) and vigia.hilos() and not getattr(_local, "adentro", False):
                return _ArchivoVigilado(real, ruta or "", vigia)
            return real
        return vigia.pasar("abrir_lectura", ruta, hacer)

    real_os_open = os.open

    def os_open_vigilado(path: Any, flags: int, *args: Any, **kwargs: Any) -> int:
        escribe = bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT))
        tipo = "abrir_bajo_escritura" if escribe else "abrir_bajo_lectura"
        return vigia.pasar(tipo, _ruta(path), lambda: real_os_open(path, flags, *args, **kwargs))

    def envolver(modulo: Any, nombre: str, tipo: str, cual: int = 0) -> None:
        real = getattr(modulo, nombre)

        def vigilado(*args: Any, **kwargs: Any) -> Any:
            ruta = _ruta(args[cual]) if len(args) > cual else None
            if ruta is None and cual == 0 and not args and nombre in ("listdir", "scandir"):
                ruta = os.path.abspath(".")
            return vigia.pasar(tipo, ruta, lambda: real(*args, **kwargs))

        parchar(modulo, nombre, vigilado)

    parchar(builtins, "open", open_vigilado)
    parchar(io, "open", open_vigilado)
    parchar(os, "open", os_open_vigilado)
    envolver(os, "replace", "reemplazar", 1)
    envolver(os, "rename", "renombrar", 1)
    envolver(os, "remove", "borrar")
    envolver(os, "unlink", "borrar")
    envolver(os, "rmdir", "borrar")
    envolver(shutil, "rmtree", "borrar_arbol")
    envolver(os, "mkdir", "crear_carpeta")
    envolver(os, "makedirs", "crear_carpeta")
    envolver(os, "listdir", "listar")
    envolver(os, "scandir", "listar")
    envolver(os, "stat", "estado")
    envolver(os.path, "exists", "estado")
    envolver(os.path, "isfile", "estado")
    envolver(os.path, "isdir", "estado")
    envolver(os.path, "getsize", "estado")
    try:
        yield
    finally:
        for (modulo, nombre), real in reversed(list(reales.items())):
            setattr(modulo, nombre, real)


def dejar_a_medias(op: Operacion) -> None:
    """En un "cerrar": cierra el archivo dejando sólo la primera mitad escrita.

    Se llama desde un gancho, donde nada está vigilado.
    """
    if op.archivo is not None and not op.archivo.closed:
        op.hacer()
    with contextlib.suppress(OSError):
        tamano = os.stat(op.ruta).st_size
        with io.FileIO(op.ruta, "r+") as f:
            f.truncate(tamano // 2)
