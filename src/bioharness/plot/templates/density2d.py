from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Two-marker density plot for flow/mass cytometry (or any large scatter): hexbin density of events, log or "
    "arcsinh axes, optional quadrant gate with the % of events in each quadrant; one panel per sample/group."
)
PARAMS = {
    "x": "required: x channel/marker column",
    "y": "required: y channel/marker column",
    "facet": "optional: one panel per value (sample, condition)",
    "transform": "none | log | arcsinh (default arcsinh with cofactor 150 for raw fluorescence > 1000, else none)",
    "cofactor": "arcsinh cofactor (default 150; 5 for CyTOF)",
    "gate_x / gate_y": "optional quadrant thresholds in the data's own (raw) units, e.g. 1000; drawn on the transformed axes",
    "title": "optional",
}


def plot(df, p, palette):
    x, y, fc = p["x"], p["y"], p.get("facet")
    require(df, x, y, fc)
    summary = {"template": "density2d"}
    df = drop_na(df, [x, y], summary).copy()
    tr = p.get("transform")
    if tr is None:
        tr = "arcsinh" if max(df[x].abs().quantile(0.99), df[y].abs().quantile(0.99)) > 1000 else "none"
    cof = float(p.get("cofactor", 150))
    for c in (x, y):
        if tr == "arcsinh":
            df[c] = np.arcsinh(df[c] / cof)
        elif tr == "log":
            df[c] = np.log10(df[c].clip(lower=1))
    summary["transform"] = tr if tr != "arcsinh" else f"arcsinh (cofactor {cof:g})"
    panels = ordered(df[fc]) if fc else [None]
    k = len(panels)
    ncol = min(k, 4)
    nrow = int(np.ceil(k / ncol))
    fig, axes = plt.subplots(nrow, ncol, figsize=fig_size(3.6 * ncol, 3.4 * nrow), squeeze=False, sharex=True, sharey=True)
    def _fwd(v):
        if v is None:
            return None
        v = float(v)
        return float(np.arcsinh(v / cof)) if tr == "arcsinh" else float(np.log10(max(v, 1))) if tr == "log" else v

    gx, gy = _fwd(p.get("gate_x")), _fwd(p.get("gate_y"))
    if gx is not None and gy is not None:
        summary["gates_raw"] = [p.get("gate_x"), p.get("gate_y")]
    for i, pan in enumerate(panels):
        ax = axes[i // ncol][i % ncol]
        d = df if pan is None else df[df[fc] == pan]
        ax.hexbin(d[x], d[y], gridsize=70, bins="log", cmap="viridis", mincnt=1)
        if pan is not None:
            ax.set_title(f"{pan} (n={len(d):,})", fontsize=9)
        if gx is not None and gy is not None:
            ax.axvline(float(gx), color="#D55E00", lw=0.8)
            ax.axhline(float(gy), color="#D55E00", lw=0.8)
            q = {"x-y+": ((d[x] < gx) & (d[y] >= gy)).mean(), "x+y+": ((d[x] >= gx) & (d[y] >= gy)).mean(),
                 "x-y-": ((d[x] < gx) & (d[y] < gy)).mean(), "x+y-": ((d[x] >= gx) & (d[y] < gy)).mean()}
            for key, (tx, ty, ha, va) in {"x-y+": (0.03, 0.97, "left", "top"), "x+y+": (0.97, 0.97, "right", "top"),
                                         "x-y-": (0.03, 0.03, "left", "bottom"), "x+y-": (0.97, 0.03, "right", "bottom")}.items():
                ax.text(tx, ty, f"{100 * q[key]:.1f}%", transform=ax.transAxes, ha=ha, va=va, fontsize=8)
            summary.setdefault("quadrants_pct", {})[str(pan)] = {k_: round(100 * float(v_), 2) for k_, v_ in q.items()}
        ax.set_xlabel(x if i // ncol == nrow - 1 else "")
        ax.set_ylabel(y if i % ncol == 0 else "")
    for j in range(k, nrow * ncol):
        axes[j // ncol][j % ncol].axis("off")
    summary["events"] = int(len(df))
    if p.get("title"):
        fig.suptitle(p["title"])
    fig.tight_layout()
    return fig, summary
