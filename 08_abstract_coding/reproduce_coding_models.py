"""Refits the two association models that use the qualitative coding of the abstracts (Section 3.4 of the article and
Supplementary material G): M6 (coded specific evidence) and M4c (specific measurement-property terms of the dictionaries,
with the intervention framing added to M4b).

Inputs, both in this repository:
    06_derived_data/document_variables_347.csv      variables per document (year, channel, dictionaries, abstract length)
    08_abstract_coding/document_indicators_347.csv  the three indicators derived from the coding

Run from the repository root:  python 08_abstract_coding/reproduce_coding_models.py
Requires numpy and statsmodels (0.14.6 was used). Estimates are odds ratios with 95% Wald intervals.
"""
import csv
import json
from pathlib import Path

import numpy as np
import statsmodels.api as sm

HERE = Path(__file__).resolve().parent
var = {r["key"]: r for r in csv.DictReader((HERE.parent / "06_derived_data" / "document_variables_347.csv").open(encoding="utf-8-sig"))}
ind = {r["key"]: r for r in csv.DictReader((HERE / "document_indicators_347.csv").open(encoding="utf-8"))}
assert set(var) == set(ind) and len(var) == 347
docs = sorted(var)
v = lambda campo: np.array([float(var[d][campo]) for d in docs])
i = lambda campo: np.array([float(ind[d][campo]) for d in docs])


def logit(y, X, names):
    r = sm.Logit(y, sm.add_constant(np.column_stack(X))).fit(disp=0)
    c = r.conf_int()
    return {"n": int(r.nobs), "events": int(y.sum()),
            "odds_ratios": {n: [round(float(np.exp(r.params[k + 1])), 2), round(float(np.exp(c[k + 1][0])), 2), round(float(np.exp(c[k + 1][1])), 2)] for k, n in enumerate(names)}}


year, journal, logwords = v("year") - 2014, v("journal_article"), np.log(v("abstract_words"))
out = {
    "counts": {"intervention_framing": int(i("intervention_framing").sum()), "explanatory_model": int(i("explanatory_model").sum()),
               "specific_evidence": int(i("specific_evidence").sum())},
    "M6": logit(i("specific_evidence"), [i("intervention_framing"), i("explanatory_model"), journal, year, logwords],
                ["intervention_framing", "explanatory_model", "journal_article", "year", "log_abstract_words"]),
    "M4c": logit(v("specific_property_terms"), [journal, year, v("technical"), v("transversal"), logwords, i("intervention_framing")],
                 ["journal_article", "year", "technical", "transversal", "log_abstract_words", "intervention_framing"]),
}
print(json.dumps(out, indent=1))
