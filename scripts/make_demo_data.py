"""Regenerate the bundled demo dataset (synthetic, deterministic).

    python scripts/make_demo_data.py

Writes CSVs to src/bioharness/demo/. The data are simulated: an inflammation
experiment where drug_a induces IL6/CXCL8/TNF and drug_b suppresses them,
plus a Benchling-warehouse-shaped export of a plasmid screen.
"""

from pathlib import Path

import numpy as np
import pandas as pd

rng = np.random.default_rng(20261201)
OUT = Path(__file__).resolve().parents[1] / "src" / "bioharness" / "demo"
DATA = OUT / "data"
BENCH = OUT / "benchling"
DATA.mkdir(parents=True, exist_ok=True)
BENCH.mkdir(parents=True, exist_ok=True)

GENES = [
    "IL6", "CXCL8", "TNF", "IL1B", "CCL2", "NFKBIA", "PTGS2", "SOCS3", "ICAM1", "IL10",
    "GAPDH", "ACTB", "B2M", "MKI67", "TOP2A", "CCNB1", "TP53", "CDKN1A", "MDM2", "BAX",
    "HMOX1", "NQO1", "TXNRD1", "GCLM", "SLC7A11", "VEGFA", "HIF1A", "LDHA", "PGK1", "ENO1",
    "COL1A1", "COL3A1", "FN1", "ACTA2", "TAGLN", "VIM", "CDH1", "EPCAM", "KRT8", "KRT18",
    "STAT1", "IRF1", "ISG15", "MX1", "OAS1", "IFIT1", "CXCL10", "GBP1", "HLA-A", "HLA-B",
    "MYC", "JUN", "FOS", "EGR1", "ATF3", "DUSP1", "KLF4", "ZFP36", "IER3", "GADD45B",
]
INFLAM = {"IL6": 2.6, "CXCL8": 2.2, "TNF": 1.8, "IL1B": 1.6, "CCL2": 1.4, "NFKBIA": 1.1, "PTGS2": 1.3, "SOCS3": 1.0, "ICAM1": 0.9}
IFN = {"STAT1": 1.2, "IRF1": 1.0, "ISG15": 1.8, "MX1": 1.5, "OAS1": 1.3, "IFIT1": 1.7, "CXCL10": 2.0, "GBP1": 1.1}

# ---- samples
rows = []
i = 0
for trt in ["vehicle", "drug_a", "drug_b"]:
    for tp in [6, 24]:
        for rep in range(1, 7):
            i += 1
            rows.append({
                "sample_id": f"S{i:02d}",
                "treatment": trt,
                "dose_um": 0.0 if trt == "vehicle" else 10.0,
                "timepoint_h": tp,
                "replicate": rep,
                "sex": "F" if rep % 2 else "M",
                "batch": f"B{1 + (rep - 1) // 3}",
                "donor_name": f"Donor {chr(64 + rep)}",  # fake PII, masked in harness.yaml
                "viability_pct": None,
            })
samples = pd.DataFrame(rows)
base_v = {"vehicle": 96, "drug_a": 88, "drug_b": 81}
samples["viability_pct"] = [
    round(float(np.clip(rng.normal(base_v[t] - (4 if tp == 24 and t != "vehicle" else 0), 2.5), 0, 100)), 1)
    for t, tp in zip(samples.treatment, samples.timepoint_h)
]
samples.loc[samples.sample_id == "S29", "viability_pct"] = np.nan  # one missing value, on purpose
samples.to_csv(DATA / "samples.csv", index=False)

# ---- expression (long format)
base = {g: rng.uniform(3, 11) for g in GENES}
base.update({"GAPDH": 12.5, "ACTB": 12.8, "B2M": 11.9})
batch_eff = {"B1": 0.0, "B2": 0.25}
expr = []
for s in samples.itertuples():
    for g in GENES:
        mu = base[g] + batch_eff[s.batch]
        scale = 1.0 if s.timepoint_h == 24 else 0.55
        if s.treatment == "drug_a":
            mu += scale * INFLAM.get(g, 0) + scale * 0.6 * IFN.get(g, 0)
        elif s.treatment == "drug_b":
            mu -= scale * 0.6 * INFLAM.get(g, 0)
            mu += scale * (0.9 if g in {"CDKN1A", "MDM2", "BAX", "GADD45B"} else 0)
            mu -= scale * (1.0 if g in {"MKI67", "TOP2A", "CCNB1"} else 0)
        expr.append({"sample_id": s.sample_id, "gene": g, "log2_cpm": round(float(rng.normal(mu, 0.35)), 3)})
pd.DataFrame(expr).to_csv(DATA / "expression.csv", index=False)

# ---- differential expression: drug_a vs vehicle at 24 h (genome-scale, synthetic)
n_bg = 3000
de = pd.DataFrame({"gene": [f"GENE{i:04d}" for i in range(1, n_bg + 1)]})
de["log2_fold_change"] = rng.normal(0, 0.35, n_bg)
de["base_mean"] = np.round(10 ** rng.uniform(0.5, 4, n_bg), 1)
z = de["log2_fold_change"] / 0.25
from scipy import stats  # noqa: E402

de["pvalue"] = 2 * stats.norm.sf(np.abs(z + rng.normal(0, 0.6, n_bg)))
real = []
for g in GENES:
    fc = INFLAM.get(g, 0) + 0.6 * IFN.get(g, 0) + rng.normal(0, 0.12)
    p = 10 ** -(abs(fc) * rng.uniform(4, 7)) if abs(fc) > 0.5 else rng.uniform(0.05, 0.9)
    real.append({"gene": g, "log2_fold_change": fc, "base_mean": round(float(10 ** rng.uniform(1.5, 4.5)), 1), "pvalue": p})
de = pd.concat([pd.DataFrame(real), de], ignore_index=True)
m = len(de)
order = np.argsort(de["pvalue"].values)
ranked = de["pvalue"].values[order] * m / np.arange(1, m + 1)
padj = np.minimum.accumulate(ranked[::-1])[::-1].clip(max=1)
de.loc[order, "padj"] = padj
de["contrast"] = "drug_a_vs_vehicle_24h"
de["log2_fold_change"] = de["log2_fold_change"].round(4)
de[["contrast", "gene", "base_mean", "log2_fold_change", "pvalue", "padj"]].to_csv(DATA / "de_results.csv", index=False, float_format="%.6g")

# ---- dose response
dr = []
for comp, ic50, hill in [("drug_a", 8.0, 1.2), ("drug_b", 1.5, 1.0), ("drug_c", 40.0, 0.8)]:
    for conc in [0.01, 0.03, 0.1, 0.3, 1, 3, 10, 30, 100]:
        for rep in (1, 2, 3):
            v = 100 / (1 + (conc / ic50) ** hill)
            dr.append({"compound": comp, "concentration_um": conc, "replicate": rep,
                       "viability_pct": round(float(np.clip(rng.normal(v, 3.5), 0, 110)), 1)})
pd.DataFrame(dr).to_csv(DATA / "dose_response.csv", index=False)

# ---- Benchling-warehouse-shaped mock (CSV per table; `bioharness demo` loads them into a
# DuckDB file under schema `public`, which is where the real warehouse keeps them)
users = pd.DataFrame({"id": ["ent_u1", "ent_u2"], "name": ["Lab User 1", "Lab User 2"], "handle": ["user1", "user2"]})
project = pd.DataFrame({"id": ["src_p1"], "name": ["IL6 reporter screen"]})
plasmids = []
for i, (gene, backbone) in enumerate([("IL6", "pGL4"), ("IL6", "pGL4"), ("CXCL8", "pGL4"), ("TNF", "pGL4"), ("NFKBIA", "pGL4"), ("none", "pGL4")], 1):
    plasmids.append({
        "id": f"seq_{i:04d}", "name": f"pRep-{gene}-{i}", "file_registry_id$": f"PLS{i:03d}",
        "insert_gene": gene, "backbone": backbone, "project_id$": "src_p1",
        "creator_id$": "ent_u1", "created_at$": f"2026-10-{i:02d}T10:00:00Z", "archived$": False,
    })
plasmid = pd.DataFrame(plasmids)
entries = pd.DataFrame([
    {"id": f"etr_{i}", "name": f"Reporter assay run {i}", "display_id": f"EXP26{i:03d}", "project_id$": "src_p1",
     "creator_id$": "ent_u2", "created_at$": f"2026-11-{i * 3:02d}T09:00:00Z", "review_status": "ACCEPTED" if i < 3 else "IN_PROGRESS"}
    for i in (1, 2, 3)
])
res = []
k = 0
effect = {"IL6": 3.2, "CXCL8": 2.4, "TNF": 1.8, "NFKBIA": 1.3, "none": 1.0}
for e in entries.itertuples():
    for p in plasmid.itertuples():
        for stim in ["unstimulated", "LPS"]:
            for rep in (1, 2, 3):
                k += 1
                fold = effect[p.insert_gene] if stim == "LPS" else 1.0
                res.append({
                    "id": f"res_{k:05d}", "entry_id$": e.id, "plasmid": p.id, "stimulus": stim, "replicate": rep,
                    "luminescence_rlu": round(float(rng.lognormal(np.log(12000 * fold), 0.15)), 0),
                    "cell_line": "HEK293T", "created_at$": e._6, "archived$": False,
                })
results = pd.DataFrame(res)
raw = results.copy()
archived = raw.sample(6, random_state=1).index
raw.loc[archived, "archived$"] = True
raw.loc[archived, "luminescence_rlu"] = raw.loc[archived, "luminescence_rlu"] * 9  # bad wells, archived
results = raw[~raw["archived$"]]
for name, df in {
    "user": users, "project": project, "plasmid": plasmid, "plasmid$raw": plasmid,
    "entry": entries, "entry$raw": entries,
    "luciferase_reporter_assay": results, "luciferase_reporter_assay$raw": raw,
}.items():
    df.to_csv(BENCH / f"{name}.csv", index=False)
print("wrote", sorted(p.name for p in DATA.iterdir()), sorted(p.name for p in BENCH.iterdir()))
