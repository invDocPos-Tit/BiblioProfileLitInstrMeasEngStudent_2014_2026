"""Prepara la revision humana de la codificacion de los resumenes.

Saca una muestra estratificada por canal y periodo, escribe dos planillas ciegas
(una por persona, en orden distinto), una planilla de calibracion con resumenes
ajenos a la muestra y la clave con lo que asignaron las reglas. No vuelve a
escribir si las planillas ya existen, para no borrar trabajo hecho.

Uso (Python con numpy y openpyxl; solo lectura sobre la codificacion):
    python -X utf8 -I preparar_muestra.py [carpeta de la codificacion]
"""
import csv
import json
import re
import sys
from pathlib import Path

import numpy as np
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

AQUI = Path(__file__).resolve().parent
CODIF = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(r"G:\AUTOMATIZACIONES\biblio140302_11\qualcoder\teoria_fundamentada")
RESUMENES = CODIF.parent / "resumenes"
VARIABLES = AQUI.parent / "repositorio_datos" / "06_derived_data" / "document_variables_347.csv"
SEMILLA, N_MUESTRA, N_CALIBRACION = 42, 70, 6
PERIODOS = [(2014, 2019), (2020, 2024), (2025, 2026)]
INDICADORES = ["intervencion", "construccion", "modelo_explicativo", "evidencia_especifica"]
EVIDENCIA = {"D1", "D2", "D3", "D5", "D6", "D7", "D8"}
D1_PRECISO = re.compile(r"alpha|omega|internal|coefficient|index|indicator")


def reglas():
    """Los cuatro indicadores segun la codificacion, con la misma definicion que calculos_codificacion.py."""
    S = {k: set(v) for k, v in json.loads((CODIF / "subcategorias_por_documento.json").read_text(encoding="utf-8")).items()}
    axial = {r["codigo"]: r["subcategoria"] for r in csv.DictReader((CODIF / "asignacion_axial.tsv").open(encoding="utf-8"), delimiter="\t")}
    codigos = {d: set() for d in S}
    for c in json.loads((CODIF / "citas.json").read_text(encoding="utf-8")):
        codigos[c["doc"]] |= set(c["codigos"])
    esp = lambda c: axial.get(c) in EVIDENCIA - {"D1"} or (axial.get(c) == "D1" and bool(D1_PRECISO.search(c)))
    return {d: {"intervencion": int(bool(S[d] & {"E2", "F1", "G5"})), "construccion": int(bool(S[d] & {"C1", "C2", "C4", "C5"})),
                "modelo_explicativo": int("E3" in S[d]), "evidencia_especifica": int(any(esp(c) for c in codigos[d]))} for d in S}


def planilla(ruta, filas, titulo):
    wb = Workbook()
    ws = wb.active
    ws.title = "codificacion"
    ws.append(["id", "resumen"] + INDICADORES + ["notas"])
    for c in ws[1]:
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", fgColor="DDDDDD")
    for ident, texto in filas:
        ws.append([ident, texto] + [None] * (len(INDICADORES) + 1))
    ws.column_dimensions["A"].width = 8
    ws.column_dimensions["B"].width = 110
    for col in "CDEF":
        ws.column_dimensions[col].width = 20
    ws.column_dimensions["G"].width = 40
    for fila in ws.iter_rows(min_row=2):
        fila[1].alignment = Alignment(wrap_text=True, vertical="top")
        for c in fila[2:6]:
            c.fill = PatternFill("solid", fgColor="FFF8DC")
    dv = DataValidation(type="list", formula1='"si,no"', allow_blank=True, showErrorMessage=True, error="Escriba si o no")
    ws.add_data_validation(dv)
    dv.add(f"C2:F{len(filas) + 1}")
    ws.freeze_panes = "C2"
    ws2 = wb.create_sheet("leer_antes")
    ws2.append([titulo])
    ws2.append(["Lea LEEME.md antes de empezar. Marque si o no en las cuatro columnas amarillas de cada resumen. No deje celdas vacias."])
    ws2.append(["Codifique solo con lo que dice el resumen. No consulte el articulo, la otra planilla ni a la otra persona."])
    wb.save(ruta)


def main():
    destino = [AQUI / "planilla_codificador_A.xlsx", AQUI / "planilla_codificador_B.xlsx"]
    if any(p.exists() for p in destino):
        sys.exit("Las planillas ya existen. Borrelas a mano si de verdad quiere sacar otra muestra: no se sobrescribe trabajo hecho.")
    rng = np.random.default_rng(SEMILLA)
    var = {r["key"]: r for r in csv.DictReader(VARIABLES.open(encoding="utf-8-sig"))}
    R = reglas()
    docs = sorted(R)
    if set(docs) != set(var):
        sys.exit("Los documentos codificados no coinciden con document_variables_347.csv.")

    def estrato(d):
        a = int(var[d]["year"])
        per = next(f"{lo}-{hi}" for lo, hi in PERIODOS if lo <= a <= hi)
        return ("revista" if var[d]["journal_article"] == "1" else "congreso", per)

    grupos = {}
    for d in docs:
        grupos.setdefault(estrato(d), []).append(d)
    cuota = {e: N_MUESTRA * len(g) / len(docs) for e, g in grupos.items()}
    n_e = {e: int(q) for e, q in cuota.items()}
    for e in sorted(cuota, key=lambda e: (-(cuota[e] - n_e[e]), e))[: N_MUESTRA - sum(n_e.values())]:
        n_e[e] += 1
    muestra, resto = [], []
    for e in sorted(grupos):
        orden = list(rng.permutation(sorted(grupos[e])))
        muestra += [(d, e) for d in orden[: n_e[e]]]
        resto += orden[n_e[e]:]
    orden_a = rng.permutation(len(muestra))
    ident = {muestra[i][0]: f"R{k + 1:02d}" for k, i in enumerate(orden_a)}
    texto = lambda d: (RESUMENES / f"{d}.txt").read_text(encoding="utf-8").strip()
    filas_a = [(ident[muestra[i][0]], texto(muestra[i][0])) for i in orden_a]
    filas_b = [filas_a[i] for i in rng.permutation(len(filas_a))]
    planilla(destino[0], filas_a, "Planilla de la persona A")
    planilla(destino[1], filas_b, "Planilla de la persona B")
    calib = [str(d) for d in rng.permutation(sorted(resto))[:N_CALIBRACION]]
    planilla(AQUI / "calibracion_conjunta.xlsx", [(f"C{k + 1}", texto(d)) for k, d in enumerate(calib)], "Calibracion: se codifica y se discute en conjunto antes de empezar")
    with (AQUI / "clave_NO_ABRIR_antes_de_codificar.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "documento", "canal", "periodo"] + [f"reglas_{i}" for i in INDICADORES])
        for d, (canal, per) in sorted(muestra, key=lambda x: ident[x[0]]):
            w.writerow([ident[d], d, canal, per] + [R[d][i] for i in INDICADORES])
    resumen = {"semilla": SEMILLA, "n_muestra": len(muestra), "n_corpus": len(docs), "calibracion": calib,
               "estratos": {f"{c} {p}": {"corpus": len(grupos[(c, p)]), "muestra": n_e[(c, p)]} for c, p in sorted(grupos)},
               "prevalencia_segun_reglas_en_la_muestra_pct": {i: round(100 * np.mean([R[d][i] for d, _ in muestra]), 1) for i in INDICADORES},
               "prevalencia_segun_reglas_en_el_corpus_pct": {i: round(100 * np.mean([R[d][i] for d in docs]), 1) for i in INDICADORES}}
    (AQUI / "muestra_resumen.json").write_text(json.dumps(resumen, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(resumen, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
