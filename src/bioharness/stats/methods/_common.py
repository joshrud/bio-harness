# --- bio-harness stats helpers (copied verbatim into every analysis script) ---
import json
import sys
import warnings

import numpy as np
import pandas as pd
from scipy import stats

warnings.filterwarnings("ignore", category=RuntimeWarning)
np.random.seed(0)


class AnalysisError(SystemExit):
    """A problem with the request or the data, reported back to the assistant in plain words."""


def require(df, *cols):
    cols = [c for c in cols if c]
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise AnalysisError(f"Columns not in data: {missing}. Available: {list(df.columns)}")


def as_list(v):
    if v is None or v == "":
        return []
    return list(v) if isinstance(v, (list, tuple)) else [v]


def numeric(df, col, summary):
    """Coerce a column to numbers, warning about values that aren't."""
    s = pd.to_numeric(df[col], errors="coerce")
    bad = int(s.isna().sum() - df[col].isna().sum())
    if bad:
        summary.setdefault("warnings", []).append(f"{bad} non-numeric values in '{col}' treated as missing")
    return s


def drop_na(df, cols, summary):
    cols = [c for c in cols if c]
    before = len(df)
    out = df.dropna(subset=cols)
    if len(out) < before:
        summary.setdefault("warnings", []).append(f"dropped {before - len(out)} rows with missing {cols}")
    summary["rows_used"] = int(len(out))
    return out


def bh(p):
    """Benjamini-Hochberg adjusted p-values; NaNs stay NaN."""
    p = np.asarray(p, dtype=float)
    out = np.full(p.shape, np.nan)
    ok = ~np.isnan(p)
    n = int(ok.sum())
    if n == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    ranked = pv[order] * n / np.arange(1, n + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    adj = np.empty(n)
    adj[order] = np.clip(ranked, 0, 1)
    out[ok] = adj
    return out


def holm(p):
    p = np.asarray(p, dtype=float)
    out = np.full(p.shape, np.nan)
    ok = ~np.isnan(p)
    n = int(ok.sum())
    if n == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.maximum.accumulate((n - np.arange(n)) * pv[order])
    res = np.empty(n)
    res[order] = np.clip(adj, 0, 1)
    out[ok] = res
    return out


def ordered(values, order=None):
    seen = list(pd.unique(pd.Series(values).dropna()))
    if order:
        order = as_list(order)
        return [o for o in order if o in seen] + [v for v in seen if v not in order]
    try:
        return sorted(seen)
    except TypeError:
        return seen


def to_bool_event(s, event_value=None):
    """Turn an event column (1/0, True/False, 'dead'/'alive', ...) into 0/1."""
    if event_value is not None:
        return (s.astype(str) == str(event_value)).astype(int)
    if s.dtype == bool:
        return s.astype(int)
    num = pd.to_numeric(s, errors="coerce")
    if num.notna().all():
        vals = set(num.unique())
        if not vals <= {0, 1}:
            raise AnalysisError(f"Event column has values {sorted(vals)}; give event_value to say which means 'event'.")
        return num.astype(int)
    low = s.astype(str).str.lower().str.strip()
    yes = {"1", "true", "yes", "y", "event", "dead", "death", "died", "progressed", "relapse", "deceased"}
    no = {"0", "false", "no", "n", "censored", "alive", "none"}
    unknown = set(low.unique()) - yes - no
    if unknown:
        raise AnalysisError(f"Can't tell which event values mean 'event': {sorted(unknown)}. Give event_value.")
    return low.isin(yes).astype(int)


def rnd(x, k=6):
    try:
        if x is None or (isinstance(x, float) and np.isnan(x)):
            return None
        return float(f"{float(x):.{k}g}")
    except (TypeError, ValueError):
        return x


def save_results(results):
    """Write each result table as result[_part].parquet and .csv."""
    written = []
    if isinstance(results, pd.DataFrame):
        results = {"main": results}
    for part, table in results.items():
        if table is None:
            continue
        table = table.copy()
        table.columns = [str(c) for c in table.columns]
        for c in table.columns:
            if table[c].dtype == object:
                table[c] = table[c].map(lambda v: v if v is None or isinstance(v, str) else str(v)
                                        if not isinstance(v, (int, float, bool, np.number)) else v)
        stem = "result" if part == "main" else f"result_{part}"
        table.to_parquet(f"{stem}.parquet", index=False)
        table.to_csv(f"{stem}.csv", index=False)
        written.append(stem)
    return written


def emit_summary(summary):
    print("BIOHARNESS_SUMMARY " + json.dumps(summary, default=str))
    sys.stdout.flush()


def sparse_from_long(df, row, col, val):
    """Long (row, col, value) table -> (scipy CSR matrix, row labels, col labels). Duplicates are summed."""
    import scipy.sparse as sp

    r = pd.Categorical(df[row].astype(str))
    c = pd.Categorical(df[col].astype(str))
    X = sp.coo_matrix((pd.to_numeric(df[val], errors="coerce").fillna(0).to_numpy(float), (r.codes, c.codes)),
                      shape=(len(r.categories), len(c.categories))).tocsr()
    X.sum_duplicates()
    return X, np.asarray(r.categories), np.asarray(c.categories)


def anndata_from_long(df, cell, gene, count, summary=None):
    """Raw counts in long format -> AnnData (cells x genes) with per-cell metadata columns carried along."""
    import anndata as ad

    X, cells, genes = sparse_from_long(df, cell, gene, count)
    obs = pd.DataFrame(index=pd.Index(cells, name=cell))
    other = [k for k in df.columns if k not in (gene, count, cell)]
    if other:
        per = df.drop_duplicates(cell).set_index(df.drop_duplicates(cell)[cell].astype(str))
        for k in other:
            if df.groupby(cell)[k].nunique(dropna=False).max() <= 1:
                obs[k] = per[k].reindex(cells).to_numpy()
    a = ad.AnnData(X=X.astype(np.float32), obs=obs, var=pd.DataFrame(index=pd.Index(genes, name=gene)))
    a.obs_names = a.obs_names.astype(str)
    a.var_names = a.var_names.astype(str)
    return a
