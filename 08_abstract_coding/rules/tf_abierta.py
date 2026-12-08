"""Teoria fundamentada, paso 1: prepara la codificacion abierta exportada de Atlas.ti.

Lee codificacionAtlasTi.xlsx (hoja quotations), ubica cada cita en su resumen
y normaliza los rotulos de los codigos solo en lo trivial (mayusculas, guiones,
plural, espacios) para que dos grafias del mismo rotulo cuenten como un codigo.
No fusiona sinonimos: eso es trabajo de la codificacion axial.

Escribe en qualcoder/teoria_fundamentada/:
  citas.json            cita -> documento, posicion y codigos normalizados
  codigos_abiertos.tsv  codigo normalizado, citas, documentos, categorias de
                        Atlas.ti en que aparecia y grafias originales
"""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import openpyxl

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "qualcoder" / "teoria_fundamentada"
TEXTOS = RAIZ / "qualcoder" / "codificacion" / "textos.json"


def normalizar(rotulo: str) -> str:
    r = rotulo.strip().lower()
    r = r.replace("–", "-").replace("—", "-").replace("’", "'")
    r = re.sub(r"[\s_]+", " ", r)
    r = re.sub(r"\s*-\s*", "-", r)
    palabras = r.split(" ")
    ultima = palabras[-1]
    # Plural regular de la ultima palabra (no toca 'analysis', 'statistics', 'skills' se unifica con 'skill')
    if len(ultima) > 4 and ultima.endswith("ies"):
        ultima = ultima[:-3] + "y"
    elif len(ultima) > 4 and ultima.endswith("s") and not ultima.endswith(("ss", "is", "us", "ics")):
        ultima = ultima[:-1]
    palabras[-1] = ultima
    return " ".join(palabras).strip(" .;:")


def main() -> int:
    textos = json.loads(TEXTOS.read_text(encoding="utf-8"))
    wb = openpyxl.load_workbook(RAIZ / "codificacionAtlasTi.xlsx", data_only=True)
    filas = [f for f in wb["quotations"].iter_rows(min_row=2, values_only=True) if f[1]]

    def plano(s):
        """Texto sin espacios repetidos y tabla de posiciones hacia el original."""
        out, mapa, previo = [], [], True
        for i, ch in enumerate(s):
            if ch.isspace():
                if not previo:
                    out.append(" "); mapa.append(i)
                previo = True
            else:
                out.append(ch); mapa.append(i); previo = False
        return "".join(out), mapa

    planos = {k: plano(v) for k, v in textos.items()}
    citas, sin_ubicar = [], 0
    grafias, cat_atlas = defaultdict(Counter), defaultdict(Counter)
    for n, (_, cita, codigos, _) in enumerate(filas, 1):
        q = re.sub(r"\s+", " ", str(cita)).strip()
        hallados = [(k, p[0].find(q)) for k, p in planos.items() if q in p[0]]
        if len(hallados) != 1:
            sin_ubicar += 1
            continue
        clave, ini = hallados[0]
        mapa = planos[clave][1]
        pos0, pos1 = mapa[ini], mapa[ini + len(q) - 1] + 1
        normalizados = []
        for c in [c.strip() for c in str(codigos or "").split(",") if c.strip()]:
            cat, _, rot = c.partition(":")
            if not rot:
                cat, rot = "(sin categoria)", cat
            cat = cat.strip()
            if cat == "asurement Evidence":
                cat = "Measurement Evidence"
            nr = normalizar(rot)
            if not nr:
                continue
            grafias[nr][rot.strip()] += 1
            cat_atlas[nr][cat] += 1
            if nr not in normalizados:
                normalizados.append(nr)
        citas.append({"n": n, "doc": clave, "pos0": pos0, "pos1": pos1, "codigos": normalizados})

    # Citas suplementarias: resumenes que Atlas.ti dejo sin codificar (cita = resumen completo).
    for c in citas:
        c["origen"] = "atlas"
    suplemento = SALIDA / "citas_suplementarias.tsv"
    n_supl = 0
    if suplemento.exists():
        ya = {c["doc"] for c in citas}
        for linea in suplemento.read_text(encoding="utf-8").splitlines():
            if not linea.strip() or linea.startswith("#"):
                continue
            clave, codigos = [x.strip() for x in linea.split("\t")[:2]]
            if clave not in textos:
                sys.stderr.write(f"citas_suplementarias.tsv: documento desconocido {clave}\n")
                return 1
            if clave in ya:
                sys.stderr.write(f"citas_suplementarias.tsv: {clave} ya tiene cita de Atlas.ti; no se duplica\n")
                return 1
            normalizados = []
            for c in [c.strip() for c in codigos.split(",") if c.strip()]:
                cat, _, rot = c.partition(":")
                nr = normalizar(rot)
                grafias[nr][rot.strip()] += 1
                cat_atlas[nr][cat.strip()] += 1
                if nr not in normalizados:
                    normalizados.append(nr)
            citas.append({"n": 10000 + n_supl, "doc": clave, "pos0": 0, "pos1": len(textos[clave].rstrip()),
                          "codigos": normalizados, "origen": "suplemento"})
            n_supl += 1

    SALIDA.mkdir(parents=True, exist_ok=True)
    (SALIDA / "citas.json").write_text(json.dumps(citas, ensure_ascii=False), encoding="utf-8")
    n_citas, n_docs = Counter(), defaultdict(set)
    for c in citas:
        for cod in c["codigos"]:
            n_citas[cod] += 1
            n_docs[cod].add(c["doc"])
    with (SALIDA / "codigos_abiertos.tsv").open("w", encoding="utf-8", newline="\n") as f:
        f.write("codigo\tcitas\tdocumentos\tcategorias_atlas\tgrafias_originales\n")
        for cod, n in sorted(n_citas.items(), key=lambda x: (-x[1], x[0])):
            f.write(f"{cod}\t{n}\t{len(n_docs[cod])}\t{'; '.join(f'{k} ({v})' for k, v in cat_atlas[cod].most_common())}\t{' | '.join(grafias[cod])}\n")
    print(f"citas: {len(citas)} ({n_supl} suplementarias; sin ubicar: {sin_ubicar}) | documentos: {len({c['doc'] for c in citas})}")
    print(f"codigos tras normalizar grafias: {len(n_citas)} | de una sola cita: {sum(1 for v in n_citas.values() if v == 1)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
