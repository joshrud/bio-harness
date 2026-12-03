"""Tutorials on real public datasets: ``bioharness tutorial [list | <name> | verify]``.

Each tutorial is a short series of plain-English requests a scientist types into the assistant, with the
answer and figure they should get back. The datasets are public and openly licensed; nothing large ships in
the package. They are downloaded on first use from the original host (or an official mirror), checked
against a SHA-256 hash, kept in a cache (``~/.cache/bioharness``, or ``$BIOHARNESS_CACHE``) and converted into
plain files (Parquet, CSV, .h5ad ...) in the tutorial project's ``data/`` folder.

Every step also records the tool call a careful assistant makes (an analysis or a figure template with its
parameters) and a check on the answer. ``bioharness tutorial verify`` replays those calls against the real
data, so the tutorials double as end-to-end tests of the harness.
"""

from __future__ import annotations

import gzip
import hashlib
import io
import os
import shutil
import sys
import time
import urllib.request
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

USER_AGENT = "bioharness-tutorials (+https://github.com/joshrud/bio-harness)"


@dataclass
class Remote:
    """One file to download. ``stream`` files are read once while preparing and never stored."""

    name: str
    url: str
    sha256: str
    size_mb: float
    stream: bool = False


@dataclass
class Dataset:
    key: str
    title: str
    description: str
    citation: str
    license: str
    homepage: str
    remotes: list[Remote]
    prepare: Callable[[dict[str, Path | Remote], Path], None]
    dictionary: dict[str, Any] = field(default_factory=dict)
    examples: list[dict[str, str]] = field(default_factory=list)
    source_options: dict[str, Any] = field(default_factory=dict)

    @property
    def download_mb(self) -> float:
        return round(sum(r.size_mb for r in self.remotes), 1)


@dataclass
class Step:
    prompt: str
    expect: str
    # the reference tool call(s): {"analysis"|"plot"|"query": ..., "sql": ..., "params": ..., "save_as": ...}
    check: dict[str, Any] | list[dict[str, Any]] | None = None
    verify: Callable[[dict[str, Any]], Any] | None = None
    figure: bool = False  # show this step's figure in the docs


@dataclass
class Tutorial:
    id: str
    domain: str
    title: str
    dataset: str
    summary: str
    steps: list[Step]
    learn: list[str] = field(default_factory=list)


# ------------------------------------------------------------------ registry
DATASETS: dict[str, Dataset] = {}
TUTORIALS: dict[str, Tutorial] = {}
DOMAINS: dict[str, str] = {}  # domain key -> display title, in display order


def dataset(ds: Dataset) -> Dataset:
    if ds.key in DATASETS:
        raise ValueError(f"duplicate dataset {ds.key}")
    DATASETS[ds.key] = ds
    return ds


def domain(key: str, title: str) -> None:
    DOMAINS.setdefault(key, title)


def tutorial(t: Tutorial) -> Tutorial:
    if t.id in TUTORIALS:
        raise ValueError(f"duplicate tutorial {t.id}")
    if t.dataset not in DATASETS:
        raise ValueError(f"tutorial {t.id}: unknown dataset {t.dataset}")
    if t.domain not in DOMAINS:
        raise ValueError(f"tutorial {t.id}: unknown domain {t.domain}")
    TUTORIALS[t.id] = t
    return t


def load_catalog() -> None:
    from . import catalog  # noqa: F401  (registers everything on import)


# ------------------------------------------------------------------ downloads
def cache_dir() -> Path:
    root = os.environ.get("BIOHARNESS_CACHE") or Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "bioharness"
    d = Path(root) / "downloads"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _say(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def _open_url(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    return urllib.request.urlopen(req, timeout=120)  # noqa: S310 - fixed https URLs from the catalog


class _HashingReader(io.RawIOBase):
    def __init__(self, raw, remote: Remote):
        self.raw, self.remote, self.h, self.n = raw, remote, hashlib.sha256(), 0
        self.t0, self.last = time.time(), 0.0

    def readable(self) -> bool:
        return True

    def readinto(self, b) -> int:
        chunk = self.raw.read(len(b))
        if not chunk:
            return 0
        self.h.update(chunk)
        self.n += len(chunk)
        b[: len(chunk)] = chunk
        if time.time() - self.last > 5:
            self.last = time.time()
            _say(f"    {self.remote.name}: {self.n / 1e6:,.0f} of ~{self.remote.size_mb:,.0f} MB")
        return len(chunk)

    def check(self) -> None:
        if self.h.hexdigest() != self.remote.sha256:
            raise IOError(f"{self.remote.name}: checksum mismatch (got {self.h.hexdigest()}, expected "
                          f"{self.remote.sha256}). The upstream file changed or the download was cut short.")


@contextmanager
def open_stream(remote: Remote, gunzip: bool = False) -> Iterator[io.BufferedReader]:
    """Stream a remote file without storing it; the hash is checked once the caller has read it all."""
    _say(f"  streaming {remote.name} ({remote.size_mb:,.0f} MB) from {remote.url}")
    with _open_url(remote.url) as raw:
        hr = _HashingReader(raw, remote)
        buf = io.BufferedReader(hr, buffer_size=1 << 20)
        yield gzip.GzipFile(fileobj=buf) if gunzip else buf
        while buf.read(1 << 20):  # drain whatever the caller didn't read so the hash covers the whole file
            pass
        hr.check()


def fetch(remote: Remote) -> Path:
    """Download a remote file into the cache (once) and return its path."""
    dest = cache_dir() / remote.sha256[:12] / remote.name
    if dest.exists():
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    _say(f"  downloading {remote.name} ({remote.size_mb:,.1f} MB) from {remote.url}")
    for attempt in range(3):
        try:
            with _open_url(remote.url) as raw, tmp.open("wb") as out:
                hr = _HashingReader(raw, remote)
                shutil.copyfileobj(io.BufferedReader(hr, 1 << 20), out, 1 << 20)
            hr.check()
            break
        except Exception as e:
            tmp.unlink(missing_ok=True)
            if attempt == 2 or isinstance(e, IOError) and "checksum" in str(e):
                raise
            _say(f"    retrying after: {e}")
            time.sleep(2 * (attempt + 1))
    tmp.rename(dest)
    return dest


def materialise(ds: Dataset, data_dir: Path) -> None:
    """Download (or reuse) a dataset's files and write the prepared tables into ``data_dir``."""
    data_dir.mkdir(parents=True, exist_ok=True)
    stamp = data_dir / ".bioharness-tutorial"
    want = ",".join(r.sha256[:12] for r in ds.remotes)
    if stamp.exists() and stamp.read_text().strip() == f"{ds.key}:{want}":
        return
    files: dict[str, Path | Remote] = {r.name: (r if r.stream else fetch(r)) for r in ds.remotes}
    ds.prepare(files, data_dir)
    stamp.write_text(f"{ds.key}:{want}\n")


# ------------------------------------------------------------------ projects
def tutorials_for(dataset_key: str) -> list[Tutorial]:
    return [t for t in TUTORIALS.values() if t.dataset == dataset_key]


def tutorial_markdown(ds: Dataset, first: str | None = None) -> str:
    ts = tutorials_for(ds.key)
    if first:
        ts.sort(key=lambda t: t.id != first)
    lines = [f"# {ds.title}", "", ds.description, "",
             f"Source: {ds.citation}  ", f"Licence: {ds.license}  ", f"More: {ds.homepage}", ""]
    for t in ts:
        lines += [f"## {t.title}  (`bioharness tutorial {t.id}`)", "", t.summary, ""]
        for i, s in enumerate(t.steps, 1):
            lines += [f"{i}. *{s.prompt}*", f"   - Expect: {s.expect}"]
        lines.append("")
    return "\n".join(lines)


def build_project(t: Tutorial, project: Path, force: bool = False) -> Path:
    """Create a ready-to-use project folder for a tutorial: data, harness.yaml and TUTORIAL.md."""
    from ..cli import write_harness_yaml

    ds = DATASETS[t.dataset]
    project.mkdir(parents=True, exist_ok=True)
    _say(f"Preparing '{ds.title}' in {project}")
    materialise(ds, project / "data")
    opts = {"prefix": False, **ds.source_options}
    sources = [{"name": "data", "path": "data", "options": opts}]
    extra: dict[str, Any] = {}
    if ds.dictionary:
        extra["dictionary"] = ds.dictionary
    if ds.examples:
        extra["examples"] = ds.examples
    cfg = write_harness_yaml(project, sources, f"tutorial-{ds.key}", True, extra)
    (project / "TUTORIAL.md").write_text(tutorial_markdown(ds, t.id))
    return cfg


# ------------------------------------------------------------------ verification
@dataclass
class StepResult:
    tutorial: str
    step: int
    ok: bool
    detail: str = ""
    run_dir: str | None = None
    figure: str | None = None
    summary: dict[str, Any] | None = None


class Env:
    """Config + engine + provenance store for one tutorial project, shared across its steps."""

    def __init__(self, cfg_path: Path):
        from ..config import load_config
        from ..data.engine import DataEngine
        from ..provenance.store import ProvenanceStore

        self.cfg = load_config(cfg_path)
        self.engine = DataEngine(self.cfg)
        self.store = ProvenanceStore(self.cfg.runs_dir)

    def run(self, check: dict[str, Any], request: str) -> dict[str, Any]:
        from ..plot.service import make_figure
        from ..stats.service import run_analysis

        if "analysis" in check:
            return run_analysis(self.cfg, self.engine, self.store, check["sql"], check["analysis"],
                                dict(check.get("params") or {}), request=request, save_as=check.get("save_as"),
                                extra_sql=check.get("extra_sql"))
        if "plot" in check:
            return make_figure(self.cfg, self.engine, self.store, check["sql"], template=check["plot"],
                               params=dict(check.get("params") or {}), request=request, formats=["png"])
        if "query" in check:
            df = self.engine.fetch_df(check["query"])
            return {"ok": True, "summary": {"rows": df.to_dict("records")[:200], "n": len(df)}, "df": df}
        raise ValueError(f"bad check {check}")


def verify(ids: list[str] | None, workdir: Path, stop_on_fail: bool = False) -> list[StepResult]:
    """Replay every step's reference tool call on the real data and apply its check."""
    load_catalog()
    chosen = [TUTORIALS[i] for i in ids] if ids else list(TUTORIALS.values())
    out: list[StepResult] = []
    envs: dict[str, Env] = {}
    for t in chosen:
        if t.dataset not in envs:
            envs[t.dataset] = Env(build_project(t, workdir / t.dataset))
        env = envs[t.dataset]
        for i, s in enumerate(t.steps, 1):
            if not s.check:
                continue
            t0 = time.time()
            try:
                for check in (s.check if isinstance(s.check, list) else [s.check]):
                    res = env.run(check, f"tutorial {t.id} step {i}: {s.prompt}")
                    if not res.get("ok", False):
                        raise AssertionError(res.get("error") or "tool call failed")
                if s.verify:
                    s.verify(res.get("summary") if "df" not in res else res["df"])
                fig = (res.get("figures") or {}).get("png")
                out.append(StepResult(t.id, i, True, f"{time.time() - t0:.1f}s", res.get("run_dir"), fig,
                                      res.get("summary")))
                _say(f"  ok   {t.id} step {i} ({time.time() - t0:.1f}s)")
            except Exception as e:  # report and carry on
                out.append(StepResult(t.id, i, False, f"{type(e).__name__}: {e}"[:2000]))
                _say(f"  FAIL {t.id} step {i}: {type(e).__name__}: {str(e)[:500]}")
                if stop_on_fail:
                    return out
    return out
