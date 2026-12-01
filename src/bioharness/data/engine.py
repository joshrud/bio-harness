"""Read-only query engine over the researcher's data, built on DuckDB.

Safety layers (the LLM is treated as untrusted):

1. Only single SELECT-style statements are accepted (checked by DuckDB's own
   parser, not by regex).
2. Table functions that read arbitrary files or URLs (``read_csv``, ``glob``,
   ``read_text`` ...) and scalar functions like ``getenv`` are rejected, so a
   query can only see the configured sources.
3. Databases are attached ``READ_ONLY``. When every source is local, DuckDB
   external access is switched off and limited to the source folders, and
   the configuration is locked so a query can't turn it back on.
4. Results shown to the model are capped in rows, and columns listed in
   ``mask_columns`` are masked.
"""

from __future__ import annotations

import hashlib
import json
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from ..config import HarnessConfig
from .sources import Attached, _ident, _q, connector_for

ALLOWED_STATEMENTS = {"SELECT", "EXPLAIN"}
ALLOWED_TABLE_FUNCTIONS = {"range", "generate_series", "unnest", "repeat", "query_table"}
DENIED_SCALAR_FUNCTIONS = {"getenv", "current_setting", "read_text", "read_blob"}
MASK = "***"


class QueryRejected(ValueError):
    pass


@dataclass
class QueryResult:
    sql: str
    columns: list[str]
    rows: list[list[Any]]
    truncated: bool
    row_count: int

    def as_markdown(self) -> str:
        if not self.columns:
            return "(no columns)"
        head = "| " + " | ".join(self.columns) + " |"
        sep = "|" + "---|" * len(self.columns)
        body = ["| " + " | ".join(_fmt(v) for v in r) + " |" for r in self.rows]
        tail = []
        if self.truncated:
            tail = [f"\n(showing first {len(self.rows)} rows; more were returned. Aggregate or filter to see less.)"]
        return "\n".join([head, sep, *body]) + "".join(tail)


def _fmt(v: Any) -> str:
    if v is None:
        return "NULL"
    if isinstance(v, float):
        return f"{v:.6g}"
    s = str(v).replace("|", "\\|").replace("\n", " ")
    return s if len(s) <= 80 else s[:77] + "..."


def _walk(node: Any, kinds: dict[str, set[str]]) -> None:
    if isinstance(node, dict):
        t = node.get("type")
        if t == "TABLE_FUNCTION":
            fn = node.get("function", {}).get("function_name", "")
            kinds.setdefault("table", set()).add(fn.lower())
        elif t == "FUNCTION" and "function_name" in node:
            kinds.setdefault("scalar", set()).add(str(node["function_name"]).lower())
        for v in node.values():
            _walk(v, kinds)
    elif isinstance(node, list):
        for v in node:
            _walk(v, kinds)


class DataEngine:
    def __init__(self, config: HarnessConfig):
        self.config = config
        self.con = duckdb.connect(":memory:")
        self.attached: dict[str, Attached] = {}
        self.errors: dict[str, str] = {}
        self.connectors = {s.name: connector_for(s) for s in config.sources}
        self.cache_dir = Path(config.root) / ".bioharness" / "cache"
        for c in self.connectors.values():
            c.cache_dir = self.cache_dir
        self._lock = threading.Lock()
        self._seen_runs: set[str] = set()
        for name, conn in self.connectors.items():
            try:
                self.attached[name] = conn.attach(self.con)
            except Exception as e:  # keep going; report in list_tables
                self.errors[name] = f"{type(e).__name__}: {e}"
        self._results_dir = Path(config.runs_dir)
        try:
            self._results_dir.mkdir(parents=True, exist_ok=True)
            self.con.execute("CREATE SCHEMA IF NOT EXISTS results")
        except Exception:  # read-only project folder: analyses can't be saved anyway
            pass
        self._lockdown()
        self.refresh_results()

    # ------------------------------------------------------------------ setup
    def _lockdown(self) -> None:
        remote = any(s.dsn for s in self.config.sources)
        if not remote:
            dirs = [str(d) for d in self.config.allowed_dirs]
            if self._results_dir.exists():
                dirs.append(str(self._results_dir.resolve()))
            if self.cache_dir.exists():
                dirs.append(str(self.cache_dir.resolve()))
            if dirs:
                self.con.execute(f"SET allowed_directories=[{', '.join(_q(d) for d in dirs)}]")
            self.con.execute("SET enable_external_access=false")
        self.con.execute("SET lock_configuration=true")

    def refresh_results(self) -> None:
        """Expose analysis result tables saved in the runs folder as ``results.<name>`` views."""
        d = self._results_dir
        if not d.is_dir():
            return
        new = sorted(x.name for x in d.iterdir() if x.is_dir() and x.name not in self._seen_runs and not x.name.startswith("."))
        for rid in new:
            m = d / rid / "meta.json"
            if not m.exists():
                continue  # still running; look again next time
            self._seen_runs.add(rid)
            try:
                meta = json.loads(m.read_text())
            except Exception:
                continue
            if meta.get("kind") != "analysis" or meta.get("status") != "ok":
                continue
            for view, stem in (meta.get("result_files") or {}).items():
                f = (d / rid / f"{stem}.parquet").resolve()
                if not f.exists():
                    continue
                vname = view.split(".", 1)[1]
                with self._lock:
                    self.con.execute(
                        f"CREATE OR REPLACE VIEW results.{_ident(vname)} AS SELECT * FROM read_parquet({_q(str(f))})")

    # --------------------------------------------------------------- checking
    def check_sql(self, sql: str) -> str:
        sql = sql.strip().rstrip(";").strip()
        if not sql:
            raise QueryRejected("Empty query.")
        try:
            stmts = duckdb.extract_statements(sql)
        except duckdb.Error as e:
            raise QueryRejected(f"SQL syntax error: {e}") from None
        if len(stmts) != 1:
            raise QueryRejected("Send exactly one statement per call.")
        kind = stmts[0].type.name
        if kind not in ALLOWED_STATEMENTS:
            raise QueryRejected(f"Only read-only SELECT queries are allowed (got {kind}).")
        if kind == "SELECT":
            tree = json.loads(self.con.execute("SELECT json_serialize_sql(?)", [sql]).fetchone()[0])
            if tree.get("error"):
                # e.g. DESCRIBE/SHOW/SUMMARIZE parse as SELECT but don't serialize; they're read-only
                if not sql.lower().startswith(("describe", "show", "summarize")):
                    raise QueryRejected(f"Could not analyse query: {tree.get('error_message')}")
            else:
                kinds: dict[str, set[str]] = {}
                _walk(tree, kinds)
                bad_t = kinds.get("table", set()) - ALLOWED_TABLE_FUNCTIONS
                if bad_t:
                    raise QueryRejected(
                        f"Table functions {sorted(bad_t)} are not allowed; query the configured tables instead."
                    )
                bad_s = kinds.get("scalar", set()) & DENIED_SCALAR_FUNCTIONS
                if bad_s:
                    raise QueryRejected(f"Functions {sorted(bad_s)} are not allowed.")
        return sql

    # -------------------------------------------------------------- execution
    def _run(self, sql: str, params: list | None = None) -> duckdb.DuckDBPyRelation:
        timer = threading.Timer(self.config.limits.query_timeout_s, self.con.interrupt)
        timer.start()
        try:
            return self.con.execute(sql, params or [])
        except duckdb.InterruptException:
            raise QueryRejected(
                f"Query exceeded {self.config.limits.query_timeout_s:.0f}s and was stopped."
            ) from None
        finally:
            timer.cancel()

    def fetch_df(self, sql: str, max_rows: int | None = None) -> pd.DataFrame:
        """Full (unmasked) result for local plotting. Never sent to the model."""
        sql = self.check_sql(sql)
        self.refresh_results()
        cap = max_rows or self.config.limits.max_rows_plot
        with self._lock:
            cur = self._run(f"SELECT * FROM ({sql}) AS q LIMIT {cap + 1}")
            df = cur.fetch_df()
        if len(df) > cap:
            raise QueryRejected(f"Query returns more than {cap:,} rows; aggregate or filter first.")
        return df

    def query(self, sql: str, max_rows: int | None = None) -> QueryResult:
        sql = self.check_sql(sql)
        self.refresh_results()
        cap = min(max_rows or self.config.limits.max_rows_returned, self.config.limits.max_rows_returned)
        with self._lock:
            if sql.lower().startswith(("describe", "show", "summarize", "explain")):
                cur = self._run(sql)
            else:
                cur = self._run(f"SELECT * FROM ({sql}) AS q LIMIT {cap + 1}")
            cols = [d[0] for d in cur.description]
            rows = [list(r) for r in cur.fetchall()]
        truncated = len(rows) > cap
        rows = rows[:cap]
        rows = self._mask(cols, rows)
        return QueryResult(sql=sql, columns=cols, rows=rows, truncated=truncated, row_count=len(rows))

    def _mask(self, cols: list[str], rows: list[list[Any]]) -> list[list[Any]]:
        idx = [i for i, c in enumerate(cols) if c.lower() in self.config.mask_columns]
        if not idx:
            return rows
        for r in rows:
            for i in idx:
                if r[i] is not None:
                    r[i] = MASK
        return rows

    # ---------------------------------------------------------- introspection
    def tables(self) -> list[dict[str, Any]]:
        self.refresh_results()
        with self._lock:
            rows = self.con.execute(
                """
                SELECT table_catalog, table_schema, table_name, table_type
                FROM information_schema.tables
                WHERE table_catalog NOT IN ('system', 'temp')
                  AND table_schema NOT IN ('information_schema', 'pg_catalog')
                ORDER BY 1, 2, 3
                """
            ).fetchall()
        out = []
        for cat, sch, name, typ in rows:
            if cat == "memory":
                qualified = name if sch == "main" else f"{sch}.{name}"
            else:
                qualified = f"{cat}.{name}" if sch == "main" else f"{cat}.{sch}.{name}"
            out.append({"name": qualified, "catalog": cat, "schema": sch, "table": name, "kind": typ})
        return out

    def _resolve(self, table: str) -> dict[str, Any]:
        t = table.strip().strip('"')
        for row in self.tables():
            if row["name"].lower() == t.lower():
                return row
        raise QueryRejected(f"Unknown table '{table}'. Call list_tables to see what's available.")

    def _from(self, row: dict[str, Any]) -> str:
        return ".".join(_ident(p) for p in (row["catalog"], row["schema"], row["table"]))

    def describe(self, table: str, example_values: int = 5) -> dict[str, Any]:
        row = self._resolve(table)
        src = self._from(row)
        with self._lock:
            cols = self._run(f"DESCRIBE SELECT * FROM {src}").fetchall()
            n = self._run(f"SELECT count(*) FROM {src}").fetchone()[0]
            info = []
            for c in cols:
                name, typ = c[0], c[1]
                qn = _ident(name)
                nulls, distinct = self._run(
                    f"SELECT count(*) - count({qn}), approx_count_distinct({qn}) FROM {src}"
                ).fetchone()
                ex = [
                    r[0]
                    for r in self._run(
                        f"SELECT {qn}, count(*) AS n FROM {src} WHERE {qn} IS NOT NULL "
                        f"GROUP BY 1 ORDER BY n DESC LIMIT {int(example_values)}"
                    ).fetchall()
                ]
                if name.lower() in self.config.mask_columns:
                    ex = [MASK] * len(ex)
                info.append(
                    {
                        "column": name,
                        "type": typ,
                        "missing": int(nulls),
                        "distinct_approx": int(distinct),
                        "examples": [_fmt(v) for v in ex],
                        "description": self._column_doc(row, name),
                    }
                )
        return {
            "table": row["name"],
            "rows": int(n),
            "description": self._table_doc(row).get("description", ""),
            "columns": info,
        }

    def _table_doc(self, row: dict[str, Any]) -> dict[str, Any]:
        tables = (self.config.dictionary or {}).get("tables", {}) or {}
        for key in (row["name"], row["table"]):
            if key in tables:
                return tables[key] or {}
        return {}

    def _column_doc(self, row: dict[str, Any], col: str) -> str:
        cols = self._table_doc(row).get("columns", {}) or {}
        v = cols.get(col, "")
        if not v:
            v = self.file_labels().get(row["table"], {}).get(col, "")
        return v if isinstance(v, str) else json.dumps(v)

    def file_labels(self) -> dict[str, dict[str, str]]:
        """Column labels that came with the files (SAS/SPSS labels, FCS markers, VCF headers)."""
        out: dict[str, dict[str, str]] = {}
        for a in self.attached.values():
            out.update(a.labels or {})
        return out

    def profile(self, table: str, column: str, bins: int = 10) -> dict[str, Any]:
        row = self._resolve(table)
        src = self._from(row)
        masked = column.lower() in self.config.mask_columns
        with self._lock:
            names = [c[0] for c in self._run(f"DESCRIBE SELECT * FROM {src}").fetchall()]
            match = [n for n in names if n.lower() == column.lower()]
            if not match:
                raise QueryRejected(f"Column '{column}' not in {row['name']}. Columns: {names}")
            qn = _ident(match[0])
            typ = self._run(f"SELECT typeof({qn}) FROM {src} WHERE {qn} IS NOT NULL LIMIT 1").fetchone()
            typ = typ[0] if typ else "NULL"
            n, nn, nd = self._run(
                f"SELECT count(*), count({qn}), approx_count_distinct({qn}) FROM {src}"
            ).fetchone()
            out: dict[str, Any] = {
                "table": row["name"],
                "column": match[0],
                "type": typ,
                "rows": n,
                "missing": n - nn,
                "distinct_approx": nd,
            }
            numeric = any(k in typ.upper() for k in ("INT", "DOUBLE", "FLOAT", "DECIMAL", "REAL"))
            if numeric and not masked:
                q = self._run(
                    f"SELECT min({qn}), quantile_cont({qn}, 0.25), median({qn}), quantile_cont({qn}, 0.75), "
                    f"max({qn}), avg({qn}), stddev_samp({qn}) FROM {src}"
                ).fetchone()
                out.update(dict(zip(["min", "q1", "median", "q3", "max", "mean", "sd"], q)))
            else:
                top = self._run(
                    f"SELECT {qn}, count(*) n FROM {src} GROUP BY 1 ORDER BY n DESC LIMIT 25"
                ).fetchall()
                out["top_values"] = [[MASK if masked else _fmt(v), c] for v, c in top]
        return out

    def search_schema(self, term: str, limit: int = 20) -> list[dict[str, Any]]:
        """Fuzzy-find tables/columns (and dictionary descriptions) matching ``term``."""
        import difflib

        term_l = term.lower()
        hits: list[tuple[float, dict[str, Any]]] = []
        for row in self.tables():
            tdoc = self._table_doc(row)
            with self._lock:
                cols = [c[0] for c in self._run(f"DESCRIBE SELECT * FROM {self._from(row)}").fetchall()]
            cand = [(row["name"], None, tdoc.get("description", ""))] + [
                (row["name"], c, self._column_doc(row, c)) for c in cols
            ]
            for tname, col, doc in cand:
                label = (col or tname).lower()
                score = difflib.SequenceMatcher(None, term_l, label).ratio()
                if term_l in label:
                    score = max(score, 0.9)
                if doc and term_l in doc.lower():
                    score = max(score, 0.8)
                if score >= 0.7:
                    hits.append((score, {"table": tname, "column": col, "description": doc, "score": round(score, 2)}))
        hits.sort(key=lambda h: -h[0])
        return [h[1] for h in hits[:limit]]

    # ------------------------------------------------------------- provenance
    def source_fingerprints(self) -> list[dict[str, Any]]:
        return [c.fingerprint() for c in self.connectors.values()]


def hash_dataframe(df: pd.DataFrame) -> str:
    h = hashlib.sha256()
    h.update(json.dumps([str(c) for c in df.columns]).encode())
    h.update(json.dumps([str(t) for t in df.dtypes]).encode())
    h.update(pd.util.hash_pandas_object(df, index=False).values.tobytes())
    return h.hexdigest()
