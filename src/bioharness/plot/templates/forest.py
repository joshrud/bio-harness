from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Forest plot: one row per term/subgroup/study with a point estimate and 95% CI, a reference line (1 for "
    "ratios, 0 for differences) and the numbers printed on the right. Use it on results tables such as "
    "results.<name>_cox (hazard ratios), regression odds ratios, subgroup analyses or meta-analyses."
)
PARAMS = {
    "label": "required: row label column (term, subgroup)",
    "estimate": "required: point estimate column (e.g. hazard_ratio)",
    "ci_low": "required: lower CI column",
    "ci_high": "required: upper CI column",
    "p": "optional: p-value column, printed next to each row",
    "group": "optional: section column (rows grouped under headers)",
    "log_scale": "log x axis (default: true when the reference is 1)",
    "reference": "reference line (default 1 if all estimates > 0 and the column looks like a ratio, else 0)",
    "favours": "optional [left text, right text], e.g. ['Favours drug', 'Favours placebo']",
    "title / xlabel": "optional labels",
}


def plot(df, p, palette):
    lab, est, lo, hi = p["label"], p["estimate"], p["ci_low"], p["ci_high"]
    require(df, lab, est, lo, hi, p.get("p"), p.get("group"))
    summary = {"template": "forest"}
    df = drop_na(df, [lab, est, lo, hi], summary).reset_index(drop=True)
    ratio = (df[est] > 0).all() and any(k in est.lower() for k in ("ratio", "hr", "or", "rr", "exp"))
    ref = p.get("reference", 1.0 if ratio else 0.0)
    logx = p.get("log_scale", ref == 1.0 and (df[lo] > 0).all())
    rows, ylabels, header_idx = [], [], []
    if p.get("group"):
        for g in ordered(df[p["group"]]):
            header_idx.append(len(ylabels))
            ylabels.append(str(g))
            rows.append(None)
            for i in df.index[df[p["group"]] == g]:
                ylabels.append("   " + str(df.loc[i, lab]))
                rows.append(i)
    else:
        rows = list(df.index)
        ylabels = [str(x) for x in df[lab]]
    n = len(rows)
    fig, ax = plt.subplots(figsize=fig_size(7, 0.9 + 0.32 * n))
    y = np.arange(n)[::-1]
    c = palette[0]
    for yy, i in zip(y, rows):
        if i is None:
            continue
        ax.plot([df.loc[i, lo], df.loc[i, hi]], [yy, yy], color=c, lw=1.4)
        ax.plot(df.loc[i, est], yy, "s", color=c, ms=6)
    ax.axvline(ref, color="0.4", lw=0.8, ls="--")
    if logx:
        ax.set_xscale("log")
    ax.set_yticks(y)
    ax.set_yticklabels(ylabels)
    for k in header_idx:
        ax.get_yticklabels()[k].set_fontweight("bold")
    ax.set_ylim(-0.7, n - 0.3)
    ax.spines["left"].set_visible(False)
    ax.tick_params(left=False)
    trans = ax.get_yaxis_transform()
    for yy, i in zip(y, rows):
        if i is None:
            continue
        txt = f"{df.loc[i, est]:.2f} ({df.loc[i, lo]:.2f}-{df.loc[i, hi]:.2f})"
        if p.get("p"):
            txt += f"   {fmt_p(df.loc[i, p['p']])}"
        ax.text(1.02, yy, txt, transform=trans, va="center", fontsize=8)
    ax.text(1.02, n - 0.3, "Estimate (95% CI)" + ("   p" if p.get("p") else ""), transform=trans, fontsize=8,
            fontweight="bold", va="bottom")
    fav = p.get("favours")
    if fav and len(fav) == 2:
        ax.text(0.25, -0.16, f"← {fav[0]}", transform=ax.transAxes, ha="center", fontsize=8)
        ax.text(0.75, -0.16, f"{fav[1]} →", transform=ax.transAxes, ha="center", fontsize=8)
    ax.set_xlabel(p.get("xlabel") or est)
    summary["rows"] = len(df)
    summary["reference"] = ref
    if p.get("title"):
        ax.set_title(p["title"])
    fig.tight_layout()
    return fig, summary
