"""Calcula el acuerdo de la revision humana de la codificacion de los resumenes.

Paso 1 (con las dos planillas completas): acuerdo entre las dos personas y lista
de discrepancias para resolver por consenso.
    python -X utf8 -I calcular_acuerdo.py

Paso 2 (con consenso.xlsx completo): acuerdo del consenso humano con las reglas.
    python -X utf8 -I calcular_acuerdo.py

El script detecta en que paso esta. Escribe acuerdo.json. Semilla 42.
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np
from openpyxl import Workbook, load_workbook

AQUI = Path(__file__).resolve().parent
INDICADORES = ["intervencion", "construccion", "modelo_explicativo", "evidencia_especifica"]
SEMILLA, REPLICAS = 42, 10_000
VALOR = {"si": 1, "sí": 1, "s": 1, "1": 1, "no": 0, "n": 0, "0": 0}


def filas_de(ruta):
    """Filas de una planilla como diccionarios con cabeceras en minusculas; admite xlsx o csv con punto y coma."""
    if ruta.suffix == ".csv":
        with ruta.open(encoding="utf-8-sig", newline="") as f:
            tabla = [[(c or "").strip() for c in fila] for fila in csv.reader(f, delimiter=";")]
    else:
        tabla = list(load_workbook(ruta, data_only=True)["codificacion"].iter_rows(values_only=True))
    cab = [str(c or "").strip().lower() for c in tabla[0]]
    return [dict(zip(cab, fila)) for fila in tabla[1:] if fila and fila[0]]


def planilla_de(letra):
    """La planilla devuelta en revisada/ (csv) si existe; si no, el xlsx original."""
    devuelta = AQUI / "revisada" / f"planilla_codificador_{letra}_res.csv"
    return devuelta if devuelta.exists() else AQUI / f"planilla_codificador_{letra}.xlsx"


def leer(ruta):
    datos, vacias = {}, []
    for r in filas_de(ruta):
        datos[r["id"]] = {}
        for i in INDICADORES:
            v = VALOR.get(str(r.get(i) if r.get(i) is not None else "").strip().lower())
            if v is None:
                vacias.append(f"{r['id']}/{i}")
            datos[r["id"]][i] = v
    if vacias:
        sys.exit(f"{ruta.name}: {len(vacias)} celdas vacias o con un valor que no es si/no (p. ej. {vacias[:6]}). Complete la planilla y vuelva a ejecutar.")
    return datos


def kappa(a, b):
    po = float((a == b).mean())
    pe = float(a.mean() * b.mean() + (1 - a.mean()) * (1 - b.mean()))
    return float("nan") if pe == 1 else (po - pe) / (1 - pe)


def medir(a, b, rng):
    a, b = np.asarray(a), np.asarray(b)
    n = len(a)
    ks = [kappa(a[i], b[i]) for i in (rng.integers(0, n, n) for _ in range(REPLICAS))]
    ks = [k for k in ks if not np.isnan(k)]
    po = float((a == b).mean())
    return {"n": n, "acuerdo_pct": round(100 * po, 1), "kappa": round(kappa(a, b), 3),
            "kappa_ic95": [round(float(np.percentile(ks, 2.5)), 3), round(float(np.percentile(ks, 97.5)), 3)],
            "pabak": round(2 * po - 1, 3), "si_si": int((a & b).sum()), "si_no": int((a & (1 - b)).sum()),
            "no_si": int(((1 - a) & b).sum()), "no_no": int(((1 - a) & (1 - b)).sum())}


def main():
    rng = np.random.default_rng(SEMILLA)
    rutas = [planilla_de("A"), planilla_de("B")]
    A, B = leer(rutas[0]), leer(rutas[1])
    if set(A) != set(B):
        sys.exit("Las dos planillas no tienen los mismos resumenes.")
    ids = sorted(A)
    clave = {r["id"]: r for r in csv.DictReader((AQUI / "clave_NO_ABRIR_antes_de_codificar.csv").open(encoding="utf-8"))}
    sal = {"n": len(ids), "semilla": SEMILLA, "replicas": REPLICAS, "planillas": [str(r.relative_to(AQUI)).replace(chr(92), "/") for r in rutas],
           "entre_personas": {i: medir([A[x][i] for x in ids], [B[x][i] for x in ids], rng) for i in INDICADORES}}
    disc = [(x, i) for x in ids for i in INDICADORES if A[x][i] != B[x][i]]
    ruta_c = AQUI / "consenso.xlsx"
    if not ruta_c.exists():
        textos = {f[0]: f[1] for f in load_workbook(AQUI / "planilla_codificador_A.xlsx")["codificacion"].iter_rows(min_row=2, values_only=True) if f[0]}
        wb = Workbook()
        ws = wb.active
        ws.title = "consenso"
        ws.append(["id", "indicador", "persona_A", "persona_B", "consenso (si/no)", "motivo", "resumen"])
        for x, i in disc:
            ws.append([x, i, "si" if A[x][i] else "no", "si" if B[x][i] else "no", None, None, textos.get(x)])
        wb.save(ruta_c)
        print(f"Paso 1 hecho. {len(disc)} discrepancias en consenso.xlsx: resuelvanlas juntas (columna 'consenso') y vuelvan a ejecutar.")
    else:
        ws = load_workbook(ruta_c, data_only=True)["consenso"]
        resuelto = {}
        for f in ws.iter_rows(min_row=2, values_only=True):
            if f[0]:
                v = VALOR.get(str(f[4] if f[4] is not None else "").strip().lower())
                if v is None:
                    sys.exit(f"consenso.xlsx: falta el consenso de {f[0]}/{f[1]}.")
                resuelto[(f[0], f[1])] = v
        if set(resuelto) != set(disc):
            sys.exit("consenso.xlsx no corresponde a las planillas actuales. Borrelo y ejecute de nuevo el paso 1.")
        H = {x: {i: resuelto.get((x, i), A[x][i]) for i in INDICADORES} for x in ids}
        sal["consenso_humano_frente_a_reglas"] = {}
        for i in INDICADORES:
            h = np.array([H[x][i] for x in ids])
            r = np.array([int(clave[x][f"reglas_{i}"]) for x in ids])
            m = medir(h, r, rng)
            m["sensibilidad_reglas_pct"] = round(100 * float(r[h == 1].mean()), 1) if (h == 1).any() else None
            m["especificidad_reglas_pct"] = round(100 * float(1 - r[h == 0].mean()), 1) if (h == 0).any() else None
            m["prevalencia_humana_pct"] = round(100 * float(h.mean()), 1)
            m["prevalencia_reglas_pct"] = round(100 * float(r.mean()), 1)
            sal["consenso_humano_frente_a_reglas"][i] = m
        sal["discrepancias_resueltas"] = len(disc)
        with (AQUI / "desacuerdos_con_reglas.csv").open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["id", "documento", "indicador", "consenso_humano", "reglas"])
            for x in ids:
                for i in INDICADORES:
                    if H[x][i] != int(clave[x][f"reglas_{i}"]):
                        w.writerow([x, clave[x]["documento"], i, H[x][i], clave[x][f"reglas_{i}"]])
        print("Paso 2 hecho. Ver acuerdo.json y desacuerdos_con_reglas.csv.")
    (AQUI / "acuerdo.json").write_text(json.dumps(sal, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(sal, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
