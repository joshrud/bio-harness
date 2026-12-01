from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "QQ plot of p-values (observed vs expected -log10 p under the null) with a 95% band and the genomic "
    "inflation factor lambda. Checks whether a GWAS, DE or screen's p-values are inflated."
)
PARAMS = {"p": "required: p-value column", "group": "optional: one series per group", "title": "optional"}


def plot(df, p, palette):
    from scipy import stats

    pv, grp = p["p"], p.get("group")
    require(df, pv, grp)
    summary = {"template": "qq"}
    df = drop_na(df, [pv, grp], summary)
    df = df[(df[pv] > 0) & (df[pv] <= 1)]
    fig, ax = plt.subplots(figsize=fig_size(4.8, 4.8))
    levels = ordered(df[grp]) if grp else ["all"]
    lam = {}
    mx = 0
    for lv, c in zip(levels, colors_for(levels, palette)):
        x = np.sort(df[pv] if not grp else df.loc[df[grp] == lv, pv])
        n = len(x)
        e = -np.log10((np.arange(1, n + 1) - 0.5) / n)
        o = -np.log10(x)
        lam[str(lv)] = round(float(np.median(stats.chi2.isf(x, 1)) / stats.chi2.ppf(0.5, 1)), 3)
        ax.scatter(e, o, s=point_area(6), c=c, lw=0, label=f"{lv} (λ = {lam[str(lv)]})" if grp else None,
                   rasterized=n > 20000)
        if lv == levels[0]:
            k = np.arange(1, n + 1)
            ax.fill_between(e, -np.log10(stats.beta.ppf(0.975, k, n - k + 1)),
                            -np.log10(stats.beta.ppf(0.025, k, n - k + 1)), color="0.85", lw=0)
        mx = max(mx, e.max(), o.max())
    ax.plot([0, mx], [0, mx], color="0.3", lw=0.8)
    ax.set_xlabel(p.get("xlabel") or "Expected -log10(p)")
    ax.set_ylabel(p.get("ylabel") or "Observed -log10(p)")
    if grp:
        place_legend(ax, default="upper left")
    else:
        ax.text(0.05, 0.92, f"λ = {lam['all']}", transform=ax.transAxes)
    summary["lambda_gc"] = lam
    if p.get("title"):
        ax.set_title(p["title"])
    fig.tight_layout()
    return fig, summary
