"""Append-only audit log of every operation, with dates, users and outcomes.

Provenance (``bioharness_runs/``) keeps everything needed to *rerun* a figure or analysis. The audit
log answers a different question: *who did what, when, on which data, and did it work?* It records
every MCP tool call on every server (queries, table browsing, lookups, figures, analyses, exports,
failed and refused attempts) and the CLI commands that touch data, one JSON object per line::

    bioharness_audit/audit.jsonl
    {"seq": 41, "ts": "2026-12-02T23:10:04.512Z", "user": "dana@lab.org", "user_source": "header",
     "server": "bioharness-data", "tool": "run_query", "args": {"sql": "SELECT ..."},
     "datasets": ["samples", "expression"], "run_ids": [], "outcome": "ok", "duration_ms": 18,
     "result_chars": 412, "prev": "9f2c...", "hash": "a71b..."}

Tamper evidence: every entry carries the hash of the previous one, so editing, deleting or
reordering a line breaks the chain from that point on (``bioharness audit --verify``). If
``BIOHARNESS_AUDIT_KEY`` is set the chain is an HMAC with that key, so someone who can write the
file but doesn't hold the key can't rebuild a valid chain after changing it. Truncating the newest
lines is not detectable from the file alone; ship the log to write-once storage if you need that.

Several server processes write to the same file; appends are serialised with an exclusive file
lock. Results themselves (rows, figures) are never written here, only their size.
"""

from __future__ import annotations

import contextlib
import contextvars
import csv
import datetime as _dt
import getpass
import hashlib
import hmac
import io
import json
import os
import re
import socket
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator

try:  # POSIX; on Windows bio-harness runs under WSL
    import fcntl
except ImportError:  # pragma: no cover
    fcntl = None  # type: ignore[assignment]

FILE_NAME = "audit.jsonl"
GENESIS = "0" * 64
KEY_ENV = "BIOHARNESS_AUDIT_KEY"
USER_ENV = "BIOHARNESS_USER"
# Headers a multi-user front end (LibreChat in bio-harness-serve) sets to say who is asking.
USER_HEADERS = ("x-bioharness-user", "x-bioharness-user-id")
MAX_ARG_CHARS = 4000  # long SQL / code is kept up to this many characters per argument
ERROR_PREFIXES = ("Error:", "SQL error", "SQL or analysis error")
FIELDS = ["seq", "ts", "user", "user_source", "server", "tool", "outcome", "error", "duration_ms",
          "datasets", "run_ids", "args", "result_chars", "client", "host", "prev", "hash"]


# --------------------------------------------------------------------------- per-call context
@dataclass
class CallScope:
    """Collected while one operation runs; read back when it is logged."""

    user: str | None = None
    user_source: str | None = None
    run_ids: list[str] = field(default_factory=list)
    events: list[dict[str, Any]] = field(default_factory=list)  # side operations, e.g. ELN syncs


_scope: contextvars.ContextVar[CallScope | None] = contextvars.ContextVar("bioharness_audit_scope", default=None)


@contextlib.contextmanager
def scope(user: str | None = None, user_source: str | None = None) -> Iterator[CallScope]:
    s = CallScope(user=user, user_source=user_source)
    tok = _scope.set(s)
    try:
        yield s
    finally:
        _scope.reset(tok)


def note_run(run_id: str) -> None:
    """Called by the provenance store when a figure or analysis run folder is created."""
    s = _scope.get()
    if s is not None:
        s.run_ids.append(run_id)


def note_event(tool: str, outcome: str = "ok", error: str | None = None, **details: Any) -> None:
    """Record a side operation (e.g. an ELN fetch) that happens inside a tool call or CLI command.
    It is logged as its own entry right after the operation that triggered it."""
    s = _scope.get()
    if s is not None:
        s.events.append({"tool": tool, "outcome": outcome, "error": error, "args": details})


def flush_events(log: "AuditLog", sc: CallScope, server: str, user: str, user_source: str | None,
                 client: str | None = None) -> None:
    for ev in sc.events:
        args = ev.get("args") or {}
        log.record(server=server, tool=ev["tool"], args=args, outcome=ev.get("outcome", "ok"), error=ev.get("error"),
                   datasets=list(args.get("tables") or []), user=user, user_source=user_source, client=client,
                   duration_ms=args.pop("duration_ms", None))
    sc.events.clear()


def current_user() -> tuple[str, str]:
    """(user, how we know) for the operation in progress."""
    s = _scope.get()
    if s is not None and s.user:
        return s.user, s.user_source or "unknown"
    return local_user()


def local_user() -> tuple[str, str]:
    if os.environ.get(USER_ENV):
        return os.environ[USER_ENV], "env"
    try:
        return getpass.getuser(), "os"
    except Exception:  # no passwd entry (some containers)
        return "unknown", "unknown"


def user_from_headers(headers: Any) -> tuple[str, str] | None:
    if not headers:
        return None
    get = headers.get if hasattr(headers, "get") else dict(headers).get
    for h in USER_HEADERS:
        v = (get(h) or "").strip()
        if v and not v.startswith("{{"):  # an unresolved LibreChat placeholder means "no user"
            return v[:200], "header"
    return None


# --------------------------------------------------------------------------- what an entry holds
def _short(v: Any) -> Any:
    if isinstance(v, str):
        return v if len(v) <= MAX_ARG_CHARS else v[:MAX_ARG_CHARS] + f"... [{len(v) - MAX_ARG_CHARS} more chars]"
    if isinstance(v, dict):
        return {str(k): _short(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_short(x) for x in v[:200]]
    if v is None or isinstance(v, (int, float, bool)):
        return v
    return _short(str(v))


_IDENT = re.compile(r"""\b(?:from|join|into|update|table)\s+(?:if\s+(?:not\s+)?exists\s+)?((?:"[^"]+"|[A-Za-z_][\w$]*)(?:\s*\.\s*(?:"[^"]+"|[A-Za-z_][\w$]*)){0,2})""", re.I)


def tables_in_sql(sql: str) -> list[str]:
    """Tables a query reads, best effort (DuckDB's parser, falling back to a regex)."""
    if not sql or not isinstance(sql, str):
        return []
    try:
        import duckdb

        names = duckdb.get_table_names(sql, qualified=True)
    except Exception:
        names = set()
    if not names:  # unparseable, or a statement the parser doesn't report on (DROP, refused writes)
        names = {re.sub(r'\s+|"', "", m) for m in _IDENT.findall(sql)}
    names = {re.split(r"\s+as\s+", n.strip(), flags=re.I)[0].replace('"', "") for n in names if n}
    return sorted(n for n in names if n and not n.lower().startswith(("read_", "information_schema")))


def datasets_in_args(args: dict[str, Any]) -> list[str]:
    found: set[str] = set()
    for k, v in (args or {}).items():
        if k == "sql" or k.endswith("_sql"):
            if isinstance(v, dict):
                for s in v.values():
                    found.update(tables_in_sql(s))
            else:
                found.update(tables_in_sql(v))
        elif k == "table" and isinstance(v, str) and v:
            found.add(v)
    return sorted(found)


def outcome_of(text: str | None, is_error: bool = False) -> tuple[str, str | None]:
    """Tools report refusals as text so the model can fix them; classify that text."""
    t = (text or "").lstrip()
    if is_error:
        return "error", t[:1000] or None
    for p in ERROR_PREFIXES:
        if t.startswith(p):
            return ("refused" if p == "Error:" else "error"), t[:1000]
    return "ok", None


# --------------------------------------------------------------------------- the log itself
class AuditLog:
    def __init__(self, directory: Path, enabled: bool = True, key: str | None = None):
        self.dir = Path(directory)
        self.path = self.dir / FILE_NAME
        self.enabled = enabled
        k = key if key is not None else os.environ.get(KEY_ENV)
        self._key = k.encode() if k else None

    # hashing ---------------------------------------------------------------
    def _digest(self, prev: str, body: dict[str, Any]) -> str:
        payload = (prev + json.dumps(body, sort_keys=True, separators=(",", ":"), default=str)).encode()
        if self._key:
            return hmac.new(self._key, payload, hashlib.sha256).hexdigest()
        return hashlib.sha256(payload).hexdigest()

    @staticmethod
    def _last_line(f) -> str | None:
        f.seek(0, os.SEEK_END)
        end = f.tell()
        if end == 0:
            return None
        pos, buf = end, b""
        while pos > 0:
            step = min(8192, pos)
            pos -= step
            f.seek(pos)
            buf = f.read(step) + buf
            lines = buf.rstrip(b"\n").split(b"\n")
            if len(lines) > 1 or pos == 0:
                return lines[-1].decode("utf-8", "replace")
        return None

    # writing ---------------------------------------------------------------
    def record(self, *, server: str, tool: str, args: dict[str, Any] | None = None, outcome: str = "ok",
               error: str | None = None, duration_ms: float | None = None, datasets: list[str] | None = None,
               run_ids: list[str] | None = None, user: str | None = None, user_source: str | None = None,
               result_chars: int | None = None, client: str | None = None) -> dict[str, Any] | None:
        """Append one entry. Never raises: a broken audit log must not break the analysis, but it
        says so on stderr."""
        if not self.enabled:
            return None
        try:
            if user is None:
                user, user_source = current_user()
            body: dict[str, Any] = {
                "ts": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
                "user": user,
                "user_source": user_source,
                "server": server,
                "tool": tool,
                "args": _short(args or {}),
                "datasets": datasets if datasets is not None else datasets_in_args(args or {}),
                "run_ids": sorted(set(run_ids or [])),
                "outcome": outcome,
                "error": error,
                "duration_ms": round(duration_ms) if duration_ms is not None else None,
                "result_chars": result_chars,
                "client": client,
                "host": socket.gethostname(),
            }
            self.dir.mkdir(parents=True, exist_ok=True)
            with open(self.path, "a+b") as f:
                if fcntl:
                    fcntl.flock(f, fcntl.LOCK_EX)
                try:
                    last = self._last_line(f)
                    prev, seq = GENESIS, 1
                    if last:
                        try:
                            j = json.loads(last)
                            prev, seq = j["hash"], int(j["seq"]) + 1
                        except (ValueError, KeyError):
                            prev = hashlib.sha256(last.encode()).hexdigest()  # keep chaining past a damaged line
                    body = {"seq": seq, **body}
                    entry = {**body, "prev": prev, "hash": self._digest(prev, body)}
                    f.seek(0, os.SEEK_END)
                    f.write((json.dumps(entry, default=str, ensure_ascii=False) + "\n").encode())
                    f.flush()
                    os.fsync(f.fileno())
                finally:
                    if fcntl:
                        fcntl.flock(f, fcntl.LOCK_UN)
            return entry
        except Exception as e:  # pragma: no cover - disk full, read-only volume ...
            import sys

            print(f"bioharness: could not write audit log {self.path}: {e}", file=sys.stderr)
            return None

    # reading ---------------------------------------------------------------
    def entries(self) -> Iterator[dict[str, Any]]:
        if not self.path.exists():
            return
        with open(self.path, encoding="utf-8", errors="replace") as f:
            for n, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    yield json.loads(line)
                except ValueError:
                    yield {"seq": None, "outcome": "unreadable", "error": f"line {n} is not valid JSON"}

    def search(self, since: str | None = None, until: str | None = None, user: str | None = None,
               tool: str | None = None, outcome: str | None = None, contains: str | None = None,
               dataset: str | None = None, limit: int | None = 100, newest_first: bool = True) -> list[dict[str, Any]]:
        lo, hi = _parse_when(since), _parse_when(until, end=True)
        out = []
        for e in self.entries():
            ts = e.get("ts") or ""
            if lo and ts < lo or hi and ts > hi:
                continue
            if user and user.lower() not in str(e.get("user", "")).lower():
                continue
            if tool and tool.lower() not in f"{e.get('server', '')}.{e.get('tool', '')}".lower():
                continue
            if outcome and e.get("outcome") != outcome:
                continue
            if dataset and not any(dataset.lower() in d.lower() for d in e.get("datasets") or []):
                continue
            if contains and contains.lower() not in json.dumps(e, default=str).lower():
                continue
            out.append(e)
        if newest_first:
            out.reverse()
        return out[:limit] if limit else out

    def verify(self) -> dict[str, Any]:
        """Recompute the hash chain. Reports the first line where it breaks."""
        prev, n, problems = GENESIS, 0, []
        last_seq = 0
        for e in self.entries():
            n += 1
            if "hash" not in e:
                problems.append({"line": n, "problem": e.get("error") or "missing hash"})
                prev = GENESIS
                continue
            body = {k: v for k, v in e.items() if k not in ("prev", "hash")}
            if e.get("prev") != prev:
                problems.append({"line": n, "seq": e.get("seq"),
                                 "problem": "previous entry missing, edited or reordered (chain link broken)"})
            if self._digest(e.get("prev", ""), body) != e["hash"]:
                problems.append({"line": n, "seq": e.get("seq"), "problem": "entry was edited after it was written"
                                 + ("" if self._key else " (or written with BIOHARNESS_AUDIT_KEY set)")})
            if e.get("seq") != last_seq + 1:
                problems.append({"line": n, "seq": e.get("seq"), "problem": f"sequence jumps from {last_seq}"})
            last_seq = e.get("seq") or last_seq
            prev = e["hash"]
        return {
            "file": str(self.path),
            "entries": n,
            "intact": not problems,
            "keyed": bool(self._key),
            "first_entry": next(iter(self.entries()), {}).get("ts") if n else None,
            "problems": problems[:50],
        }

    def export(self, dest: Path, entries: list[dict[str, Any]] | None = None) -> Path:
        """Write entries (default: all) as .csv (opens in Excel), .jsonl or .json, chosen by suffix."""
        dest = Path(dest)
        rows = list(self.entries()) if entries is None else entries
        dest.parent.mkdir(parents=True, exist_ok=True)
        suf = dest.suffix.lower()
        if suf == ".csv":
            buf = io.StringIO()
            w = csv.DictWriter(buf, fieldnames=FIELDS, extrasaction="ignore")
            w.writeheader()
            for e in rows:
                w.writerow({k: _cell(v) for k, v in e.items()})
            dest.write_text(buf.getvalue(), encoding="utf-8")
        elif suf == ".json":
            dest.write_text(json.dumps(rows, indent=1, default=str), encoding="utf-8")
        else:
            dest.write_text("".join(json.dumps(e, default=str, ensure_ascii=False) + "\n" for e in rows),
                            encoding="utf-8")
        return dest


def _cell(v: Any) -> Any:
    if isinstance(v, list) and all(isinstance(x, str) for x in v):
        return "; ".join(v)
    if isinstance(v, (dict, list)):
        return json.dumps(v, default=str, ensure_ascii=False)
    return v


def _parse_when(s: str | None, end: bool = False) -> str | None:
    """'2026-12-01', '2026-12-01T14:00', 'today', 'yesterday', '7d', '12h' -> UTC ISO string prefix."""
    if not s:
        return None
    s = s.strip().lower()
    now = _dt.datetime.now().astimezone()
    m = re.fullmatch(r"(\d+)\s*([dhm])", s)
    if m:
        n, unit = int(m.group(1)), m.group(2)
        t = now - {"d": _dt.timedelta(days=n), "h": _dt.timedelta(hours=n), "m": _dt.timedelta(minutes=n)}[unit]
    elif s in ("today", "yesterday"):
        day = now.date() - _dt.timedelta(days=1 if s == "yesterday" else 0)
        t = _dt.datetime.combine(day, _dt.time.max if end else _dt.time.min).astimezone()
    else:
        try:
            t = _dt.datetime.fromisoformat(s.upper() if "t" in s else s)
        except ValueError:
            raise ValueError(f"Can't read the date {s!r}; use e.g. 2026-12-01, 2026-12-01T14:00, today, 7d") from None
        if len(s) == 10 and end:
            t = _dt.datetime.combine(t.date(), _dt.time.max)
        if t.tzinfo is None:
            t = t.astimezone()  # the user's local time zone
    return t.astimezone(_dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def format_line(e: dict[str, Any]) -> str:
    """One readable line in the viewer's local time."""
    try:
        when = _dt.datetime.fromisoformat(e["ts"].replace("Z", "+00:00")).astimezone().strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        when = str(e.get("ts"))
    what = f"{str(e.get('server', '')).removeprefix('bioharness-')}.{e.get('tool')}"
    bits = [f"{when}", f"{str(e.get('user'))[:24]:<24}", f"{what:<30}", f"{e.get('outcome', ''):<7}"]
    if e.get("datasets"):
        bits.append("data=" + ",".join(e["datasets"])[:60])
    if e.get("run_ids"):
        bits.append("run=" + ",".join(e["run_ids"]))
    if e.get("error"):
        bits.append("| " + str(e["error"]).splitlines()[0][:80])
    return "  ".join(bits)
