"""bioharness-plot: turn a query + template (or code) into a reproducible figure."""

from __future__ import annotations

from typing import Any

from mcp.server.mcpserver import Image
from mcp.types import ToolAnnotations

from ..config import ConfigError
from ..data.engine import QueryRejected
from ..plot.sandbox import CodeRejected, list_templates
from ..plot.palettes import check_colors, lookup_palette
from ..plot.service import figure_bytes, make_figure, preview_bytes, restyle, summary_text, theme_store
from ..plot.styles import StyleError, ThemeStore, is_color, catalog
from ..plot.swatch import swatch_png
from .common import App, AuditedServer, dumps, error_text

INSTRUCTIONS = """Makes publication-quality, reproducible figures from the researcher's data.
Each figure = one read-only SQL query (its result becomes `df`) + a template with params, or custom
matplotlib/seaborn code. Prefer templates (list_plot_templates). Always pass the user's request in
`request` so it is recorded. Every call writes a run folder (data, script, provenance). Look at the
returned image and summary (n per group, dropped rows, tests) and fix problems before answering.

Styling: every plot tool takes `style` (journal presets like nature/science/cell, palettes including
colour-blind-safe ones, exact group colours, figure size in mm/in, fonts, axes, legend placement,
panel letters, raw matplotlib rcParams). See list_styles. To change only the look of a figure already
made, use restyle_plot with its run id. Save a look the user wants to reuse with save_theme. Every
figure is checked for colour-blind-confusable group colours; report problems to the user."""

SAFE_ERRORS = (QueryRejected, CodeRejected, ConfigError, StyleError, ValueError)

def build(app: App) -> AuditedServer:
    mcp = AuditedServer(app, "bioharness-plot", instructions=INSTRUCTIONS)

    def themes() -> ThemeStore:
        return theme_store(app.config)

    @mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False))
    def list_plot_templates() -> str:
        """Figure templates (boxplot, violin, bar, line, scatter, heatmap, volcano, PCA ...) with their params."""
        return dumps(list_templates())

    @mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False))
    def list_styles() -> str:
        """Everything a figure's `style` can set: journal presets (Nature, Science, Cell, PNAS, PLOS, NEJM,
        Lancet, JAMA ...), named palettes (colour-blind-safe ones flagged), colour maps, the user's saved
        themes, and every style key with its meaning."""
        try:
            return dumps(catalog(themes()))
        except SAFE_ERRORS as e:
            return error_text(e)

    @mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False))
    def check_palette(colors: list[str] | str, labels: list[str] | None = None, return_image: bool = True):
        """Check whether colours can be told apart with colour-vision deficiency (deuteranopia, protanopia,
        tritanopia) and in greyscale, before using them. `colors`: a palette name (e.g. "npg") or a list of
        colours. `labels`: optional group names for the colours. Returns pairwise CIEDE2000 distances and a
        swatch image simulated for each vision type."""
        try:
            if isinstance(colors, str):
                hit = lookup_palette(colors)
                if not hit:
                    return error_text(StyleError(f"Unknown palette '{colors}'. See list_styles."))
                cols = hit[1]["colors"]
            else:
                cols = colors
            bad = [c for c in cols if not is_color(c)]
            if bad:
                return error_text(StyleError(f"Not colours: {bad}"))
            if labels and len(labels) != len(cols):
                cols = cols[: len(labels)]
            report = check_colors(list(cols), labels)
            text = dumps(report)
            if not return_image:
                return text
            return [text, Image(data=swatch_png(list(cols), labels), format="png")]
        except SAFE_ERRORS as e:
            return error_text(e)

    @mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False))
    def save_theme(name: str, style: dict[str, Any], description: str = "", scope: str = "project",
                   overwrite: bool = False) -> str:
        """Save a reusable figure style under a name, then use it with style={"theme": name}.
        style: any style keys (list_styles), e.g. {"journal": "cell", "palette": "tol_bright",
               "group_colors": {"WT": "black", "KO": "#D55E00"}, "font_family": "Arial"}.
        scope: "project" (bioharness_themes/ next to harness.yaml; commit it to share with the lab) or
               "user" (~/.config/bioharness/themes, for all your projects).
        overwrite: replace an existing theme of the same name (ask the user first)."""
        try:
            t = themes().save(name, style, description=description, scope=scope, overwrite=overwrite)
            return f"Saved theme '{t.name}' to {t.source}. Use it with style={{\"theme\": \"{t.name}\"}}."
        except SAFE_ERRORS as e:
            return error_text(e)

    def _respond(res: dict[str, Any], return_image: bool):
        text = summary_text(res)
        if not (res.get("ok") and return_image):
            return text
        out: list[Any] = [text]
        img = figure_bytes(res)
        if img:
            out.append(Image(data=img, format="png"))
        prev = preview_bytes(res)
        if prev:
            out.append(Image(data=prev, format="png"))
        return out if len(out) > 1 else text

    @mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False))
    def make_plot(
        sql: str,
        template: str,
        params: dict[str, Any],
        request: str = "",
        style: dict[str, Any] | None = None,
        tweak_code: str = "",
        formats: list[str] | None = None,
        colorblind_preview: bool = False,
        return_image: bool = True,
    ):
        """Make a figure from a template.

        sql: one read-only query whose result has the columns the template needs (long/tidy format:
             one row per observation; join metadata in SQL).
        template: a name from list_plot_templates, e.g. "boxplot".
        params: template params, e.g. {"x": "treatment", "y": "expression", "title": "IL6"}.
        request: the user's request in their own words (stored in provenance).
        style: optional look settings, e.g. {"journal": "nature", "width": "double"},
               {"palette": "tol_bright", "font_size": 9, "legend_loc": "top"},
               {"group_colors": {"vehicle": "grey", "drug_a": "#D55E00"}}, {"theme": "lab"},
               {"ylim": [0, 12], "xtick_rotation": 45, "panel_label": "B"}. list_styles shows every key.
        tweak_code: optional Python run on the finished figure for anything style can't do, with `fig`,
               `ax` (main axes), `df`, `summary` and `palette` defined, e.g. "ax.axhline(0, ls=':')".
               Same sandbox rules as make_custom_plot.
        formats: any of png, svg, pdf, tiff, eps, jpg (png is always made).
        colorblind_preview: also return the figure simulated for colour-blind viewers and greyscale.
        """
        try:
            res = make_figure(app.config, app.engine, app.store, sql, template=template, params=params,
                              request=request or None, formats=formats, style=style, tweak_code=tweak_code or None,
                              cvd_preview=colorblind_preview)
            return _respond(res, return_image)
        except SAFE_ERRORS as e:
            return error_text(e)
        except Exception as e:
            return f"SQL or plotting error: {e}"

    @mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False))
    def restyle_plot(
        run_id: str,
        style: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
        tweak_code: str | None = None,
        formats: list[str] | None = None,
        replace_style: bool = False,
        request: str = "",
        colorblind_preview: bool = False,
        return_image: bool = True,
    ):
        """Redraw an earlier template figure with a different look, from the exact data it used (no new
        query). Makes a new run linked to the old one. Use for "make that Nature style", "use my lab
        theme", "make the legend smaller", "colour vehicle grey", "export as TIFF".
        style: keys to change; merged over the figure's earlier style unless replace_style is true.
        params: template params to change (e.g. {"title": "...", "order": [...]}); others are kept.
        tweak_code: replaces the earlier tweak code if given ("" removes it).
        formats: output formats (default: the earlier ones)."""
        try:
            res = restyle(app.config, app.engine, app.store, run_id, style=style, params=params,
                          tweak_code=tweak_code, formats=formats, request=request or None,
                          cvd_preview=colorblind_preview, replace_style=replace_style)
            return _respond(res, return_image)
        except SAFE_ERRORS as e:
            return error_text(e)
        except Exception as e:
            return f"Plotting error: {e}"

    @mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False))
    def make_custom_plot(
        sql: str,
        code: str,
        request: str = "",
        style: dict[str, Any] | None = None,
        formats: list[str] | None = None,
        colorblind_preview: bool = False,
        return_image: bool = True,
    ):
        """Make a figure no template covers. `code` is Python run in a sandbox with `df` (the query
        result), `pd`, `np`, `plt`, `sns`, `palette` (the style's colours) and `summary` (a dict you can
        add notes to, e.g. n per group) already defined. Use colors_for(levels) to get each group's colour
        (respects style.group_colors) and fig_size(w, h) for the styled figure size. Draw on a matplotlib
        figure; don't save it or read files, the harness does that. Imports are limited to
        pandas/numpy/scipy/matplotlib/seaborn/statsmodels and the standard maths modules.
        style: same as make_plot (fonts, palette, size, etc. are applied before your code runs)."""
        try:
            res = make_figure(app.config, app.engine, app.store, sql, code=code, request=request or None,
                              formats=formats, style=style, cvd_preview=colorblind_preview)
            return _respond(res, return_image)
        except SAFE_ERRORS as e:
            return error_text(e)
        except Exception as e:
            return f"SQL or plotting error: {e}"

    return mcp
