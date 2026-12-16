"""Measure whether the steps of each moment of the work left their trace in the sessions (FND-23).

    python medir_cumplimiento.py --registro moments.yaml [--raiz PROJECT] [--desde YYYY-MM-DD]
                                 [--dir FOLDER] [--salida FOLDER]

The copy for projects of INGOL's measurement source (docs/method/medir_cumplimiento.py in INGOL's
workspace). The measuring functions are the same, word for word, and a test in INGOL's workspace fails
if they stop being so; only the start-up differs (the project is passed with --raiz, its Claude Code
sessions are looked for in ~/.claude/projects by that path, and the registry is the project's own) and
the shape of "x of n" is the one of medir_todo.razon. Read-only; the standard library plus PyYAML to
read the registry.

It reads the Claude Code transcripts (only the names and arguments of the tool calls, never the text
of a message) and the registry of moments (the single definition of when each moment fires and how each
step leaves a trace). It writes cumplimiento.json (one event per session, moment and measured step,
with result `cumplido` or `saltado`) and resumen-cumplimiento.json.

What it says and what it does not: a step that left its trace does not prove it was followed well, and
no trace does not prove a rule was broken. A step that cannot leave a trace is reported as `no_medible`,
never as followed; one that another machine already checks (CI, verifier, hook) is reported as
`cubierto_por_maquina` and is not measured here. Few cases: "x of n", no percentage under twenty.
Only the Claude Code sessions of the project passed are read.
"""
import argparse
import collections
import datetime
import json
import re
import sys
from pathlib import Path

RAIZ = Path.cwd()
SCHEMA_VERSION = 1
UMBRAL_PORCENTAJE = 20

DISPARADORES = ("inicio_de_sesion", "herramienta", "edicion", "no_detectable")
HUELLAS = ("lectura_antes", "comando_antes", "comando_despues", "comando_en_sesion",
           "archivo_editado_despues", "llamada_antes")
SEVERIDADES = ("killer", "normal")
CASAS = ("ci", "verifier", "hook", "command", "always-loaded", "reading", "memory")
ATRAPADO = ("action", "pr", "close", "never")
CUBIERTO_POR = ("ci", "verifier", "hook")
AVISOS_VIA = ("SessionStart",)
VENTANA_POR_DEFECTO = 20
LECTORES = re.compile(r"\b(cat|sed|head|tail|grep|rg|type|Get-Content)\b")


def _falla(mensaje):
    raise SystemExit(f"momentos.yaml: {mensaje}")


def _regex(valor, donde):
    try:
        return re.compile(valor, re.IGNORECASE)
    except (re.error, TypeError) as e:
        _falla(f"{donde}: patrón inválido {valor!r} ({e})")


def cargar_registro(path):
    """Lee y valida el registro. Un registro mal escrito da error con su posición: no se omite nada en silencio."""
    try:
        import yaml
    except ImportError:
        raise SystemExit("Falta PyYAML para leer momentos.yaml (pip install pyyaml).")
    if not Path(path).exists():
        raise SystemExit(f"No existe el registro de momentos: {path}")
    datos = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    if datos.get("schema_version") != 1:
        _falla(f"versión de formato {datos.get('schema_version')!r} desconocida (se conoce 1)")
    desde = str(datos.get("desde") or "")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", desde):
        _falla(f"`desde` tiene que ser AAAA-MM-DD, no {desde!r}")
    momentos = datos.get("momentos")
    if not isinstance(momentos, list) or not momentos:
        _falla("no hay momentos")
    ids = set()
    for m in momentos:
        mid = m.get("id") if isinstance(m, dict) else None
        if not mid or not m.get("nombre"):
            _falla(f"un momento sin id o sin nombre: {m!r}")
        if mid in ids:
            _falla(f"{mid}: id repetido")
        ids.add(mid)
        d = m.get("disparador") or {}
        if d.get("tipo") not in DISPARADORES:
            _falla(f"{mid}: disparador {d.get('tipo')!r} no es uno de {', '.join(DISPARADORES)}")
        if d["tipo"] == "herramienta":
            if not d.get("herramienta"):
                _falla(f"{mid}: el disparador `herramienta` necesita `herramienta`")
            _regex(d.get("patron"), f"{mid}: disparador")
        if d["tipo"] == "edicion":
            _regex(d.get("patron"), f"{mid}: disparador")
        if d["tipo"] == "no_detectable" and not d.get("porque"):
            _falla(f"{mid}: un disparador no detectable dice por qué (`porque`)")
        a = m.get("aviso")
        if a is not None and (not isinstance(a, dict) or a.get("via") not in AVISOS_VIA):
            _falla(f"{mid}: `aviso` es {{via: {' | '.join(AVISOS_VIA)}}}")
        if m.get("desde") is not None and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(m["desde"])):
            _falla(f"{mid}: `desde` tiene que ser AAAA-MM-DD")
        pasos = m.get("pasos")
        if not isinstance(pasos, list) or not pasos:
            _falla(f"{mid}: no tiene pasos")
        for p in pasos:
            pid = p.get("id") if isinstance(p, dict) else None
            if not pid or not str(pid).startswith(mid + "."):
                _falla(f"{mid}: el id de un paso empieza con el del momento ({pid!r})")
            if pid in ids:
                _falla(f"{pid}: id repetido")
            ids.add(pid)
            if not p.get("texto"):
                _falla(f"{pid}: falta el texto")
            if p.get("severidad") not in SEVERIDADES:
                _falla(f"{pid}: severidad {p.get('severidad')!r} no es una de {', '.join(SEVERIDADES)}")
            if p.get("casa") not in CASAS:
                _falla(f"{pid}: casa {p.get('casa')!r} no es una de {', '.join(CASAS)}")
            if p.get("atrapado") not in ATRAPADO:
                _falla(f"{pid}: atrapado {p.get('atrapado')!r} no es uno de {', '.join(ATRAPADO)}")
            h = p.get("huella")
            if h is None:
                if p.get("cubierto_por") is not None:
                    if p["cubierto_por"] not in CUBIERTO_POR:
                        _falla(f"{pid}: cubierto_por {p['cubierto_por']!r} no es uno de {', '.join(CUBIERTO_POR)}")
                elif not p.get("porque"):
                    _falla(f"{pid}: un paso sin huella dice por qué (`porque`) o quién lo cubre (`cubierto_por`)")
                continue
            if d["tipo"] == "no_detectable":
                _falla(f"{pid}: un paso con huella necesita un disparador que una máquina detecte")
            if p.get("cubierto_por") is not None:
                _falla(f"{pid}: o tiene huella o está cubierto por otra máquina, no las dos")
            if h.get("tipo") not in HUELLAS:
                _falla(f"{pid}: huella {h.get('tipo')!r} no es una de {', '.join(HUELLAS)}")
            if h["tipo"] == "lectura_antes":
                if not h.get("archivo"):
                    _falla(f"{pid}: `lectura_antes` necesita `archivo`")
            else:
                _regex(h.get("patron"), f"{pid}: huella")
            if h.get("en_las_primeras") is not None and not (isinstance(h["en_las_primeras"], int) and h["en_las_primeras"] > 0):
                _falla(f"{pid}: `en_las_primeras` es un entero positivo")
    return datos


def leer_llamadas(path):
    """Las llamadas a herramientas de una sesión, en orden: (timestamp, nombre, argumentos). Nunca el texto de un mensaje."""
    llamadas = []
    with open(path, encoding="utf-8", errors="replace") as f:
        for linea in f:
            try:
                d = json.loads(linea)
            except ValueError:
                continue
            contenido = (d.get("message") or {}).get("content")
            if d.get("type") != "assistant" or not isinstance(contenido, list):
                continue
            for b in contenido:
                if isinstance(b, dict) and b.get("type") == "tool_use":
                    llamadas.append((d.get("timestamp"), b.get("name"), b.get("input") or {}))
    return llamadas


def ruta_relativa(p, raiz=RAIZ):
    p = str(p or "").replace("\\", "/")
    base = str(raiz).replace("\\", "/").lower().rstrip("/") + "/"
    return p[len(base):] if p.lower().startswith(base) else p


def _comando(llamada):
    _, nombre, entrada = llamada
    return entrada.get("command", "") if nombre == "Bash" and isinstance(entrada.get("command"), str) else None


def _abre(llamada, archivo, raiz):
    """La llamada abrió el archivo: lo leyó con Read, o con cat/sed/head/tail/grep, o lo buscó con Grep/Glob."""
    _, nombre, entrada = llamada
    base = Path(archivo).name.lower()
    if nombre == "Read":
        # igualdad con la ruta relativa al workspace: el STATUS.md de otro proyecto no es el de INGOL
        return ruta_relativa(entrada.get("file_path"), raiz).lower() == archivo.lower()
    if nombre in ("Grep", "Glob"):
        return base in json.dumps(entrada, ensure_ascii=False).lower()
    cmd = _comando(llamada)
    return cmd is not None and base in cmd.lower() and LECTORES.search(cmd) is not None


def _edita(llamada, patron, raiz):
    _, nombre, entrada = llamada
    return nombre in ("Edit", "Write") and bool(patron.search(ruta_relativa(entrada.get("file_path"), raiz)))


def _dispara(llamada, disparador, raiz):
    _, nombre, entrada = llamada
    if disparador["tipo"] == "edicion":
        return _edita(llamada, re.compile(disparador["patron"], re.IGNORECASE), raiz)
    if disparador["tipo"] == "herramienta":
        if nombre != disparador["herramienta"]:
            return False
        texto = _comando(llamada)
        texto = texto if texto is not None else json.dumps(entrada, ensure_ascii=False)
        return bool(re.search(disparador["patron"], texto, re.IGNORECASE))
    return False


def _tiene_huella(huella, antes, despues, todas, raiz):
    tipo = huella["tipo"]
    if tipo == "lectura_antes":
        return any(_abre(c, huella["archivo"], raiz) for c in antes)
    patron = re.compile(huella["patron"], re.IGNORECASE) if tipo != "lectura_antes" else None
    if tipo == "comando_antes":
        return any((_comando(c) is not None and patron.search(_comando(c))) for c in antes)
    if tipo == "comando_despues":
        return any((_comando(c) is not None and patron.search(_comando(c))) for c in despues)
    if tipo == "comando_en_sesion":
        return any((_comando(c) is not None and patron.search(_comando(c))) for c in todas)
    if tipo == "archivo_editado_despues":
        return any(_edita(c, patron, raiz) for c in despues)
    if tipo == "llamada_antes":
        return any(patron.search(f"{c[1]} {json.dumps(c[2], ensure_ascii=False)}") for c in antes)
    raise ValueError(tipo)


def evaluar_sesion(sesion, llamadas, registro, raiz=RAIZ):
    """Los eventos de una sesión: para cada momento que se disparó (la primera vez) y cada paso con huella."""
    eventos = []
    if not llamadas:
        return eventos
    for m in registro["momentos"]:
        d = m["disparador"]
        if d["tipo"] == "no_detectable":
            continue
        if d["tipo"] == "inicio_de_sesion":
            idx = 0
        else:
            idx = next((i for i, c in enumerate(llamadas) if _dispara(c, d, raiz)), None)
            if idx is None:
                continue
        disparo = llamadas[idx][0] or ""
        if disparo[:10] < str(m.get("desde") or registro["desde"]):
            continue
        for p in m["pasos"]:
            h = p.get("huella")
            if h is None:
                continue
            n = h.get("en_las_primeras")
            if d["tipo"] == "inicio_de_sesion":
                antes, despues = llamadas[:n or VENTANA_POR_DEFECTO], llamadas[1:][:n] if n else llamadas[1:]
            else:
                antes, despues = llamadas[:idx], llamadas[idx + 1:]
                if n:
                    antes, despues = antes[:n], despues[:n]
            cumple = _tiene_huella(h, antes, despues, llamadas, raiz)
            eventos.append({"schema_version": SCHEMA_VERSION, "proveniencia": "maquina", "sesion": sesion,
                            "momento": m["id"], "paso": p["id"], "disparo": disparo,
                            "resultado": "cumplido" if cumple else "saltado"})
    return eventos


def medir(archivos, registro, raiz=RAIZ):
    """Los eventos de todas las sesiones. Una carpeta sin sesiones no es 'cero saltos': falla en voz alta."""
    archivos = list(archivos)
    if not archivos:
        raise SystemExit("No hay transcripciones de sesión que medir: no se informa 'cero' sobre nada.")
    eventos = []
    for a in archivos:
        eventos.extend(evaluar_sesion(Path(a).stem, leer_llamadas(a), registro, raiz))
    eventos.sort(key=lambda e: (e["disparo"], e["sesion"], e["paso"]))
    return eventos


def resumir_avisos(path):
    """Qué entregó el aviso de apertura (aviso_apertura.py), según su log de sólo agregar. None si no hay log.
    Una línea ilegible se cuenta: no se omite en silencio."""
    p = Path(path)
    if not p.exists():
        return None
    registros, ilegibles = [], 0
    for linea in p.read_text(encoding="utf-8", errors="replace").splitlines():
        if not linea.strip():
            continue
        try:
            r = json.loads(linea)
        except ValueError:
            ilegibles += 1
            continue
        if isinstance(r, dict):
            registros.append(r)
        else:
            ilegibles += 1
    entregas = [r for r in registros if r.get("resultado") == "entregado"]
    return {"entregas": len(entregas),
            "errores": sum(1 for r in registros if r.get("resultado") == "error"),
            "lineas_ilegibles": ilegibles,
            "primera_entrega": min((r["fecha_utc"] for r in entregas if r.get("fecha_utc")), default=None),
            "por_origen": dict(collections.Counter(r.get("source") or "desconocido" for r in entregas)),
            "sesiones_con_aviso": sorted({r["session_id"] for r in entregas if r.get("session_id")})}


def resumir(eventos, registro, razon, sesiones_leidas, correcciones=(), avisos=None):
    """Lo que lee el resumen y el tablero. `razon` es la de medir_todo ('x de n'; porcentaje desde el umbral).

    `avisos` es el resultado de resumir_avisos: con él, los pasos de un momento con `aviso` se informan también
    antes de la primera entrega, con aviso (la sesión tuvo una entrega) y sin aviso después de la primera."""
    por_paso = {}
    for e in eventos:
        por_paso.setdefault(e["paso"], []).append(e)
    momentos = []
    totales = {"pasos": 0, "medidos": 0, "cubiertos_por_maquina": 0, "no_medibles": 0, "killer_no_medibles": 0}
    for m in registro["momentos"]:
        pasos = []
        for p in m["pasos"]:
            totales["pasos"] += 1
            fila = {"id": p["id"], "texto": p["texto"], "severidad": p["severidad"], "casa": p["casa"],
                    "atrapado": p["atrapado"]}
            if p.get("huella") is not None:
                evs = por_paso.get(p["id"], [])
                fila.update({"estado": "medido", "huella": p["huella"]["tipo"],
                             "cumplido": razon(sum(1 for e in evs if e["resultado"] == "cumplido"), len(evs))})
                totales["medidos"] += 1
                if m.get("aviso") and avisos and avisos.get("primera_entrega"):
                    fecha, con = avisos["primera_entrega"][:10], set(avisos.get("sesiones_con_aviso") or ())

                    def cuenta(seleccion, evs=evs):
                        sel = [e for e in evs if seleccion(e)]
                        return razon(sum(1 for e in sel if e["resultado"] == "cumplido"), len(sel))
                    fila["antes_del_aviso"] = cuenta(lambda e: e["disparo"][:10] < fecha)
                    fila["con_aviso"] = cuenta(lambda e: e["sesion"] in con)
                    fila["sin_aviso_despues"] = cuenta(lambda e: e["disparo"][:10] >= fecha and e["sesion"] not in con)
            elif p.get("cubierto_por"):
                fila.update({"estado": "cubierto_por_maquina", "cubierto_por": p["cubierto_por"]})
                totales["cubiertos_por_maquina"] += 1
            else:
                fila.update({"estado": "no_medible", "porque": p["porque"]})
                totales["no_medibles"] += 1
                totales["killer_no_medibles"] += p["severidad"] == "killer"
            pasos.append(fila)
        con_disparo = {e["sesion"] for e in eventos if e["momento"] == m["id"]}
        momentos.append({"id": m["id"], "nombre": m["nombre"],
                         "disparo_detectable": m["disparador"]["tipo"] != "no_detectable",
                         "sesiones_con_disparo": len(con_disparo), "pasos": pasos})
    saltos = [{"momento": e["momento"], "paso": e["paso"], "sesion": e["sesion"][:8], "disparo": e["disparo"][:10]}
              for e in eventos if e["resultado"] == "saltado"]
    return {
        "fuente": "momentos.yaml leído contra las llamadas a herramientas de las transcripciones de Claude Code (nombres y argumentos, nunca mensajes)",
        "desde": registro["desde"],
        "sesiones_leidas": sesiones_leidas,
        "totales": totales,
        "momentos": momentos,
        "saltos": saltos,
        "avisos": None if avisos is None else {k: v for k, v in avisos.items() if k != "sesiones_con_aviso"},
        "correcciones_repetidas": {"total": len(correcciones),
                                   "temas": [str(c.get("tema")) for c in correcciones],
                                   "proveniencia": "owner o agente, anotado a mano en hechos.yaml"},
        "no_medido": [
            "Whether a step was followed well: a trace shows the step happened, not that it was done right.",
            "Whether a push was inside its approved contract: the commands are visible, the judgment is not (checked by hand at stage close).",
            "The cost of delivering the steps at the moment (lines and time): the delivery of stage 1 does not exist yet.",
            "Sessions of the other model family (Codex): they have their own source and join later.",
            "Project sessions: INGOL does not look inside projects (D-179); a project returns its own numbers.",
        ],
        "nota": ("Cada 'x de n' cuenta sesiones en las que el momento se disparó y el paso se podía observar. "
                 "Un paso sin huella posible figura como no_medible y nunca cuenta como cumplido."),
    }


def razon(x, n):
    """'x of n' always; the percentage only if n reaches the threshold (the same rule as INGOL's medir_todo.razon)."""
    return {"x": x, "n": n,
            "texto": f"{x} of {n}",
            "porcentaje": round(100 * x / n, 1) if n >= UMBRAL_PORCENTAJE else None}


def carpeta_de_sesiones(raiz, base=None):
    """The Claude Code transcripts folder of a project: its path with everything that is not a letter or digit as '-'.

    On Windows the drive letter may be lower or upper case; it is looked for without telling them apart. None if it does not exist."""
    base = Path(base) if base else Path.home() / ".claude" / "projects"
    nombre = re.sub(r"[^A-Za-z0-9]", "-", str(Path(raiz).resolve()))
    if (base / nombre).is_dir():
        return base / nombre
    if base.is_dir():
        return next((p for p in sorted(base.iterdir()) if p.is_dir() and p.name.lower() == nombre.lower()), None)
    return None


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--registro", required=True, help="the project's registry of moments (YAML)")
    parser.add_argument("--raiz", default=str(RAIZ), help="the project folder (default: the current one)")
    parser.add_argument("--desde", default=None, help="first day that counts, YYYY-MM-DD (default: the registry's)")
    parser.add_argument("--dir", default=None, help="transcripts folder (default: the one of --raiz in ~/.claude/projects)")
    parser.add_argument("--salida", default=None, help="output folder (default: medicion/ inside --raiz)")
    args = parser.parse_args(argv)
    raiz = Path(args.raiz).resolve()
    registro = cargar_registro(args.registro)
    # YAML reads an unquoted 2026-10-01 as a date, and the summary is written as JSON
    registro["desde"] = str(registro["desde"])
    if args.desde:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", args.desde):
            raise SystemExit(f"--desde has to be YYYY-MM-DD, not {args.desde!r}")
        registro["desde"] = args.desde
    carpeta = Path(args.dir) if args.dir else carpeta_de_sesiones(raiz)
    if carpeta is None or not carpeta.is_dir():
        raise SystemExit(f"There is no Claude Code sessions folder for {raiz}: pass it with --dir.")
    archivos = sorted(carpeta.glob("*.jsonl"))
    eventos = medir(archivos, registro, raiz)
    r = resumir(eventos, registro, razon, len(archivos))
    # both files are built before either is written, so a failure leaves the previous pair as it was
    salida = Path(args.salida) if args.salida else raiz / "medicion"
    salida.mkdir(parents=True, exist_ok=True)
    (salida / "cumplimiento.json").write_bytes((json.dumps(eventos, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    (salida / "resumen-cumplimiento.json").write_bytes((json.dumps(r, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    t = r["totales"]
    print(f"{len(archivos)} sessions; {t['pasos']} steps: {t['medidos']} measured, {t['cubiertos_por_maquina']} covered by another "
          f"machine, {t['no_medibles']} not measurable ({t['killer_no_medibles']} of them costly to skip)")
    for m in r["momentos"]:
        for p in m["pasos"]:
            if p["estado"] == "medido":
                print(f"  {p['id']:10} {p['cumplido']['texto']:>10} followed  {p['texto']}")
    print(f"{len(r['saltos'])} skips in total")
    return r


if __name__ == "__main__":
    main()
