"""Make a figure: run the SQL, freeze the data, run the script, record provenance."""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
from pathlib import Path
from typing import Any

from ..config import HarnessConfig
from ..data.engine import DataEngine, QueryRejected, hash_dataframe
from ..provenance.store import ProvenanceStore, sha256_file
from .sandbox import CodeRejected, build_custom_script, build_template_script, run_script

FORMATS = ("png", "svg", "pdf")
CSV_COPY_MAX_ROWS = 200_000


def make_figure(
    config: HarnessConfig,
    engine: DataEngine,
    store: ProvenanceStore,
    sql: str,
    template: str | None = None,
    params: dict[str, Any] | None = None,
    code: str | None = None,
    request: str | None = None,
    formats: list[str] | None = None,
    model: str | None = None,
) -> dict[str, Any]:
    if bool(template) == bool(code):
        raise CodeRejected("Give either `template` (+ `params`) or `code`, not both.")
    formats = [f for f in (formats or ["png", "svg"]) if f in FORMATS] or ["png"]
    if "png" not in formats:
        formats.insert(0, "png")
    params = dict(params or {})
    style = {**(config.style or {})}

    df = engine.fetch_df(sql)
    if df.empty:
        raise QueryRejected("The query returned no rows, so there is nothing to plot. Check filters and values.")

    run_id, run_dir = store.new_run()
    started = _dt.datetime.now().astimezone()
    (run_dir / "query.sql").write_text(sql.strip() + "\n")
    df.to_parquet(run_dir / "data.parquet", index=False)
    if len(df) <= CSV_COPY_MAX_ROWS:
        df.to_csv(run_dir / "data.csv", index=False)
    if template:
        script = build_template_script(run_id, template, params, style, formats)
    else:
        script = build_custom_script(run_id, code or "", style, formats)
    (run_dir / "script.py").write_text(script)

    res = run_script(
        run_dir,
        timeout_s=config.limits.plot_timeout_s,
        memory_mb=config.limits.plot_memory_mb,
        cache_dir=config.runs_dir / ".mplcache",
    )
    meta = {
        "run_id": run_id,
        "created": started.isoformat(timespec="seconds"),
        "status": "ok" if res.ok else "failed",
        "request": request,
        "model": model,
        "project": config.project,
        "config_file": str(config.path) if config.path else None,
        "config_sha256": sha256_file(config.path) if config.path else None,
        "sql": sql.strip(),
        "template": template,
        "params": params,
        "code_sha256": hashlib.sha256(code.encode()).hexdigest() if code else None,
        "rows": int(len(df)),
        "columns": [str(c) for c in df.columns],
        "data_sha256": hash_dataframe(df),
        "data_file_sha256": sha256_file(run_dir / "data.parquet"),
        "sources": engine.source_fingerprints(),
        "summary": res.summary,
        "sandbox": res.isolation,
        "duration_s": round((_dt.datetime.now().astimezone() - started).total_seconds(), 2),
    }
    if not res.ok:
        meta["error"] = res.stderr[-2000:]
    store.finalize(run_dir, meta)

    out: dict[str, Any] = {
        "ok": res.ok,
        "run_id": run_id,
        "run_dir": str(run_dir),
        "rows": len(df),
        "summary": res.summary,
    }
    if res.ok:
        out["figures"] = {f: str(run_dir / f"figure.{f}") for f in formats if (run_dir / f"figure.{f}").exists()}
    else:
        out["error"] = _clean_error(res.stderr)
    if res.stdout.strip():
        out["stdout"] = res.stdout[-1500:]
    return out


def _clean_error(stderr: str) -> str:
    lines = [ln for ln in stderr.strip().splitlines() if ln.strip()]
    return "\n".join(lines[-12:])


def requery(config: HarnessConfig, engine: DataEngine, store: ProvenanceStore, run_id: str) -> dict[str, Any]:
    """Re-run a figure's SQL against the live data and say whether it changed."""
    meta = store.get_run(run_id)
    df = engine.fetch_df(meta["sql"])
    now = hash_dataframe(df)
    return {
        "run_id": run_id,
        "data_unchanged": now == meta.get("data_sha256"),
        "rows_then": meta.get("rows"),
        "rows_now": len(df),
    }


def summary_text(result: dict[str, Any]) -> str:
    if not result["ok"]:
        return (
            f"Figure failed (run {result['run_id']}). Fix the request and try again.\n\nError:\n{result.get('error')}"
        )
    s = json.dumps(result.get("summary") or {}, indent=1, default=str)
    figs = "\n".join(f"- {k}: {v}" for k, v in (result.get("figures") or {}).items())
    return (
        f"Figure saved (run {result['run_id']}, {result['rows']} rows plotted from the query).\n"
        f"{figs}\nRun folder with script, data and provenance: {result['run_dir']}\n\n"
        f"Plot summary (check n per group, dropped rows and test results before reporting):\n{s}"
    )


def figure_bytes(result: dict[str, Any]) -> bytes | None:
    p = (result.get("figures") or {}).get("png")
    return Path(p).read_bytes() if p else None
