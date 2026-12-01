"""bioharness-stats: statistics and domain analyses with reproducible result tables."""

from __future__ import annotations

from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from ..config import ConfigError
from ..data.engine import QueryRejected
from ..plot.sandbox import CodeRejected
from ..stats import service as svc
from .common import App, dumps, error_text

INSTRUCTIONS = """Statistics for the researcher's data: group comparisons, correlation, contingency tables,
regression, survival, dose-response, standard curves, plate QC, qPCR, ROC, method agreement, per-feature
differential analysis for any omics table (RNA-seq, proteomics, metabolomics, microbiome ...), enrichment,
diversity, PCA, pharmacokinetics and power. Use these instead of hand-written test code.
Each call = one read-only SQL query (its result is `df`) + a method + params. Results are saved as tables you can
query or plot right away as results.<name>. Call get_playbook for the domain before a multi-step analysis."""

SAFE_ERRORS = (QueryRejected, CodeRejected, ConfigError, ValueError)


def build(app: App) -> MCPServer:
    mcp = MCPServer("bioharness-stats", instructions=INSTRUCTIONS)

    @mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False))
    def list_analyses() -> str:
        """Every analysis method with what it does and its params."""
        return dumps(svc.list_methods())

    @mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False))
    def run_analysis(
        sql: str,
        method: str,
        params: dict[str, Any],
        request: str = "",
        save_as: str = "",
        extra_sql: dict[str, str] | None = None,
    ) -> str:
        """Run a statistical analysis.

        sql: one read-only query returning the rows the method needs (long/tidy format; join sample metadata in SQL).
        method: a name from list_analyses, e.g. "compare_groups", "survival", "differential_features".
        params: method params, e.g. {"value": "log2_cpm", "group": "treatment"}.
        request: the user's request in their own words (stored in provenance).
        save_as: name for the result tables (lowercase, e.g. "de_drug_vs_vehicle"); they appear as results.<name>.
        extra_sql: extra named queries some methods need, e.g. {"sets": "SELECT ..."} for enrichment.
        """
        try:
            out = svc.run_analysis(app.config, app.engine, app.store, sql, method, params or {},
                               request=request or None, save_as=save_as or None, extra_sql=extra_sql)
            return svc.summary_text(out)
        except SAFE_ERRORS as e:
            return error_text(e)
        except Exception as e:
            return f"SQL or analysis error: {e}"

    @mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False))
    def list_playbooks() -> str:
        """Domain playbooks: short guides to the right analysis, QC and plots for each kind of data
        (RNA-seq, proteomics, microbiome, flow, qPCR, plate assays, clinical trials, PK, GWAS ...)."""
        from ..playbooks import list_playbooks as lp

        return dumps(lp())

    @mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False))
    def get_playbook(name: str) -> str:
        """The full playbook for one domain (from list_playbooks). Read it before a multi-step analysis."""
        from ..playbooks import get_playbook as gp

        try:
            return gp(name)
        except SAFE_ERRORS as e:
            return error_text(e)

    return mcp
