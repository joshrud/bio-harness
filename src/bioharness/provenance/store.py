"""One folder per figure, holding everything needed to rerun it without the LLM.

    bioharness_runs/20261201-221530-a1b2c3/
        README.md          how to rerun, what the request was
        meta.json          request, SQL, params, hashes, versions, sources, timestamps
        query.sql          the exact SQL that produced the data
        data.parquet       the query result the figure was drawn from
        data.csv           same, for Excel (when small)
        script.py          self-contained plotting script
        figure.png/.svg    outputs
        requirements.txt   pinned package versions used
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import importlib.metadata as md
import json
import platform
import secrets
import shutil
import zipfile
from pathlib import Path
from typing import Any

from .. import __version__

PINNED = ["pandas", "pyarrow", "numpy", "scipy", "matplotlib", "seaborn"]
OUTPUT_PATTERNS = ("figure.*", "result*.csv")
RUN_ID_CHARS = set("0123456789abcdef-")


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def package_versions(names: list[str] = PINNED) -> dict[str, str]:
    out = {}
    for n in names:
        try:
            out[n] = md.version(n)
        except md.PackageNotFoundError:
            pass
    return out


class ProvenanceStore:
    def __init__(self, runs_dir: Path):
        self.runs_dir = Path(runs_dir)

    # ----------------------------------------------------------------- writing
    def new_run(self) -> tuple[str, Path]:
        self.runs_dir.mkdir(parents=True, exist_ok=True)
        rid = _dt.datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + secrets.token_hex(3)
        d = self.runs_dir / rid
        d.mkdir()
        from ..audit import note_run

        note_run(rid)  # links the audit-log entry for this tool call to the run folder
        return rid, d

    def finalize(self, run_dir: Path, meta: dict[str, Any], extra_packages: list[str] | None = None) -> dict[str, Any]:
        outputs = {}
        for pat in OUTPUT_PATTERNS:
            for f in sorted(run_dir.glob(pat)):
                outputs[f.name] = sha256_file(f)
        from ..audit import current_user

        pkgs = PINNED + [p for p in (extra_packages or []) if p not in PINNED]
        meta = {
            "user": current_user()[0],
            **meta,
            "bioharness_version": __version__,
            "python": platform.python_version(),
            "platform": platform.platform(),
            "packages": package_versions(pkgs),
            "outputs": outputs,
            "script_sha256": sha256_file(run_dir / "script.py") if (run_dir / "script.py").exists() else None,
        }
        (run_dir / "meta.json").write_text(json.dumps(meta, indent=2, default=str))
        (run_dir / "requirements.txt").write_text(
            "\n".join(f"{k}=={v}" for k, v in meta["packages"].items()) + "\n"
        )
        (run_dir / "README.md").write_text(_readme(meta))
        return meta

    # ----------------------------------------------------------------- reading
    def _dir(self, run_id: str) -> Path:
        if not run_id or not set(run_id) <= RUN_ID_CHARS:
            raise ValueError(f"Invalid run id: {run_id!r}")
        d = self.runs_dir / run_id
        if not (d / "meta.json").exists():
            raise ValueError(f"No run '{run_id}' in {self.runs_dir}")
        return d

    def list_runs(self, limit: int = 20, contains: str | None = None) -> list[dict[str, Any]]:
        if not self.runs_dir.exists():
            return []
        out = []
        for d in sorted(self.runs_dir.iterdir(), reverse=True):
            m = d / "meta.json"
            if not m.exists():
                continue
            meta = json.loads(m.read_text())
            if contains and contains.lower() not in json.dumps(meta).lower():
                continue
            out.append(
                {
                    "run_id": meta.get("run_id", d.name),
                    "created": meta.get("created"),
                    "user": meta.get("user"),
                    "status": meta.get("status"),
                    "request": meta.get("request"),
                    "template": meta.get("template"),
                    "kind": meta.get("kind", "figure"),
                    "method": meta.get("method"),
                    "result_views": meta.get("result_views"),
                    "title": (meta.get("params") or {}).get("title"),
                    "figure": str(d / "figure.png") if (d / "figure.png").exists() else None,
                }
            )
            if len(out) >= limit:
                break
        return out

    def get_run(self, run_id: str) -> dict[str, Any]:
        d = self._dir(run_id)
        meta = json.loads((d / "meta.json").read_text())
        meta["path"] = str(d)
        meta["files"] = sorted(p.name for p in d.iterdir() if p.is_file())
        return meta

    def run_path(self, run_id: str) -> Path:
        return self._dir(run_id)

    def export_run(self, run_id: str, dest: Path | None = None) -> Path:
        d = self._dir(run_id)
        dest = Path(dest) if dest else self.runs_dir / "exports"
        dest.mkdir(parents=True, exist_ok=True)
        zpath = dest / f"bioharness-run-{run_id}.zip"
        with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
            for f in sorted(d.iterdir()):
                if f.is_file():
                    z.write(f, f"{run_id}/{f.name}")
        return zpath

    def verify_run(self, run_id: str, timeout_s: float = 120) -> dict[str, Any]:
        """Rerun script.py on the stored data in a scratch copy and compare outputs."""
        from ..plot.sandbox import run_script

        d = self._dir(run_id)
        meta = json.loads((d / "meta.json").read_text())
        scratch = self.runs_dir / ".verify" / run_id
        if scratch.exists():
            shutil.rmtree(scratch)
        scratch.mkdir(parents=True)
        for f in [d / "script.py", *sorted(d.glob("data*.parquet"))]:
            shutil.copy2(f, scratch / f.name)
        res = run_script(scratch, timeout_s=timeout_s, cache_dir=self.runs_dir / ".mplcache")
        data_ok = sha256_file(d / "data.parquet") == meta.get("data_file_sha256")
        compare = {}
        for name, digest in (meta.get("outputs") or {}).items():
            f = scratch / name
            compare[name] = "identical" if f.exists() and sha256_file(f) == digest else (
                "regenerated (bytes differ, e.g. embedded timestamps)" if f.exists() else "missing"
            )
        out = {
            "run_id": run_id,
            "rerun_ok": res.ok,
            "stored_data_unchanged": data_ok,
            "outputs": compare,
            "rerun_dir": str(scratch),
        }
        if not res.ok:
            out["error"] = res.stderr[-1500:]
        return out


def _readme(meta: dict[str, Any]) -> str:
    req = meta.get("request") or "(not recorded)"
    sql = meta.get("sql") or ""
    kind = "analysis" if meta.get("kind") == "analysis" else "figure"
    what = (f"Analysis: {meta.get('method')} (results queryable as {', '.join(meta.get('result_views') or [])})"
            if kind == "analysis" else f"Template: {meta.get('template') or 'custom code'}")
    outputs = "result*.csv / result*.parquet" if kind == "analysis" else "figure.*"
    return f"""# bio-harness {kind} run {meta.get('run_id')}

Created: {meta.get('created')}
Request: {req}
{what}
Rows used from: data.parquet ({meta.get('rows')} rows, sha256 {str(meta.get('data_sha256'))[:16]}...)

## Rerun without the LLM

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python script.py        # writes {outputs} next to this file
```

## Query that produced the data

```sql
{sql}
```

To check whether the underlying data has changed since this figure was made,
run `bioharness rerun {meta.get('run_id')} --requery` from the project folder.
"""
