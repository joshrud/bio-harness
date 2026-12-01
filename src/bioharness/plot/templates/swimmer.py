from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Swimmer plot: one horizontal bar per subject showing time on study/treatment, coloured by arm or cohort, "
    "with optional event markers (response, progression, death) and an arrow for subjects still ongoing."
)
PARAMS = {
    "id": "required: subject id column",
    "end": "required: time on treatment / follow-up column",
    "color_by": "optional: arm/cohort column",
    "ongoing": "optional: boolean column; true draws an arrow at the end of the bar",
    "event_time": "optional: time of an event per row (long format: several rows per subject allowed)",
    "event_type": "optional: label of the event (e.g. CR, PR, PD, Death)",
    "time_unit": "axis label unit",
    "title": "optional",
}


def plot(df, p, palette):
    sid, end, cb = p["id"], p["end"], p.get("color_by")
    et, ety, og = p.get("event_time"), p.get("event_type"), p.get("ongoing")
    require(df, sid, end, cb, et, ety, og)
    summary = {"template": "swimmer"}
    df = drop_na(df, [sid, end], summary)
    subj = df.groupby(sid, as_index=False).agg({end: "max", **({cb: "first"} if cb else {}), **({og: "max"} if og else {})})
    subj = subj.sort_values(end).reset_index(drop=True)
    pos = {s: i for i, s in enumerate(subj[sid])}
    fig, ax = plt.subplots(figsize=fig_size(7, max(3, 0.22 * len(subj) + 1.2)))
    if cb:
        levels = ordered(subj[cb].astype(str))
        cmap = dict(zip(levels, colors_for(levels, palette)))
    for _, r in subj.iterrows():
        c = cmap[str(r[cb])] if cb else palette[0]
        ax.barh(pos[r[sid]], r[end], color=c, height=0.65, label=str(r[cb]) if cb else None)
        if og and bool(r[og]):
            ax.annotate("", xy=(r[end] + subj[end].max() * 0.04, pos[r[sid]]), xytext=(r[end], pos[r[sid]]),
                        arrowprops=dict(arrowstyle="->", lw=1.0, color="0.2"))
    if et and ety:
        ev = df.dropna(subset=[et, ety])
        kinds = ordered(ev[ety].astype(str))
        marks = ["o", "s", "^", "X", "D", "v", "P", "*"]
        for k, m in zip(kinds, marks * 3):
            e = ev[ev[ety].astype(str) == k]
            ax.scatter(e[et], e[sid].map(pos), marker=m, s=point_area(30), color="0.1", zorder=3, label=k)
        summary["events"] = {k: int((ev[ety].astype(str) == k).sum()) for k in kinds}
    ax.set_yticks(range(len(subj)))
    ax.set_yticklabels(subj[sid].astype(str), fontsize=7)
    unit = p.get("time_unit")
    ax.set_xlabel(p.get("xlabel") or (f"Time ({unit})" if unit else end))
    h, lab = ax.get_legend_handles_labels()
    uniq = dict(zip(lab, h))
    place_legend(ax, handles=list(uniq.values()), labels=list(uniq.keys()))
    summary["subjects"] = int(len(subj))
    if p.get("title"):
        ax.set_title(p["title"])
    fig.tight_layout()
    return fig, summary
