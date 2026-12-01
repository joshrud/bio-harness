"""Figure styles: validate, layer and resolve style settings; save reusable themes.

A style is a flat dict (see ``STYLE_KEYS``). Styles are layered, later wins:

    built-in defaults < harness.yaml ``style:`` < per-figure ``style``

and inside each layer ``journal`` is applied first, then ``theme`` (a saved
theme, which may itself name a journal or another theme), then the layer's
own keys. The result is a fully resolved dict (palette names turned into hex
colours, sizes into inches) that is written into the figure's script, so the
script reruns without bio-harness and provenance records exactly what was used.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from .palettes import CVD_SAFE_CMAPS, JOURNALS, PALETTES, lookup_journal, lookup_palette, to_hex

SEABORN_BASES = {"ticks", "white", "whitegrid", "darkgrid", "dark"}
CONTEXTS = {"paper", "notebook", "talk", "poster"}
LEGEND_LOCS = {"right", "top", "bottom", "inside", "best", "upper right", "upper left", "lower left", "lower right",
               "center left", "center right", "lower center", "upper center", "center"}
SPINES = ("left", "bottom", "top", "right")
# rcParams that touch files, processes or the backend stay off limits.
RC_BLOCKED = re.compile(r"(path|directory|backend|^savefig\.format$|^text\.usetex$|^webagg|^animation\.)")
THEME_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")

# key -> help text (shown to the model by list_styles)
STYLE_KEYS: dict[str, dict[str, str]] = {
    "presets": {
        "journal": "journal preset: nature, science, cell, pnas, plos, nejm, lancet, jama, jco, bmj, frontiers (sets palette, fonts, sizes, dpi)",
        "theme": "name of a saved theme (save_theme / list_styles), applied after the journal",
    },
    "colour": {
        "palette": "palette name (list_styles), a list of colours, or a {group: colour} mapping",
        "group_colors": "{group value: colour} for specific groups, e.g. {\"vehicle\": \"grey\"}; other groups use the palette",
        "colors": "named colours used by templates: up, down, ns (volcano), points, fit, threshold",
        "cmap": "continuous colour map for heatmaps without z-score (default viridis)",
        "diverging_cmap": "colour map for z-scored heatmaps (default RdBu_r)",
        "background": "figure and axes background colour",
        "transparent": "transparent background in saved files (true/false)",
    },
    "size": {
        "width": "figure width: number (inches), '89mm', '8.9cm', '3.5in', or single / onehalf / double with a journal",
        "height": "figure height, same units (default keeps the template's aspect ratio)",
        "aspect": "height / width when only width is set",
        "dpi": "resolution of PNG/TIFF/JPG output (default 300)",
    },
    "text": {
        "font_family": "font name or list of fallbacks, e.g. 'Arial' or ['Helvetica', 'Arial']",
        "font_size": "base font size in pt; titles +1, ticks and legend -1 unless set below",
        "title_size": "pt", "label_size": "axis label size, pt", "tick_size": "tick label size, pt",
        "legend_size": "pt", "title_weight": "normal | bold", "label_weight": "normal | bold",
        "title_loc": "left | center | right",
        "context": "seaborn scaling: paper | notebook | talk | poster (ignored for sizes you set)",
        "font_scale": "seaborn font scale (default 1.2; ignored when font_size is set)",
    },
    "lines_and_marks": {
        "linewidth": "data line width, pt", "axes_linewidth": "axis and tick line width, pt",
        "point_size": "marker diameter, pt", "point_alpha": "marker opacity 0-1", "point_color": "colour of overlaid raw points",
        "show_points": "overlay raw points on box/violin/bar (true/false)",
        "box_width": "box / bar / violin width 0-1",
        "tick_length": "pt", "tick_direction": "out | in | inout",
    },
    "axes": {
        "base": "seaborn base style: ticks | white | whitegrid | darkgrid | dark",
        "spines": "which axis lines to draw: list of left/bottom/top/right, 'all' or 'none' (default left, bottom)",
        "grid": "false | true | 'x' | 'y'",
        "xlim": "[min, max]; use null for one side", "ylim": "[min, max]",
        "xscale": "linear | log | symlog | logit", "yscale": "linear | log | symlog | logit",
        "xticks": "list of tick positions", "yticks": "list of tick positions",
        "xtick_rotation": "degrees", "ytick_rotation": "degrees",
        "invert_x": "true/false", "invert_y": "true/false",
    },
    "legend": {
        "legend": "show the legend (default true)",
        "legend_loc": "right (outside, default) | top | bottom | inside | best | any matplotlib location",
        "legend_title": "legend title text, or false for none",
        "legend_ncol": "number of legend columns", "legend_frame": "box around legend (default false)",
    },
    "panel": {
        "panel_label": "panel letter drawn at top left, e.g. 'A' or 'b'",
        "panel_label_size": "pt (default font size + 2)", "panel_label_weight": "normal | bold (default bold)",
    },
    "advanced": {
        "rc": "raw matplotlib rcParams, e.g. {\"hatch.linewidth\": 0.5}; anything matplotlib supports except paths/backends",
        "seed": "random seed for jitter and bootstrap CIs (default 0)",
    },
}
ALL_KEYS = {k for group in STYLE_KEYS.values() for k in group}
NUMBER_KEYS = {"font_size", "title_size", "label_size", "tick_size", "legend_size", "panel_label_size", "linewidth",
               "axes_linewidth", "point_size", "point_alpha", "box_width", "tick_length", "dpi", "aspect",
               "font_scale", "xtick_rotation", "ytick_rotation", "seed", "legend_ncol"}
BOOL_KEYS = {"transparent", "legend", "legend_frame", "invert_x", "invert_y", "show_points"}
COLOR_KEYS = {"background", "point_color"}


class StyleError(ValueError):
    pass


# --------------------------------------------------------------------------- themes
@dataclass
class Theme:
    name: str
    style: dict[str, Any]
    description: str
    source: str  # file path or "harness.yaml"
    scope: str  # project | user | config

    @property
    def sha256(self) -> str:
        return hashlib.sha256(json.dumps(self.style, sort_keys=True, default=str).encode()).hexdigest()


def user_theme_dir() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "bioharness" / "themes"


class ThemeStore:
    """Saved themes: project folder (shared via git) > harness.yaml ``themes:`` > user folder."""

    def __init__(self, project_dir: Path | None, inline: dict[str, Any] | None = None, user_dir: Path | None = None):
        self.project_dir = project_dir
        self.user_dir = user_dir if user_dir is not None else user_theme_dir()
        self.inline = inline or {}

    def _from_file(self, path: Path, scope: str) -> Theme:
        raw = yaml.safe_load(path.read_text()) or {}
        style = raw.get("style", raw if "style" not in raw else {})
        style = {k: v for k, v in style.items() if k not in ("name", "description")}
        return Theme(path.stem, style, str(raw.get("description") or ""), str(path), scope)

    def all(self) -> dict[str, Theme]:
        out: dict[str, Theme] = {}
        for scope, d in (("user", self.user_dir), ("project", self.project_dir)):
            if d and d.is_dir():
                for f in sorted(d.glob("*.y*ml")):
                    try:
                        out[f.stem] = self._from_file(f, scope)
                    except Exception:  # a broken file shouldn't hide the others
                        continue
            if scope == "user":
                for name, body in self.inline.items():
                    body = body or {}
                    style = body.get("style", body)
                    style = {k: v for k, v in style.items() if k != "description"}
                    out[name] = Theme(name, style, str(body.get("description") or ""), "harness.yaml", "config")
        return out

    def get(self, name: str) -> Theme | None:
        return self.all().get(name)

    def save(self, name: str, style: dict[str, Any], description: str = "", scope: str = "project",
             overwrite: bool = False) -> Theme:
        if not THEME_NAME.match(name or ""):
            raise StyleError("Theme names are letters, digits, '-', '_' and '.', up to 64 characters.")
        if name.lower() in JOURNALS or name in SEABORN_BASES:
            raise StyleError(f"'{name}' is a built-in journal or base style name; pick another theme name.")
        d = self.project_dir if scope == "project" else self.user_dir if scope == "user" else None
        if d is None:
            raise StyleError("scope must be 'project' or 'user'")
        validate_style(style, allow_theme=True)
        resolve_style([style], self)  # make sure it resolves (palette names, fonts sizes, theme references)
        path = d / f"{name}.yaml"
        if path.exists() and not overwrite:
            raise StyleError(f"Theme '{name}' already exists ({path}). Pass overwrite=true to replace it.")
        d.mkdir(parents=True, exist_ok=True)
        body = {"description": description, "style": style}
        path.write_text(yaml.safe_dump(body, sort_keys=False, allow_unicode=True))
        return self._from_file(path, scope)


# --------------------------------------------------------------------------- validation
def _num(key: str, v: Any) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise StyleError(f"style.{key} must be a number, got {v!r}")
    return float(v)


def is_color(c: Any) -> bool:
    from matplotlib.colors import is_color_like

    return isinstance(c, str) and is_color_like(c)


def validate_style(style: Any, allow_theme: bool = True) -> None:
    if style is None:
        return
    if not isinstance(style, dict):
        raise StyleError("style must be an object of key: value settings")
    unknown = sorted(set(style) - ALL_KEYS)
    if unknown:
        raise StyleError(f"Unknown style keys {unknown}. Valid keys: {sorted(ALL_KEYS)} (see list_styles).")
    for k, v in style.items():
        if v is None:
            continue
        if k in NUMBER_KEYS:
            _num(k, v)
        elif k in BOOL_KEYS and not isinstance(v, bool):
            raise StyleError(f"style.{k} must be true or false")
        elif k in COLOR_KEYS and not is_color(v):
            raise StyleError(f"style.{k}: '{v}' is not a colour (use a name like 'grey' or hex like '#336699')")
    if "context" in style and style["context"] not in CONTEXTS:
        raise StyleError(f"style.context must be one of {sorted(CONTEXTS)}")
    if "base" in style and style["base"] not in SEABORN_BASES:
        raise StyleError(f"style.base must be one of {sorted(SEABORN_BASES)}")
    if "legend_loc" in style and style["legend_loc"] not in LEGEND_LOCS:
        raise StyleError(f"style.legend_loc must be one of {sorted(LEGEND_LOCS)}")
    for k in ("xscale", "yscale"):
        if k in style and style[k] not in ("linear", "log", "symlog", "logit"):
            raise StyleError(f"style.{k} must be linear, log, symlog or logit")
    for k in ("xlim", "ylim"):
        v = style.get(k)
        if v is not None and (not isinstance(v, list) or len(v) != 2 or not all(x is None or isinstance(x, (int, float)) for x in v)):
            raise StyleError(f"style.{k} must be [min, max] (numbers or null)")
    for k in ("xticks", "yticks"):
        v = style.get(k)
        if v is not None and (not isinstance(v, list) or not all(isinstance(x, (int, float)) for x in v)):
            raise StyleError(f"style.{k} must be a list of numbers")
    if "grid" in style and style["grid"] not in (True, False, "x", "y", "both"):
        raise StyleError("style.grid must be true, false, 'x' or 'y'")
    if "spines" in style:
        s = style["spines"]
        if not (s in ("all", "none") or (isinstance(s, list) and set(s) <= set(SPINES))):
            raise StyleError("style.spines must be 'all', 'none' or a list of left/bottom/top/right")
    if "tick_direction" in style and style["tick_direction"] not in ("in", "out", "inout"):
        raise StyleError("style.tick_direction must be in, out or inout")
    if "colors" in style:
        c = style["colors"]
        if not isinstance(c, dict) or not all(is_color(v) for v in c.values()):
            raise StyleError("style.colors must map names (up, down, ns, points, fit, threshold) to colours")
    if "group_colors" in style:
        c = style["group_colors"]
        if not isinstance(c, dict) or not all(is_color(v) for v in c.values()):
            bad = {k: v for k, v in (c or {}).items() if not is_color(v)} if isinstance(c, dict) else c
            raise StyleError(f"style.group_colors must map group values to colours; not colours: {bad}")
    for k in ("cmap", "diverging_cmap"):
        if k in style:
            _check_cmap(style[k])
    if "font_family" in style:
        f = style["font_family"]
        if not (isinstance(f, str) or (isinstance(f, list) and all(isinstance(x, str) for x in f))):
            raise StyleError("style.font_family must be a font name or a list of names")
    if "rc" in style:
        _check_rc(style["rc"])
    if "theme" in style and not allow_theme:
        raise StyleError("style.theme is not allowed here")


def _check_cmap(name: Any) -> None:
    import matplotlib

    if not isinstance(name, str):
        raise StyleError("colour maps are given by name, e.g. 'viridis'")
    try:
        matplotlib.colormaps[name]
    except KeyError:
        try:
            import seaborn as sns

            sns.color_palette(name, as_cmap=True)
        except Exception:
            raise StyleError(f"Unknown colour map '{name}'. Colour-blind-safe choices: {CVD_SAFE_CMAPS}") from None


def _check_rc(rc: Any) -> None:
    import matplotlib

    if not isinstance(rc, dict):
        raise StyleError("style.rc must be an object of matplotlib rcParams")
    probe = matplotlib.RcParams()
    for k, v in rc.items():
        if k not in matplotlib.rcParams:
            raise StyleError(f"style.rc: '{k}' is not a matplotlib rcParam")
        if RC_BLOCKED.search(k):
            raise StyleError(f"style.rc: '{k}' can't be set from a figure style")
        try:
            dict.__setitem__(probe, k, matplotlib.rcsetup._validators[k](v))
        except Exception as e:
            raise StyleError(f"style.rc['{k}'] = {v!r} is invalid: {e}") from None


# --------------------------------------------------------------------------- resolution
_UNIT = re.compile(r"^\s*([0-9]*\.?[0-9]+)\s*(mm|cm|in|pt|px)?\s*$")


def _length_in(key: str, v: Any, journal: str | None) -> float:
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    if isinstance(v, str):
        name = v.strip().lower().replace("1.5", "onehalf").replace("one_half", "onehalf").replace("full", "double")
        if name in ("single", "onehalf", "double"):
            widths = JOURNALS[journal]["widths_in"] if journal else {}
            if name not in widths:
                raise StyleError(
                    f"style.{key} = '{v}' needs a journal with that column width"
                    + (f"; {journal} sizes: {sorted(widths) or 'none'}" if journal else " (set style.journal)")
                )
            return round(widths[name], 4)
        m = _UNIT.match(v)
        if m:
            n, unit = float(m.group(1)), m.group(2) or "in"
            return round(n / {"in": 1, "mm": 25.4, "cm": 2.54, "pt": 72, "px": 100}[unit], 4)
    raise StyleError(f"style.{key}: can't read {v!r}; use inches (3.5), '89mm', '8.9cm', '3.5in' or single/double")


def _palette(v: Any) -> tuple[list[str], str]:
    if isinstance(v, str):
        hit = lookup_palette(v)
        if hit:
            return [to_hex(c) for c in hit[1]["colors"]], hit[0]
        try:
            import seaborn as sns

            return [to_hex(c) for c in sns.color_palette(v, 10)], v
        except Exception:
            raise StyleError(f"Unknown palette '{v}'. Built in: {sorted(PALETTES)}; or give a list of colours.") from None
    if isinstance(v, list) and v:
        bad = [c for c in v if not is_color(c)]
        if bad:
            raise StyleError(f"Not colours: {bad}")
        return [to_hex(c) for c in v], "custom"
    raise StyleError("style.palette must be a name, a list of colours or a {group: colour} mapping")


def resolve_style(layers: list[dict[str, Any] | None], themes: ThemeStore | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    """Merge style layers into one resolved style. Returns (style, info for provenance)."""
    merged: dict[str, Any] = {}
    info: dict[str, Any] = {"journal": None, "themes": [], "palette": None}

    def apply(layer: dict[str, Any] | None, depth: int, origin: str) -> None:
        if not layer:
            return
        if depth > 5:
            raise StyleError("Themes refer to each other too deeply (or in a loop).")
        layer = dict(layer)
        # back-compat: early harness.yaml files used `theme` for the seaborn base style
        if layer.get("theme") in SEABORN_BASES and not (themes and themes.get(layer["theme"])):
            layer["base"] = layer.pop("theme")
        validate_style(layer)
        if isinstance(layer.get("palette"), dict):
            layer["group_colors"] = {**layer.get("group_colors", {}), **layer.pop("palette")}
            validate_style({"group_colors": layer["group_colors"]})
        if layer.get("journal"):
            hit = lookup_journal(str(layer["journal"]))
            if not hit:
                raise StyleError(f"Unknown journal '{layer['journal']}'. Presets: {sorted(JOURNALS)}")
            info["journal"] = hit[0]
            merged["journal"] = hit[0]
            _merge(merged, hit[1]["style"])
        if layer.get("theme"):
            t = themes.get(layer["theme"]) if themes else None
            if t is None:
                names = sorted(themes.all()) if themes else []
                raise StyleError(f"No saved theme '{layer['theme']}'. Saved themes: {names or 'none yet (save_theme)'}")
            info["themes"].append({"name": t.name, "source": t.source, "sha256": t.sha256, "via": origin})
            apply(t.style, depth + 1, f"theme:{t.name}")
        _merge(merged, {k: v for k, v in layer.items() if k not in ("journal", "theme")})

    for i, layer in enumerate(layers):
        apply(layer, 0, ["config", "figure"][min(i, 1)])

    out = {k: v for k, v in merged.items() if v is not None}
    pal, name = _palette(out.get("palette", "okabe_ito"))
    out["palette"], out["palette_name"] = pal, name
    info["palette"] = name
    if out.get("group_colors"):
        out["group_colors"] = {str(k): to_hex(v) for k, v in out["group_colors"].items()}
    if out.get("colors"):
        out["colors"] = {str(k): to_hex(v) for k, v in out["colors"].items()}
    for k in ("width", "height"):
        if k in out:
            out[k] = _length_in(k, out[k], out.get("journal"))
    if out.get("dpi") is not None:
        out["dpi"] = int(out["dpi"])
        if not 50 <= out["dpi"] <= 2400:
            raise StyleError("style.dpi must be between 50 and 2400")
    if isinstance(out.get("font_family"), str):
        out["font_family"] = [out["font_family"]]
    if out.get("journal"):
        j = JOURNALS[out["journal"]]
        if "width" not in out and "single" in j["widths_in"]:
            out["width"] = round(j["widths_in"]["single"], 4)
    for k in ("width", "height"):
        if k in out and not 0.5 <= out[k] <= 40:
            raise StyleError(f"style.{k} must be between 0.5 and 40 inches")
    return out, info


def _merge(into: dict[str, Any], layer: dict[str, Any]) -> None:
    for k, v in layer.items():
        if k in ("colors", "group_colors", "rc") and isinstance(v, dict):
            into[k] = {**into.get(k, {}), **v}
        else:
            into[k] = v


def catalog(themes: ThemeStore | None) -> dict[str, Any]:
    """Everything list_styles shows."""
    return {
        "how_to_use": (
            "Pass `style` to make_plot / make_custom_plot / restyle_plot, e.g. {\"journal\": \"nature\", "
            "\"width\": \"double\"} or {\"palette\": \"tol_bright\", \"font_size\": 9, \"legend_loc\": \"top\"}. "
            "Later keys override journal and theme values. Save a combination with save_theme and reuse it "
            "with {\"theme\": \"name\"}. Anything not covered here: style.rc (raw matplotlib settings) or "
            "tweak_code (code run on the finished figure)."
        ),
        "journals": {k: {"notes": v["notes"], "column_widths_mm": {w: round(x * 25.4) for w, x in v["widths_in"].items()},
                         "defaults": v["style"]} for k, v in JOURNALS.items()},
        "palettes": {k: {"colors": v["colors"], "colorblind_safe": v["cvd_safe"], "source": v["source"]}
                     for k, v in PALETTES.items()},
        "also_accepted_palettes": "any matplotlib/seaborn palette name (e.g. Set2, tab20, husl), a list of colours, or {group: colour}",
        "colorblind_safe_colormaps": CVD_SAFE_CMAPS,
        "themes": {n: {"description": t.description, "scope": t.scope, "style": t.style}
                   for n, t in (themes.all() if themes else {}).items()},
        "style_keys": STYLE_KEYS,
    }
