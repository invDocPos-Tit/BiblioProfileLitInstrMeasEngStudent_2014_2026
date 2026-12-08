"""Cifras de la codificacion de resumenes para el manuscrito (solo lectura, semilla 42).

Lee la codificacion de los 347 resumenes (subcategorias axiales y papel del
instrumento) y las variables por documento del articulo, y calcula lo que se
propone incorporar: encuadres del instrumento, su reparto por canal y periodo,
la concordancia con los diccionarios y dos modelos de asociacion (M6 y M4c).

El indicador de construccion se retiro el 2026-12-08: en la revision humana
(validacion_codificacion/acuerdo.json) su acuerdo con el consenso de dos
personas no se distinguio del azar (kappa 0,11). No entra en ningun calculo.

Uso (necesita statsmodels; Python del sistema):
    py -3 -X utf8 -I calculos_codificacion.py [carpeta de la codificacion]

Escribe calculos_codificacion.json junto a este archivo.
"""
import csv
import json
import re
import sys
from pathlib import Path

import numpy as np
import statsmodels.api as sm

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent.parent
CODIF = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(r"G:\AUTOMATIZACIONES\biblio140302_11\qualcoder\teoria_fundamentada")
SEMILLA, REPLICAS = 42, 10_000
PERIODOS = [(2014, 2019), (2020, 2024), (2025, 2026)]
EVIDENCIA = {"D1", "D2", "D3", "D5", "D6", "D7", "D8"}
INTERVENCION = {"E2", "F1", "G5"}


def ic(x, rng):
    x = np.asarray(x, float)
    m = rng.choice(x, (REPLICAS, len(x))).mean(1)
    return [round(100 * x.mean(), 1), round(100 * float(np.percentile(m, 2.5)), 1), round(100 * float(np.percentile(m, 97.5)), 1), int(x.sum()), len(x)]


def kappa(a, b):
    a, b = np.asarray(a, bool), np.asarray(b, bool)
    po = (a == b).mean()
    pe = a.mean() * b.mean() + (1 - a.mean()) * (1 - b.mean())
    return {"acuerdo_pct": round(100 * po, 1), "kappa": round(float((po - pe) / (1 - pe)), 3),
            "ambos": int((a & b).sum()), "solo_codificacion": int((a & ~b).sum()), "solo_diccionario": int((~a & b).sum()), "ninguno": int((~a & ~b).sum())}


def logit(y, X, nombres):
    r = sm.Logit(y.astype(float), sm.add_constant(np.column_stack(X).astype(float))).fit(disp=0)
    c = r.conf_int()
    return {"n": int(r.nobs), "eventos": int(y.sum()),
            "or": {n: [round(float(np.exp(r.params[i + 1])), 2), round(float(np.exp(c[i + 1][0])), 2), round(float(np.exp(c[i + 1][1])), 2)] for i, n in enumerate(nombres)}}


def main():
    rng = np.random.default_rng(SEMILLA)
    S = {k: set(v) for k, v in json.loads((CODIF / "subcategorias_por_documento.json").read_text(encoding="utf-8")).items()}
    sel = {r["documento"]: r for r in csv.DictReader((CODIF / "selectiva_por_documento.tsv").open(encoding="utf-8"), delimiter="\t")}
    var = {r["key"]: r for r in csv.DictReader((RAIZ / "repositorio_datos" / "06_derived_data" / "document_variables_347.csv").open(encoding="utf-8-sig"))}
    docs = sorted(S)
    if set(docs) != set(var):
        sys.exit(f"Los documentos codificados no coinciden con document_variables_347.csv: {sorted(set(docs) ^ set(var))[:10]}")
    g = lambda campo: np.array([float(var[d][campo]) for d in docs])
    tiene = lambda conj: np.array([bool(S[d] & conj) for d in docs])
    anio, revista, palabras = g("year"), g("journal_article").astype(bool), g("abstract_words")
    interv, modelo = tiene(INTERVENCION), tiene({"E3"})
    # Evidencia especifica en el sentido del manuscrito: nombrar la fiabilidad sin precisar ("reliability",
    # "reliability analysis") es termino generico, como en los diccionarios; solo cuenta D1 si el codigo
    # precisa el coeficiente o la consistencia interna.
    axial = {r["codigo"]: r["subcategoria"] for r in csv.DictReader((CODIF / "asignacion_axial.tsv").open(encoding="utf-8"), delimiter="	")}
    codigos = {d: set() for d in docs}
    for c in json.loads((CODIF / "citas.json").read_text(encoding="utf-8")):
        codigos[c["doc"]] |= set(c["codigos"])
    d1_preciso = re.compile(r"alpha|omega|internal|coefficient|index|indicator")
    es_esp = lambda c: axial.get(c) in EVIDENCIA - {"D1"} or (axial.get(c) == "D1" and bool(d1_preciso.search(c)))
    evid = np.array([any(es_esp(c) for c in codigos[d]) for d in docs])
    evid_amplia = tiene(EVIDENCIA)
    generica = (tiene({"D4", "C6"}) | evid_amplia) & ~evid
    papel = np.array([sel[d]["papel"] for d in docs])
    dic_esp, dic_auto, dic_des = g("specific_property_terms").astype(bool), g("self_report_terms").astype(bool), g("performance_terms").astype(bool)
    per = [(anio >= a) & (anio <= b) for a, b in PERIODOS]
    etq = [f"{a}-{b}" for a, b in PERIODOS]
    sal = {"n": len(docs), "replicas_bootstrap": REPLICAS, "semilla": SEMILLA, "formato_proporciones": "[%, ic95 inf, ic95 sup, k, n]"}
    sal["definicion_evidencia"] = {"especifica_estricta": int(evid.sum()), "amplia_con_fiabilidad_sin_precisar": int(evid_amplia.sum()), "solo_fiabilidad_sin_precisar": int((evid_amplia & ~evid).sum())}

    sal["encuadres"] = {n: ic(x, rng) for n, x in [("intervencion", interv), ("modelo_explicativo", modelo),
                                                    ("intervencion_y_modelo", interv & modelo), ("ninguno_de_los_dos", ~interv & ~modelo),
                                                    ("evidencia_especifica", evid), ("solo_validez_generica", generica), ("sin_mencion", ~evid & ~generica)]}
    sal["evidencia_segun_intervencion"] = {
        "con_intervencion": ic(evid[interv], rng), "sin_intervencion": ic(evid[~interv], rng),
        "generica_con_intervencion": ic(generica[interv], rng), "generica_sin_intervencion": ic(generica[~interv], rng),
        "sin_mencion_con_intervencion": ic((~evid & ~generica)[interv], rng), "sin_mencion_sin_intervencion": ic((~evid & ~generica)[~interv], rng)}
    d = rng.choice(evid[~interv].astype(float), (REPLICAS, int((~interv).sum()))).mean(1) - rng.choice(evid[interv].astype(float), (REPLICAS, int(interv.sum()))).mean(1)
    sal["evidencia_segun_intervencion"]["diferencia_pp"] = [round(100 * (evid[~interv].mean() - evid[interv].mean()), 1), round(100 * float(np.percentile(d, 2.5)), 1), round(100 * float(np.percentile(d, 97.5)), 1)]
    sal["evidencia_segun_intervencion_y_canal"] = {c: {"con_intervencion": ic(evid[m & interv], rng), "sin_intervencion": ic(evid[m & ~interv], rng)} for c, m in [("revista", revista), ("congreso", ~revista)]}
    sal["por_canal"] = {c: {"intervencion": ic(interv[m], rng), "evidencia_especifica": ic(evid[m], rng)} for c, m in [("revista", revista), ("congreso", ~revista)]}
    sal["por_periodo"] = {e: {"intervencion": ic(interv[m], rng), "evidencia_especifica": ic(evid[m], rng), "modelo_explicativo": ic(modelo[m], rng)} for e, m in zip(etq, per)}
    sal["por_anio"] = {str(int(y)): {"n": int((anio == y).sum()), "intervencion": int(interv[anio == y].sum()), "evidencia_especifica": int(evid[anio == y].sum())} for y in sorted(set(anio))}
    sal["papeles"] = {p: {"total": ic(papel == p, rng), "evidencia_especifica": ic(evid[papel == p], rng), "congreso": ic(~revista[papel == p], rng),
                          **{e: ic((papel == p)[m], rng) for e, m in zip(etq, per)}} for p in ["S1", "S2", "S3", "S4", "S5"]}
    sal["concordancia_con_diccionarios"] = {
        "evidencia_especifica_vs_terminos_especificos": kappa(evid, dic_esp),
        "autoinforme_B1_vs_terminos_de_autoinforme": kappa(tiene({"B1"}), dic_auto),
        "desempeno_B2_B3_vs_terminos_de_desempeno": kappa(tiene({"B2", "B3"}), dic_des)}

    a, lp = anio - 2014, np.log(palabras)
    sal["M6_evidencia_codificada"] = logit(evid, [interv, modelo, revista, a, lp], ["intervencion", "modelo_explicativo", "revista", "anio", "log_palabras"])
    sal["M6_sin_encuadres"] = logit(evid, [revista, a, lp], ["revista", "anio", "log_palabras"])
    tec, tra = g("technical"), g("transversal")
    sal["M4b_reproducido"] = logit(dic_esp, [revista, a, tec, tra, lp], ["revista", "anio", "tecnica", "transversal", "log_palabras"])
    sal["M4c_terminos_especificos_con_intervencion"] = logit(dic_esp, [revista, a, tec, tra, lp, interv], ["revista", "anio", "tecnica", "transversal", "log_palabras", "intervencion"])
    sal["evidencia_por_anio_y_canal"] = logit(evid, [revista, a, lp], ["revista", "anio", "log_palabras"])
    sal["intervencion_por_anio_y_canal"] = logit(interv, [revista, a, lp], ["revista", "anio", "log_palabras"])
    (AQUI / "calculos_codificacion.json").write_text(json.dumps(sal, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(sal, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
