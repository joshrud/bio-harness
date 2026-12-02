"""``bioharness demo --dataset showcase``: one small, synthetic dataset per domain, in native formats.

Everything is generated from a fixed seed at demo time (nothing large ships in the wheel), and every
dataset carries a real, known signal so the analyses have something to find:

- clinical/   ADaM-style SAS transport files (ADSL, ADTTE, ADAE) plus tumour response: the drug arm
              lives longer (HR about 0.6) and responds more; PD-L1-high patients benefit most.
- genomics/   GWAS summary statistics with three genome-wide loci, and a somatic MAF of 80 tumours.
- omics/      label-free proteomics intensities (wide, with missing values) where 20 proteins rise
              with treatment, and a single-cell AnnData file with four PBMC-like clusters.
- microbiome/ one MetaPhlAn profile per stool sample (stacked into one table), with a case/control
              shift towards Proteobacteria.
- flow/       four FCS files (two donors, stimulated or not); stimulation expands CD8 T cells.
- assays/     an ELISA plate read exported from a reader as a 96-well grid in Excel, with its plate
              map; cell viability dose-response for four compounds; qPCR Ct values; PK concentrations.

All names, compounds and subjects are invented.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ARMS = ("Placebo", "Drug X")


def _clinical(out: Path, rng: np.random.Generator) -> None:
    import pyreadstat

    n = 240
    arm = rng.permutation(np.repeat(ARMS, n // 2))
    pdl1 = rng.choice(["High", "Low"], n, p=[0.4, 0.6])
    adsl = pd.DataFrame({
        "STUDYID": "DEMO-301", "USUBJID": [f"DEMO-301-{i:04d}" for i in range(1, n + 1)],
        "SITEID": rng.choice(["101", "102", "205", "310"], n), "ARM": arm, "TRT01A": arm,
        "AGE": np.clip(rng.normal(63, 9, n).round(), 30, 88), "SEX": rng.choice(["F", "M"], n),
        "ECOG": rng.choice([0.0, 1.0], n, p=[0.55, 0.45]), "STAGE": rng.choice(["III", "IV"], n, p=[0.3, 0.7]),
        "REGION": rng.choice(["North America", "Europe", "Asia"], n, p=[0.4, 0.35, 0.25]),
        "PDL1": pdl1, "ITTFL": "Y", "SAFFL": np.where(rng.random(n) < 0.98, "Y", "N"),
    })
    drug = adsl.ARM.eq("Drug X").to_numpy()
    hr = np.where(drug, np.where(pdl1 == "High", 0.45, 0.8), 1.0) * np.where(adsl.ECOG == 1, 1.4, 1.0)
    rows = []
    for param, base in (("OS", 14.0), ("PFS", 6.0)):
        t = rng.exponential(base / hr)
        c = rng.uniform(6, 36, n)
        for i in range(n):
            rows.append({"USUBJID": adsl.USUBJID[i], "PARAMCD": param,
                         "PARAM": "Overall Survival (months)" if param == "OS" else "Progression-Free Survival (months)",
                         "AVAL": round(float(min(t[i], c[i])), 2), "CNSR": float(t[i] > c[i])})
    adtte = pd.DataFrame(rows)
    ae_terms = [("Nausea", "Gastrointestinal disorders", 0.25, 0.35), ("Fatigue", "General disorders", 0.3, 0.4),
                ("Rash", "Skin and subcutaneous tissue disorders", 0.08, 0.3),
                ("Diarrhoea", "Gastrointestinal disorders", 0.15, 0.25), ("Anaemia", "Blood and lymphatic system disorders", 0.1, 0.12),
                ("ALT increased", "Investigations", 0.04, 0.15), ("Pneumonitis", "Respiratory disorders", 0.01, 0.06)]
    ae = []
    for i in range(n):
        for term, soc, p0, p1 in ae_terms:
            if rng.random() < (p1 if drug[i] else p0):
                ae.append({"USUBJID": adsl.USUBJID[i], "TRTA": adsl.TRT01A[i], "AEDECOD": term, "AEBODSYS": soc,
                           "AETOXGR": float(rng.choice([1, 2, 3], p=[0.6, 0.3, 0.1])), "TRTEMFL": "Y",
                           "ASTDY": float(rng.integers(1, 200))})
    adae = pd.DataFrame(ae)
    labels = {"STUDYID": "Study Identifier", "USUBJID": "Unique Subject Identifier", "SITEID": "Study Site Identifier",
              "ARM": "Description of Planned Arm", "TRT01A": "Actual Treatment for Period 01", "AGE": "Age (years)",
              "SEX": "Sex", "ECOG": "Baseline ECOG Performance Status", "STAGE": "Disease Stage at Baseline",
              "REGION": "Geographic Region", "PDL1": "PD-L1 Expression Group", "ITTFL": "Intent-To-Treat Population Flag",
              "SAFFL": "Safety Population Flag", "PARAMCD": "Parameter Code", "PARAM": "Parameter",
              "AVAL": "Analysis Value", "CNSR": "Censor (1 = censored, 0 = event)", "TRTA": "Actual Treatment",
              "AEDECOD": "Dictionary-Derived Term", "AEBODSYS": "Body System or Organ Class",
              "AETOXGR": "Analysis Toxicity Grade", "TRTEMFL": "Treatment Emergent Analysis Flag",
              "ASTDY": "Analysis Start Relative Day"}
    for name, df in (("adsl", adsl), ("adtte", adtte), ("adae", adae)):
        pyreadstat.write_xport(df, str(out / f"{name}.xpt"), table_name=name.upper(),
                               column_labels=[labels[c] for c in df.columns])
    shrink = rng.normal(np.where(drug, np.where(pdl1 == "High", -40, -18), 5), 25)
    shrink = np.clip(shrink, -100, 120).round(1)
    bor = np.select([shrink <= -30, shrink >= 20], ["PR", "PD"], "SD")
    bor = np.where(shrink <= -95, "CR", bor)
    weeks = np.clip(rng.gamma(np.where(drug, 4, 2.5), 8), 2, 104).round(1)
    pd.DataFrame({"usubjid": adsl.USUBJID, "arm": adsl.ARM, "best_pct_change": shrink, "best_response": bor,
                  "weeks_on_treatment": weeks, "ongoing": rng.random(n) < 0.25}).to_csv(out / "tumor_response.csv", index=False)


def _genomics(out: Path, rng: np.random.Generator) -> None:
    sizes = [249, 243, 198, 191, 182, 171, 159, 146, 141, 136, 135, 133, 115, 107, 102, 90, 83, 80, 59, 64, 47, 51]
    frames = []
    for chrom, mb in enumerate(sizes, start=1):
        m = mb * 8
        bp = np.sort(rng.choice(mb * 1_000_000, m, replace=False)) + 1
        frames.append(pd.DataFrame({"CHR": chrom, "BP": bp}))
    df = pd.concat(frames, ignore_index=True)
    k = len(df)
    df["SNP"] = [f"rs{1000000 + i * 7}" for i in range(k)]
    df["A1"] = rng.choice(list("ACGT"), k)
    df["A2"] = [{"A": "G", "C": "T", "G": "A", "T": "C"}[a] for a in df.A1]
    df["EAF"] = rng.uniform(0.05, 0.95, k).round(3)
    df["N"] = 48210
    z = rng.normal(0, 1.03, k)  # slight inflation, lambda_gc about 1.06
    for chrom, centre, peak in ((1, 109_800_000, 14.0), (2, 21_200_000, 9.5), (19, 45_400_000, 22.0)):
        idx = np.where((df.CHR == chrom) & (abs(df.BP - centre) < 400_000))[0]
        z[idx] = peak * np.exp(-abs(df.BP.iloc[idx] - centre) / 120_000) * rng.choice([-1, 1]) + rng.normal(0, 0.7, len(idx))
    se = 1 / np.sqrt(2 * df.EAF * (1 - df.EAF) * df.N)
    df["BETA"] = (z * se).round(5)
    df["SE"] = se.round(5)
    from scipy.stats import norm

    df["P"] = [f"{p:.3g}" for p in 2 * norm.sf(abs(z))]
    df[["CHR", "BP", "SNP", "A1", "A2", "EAF", "BETA", "SE", "P", "N"]].to_csv(out / "ldl_gwas_sumstats.tsv", sep="\t", index=False)

    genes = {"TP53": 0.5, "KRAS": 0.3, "EGFR": 0.15, "PIK3CA": 0.18, "APC": 0.12, "SMAD4": 0.1, "CDKN2A": 0.14,
             "ARID1A": 0.09, "STK11": 0.11, "KEAP1": 0.08, "BRAF": 0.06, "NF1": 0.07}
    classes = ["Missense_Mutation", "Nonsense_Mutation", "Frame_Shift_Del", "Frame_Shift_Ins", "Splice_Site", "In_Frame_Del"]
    rows = []
    for s in range(80):
        tsb = f"TUM-{s + 1:03d}"
        for g, f in genes.items():
            if g == "EGFR" and any(r["Tumor_Sample_Barcode"] == tsb and r["Hugo_Symbol"] == "KRAS" for r in rows):
                continue  # mutual exclusivity
            if rng.random() < f:
                vc = rng.choice(classes, p=[0.6, 0.12, 0.1, 0.06, 0.07, 0.05]) if g != "KRAS" else "Missense_Mutation"
                depth = int(rng.integers(40, 400))
                rows.append({"Hugo_Symbol": g, "Chromosome": "17" if g == "TP53" else "12", "Start_Position": int(rng.integers(1e6, 9e7)),
                             "Variant_Classification": vc, "Variant_Type": "SNP" if "Frame" not in vc else "DEL",
                             "Tumor_Sample_Barcode": tsb, "HGVSp_Short": "p.G12D" if g == "KRAS" else f"p.X{int(rng.integers(1, 900))}X",
                             "t_depth": depth, "t_alt_count": int(depth * rng.uniform(0.05, 0.6))})
    pd.DataFrame(rows).to_csv(out / "tumors.maf", sep="\t", index=False)


def _omics(out: Path, rng: np.random.Generator) -> None:
    n_prot = 600
    samples = [f"{c}_{i}" for c in ("ctrl", "treated") for i in range(1, 5)]
    base = rng.normal(24, 2.5, n_prot)
    eff = np.zeros(n_prot)
    eff[:12] = rng.uniform(1.2, 3, 12)
    eff[12:20] = -rng.uniform(1.2, 2.5, 8)
    genes = [f"PRT{i:04d}" for i in range(n_prot)]
    genes[:6] = ["IFIT1", "ISG15", "MX1", "OAS1", "STAT1", "IRF7"]
    wide = {"Protein IDs": [f"P{10000 + i}" for i in range(n_prot)], "Gene names": genes}
    for s in samples:
        log2 = base + (eff if s.startswith("treated") else 0) + rng.normal(0, 0.35, n_prot)
        val = 2 ** log2
        missing = rng.random(n_prot) < 1 / (1 + np.exp((log2 - 21) * 2))  # low intensities go missing
        val[missing] = np.nan
        wide[f"LFQ intensity {s}"] = val.round(0)
    pd.DataFrame(wide).to_csv(out / "proteomics_lfq.csv", index=False)
    pd.DataFrame({"sample": samples, "condition": [s.split("_")[0] for s in samples],
                  "batch": ["b1", "b2"] * 4}).to_csv(out / "proteomics_samples.csv", index=False)

    import anndata as ad
    import scipy.sparse as sp

    types = {"CD4 T": (["CD3E", "CD4", "IL7R"], 500), "CD8 T": (["CD3E", "CD8A", "GZMB"], 350),
             "B": (["MS4A1", "CD79A", "CD19"], 250), "Monocyte": (["LYZ", "CD14", "S100A8"], 400)}
    markers = sorted({g for gs, _ in types.values() for g in gs})
    var = markers + [f"GENE{i:03d}" for i in range(150 - len(markers))]
    cells, labels, X = [], [], []
    centres = {"CD4 T": (-4, 2), "CD8 T": (-2, 5), "B": (5, 4), "Monocyte": (3, -4)}
    emb = []
    for t, (gs, k) in types.items():
        lam = np.full(len(var), 0.3)
        for g in gs:
            lam[var.index(g)] = 6
        X.append(rng.poisson(lam * rng.gamma(4, 0.25, (k, 1))))
        labels += [t] * k
        emb.append(rng.normal(centres[t], 0.8, (k, 2)))
    counts = np.vstack(X)
    n = len(labels)
    donor = rng.choice(["D1", "D2", "D3"], n)
    obs = pd.DataFrame({"cell_type": pd.Categorical(labels), "donor": pd.Categorical(donor),
                        "condition": pd.Categorical(np.where(np.isin(donor, ["D1", "D2"]), "healthy", "disease")),
                        "n_counts": counts.sum(1), "n_genes": (counts > 0).sum(1),
                        "pct_mito": rng.beta(2, 60, n).round(4) * 100}, index=[f"cell{i:05d}" for i in range(n)])
    norm = np.log1p(counts / counts.sum(1, keepdims=True) * 1e4)
    a = ad.AnnData(X=sp.csr_matrix(norm.astype(np.float32)), obs=obs, var=pd.DataFrame(index=var))
    a.layers["counts"] = sp.csr_matrix(counts.astype(np.float32))
    a.obsm["X_umap"] = np.vstack(emb)
    a.write_h5ad(out / "pbmc_scrna.h5ad")


def _microbiome(out: Path, rng: np.random.Generator) -> None:
    taxa = [("Firmicutes", "Faecalibacterium", "prausnitzii"), ("Firmicutes", "Roseburia", "intestinalis"),
            ("Firmicutes", "Ruminococcus", "bromii"), ("Bacteroidetes", "Bacteroides", "vulgatus"),
            ("Bacteroidetes", "Bacteroides", "fragilis"), ("Bacteroidetes", "Prevotella", "copri"),
            ("Actinobacteria", "Bifidobacterium", "longum"), ("Proteobacteria", "Escherichia", "coli"),
            ("Proteobacteria", "Klebsiella", "pneumoniae"), ("Verrucomicrobia", "Akkermansia", "muciniphila"),
            ("Firmicutes", "Streptococcus", "salivarius"), ("Firmicutes", "Enterococcus", "faecalis")]
    meta = []
    for s in range(1, 17):
        grp = "IBD" if s <= 8 else "control"
        w = rng.dirichlet(np.ones(len(taxa)) * 0.8) * 100
        if grp == "IBD":
            w[[7, 8, 11]] *= 6
            w[[0, 1]] *= 0.3
        w = w / w.sum() * 100
        lines = ["#mpa_vJan21_CHOCOPhlAnSGB_202103", f"#SampleID\tstool_{s:02d}",
                 "#clade_name\tNCBI_tax_id\trelative_abundance\tadditional_species"]
        lines.append("k__Bacteria\t2\t100.0\t")
        phyla: dict[str, float] = {}
        for (p, g, sp), v in zip(taxa, w):
            phyla[p] = phyla.get(p, 0) + v
        for p, v in phyla.items():
            lines.append(f"k__Bacteria|p__{p}\t2|1\t{v:.5f}\t")
        for (p, g, sp), v in zip(taxa, w):
            lines.append(f"k__Bacteria|p__{p}|g__{g}\t2|1|1\t{v:.5f}\t")
            lines.append(f"k__Bacteria|p__{p}|g__{g}|s__{g}_{sp}\t2|1|1|1\t{v:.5f}\t")
        (out / f"stool_{s:02d}_metaphlan.txt").write_text("\n".join(lines) + "\n")
        meta.append({"file": f"stool_{s:02d}_metaphlan.txt", "sample": f"stool_{s:02d}", "group": grp,
                     "age": int(rng.integers(20, 70)), "antibiotics_3mo": bool(rng.random() < 0.2)})
    pd.DataFrame(meta).to_csv(out / "microbiome_samples.csv", index=False)


def _flow(out: Path, rng: np.random.Generator) -> None:
    import flowio

    for donor in ("D1", "D2"):
        for stim in ("unstim", "stim"):
            n = 6000
            t = rng.random(n) < 0.6
            cd8_frac = 0.45 if stim == "stim" else 0.3
            cd8 = t & (rng.random(n) < cd8_frac)
            cd4 = t & ~cd8
            ev = np.column_stack([
                rng.normal(60000, 12000, n), rng.normal(25000, 8000, n),
                np.where(t, rng.lognormal(8.5, 0.4, n), rng.lognormal(5, 0.6, n)),
                np.where(cd4, rng.lognormal(8, 0.4, n), rng.lognormal(4.5, 0.7, n)),
                np.where(cd8, rng.lognormal(8.3, 0.4, n), rng.lognormal(4.5, 0.7, n)),
            ]).clip(1, 262143).astype(np.float32)
            with open(out / f"{donor}_{stim}.fcs", "wb") as fh:
                flowio.create_fcs(fh, ev.flatten(), ["FSC-A", "SSC-A", "FL1-A", "FL2-A", "FL3-A"],
                                  opt_channel_names=[None, None, "CD3", "CD4", "CD8"])


def _assays(out: Path, rng: np.random.Generator) -> None:
    # ELISA: standards in columns 1-2, blanks in 12, 40 unknowns in duplicate
    four_pl = lambda x: 0.06 + (2.9 - 0.06) / (1 + (310 / np.maximum(x, 1e-9)) ** 1.15)  # noqa: E731
    std = [2000, 1000, 500, 250, 125, 62.5, 31.25, 0]
    layout, od = {}, {}
    rows = "ABCDEFGH"
    for i, r in enumerate(rows):
        for c in (1, 2):
            layout[f"{r}{c:02d}"] = ("standard", f"STD{i + 1}", std[i])
        layout[f"{r}12"] = ("blank", "blank", None)
    unknown = 3
    true = {}
    for c in range(3, 12):
        for r in range(0, 8, 2):
            if unknown > 42:
                break
            sid = f"SER-{unknown:03d}"
            true[sid] = float(rng.lognormal(5.2, 0.9))
            for rr in (rows[r], rows[r + 1]):
                layout[f"{rr}{c:02d}"] = ("sample", sid, None)
            unknown += 1
    for w, (kind, sid, conc) in layout.items():
        x = conc if kind == "standard" else (0 if kind == "blank" else true[sid])
        od[w] = float(four_pl(x) * rng.normal(1, 0.03))
    grid = [["Plate 1 - IL-6 ELISA, 450 nm"] + [None] * 12, [None] + list(range(1, 13))]
    for r in rows:
        grid.append([r] + [round(od.get(f"{r}{c:02d}", np.nan), 4) if f"{r}{c:02d}" in od else None for c in range(1, 13)])
    pmap = pd.DataFrame([{"well": w, "type": k, "sample_id": s, "nominal_pg_ml": c} for w, (k, s, c) in sorted(layout.items())])
    with pd.ExcelWriter(out / "il6_elisa.xlsx") as xw:
        pd.DataFrame(grid).to_excel(xw, sheet_name="Plate read", header=False, index=False)
        pmap.to_excel(xw, sheet_name="Plate map", index=False)
    pd.DataFrame({"sample_id": list(true), "patient_group": rng.choice(["responder", "non-responder"], len(true)),
                  "visit": rng.choice(["baseline", "week 4"], len(true))}).to_csv(out / "elisa_samples.csv", index=False)

    doses = [0.001, 0.003, 0.01, 0.03, 0.1, 0.3, 1, 3, 10, 30]
    dr = []
    for cpd, ic50, hill, bottom in (("CPD-101", 0.08, 1.2, 5), ("CPD-102", 0.9, 1.0, 10), ("CPD-103", 6, 1.5, 30),
                                    ("staurosporine", 0.01, 1.1, 0)):
        for d in doses:
            for rep in (1, 2, 3):
                v = bottom + (100 - bottom) / (1 + (d / ic50) ** hill) + rng.normal(0, 4)
                dr.append({"compound": cpd, "conc_uM": d, "replicate": rep, "viability_pct": round(v, 1), "cell_line": "A549"})
    pd.DataFrame(dr).to_csv(out / "viability_dose_response.csv", index=False)

    qp = []
    for grp, fold in (("vehicle", 1.0), ("drug_1uM", 4.0), ("drug_10uM", 11.0)):
        for b in (1, 2, 3):
            ref = rng.normal(18, 0.3)
            for rep in (1, 2, 3):
                qp.append({"sample": f"{grp}_{b}", "treatment": grp, "target": "GAPDH", "tech_rep": rep, "ct": round(ref + rng.normal(0, 0.1), 2)})
                qp.append({"sample": f"{grp}_{b}", "treatment": grp, "target": "CXCL10", "tech_rep": rep,
                           "ct": round(ref + 9 - np.log2(fold) + rng.normal(0, 0.25), 2)})
    pd.DataFrame(qp).to_csv(out / "qpcr_ct.csv", index=False)

    times = [0, 0.25, 0.5, 1, 2, 4, 6, 8, 12, 24, 48]
    pk = []
    for i in range(18):
        dose = (10, 30, 100)[i // 6]
        ka, ke, v = rng.lognormal(np.log(1.5), 0.2), rng.lognormal(np.log(0.12), 0.25), rng.lognormal(np.log(40), 0.2)
        for t in times:
            c = dose * ka / (v * (ka - ke)) * (np.exp(-ke * t) - np.exp(-ka * t)) * 1000 * rng.normal(1, 0.08)
            pk.append({"subject": f"PK-{i + 1:02d}", "dose_mg": dose, "time_h": t,
                       "conc_ng_ml": None if c < 2 else round(c, 2), "blq": bool(c < 2)})
    pd.DataFrame(pk).to_csv(out / "pk_concentrations.csv", index=False)


SHOWCASE_DICTIONARY: dict[str, Any] = {
    "tables": {
        "adsl": {"description": "Subject-level clinical trial data (ADaM ADSL, synthetic): one row per patient, 2 arms, PD-L1 group."},
        "adtte": {"description": "Time-to-event (ADaM ADTTE): PARAMCD OS or PFS, AVAL in months, CNSR 1 = censored. Filter on PARAMCD."},
        "adae": {"description": "Adverse events (ADaM ADAE): one row per event. Count DISTINCT USUBJID for patient-level rates."},
        "tumor_response": {"description": "Best % change in tumour size (RECIST), best overall response and weeks on treatment, per patient."},
        "ldl_gwas_sumstats": {"description": "GWAS summary statistics for LDL cholesterol (synthetic, GRCh37 positions), one row per SNP."},
        "tumors": {"description": "Somatic mutations (MAF) for 80 tumours: one row per mutation."},
        "proteomics_lfq": {"description": "Label-free protein quantification, WIDE: one row per protein, one 'LFQ intensity <sample>' column per sample. Missing = not detected. UNPIVOT to long and join proteomics_samples."},
        "proteomics_samples": {"description": "Sample sheet for proteomics_lfq: sample, condition (ctrl/treated), batch."},
        "metaphlan_profiles": {"description": "MetaPhlAn relative abundances (%) for 16 stool samples, stacked; `file` joins microbiome_samples. Filter rank = 'species' or 'genus'."},
        "microbiome_samples": {"description": "Sample sheet for the stool metagenomes: IBD vs control, age, recent antibiotics."},
        "fcs_events": {"description": "Flow cytometry events from four FCS files (donor x stimulated or not), stacked; `file` names the tube. Channels CD3, CD4, CD8."},
        "il6_elisa_plate_read": {"description": "IL-6 ELISA optical density at 450 nm, long format from a 96-well plate grid (one row per well)."},
        "il6_elisa_plate_map": {"description": "Plate map: what is in each well (standard with nominal pg/mL, sample id, or blank)."},
        "elisa_samples": {"description": "Serum sample annotations for the ELISA unknowns."},
        "viability_dose_response": {"description": "Cell viability (% of DMSO) for four compounds at 10 concentrations (µM), triplicates."},
        "qpcr_ct": {"description": "qPCR Ct values: CXCL10 target, GAPDH reference, three treatments x three biological replicates x three technical replicates."},
        "pk_concentrations": {"description": "Plasma drug concentrations (ng/mL) after a single oral dose of 10, 30 or 100 mg; null when below the limit of quantification (blq)."},
        "pbmc_scrna_obs": {"description": "Single-cell metadata from pbmc_scrna.h5ad: one row per cell with cell_type, donor, condition, QC metrics and UMAP_1/UMAP_2."},
        "pbmc_scrna_expression": {"description": "Single-cell log-normalised expression from pbmc_scrna.h5ad, long (cell, gene, value), zeros left out."},
    }
}

SHOWCASE_EXAMPLES = [
    {"question": "Kaplan-Meier of overall survival by arm", "sql": "SELECT s.USUBJID, s.ARM, t.AVAL, t.CNSR, s.PDL1 FROM adtte t JOIN adsl s USING (USUBJID) WHERE t.PARAMCD = 'OS' AND s.ITTFL = 'Y'"},
    {"question": "Proteomics in long format with conditions", "sql": "SELECT \"Gene names\" AS gene, replace(name, 'LFQ intensity ', '') AS sample, value AS intensity, s.condition FROM (UNPIVOT proteomics_lfq ON COLUMNS('LFQ intensity .*') INTO NAME name VALUE value) JOIN proteomics_samples s ON s.sample = replace(name, 'LFQ intensity ', '')"},
    {"question": "Species abundances with sample groups", "sql": "SELECT m.file, m.taxon, m.relative_abundance, s.\"group\" FROM metaphlan_profiles m JOIN microbiome_samples s USING (file) WHERE m.rank = 'species'"},
]

SHOWCASE_QUESTIONS = [
    "Does Drug X improve overall survival? Show the Kaplan-Meier curves and the hazard ratio.",
    "Forest plot of the treatment effect on OS by PD-L1, ECOG, sex and region",
    "Waterfall plot of best tumour shrinkage, coloured by best response",
    "Manhattan and QQ plot of the LDL GWAS; which loci are genome-wide significant?",
    "Oncoprint of the most frequently mutated genes",
    "Which proteins change with treatment? Volcano plot please",
    "UMAP of the PBMCs coloured by cell type, and a dot plot of the marker genes",
    "Is the gut microbiome different in IBD? Diversity, composition and PCoA",
    "What percent of T cells are CD8+ in stimulated vs unstimulated tubes?",
    "Fit the IL-6 ELISA standard curve and give me concentrations for every sample",
    "IC50s for the four compounds, with curves",
    "Fold change of CXCL10 by treatment from the qPCR",
    "PK parameters (Cmax, AUC, half-life) by dose, and is exposure dose-proportional?",
]


def write_showcase(project: Path, seed: int = 2026) -> Path:
    rng = np.random.default_rng(seed)
    data = project / "data"
    parts = {"clinical": _clinical, "genomics": _genomics, "omics": _omics, "microbiome": _microbiome,
             "flow": _flow, "assays": _assays}
    for sub, fn in parts.items():
        d = data / sub
        d.mkdir(parents=True, exist_ok=True)
        fn(d, rng)
    return data
