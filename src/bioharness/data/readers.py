"""Readers for bio file formats DuckDB can't read natively.

Each reader turns one file into one or more tables (pandas DataFrames). The data
engine caches them as Parquet under ``.bioharness/cache`` (keyed on path, size,
mtime and options) and exposes them as read-only views, so the assistant queries a
VCF, an .h5ad or an FCS file with the same SQL as a CSV. The original file is never
modified.

A reader returns ``Converted``: ``tables`` maps a suffix ("" for the main table)
to a DataFrame; ``labels`` holds column descriptions (SAS/SPSS labels, FCS marker
names) that flow into the data dictionary; ``notes`` explain caps or choices.

Add a format: write ``def read_xxx(path, opts) -> Converted`` and register its
suffixes with ``@reader(".xxx", ...)``.
"""

from __future__ import annotations

import gzip
import io
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd


@dataclass
class Converted:
    tables: dict[str, pd.DataFrame]
    labels: dict[str, dict[str, str]] = field(default_factory=dict)  # table suffix -> column -> label
    notes: list[str] = field(default_factory=list)


READERS: dict[str, Callable[[Path, dict], Converted]] = {}
#: Formats that are only worth reading for their content shape, chosen with ``options: {format: ...}``
FORMATS: dict[str, Callable[[Path, dict], Converted]] = {}


def reader(*suffixes: str, fmt: str | None = None):
    def deco(fn):
        for s in suffixes:
            READERS[s] = fn
        if fmt:
            FORMATS[fmt] = fn
        return fn

    return deco


def match(path: Path, options: dict | None = None) -> Callable[[Path, dict], Converted] | None:
    """The reader for a file, by explicit ``format`` option, by suffix (longest first), or by sniffing."""
    fmt = (options or {}).get("format")
    if fmt:
        if fmt not in FORMATS:
            raise ValueError(f"Unknown format '{fmt}'. Known: {sorted(FORMATS)}")
        return FORMATS[fmt]
    name = path.name.lower()
    for suf in sorted(READERS, key=len, reverse=True):
        if name.endswith(suf):
            return READERS[suf]
    if name.endswith((".txt", ".tsv", ".txt.gz", ".tsv.gz")):
        head = _head(path)
        if head.startswith("#mpa") or head.startswith("#SampleID\tMetaphlan"):
            return FORMATS["metaphlan"]
        if head.startswith("# Program:featureCounts"):
            return FORMATS["featurecounts"]
        if _looks_like_kraken(head):
            return FORMATS["kraken"]
    if name.endswith((".csv", ".txt", ".tsv")) and _looks_like_plate(_head(path, 8192)):
        return FORMATS["plate"]
    return None


def _looks_like_plate(head: str) -> bool:
    """A plate-reader export: a row 1..12 (or 1..24) followed by a row starting with A."""
    lines = head.splitlines()
    for i, ln in enumerate(lines[:-1]):
        cells = [c.strip().strip('"') for c in re.split(r"[,\t;]", ln)]
        nums = [re.sub(r"\.0+$", "", c) for c in cells if c]
        if nums[:12] == [str(k) for k in range(1, 13)] and len(nums) in (12, 24):
            nxt = [c.strip().strip('"') for c in re.split(r"[,\t;]", lines[i + 1])]
            if nxt and nxt[0].upper() == "A":
                return True
    return False


def _open(path: Path, mode: str = "rt"):
    if str(path).endswith((".gz", ".bgz")):
        return gzip.open(path, mode)
    return open(path, mode)


def _head(path: Path, n: int = 2048) -> str:
    try:
        with _open(path) as f:
            return f.read(n)
    except Exception:
        return ""


def _looks_like_kraken(head: str) -> bool:
    lines = head.splitlines()
    if not lines:
        return False
    p = lines[0].split("\t")
    return (len(p) >= 6 and re.match(r"^\s*\d+(\.\d+)?$", p[0]) is not None and p[1].strip().isdigit()
            and p[2].strip().isdigit() and re.match(r"^[URDKPCOFGS]\d*$", p[-3].strip()) is not None)


def _clean_cols(df: pd.DataFrame) -> pd.DataFrame:
    seen: dict[str, int] = {}
    cols = []
    for c in df.columns:
        c = str(c).strip() or "column"
        if c in seen:
            seen[c] += 1
            c = f"{c}_{seen[c]}"
        else:
            seen[c] = 0
        cols.append(c)
    df.columns = cols
    return df


# ------------------------------------------------------------------ spreadsheets
ROWS96 = list("ABCDEFGH")
ROWS384 = list("ABCDEFGHIJKLMNOP")


def plate_blocks(grid: pd.DataFrame) -> pd.DataFrame:
    """Find every plate-shaped block (row letters A-H/A-P down, 1-12/1-24 across) and make it long:
    one row per well with block, row, col, well, value. Works on raw cell grids (header=None)."""
    g = grid.astype(object).where(grid.notna(), None).values.tolist()

    def num(v):
        return re.sub(r"\.0+$", "", str(v).strip())

    out = []
    block = 0
    for i, row in enumerate(g):
        for j, cell in enumerate(row):
            if num(cell) != "1":
                continue
            # header row: 1..k to the right
            k = 0
            while j + k < len(row) and num(row[j + k]) == str(k + 1):
                k += 1
            if k not in (12, 24) or j == 0:
                continue
            letters = ROWS96 if k == 12 else ROWS384
            r = 0
            while i + 1 + r < len(g) and r < len(letters) and str(g[i + 1 + r][j - 1]).strip().upper() == letters[r]:
                r += 1
            if r not in (8, 16):
                continue
            block += 1
            label = None
            for back in range(1, 3):  # a title just above the block, if any
                if i - back >= 0 and g[i - back][j - 1] not in (None, ""):
                    label = str(g[i - back][j - 1])
                    break
            for rr in range(r):
                for cc in range(k):
                    v = g[i + 1 + rr][j + cc]
                    out.append({"block": block, "block_label": label, "row": letters[rr], "col": cc + 1,
                                "well": f"{letters[rr]}{cc + 1:02d}", "value": v})
    if not out:
        raise ValueError("No plate-shaped block found (expected a header row 1..12 or 1..24 and row letters A-H/A-P)")
    df = pd.DataFrame(out)
    num = pd.to_numeric(df["value"], errors="coerce")
    if num.notna().sum() >= 0.8 * df["value"].notna().sum():
        df["value"] = num
    else:
        df["value"] = df["value"].astype("string")
    return df


@reader(".xlsx", ".xlsm", ".xls")
def read_excel(path: Path, opts: dict) -> Converted:
    sheet = opts.get("sheet")
    skip = opts.get("skiprows")
    if opts.get("format") == "plate" or opts.get("layout") == "plate":
        raw = pd.read_excel(path, sheet_name=sheet if sheet is not None else None, header=None)
        raw = raw if isinstance(raw, dict) else {sheet: raw}
        tables = {}
        for sh, g in raw.items():
            try:
                tables[_sheet_key(sh, len(raw))] = plate_blocks(g)
            except ValueError:
                continue
        if not tables:
            raise ValueError("No plate-shaped block in any sheet")
        return Converted(tables)
    sheets = pd.read_excel(path, sheet_name=sheet if sheet is not None else None, skiprows=skip)
    sheets = sheets if isinstance(sheets, dict) else {sheet: sheets}
    tables, notes = {}, []
    for sh, df in sheets.items():
        df = df.dropna(how="all").dropna(axis=1, how="all")
        if df.empty:
            continue
        unnamed = sum(str(c).startswith("Unnamed") for c in df.columns)
        if unnamed > len(df.columns) / 2 and not opts.get("no_plate_detection"):
            try:  # plate-reader export: make it long, one row per well
                raw = pd.read_excel(path, sheet_name=sh, header=None)
                tables[_sheet_key(sh, len(sheets))] = plate_blocks(raw)
                notes.append(f"sheet '{sh}': plate layout found and converted to one row per well")
                continue
            except ValueError:
                pass
        if unnamed > len(df.columns) / 2:
            notes.append(f"sheet '{sh}': most headers are blank; the real header may be further down (options: skiprows)")
        tables[_sheet_key(sh, len(sheets))] = _clean_cols(_objects_to_str(df))
    return Converted(tables, notes=notes)


def _sheet_key(sheet, n: int) -> str:
    if n == 1:
        return ""
    return re.sub(r"[^0-9a-zA-Z_]+", "_", str(sheet)).strip("_").lower() or "sheet"


def _objects_to_str(df: pd.DataFrame) -> pd.DataFrame:
    for c in df.columns:
        if df[c].dtype == object:
            types = {type(v) for v in df[c].dropna()}
            if len(types) > 1:
                df[c] = df[c].map(lambda v: None if pd.isna(v) else str(v))
    return df


@reader(fmt="plate")
def read_plate(path: Path, opts: dict) -> Converted:
    """Plate-shaped grids (8x12 or 16x24, possibly several per file) from CSV/TSV/TXT or Excel."""
    if path.suffix.lower() in (".xlsx", ".xlsm", ".xls"):
        return read_excel(path, {**opts, "format": "plate"})
    with _open(path) as f:
        text = f.read()
    sep = "\t" if text.count("\t") > text.count(",") else ("," if text.count(",") >= text.count(";") else ";")
    rows = [ln.split(sep) for ln in text.splitlines()]
    width = max((len(r) for r in rows), default=0)
    raw = pd.DataFrame([r + [None] * (width - len(r)) for r in rows])
    return Converted({"": plate_blocks(raw)})


# --------------------------------------------------------------- statistics packages
@reader(".xpt", ".sas7bdat", ".sav", ".zsav", ".por", ".dta")
def read_stats_package(path: Path, opts: dict) -> Converted:
    name = path.name.lower()
    labels: dict[str, str] = {}
    try:
        import pyreadstat

        fn = {".xpt": pyreadstat.read_xport, ".sas7bdat": pyreadstat.read_sas7bdat, ".sav": pyreadstat.read_sav,
              ".zsav": pyreadstat.read_sav, ".por": pyreadstat.read_por, ".dta": pyreadstat.read_dta}[path.suffix.lower()]
        df, meta = fn(str(path), apply_value_formats=bool(opts.get("value_labels", True))) \
            if path.suffix.lower() in (".sav", ".zsav", ".por", ".dta") else fn(str(path))
        labels = {k: v for k, v in (meta.column_names_to_labels or {}).items() if v}
        table_label = getattr(meta, "table_name", None) or getattr(meta, "file_label", None)
    except ImportError:
        if name.endswith(".xpt"):
            df = pd.read_sas(path, format="xport")
        elif name.endswith(".sas7bdat"):
            df = pd.read_sas(path, format="sas7bdat")
        elif name.endswith(".dta"):
            df = pd.read_stata(path)
        else:
            raise ValueError("Reading SPSS files needs pyreadstat: pip install pyreadstat")
        table_label = None
    for c in df.columns:
        if df[c].dtype == object:
            df[c] = df[c].map(lambda v: v.decode("utf-8", "replace") if isinstance(v, bytes) else v)
    notes = [f"dataset label: {table_label}"] if table_label else []
    return Converted({"": _clean_cols(df)}, labels={"": labels}, notes=notes)


# ------------------------------------------------------------------- variants
_INFO_MAX = 60


@reader(".vcf", ".vcf.gz", ".vcf.bgz")
def read_vcf(path: Path, opts: dict) -> Converted:
    max_var = int(opts.get("max_variants", 2_000_000))
    max_gt = int(opts.get("max_genotype_rows", 20_000_000))
    info_desc: dict[str, str] = {}
    fmt_desc: dict[str, str] = {}
    samples: list[str] = []
    ann_fields: list[str] = []
    csq_fields: list[str] = []
    rows, gts = [], []
    notes = []
    gt_capped = False
    with _open(path) as f:
        for line in f:
            if line.startswith("##"):
                m = re.match(r'##(INFO|FORMAT)=<ID=([^,]+),.*?Description="([^"]*)"', line)
                if m:
                    (info_desc if m.group(1) == "INFO" else fmt_desc)[m.group(2)] = m.group(3)
                    if m.group(2) == "ANN":
                        ann_fields = [x.strip() for x in m.group(3).split("'")[1].split("|")] if "'" in m.group(3) else []
                    if m.group(2) == "CSQ" and "Format:" in m.group(3):
                        csq_fields = [x.strip() for x in m.group(3).split("Format:")[1].split("|")]
                continue
            if line.startswith("#CHROM"):
                samples = line.rstrip("\n").split("\t")[9:]
                continue
            if len(rows) >= max_var:
                notes.append(f"only the first {max_var:,} variants were read (options: max_variants)")
                break
            p = line.rstrip("\n").split("\t")
            if len(p) < 8:
                continue
            chrom, pos, vid, ref, alt, qual, flt, info = p[:8]
            rec = {"chrom": chrom, "pos": int(pos), "id": None if vid == "." else vid, "ref": ref, "alt": alt,
                   "qual": None if qual == "." else float(qual), "filter": flt}
            for kv in info.split(";"):
                if not kv or kv == ".":
                    continue
                k, _, v = kv.partition("=")
                if k in ("ANN", "CSQ"):
                    fields = ann_fields if k == "ANN" else csq_fields
                    first = v.split(",")[0].split("|")
                    d = dict(zip(fields, first))
                    rec["gene"] = d.get("Gene_Name") or d.get("SYMBOL")
                    rec["consequence"] = d.get("Annotation") or d.get("Consequence")
                    rec["impact"] = d.get("Annotation_Impact") or d.get("IMPACT")
                    rec["hgvs_c"] = d.get("HGVS.c") or d.get("HGVSc")
                    rec["hgvs_p"] = d.get("HGVS.p") or d.get("HGVSp")
                    continue
                if k in info_desc and list(info_desc).index(k) >= _INFO_MAX:
                    continue
                rec[f"info_{k}"] = v if v else True
            rows.append(rec)
            if samples and len(p) > 9 and not gt_capped:
                keys = p[8].split(":")
                for s, val in zip(samples, p[9:]):
                    d = dict(zip(keys, val.split(":")))
                    gt = d.get("GT", ".")
                    if gt in ("./.", ".", ".|."):
                        continue
                    g = {"chrom": chrom, "pos": int(pos), "ref": ref, "alt": alt, "sample": s, "gt": gt,
                         "is_alt": any(a not in ("0", ".") for a in re.split(r"[/|]", gt))}
                    if "DP" in d and d["DP"] not in (".", ""):
                        g["dp"] = int(float(d["DP"]))
                    if "GQ" in d and d["GQ"] not in (".", ""):
                        g["gq"] = float(d["GQ"])
                    if "AD" in d and d["AD"] not in (".", ""):
                        ad = [int(x) for x in d["AD"].split(",") if x not in (".", "")]
                        if len(ad) >= 2:
                            g["ad_ref"], g["ad_alt"] = ad[0], sum(ad[1:])
                            tot = sum(ad)
                            g["vaf"] = sum(ad[1:]) / tot if tot else None
                    if "AF" in d and d["AF"] not in (".", ""):
                        try:
                            g["vaf"] = float(d["AF"].split(",")[0])
                        except ValueError:
                            pass
                    gts.append(g)
                    if len(gts) >= max_gt:
                        gt_capped = True
                        notes.append(f"genotype table capped at {max_gt:,} rows (options: max_genotype_rows)")
                        break
    var = pd.DataFrame(rows)
    for c in [c for c in var.columns if c.startswith("info_")]:
        num = pd.to_numeric(var[c], errors="coerce")
        if num.notna().sum() == var[c].notna().sum() and var[c].map(lambda x: x is not True).all():
            var[c] = num
        else:
            var[c] = var[c].map(lambda x: None if x is None or (isinstance(x, float) and np.isnan(x)) else str(x))
    tables = {"": var}
    labels = {"": {f"info_{k}": v for k, v in info_desc.items()}}
    if gts:
        tables["genotypes"] = pd.DataFrame(gts)
        labels["genotypes"] = {"gt": "genotype (0/0 ref, 0/1 het, 1/1 hom alt)", "vaf": "variant allele fraction",
                               "dp": fmt_desc.get("DP", "read depth"), "is_alt": "sample carries the alt allele"}
    notes.append(f"{len(var):,} variants, {len(samples)} samples")
    return Converted(tables, labels, notes)


@reader(".maf", ".maf.gz", ".maf.txt")
def read_maf(path: Path, opts: dict) -> Converted:
    df = pd.read_csv(path, sep="\t", comment="#", low_memory=False)
    return Converted({"": _clean_cols(df)}, notes=[f"MAF with {len(df):,} mutations"])


# ------------------------------------------------------------------- intervals
BED_COLS = ["chrom", "start", "end", "name", "score", "strand", "thick_start", "thick_end", "item_rgb",
            "block_count", "block_sizes", "block_starts"]
NARROWPEAK = ["chrom", "start", "end", "name", "score", "strand", "signal_value", "p_value_log10", "q_value_log10", "peak"]


def _read_noheader(path: Path) -> pd.DataFrame:
    with _open(path) as f:
        lines = [ln for ln in f if ln.strip() and not ln.startswith(("track", "browser", "#"))]
    return pd.read_csv(io.StringIO("".join(lines)), sep="\t", header=None, low_memory=False)


@reader(".bed", ".bed.gz", ".narrowpeak", ".narrowpeak.gz", ".broadpeak", ".broadpeak.gz", ".bedgraph",
        ".bedgraph.gz", ".bdg", ".seg.bed")
def read_bed(path: Path, opts: dict) -> Converted:
    df = _read_noheader(path)
    n = path.name.lower()
    if "narrowpeak" in n or "broadpeak" in n:
        names = NARROWPEAK
    elif "bedgraph" in n or n.endswith(".bdg"):
        names = ["chrom", "start", "end", "value"]
    else:
        names = BED_COLS
    df.columns = names[: df.shape[1]] + [f"col{i}" for i in range(len(names), df.shape[1])]
    df["width"] = df["end"] - df["start"]
    return Converted({"": df}, labels={"": {"start": "0-based start", "end": "end (exclusive)"}})


GFF_COLS = ["seqid", "source", "type", "start", "end", "score", "strand", "phase", "attributes"]
KEEP_ATTRS = ["gene_id", "gene_name", "gene_type", "gene_biotype", "transcript_id", "transcript_name",
              "transcript_type", "transcript_biotype", "exon_number", "ID", "Name", "Parent", "gene", "biotype",
              "product", "locus_tag"]


@reader(".gtf", ".gtf.gz", ".gff", ".gff.gz", ".gff3", ".gff3.gz")
def read_gff(path: Path, opts: dict) -> Converted:
    df = pd.read_csv(path, sep="\t", comment="#", header=None, names=GFF_COLS, low_memory=False,
                     dtype={"seqid": str})
    gtf = ".gtf" in path.name.lower()
    pat = r'(\w+) "([^"]*)"' if gtf else r"([^=;]+)=([^;]*)"
    feats = opts.get("feature_types")
    if feats:
        df = df[df["type"].isin(feats)]
    parsed = df["attributes"].fillna("").str.findall(pat)
    for a in KEEP_ATTRS:
        vals = parsed.map(lambda kv, a=a: next((v for k, v in kv if k.strip() == a), None))
        if vals.notna().any():
            df[a] = vals
    return Converted({"": df.drop(columns=["attributes"]) if opts.get("drop_attributes", True) else df})


# ------------------------------------------------------------------- gene sets
@reader(".gmt")
def read_gmt(path: Path, opts: dict) -> Converted:
    rows = []
    with _open(path) as f:
        for line in f:
            p = line.rstrip("\n").split("\t")
            if len(p) < 3:
                continue
            for g in p[2:]:
                if g:
                    rows.append({"set": p[0], "description": p[1], "gene": g})
    return Converted({"": pd.DataFrame(rows)}, notes=[f"{len({r['set'] for r in rows}):,} gene sets"])


# ------------------------------------------------------------------- single cell
def _sparse_long(X, obs_names, var_names, max_nnz: int, notes: list, genes=None) -> pd.DataFrame | None:
    import scipy.sparse as sp

    if genes:
        keep = [i for i, g in enumerate(var_names) if g in set(genes)]
        X = X[:, keep]
        var_names = [var_names[i] for i in keep]
    X = sp.csr_matrix(X) if not sp.issparse(X) else X.tocsr()
    if X.nnz > max_nnz:
        notes.append(f"expression has {X.nnz:,} non-zero values (> {max_nnz:,}); not exposed. "
                     "Set options: {genes: [...]} to expose selected genes, or raise max_nonzero")
        return None
    coo = X.tocoo()
    return pd.DataFrame({"cell": np.asarray(obs_names)[coo.row], "gene": np.asarray(var_names)[coo.col],
                         "value": coo.data.astype(float)})


@reader(".h5ad")
def read_h5ad(path: Path, opts: dict) -> Converted:
    import anndata as ad

    a = ad.read_h5ad(path, backed="r")
    notes = [f"{a.n_obs:,} cells x {a.n_vars:,} genes"]
    obs = a.obs.copy()
    obs.insert(0, "cell", obs.index.astype(str))
    for key in list(a.obsm.keys()):
        m = np.asarray(a.obsm[key])
        if m.ndim != 2:
            continue
        base = key.replace("X_", "").replace("spatial", "spatial").upper() if key != "spatial" else "spatial"
        for i in range(min(m.shape[1], 3 if key != "X_pca" else 10)):
            col = f"{base}_{i + 1}" if key != "spatial" else ("spatial_x", "spatial_y", "spatial_z")[i]
            obs[col] = m[:, i]
    for c in obs.columns:
        if str(obs[c].dtype) == "category":
            obs[c] = obs[c].astype(str)
    var = a.var.copy()
    var.insert(0, "gene", var.index.astype(str))
    for c in var.columns:
        if str(var[c].dtype) == "category":
            var[c] = var[c].astype(str)
    tables = {"obs": obs.reset_index(drop=True), "var": var.reset_index(drop=True)}
    layer = opts.get("layer")
    X = a.layers[layer] if layer else a.X
    if hasattr(X, "to_memory"):
        X = X.to_memory()
    long = _sparse_long(X[:] if not hasattr(X, "tocsr") else X, list(a.obs_names), list(a.var_names),
                        int(opts.get("max_nonzero", 20_000_000)), notes, opts.get("genes"))
    if long is not None:
        tables["expression"] = long
        notes.append("expression is long format (cell, gene, value) with zeros left out; "
                     f"values come from {'layer ' + layer if layer else 'X'} (check whether they are counts or log-normalised)")
    return Converted(tables, notes=notes)


@reader(".h5")
def read_10x_h5(path: Path, opts: dict) -> Converted:
    import h5py
    import scipy.sparse as sp

    with h5py.File(path, "r") as f:
        if "matrix" not in f:
            raise ValueError("Not a 10x Genomics feature-barcode matrix (.h5 without a 'matrix' group)")
        g = f["matrix"]
        X = sp.csc_matrix((g["data"][:], g["indices"][:], g["indptr"][:]), shape=tuple(g["shape"][:]))
        barcodes = [b.decode() for b in g["barcodes"][:]]
        feats = g["features"]
        names = [b.decode() for b in feats["name"][:]]
        ids = [b.decode() for b in feats["id"][:]]
        ftype = [b.decode() for b in feats["feature_type"][:]] if "feature_type" in feats else ["Gene Expression"] * len(ids)
    notes = [f"{len(barcodes):,} barcodes x {len(names):,} features (10x)"]
    long = _sparse_long(X.T, barcodes, names, int(opts.get("max_nonzero", 20_000_000)), notes, opts.get("genes"))
    tables = {"features": pd.DataFrame({"gene": names, "gene_id": ids, "feature_type": ftype}),
              "barcodes": pd.DataFrame({"cell": barcodes, "umi_total": np.asarray(X.sum(axis=0)).ravel(),
                                        "genes_detected": np.asarray((X > 0).sum(axis=0)).ravel()})}
    if long is not None:
        tables["expression"] = long
    return Converted(tables, notes=notes)


@reader(".mtx", ".mtx.gz")
def read_mtx(path: Path, opts: dict) -> Converted:
    import scipy.io

    X = scipy.io.mmread(_open(path, "rb") if str(path).endswith(".gz") else str(path)).tocsr()
    d = path.parent
    notes = [f"matrix {X.shape[0]:,} x {X.shape[1]:,}"]
    rows = [str(i) for i in range(X.shape[0])]
    cols = [str(i) for i in range(X.shape[1])]
    for cand in ("features.tsv.gz", "features.tsv", "genes.tsv.gz", "genes.tsv"):
        if (d / cand).exists():
            ft = pd.read_csv(d / cand, sep="\t", header=None)
            rows = ft[1 if ft.shape[1] > 1 else 0].astype(str).tolist()
            break
    for cand in ("barcodes.tsv.gz", "barcodes.tsv"):
        if (d / cand).exists():
            cols = pd.read_csv(d / cand, sep="\t", header=None)[0].astype(str).tolist()
            break
    long = _sparse_long(X.T, cols, rows, int(opts.get("max_nonzero", 20_000_000)), notes, opts.get("genes"))
    return Converted({"": long} if long is not None else {}, notes=notes)


# ------------------------------------------------------------------- cytometry
@reader(".fcs")
def read_fcs(path: Path, opts: dict) -> Converted:
    import flowio

    fd = flowio.FlowData(str(path), ignore_offset_error=True)
    n_ch = fd.channel_count
    if hasattr(fd, "pnn_labels"):
        pnn = list(fd.pnn_labels)
        pns = [x or None for x in fd.pns_labels]
    else:  # older FlowIO
        pnn = [fd.channels[str(i + 1)].get("PnN", f"ch{i + 1}") for i in range(n_ch)]
        pns = [fd.channels[str(i + 1)].get("PnS") for i in range(n_ch)]
    ev = fd.as_array(preprocess=bool(opts.get("compensate_and_scale", False))) if hasattr(fd, "as_array") else \
        np.reshape(np.asarray(fd.events, dtype=float), (-1, n_ch))
    ev = np.asarray(ev, dtype=float)
    names = []
    for a, b in zip(pnn, pns):
        nm = b if (b and opts.get("use_marker_names", True) and b not in names) else a
        names.append(nm)
    df = _clean_cols(pd.DataFrame(ev, columns=names))
    notes = [f"{len(df):,} events, {n_ch} channels"]
    cap = int(opts.get("max_events", 200_000))
    if len(df) > cap:
        df = df.sample(cap, random_state=0).sort_index()
        notes.append(f"randomly subsampled to {cap:,} events (seed 0; options: max_events)")
    cof = opts.get("arcsinh_cofactor")
    if cof:
        skip = re.compile(r"^(FSC|SSC|Time|Event)", re.I)
        for c, raw in zip(df.columns, pnn):
            if not skip.match(raw):
                df[c] = np.arcsinh(df[c] / float(cof))
        notes.append(f"fluorescence channels arcsinh-transformed (cofactor {cof})")
    df.insert(0, "event", np.arange(len(df)))
    labels = {"": {nm: (f"{a} / {b}" if b else a) for nm, a, b in zip(df.columns[1:], pnn, pns)}}
    chans = pd.DataFrame({"column": df.columns[1:], "channel": pnn, "marker": pns})
    meta = {k: v for k, v in fd.text.items() if k.lower() in ("$date", "$btim", "$cyt", "$fil", "$src", "$tot")}
    if meta:
        notes.append("FCS keywords: " + ", ".join(f"{k}={v}" for k, v in meta.items()))
    return Converted({"": df, "channels": chans}, labels=labels, notes=notes)


# ------------------------------------------------------------------- microbiome
@reader(".biom")
def read_biom(path: Path, opts: dict) -> Converted:
    import json

    import scipy.sparse as sp

    head = _head(path, 16)
    if head.lstrip().startswith("{"):
        b = json.loads(Path(path).read_text())
        obs_ids = [r["id"] for r in b["rows"]]
        smp_ids = [c["id"] for c in b["columns"]]
        if b.get("matrix_type") == "sparse":
            r, c, v = zip(*b["data"]) if b["data"] else ([], [], [])
            X = sp.coo_matrix((v, (r, c)), shape=tuple(b["shape"]))
        else:
            X = sp.coo_matrix(np.asarray(b["data"], float))
        obs_meta = [r.get("metadata") or {} for r in b["rows"]]
        smp_meta = [c.get("metadata") or {} for c in b["columns"]]
        tax = [m.get("taxonomy") for m in obs_meta]
    else:
        import h5py

        with h5py.File(path, "r") as f:
            o = f["observation"]
            obs_ids = [x.decode() for x in o["ids"][:]]
            smp_ids = [x.decode() for x in f["sample/ids"][:]]
            X = sp.csr_matrix((o["matrix/data"][:], o["matrix/indices"][:], o["matrix/indptr"][:]),
                              shape=(len(obs_ids), len(smp_ids))).tocoo()
            tax = None
            if "metadata/taxonomy" in o:
                t = o["metadata/taxonomy"][:]
                tax = [[x.decode() if isinstance(x, bytes) else str(x) for x in row] for row in t]
            smp_meta = [{} for _ in smp_ids]
            if "metadata" in f["sample"]:
                for k in f["sample/metadata"]:
                    vals = f["sample/metadata"][k][:]
                    for i, v in enumerate(vals):
                        smp_meta[i][k] = v.decode() if isinstance(v, bytes) else v
    X = X.tocoo()
    counts = pd.DataFrame({"sample": np.asarray(smp_ids)[X.col], "taxon": np.asarray(obs_ids)[X.row],
                           "count": X.data.astype(float)})
    tables = {"": counts}
    if tax and any(tax):
        tables["taxonomy"] = _taxonomy_table(obs_ids, tax)
    if any(smp_meta):
        sm = pd.DataFrame(smp_meta)
        sm.insert(0, "sample", smp_ids)
        tables["samples"] = sm
    return Converted(tables, notes=[f"{len(smp_ids)} samples x {len(obs_ids):,} observations (long format, zeros left out)"])


RANKS = ["kingdom", "phylum", "class", "order", "family", "genus", "species"]


def _taxonomy_table(ids, tax) -> pd.DataFrame:
    rows = []
    for i, t in zip(ids, tax):
        parts = t if isinstance(t, list) else str(t or "").split(";")
        parts = [re.sub(r"^[a-z]__", "", p.strip()) for p in parts]
        rows.append({"taxon": i, **{r: (parts[k] or None) if k < len(parts) else None for k, r in enumerate(RANKS)}})
    return pd.DataFrame(rows)


@reader(".kreport", ".kreport2", ".k2report", fmt="kraken")
def read_kraken(path: Path, opts: dict) -> Converted:
    rows = []
    with _open(path) as f:
        for line in f:
            p = line.rstrip("\n").split("\t")
            if len(p) < 6:
                continue
            name = p[-1]
            rows.append({"percent": float(p[0]), "clade_reads": int(p[1]), "taxon_reads": int(p[2]),
                         "rank": p[-3], "taxid": int(p[-2]), "name": name.strip(),
                         "depth": (len(name) - len(name.lstrip(" "))) // 2})
    return Converted({"": pd.DataFrame(rows)}, labels={"": {"rank": "U unclassified, R root, D domain, K kingdom, "
                                                                     "P phylum, C class, O order, F family, G genus, S species"}})


@reader(fmt="metaphlan")
def read_metaphlan(path: Path, opts: dict) -> Converted:
    with _open(path) as f:
        lines = f.read().splitlines()
    header = None
    body = []
    for ln in lines:
        if ln.startswith("#clade_name") or ln.startswith("clade_name"):
            header = ln.lstrip("#").split("\t")
        elif ln.startswith("#"):
            continue
        elif ln.strip():
            body.append(ln.split("\t"))
    df = pd.DataFrame(body, columns=header if header and len(header) == len(body[0]) else None)
    df.columns = [str(c) for c in df.columns]
    cn = df.columns[0]
    df = df.rename(columns={cn: "clade_name"})
    for c in df.columns[1:]:
        num = pd.to_numeric(df[c], errors="coerce")
        if num.notna().mean() > 0.9:
            df[c] = num
    df["rank"] = df["clade_name"].str.split("|").str[-1].str[0].map(
        {"k": "kingdom", "p": "phylum", "c": "class", "o": "order", "f": "family", "g": "genus", "s": "species", "t": "strain"})
    df["taxon"] = df["clade_name"].str.split("|").str[-1].str[3:]
    return Converted({"": df}, notes=["MetaPhlAn profile: relative abundances in %; filter on rank (e.g. 'species')"])


@reader(fmt="featurecounts")
def read_featurecounts(path: Path, opts: dict) -> Converted:
    df = pd.read_csv(path, sep="\t", comment="#")
    ren = {c: Path(c).name.replace(".bam", "").replace(".sorted", "") for c in df.columns[6:]}
    return Converted({"": df.rename(columns=ren)}, notes=["featureCounts: one row per gene; sample columns are raw counts"])


# ------------------------------------------------------------------- sequences, trees, structures
@reader(".fasta", ".fa", ".fna", ".faa", ".ffn", ".fasta.gz", ".fa.gz", ".fna.gz", ".faa.gz")
def read_fasta(path: Path, opts: dict) -> Converted:
    cap = int(opts.get("max_records", 1_000_000))
    keep_seq = int(opts.get("max_sequence_chars", 10_000))
    rows, name, desc, chunks = [], None, "", []

    def flush():
        if name is None:
            return
        s = "".join(chunks)
        up = s.upper()
        nt = sum(up.count(x) for x in "ACGTUN")
        rec = {"id": name, "description": desc, "length": len(s)}
        if len(s) and nt / len(s) > 0.9:
            gc = up.count("G") + up.count("C")
            rec["gc_percent"] = round(100 * gc / max(len(s) - up.count("N"), 1), 3)
            rec["n_count"] = up.count("N")
        rec["sequence"] = s[:keep_seq]
        rows.append(rec)

    with _open(path) as f:
        for line in f:
            line = line.rstrip()
            if line.startswith(">"):
                flush()
                if len(rows) >= cap:
                    name = None
                    break
                hdr = line[1:].split(None, 1)
                name, desc, chunks = hdr[0] if hdr else "", hdr[1] if len(hdr) > 1 else "", []
            elif name is not None:
                chunks.append(line)
    flush()
    df = pd.DataFrame(rows)
    notes = [f"{len(df):,} sequences"]
    if len(df) and (df["length"] > keep_seq).any():
        notes.append(f"`sequence` keeps the first {keep_seq:,} characters; length is the full length")
    if len(df):
        lens = np.sort(df["length"].to_numpy())[::-1]
        n50 = lens[np.searchsorted(np.cumsum(lens), lens.sum() / 2)]
        notes.append(f"total length {lens.sum():,}, N50 {n50:,}")
    return Converted({"": df}, notes=notes)


@reader(".fastq", ".fq", ".fastq.gz", ".fq.gz")
def read_fastq(path: Path, opts: dict) -> Converted:
    cap = int(opts.get("max_records", 200_000))
    rows = []
    with _open(path) as f:
        while len(rows) < cap:
            h = f.readline()
            if not h:
                break
            s, _, q = f.readline().strip(), f.readline(), f.readline().strip()
            qs = np.frombuffer(q.encode(), dtype=np.uint8).astype(int) - 33 if q else np.array([0])
            up = s.upper()
            rows.append({"id": h[1:].split()[0], "length": len(s), "gc_percent": 100 * (up.count("G") + up.count("C")) / max(len(s), 1),
                         "mean_quality": float(qs.mean()), "q30_fraction": float((qs >= 30).mean()), "n_count": up.count("N")})
    notes = [f"first {len(rows):,} reads (options: max_records); per-read length, GC, mean quality"]
    return Converted({"": pd.DataFrame(rows)}, notes=notes)


@reader(".nwk", ".newick", ".tree", ".treefile", ".tre")
def read_newick(path: Path, opts: dict) -> Converted:
    text = re.sub(r"\[[^\]]*\]", "", Path(path).read_text().strip())
    text = text.split(";")[0]
    nodes = []
    pos = 0

    def parse(parent, depth):
        nonlocal pos
        nid = len(nodes)
        nodes.append({"node_id": nid, "parent_id": parent, "name": None, "branch_length": None, "is_tip": True})
        if pos < len(text) and text[pos] == "(":
            nodes[nid]["is_tip"] = False
            pos += 1
            while True:
                parse(nid, depth + 1)
                if text[pos] == ",":
                    pos += 1
                    continue
                if text[pos] == ")":
                    pos += 1
                    break
        m = re.match(r"([^:,();]*)(?::([-0-9.eE+]+))?", text[pos:])
        if m:
            nodes[nid]["name"] = m.group(1).strip("'\"") or None
            nodes[nid]["branch_length"] = float(m.group(2)) if m.group(2) else None
            pos += m.end()
        return nid

    parse(None, 0)
    df = pd.DataFrame(nodes)
    dist: dict[int, float] = {}
    for n in nodes:  # parents always come before children
        base = dist[n["parent_id"]] if n["parent_id"] is not None else 0.0
        dist[n["node_id"]] = base + (n["branch_length"] or 0.0)
    df["root_distance"] = df["node_id"].map(dist)
    df["parent_id"] = df["parent_id"].astype("Int64")
    return Converted({"": df}, notes=[f"{int(df.is_tip.sum())} tips, {len(df)} nodes"])


@reader(".pdb", ".ent", ".pdb.gz")
def read_pdb(path: Path, opts: dict) -> Converted:
    rows = []
    with _open(path) as f:
        for ln in f:
            if ln.startswith(("ATOM", "HETATM")):
                rows.append({"record": ln[:6].strip(), "atom": ln[12:16].strip(), "resname": ln[17:20].strip(),
                             "chain": ln[21].strip(), "resnum": int(ln[22:26]), "x": float(ln[30:38]),
                             "y": float(ln[38:46]), "z": float(ln[46:54]),
                             "b_factor": float(ln[60:66]) if ln[60:66].strip() else None,
                             "element": ln[76:78].strip()})
            elif ln.startswith("ENDMDL"):
                break
    return _structure_tables(pd.DataFrame(rows))


@reader(".cif", ".mmcif", ".cif.gz")
def read_mmcif(path: Path, opts: dict) -> Converted:
    cols, rows, in_loop, in_atoms = [], [], False, False
    with _open(path) as f:
        for ln in f:
            s = ln.strip()
            if s == "loop_":
                in_loop, in_atoms, cols = True, False, []
                continue
            if in_loop and s.startswith("_atom_site."):
                in_atoms = True
                cols.append(s.split(".", 1)[1].split()[0])
                continue
            if in_atoms and s and not s.startswith(("_", "#", "loop_")):
                rows.append(s.split())
                continue
            if in_atoms and (s.startswith("#") or s.startswith("_") or s == "loop_"):
                break
    df = pd.DataFrame([r for r in rows if len(r) == len(cols)], columns=cols)
    if "pdbx_PDB_model_num" in df:
        df = df[df["pdbx_PDB_model_num"] == df["pdbx_PDB_model_num"].iloc[0]]
    out = pd.DataFrame({"record": df.get("group_PDB"), "atom": df.get("label_atom_id"),
                        "resname": df.get("label_comp_id"), "chain": df.get("auth_asym_id", df.get("label_asym_id")),
                        "resnum": pd.to_numeric(df.get("auth_seq_id", df.get("label_seq_id")), errors="coerce"),
                        "x": pd.to_numeric(df.get("Cartn_x")), "y": pd.to_numeric(df.get("Cartn_y")),
                        "z": pd.to_numeric(df.get("Cartn_z")), "b_factor": pd.to_numeric(df.get("B_iso_or_equiv")),
                        "element": df.get("type_symbol")})
    return _structure_tables(out)


def _structure_tables(atoms: pd.DataFrame) -> Converted:
    if atoms.empty:
        raise ValueError("No ATOM records found")
    res = atoms[atoms["record"] == "ATOM"].groupby(["chain", "resnum", "resname"], as_index=False).agg(
        b_factor=("b_factor", "mean"), atoms=("atom", "size"))
    ca = atoms[(atoms["atom"] == "CA") & (atoms["record"] == "ATOM")][["chain", "resnum", "x", "y", "z"]]
    res = res.merge(ca, on=["chain", "resnum"], how="left").sort_values(["chain", "resnum"])
    return Converted({"": atoms, "residues": res}, labels={"residues": {
        "b_factor": "mean B-factor per residue; for AlphaFold models this is pLDDT (0-100, >70 confident)"}})


@reader(".sdf", ".sd", ".mol", ".sdf.gz")
def read_sdf(path: Path, opts: dict) -> Converted:
    with _open(path) as f:
        text = f.read()
    rows = []
    for block in text.split("$$$$"):
        if not block.strip():
            continue
        lines = block.strip("\n").split("\n")
        rec = {"name": lines[0].strip() or None}
        m = re.search(r"^\s*(\d+)\s+(\d+).*V[23]000", block, re.M)
        if m:
            rec["atoms"], rec["bonds"] = int(m.group(1)), int(m.group(2))
        for pm in re.finditer(r"^>\s*.*?<([^>]+)>.*?\n(.*?)(?=\n\s*\n|\n>|\Z)", block, re.M | re.S):
            rec[pm.group(1).strip()] = pm.group(2).strip()
        mb = block.split("M  END")[0] + "M  END" if "M  END" in block else None
        rec["_molblock"] = mb
        rows.append(rec)
    df = pd.DataFrame(rows)
    for c in df.columns:
        if c.startswith("_") or c == "name":
            continue
        num = pd.to_numeric(df[c], errors="coerce")
        if num.notna().sum() == df[c].notna().sum():
            df[c] = num
    notes = [f"{len(df):,} molecules"]
    try:
        from rdkit import Chem
        from rdkit.Chem import Crippen, Descriptors, Lipinski, rdMolDescriptors

        mols = [Chem.MolFromMolBlock(mb) if mb else None for mb in df["_molblock"]]
        df["smiles"] = [Chem.MolToSmiles(m) if m else None for m in mols]
        df["mol_weight"] = [Descriptors.MolWt(m) if m else None for m in mols]
        df["clogp"] = [Crippen.MolLogP(m) if m else None for m in mols]
        df["tpsa"] = [rdMolDescriptors.CalcTPSA(m) if m else None for m in mols]
        df["hbd"] = [Lipinski.NumHDonors(m) if m else None for m in mols]
        df["hba"] = [Lipinski.NumHAcceptors(m) if m else None for m in mols]
        notes.append("RDKit descriptors added (mol_weight, clogp, tpsa, hbd, hba)")
    except ImportError:
        notes.append("install RDKit (pip install rdkit) to add SMILES and physchem descriptors")
    return Converted({"": df.drop(columns=["_molblock"])}, notes=notes)


@reader(".feather", ".arrow", ".ipc")
def read_feather(path: Path, opts: dict) -> Converted:
    return Converted({"": pd.read_feather(path)})


@reader(".rds", ".rdata", ".rda")
def read_r(path: Path, opts: dict) -> Converted:
    try:
        import pyreadr
    except ImportError:
        raise ValueError("R data files need pyreadr (pip install pyreadr). Seurat objects aren't supported: "
                         "export with SeuratDisk/sceasy to .h5ad, or write the tables you need to CSV") from None
    res = pyreadr.read_r(str(path))
    tables = {}
    for k, v in res.items():
        tables[re.sub(r"\W+", "_", k or "").strip("_").lower() if len(res) > 1 else ""] = v.reset_index()
    return Converted(tables)


def suffixes() -> list[str]:
    return sorted(READERS)
