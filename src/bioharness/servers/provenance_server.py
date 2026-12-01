"""bioharness-provenance: browse, export and verify figure runs."""

from __future__ import annotations

from mcp.server.mcpserver import Image, MCPServer
from mcp.types import ToolAnnotations

from ..config import ConfigError
from ..data.engine import QueryRejected
from ..plot.service import requery
from .common import App, dumps, error_text

INSTRUCTIONS = """Every figure bio-harness makes is saved as a run folder with its SQL, data snapshot, script,
package versions and hashes. Use these tools to find past figures, show how one was made, package it for
a collaborator or reviewer, and check it still reproduces."""

RO = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
SAFE_ERRORS = (QueryRejected, ConfigError, ValueError)


def build(app: App) -> MCPServer:
    mcp = MCPServer("bioharness-provenance", instructions=INSTRUCTIONS)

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

    return mcp
