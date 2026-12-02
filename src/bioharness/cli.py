"""Command line: ``bioharness init | demo | model | serve | check | runs | rerun | audit | mcp-config``."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from importlib import resources
from pathlib import Path
from typing import Any

import yaml

from . import __version__
from .config import CONFIG_NAME, ConfigError, load_config

SERVERS = ("data", "plot", "stats", "provenance")
DATA_SUFFIXES = {".csv", ".tsv", ".parquet", ".duckdb", ".ddb", ".sqlite", ".sqlite3", ".db"}


# --------------------------------------------------------------------- helpers
def _exe() -> list[str]:
    """How MCP clients should launch bio-harness."""
    # On PATH, or the script running right now (e.g. .venv/bin/bioharness called by path)
    for found in (shutil.which("bioharness"), sys.argv[0] if Path(sys.argv[0]).name == "bioharness" else None):
        if found and "/archive-v" not in found and "/.cache/" not in found:  # not a throwaway uvx env
            return [str(Path(found).resolve())]
    return ["uvx", "--from", "git+https://github.com/joshrud/bio-harness", "bioharness"]


def _server_cmd(name: str, cfg: Path) -> list[str]:
    return [*_exe(), "serve", name, "--config", str(cfg)]


def _demo_root():
    return resources.files("bioharness") / "demo"


def _say(msg: str = "") -> None:
    print(msg, file=sys.stderr)


# ----------------------------------------------------------------- harness.yaml
def _guess_sources(project: Path, data_args: list[str]) -> list[dict[str, Any]]:
    sources: list[dict[str, Any]] = []
    cands: list[Path] = [Path(d).expanduser() for d in data_args]
    if not cands:
        if (project / "data").is_dir():
            cands.append(project / "data")
        # top-level files too (JSON is left out: too many config files are JSON)
        from .data.readers import suffixes

        known = DATA_SUFFIXES | set(suffixes())
        cands += sorted(p for p in project.iterdir() if p.is_file() and (
            p.suffix.lower() in known or any(p.name.lower().endswith(x) for x in known)))
    used = set()
    for c in cands:
        c = c if c.is_absolute() else (project / c)
        if not c.exists():
            raise ConfigError(f"Data path not found: {c}")
        from .data.sources import view_name

        name = view_name(c) if c.is_file() else ("data" if c.name == "data" else view_name(c))
        while name in used:
            name += "_2"
        used.add(name)
        try:
            rel = c.resolve().relative_to(project.resolve())
        except ValueError:
            rel = c.resolve()
        src: dict[str, Any] = {"name": name, "path": str(rel)}
        if c.is_dir():
            src["options"] = {"prefix": False}
        sources.append(src)
    return sources


def _draft_col(c: dict[str, Any]) -> str:
    ex = f"e.g. {', '.join(c['examples'])}" if c["examples"] else ""
    if c.get("description"):  # a label that came with the file (SAS/SPSS label, FCS marker, VCF header)
        return f"{c['description']} ({ex})" if ex else c["description"]
    return ex


def _draft_dictionary(cfg_path: Path) -> dict[str, Any]:
    """Introspect the connected tables and draft an (empty) data dictionary to fill in."""
    from .data.engine import DataEngine

    cfg = load_config(cfg_path)
    eng = DataEngine(cfg)
    tables: dict[str, Any] = {}
    for t in eng.tables():
        try:
            d = eng.describe(t["name"], example_values=3)
        except Exception:
            continue
        tables[t["name"]] = {
            "description": "",
            "columns": {c["column"]: _draft_col(c) for c in d["columns"]},
        }
    for name, err in eng.errors.items():
        _say(f"  ! source '{name}' could not be opened: {err}")
    return {"tables": tables}


HEADER = """# bio-harness project config. Docs: https://github.com/joshrud/bio-harness/blob/main/docs/harness-yaml.md
#
# sources:      where your data lives (files, folders, DuckDB/SQLite/Postgres/MySQL, Benchling warehouse)
# dictionary:   plain-English descriptions the assistant reads before writing SQL. Fill these in:
#               units, what codes mean, which column is "the" treatment, known caveats.
# examples:     question -> SQL pairs that show the assistant how your data is usually queried.
# mask_columns: columns whose values are never shown to the model (e.g. names, MRNs).
"""


def write_harness_yaml(project: Path, sources: list[dict[str, Any]], name: str | None, force: bool,
                       extra: dict[str, Any] | None = None) -> Path:
    cfg_path = project / CONFIG_NAME
    if cfg_path.exists() and not force:
        _say(f"  = keeping existing {cfg_path.name} (use --force to overwrite)")
        return cfg_path
    body: dict[str, Any] = {"project": name or project.name, "sources": sources}
    body.update(extra or {})
    body.setdefault("mask_columns", [])
    body.setdefault("limits", {"max_rows_returned": 200, "query_timeout_s": 30, "plot_timeout_s": 120})
    body.setdefault("style", {"context": "paper", "font_scale": 1.2, "dpi": 300})
    cfg_path.write_text(HEADER + yaml.safe_dump(body, sort_keys=False, allow_unicode=True))
    if "dictionary" not in body:
        try:
            body["dictionary"] = _draft_dictionary(cfg_path)
            body.setdefault("examples", [{"question": "", "sql": ""}])
            cfg_path.write_text(HEADER + yaml.safe_dump(body, sort_keys=False, allow_unicode=True))
        except Exception as e:  # never block setup on introspection
            _say(f"  ! could not draft the data dictionary: {e}")
    _say(f"  + wrote {cfg_path}")
    return cfg_path


# --------------------------------------------------------------- client configs
# Public bio MCP servers that pair well with your own data (`init --add NAME`). They run with uvx, fetch
# from public databases over the internet, and never see your files. Commands follow each project's README.
EXTRA_SERVERS: dict[str, dict[str, Any]] = {
    "gget": {"command": ["uvx", "gget-mcp", "stdio"],
             "about": "gget: Ensembl, UniProt, BLAST, Enrichr, PDB, AlphaFold, COSMIC, ARCHS4 lookups"},
    "biomcp": {"command": ["uvx", "--from", "biomcp-python==0.7.3", "biomcp", "run"],
               "about": "BioMCP: ClinicalTrials.gov, PubMed/PubTator, variant annotation (MyVariant, cBioPortal)"},
}


def opencode_config(cfg_path: Path, benchling_tenant: str | None = None, add: list[str] | tuple = ()) -> dict[str, Any]:
    servers: dict[str, Any] = {
        f"bioharness-{s}": {"type": "local", "command": _server_cmd(s, cfg_path), "codemode": False}
        for s in SERVERS
    }
    for name in add:
        servers[name] = {"type": "local", "command": EXTRA_SERVERS[name]["command"]}
    if benchling_tenant:
        servers["benchling"] = {
            "type": "remote",
            "url": f"https://{benchling_tenant}.mcp.benchling.com/mcp",
        }
    return {
        "$schema": "https://opencode.ai/config.json",
        "default_agent": "bio-analyst",
        "mcp": {"servers": servers},
    }


def mcp_servers_json(cfg_path: Path, add: list[str] | tuple = ()) -> dict[str, Any]:
    """The ``mcpServers`` block used by Claude Desktop, Claude Code (.mcp.json), Cursor and others."""
    out = {}
    for s in SERVERS:
        cmd = _server_cmd(s, cfg_path)
        out[f"bioharness-{s}"] = {"command": cmd[0], "args": cmd[1:]}
    for name in add:
        cmd = EXTRA_SERVERS[name]["command"]
        out[name] = {"command": cmd[0], "args": cmd[1:]}
    return {"mcpServers": out}


def _merge_json(path: Path, new: dict[str, Any], force: bool) -> None:
    if path.exists():
        try:
            old = json.loads(path.read_text())
        except json.JSONDecodeError:
            if not force:
                _say(f"  ! {path.name} exists but isn't plain JSON (comments?). Add these servers by hand:")
                print(json.dumps(new, indent=2))
                return
            old = {}
        merged = _deep_merge(old, new)
    else:
        merged = new
    path.write_text(json.dumps(merged, indent=2) + "\n")
    _say(f"  + wrote {path}")


def _deep_merge(a: dict, b: dict) -> dict:
    out = dict(a)
    for k, v in b.items():
        out[k] = _deep_merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def install_opencode(project: Path, cfg_path: Path, benchling_tenant: str | None, force: bool,
                     add: list[str] | tuple = ()) -> None:
    _merge_json(project / "opencode.json", opencode_config(cfg_path, benchling_tenant, add), force)
    agents = project / ".opencode" / "agents"
    agents.mkdir(parents=True, exist_ok=True)
    dest = agents / "bio-analyst.md"
    if dest.exists() and not force:
        _say(f"  = keeping existing {dest.relative_to(project)}")
    else:
        src = resources.files("bioharness") / "integrations" / "opencode" / "bio-analyst.md"
        dest.write_text(src.read_text())
        _say(f"  + wrote {dest.relative_to(project)}")


def install_claude_code(project: Path, cfg_path: Path, force: bool, add: list[str] | tuple = ()) -> None:
    _merge_json(project / ".mcp.json", mcp_servers_json(cfg_path, add), force)


def install_skills(project: Path, force: bool) -> None:
    """Copy the domain playbooks to ``.claude/skills/<name>/SKILL.md``.

    Claude Code reads that folder, and opencode reads it too (its Claude-compatible skills path), so one
    copy serves both clients. Existing skills are kept unless --force.
    """
    from bioharness.playbooks import skill_dirs

    root = project / ".claude" / "skills"
    wrote = kept = 0
    for d in skill_dirs():
        dest = root / d.name / "SKILL.md"
        if dest.exists() and not force:
            kept += 1
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text((d / "SKILL.md").read_text())
        wrote += 1
    _say(f"  + wrote {wrote} domain playbooks to .claude/skills" + (f" (kept {kept} existing)" if kept else ""))


# --------------------------------------------------------------------- commands
def cmd_init(a: argparse.Namespace) -> int:
    project = Path(a.dir).expanduser().resolve()
    project.mkdir(parents=True, exist_ok=True)
    _say(f"Setting up bio-harness in {project}")
    sources = _guess_sources(project, a.data or [])
    if a.benchling_dsn_env:
        sources.append({"name": "benchling", "type": "benchling", "dsn": f"env:{a.benchling_dsn_env}"})
    for typ in dict.fromkeys(a.eln or []):
        sources.append(eln_stub(typ))
    if not sources:
        _say("  ! no data found. Put files in ./data, or pass --data PATH (repeatable). Writing an empty config.")
    cfg_path = write_harness_yaml(project, sources, a.name, a.force)
    _install_clients(project, cfg_path, a)
    _next_steps(project, a.client)
    return 0


def eln_stub(typ: str) -> dict[str, Any]:
    """A harness.yaml entry for an ELN API, with credentials read from environment variables."""
    from bioharness.data.sources import REGISTRY

    cls = REGISTRY[typ]
    secrets = [v[4:] for v in cls.setup.values() if isinstance(v, str) and v.startswith("env:")]
    _say(f"  + added a {cls.label} source: edit its url in harness.yaml, then set {', '.join(secrets)} "
         f"(or add `mock: true` to try it without an account)")
    return {"name": typ, "type": typ, "options": {**cls.setup, "refresh_minutes": 60}}


def _install_clients(project: Path, cfg_path: Path, a: argparse.Namespace) -> None:
    clients = {"opencode", "claude-code"} if a.client == "all" else {a.client}
    add = list(dict.fromkeys(getattr(a, "add", None) or []))
    if "opencode" in clients:
        install_opencode(project, cfg_path, a.benchling_tenant, a.force, add)
        if getattr(a, "model", None):
            set_model(project, a.model, a.llm_url, a.llm_key_env, a.llm_context)
    if "claude-code" in clients:
        install_claude_code(project, cfg_path, a.force, add)
    for name in add:
        _say(f"  + registered {EXTRA_SERVERS[name]['about']} (runs with uvx; needs internet)")
    if clients & {"opencode", "claude-code"}:
        install_skills(project, a.force)


def _next_steps(project: Path, client: str) -> None:
    _say("")
    _say("Next:")
    _say(f"  cd {project}")
    _say("  bioharness check            # confirm your tables are visible")
    if client in ("opencode", "all"):
        _say("  opencode                    # the bio-analyst agent is the default; ask for a figure")
    if client in ("claude-code", "all"):
        _say("  claude                      # .mcp.json registers the bio-harness servers")
    _say("Edit harness.yaml to describe your columns; the assistant reads it before writing SQL.")


def build_benchling_mock(dest: Path) -> Path:
    """Load the Benchling-shaped CSVs into a DuckDB file with schema ``public``."""
    import duckdb

    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        dest.unlink()
    con = duckdb.connect(str(dest))
    con.execute("CREATE SCHEMA public")
    src = _demo_root() / "benchling"
    for f in sorted(src.iterdir(), key=lambda p: p.name):
        if not f.name.endswith(".csv"):
            continue
        with resources.as_file(f) as fp:
            table = f.name[:-4].replace('"', "")
            con.execute(f'CREATE TABLE public."{table}" AS SELECT * FROM read_csv_auto(?)', [str(fp)])
    con.close()
    return dest


DEMO_DICTIONARY = {
    "tables": {
        "samples": {
            "description": "One row per sample in the inflammation experiment (primary macrophages, 3 treatments x 2 timepoints x 6 replicates). Simulated data.",
            "columns": {
                "sample_id": "Sample identifier, joins to expression.sample_id",
                "treatment": "vehicle (control), drug_a (pro-inflammatory), drug_b (anti-inflammatory)",
                "dose_um": "Drug dose in micromolar (0 for vehicle)",
                "timepoint_h": "Hours after treatment: 6 or 24",
                "replicate": "Biological replicate 1-6",
                "sex": "Donor sex, F/M",
                "batch": "Processing batch B1/B2 (small batch effect on expression)",
                "donor_name": "Identifying; masked",
                "viability_pct": "Cell viability (%) at harvest; one value missing (S29)",
            },
        },
        "expression": {
            "description": "RNA-seq expression, long format: one row per sample x gene.",
            "columns": {"sample_id": "Joins to samples.sample_id", "gene": "HGNC gene symbol", "log2_cpm": "log2 counts per million, normalised"},
        },
        "de_results": {
            "description": "Differential expression, drug_a vs vehicle at 24 h (genome-wide).",
            "columns": {
                "log2_fold_change": "log2(drug_a / vehicle)",
                "pvalue": "Wald test p-value",
                "padj": "Benjamini-Hochberg adjusted p-value; use this for significance",
                "base_mean": "Mean normalised count across samples",
            },
        },
        "dose_response": {
            "description": "Cell viability after 72 h across a 9-point dilution series, triplicates.",
            "columns": {"concentration_um": "Concentration in micromolar (log-spaced)", "viability_pct": "% of vehicle"},
        },
        "benchling.public.luciferase_reporter_assay": {
            "description": "Benchling results schema (mock): NF-kB pathway luciferase reporter readings per plasmid, stimulus and replicate. Excludes archived rows; the $raw table has them.",
            "columns": {
                "plasmid": "Links to benchling.public.plasmid.id",
                "entry_id$": "Notebook entry the result was recorded in (benchling.public.entry.id)",
                "stimulus": "unstimulated or LPS",
                "luminescence_rlu": "Relative light units",
            },
        },
        "benchling.public.plasmid": {
            "description": "Benchling registry entity schema (mock): reporter plasmids.",
            "columns": {"insert_gene": "Promoter driving luciferase (none = empty vector control)", "file_registry_id$": "Registry ID, e.g. PLS001"},
        },
    }
}

DEMO_EXAMPLES = [
    {
        "question": "IL6 expression by treatment at 24 h",
        "sql": "SELECT s.sample_id, s.treatment, e.log2_cpm FROM expression e JOIN samples s USING (sample_id) WHERE e.gene = 'IL6' AND s.timepoint_h = 24",
    },
    {
        "question": "Reporter signal by plasmid insert and stimulus (Benchling)",
        "sql": 'SELECT p.insert_gene, r.stimulus, r.luminescence_rlu FROM benchling.public.luciferase_reporter_assay r JOIN benchling.public.plasmid p ON r.plasmid = p.id',
    },
]


def cmd_demo(a: argparse.Namespace) -> int:
    if a.dir is None:
        a.dir = {"pasilla": "pasilla-demo", "showcase": "showcase-demo"}.get(a.dataset, "bioharness-demo")
    if a.dataset == "pasilla":
        return cmd_demo_pasilla(a)
    if a.dataset == "showcase":
        return cmd_demo_showcase(a)
    project = Path(a.dir).expanduser().resolve()
    data = project / "data"
    data.mkdir(parents=True, exist_ok=True)
    _say(f"Creating the bio-harness demo project in {project}")
    for f in (_demo_root() / "data").iterdir():
        if f.name.endswith(".csv"):
            (data / f.name).write_text(f.read_text())
    mock = build_benchling_mock(project / "benchling_mock" / "warehouse.duckdb")
    _say(f"  + demo data in {data} and a mock Benchling warehouse at {mock.relative_to(project)}")
    sources = [
        {"name": "data", "path": "data", "options": {"prefix": False}},
        {"name": "benchling", "type": "benchling", "path": "benchling_mock/warehouse.duckdb"},
    ]
    extra = {"dictionary": DEMO_DICTIONARY, "examples": DEMO_EXAMPLES, "mask_columns": ["donor_name"]}
    cfg = write_harness_yaml(project, sources, "bioharness-demo", True, extra)
    _install_clients(project, cfg, a)
    _say("")
    _say("Try asking:")
    _say('  "Make a boxplot of IL6 expression by treatment at 24 hours"')
    _say('  "Volcano plot of the drug A results, label the top 10 genes"')
    _say('  "PCA of all samples coloured by treatment, shaped by batch"')
    _say('  "Compare reporter signal across plasmids with and without LPS" (Benchling mock)')
    _next_steps(project, a.client)
    return 0


def cmd_demo_pasilla(a: argparse.Namespace) -> int:
    from .examples import PASILLA_DICTIONARY, PASILLA_EXAMPLES, write_pasilla

    project = Path(a.dir).expanduser().resolve()
    _say(f"Creating the pasilla RNA-seq example project in {project}")
    write_pasilla(project / "data")
    _say("  + real counts, sample sheet and DESeq2 results in data/ (Brooks et al. 2011, see NOTICE in the package)")
    sources = [{"name": "data", "path": "data", "options": {"prefix": False}}]
    extra = {"dictionary": PASILLA_DICTIONARY, "examples": PASILLA_EXAMPLES}
    cfg = write_harness_yaml(project, sources, "pasilla-rnaseq", True, extra)
    _install_clients(project, cfg, a)
    _say("")
    _say("Try asking:")
    _say('  "Is pasilla knocked down in the treated samples? Show me a plot."')
    _say('  "Volcano plot of treated vs untreated, label the top 10 genes"')
    _say('  "PCA of all samples coloured by condition, shaped by library type"')
    _say('  "Heatmap of the 40 most variable genes with a bar for condition"')
    _next_steps(project, a.client)
    return 0


def cmd_demo_showcase(a: argparse.Namespace) -> int:
    from .showcase import SHOWCASE_DICTIONARY, SHOWCASE_EXAMPLES, SHOWCASE_QUESTIONS, write_showcase

    project = Path(a.dir).expanduser().resolve()
    _say(f"Creating the multi-domain showcase project in {project}")
    write_showcase(project)
    _say("  + synthetic clinical (SAS .xpt), GWAS, MAF, proteomics, single-cell (.h5ad), microbiome (MetaPhlAn),")
    _say("    flow (.fcs), ELISA plate (.xlsx), dose-response, qPCR and PK data in data/")
    sources = [{"name": "data", "path": "data", "options": {"prefix": False}}]
    extra = {"dictionary": SHOWCASE_DICTIONARY, "examples": SHOWCASE_EXAMPLES}
    cfg = write_harness_yaml(project, sources, "bioharness-showcase", True, extra)
    _install_clients(project, cfg, a)
    _say("")
    _say("Try asking:")
    for q in SHOWCASE_QUESTIONS:
        _say(f'  "{q}"')
    _next_steps(project, a.client)
    return 0


def cmd_serve(a: argparse.Namespace) -> int:
    from .servers.common import App

    app = App(a.config)
    if a.server == "data":
        from .servers.data_server import build
    elif a.server == "plot":
        from .servers.plot_server import build
    elif a.server == "stats":
        from .servers.stats_server import build
    else:
        from .servers.provenance_server import build
    server = build(app)
    if a.transport == "stdio":
        server.run("stdio")
    else:
        server.run("streamable-http", host=a.host, port=a.port)
    return 0


def _audited(name: str):
    """Record a CLI command that touches the project's data in the audit log."""
    import functools
    import time

    def deco(fn):
        @functools.wraps(fn)
        def wrapper(a: argparse.Namespace) -> int:
            from .audit import AuditLog

            try:
                cfg = load_config(getattr(a, "config", None))
                log = AuditLog(cfg.audit_dir, enabled=cfg.audit)
            except ConfigError:
                return fn(a)
            args = {k: v for k, v in vars(a).items() if k not in ("func", "cmd", "config") and v not in (None, False)}
            from . import audit as _audit

            t0 = time.perf_counter()
            with _audit.scope(*_audit.local_user()) as sc:
                try:
                    rc = fn(a)
                except BaseException as e:
                    log.record(server="cli", tool=name, args=args, outcome="error", error=f"{type(e).__name__}: {e}",
                               duration_ms=(time.perf_counter() - t0) * 1000, run_ids=sc.run_ids, client="bioharness CLI")
                    _audit.flush_events(log, sc, "eln", sc.user, sc.user_source, "bioharness CLI")
                    raise
            log.record(server="cli", tool=name, args=args, outcome="ok" if not rc else "error",
                       error=None if not rc else f"exit code {rc}", duration_ms=(time.perf_counter() - t0) * 1000,
                       run_ids=sc.run_ids + ([a.run_id] if getattr(a, "run_id", None) else []), client="bioharness CLI")
            _audit.flush_events(log, sc, "eln", sc.user, sc.user_source, "bioharness CLI")
            return rc

        return wrapper

    return deco


@_audited("check")
def cmd_check(a: argparse.Namespace) -> int:
    from .data.engine import DataEngine

    cfg = load_config(a.config)
    print(f"Config:  {cfg.path}")
    print(f"Project: {cfg.project}")
    eng = DataEngine(cfg)
    tables = eng.tables()
    print(f"Tables ({len(tables)}):")
    for t in tables:
        try:
            n = eng.con.execute(f"SELECT count(*) FROM {eng._from(t)}").fetchone()[0]
            print(f"  {t['name']:<55} {n:>10,} rows")
        except Exception as e:
            print(f"  {t['name']:<55} error: {e}")
    for k, v in eng.errors.items():
        print(f"  ! source {k}: {v}")
    from .plot.sandbox import _unshare_available
    from .plot.service import theme_store
    from .plot.styles import StyleError, resolve_style

    themes = theme_store(cfg)
    try:
        style, info = resolve_style([cfg.style], themes)
        print(f"Figure style: palette {info['palette']}" + (f", journal {info['journal']}" if info["journal"] else "")
              + (f", theme {info['themes'][0]['name']}" if info["themes"] else ""))
    except StyleError as e:
        print(f"  ! style: {e}")
        eng.errors["style"] = str(e)
    saved = themes.all()
    if saved:
        print(f"Saved themes ({len(saved)}): {', '.join(sorted(saved))}")
    print("Plot sandbox network isolation:", "network namespace" if _unshare_available() else "in-process socket guard")
    return 1 if eng.errors else 0


@_audited("runs")
def cmd_runs(a: argparse.Namespace) -> int:
    from .provenance.store import ProvenanceStore

    cfg = load_config(a.config)
    for r in ProvenanceStore(cfg.runs_dir).list_runs(limit=a.limit):
        print(f"{r['run_id']}  {r['status']:<6}  {r.get('template') or 'custom':<9}  {r.get('request') or r.get('title') or ''}")
    return 0


@_audited("rerun")
def cmd_rerun(a: argparse.Namespace) -> int:
    from .provenance.store import ProvenanceStore

    cfg = load_config(a.config)
    store = ProvenanceStore(cfg.runs_dir)
    out = store.verify_run(a.run_id)
    if a.requery:
        from .data.engine import DataEngine
        from .plot.service import requery

        out["requery"] = requery(cfg, DataEngine(cfg), store, a.run_id)
    print(json.dumps(out, indent=2))
    return 0 if out["rerun_ok"] else 1


@_audited("audit")
def cmd_audit(a: argparse.Namespace) -> int:
    from .audit import AuditLog, format_line

    cfg = load_config(a.config)
    log = AuditLog(cfg.audit_dir, enabled=cfg.audit)
    if not cfg.audit:
        _say("The audit log is turned off for this project (`audit: false` in harness.yaml).")
    if a.verify:
        out = log.verify()
        print(json.dumps(out, indent=2))
        return 0 if out["intact"] else 1
    try:
        rows = log.search(a.since, a.until, a.user, a.tool, a.outcome, a.contains, a.dataset,
                          limit=None if a.export else a.limit, newest_first=not a.export)
    except ValueError as e:
        _say(f"bioharness: {e}")
        return 2
    if a.export:
        path = log.export(Path(a.export), rows)
        _say(f"  + wrote {len(rows)} entries to {path}")
        return 0
    if a.json:
        print(json.dumps(rows, indent=1, default=str))
        return 0
    if not rows:
        _say(f"No matching entries in {log.path}")
    for e in reversed(rows):  # oldest at the top, like a log
        print(format_line(e))
    return 0


def set_model(project: Path, model: str, url: str | None = None, key_env: str | None = None,
              context: int | None = None) -> None:
    """Point the project's opencode.json at a cloud model or a self-hosted OpenAI-compatible server."""
    from .models import opencode_model_config

    from .models import LOCAL_PROVIDER

    new = opencode_model_config(model, url, key_env, context)
    path = project / "opencode.json"
    try:
        old = json.loads(path.read_text()) if path.exists() else {}
    except json.JSONDecodeError:
        _merge_json(path, new, force=False)  # prints the block to add by hand
        return
    if "small_model" not in new and str(old.get("small_model", "")).startswith(LOCAL_PROVIDER + "/"):
        old.pop("small_model")  # switching from a self-hosted model back to the cloud
    path.write_text(json.dumps(_deep_merge(old, new), indent=2) + "\n")
    _say(f"  + model: {model}" + (f" served at {url}" if url else ""))


def cmd_model(a: argparse.Namespace) -> int:
    from .models import describe, provider_table

    project = Path(a.dir).expanduser().resolve()
    if a.list:
        print(provider_table())
        return 0
    if a.model:
        try:
            set_model(project, a.model, a.llm_url, a.llm_key_env, a.llm_context)
        except ValueError as e:
            _say(f"bioharness: {e}")
            return 2
    oc = project / "opencode.json"
    current = None
    if oc.exists():
        try:
            current = json.loads(oc.read_text()).get("model")
        except json.JSONDecodeError:
            pass
    print(describe(current))
    return 0


def cmd_librechat_config(a: argparse.Namespace) -> int:
    import os

    from .integrations.librechat import MARKER, build, render

    models = [m.strip() for m in (a.model or os.environ.get("BIOHARNESS_MODELS")
                                  or os.environ.get("BIOHARNESS_MODEL") or "").split(",") if m.strip()]
    url = a.llm_url or os.environ.get("BIOHARNESS_LLM_URL") or None
    key_env = a.llm_key_env or os.environ.get("BIOHARNESS_LLM_KEY_ENV") or None
    text = render(build(models, url, key_env, a.mcp_url))
    if not a.out:
        print(text, end="")
        return 0
    out = Path(a.out)
    if out.exists() and not out.read_text().startswith(MARKER) and not a.force:
        _say(f"  = keeping {out} (it was edited by hand; --force to regenerate)")
        return 0
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text)
    _say(f"  + wrote {out} ({len(models)} model(s))")
    return 0


def cmd_mcp_config(a: argparse.Namespace) -> int:
    cfg = load_config(a.config)
    if a.client == "opencode":
        print(json.dumps(opencode_config(cfg.path), indent=2))
    else:
        print(json.dumps(mcp_servers_json(cfg.path), indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="bioharness", description=__doc__)
    p.add_argument("--version", action="version", version=f"bioharness {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    def client_arg(sp):
        sp.add_argument("--client", choices=["opencode", "claude-code", "all", "none"], default="opencode",
                        help="which MCP client config to write (default: opencode)")
        sp.add_argument("--benchling-tenant", help="also register Benchling's hosted MCP server for <tenant>.benchling.com")
        sp.add_argument("--add", action="append", choices=sorted(EXTRA_SERVERS), metavar="SERVER",
                        help="also register a public bio MCP server (repeatable): " + ", ".join(
                            f"{k} ({v['about'].split(': ', 1)[1]})" for k, v in EXTRA_SERVERS.items()))
        sp.add_argument("--force", action="store_true", help="overwrite existing files")
        model_args(sp, positional=False)

    def model_args(sp, positional: bool):
        if positional:
            sp.add_argument("model", nargs="?", help="provider/model for a cloud model (e.g. anthropic/claude-sonnet-5-5), "
                                                      "or the model name on your own server with --url (e.g. qwen3:14b)")
        else:
            sp.add_argument("--model", help="opencode model: provider/model, or a self-hosted model name with --llm-url")
        sp.add_argument("--url" if positional else "--llm-url", dest="llm_url", metavar="URL",
                        help="OpenAI-compatible base URL of a self-hosted model, e.g. http://localhost:11434/v1 (Ollama), "
                             "http://localhost:8000/v1 (vLLM)")
        sp.add_argument("--key-env" if positional else "--llm-key-env", dest="llm_key_env", metavar="VAR",
                        help="environment variable holding the self-hosted server's API key, if it needs one")
        sp.add_argument("--context" if positional else "--llm-context", dest="llm_context", type=int, metavar="TOKENS",
                        help="context window of the self-hosted model, so opencode compacts long chats in time")

    sp = sub.add_parser("init", help="set up bio-harness in a project folder")
    sp.add_argument("dir", nargs="?", default=".")
    sp.add_argument("--data", action="append", help="file, folder or database to connect (repeatable; default ./data)")
    sp.add_argument("--name", help="project name")
    sp.add_argument("--benchling-dsn-env", metavar="VAR",
                    help="connect the Benchling data warehouse using the DSN in environment variable VAR")
    from bioharness.data.eln import api_types

    sp.add_argument("--eln", action="append", choices=api_types(), metavar="TYPE",
                    help="add an electronic lab notebook / LIMS source, read-only over its API (repeatable): "
                         + ", ".join(api_types()))
    client_arg(sp)
    sp.set_defaults(func=cmd_init)

    sp = sub.add_parser("demo", help="create a demo project with example data and a mock Benchling warehouse")
    sp.add_argument("dir", nargs="?", default=None)
    sp.add_argument("--dataset", choices=["synthetic", "pasilla", "showcase"], default="synthetic",
                    help="synthetic: simulated inflammation study + Benchling mock (default); "
                         "pasilla: real fly RNA-seq knockdown (Brooks et al. 2011); "
                         "showcase: one synthetic dataset per domain (clinical, GWAS, proteomics, single-cell, "
                         "microbiome, flow, plate assays, PK) in native file formats")
    client_arg(sp)
    sp.set_defaults(func=cmd_demo)

    sp = sub.add_parser("tutorial", help="guided tutorials on real public data: list, set one up, or verify")
    sp.add_argument("action", nargs="?", default="list", help="list [domain] | verify [ids...] | <tutorial id>")
    sp.add_argument("ids", nargs="*", help=argparse.SUPPRESS)
    sp.add_argument("--dir", help="project folder (default: tutorial-<dataset>)")
    client_arg(sp)
    sp.set_defaults(func=lambda a: __import__("bioharness.tutorials.cli", fromlist=["run"]).run(a))

    sp = sub.add_parser("model", help="choose the language model: a cloud provider or a self-hosted server")
    sp.add_argument("--dir", default=".", help="project folder (default: current)")
    sp.add_argument("--list", action="store_true", help="list common cloud providers and the key each needs")
    model_args(sp, positional=True)
    sp.set_defaults(func=cmd_model)

    sp = sub.add_parser("serve", help="run one MCP server (used by MCP clients)")
    sp.add_argument("server", choices=SERVERS)
    sp.add_argument("--config", help=f"path to {CONFIG_NAME} (default: search upward from cwd)")
    sp.add_argument("--transport", choices=["stdio", "http"], default="stdio")
    sp.add_argument("--host", default="127.0.0.1")
    sp.add_argument("--port", type=int, default=8765)
    sp.set_defaults(func=cmd_serve)

    for name, fn, hlp in [("check", cmd_check, "validate config and list visible tables"),
                          ("runs", cmd_runs, "list recent figure runs")]:
        sp = sub.add_parser(name, help=hlp)
        sp.add_argument("--config")
        if name == "runs":
            sp.add_argument("--limit", type=int, default=20)
        sp.set_defaults(func=fn)

    sp = sub.add_parser("rerun", help="re-run a figure from its run folder and compare outputs")
    sp.add_argument("run_id")
    sp.add_argument("--requery", action="store_true", help="also re-run its SQL to detect data changes")
    sp.add_argument("--config")
    sp.set_defaults(func=cmd_rerun)

    sp = sub.add_parser("audit", help="show, export or verify the log of every operation (who, what, when, which data)")
    sp.add_argument("--since", help="date/time, today, yesterday, or a span like 7d / 12h")
    sp.add_argument("--until", help="date/time or today/yesterday")
    sp.add_argument("--user", help="part of a user name or email")
    sp.add_argument("--tool", help="part of a server or tool name, e.g. run_query, plot, cli")
    sp.add_argument("--outcome", choices=["ok", "refused", "error"])
    sp.add_argument("--dataset", help="part of a table name the operation read")
    sp.add_argument("--contains", help="any text in the entry (SQL, request, run id)")
    sp.add_argument("--limit", type=int, default=50, help="entries to show (default 50; export writes all matches)")
    sp.add_argument("--export", metavar="FILE", help="write matches to FILE: .csv (Excel), .jsonl or .json")
    sp.add_argument("--json", action="store_true", help="print entries as JSON")
    sp.add_argument("--verify", action="store_true", help="check the hash chain for edited, removed or reordered entries")
    sp.add_argument("--config")
    sp.set_defaults(func=cmd_audit)

    sp = sub.add_parser("librechat-config", help="write librechat.yaml for bio-harness-serve (multi-user LibreChat)")
    sp.add_argument("--model", help="comma-separated models offered to everyone: provider/model for cloud, or names "
                                    "served at --llm-url (default: $BIOHARNESS_MODELS, then $BIOHARNESS_MODEL)")
    sp.add_argument("--llm-url", help="OpenAI-compatible URL of a self-hosted model server (default: $BIOHARNESS_LLM_URL)")
    sp.add_argument("--llm-key-env", help="variable holding the self-hosted server's key (default: $BIOHARNESS_LLM_KEY_ENV)")
    sp.add_argument("--mcp-url", default="http://bioharness-{name}:8000/mcp",
                    help="URL pattern of the bio-harness MCP servers; {name} is data, plot, stats or provenance")
    sp.add_argument("--out", help="file to write (default: print). A hand-edited file is kept unless --force")
    sp.add_argument("--force", action="store_true")
    sp.set_defaults(func=cmd_librechat_config)

    sp = sub.add_parser("mcp-config", help="print MCP server config for a client")
    sp.add_argument("client", choices=["opencode", "claude-desktop", "claude-code", "cursor"])
    sp.add_argument("--config")
    sp.set_defaults(func=cmd_mcp_config)

    a = p.parse_args(argv)
    try:
        return a.func(a) or 0
    except (ConfigError, ValueError) as e:
        _say(f"bioharness: {e}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
