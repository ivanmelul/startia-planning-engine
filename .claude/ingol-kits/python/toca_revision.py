"""Dice si toca una revisión de arquitectura del sistema completo.

    python toca_revision.py [--repo CARPETA] [--registro ARCHIVO | --desde COMMIT]
                            [--umbral 10] [--zonas ARCHIVO] [--json] [--falla-si-toca]

Toca cuando, desde la última revisión de arquitectura:
- se integraron `--umbral` cambios o más (commits de primer padre en HEAD), o
- algún cambio tocó una zona sensible: cómo se guardan los datos, trabajos
  que corren a la vez, archivos que trae el usuario, gasto, credenciales.

La última revisión sale del registro de hallazgos (la última corrida de tipo
"arquitectura") o de `--desde`. Si no hay ninguna, toca. `--registro` puede
ser una carpeta (`docs/hallazgos/`, un registro por trabajo): entonces vale la
corrida de arquitectura de fecha más reciente entre todos sus registros; si dos
tienen la misma fecha, la del archivo que va después por nombre, y dentro de un
archivo, la que va después en la lista.

Las zonas sensibles son patrones de ruta (uno por línea, sin distinguir
mayúsculas); el proyecto las ajusta en `docs/hallazgos/zonas-sensibles.txt` o con
`--zonas`. Sin archivo, se usan las de `ZONAS_POR_DEFECTO`.

Por defecto sale siempre con 0 y lo dice en texto; con `--falla-si-toca`
sale con 3 cuando toca, para usarlo en una verificación.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import subprocess
import sys
from pathlib import Path

ZONAS_POR_DEFECTO = [
    "*store*", "*storage*", "*persist*", "*database*", "*/db/*", "*migration*", "*repositor*",
    "*lock*", "*queue*", "*job*", "*worker*", "*thread*", "*concurr*", "*async*", "*schedul*",
    "*upload*", "*import*", "*parser*", "*parse*", "*reader*", "*template*",
    "*billing*", "*payment*", "*pago*", "*cost*", "*gasto*", "*price*", "*precio*",
    "*auth*", "*secret*", "*credential*", "*token*", "*permission*", "*session*",
]


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True,
                          text=True, encoding="utf-8").stdout.strip()


def _corridas_de_arquitectura(registro: Path) -> list[dict]:
    from validar_hallazgos import leer
    try:
        datos = leer(registro)
    except (OSError, ValueError) as e:
        raise SystemExit(f"{registro}: no se pudo leer: {e}") from e
    if not isinstance(datos, dict):
        raise SystemExit(f"{registro}: es un informe, no un registro con corridas")
    return [c for c in datos.get("corridas", [])
            if isinstance(c, dict) and c.get("tipo") == "arquitectura"]


def ultima_revision(registro: Path) -> str | None:
    sys.path.insert(0, str(Path(__file__).parent))
    if not registro.is_dir():
        corridas = _corridas_de_arquitectura(registro)
        return corridas[-1]["commit"] if corridas else None
    from validar_hallazgos import archivos_de_carpeta
    candidatas = []
    for n, archivo in enumerate(archivos_de_carpeta(registro)):
        if archivo.is_symlink() or not archivo.is_file():
            raise SystemExit(f"{archivo}: no es un archivo común (un enlace o una carpeta no se lee)")
        for m, c in enumerate(_corridas_de_arquitectura(archivo)):
            fecha = c.get("fecha") if isinstance(c.get("fecha"), str) else ""
            candidatas.append((fecha, n, m, c["commit"]))
    return max(candidatas)[3] if candidatas else None


def leer_zonas(repo: Path, archivo: Path | None) -> list[str]:
    candidato = archivo or repo / "docs" / "hallazgos" / "zonas-sensibles.txt"
    if candidato.is_file():
        lineas = candidato.read_text(encoding="utf-8").splitlines()
        return [l.strip().lower() for l in lineas if l.strip() and not l.lstrip().startswith("#")]
    if archivo is not None:
        raise SystemExit(f"no existe el archivo de zonas {archivo}")
    return ZONAS_POR_DEFECTO


def evaluar(repo: Path, desde: str | None, umbral: int, zonas: list[str]) -> dict:
    if desde is None:
        return {"toca": True, "motivo": "nunca se hizo una revisión de arquitectura",
                "desde": None, "cambios": None, "sensibles": []}
    cambios = int(_git(repo, "rev-list", "--count", "--first-parent", f"{desde}..HEAD"))
    archivos = [a for a in _git(repo, "diff", "--name-only", desde, "HEAD").splitlines() if a]
    sensibles = sorted(a for a in archivos
                       if any(fnmatch.fnmatch(a.lower(), z) for z in zonas))
    motivos = []
    if cambios >= umbral:
        motivos.append(f"{cambios} cambios integrados desde la última (umbral {umbral})")
    if sensibles:
        motivos.append(f"se tocaron zonas sensibles: {', '.join(sensibles[:5])}"
                       + (f" y {len(sensibles) - 5} más" if len(sensibles) > 5 else ""))
    return {"toca": bool(motivos), "motivo": "; ".join(motivos) or
            f"{cambios} cambio(s) desde la última, ninguno en una zona sensible",
            "desde": desde, "cambios": cambios, "sensibles": sensibles}


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description="¿Toca revisión de arquitectura?")
    p.add_argument("--repo", type=Path, default=Path("."))
    origen = p.add_mutually_exclusive_group()
    origen.add_argument("--registro", type=Path)
    origen.add_argument("--desde")
    p.add_argument("--umbral", type=int, default=10)
    p.add_argument("--zonas", type=Path)
    p.add_argument("--json", action="store_true")
    p.add_argument("--falla-si-toca", action="store_true")
    a = p.parse_args(argv)
    desde = a.desde if a.desde else (ultima_revision(a.registro) if a.registro else None)
    r = evaluar(a.repo, desde, a.umbral, leer_zonas(a.repo, a.zonas))
    if a.json:
        print(json.dumps(r, ensure_ascii=False))
    else:
        print(("TOCA revisión de arquitectura: " if r["toca"] else "No toca todavía: ") + r["motivo"])
    return 3 if (r["toca"] and a.falla_si_toca) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
