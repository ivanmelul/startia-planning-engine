"""Forzar que dos operaciones se intercalen en cada orden, sin depender de la suerte.

Uso típico, en una prueba:

    from ingol_kits import intercalar

    def preparar(carpeta):
        pass                                          # carpeta vacía

    def guardar_a(carpeta):
        return Almacen(carpeta).guardar({"cliente": "A"})

    def guardar_b(carpeta):
        return Almacen(carpeta).guardar({"cliente": "B"})

    def verificar(carpeta, a, b):                     # a y b: lo que devolvió cada una
        assert a.valor != b.valor, "los dos guardados recibieron el mismo identificador"
        assert len(Almacen(carpeta).listar()) == 2, "se perdió un guardado"

    intercalar.afirmar_sin_problemas(
        intercalar.explorar(preparar, guardar_a, guardar_b, verificar))

Cómo funciona: cada operación corre en su propio hilo, pero sólo uno avanza
por vez. Los puntos donde se puede cambiar de hilo son las operaciones de
archivos bajo la carpeta (leer, listar, mirar si existe, escribir, cerrar,
reemplazar, borrar). Primero se corre A entera y después B, para contar sus
puntos. Después se prueban todos los órdenes con uno o dos cambios de hilo:
A hace i pasos, B hace todo, A termina; A hace i, B hace j, A termina, B
termina; y lo mismo empezando por B. Cada orden arranca de una carpeta nueva.

Si el hilo que tiene el turno no llega a su próximo punto en `espera`
segundos (está bloqueado en un lock real que tiene el otro), el turno pasa al
otro: una exclusión real es justamente lo correcto, y la herramienta no la
cuenta como problema.

Para "dos procesos" (la interfaz y la línea de comandos sobre la misma
carpeta) se usan dos instancias independientes del componente, una por hilo,
sin compartir nada en memoria: la reserva entre ellas tiene que estar en el
disco, que es lo que pasa entre dos procesos.
"""

from __future__ import annotations

import gc
import shutil
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable

from ._instrumento import Operacion, vigilar

A, B = "a", "b"


@dataclass(frozen=True)
class Salida:
    valor: Any = None
    error: BaseException | None = None


@dataclass(frozen=True)
class Resultado:
    orden: tuple[tuple[str, int | None], ...]
    problema: str | None
    bloqueos: int


class _Planificador:
    def __init__(self, plan: Iterable[tuple[str, int | None]], espera: float) -> None:
        self.plan = list(plan)
        self.espera = espera
        self.cond = threading.Condition()
        self.seg = 0
        self.hechos = 0
        self.terminados: set[str] = set()
        self.progreso = 0
        self.pasos = {A: 0, B: 0}
        self.bloqueos = 0

    def _turno(self) -> str | None:
        while self.seg < len(self.plan) and self.plan[self.seg][0] in self.terminados:
            self.seg += 1
            self.hechos = 0
        return self.plan[self.seg][0] if self.seg < len(self.plan) else None

    def _avanzar(self) -> None:
        self.seg += 1
        self.hechos = 0
        self.cond.notify_all()

    def esperar_turno(self, nombre: str, consumir: bool) -> None:
        with self.cond:
            while True:
                turno = self._turno()
                if turno is None:
                    break
                if turno == nombre:
                    cupo = self.plan[self.seg][1]
                    if consumir and cupo is not None and self.hechos >= cupo:
                        self._avanzar()
                        continue
                    break
                antes = self.progreso
                if not self.cond.wait(timeout=self.espera) and self.progreso == antes:
                    # El que tiene el turno no avanza: está bloqueado en algo
                    # que no vemos (un lock real). Le pasamos el turno a este.
                    self.bloqueos += 1
                    self._avanzar()
            if consumir:
                self.hechos += 1
                self.pasos[nombre] += 1
            self.progreso += 1
            self.cond.notify_all()

    def termino(self, nombre: str) -> None:
        with self.cond:
            self.terminados.add(nombre)
            self.progreso += 1
            self.cond.notify_all()


def _carpeta_nueva() -> Path:
    return Path(tempfile.mkdtemp(prefix="kit-intercalar-"))


def _borrar(carpeta: Path) -> None:
    gc.collect()
    shutil.rmtree(carpeta, ignore_errors=True)


def _correr(preparar: Callable[[Path], Any], op_a: Callable[[Path], Any],
            op_b: Callable[[Path], Any], plan: list[tuple[str, int | None]],
            espera: float, carpeta: Path) -> tuple[Salida, Salida, _Planificador]:
    planificador = _Planificador(plan, espera)
    nombres = {}
    salidas: dict[str, Salida] = {}

    def gancho(op: Operacion) -> Any:
        planificador.esperar_turno(nombres[threading.get_ident()], consumir=True)
        return op.hacer()

    def trabajador(nombre: str, op: Callable[[Path], Any]) -> None:
        nombres[threading.get_ident()] = nombre
        planificador.esperar_turno(nombre, consumir=False)
        try:
            salidas[nombre] = Salida(valor=op(carpeta))
        except BaseException as e:  # noqa: BLE001 - se informa, no se pierde
            salidas[nombre] = Salida(error=e)
        finally:
            planificador.termino(nombre)

    preparar(carpeta)
    hilos = [threading.Thread(target=trabajador, args=(A, op_a), name="kit-a", daemon=True),
             threading.Thread(target=trabajador, args=(B, op_b), name="kit-b", daemon=True)]
    with vigilar(carpeta, gancho, hilos=lambda: threading.get_ident() in nombres):
        for h in hilos:
            h.start()
        for h in hilos:
            h.join(timeout=60)
        if any(h.is_alive() for h in hilos):
            raise AssertionError(f"el orden {plan} no terminó en 60 s: posible bloqueo mutuo")
    return salidas[A], salidas[B], planificador


def contar_pasos(preparar: Callable[[Path], Any], op_a: Callable[[Path], Any],
                 op_b: Callable[[Path], Any], espera: float = 0.5) -> tuple[int, int]:
    """Corre A entera y después B; devuelve cuántos puntos tiene cada una."""
    carpeta = _carpeta_nueva()
    try:
        _, _, p = _correr(preparar, op_a, op_b, [(A, None), (B, None)], espera, carpeta)
        return p.pasos[A], p.pasos[B]
    finally:
        _borrar(carpeta)


def ordenes(pasos_a: int, pasos_b: int, max_cambios: int = 2) -> list[list[tuple[str, int | None]]]:
    """Los órdenes a probar: uno o dos cambios de hilo, empezando por cada uno."""
    planes: list[list[tuple[str, int | None]]] = []
    for primero, segundo, n1, n2 in ((A, B, pasos_a, pasos_b), (B, A, pasos_b, pasos_a)):
        for i in range(n1):
            planes.append([(primero, i), (segundo, None), (primero, None)])
        if max_cambios >= 2:
            for i in range(1, n1):
                for j in range(1, n2):
                    planes.append([(primero, i), (segundo, j), (primero, None), (segundo, None)])
    return planes


def explorar(preparar: Callable[[Path], Any], op_a: Callable[[Path], Any],
             op_b: Callable[[Path], Any], verificar: Callable[[Path, Salida, Salida], Any],
             max_cambios: int = 2, espera: float = 0.5) -> list[Resultado]:
    """Prueba cada orden y devuelve un resultado por orden."""
    pasos_a, pasos_b = contar_pasos(preparar, op_a, op_b, espera)
    if pasos_a == 0 or pasos_b == 0:
        raise AssertionError(f"una de las operaciones no toca la carpeta (A: {pasos_a}, "
                             f"B: {pasos_b} pasos): no hay nada que intercalar")
    resultados = []
    for plan in ordenes(pasos_a, pasos_b, max_cambios):
        carpeta = _carpeta_nueva()
        try:
            a, b, p = _correr(preparar, op_a, op_b, plan, espera, carpeta)
            problema = None
            try:
                verificar(carpeta, a, b)
            except Exception as e:  # noqa: BLE001
                problema = f"{type(e).__name__}: {e}"
            resultados.append(Resultado(tuple(plan), problema, p.bloqueos))
        finally:
            _borrar(carpeta)
    return resultados


def afirmar_sin_fuga(funcion: Callable[[Any], Any], entrada_a: Any, entrada_b: Any,
                     marca_de_a: str | None = None) -> None:
    """Nada de una llamada se filtra a otra por estado compartido en memoria.

    Llama con A, guarda una copia profunda del resultado, llama con B. Falla
    si el resultado de A cambió (comparten un objeto: un valor por defecto
    que se modifica, una lista de módulo que se devuelve) o si el resultado
    de B contiene `marca_de_a` (un texto que sólo está en A).
    """
    import copy
    primero = funcion(entrada_a)
    copia = copy.deepcopy(primero)
    segundo = funcion(entrada_b)
    problemas = []
    if primero != copia:
        problemas.append("el resultado de la primera llamada cambió después de la segunda: "
                         "las dos comparten un objeto")
    if marca_de_a is not None and marca_de_a in repr(segundo):
        problemas.append(f"el resultado de la segunda llamada contiene {marca_de_a!r}, que sólo estaba en la primera")
    if problemas:
        raise AssertionError("; ".join(problemas))


def afirmar_nombres_distintos(generar: Callable[[], Any], veces: int = 2) -> None:
    """Dos nombres generados "en el mismo instante" son distintos.

    Congela el reloj (time.time, time.time_ns, monotonic, perf_counter y
    datetime.now) y llama a `generar` varias veces: un nombre armado con la
    hora o un contador por proceso se repite.
    """
    import datetime as _dt
    import time as _time
    from unittest import mock

    fijo = _dt.datetime(2026, 1, 1, 12, 0, 0)

    class _Congelado(_dt.datetime):
        @classmethod
        def now(cls, tz=None):  # noqa: ANN001, ANN206
            return fijo if tz is None else fijo.replace(tzinfo=tz)

    with mock.patch.object(_time, "time", return_value=1_767_268_800.0), \
            mock.patch.object(_time, "time_ns", return_value=1_767_268_800_000_000_000), \
            mock.patch.object(_time, "monotonic", return_value=1.0), \
            mock.patch.object(_time, "monotonic_ns", return_value=1), \
            mock.patch.object(_time, "perf_counter", return_value=1.0), \
            mock.patch.object(_time, "perf_counter_ns", return_value=1), \
            mock.patch.object(_dt, "datetime", _Congelado):
        nombres = [generar() for _ in range(veces)]
    if len(set(map(str, nombres))) != len(nombres):
        raise AssertionError(f"con el reloj fijo se generó el mismo nombre: {nombres}")


def _describir(orden: tuple[tuple[str, int | None], ...]) -> str:
    partes = []
    for nombre, cupo in orden:
        partes.append(f"{nombre.upper()} {'hasta el final' if cupo is None else f'{cupo} paso(s)'}")
    return ", ".join(partes)


def afirmar_sin_problemas(resultados: Iterable[Resultado]) -> None:
    malos = [r for r in resultados if r.problema is not None]
    if malos:
        lineas = [f"{len(malos)} orden(es) dejan el estado roto:"]
        for r in malos:
            lineas.append(f"  {_describir(r.orden)}: {r.problema}")
        raise AssertionError("\n".join(lineas))
