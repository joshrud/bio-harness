"""bioharness-provenance: browse, export and verify figure runs."""

from __future__ import annotations

from mcp.server.mcpserver import Image
from mcp.types import ToolAnnotations

from ..config import ConfigError
from ..data.engine import QueryRejected
from ..plot.service import requery
from .common import App, AuditedServer, dumps, error_text

INSTRUCTIONS = """Every figure bio-harness makes is saved as a run folder with its SQL, data snapshot, script,
package versions and hashes. Use these tools to find past figures, show how one was made, package it for
a collaborator or reviewer, and check it still reproduces.

Separately, every operation anyone performs (queries, table browsing, figures, analyses, exports, failed
attempts) is recorded with its date, user, data touched and outcome in an append-only audit log. Use
audit_log to answer "what was done, by whom, when, on which data", export_audit_log to hand it to someone
as a spreadsheet, and verify_audit_log to check nobody has edited it. Times are stored in UTC; convert to
the user's time zone when you report them."""

RO = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
SAFE_ERRORS = (QueryRejected, ConfigError, ValueError)


def build(app: App) -> AuditedServer:
    mcp = AuditedServer(app, "bioharness-provenance", instructions=INSTRUCTIONS)

    @mcp.tool(annotations=RO)
    def list_runs(limit: int = 20, contains: str = "") -> str:
        """Most recent figure runs first. `contains` filters on any text in the run (request, SQL, params)."""
        try:
            return dumps(app.store.list_runs(limit=limit, contains=contains or None))
        except SAFE_ERRORS as e:
            return error_text(e)

    @mcp.tool(annotations=RO)
    def get_run(run_id: str, include_script: bool = False, show_figure: bool = False):
        """Full provenance for one run: request, SQL, params, row count, data hash, package versions,
        sources, plot summary. Optionally the script text and the figure."""
        try:
            meta = app.store.get_run(run_id)
            d = app.store.run_path(run_id)
            if include_script:
                meta["script"] = (d / "script.py").read_text()
            text = dumps(meta)
            png = d / "figure.png"
            if show_figure and png.exists():
                return [text, Image(data=png.read_bytes(), format="png")]
            return text
        except SAFE_ERRORS as e:
            return error_text(e)

    @mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False))
    def export_run(run_id: str) -> str:
        """Zip a run (figure, data snapshot, SQL, script, requirements, README) so someone can rerun it
        without bio-harness or an LLM. Returns the zip path."""
        try:
            return f"Exported to {app.store.export_run(run_id)}"
        except SAFE_ERRORS as e:
            return error_text(e)

    @mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False))
    def verify_run(run_id: str) -> str:
        """Rerun a figure's script on its stored data snapshot in a scratch folder and report whether it
        still runs and whether outputs match."""
        try:
            return dumps(app.store.verify_run(run_id))
        except SAFE_ERRORS as e:
            return error_text(e)

    @mcp.tool(annotations=RO)
    def check_data_drift(run_id: str) -> str:
        """Re-run a figure's SQL against the current data and report whether the result has changed
        since the figure was made (e.g. new samples added to the database)."""
        try:
            return dumps(requery(app.config, app.engine, app.store, run_id))
        except SAFE_ERRORS as e:
            return error_text(e)

    @mcp.tool(annotations=RO)
    def audit_log(since: str = "", until: str = "", user: str = "", tool: str = "", outcome: str = "",
                  dataset: str = "", contains: str = "", limit: int = 50) -> str:
        """Search the audit log of every operation, newest first.

        since / until: a date or time ("2026-12-01", "2026-12-01T14:00"), "today", "yesterday", or a span
        back from now ("7d", "12h"). user: part of a user name or email. tool: part of a server or tool
        name (e.g. "run_query", "plot", "stats.run_analysis"). outcome: ok, refused or error. dataset: part
        of a table name the operation read. contains: any text (SQL, request, run id).
        """
        try:
            log = app.audit
            if log is None or not log.enabled:
                return "The audit log is turned off for this project (`audit: false` in harness.yaml)."
            hits = log.search(since or None, until or None, user or None, tool or None, outcome or None,
                              contains or None, dataset or None, limit=max(1, min(int(limit), 500)))
            slim = [{k: e.get(k) for k in ("seq", "ts", "user", "server", "tool", "outcome", "error",
                                           "datasets", "run_ids", "duration_ms", "args")} for e in hits]
            return dumps({"file": str(log.path), "matches": len(slim), "entries": slim})
        except SAFE_ERRORS as e:
            return error_text(e)

    @mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False))
    def export_audit_log(format: str = "csv", since: str = "", until: str = "", user: str = "",
                         tool: str = "", dataset: str = "") -> str:
        """Write the audit log (optionally filtered like audit_log) to a file someone can open without
        code: "csv" for Excel, "jsonl" or "json". Includes a hash-chain check. Returns the file path."""
        try:
            log = app.audit
            if log is None or not log.enabled:
                return "The audit log is turned off for this project (`audit: false` in harness.yaml)."
            fmt = format.lower().lstrip(".")
            if fmt not in ("csv", "jsonl", "json"):
                raise ValueError("format must be csv, jsonl or json")
            rows = log.search(since or None, until or None, user or None, tool or None, None, None,
                              dataset or None, limit=None, newest_first=False)
            import datetime as dt

            stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
            path = log.export(log.dir / "exports" / f"audit-{stamp}.{fmt}", rows)
            check = log.verify()
            return dumps({"exported": str(path), "entries": len(rows), "log_intact": check["intact"],
                          "problems": check["problems"][:5]})
        except SAFE_ERRORS as e:
            return error_text(e)

    @mcp.tool(annotations=RO)
    def verify_audit_log() -> str:
        """Check the audit log's hash chain: reports whether any entry was edited, removed or reordered
        after it was written, and where."""
        try:
            log = app.audit
            if log is None or not log.enabled:
                return "The audit log is turned off for this project (`audit: false` in harness.yaml)."
            return dumps(log.verify())
        except SAFE_ERRORS as e:
            return error_text(e)

    return mcp
