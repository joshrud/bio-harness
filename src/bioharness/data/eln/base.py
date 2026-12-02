"""Shared machinery for ELN/LIMS connectors that speak a REST API.

An API connector fetches records once, flattens them into tables, caches the tables as Parquet under
``.bioharness/cache/eln/`` and exposes each as a read-only view ``<source>_<table>``. From then on the
assistant queries them with SQL like any file, and plots never touch the vendor's API.

Configuration lives in the source's ``options``::

    - name: elab
      type: elabftw
      options:
        url: https://eln.example.org
        api_key: env:ELABFTW_API_KEY     # never paste keys into harness.yaml
        refresh_minutes: 60              # re-fetch when the cache is older (0 = every start)
        max_records: 5000                # per table
        mock: false                      # true = built-in fake server, no account needed

A subclass sets ``label``/``secrets``/``setup`` and implements :meth:`fetch` (and :meth:`mock_handler`
so tests and demos run without an account).
"""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
import time
from pathlib import Path
from typing import Any, Iterable

import pandas as pd

from ..sources import Attached, Connector, _ident, _q
from .http import ElnApiError, MockTransport, ReadOnlyClient

CACHE_VERSION = "1"


class ElnConfigError(ValueError):
    pass


def resolve_secret(value: Any, what: str) -> str | None:
    if value is None:
        return None
    value = str(value)
    if value.startswith("env:"):
        var = value[4:]
        got = os.environ.get(var)
        if not got:
            raise ElnConfigError(f"{what}: environment variable {var} is not set")
        return got
    return value


def slug(s: Any) -> str:
    out = re.sub(r"[^0-9a-zA-Z]+", "_", str(s)).strip("_").lower() or "x"
    return "t_" + out if out[0].isdigit() else out


_TAG = re.compile(r"<[^>]+>")
_BLOCK = re.compile(r"</?(p|div|br|li|tr|h[1-6])[^>]*>", re.I)


def strip_html(s: Any, limit: int = 4000) -> str | None:
    """Notebook bodies come as HTML; the assistant only needs the words."""
    if s is None or (isinstance(s, float) and s != s):
        return None
    t = _BLOCK.sub("\n", str(s))
    t = html.unescape(_TAG.sub("", t))
    t = re.sub(r"[ \t\r\f\v]+", " ", t)
    t = re.sub(r"\n\s*\n+", "\n", t).strip()
    return t[:limit] if t else None


def scalar(v: Any) -> Any:
    """Make a cell Parquet-friendly: nested values become JSON text."""
    if isinstance(v, (dict, list, tuple)):
        return json.dumps(v, default=str, ensure_ascii=False) if v else None
    return v


def _texty(s: pd.Series) -> bool:
    """Object or string column (pandas 3 gives text its own dtype)."""
    return s.dtype == object or pd.api.types.is_string_dtype(s.dtype)


def numeric_if_possible(s: pd.Series) -> pd.Series:
    """Custom fields arrive as strings; turn a column numeric when every non-empty value is a number."""
    if not _texty(s):
        return s
    nonempty = s.dropna()
    nonempty = nonempty[nonempty.astype(str).str.strip() != ""]
    if nonempty.empty:
        return s
    conv = pd.to_numeric(nonempty, errors="coerce")
    if conv.notna().all():
        return pd.to_numeric(s.where(s.astype(str).str.strip() != ""), errors="coerce")
    return s


def frame(rows: list[dict], columns: Iterable[str] | None = None) -> pd.DataFrame:
    """Rows -> DataFrame with tidy column names, JSON-encoded nested cells and numeric custom fields."""
    df = pd.DataFrame(rows, columns=list(columns) if columns else None)
    seen: dict[str, int] = {}
    cols = []
    for c in df.columns:
        n = slug(c)
        if n in seen:
            seen[n] += 1
            n = f"{n}_{seen[n]}"
        else:
            seen[n] = 1
        cols.append(n)
    df.columns = cols
    for c in df.columns:
        if _texty(df[c]):
            df[c] = df[c].map(scalar)
            if df[c].dropna().map(type).nunique() > 1:
                df[c] = df[c].map(lambda v: None if v is None or (isinstance(v, float) and v != v) else str(v))
            df[c] = numeric_if_possible(df[c])
    return df


def pivot_fields(rows: list[dict], key: str, prefix: str = "field_") -> dict[Any, dict]:
    """Long (key, field, value) rows -> {key: {prefix+field: value}} for widening a main table."""
    out: dict[Any, dict] = {}
    for r in rows:
        out.setdefault(r[key], {})[prefix + slug(r["field"])] = r.get("value")
    return out


class ElnConnector(Connector):
    """Base for REST-API notebooks. Subclasses implement :meth:`fetch` and :meth:`mock_handler`."""

    api = True
    label = ""
    #: option names holding credentials; values may be ``env:VAR``
    secrets: tuple[str, ...] = ("api_key",)
    default_url: str | None = None
    #: a starter entry for ``bioharness init --eln TYPE``
    setup: dict = {}
    #: column descriptions shown to the assistant: table -> column -> text
    column_notes: dict[str, dict[str, str]] = {}
    #: seconds between calls (some vendors ask for it); mocks run unthrottled
    throttle_s: float = 0.0
    note = ""

    # ---------------------------------------------------------------- options
    @property
    def opts(self) -> dict:
        return self.source.options

    @property
    def mock(self) -> bool:
        return bool(self.opts.get("mock"))

    @property
    def max_records(self) -> int:
        return int(self.opts.get("max_records", 5000))

    @property
    def base_url(self) -> str:
        url = self.opts.get("url") or self.default_url
        if self.mock and not url:
            url = f"https://mock-{self.type}.invalid"
        if not url:
            raise ElnConfigError(f"source '{self.source.name}': {self.type} needs `options.url` (your server's address)")
        if ".example." in str(url) or str(url).startswith(("https://example.", "https://yourcompany.", "https://your-team.")):
            raise ElnConfigError(f"source '{self.source.name}': replace the placeholder url {url} with your server's "
                                 "address in harness.yaml (or set `mock: true` to try the built-in mock)")
        return str(url).rstrip("/")

    def secret(self, name: str, required: bool = True) -> str | None:
        v = self.opts.get(name)
        if v is None and self.mock:
            return f"mock-{name}"
        val = resolve_secret(v, f"source '{self.source.name}' option {name}")
        if val is None and required:
            raise ElnConfigError(f"source '{self.source.name}': {self.type} needs `options.{name}` "
                                 f"(e.g. {name}: env:{self.type.upper()}_{name.upper()})")
        return val

    def client(self, headers: dict | None = None, params: dict | None = None, base_url: str | None = None,
               allow_post: tuple[str, ...] = ()) -> ReadOnlyClient:
        if self.mock:
            transport = MockTransport(self.mock_handler())
            return ReadOnlyClient(base_url or self.base_url, transport, headers, params, allow_post,
                                  sleep=lambda s: None)
        return ReadOnlyClient(base_url or self.base_url, None, headers, params, allow_post,
                              throttle_s=float(self.opts.get("throttle_s", self.throttle_s)))

    # ---------------------------------------------------------- to implement
    def fetch(self) -> tuple[dict[str, pd.DataFrame], list[str]]:  # pragma: no cover
        """Return ({table: DataFrame}, notes)."""
        raise NotImplementedError

    def mock_handler(self):  # pragma: no cover
        raise NotImplementedError

    # ------------------------------------------------------------- plumbing
    def _cache_key(self) -> str:
        public = {k: v for k, v in self.opts.items() if k not in self.secrets and k != "refresh_minutes"}
        raw = json.dumps([self.type, CACHE_VERSION, public], sort_keys=True, default=str)
        return hashlib.sha256(raw.encode()).hexdigest()[:16]

    def _cache_dir(self) -> Path:
        root = self.cache_dir or Path(".bioharness") / "cache"
        return root / "eln" / f"{self.source.name}-{self._cache_key()}"

    def load(self) -> tuple[dict[str, Path], dict]:
        """Fetch (or reuse the cache) and return ({table: parquet path}, meta)."""
        d = self._cache_dir()
        meta_f = d / "meta.json"
        meta = json.loads(meta_f.read_text()) if meta_f.exists() else None
        refresh = float(self.opts.get("refresh_minutes", 60))
        fresh = meta is not None and (time.time() - meta["fetched_at"]) < refresh * 60
        if not fresh:
            from ...audit import note_event

            t0 = time.time()
            what = {"source": self.source.name, "type": self.type, "mock": self.mock,
                    "url": None if self.mock else self.opts.get("url") or self.default_url}
            try:
                tables, notes = self.fetch()
            except Exception as e:
                note_event("eln_sync", "error", f"{type(e).__name__}: {str(e)[:300]}",
                           duration_ms=(time.time() - t0) * 1000, **what)
                if meta is None:
                    raise
                meta = dict(meta)
                meta["notes"] = [f"could not refresh ({type(e).__name__}: {str(e)[:200]}); "
                                 f"showing data fetched {_ago(meta['fetched_at'])}"] + meta.get("notes", [])
            else:
                d.mkdir(parents=True, exist_ok=True)
                files = {}
                for name, df in tables.items():
                    f = d / f"{name}.parquet"
                    df.to_parquet(f, index=False)
                    files[name] = {"file": f.name, "rows": int(len(df))}
                meta = {"fetched_at": time.time(), "tables": files, "notes": notes,
                        "url": None if self.mock else self.base_url, "mock": self.mock}
                meta_f.write_text(json.dumps(meta, indent=1, default=str))
                note_event("eln_sync", duration_ms=(time.time() - t0) * 1000,
                           tables=[f"{self.source.name}_{t}" for t in files],
                           rows={t: v["rows"] for t, v in files.items()}, **what)
        return {t: d / v["file"] for t, v in meta["tables"].items()}, meta

    def attach(self, con) -> Attached:
        paths, meta = self.load()
        views, labels = [], {}
        for table, p in paths.items():
            v = f"{self.source.name}_{table}"
            con.execute(f"CREATE OR REPLACE VIEW {_ident(v)} AS SELECT * FROM read_parquet({_q(str(p))})")
            views.append(v)
            if self.column_notes.get(table):
                labels[v] = dict(self.column_notes[table])
        when = _ago(meta["fetched_at"])
        src = "built-in mock server (no account)" if meta.get("mock") else meta.get("url")
        note = (f"{self.label} via its REST API, read-only, fetched {when} from {src}. "
                f"{self.note}".strip())
        return Attached(views=views, catalogs=[], note=note,
                        labels=labels, notes=[f"{self.source.name}: {n}" for n in meta.get("notes", [])])

    def fingerprint(self) -> dict:
        try:
            meta = json.loads((self._cache_dir() / "meta.json").read_text())
        except (OSError, ValueError):
            meta = {}
        return {"type": self.type, "name": self.source.name,
                "url": None if self.mock else self.opts.get("url") or self.default_url, "mock": self.mock,
                "fetched_at": meta.get("fetched_at"),
                "tables": {t: v["rows"] for t, v in (meta.get("tables") or {}).items()}}


def _ago(ts: float) -> str:
    s = max(0, time.time() - ts)
    if s < 90:
        return "just now"
    if s < 5400:
        return f"{int(s // 60)} min ago"
    if s < 172800:
        return f"{int(s // 3600)} h ago"
    return time.strftime("%Y-%m-%d", time.localtime(ts))


__all__ = ["ElnConnector", "ElnConfigError", "ElnApiError", "frame", "strip_html", "slug", "pivot_fields",
           "resolve_secret", "numeric_if_possible"]
