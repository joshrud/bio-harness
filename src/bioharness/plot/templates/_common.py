# --- bio-harness common helpers (copied verbatim into every figure script) ---
import json
import logging
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import seaborn as sns  # noqa: E402

# Okabe-Ito: colour-blind-safe categorical palette
OKABE_ITO = ["#0072B2", "#E69F00", "#009E73", "#D55E00", "#CC79A7", "#56B4E9", "#F0E442", "#000000"]

# The resolved figure style (see STYLE below) and what the figure actually used.
STYLE_STATE = {}
CURRENT = {}


def apply_style(style):
    """Apply a resolved bio-harness style to matplotlib. Returns the categorical palette."""
    style = dict(style or {})
    STYLE_STATE.clear()
    STYLE_STATE.update(style)
    STYLE_STATE["colors_used"] = {}
    STYLE_STATE["warnings"] = []
    np.random.seed(int(style.get("seed", 0)))  # jitter / bootstrap CIs are reproducible
    sns.set_theme(context=style.get("context", "paper"), style=style.get("base", "ticks"),
                  font_scale=style.get("font_scale", 1.2))
    spines = style.get("spines", ["left", "bottom"])
    spines = {"all": ["left", "bottom", "top", "right"], "none": []}.get(spines, spines) if isinstance(spines, str) else spines
    rc = {
        "figure.dpi": 100,
        "savefig.dpi": style.get("dpi", 300),
        "pdf.fonttype": 42,  # editable text in Illustrator
        "ps.fonttype": 42,
        "svg.fonttype": "none",
        "svg.hashsalt": "bioharness",  # stable SVG ids -> byte-identical reruns
        "legend.frameon": bool(style.get("legend_frame", False)),
    }
    for s in ("left", "bottom", "top", "right"):
        rc[f"axes.spines.{s}"] = s in spines
    fs = style.get("font_size")
    if fs:
        rc.update({"font.size": fs, "axes.titlesize": fs + 1, "axes.labelsize": fs, "xtick.labelsize": fs - 1,
                   "ytick.labelsize": fs - 1, "legend.fontsize": fs - 1, "legend.title_fontsize": fs})
    for key, names in {"title_size": ["axes.titlesize", "figure.titlesize"], "label_size": ["axes.labelsize"],
                       "tick_size": ["xtick.labelsize", "ytick.labelsize"],
                       "legend_size": ["legend.fontsize", "legend.title_fontsize"]}.items():
        if style.get(key):
            rc.update({n: style[key] for n in names})
    if style.get("title_weight"):
        rc["axes.titleweight"] = style["title_weight"]
    if style.get("label_weight"):
        rc["axes.labelweight"] = style["label_weight"]
    if style.get("title_loc"):
        rc["axes.titlelocation"] = style["title_loc"]
    if style.get("font_family"):
        fam = list(style["font_family"])
        rc["font.family"] = "sans-serif"
        rc["font.sans-serif"] = fam + ["Arial", "Helvetica", "Liberation Sans", "DejaVu Sans"]
    if style.get("linewidth"):
        rc.update({"lines.linewidth": style["linewidth"], "patch.linewidth": style["linewidth"] * 0.75})
    if style.get("axes_linewidth"):
        w = style["axes_linewidth"]
        rc.update({"axes.linewidth": w, "xtick.major.width": w, "ytick.major.width": w,
                   "xtick.minor.width": w * 0.75, "ytick.minor.width": w * 0.75})
    if style.get("tick_length"):
        rc.update({"xtick.major.size": style["tick_length"], "ytick.major.size": style["tick_length"]})
    if style.get("tick_direction"):
        rc.update({"xtick.direction": style["tick_direction"], "ytick.direction": style["tick_direction"]})
    if "grid" in style:
        g = style["grid"]
        rc["axes.grid"] = bool(g)
        if g in ("x", "y", "both"):
            rc["axes.grid.axis"] = g
    if style.get("background"):
        rc.update({"figure.facecolor": style["background"], "axes.facecolor": style["background"],
                   "savefig.facecolor": style["background"]})
    if style.get("transparent"):
        rc["savefig.transparent"] = True
    if style.get("width") or style.get("height"):
        rc["figure.figsize"] = list(fig_size(6.4, 4.8))
    rc.update(style.get("rc") or {})
    plt.rcParams.update(rc)
    _check_font()
    return style.get("palette") or OKABE_ITO


FONT_PROBE = "Aa0-.,()%\u2212\u00b1\u03bc\u03c1"  # includes the minus sign, ±, μ, ρ used in labels


def _font_ok(path):
    """Some system fonts (e.g. macOS Helvetica.ttc) are found but fail to render in matplotlib,
    often only at small sizes. Lay out a test string at several sizes the way the Agg renderer does."""
    from matplotlib.backends.backend_agg import get_hinting_flag
    from matplotlib.font_manager import get_font

    try:
        font = get_font(path)
        for size in (3, 4, 5, 6, 7, 9, 12, 16):
            for dpi in (72, 100, 300):
                font.set_size(size, dpi)
                font.set_text(FONT_PROBE, 0.0, flags=get_hinting_flag())
        return True
    except Exception:
        return False


def _check_font():
    from matplotlib import font_manager

    logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
    wanted = STYLE_STATE.get("font_family")
    names = list(plt.rcParams["font.sans-serif"])
    while True:
        path = font_manager.findfont(font_manager.FontProperties(family=plt.rcParams["font.family"]),
                                     fallback_to_default=True)
        used = font_manager.FontProperties(fname=path).get_name()
        if _font_ok(path) or used not in names:
            break
        names = [n for n in names if n != used]  # skip a font matplotlib can't render and try the next one
        STYLE_STATE["warnings"].append(f"font {used!r} is installed but matplotlib can't render it; skipped")
        plt.rcParams["font.sans-serif"] = names
    STYLE_STATE["font_used"] = used
    if wanted and used not in wanted:
        STYLE_STATE["warnings"].append(
            f"font {wanted[0]!r} is not available here; text uses {used!r}. Install it or choose another font_family."
        )


def fig_size(w, h):
    """The template's default size (inches) unless the style sets width / height / aspect."""
    W, H, aspect = STYLE_STATE.get("width"), STYLE_STATE.get("height"), STYLE_STATE.get("aspect")
    if W and H:
        return (W, H)
    if W:
        return (W, W * (aspect or h / w))
    if H:
        return (H / (aspect or h / w), H)
    if aspect:
        return (w, w * aspect)
    return (w, h)


def colors_for(levels, palette=None):
    """One colour per level: style.group_colors first, then the palette in order (cycling if short)."""
    pal = list(palette or STYLE_STATE.get("palette") or OKABE_ITO)
    mapping = STYLE_STATE.get("group_colors") or {}
    taken = {c.upper() for c in mapping.values()}
    free = [c for c in pal if c.upper() not in taken] or pal
    out, i = [], 0
    for lv in levels:
        if str(lv) in mapping:
            out.append(mapping[str(lv)])
        else:
            out.append(free[i % len(free)])
            i += 1
    if i > len(free):
        STYLE_STATE["warnings"].append(f"{i} groups but only {len(free)} palette colours; colours repeat")
    STYLE_STATE["colors_used"].update({str(lv): c for lv, c in zip(levels, out)})
    return out


def color(name, default):
    """A named colour from style.colors (up, down, ns, points, fit, threshold)."""
    return (STYLE_STATE.get("colors") or {}).get(name, default)


def cmap_for(diverging):
    return STYLE_STATE.get("diverging_cmap" if diverging else "cmap") or ("RdBu_r" if diverging else "viridis")


def point_size(default):
    """Marker diameter in points (seaborn strip/swarm `size`, plt `markersize`)."""
    return STYLE_STATE.get("point_size") or default


def point_area(default):
    """Marker area in points^2 (scatter `s`)."""
    d = STYLE_STATE.get("point_size")
    return d * d if d else default


def point_alpha(default):
    a = STYLE_STATE.get("point_alpha")
    return default if a is None else a


def show_points(p, default=True):
    if "points" in p:
        return bool(p["points"])
    s = STYLE_STATE.get("show_points")
    return default if s is None else s


def place_legend(ax, title=None, default="right", handles=None, labels=None):
    """Draw (or redraw) the legend where style.legend_loc says; style.legend=false removes it."""
    if handles is None:
        old = ax.get_legend()
        if old is not None:
            handles, labels = old.legend_handles, [t.get_text() for t in old.get_texts()]
            if title is None:
                title = old.get_title().get_text() or None
        else:
            handles, labels = ax.get_legend_handles_labels()
    if ax.get_legend() is not None:
        ax.get_legend().remove()
    ax._bh_legend = True  # style already applied; style_axes won't move it again
    if STYLE_STATE.get("legend") is False or not handles:
        return None
    t = STYLE_STATE.get("legend_title", title)
    t = None if t is False else t
    loc = STYLE_STATE.get("legend_loc", default)
    ncol = int(STYLE_STATE.get("legend_ncol") or 0)
    kw = dict(title=t, frameon=bool(STYLE_STATE.get("legend_frame", False)))
    if loc == "right":
        kw.update(loc="upper left", bbox_to_anchor=(1.02, 1), borderaxespad=0, ncol=ncol or 1)
    elif loc == "top":
        kw.update(loc="lower center", bbox_to_anchor=(0.5, 1.02), borderaxespad=0, ncol=ncol or min(len(handles), 6))
    elif loc == "bottom":
        kw.update(loc="upper center", bbox_to_anchor=(0.5, -0.18), borderaxespad=0, ncol=ncol or min(len(handles), 6))
    else:
        kw.update(loc="best" if loc == "inside" else loc, ncol=ncol or 1)
    return ax.legend(handles, labels, **kw)


def style_axes(fig, ax, skip=()):
    """Axis-level style settings, applied after the template has drawn."""
    s = STYLE_STATE
    if "xscale" in s and "xscale" not in skip:
        ax.set_xscale(s["xscale"])
    if "yscale" in s and "yscale" not in skip:
        ax.set_yscale(s["yscale"])
    if s.get("xlim") and "xlim" not in skip:
        ax.set_xlim(*s["xlim"])
    if s.get("ylim") and "ylim" not in skip:
        ax.set_ylim(*s["ylim"])
    if s.get("xticks") is not None and "xticks" not in skip:
        ax.set_xticks(s["xticks"])
    if s.get("yticks") is not None and "yticks" not in skip:
        ax.set_yticks(s["yticks"])
    if s.get("xtick_rotation") is not None:
        r = s["xtick_rotation"]
        plt.setp(ax.get_xticklabels(), rotation=r, ha="right" if 0 < r < 90 else "center",
                 rotation_mode="anchor" if 0 < r < 90 else "default")
    if s.get("ytick_rotation") is not None:
        plt.setp(ax.get_yticklabels(), rotation=s["ytick_rotation"])
    if s.get("invert_x"):
        ax.invert_xaxis()
    if s.get("invert_y"):
        ax.invert_yaxis()
    if "legend" not in skip and ax.get_legend() is not None and not getattr(ax, "_bh_legend", False) and any(
        k in s for k in ("legend", "legend_loc", "legend_title", "legend_ncol", "legend_frame")
    ):
        place_legend(ax)


def panel_label(fig, ax, top=None):
    """Panel letter (style.panel_label) at the top left of the panel, level with the axes top."""
    s = STYLE_STATE
    if not s.get("panel_label"):
        return
    fig.canvas.draw()
    rend = fig.canvas.get_renderer()
    left = fig.transFigure.inverted().transform((ax.get_tightbbox(rend).x0, 0))[0]
    size = s.get("panel_label_size") or plt.rcParams["font.size"] + 2
    fig.text(left, (top or ax.get_position().y1) + 0.01, s["panel_label"], fontsize=size,
             fontweight=s.get("panel_label_weight", "bold"), va="bottom", ha="left")


def label_points(ax, xs, ys, texts, fontsize=None, max_shift_pt=60):
    """Label points, nudging labels apart so they don't overlap each other or the legend."""
    from matplotlib.transforms import Bbox

    if fontsize is None:  # a bit smaller than the text, but never below 5 pt (journal minimum)
        fontsize = max(5.0, round(plt.rcParams["font.size"] * 0.7, 1))
    anns = [ax.annotate(str(t), (x, y), xytext=(3, 3), textcoords="offset points", fontsize=fontsize,
                        arrowprops=dict(arrowstyle="-", lw=0.4, color="0.5", shrinkA=0, shrinkB=2))
            for x, y, t in zip(xs, ys, texts)]
    for a in anns:
        a.arrow_patch.set_visible(False)
    if len(anns) < 2:
        return anns
    fig = ax.figure
    fig.canvas.draw()
    rend = fig.canvas.get_renderer()
    px_per_pt = fig.dpi / 72.0
    leg = ax.get_legend()
    placed = [leg.get_window_extent(rend)] if leg is not None else []
    # Work in display pixels from each label's measured box; matplotlib only updates boxes on draw.
    for a in sorted(anns, key=lambda a: -a.xy[1]):
        bb = a.get_window_extent(rend)
        shift = 0.0
        for _ in range(60):
            cand = Bbox.from_extents(bb.x0, bb.y0 + shift, bb.x1, bb.y1 + shift).expanded(1.04, 1.1)
            hit = next((o for o in placed if cand.overlaps(o)), None)
            if hit is None:
                break
            shift += max(hit.y1 - cand.y0, 1.0)
        if shift / px_per_pt > max_shift_pt:
            shift = 0.0  # couldn't find room nearby; leave it next to its point
        if shift:
            a.set_position((3, 3 + shift / px_per_pt))
            a.arrow_patch.set_visible(True)
        placed.append(Bbox.from_extents(bb.x0, bb.y0 + shift, bb.x1, bb.y1 + shift))
    return anns


def require(df, *cols):
    missing = [c for c in cols if c and c not in df.columns]
    if missing:
        raise SystemExit(f"Columns not in data: {missing}. Available: {list(df.columns)}")


def drop_na(df, cols, summary):
    cols = [c for c in cols if c]
    before = len(df)
    out = df.dropna(subset=cols)
    if len(out) < before:
        summary.setdefault("warnings", []).append(f"dropped {before - len(out)} rows with missing {cols}")
    summary["rows_plotted"] = len(out)
    return out


def ordered(values, order=None):
    """Distinct values in the given order (matched as text), then any others; sorted when no order."""
    seen = list(pd.unique(values))
    if order:
        by_str = {str(v): v for v in seen}
        first = [by_str[str(o)] for o in order if str(o) in by_str]
        return first + [v for v in seen if v not in first]
    try:
        return sorted(seen)
    except TypeError:
        return seen


def headroom(ax, frac=0.12):
    """Extend the top of the y axis so text drawn at the top doesn't sit on the data."""
    lo, hi = ax.get_ylim()
    if ax.get_yscale() == "log" and lo > 0:
        ax.set_ylim(lo, hi * (hi / lo) ** frac)
    else:
        ax.set_ylim(lo, hi + (hi - lo) * frac)


def fmt_p(p):
    if p is None or (isinstance(p, float) and np.isnan(p)):
        return "p = n/a"
    return "p < 0.001" if p < 0.001 else f"p = {p:.3g}"


def finish(fig, ax, p, summary):
    if p.get("title"):
        ax.set_title(p["title"])
    if p.get("xlabel") is not None:
        ax.set_xlabel(p["xlabel"])
    if p.get("ylabel") is not None:
        ax.set_ylabel(p["ylabel"])
    style_axes(fig, ax)
    CURRENT["ax"] = ax
    fig.tight_layout()
    panel_label(fig, ax)
    return fig, summary


def save(fig, fmt):
    """Save without timestamps so a rerun produces byte-identical files."""
    meta = {"png": {"Software": None}, "svg": {"Date": None}, "pdf": {"CreationDate": None, "ModDate": None},
            "eps": {"CreationDate": None}}
    pil = {"tiff": {"compression": "tiff_lzw"}, "jpg": {"quality": 95}}
    kw = {"metadata": meta[fmt]} if fmt in meta else {}
    if fmt in pil:
        kw["pil_kwargs"] = pil[fmt]
    fig.savefig(f"figure.{fmt}", bbox_inches="tight", **kw)


def emit_summary(summary):
    style = {k: STYLE_STATE[k] for k in ("palette_name", "font_used") if STYLE_STATE.get(k)}
    if STYLE_STATE.get("colors_used"):
        style["colors_used"] = STYLE_STATE["colors_used"]
    if style:
        summary["style"] = style
    if STYLE_STATE.get("warnings"):
        summary.setdefault("warnings", []).extend(STYLE_STATE["warnings"])
    print("BIOHARNESS_SUMMARY " + json.dumps(summary, default=str))
    sys.stdout.flush()


# Minimal styling helpers (same names and signatures as the full plot-styling layer, which
# replaces them): templates call these so per-call and journal styles apply once it's in.
def fig_size(w, h):
    return (w, h)


def colors_for(levels, palette=None):
    pal = list(palette or OKABE_ITO)
    return [pal[i % len(pal)] for i in range(len(levels))]


def color(name, default):
    return default


def point_area(default):
    return default


def place_legend(ax, title=None, default="right", handles=None, labels=None):
    if handles is None:
        handles, labels = ax.get_legend_handles_labels()
    if ax.get_legend() is not None:
        ax.get_legend().remove()
    if not handles:
        return None
    if default == "right":
        return ax.legend(handles, labels, title=title, frameon=False, loc="upper left", bbox_to_anchor=(1.02, 1),
                         borderaxespad=0)
    return ax.legend(handles, labels, title=title, frameon=False, loc="best" if default == "inside" else default)


def headroom(ax, frac=0.12):
    lo, hi = ax.get_ylim()
    if ax.get_yscale() == "log" and lo > 0:
        ax.set_ylim(lo, hi * (hi / lo) ** frac)
    else:
        ax.set_ylim(lo, hi + (hi - lo) * frac)
