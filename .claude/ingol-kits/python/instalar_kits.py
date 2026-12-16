"""Instala los kits en la configuración del usuario de Claude Code.

    python instalar_kits.py [--destino CARPETA] [--simular] [--forzar]

Copia las habilidades (`kits/skills/*`) a `<destino>/skills/`, los puestos
(`kits/agents/*`) a `<destino>/agents/` y la carpeta entera de los kits a
`<destino>/ingol-kits/`. Por defecto `<destino>` es `~/.claude`.

No pisa un archivo que ya existe con otro contenido salvo con `--forzar`, y lo
dice. No borra nada.
"""

from __future__ import annotations

import argparse
import filecmp
import shutil
import sys
from pathlib import Path

KITS = Path(__file__).resolve().parent.parent


def planear(destino: Path) -> list[tuple[Path, Path]]:
    copias = []
    for habilidad in sorted((KITS / "skills").iterdir()):
        for archivo in sorted(habilidad.rglob("*")):
            if archivo.is_file():
                copias.append((archivo, destino / "skills" / habilidad.name / archivo.relative_to(habilidad)))
    for archivo in sorted((KITS / "agents").glob("*.md")):
        copias.append((archivo, destino / "agents" / archivo.name))
    for archivo in sorted(KITS.rglob("*")):
        relativo = archivo.relative_to(KITS)
        if archivo.is_file() and not any(p in ("__pycache__", "testdata") for p in relativo.parts) \
                and not archivo.name.endswith(("_test.go", ".pyc")):
            copias.append((archivo, destino / "ingol-kits" / relativo))
    return copias


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description="Instala los kits de INGOL")
    p.add_argument("--destino", type=Path, default=Path.home() / ".claude")
    p.add_argument("--simular", action="store_true")
    p.add_argument("--forzar", action="store_true")
    a = p.parse_args(argv)
    copiados = iguales = salteados = 0
    for origen, destino in planear(a.destino):
        if destino.exists():
            if filecmp.cmp(origen, destino, shallow=False):
                iguales += 1
                continue
            if not a.forzar:
                print(f"NO SE PISA (distinto, usá --forzar): {destino}")
                salteados += 1
                continue
        print(("copiaría " if a.simular else "copia ") + str(destino))
        if not a.simular:
            destino.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(origen, destino)
        copiados += 1
    print(f"{copiados} copiados, {iguales} ya iguales, {salteados} sin pisar"
          + (" (simulado)" if a.simular else ""))
    return 1 if salteados else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
