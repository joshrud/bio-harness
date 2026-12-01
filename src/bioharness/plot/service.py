"""Make a figure: run the SQL, freeze the data, run the script, record provenance."""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from ..config import HarnessConfig
from ..data.engine import DataEngine, QueryRejected, hash_dataframe
from ..provenance.store import ProvenanceStore, sha256_file
from .palettes import check_colors, simulate
from .sandbox import CodeRejected, build_custom_script, build_template_script, run_script
from .styles import ThemeStore, resolve_style

FORMATS = ("png", "svg", "pdf", "tiff", "eps", "jpg")
CSV_COPY_MAX_ROWS = 200_000


def theme_store(config: HarnessConfig) -> ThemeStore:
    return ThemeStore(config.themes_dir, inline=config.themes)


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
    style: dict[str, Any] | None = None,
    tweak_code: str | None = None,
    cvd_preview: bool = False,
    df: pd.DataFrame | None = None,
    parent_run: str | None = None,
) -> dict[str, Any]:
    if bool(template) == bool(code):
        raise CodeRejected("Give either `template` (+ `params`) or `code`, not both.")
    if tweak_code and not template:
        raise CodeRejected("`tweak_code` goes with a template; with custom code, put everything in `code`.")
    alias = {"tif": "tiff", "jpeg": "jpg", "ps": "eps"}
    formats = [alias.get(f.lower().lstrip("."), f.lower().lstrip(".")) for f in (formats or ["png", "svg"])]
    bad = [f for f in formats if f not in FORMATS]
    if bad:
        raise ValueError(f"Unknown formats {bad}. Choose from {list(FORMATS)}.")
    formats = list(dict.fromkeys(formats)) or ["png"]
    if "png" not in formats:
        formats.insert(0, "png")
    params = dict(params or {})
    resolved, style_info = resolve_style([config.style or {}, style or {}], theme_store(config))

    if df is None:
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
        script = build_template_script(run_id, template, params, resolved, formats, tweak_code=tweak_code)
    else:
        script = build_custom_script(run_id, code or "", resolved, formats)
    (run_dir / "script.py").write_text(script)

    res = run_script(
        run_dir,
        timeout_s=config.limits.plot_timeout_s,
        memory_mb=config.limits.plot_memory_mb,
        cache_dir=config.runs_dir / ".mplcache",
    )
    color_check = None
    used = (res.summary.get("style") or {}).get("colors_used") or {}
    if res.ok and len(set(used.values())) >= 2:
        color_check = check_colors(list(used.values()), list(used))
    preview = None
    if res.ok and cvd_preview and (run_dir / "figure.png").exists():
        preview = make_cvd_preview(run_dir / "figure.png", run_dir / "cvd_preview.png")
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
        "tweak_code": tweak_code or None,
        "style": {
            "requested": style or {},
            "config": config.style or {},
            "journal": style_info["journal"],
            "themes": style_info["themes"],
            "palette": style_info["palette"],
            "resolved": resolved,
            "font_used": (res.summary.get("style") or {}).get("font_used"),
        },
        "color_check": color_check,
        "restyled_from": parent_run,
        "formats": formats,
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
        "style": {k: v for k, v in {"journal": style_info["journal"], "themes": [t["name"] for t in style_info["themes"]],
                                    "palette": style_info["palette"]}.items() if v},
    }
    if color_check:
        out["color_check"] = {"colorblind_ok": color_check["cvd_ok"], "warnings": color_check["warnings"][:8]}
    if preview:
        out["cvd_preview"] = str(preview)
    if res.ok:
        out["figures"] = {f: str(run_dir / f"figure.{f}") for f in formats if (run_dir / f"figure.{f}").exists()}
    else:
        out["error"] = _clean_error(res.stderr)
    if res.stdout.strip():
        out["stdout"] = res.stdout[-1500:]
    return out


def restyle(
    config: HarnessConfig,
    engine: DataEngine,
    store: ProvenanceStore,
    run_id: str,
    style: dict[str, Any] | None = None,
    params: dict[str, Any] | None = None,
    tweak_code: str | None = None,
    formats: list[str] | None = None,
    request: str | None = None,
    cvd_preview: bool = False,
    replace_style: bool = False,
) -> dict[str, Any]:
    """Redraw an earlier figure from its frozen data with a new style (and optionally new params)."""
    meta = store.get_run(run_id)
    if not meta.get("template"):
        raise ValueError(
            f"Run {run_id} used custom code, which can't be restyled automatically; call make_custom_plot "
            "again with the same code and a `style`."
        )
    d = store.run_path(run_id)
    df = pd.read_parquet(d / "data.parquet")
    old_style = (meta.get("style") or {}).get("requested") or {}
    new_style = dict(style or {}) if replace_style else {**old_style, **(style or {})}
    new_params = {**(meta.get("params") or {}), **(params or {})}
    return make_figure(
        config, engine, store, meta["sql"], template=meta["template"], params=new_params,
        request=request or meta.get("request"), formats=formats or meta.get("formats"), style=new_style,
        tweak_code=tweak_code if tweak_code is not None else meta.get("tweak_code"), cvd_preview=cvd_preview,
        df=df, parent_run=run_id,
    )


def make_cvd_preview(png: Path, dest: Path) -> Path:
    """Side-by-side panels showing the figure as seen with common colour-vision deficiencies."""
    import matplotlib

    matplotlib.use("Agg")
    from matplotlib.figure import Figure
    from matplotlib.image import imread

    img = imread(png)
    if img.dtype != np.float32 and img.dtype != np.float64:
        img = img / 255.0
    views = [("normal", "As drawn"), ("deuteranopia", "Deuteranopia (green-blind, ~5% of men)"),
             ("protanopia", "Protanopia (red-blind, ~1% of men)"), ("tritanopia", "Tritanopia (blue-blind, rare)"),
             ("greyscale", "Greyscale print")]
    h, w = img.shape[:2]
    scale = 4.0 / max(w, h)
    fig = Figure(figsize=(3 * w * scale, 2 * h * scale + 0.6), dpi=110)
    for i, (v, title) in enumerate(views):
        ax = fig.add_subplot(2, 3, i + 1)
        ax.imshow(np.clip(simulate(img, v), 0, 1))
        ax.set_title(title, fontsize=8)
        ax.axis("off")
    fig.suptitle("Colour-vision check (Machado et al. 2009 simulation)", fontsize=9)
    fig.tight_layout()
    fig.savefig(dest, metadata={"Software": None})
    return dest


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
    extra = ""
    if result.get("style"):
        extra += f"\nStyle: {json.dumps(result['style'])}"
    cc = result.get("color_check")
    if cc:
        extra += ("\nColour-blind check: OK, the groups' colours stay distinct with deuteranopia, protanopia and tritanopia."
                  if cc["colorblind_ok"] else
                  "\nColour-blind check: PROBLEMS\n" + "\n".join(f"- {w}" for w in cc["warnings"])
                  + "\nTell the user, and suggest a colour-blind-safe palette (e.g. okabe_ito, tol_bright) unless they chose these colours.")
    if result.get("cvd_preview"):
        extra += f"\nColour-vision preview: {result['cvd_preview']}"
    return (
        f"Figure saved (run {result['run_id']}, {result['rows']} rows plotted from the query).\n"
        f"{figs}\nRun folder with script, data and provenance: {result['run_dir']}{extra}\n\n"
        f"Plot summary (check n per group, dropped rows and test results before reporting):\n{s}"
    )


def figure_bytes(result: dict[str, Any]) -> bytes | None:
    p = (result.get("figures") or {}).get("png")
    return Path(p).read_bytes() if p else None


def preview_bytes(result: dict[str, Any]) -> bytes | None:
    p = result.get("cvd_preview")
    return Path(p).read_bytes() if p else None
