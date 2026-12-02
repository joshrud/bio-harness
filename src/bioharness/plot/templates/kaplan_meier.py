from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Kaplan-Meier survival curves by group with censoring ticks, optional 95% CI bands, a numbers-at-risk "
    "table under the plot, median survival per group and the log-rank p-value. One row per subject."
)
PARAMS = {
    "time": "required: follow-up time column",
    "event": "event column (1 = event, 0 = censored); or give censor",
    "censor": "censoring column (1 = censored), e.g. CNSR in ADTTE",
    "group": "optional: column to split curves by (e.g. arm)",
    "order": "optional list of group levels",
    "ci": "draw 95% confidence bands (default true)",
    "risk_table": "numbers at risk under the plot (default true)",
    "time_unit": "label for the x axis unit, e.g. 'months'",
    "breaks": "optional list of times for the x ticks and risk table",
    "title / xlabel / ylabel": "optional labels",
}


def _km(t, e):
    order = np.argsort(t, kind="stable")
    t, e = t[order], e[order]
    times = np.unique(t[e == 1])
    s, var, out = 1.0, 0.0, [(0.0, 1.0, 1.0, 1.0)]
    for u in times:
        n = (t >= u).sum()
        d = ((t == u) & (e == 1)).sum()
        s *= 1 - d / n
        var += d / (n * (n - d)) if n > d else 0
        se = np.sqrt(var)
        if 0 < s < 1:  # log-log CI
            z = 1.96 * se / np.log(s)
            lo, hi = s ** np.exp(-z), s ** np.exp(z)
        else:
            lo = hi = s
        out.append((u, s, lo, hi))
    return np.array(out)


def _logrank(t, e, g):
    levels = list(pd.unique(g))
    times = np.unique(t[e == 1])
    O = np.zeros(len(levels))
    E = np.zeros(len(levels))
    V = np.zeros((len(levels), len(levels)))
    for u in times:
        at = t >= u
        n = at.sum()
        d = ((t == u) & (e == 1)).sum()
        ni = np.array([(at & (g == lv)).sum() for lv in levels])
        di = np.array([((t == u) & (e == 1) & (g == lv)).sum() for lv in levels])
        O += di
        E += d * ni / n
        if n > 1:
            V += d * (n - d) / (n - 1) * (np.diag(ni / n) - np.outer(ni, ni) / n ** 2)
    k = len(levels) - 1
    diff = (O - E)[:k]
    try:
        chi = float(diff @ np.linalg.solve(V[:k, :k], diff))
    except np.linalg.LinAlgError:
        return None
    from scipy import stats

    return float(stats.chi2.sf(chi, k))


def plot(df, p, palette):
    t, grp = p["time"], p.get("group")
    ev = p.get("event") or p.get("censor")
    if not ev:
        raise SystemExit("Give `event` (1 = event) or `censor` (1 = censored).")
    require(df, t, ev, grp)
    summary = {"template": "kaplan_meier"}
    df = drop_na(df, [t, ev, grp], summary).copy()
    raw = df[ev]
    if (pd.api.types.is_object_dtype(raw) or pd.api.types.is_string_dtype(raw)):
        low = raw.astype(str).str.lower()
        e = low.isin(["1", "true", "yes", "event", "dead", "death", "died", "progressed", "deceased"]).astype(int)
    else:
        e = pd.to_numeric(raw, errors="coerce").fillna(0).astype(int)
    if p.get("censor") and not p.get("event"):
        e = 1 - e
    df["_E"] = e.to_numpy()
    df["_T"] = pd.to_numeric(df[t], errors="coerce")
    levels = ordered(df[grp], p.get("order")) if grp else ["All"]
    cols = colors_for(levels, palette)
    risk = p.get("risk_table", True)
    w, h = fig_size(6.5, 5.2 if risk else 4.5)
    fig = plt.figure(figsize=(w, h))
    if risk:
        gs = fig.add_gridspec(2, 1, height_ratios=[4, 0.7 + 0.28 * len(levels)], hspace=0.22)
        ax, axr = fig.add_subplot(gs[0]), fig.add_subplot(gs[1])
    else:
        ax, axr = fig.add_subplot(111), None
    tmax = df["_T"].max()
    if p.get("breaks"):
        breaks = list(p["breaks"])
    else:  # round steps (6, 12, 24 for months; 1, 2, 5, 10 otherwise) so the risk table reads naturally
        steps = [6, 12, 24, 48, 96] if (p.get("time_unit") or "").lower().startswith("month") else [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000]
        step = next((s for s in steps if tmax / s <= 7), steps[-1])
        if tmax / step < 3 and step == steps[0]:
            step = tmax / 5
        breaks = [round(b, 2) for b in np.arange(0, tmax + 1e-9, step)]
    meds = {}
    for lv, c in zip(levels, cols):
        sub = df if not grp else df[df[grp] == lv]
        tt, ee = sub["_T"].to_numpy(float), sub["_E"].to_numpy(int)
        k = _km(tt, ee)
        xs = np.append(k[:, 0], tt.max())
        ys = np.append(k[:, 1], k[-1, 1])
        lab = f"{lv} (n={len(sub)}, events={int(ee.sum())})"
        ax.step(xs, ys, where="post", color=c, lw=1.8, label=lab)
        if p.get("ci", True):
            ax.fill_between(np.append(k[:, 0], tt.max()), np.append(k[:, 2], k[-1, 2]),
                            np.append(k[:, 3], k[-1, 3]), step="post", color=c, alpha=0.15, lw=0)
        cens = tt[ee == 0]
        if len(cens):
            sv = np.array([k[k[:, 0] <= x, 1][-1] for x in cens])
            ax.plot(cens, sv, "|", color=c, ms=7, mew=1.2)
        below = k[k[:, 1] <= 0.5]
        meds[str(lv)] = float(below[0, 0]) if len(below) else None
    summary["median_survival"] = meds
    summary["n"] = {str(lv): int(((df[grp] == lv) if grp else df["_T"].notna()).sum()) for lv in levels}
    if grp and len(levels) > 1:
        pv = _logrank(df["_T"].to_numpy(float), df["_E"].to_numpy(int), df[grp].to_numpy())
        summary["logrank_p"] = pv
        ax.text(0.02, 0.04, f"log-rank {fmt_p(pv)}", transform=ax.transAxes, fontsize=9)
    ax.set_ylim(0, 1.03)
    ax.set_xlim(0, tmax * 1.02)
    ax.set_xticks(breaks)
    unit = p.get("time_unit")
    ax.set_ylabel(p.get("ylabel") or "Survival probability")
    if risk:
        ax.set_xticklabels([])
        ax.set_xlabel("")
        for i, (lv, c) in enumerate(zip(levels, cols)):
            sub = df if not grp else df[df[grp] == lv]
            for b in breaks:
                axr.text(b, len(levels) - 1 - i, str(int((sub["_T"] >= b).sum())), ha="center", va="center",
                         fontsize=8, color=c)
        axr.set_xlim(ax.get_xlim())
        axr.set_ylim(-0.6, len(levels) - 0.4)
        axr.set_yticks(range(len(levels)))
        axr.set_yticklabels([str(x) for x in levels][::-1], fontsize=8)
        axr.set_xticks(breaks)
        axr.tick_params(left=False)
        for s in ("top", "right", "left"):
            axr.spines[s].set_visible(False)
        axr.set_xlabel(p.get("xlabel") or (f"Time ({unit})" if unit else f"Time ({t})"))
        axr.set_title("Number at risk", fontsize=8, loc="left", pad=3)
    else:
        ax.set_xlabel(p.get("xlabel") or (f"Time ({unit})" if unit else f"Time ({t})"))
    place_legend(ax, title=None, default="upper right")
    if p.get("title"):
        ax.set_title(p["title"])
    summary["warnings"] = summary.get("warnings", [])
    return fig, summary
