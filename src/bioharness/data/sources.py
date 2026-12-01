"""Pluggable data-source connectors.

Every connector exposes the researcher's data to one read-only DuckDB
connection, either as views (files) or as an attached read-only catalog
(databases). To add a new kind of source (another ELN, LIMS or database),
subclass :class:`Connector`, implement :meth:`attach`, and register it with
``@register("mytype")``. It then works in ``harness.yaml`` as ``type: mytype``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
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


class Connector:
    type: str = ""
    #: True if attaching needs a DuckDB extension that may require a download
    needs_extension: str | None = None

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


def _file_view(con, name: str, path: Path, options: dict) -> None:
    suf = path.suffix.lower()
    reader = FILE_READERS.get(suf)
    if reader is None:
        raise ValueError(f"Unsupported file type: {path}")
    extra = ""
    if path.name.endswith((".tsv", ".tsv.gz")):
        extra = ", delim='\\t'"
    for k, v in (options or {}).items():
        if isinstance(v, bool):
            extra += f", {k}={'true' if v else 'false'}"
        elif isinstance(v, (int, float)):
            extra += f", {k}={v}"
        else:
            extra += f", {k}={_q(str(v))}"
    con.execute(f"CREATE OR REPLACE VIEW {_ident(name)} AS SELECT * FROM {reader}({_q(str(path))}{extra})")


@register("file")
class FileConnector(Connector):
    """One CSV/TSV/Parquet/JSON file, exposed as a view named after the source."""

    def attach(self, con):
        _file_view(con, self.source.name, self.source.path, self.source.options)
        return Attached(views=[self.source.name], catalogs=[])


@register("dir")
class DirConnector(Connector):
    """A folder of files; each file becomes a view ``<source>_<file stem>``.

    With ``options: {prefix: false}`` the views are named by file stem only.
    """

    def attach(self, con):
        opts = dict(self.source.options)
        prefix = opts.pop("prefix", True)
        views = []
        for f in sorted(self.source.path.rglob("*")):
            if not f.is_file() or f.suffix.lower() not in FILE_READERS:
                continue
            name = view_name(f)
            if prefix:
                name = f"{self.source.name}_{name}"
            _file_view(con, name, f, opts)
            views.append(name)
        return Attached(views=views, catalogs=[])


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
