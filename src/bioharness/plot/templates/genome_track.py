from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Values along the genome: copy-number profiles (bin log2 ratios as points with segments as lines), gain/loss "
    "frequency across many tumours (gains up, losses down), GC content or other per-window scores along a "
    "bacterial genome with flagged regions (genomic islands), coverage, methylation. Chromosomes are laid end to "
    "end with alternating shading, or zoom into one region. Genes or loci can be marked by name."
)
PARAMS = {
    "y": "required: value column (log2 ratio, % gained, GC %, score)",
    "start": "required: position (or start) column in base pairs",
    "end": "optional: end column; with it each row is drawn as a horizontal segment (copy-number segments)",
    "chrom": "optional: chromosome column (needed for genome-wide plots)",
    "y2": "optional: second value drawn downwards as a mirror (e.g. pct_loss under pct_gain), as filled areas",
    "kind": "auto (default) | points | segments | area. auto: segments with end, area with y2, else points",
    "color": "optional: category column to colour by (e.g. call: gain/loss/neutral, or island yes/no)",
    "region": "optional zoom, e.g. 'chr17', 'chr17:30-45' (Mb) or '4.5-4.7' (Mb, single-chromosome data)",
    "mark": "optional list of loci to label: [{'label': 'ERBB2', 'chrom': '17', 'pos': 37850000}]",
    "highlight": "optional list of regions to shade: [{'chrom': '1', 'start': 1e6, 'end': 2e6, 'label': '...'}]",
    "hlines": "optional y values for dashed reference lines (default 0 for log2-like data)",
    "ylim": "optional [low, high]",
    "title / ylabel": "optional",
}

_ORDER = {str(i): i for i in range(1, 23)} | {"X": 23, "Y": 24, "M": 25, "MT": 25}


def _norm(c):
    c = str(c).replace("chr", "").replace("Chr", "")
    return {"23": "X", "24": "Y"}.get(c, c)


def _key(c):
    return (_ORDER.get(c, 26), c)


def plot(df, p, palette):
    y, st, en, ch, y2, col = p["y"], p["start"], p.get("end"), p.get("chrom"), p.get("y2"), p.get("color")
    require(df, y, st, en, ch, y2, col)
    summary = {"template": "genome_track"}
    df = drop_na(df, [y, st], summary).copy()
    for c in [y, st, en, y2]:
        if c:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=[y, st])
    if not ch:
        ch = "_chrom"
        df[ch] = "genome"
    df[ch] = df[ch].map(_norm)
    region = p.get("region")
    if region:
        r = str(region).replace(",", "")
        rc, _, rng = r.partition(":") if ":" in r else ((r, "", "") if not r[0].isdigit() or "-" not in r else ("", "", r))
        if rc:
            df = df[df[ch] == _norm(rc)]
        if rng:
            lo, hi = [float(x) * 1e6 for x in rng.replace("Mb", "").split("-")]
            stop = df[en] if en else df[st]
            df = df[(stop >= lo) & (df[st] <= hi)]
        if df.empty:
            raise SystemExit(f"No rows in region {region}")
    chroms = sorted(df[ch].unique(), key=_key)
    sizes = {c: float((df.loc[df[ch] == c, en] if en else df.loc[df[ch] == c, st]).max()) for c in chroms}
    offs, acc = {}, 0.0
    multi = len(chroms) > 1
    for c in chroms:
        offs[c] = acc if multi else 0.0
        acc += sizes[c] * 1.01
    df["_x0"] = df[st] + df[ch].map(offs)
    df["_x1"] = (df[en] if en else df[st]) + df[ch].map(offs)
    kind = p.get("kind", "auto")
    if kind == "auto":
        kind = "area" if y2 else ("segments" if en else "points")
    fig, ax = plt.subplots(figsize=fig_size(11 if multi else 8, 3.6))
    if multi:
        for i, c in enumerate(chroms):
            if i % 2:
                ax.axvspan(offs[c], offs[c] + sizes[c], color="0.94", lw=0, zorder=0)
        ax.set_xticks([offs[c] + sizes[c] / 2 for c in chroms])
        ax.set_xticklabels([c for c in chroms], fontsize=7)
        ax.set_xlabel("chromosome")
        ax.set_xlim(0, acc)
    else:
        scale = 1e6 if sizes[chroms[0]] > 2e6 or region else 1e3
        ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v / scale:g}"))
        ax.set_xlabel(f"{'chr' + chroms[0] if chroms[0] not in ('genome',) else 'position'} ({'Mb' if scale == 1e6 else 'kb'})")
    levels = ordered(df[col].astype(str)) if col else None
    default_cols = {"gain": "#D55E00", "amplification": "#9E1B00", "loss": "#0072B2", "deep deletion": "#002E5C",
                    "neutral": "#999999", "yes": "#D55E00", "no": "#999999", "True": "#D55E00", "False": "#999999",
                    "island": "#D55E00", "background": "#999999"}
    if levels:
        auto = colors_for(levels, palette)
        cmap = {lv: (default_cols.get(lv) if lv in default_cols and not (STYLE_STATE.get("group_colors") or {}).get(lv)
                     else c) for lv, c in zip(levels, auto)}
        STYLE_STATE["colors_used"].update(cmap)
    if kind == "area":
        w = (df["_x1"] - df["_x0"]).clip(lower=1)
        ax.bar(df["_x0"], df[y], width=w, align="edge", color=color("up", "#D55E00"), lw=0, label=y)
        if y2:
            ax.bar(df["_x0"], -df[y2], width=w, align="edge", color=color("down", "#0072B2"), lw=0, label=y2)
        ax.axhline(0, color="0.3", lw=0.6)
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{abs(v):g}"))
        place_legend(ax, default="upper right")
    elif kind == "segments":
        n = len(df)
        lw = 2.5 if n < 3000 else 1.2
        if levels:
            for lv in levels:
                d = df[df[col].astype(str) == lv]
                ax.hlines(d[y], d["_x0"], d["_x1"], color=cmap[lv], lw=lw, label=lv, alpha=0.9 if n < 3000 else 0.4)
            place_legend(ax, title=col)
        else:
            ax.hlines(df[y], df["_x0"], df["_x1"], color=palette[0], lw=lw, alpha=0.9 if n < 3000 else 0.4)
    else:
        n = len(df)
        sz = point_area(max(1.0, min(14, 20000 / max(n, 1))))
        if levels:
            for lv in levels:
                d = df[df[col].astype(str) == lv]
                ax.scatter((d["_x0"] + d["_x1"]) / 2, d[y], s=sz, color=cmap[lv], lw=0, label=lv,
                           rasterized=n > 5000, zorder=3 if lv not in ("neutral", "no", "False", "background") else 2)
            place_legend(ax, title=col)
        else:
            ax.scatter((df["_x0"] + df["_x1"]) / 2, df[y], s=sz, color=palette[0], lw=0, rasterized=n > 5000)
    hl = p.get("hlines")
    if hl is None and kind != "area" and df[y].min() < 0 < df[y].max():
        hl = [0]
    for v in as_list_(hl):
        ax.axhline(float(v), color="0.4", lw=0.7, ls="--", zorder=1)
    for h in p.get("highlight") or []:
        c = _norm(h.get("chrom", chroms[0]))
        if c in offs:
            ax.axvspan(offs[c] + float(h["start"]), offs[c] + float(h["end"]), color="#E69F00", alpha=0.2, lw=0)
            if h.get("label"):
                ax.text(offs[c] + float(h["start"]), ax.get_ylim()[1], h["label"], fontsize=7, va="top", rotation=90)
    marked = []
    for m in p.get("mark") or []:
        c = _norm(m.get("chrom", chroms[0]))
        if c not in offs:
            continue
        x = offs[c] + float(m["pos"])
        ax.axvline(x, color="0.15", lw=0.7, ls=":")
        ax.annotate(m.get("label", ""), (x, 1.0), xycoords=("data", "axes fraction"), fontsize=8, ha="center",
                    va="bottom", fontweight="bold")
        marked.append(m.get("label"))
    if p.get("ylim"):
        ax.set_ylim(*p["ylim"])
    ax.set_ylabel(p.get("ylabel") or (f"{y} (up) / {y2} (down)" if y2 else y))
    summary.update({"rows_plotted": int(len(df)), "chromosomes": [str(c) for c in chroms], "kind": kind})
    if levels:
        summary["counts"] = {lv: int((df[col].astype(str) == lv).sum()) for lv in levels}
    if marked:
        summary["marked"] = marked
    return finish(fig, ax, {"title": p.get("title")}, summary)


def as_list_(v):
    if v is None:
        return []
    return list(v) if isinstance(v, (list, tuple)) else [v]
