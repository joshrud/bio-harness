"""Load and validate a project's ``harness.yaml``.

A harness.yaml describes where the researcher's data lives, a human-written
data dictionary, example question -> SQL pairs, and safety limits. Paths in
the file are resolved relative to the file itself.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

CONFIG_NAME = "harness.yaml"
FILE_TYPES = {".csv", ".tsv", ".txt", ".parquet", ".json", ".jsonl", ".ndjson"}
DSN_TYPES = {"postgres", "mysql", "benchling"}


class ConfigError(ValueError):
    pass


@dataclass
class Source:
    name: str
    type: str  # file | dir | duckdb | sqlite | postgres | mysql | benchling | an ELN API type
    path: Path | None = None
    dsn: str | None = None  # for postgres/mysql; may be "env:VARNAME"
    options: dict[str, Any] = field(default_factory=dict)

    def resolved_dsn(self) -> str | None:
        if self.dsn and self.dsn.startswith("env:"):
            var = self.dsn[4:]
            val = os.environ.get(var)
            if not val:
                raise ConfigError(f"source '{self.name}': environment variable {var} is not set")
            return val
        return self.dsn


@dataclass
class Limits:
    max_rows_returned: int = 200  # rows the LLM sees per query
    max_rows_plot: int = 2_000_000  # rows a plot may load
    max_rows_analysis: int = 20_000_000  # rows an analysis may load (single-cell count tables are long)
    query_timeout_s: float = 30.0
    plot_timeout_s: float = 120.0
    plot_memory_mb: int = 4096


@dataclass
class HarnessConfig:
    root: Path
    project: str
    sources: list[Source]
    dictionary: dict[str, Any] = field(default_factory=dict)
    examples: list[dict[str, str]] = field(default_factory=list)
    mask_columns: list[str] = field(default_factory=list)
    limits: Limits = field(default_factory=Limits)
    runs_dir: Path = Path("bioharness_runs")
    style: dict[str, Any] = field(default_factory=dict)
    themes: dict[str, Any] = field(default_factory=dict)  # inline saved themes
    themes_dir: Path = Path("bioharness_themes")
    audit: bool = True  # append-only log of every operation (see bioharness/audit.py)
    audit_dir: Path = Path("bioharness_audit")
    path: Path | None = None

    @property
    def allowed_dirs(self) -> list[Path]:
        dirs: list[Path] = []
        for s in self.sources:
            if s.path is not None:
                dirs.append(s.path if s.path.is_dir() else s.path.parent)
        return dirs


def find_config(start: Path | None = None) -> Path:
    """Locate harness.yaml: $BIOHARNESS_CONFIG, else walk up from ``start``."""
    env = os.environ.get("BIOHARNESS_CONFIG")
    if env:
        p = Path(env).expanduser()
        if not p.exists():
            raise ConfigError(f"BIOHARNESS_CONFIG points to missing file: {p}")
        return p.resolve()
    cur = (start or Path.cwd()).resolve()
    for d in [cur, *cur.parents]:
        cand = d / CONFIG_NAME
        if cand.exists():
            return cand
    raise ConfigError(
        f"No {CONFIG_NAME} found in {cur} or its parents. Run `bioharness init` in your project folder."
    )


def _infer_type(path: Path) -> str:
    if path.is_dir():
        return "dir"
    suf = path.suffix.lower()
    if suf in {".duckdb", ".ddb"}:
        return "duckdb"
    if suf in {".sqlite", ".sqlite3", ".db"}:
        return "sqlite"
    if suf in FILE_TYPES or path.name.endswith((".csv.gz", ".tsv.gz")):
        return "file"
    from .data.readers import match

    if match(path) is not None:
        return "file"
    raise ConfigError(f"Can't tell what kind of data source {path} is; set `type:` explicitly")


def load_config(path: Path | str | None = None) -> HarnessConfig:
    cfg_path = Path(path).expanduser().resolve() if path else find_config()
    if not cfg_path.exists():
        raise ConfigError(f"Config file not found: {cfg_path}")
    raw = yaml.safe_load(cfg_path.read_text()) or {}
    root = cfg_path.parent

    sources: list[Source] = []
    for i, s in enumerate(raw.get("sources") or []):
        if not isinstance(s, dict) or "name" not in s:
            raise ConfigError(f"sources[{i}] needs at least a `name`")
        name = str(s["name"])
        if not name.replace("_", "").isalnum():
            raise ConfigError(f"source name '{name}' must be letters, digits and underscores")
        p = Path(s["path"]).expanduser() if s.get("path") else None
        if p is not None and not p.is_absolute():
            p = (root / p).resolve()
        typ = s.get("type")
        if typ is None:
            if p is None:
                raise ConfigError(f"source '{name}' needs `path` or `type`")
            if not p.exists():
                raise ConfigError(f"source '{name}': path does not exist: {p}")
            typ = _infer_type(p)
        from .data.sources import REGISTRY

        if typ not in REGISTRY:
            raise ConfigError(f"source '{name}': unknown type '{typ}'. Known: {sorted(REGISTRY)}")
        if typ in DSN_TYPES and not s.get("dsn") and not (typ == "benchling" and p is not None):
            raise ConfigError(f"source '{name}': {typ} needs `dsn` (e.g. dsn: env:PG_DSN)")
        api = getattr(REGISTRY[typ], "api", False)
        if typ not in DSN_TYPES and p is None and not api:
            raise ConfigError(f"source '{name}': {typ} needs `path`")
        sources.append(
            Source(name=name, type=typ, path=p, dsn=s.get("dsn"), options=dict(s.get("options") or {}))
        )

    if len({s.name for s in sources}) != len(sources):
        raise ConfigError("source names must be unique")

    limits = Limits(**(raw.get("limits") or {}))
    runs_dir = Path(raw.get("runs_dir") or "bioharness_runs").expanduser()
    if not runs_dir.is_absolute():
        runs_dir = root / runs_dir

    themes_dir = Path(raw.get("themes_dir") or "bioharness_themes").expanduser()
    if not themes_dir.is_absolute():
        themes_dir = root / themes_dir
    audit_dir = Path(raw.get("audit_dir") or "bioharness_audit").expanduser()
    if not audit_dir.is_absolute():
        audit_dir = root / audit_dir
    audit = raw.get("audit", True)
    if not isinstance(audit, bool):
        raise ConfigError("`audit:` must be true or false")
    style = raw.get("style") or {}
    themes = raw.get("themes") or {}
    if not isinstance(style, dict):
        raise ConfigError("`style:` must be a mapping of style settings (see docs/plot-styling.md)")
    if not isinstance(themes, dict):
        raise ConfigError("`themes:` must map theme names to style settings")

    return HarnessConfig(
        root=root,
        project=str(raw.get("project") or root.name),
        sources=sources,
        dictionary=raw.get("dictionary") or {},
        examples=list(raw.get("examples") or []),
        mask_columns=[c.lower() for c in (raw.get("mask_columns") or [])],
        limits=limits,
        runs_dir=runs_dir,
        style=style,
        themes=themes,
        themes_dir=themes_dir,
        audit=audit,
        audit_dir=audit_dir,
        path=cfg_path,
    )
