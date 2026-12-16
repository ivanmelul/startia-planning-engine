"""Entradas raras o armadas a propósito, y la regla de las formas equivalentes.

Dos reglas, que son las que se prueban:

1. Dos formas equivalentes de la misma entrada dan el mismo resultado
   (`afirmar_equivalentes`). Equivalente: el mismo texto con otra
   codificación, con BOM, con saltos de línea de Windows o de Mac viejo, con
   los acentos compuestos de otra forma; el mismo XML con entidades o con
   otro prefijo de espacio de nombres.
2. Una entrada hostil se rechaza con un error claro o se procesa; nunca
   rompe con otra excepción ni se cuelga (`afirmar_sin_caidas`).

Uso típico:

    from ingol_kits import variantes

    texto = "00:00:01 Ana: abrimos\\n00:01:00 Luis: cerramos\\n"
    variantes.afirmar_equivalentes(leer_turnos, variantes.de_texto(texto))
    variantes.afirmar_sin_caidas(leer_turnos, variantes.hostiles_de_texto(),
                                 errores_aceptados=(EntradaInvalida,))

Un filtro de seguridad se aplica sobre el contenido ya interpretado, no sobre
los bytes: `xml_con_entidades` arma la misma instrucción escrita con
entidades numéricas, que un filtro de bytes no reconoce y un lector de XML sí.
"""

from __future__ import annotations

import codecs
import io
import os
import re
import tempfile
import threading
import unicodedata
import zipfile
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping


def de_texto(texto: str) -> dict[str, bytes]:
    """El mismo texto en formas equivalentes. La primera ("utf-8") es la base."""
    lf = texto.replace("\r\n", "\n").replace("\r", "\n")
    formas: dict[str, bytes] = {
        "utf-8": lf.encode("utf-8"),
        "utf-8 con BOM": codecs.BOM_UTF8 + lf.encode("utf-8"),
        "utf-16 LE con BOM": codecs.BOM_UTF16_LE + lf.encode("utf-16-le"),
        "utf-16 BE con BOM": codecs.BOM_UTF16_BE + lf.encode("utf-16-be"),
        "saltos de Windows (CRLF)": lf.replace("\n", "\r\n").encode("utf-8"),
        "saltos de Mac viejo (CR)": lf.replace("\n", "\r").encode("utf-8"),
        "utf-8 con BOM y CRLF": codecs.BOM_UTF8 + lf.replace("\n", "\r\n").encode("utf-8"),
        "acentos descompuestos (NFD)": unicodedata.normalize("NFD", lf).encode("utf-8"),
    }
    if lf.endswith("\n"):
        formas["sin salto de línea final"] = lf.rstrip("\n").encode("utf-8")
    try:
        formas["cp1252 (Windows occidental)"] = lf.encode("cp1252")
    except UnicodeEncodeError:
        pass
    return formas


def hostiles_de_texto(tamano_enorme: int = 2_000_000) -> dict[str, bytes]:
    """Entradas de texto que no son las del ejemplo y no tienen que romper nada."""
    return {
        "vacío": b"",
        "sólo un BOM": codecs.BOM_UTF8,
        "sólo saltos de línea": b"\n\n\r\n\r",
        "sólo espacios": b"   \t  ",
        "una línea enorme": b"a" * tamano_enorme,
        "bytes nulos": b"abc\x00def\x00\n",
        "utf-8 inválido": b"\xff\xfe\xfa texto \xc3\x28",
        "binario": bytes(range(256)) * 4,
        "control y escape de terminal": b"\x1b[31mrojo\x1b[0m\x07\x08\n",
        "texto de derecha a izquierda": "\u202etxt.exe".encode("utf-8"),
    }


def con_basura(valor: str) -> dict[str, str]:
    """Un valor chico válido, estropeado de las formas que una validación de
    prefijo deja pasar. Todas se tienen que rechazar."""
    return {
        "basura al final": valor + "abc",
        "otro valor pegado": valor + valor,
        "salto de línea al final": valor + "\n",
        "salto de línea en el medio": valor[: len(valor) // 2] + "\n" + valor[len(valor) // 2:],
        "nulo al final": valor + "\x00",
        "punto y coma y más": valor + ";1",
        "vacío": "",
        "sólo espacios": "   ",
    }


def afirmar_rechazados(funcion: Callable[[Any], Any], entradas: Mapping[str, Any],
                       errores_aceptados: Iterable[type[BaseException]],
                       rechazo: Callable[[Any], bool] = lambda r: r is None) -> None:
    """Cada entrada se rechaza: lanza un error aceptado o devuelve algo que
    `rechazo` reconoce (por defecto, None)."""
    aceptados = tuple(errores_aceptados)
    if not aceptados:
        raise ValueError("hay que decir qué errores son un rechazo claro")
    aceptadas = []
    for nombre, entrada in entradas.items():
        try:
            r = funcion(entrada)
        except aceptados:
            continue
        except Exception as e:  # noqa: BLE001
            aceptadas.append(f"  {nombre} ({entrada!r}): lanzó {type(e).__name__}, que no es un rechazo claro")
            continue
        if not rechazo(r):
            aceptadas.append(f"  {nombre} ({entrada!r}): se aceptó como {r!r}")
    if aceptadas:
        raise AssertionError(f"{len(aceptadas)} entrada(s) que se tenían que rechazar:\n" + "\n".join(aceptadas))


def nombres_de_archivo_hostiles() -> list[str]:
    """Nombres que un usuario o un atacante pueden traer."""
    return [
        "../fuera.txt", "..\\fuera.txt", "/absoluto.txt", "C:\\absoluto.txt",
        "CON", "nul.txt", "COM1.log", "aux", "nombre.", "nombre ", "a:b",
        "a" * 300 + ".txt", "con\u202etxt.exe", "ünïcödé.txt", "", ".", "..",
        "con\nsalto.txt", "con\x00nulo.txt",
    ]


def con_entidades(palabra: str) -> dict[str, str]:
    """La misma palabra escrita con entidades numéricas de XML (equivalentes)."""
    formas = {"tal cual": palabra}
    if palabra:
        formas["primera letra decimal"] = f"&#{ord(palabra[0])};{palabra[1:]}"
        medio = len(palabra) // 2
        formas["letra del medio hexadecimal"] = (
            f"{palabra[:medio]}&#x{ord(palabra[medio]):X};{palabra[medio + 1:]}")
        formas["todas decimales"] = "".join(f"&#{ord(c)};" for c in palabra)
        formas["todas hexadecimales minúsculas"] = "".join(f"&#x{ord(c):x};" for c in palabra)
        formas["ceros a la izquierda"] = f"&#000{ord(palabra[0])};{palabra[1:]}"
    return formas


def con_otro_prefijo(xml: str, prefijo: str, nuevo: str) -> str:
    """El mismo XML con otro alias para un espacio de nombres (equivalente)."""
    xml = re.sub(rf"xmlns:{re.escape(prefijo)}=", f"xmlns:{nuevo}=", xml)
    return re.sub(rf"(</?){re.escape(prefijo)}:", rf"\g<1>{nuevo}:", xml).replace(
        f" {prefijo}:", f" {nuevo}:")


def zip_que_se_infla(destino: Path | str, miembro: str = "contenido.xml",
                     tamano: int = 200_000_000) -> Path:
    """Un zip chico (unos cientos de KB) que al descomprimir ocupa `tamano` bytes.

    Sirve para probar que un límite de carga mira el tamaño descomprimido y
    no sólo el del archivo subido (los .docx, .xlsx y .pptx son zips).
    """
    destino = Path(destino)
    with zipfile.ZipFile(destino, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        with z.open(miembro, "w", force_zip64=True) as f:
            bloque = b"\0" * 1_048_576
            restante = tamano
            while restante > 0:
                f.write(bloque[:min(restante, len(bloque))])
                restante -= len(bloque)
    return destino


def _llamar(funcion: Callable[..., Any], entrada: bytes, como_archivo: bool,
            sufijo: str) -> Any:
    if not como_archivo:
        return funcion(entrada)
    fd, ruta = tempfile.mkstemp(prefix="kit-variante-", suffix=sufijo)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(entrada)
        return funcion(Path(ruta))
    finally:
        try:
            os.remove(ruta)
        except OSError:
            pass


def afirmar_equivalentes(funcion: Callable[..., Any], formas: Mapping[str, bytes],
                         como_archivo: bool = False, sufijo: str = ".txt",
                         normalizar: Callable[[Any], Any] = lambda x: x) -> None:
    """Todas las formas dan el mismo resultado que la primera.

    `como_archivo=True` escribe cada forma en un archivo temporal y le pasa
    la ruta a `funcion`, para lectores que reciben un archivo.
    """
    nombres = list(formas)
    if not nombres:
        raise ValueError("no hay formas para comparar")
    base_nombre = nombres[0]
    base = normalizar(_llamar(funcion, formas[base_nombre], como_archivo, sufijo))
    distintas = []
    for nombre in nombres[1:]:
        try:
            obtenido = normalizar(_llamar(funcion, formas[nombre], como_archivo, sufijo))
        except Exception as e:  # noqa: BLE001
            distintas.append(f"  {nombre}: lanzó {type(e).__name__}: {e}")
            continue
        if obtenido != base:
            distintas.append(f"  {nombre}: {obtenido!r:.200}")
    if distintas:
        raise AssertionError(
            f"{len(distintas)} forma(s) equivalente(s) dan otro resultado que "
            f"\"{base_nombre}\" ({base!r:.200}):\n" + "\n".join(distintas))


def afirmar_sin_caidas(funcion: Callable[..., Any], entradas: Mapping[str, Any],
                       errores_aceptados: Iterable[type[BaseException]],
                       como_archivo: bool = False, sufijo: str = ".txt",
                       tiempo_max: float = 10.0) -> None:
    """Cada entrada hostil se procesa o se rechaza con un error aceptado, a tiempo.

    `errores_aceptados` es obligatorio y conviene que sea el error propio del
    proyecto para una entrada inválida, no ValueError: UnicodeDecodeError y
    JSONDecodeError son ValueError, y aceptarlos esconde justo la caída que se
    busca.
    """
    aceptados = tuple(errores_aceptados)
    if not aceptados:
        raise ValueError("hay que decir qué errores son un rechazo claro")
    malas = []
    for nombre, entrada in entradas.items():
        salida: dict[str, BaseException | None] = {"error": None}

        def correr() -> None:
            try:
                if isinstance(entrada, (bytes, bytearray)):
                    _llamar(funcion, bytes(entrada), como_archivo, sufijo)
                else:
                    funcion(entrada)
            except BaseException as e:  # noqa: BLE001
                salida["error"] = e

        hilo = threading.Thread(target=correr, daemon=True)
        hilo.start()
        hilo.join(tiempo_max)
        if hilo.is_alive():
            malas.append(f"  {nombre}: no terminó en {tiempo_max} s")
            continue
        error = salida["error"]
        if error is not None and not isinstance(error, aceptados):
            malas.append(f"  {nombre}: {type(error).__name__}: {error}")
    if malas:
        raise AssertionError(
            f"{len(malas)} entrada(s) hostil(es) rompen con un error no esperado "
            f"(aceptados: {[e.__name__ for e in aceptados]}):\n" + "\n".join(malas))


def docx_minimo(cuerpo_xml: str) -> bytes:
    """Un paquete Office mínimo (zip) con `cuerpo_xml` como documento principal.

    Para armar documentos de prueba sin depender de ninguna librería.
    """
    tipos = ('<?xml version="1.0" encoding="UTF-8"?>'
             '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
             '<Default Extension="xml" ContentType="application/xml"/>'
             '<Override PartName="/word/document.xml" ContentType="application/'
             'vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/'
            '2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", tipos)
        z.writestr("_rels/.rels", rels)
        z.writestr("word/document.xml", cuerpo_xml)
    return salida.getvalue()
