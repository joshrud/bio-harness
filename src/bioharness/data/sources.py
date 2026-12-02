"""Pluggable data-source connectors.

Every connector exposes the researcher's data to one read-only DuckDB
connection, either as views (files) or as an attached read-only catalog
(databases). To add a new kind of source (another ELN, LIMS or database),
subclass :class:`Connector`, implement :meth:`attach`, and register it with
``@register("mytype")``. It then works in ``harness.yaml`` as ``type: mytype``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Callable

if TYPE_CHECKING:  # pragma: no cover
    import duckdb

    from ..config import Source

FILE_READERS = {
    ".csv": "read_csv_auto",
    ".tsv": "read_csv_auto",
    ".txt": "read_csv_auto",
    ".gz": "read_csv_auto",
    ".parquet": "read_parquet",
    ".json": "read_json_auto",
    ".jsonl": "read_json_auto",
    ".ndjson": "read_json_auto",
}


def _q(s: str) -> str:
    """Quote a SQL string literal."""
    return "'" + s.replace("'", "''") + "'"


def _ident(s: str) -> str:
    return '"' + s.replace('"', '""') + '"'


def view_name(path: Path) -> str:
    stem = path.name.split(".")[0]
    name = re.sub(r"[^0-9a-zA-Z_]", "_", stem).strip("_").lower() or "table"
    if name[0].isdigit():
        name = "t_" + name
    return name


@dataclass
class Attached:
    """What a connector exposed: plain views and/or catalogs (attached DBs)."""

    views: list[str]
    catalogs: list[str]
    note: str = ""
    #: column descriptions from the files themselves (SAS labels, FCS markers, VCF INFO headers): view -> col -> text
    labels: dict = field(default_factory=dict)
    #: per-file notes from readers (caps, subsampling, counts) and files that couldn't be read
    notes: list = field(default_factory=list)


class Connector:
    type: str = ""
    #: True if attaching needs a DuckDB extension that may require a download
    needs_extension: str | None = None

    #: where converted files (VCF, h5ad, FCS, Excel ...) are cached as Parquet; set by the engine
    cache_dir: Path | None = None

    def __init__(self, source: "Source"):
        self.source = source

    def attach(self, con: "duckdb.DuckDBPyConnection") -> Attached:  # pragma: no cover
        raise NotImplementedError

    def fingerprint(self) -> dict:
        """Cheap identity of the underlying data, stored in provenance."""
        p = self.source.path
        if p is None:
            return {"type": self.type, "name": self.source.name}
        files = [p] if p.is_file() else sorted(x for x in p.rglob("*") if x.is_file())
        return {
            "type": self.type,
            "name": self.source.name,
            "files": [
                {"path": str(f), "bytes": f.stat().st_size, "mtime": int(f.stat().st_mtime)}
                for f in files[:500]
            ],
        }

    def _load_ext(self, con: "duckdb.DuckDBPyConnection") -> None:
        if not self.needs_extension:
            return
        ext = self.needs_extension
        try:
            con.execute(f"LOAD {ext}")
        except Exception:
            con.execute(f"INSTALL {ext}")
            con.execute(f"LOAD {ext}")


REGISTRY: dict[str, type[Connector]] = {}


def register(name: str) -> Callable[[type[Connector]], type[Connector]]:
    def deco(cls: type[Connector]) -> type[Connector]:
        cls.type = name
        REGISTRY[name] = cls
        return cls

    return deco


def connector_for(source: "Source") -> Connector:
    try:
        return REGISTRY[source.type](source)
    except KeyError:
        raise ValueError(f"Unknown source type '{source.type}'. Known: {sorted(REGISTRY)}") from None


def _native_reader(path: Path) -> str | None:
    name = path.name.lower()
    if name.endswith((".csv.gz", ".tsv.gz", ".txt.gz")):
        return "read_csv_auto"
    if name.endswith(".gz"):
        return None
    return FILE_READERS.get(path.suffix.lower())


def readable(path: Path, options: dict | None = None) -> bool:
    from . import readers

    try:
        return readers.match(path, options) is not None or _native_reader(path) is not None
    except ValueError:
        return False


def _csv_view(con, name: str, path: Path, options: dict) -> None:
    reader = _native_reader(path)
    if reader is None:
        raise ValueError(f"Unsupported file type: {path}")
    extra = ""
    if path.name.lower().endswith((".tsv", ".tsv.gz")):
        extra = ", delim='\\t'"
    for k, v in (options or {}).items():
        if isinstance(v, bool):
            extra += f", {k}={'true' if v else 'false'}"
        elif isinstance(v, (int, float)):
            extra += f", {k}={v}"
        else:
            extra += f", {k}={_q(str(v))}"
    con.execute(f"CREATE OR REPLACE VIEW {_ident(name)} AS SELECT * FROM {reader}({_q(str(path))}{extra})")


READER_CACHE_VERSION = "1"


def _convert(path: Path, options: dict, cache_dir: Path | None):
    """Run a format reader once and cache its tables as Parquet; later loads read the cache."""
    import hashlib
    import json

    from . import readers

    fn = readers.match(path, options)
    st = path.stat()
    key = hashlib.sha256(json.dumps([str(path.resolve()), st.st_size, int(st.st_mtime), options,
                                     READER_CACHE_VERSION, fn.__name__], sort_keys=True, default=str).encode()).hexdigest()[:24]
    if cache_dir is None:
        cache_dir = path.parent / ".bioharness" / "cache"
    d = cache_dir / key
    meta_f = d / "meta.json"
    if meta_f.exists():
        meta = json.loads(meta_f.read_text())
    else:
        conv = fn(path, dict(options))
        d.mkdir(parents=True, exist_ok=True)
        files = {}
        for suffix, df in conv.tables.items():
            fname = f"{suffix or 'main'}.parquet"
            df = df.copy()
            df.columns = [str(c) for c in df.columns]
            for c in df.columns:  # mixed-type object columns don't survive Parquet
                if df[c].dtype == object and df[c].map(type).nunique() > 1:
                    df[c] = df[c].map(lambda v: None if v is None or (isinstance(v, float) and v != v) else str(v))
            df.to_parquet(d / fname, index=False)
            files[suffix] = fname
        meta = {"reader": fn.__name__, "files": files, "labels": conv.labels, "notes": conv.notes}
        meta_f.write_text(json.dumps(meta, default=str))
    return d, meta


def _file_view(con, name: str, path: Path, options: dict, cache_dir: Path | None = None) -> tuple[list[str], dict, list, str | None]:
    """Expose one file as one or more views. Returns (views, labels, notes, reader name)."""
    from . import readers

    options = dict(options or {})
    if readers.match(path, options) is None:
        options.pop("format", None)
        _csv_view(con, name, path, options)
        return [name], {}, [], None
    d, meta = _convert(path, options, cache_dir)
    views, labels = [], {}
    for suffix, fname in meta["files"].items():
        v = name if not suffix else f"{name}_{suffix}"
        con.execute(f"CREATE OR REPLACE VIEW {_ident(v)} AS SELECT * FROM read_parquet({_q(str(d / fname))})")
        views.append(v)
        if meta["labels"].get(suffix):
            labels[v] = meta["labels"][suffix]
    notes = [f"{path.name}: {n}" for n in meta.get("notes", [])]
    return views, labels, notes, meta["reader"]


#: per-sample files that are more useful stacked into one table with a `file` column
COMBINE = {"read_fcs": "fcs_events", "read_kraken": "kraken_reports", "read_metaphlan": "metaphlan_profiles"}


@register("file")
class FileConnector(Connector):
    """One file, exposed as a view named after the source (plus extra views for multi-table formats)."""

    def attach(self, con):
        views, labels, notes, _ = _file_view(con, self.source.name, self.source.path, self.source.options,
                                             self.cache_dir)
        return Attached(views=views, catalogs=[], labels=labels, notes=notes)


SKIP_DIRS = {".bioharness", "bioharness_runs", ".git", "__pycache__", ".ipynb_checkpoints"}


@register("dir")
class DirConnector(Connector):
    """A folder of files; each file becomes a view ``<source>_<file stem>``.

    With ``options: {prefix: false}`` the views are named by file stem only. Files of the same
    per-sample kind (FCS, Kraken2 or MetaPhlAn reports) are also stacked into one view with a
    ``file`` column. A file that can't be read is reported and skipped.
    """

    def attach(self, con):
        opts = dict(self.source.options)
        prefix = opts.pop("prefix", True)
        views, labels, notes = [], {}, []
        stacks: dict[str, list[tuple[str, str]]] = {}
        used: set[str] = set()
        for f in sorted(self.source.path.rglob("*")):
            rel = f.relative_to(self.source.path)
            if not f.is_file() or any(part in SKIP_DIRS or part.startswith(".") for part in rel.parts):
                continue
            if not readable(f, opts):
                continue
            name = view_name(f)
            if prefix:
                name = f"{self.source.name}_{name}"
            while name in used:
                name += "_2"
            used.add(name)
            try:
                v, lab, nt, rdr = _file_view(con, name, f, opts, self.cache_dir)
            except Exception as e:
                notes.append(f"{rel}: could not be read ({type(e).__name__}: {str(e)[:200]})")
                continue
            views += v
            labels.update(lab)
            notes += nt
            if rdr in COMBINE:
                stacks.setdefault(rdr, []).append((name, f.name))
        for rdr, members in stacks.items():
            if len(members) < 2:
                continue
            vname = COMBINE[rdr] if not prefix else f"{self.source.name}_{COMBINE[rdr]}"
            union = " UNION ALL BY NAME ".join(f"SELECT {_q(fname)} AS file, * FROM {_ident(v)}" for v, fname in members)
            con.execute(f"CREATE OR REPLACE VIEW {_ident(vname)} AS {union}")
            views.append(vname)
            notes.append(f"{vname}: {len(members)} files stacked, with a `file` column")
        return Attached(views=views, catalogs=[], labels=labels, notes=notes)


@register("duckdb")
class DuckDBConnector(Connector):
    def attach(self, con):
        con.execute(f"ATTACH {_q(str(self.source.path))} AS {_ident(self.source.name)} (READ_ONLY)")
        return Attached(views=[], catalogs=[self.source.name])


@register("sqlite")
class SQLiteConnector(Connector):
    needs_extension = "sqlite"

    def attach(self, con):
        self._load_ext(con)
        con.execute(
            f"ATTACH {_q(str(self.source.path))} AS {_ident(self.source.name)} (TYPE sqlite, READ_ONLY)"
        )
        return Attached(views=[], catalogs=[self.source.name])


@register("postgres")
class PostgresConnector(Connector):
    """Any Postgres database. Use a read-only role; we also attach READ_ONLY."""

    needs_extension = "postgres"
    default_options: dict = {}

    def dsn(self) -> str:
        dsn = self.source.resolved_dsn()
        opts = {**self.default_options, **self.source.options}
        for k, v in opts.items():
            if k in {"schema"}:
                continue
            if f"{k}=" not in dsn:
                dsn = f"{dsn} {k}={v}"
        return dsn

    def attach(self, con):
        self._load_ext(con)
        opts = {**self.default_options, **self.source.options}
        schema = f", SCHEMA {_q(opts['schema'])}" if opts.get("schema") else ""
        con.execute(
            f"ATTACH {_q(self.dsn())} AS {_ident(self.source.name)} (TYPE postgres, READ_ONLY{schema})"
        )
        return Attached(views=[], catalogs=[self.source.name])

    def fingerprint(self) -> dict:
        if self.source.dsn is None:
            return super().fingerprint()
        return {"type": self.type, "name": self.source.name}


@register("mysql")
class MySQLConnector(PostgresConnector):
    needs_extension = "mysql"

    def attach(self, con):
        self._load_ext(con)
        con.execute(f"ATTACH {_q(self.dsn())} AS {_ident(self.source.name)} (TYPE mysql, READ_ONLY)")
        return Attached(views=[], catalogs=[self.source.name])


@register("benchling")
class BenchlingWarehouseConnector(PostgresConnector):
    """Benchling Data Warehouse (a read-only Postgres replica of your tenant).

    Ask your Benchling admin for warehouse credentials, then::

        - name: benchling
          type: benchling
          dsn: env:BENCHLING_WAREHOUSE_DSN
          # e.g. "host=postgres-warehouse.<tenant>.benchling.com port=5432
          #       dbname=warehouse user=<user> password=<pw>"

    Entity schemas, results schemas and registry tables then appear as
    ``benchling.<table>`` (Benchling's warehouse uses schema ``public``).

    For offline testing, give ``path:`` (a DuckDB file shaped like the
    warehouse, e.g. ``examples/benchling_mock/warehouse.duckdb``) instead of
    ``dsn:``. The tables then show up under the same names.
    """

    default_options = {"sslmode": "require", "schema": "public"}

    def attach(self, con):
        if self.source.dsn is None and self.source.path is not None:
            con.execute(f"ATTACH {_q(str(self.source.path))} AS {_ident(self.source.name)} (READ_ONLY)")
            a = Attached(views=[], catalogs=[self.source.name])
        else:
            a = super().attach(con)
        a.note = (
            "Benchling warehouse: tables are named after schema system names; "
            "`*$raw` tables include archived rows, the plain tables exclude them."
        )
        return a


def known_types() -> list[str]:
    return sorted(REGISTRY)


from . import eln  # noqa: E402,F401  (registers the REST-API ELN connectors)
