"""bioharness-plot: turn a query + template (or code) into a reproducible figure."""

from __future__ import annotations

from typing import Any

from mcp.server.mcpserver import Image, MCPServer
from mcp.types import ToolAnnotations

from ..config import ConfigError
from ..data.engine import QueryRejected
from ..plot.sandbox import CodeRejected, list_templates
from ..plot.service import figure_bytes, make_figure, summary_text
from .common import App, dumps, error_text

INSTRUCTIONS = """Makes publication-quality, reproducible figures from the researcher's data.
Each figure = one read-only SQL query (its result becomes `df`) + a template with params, or custom
matplotlib/seaborn code. Prefer templates (list_plot_templates). Always pass the user's request in
`request` so it is recorded. Every call writes a run folder (data, script, provenance). Look at the
returned image and summary (n per group, dropped rows, tests) and fix problems before answering."""

SAFE_ERRORS = (QueryRejected, CodeRejected, ConfigError, ValueError)


def build(app: App) -> MCPServer:
    mcp = MCPServer("bioharness-plot", instructions=INSTRUCTIONS)

    @mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False))
    def list_plot_templates() -> str:
        """Figure templates (boxplot, violin, bar, line, scatter, heatmap, volcano, PCA ...) with their params."""
        return dumps(list_templates())

    def _respond(res: dict[str, Any], return_image: bool):
        text = summary_text(res)
        img = figure_bytes(res) if (res.get("ok") and return_image) else None
        return [text, Image(data=img, format="png")] if img else text

    @mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False))
    def make_plot(
        sql: str,
        template: str,
        params: dict[str, Any],
        request: str = "",
        formats: list[str] | None = None,
        return_image: bool = True,
    ):
        """Make a figure from a template.

        sql: one read-only query whose result has the columns the template needs (long/tidy format:
             one row per observation; join metadata in SQL).
        template: a name from list_plot_templates, e.g. "boxplot".
        params: template params, e.g. {"x": "treatment", "y": "expression", "title": "IL6"}.
        request: the user's request in their own words (stored in provenance).
        formats: any of png, svg, pdf (png is always made).
        """
        try:
            res = make_figure(app.config, app.engine, app.store, sql, template=template, params=params,
                              request=request or None, formats=formats)
            return _respond(res, return_image)
        except SAFE_ERRORS as e:
            return error_text(e)
        except Exception as e:
            return f"SQL or plotting error: {e}"

    @mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False))
    def make_custom_plot(
        sql: str,
        code: str,
        request: str = "",
        formats: list[str] | None = None,
        return_image: bool = True,
    ):
        """Make a figure no template covers. `code` is Python run in a sandbox with `df` (the query
        result), `pd`, `np`, `plt`, `sns`, `palette` (colour-blind-safe) and `summary` (a dict you can
        add notes to, e.g. n per group) already defined. Draw on a matplotlib figure; don't save it or
        read files, the harness does that. Imports are limited to pandas/numpy/scipy/matplotlib/
        seaborn/statsmodels and the standard maths modules."""
        try:
            res = make_figure(app.config, app.engine, app.store, sql, code=code, request=request or None,
                              formats=formats)
            return _respond(res, return_image)
        except SAFE_ERRORS as e:
            return error_text(e)
        except Exception as e:
            return f"SQL or plotting error: {e}"

    return mcp
