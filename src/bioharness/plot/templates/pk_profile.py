from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Concentration-time profiles: mean +/- SD per dose group (or one thin line per subject with `subject`), on a "
    "linear or log y axis. Concentrations of 0 / below quantification are left off the log axis."
)
PARAMS = {
    "time": "required: time column",
    "conc": "required: concentration column",
    "group": "optional: dose group / cohort column",
    "subject": "optional: subject column; draws individual profiles",
    "log_y": "log y axis (default true)",
    "show_mean": "with subject: also draw the group mean (default true)",
    "time_unit / conc_unit": "axis label units",
    "title": "optional",
}


def plot(df, p, palette):
    t, c, g, s = p["time"], p["conc"], p.get("group"), p.get("subject")
    require(df, t, c, g, s)
    summary = {"template": "pk_profile"}
    df = drop_na(df, [t, c, g], summary).copy()
    logy = p.get("log_y", True)
    if logy:
        nz = (df[c] <= 0).sum()
        if nz:
            summary.setdefault("warnings", []).append(f"{int(nz)} zero/BLQ concentrations not shown on the log axis")
    levels = ordered(df[g]) if g else ["all"]
    fig, ax = plt.subplots(figsize=fig_size(5.8, 4.2))
    for lv, col in zip(levels, colors_for(levels, palette)):
        sub = df if not g else df[df[g] == lv]
        if s:
            for _, ss in sub.groupby(s):
                ss = ss.sort_values(t)
                yy = ss[c].where(ss[c] > 0) if logy else ss[c]
                ax.plot(ss[t], yy, color=col, lw=0.6, alpha=0.45)
        if not s or p.get("show_mean", True):
            agg = sub.groupby(t)[c].agg(["mean", "std", "count"]).reset_index()
            ax.errorbar(agg[t], agg["mean"], yerr=agg["std"], color=col, marker="o", ms=4, lw=1.6, capsize=2,
                        label=f"{lv} (n={sub[s].nunique() if s else int(agg['count'].max())})")
    if logy:
        import matplotlib.ticker as mt

        ax.set_yscale("log")
        ax.yaxis.set_major_formatter(mt.FuncFormatter(lambda v, _: f"{v:g}"))
        ax.yaxis.set_minor_formatter(mt.FuncFormatter(lambda v, _: f"{v:g}" if f"{v:g}"[0] in "25" else ""))
    tu, cu = p.get("time_unit"), p.get("conc_unit")
    ax.set_xlabel(p.get("xlabel") or (f"Time ({tu})" if tu else t))
    ax.set_ylabel(p.get("ylabel") or (f"Concentration ({cu})" if cu else c))
    if g:
        place_legend(ax, title=g)
    return finish(fig, ax, {"title": p.get("title")}, summary)
