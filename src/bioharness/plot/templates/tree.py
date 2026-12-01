from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Phylogenetic / clustering tree (rectangular) from a Newick file read as a table (node_id, parent_id, name, "
    "branch_length), with tips optionally coloured by a metadata column joined in SQL."
)
PARAMS = {
    "node": "node id column (default node_id)",
    "parent": "parent id column (default parent_id)",
    "length": "branch length column (default branch_length; missing = 1)",
    "name": "tip label column (default name)",
    "color": "optional: column to colour tip labels/points by",
    "title": "optional",
}


def plot(df, p, palette):
    nid, par, ln, nm = p.get("node", "node_id"), p.get("parent", "parent_id"), p.get("length", "branch_length"), p.get("name", "name")
    col = p.get("color")
    require(df, nid, par, nm, col)
    summary = {"template": "tree"}
    df = df.copy()
    kids = {}
    for r in df.itertuples(index=False):
        pr = getattr(r, par)
        if pd.notna(pr):
            kids.setdefault(int(pr), []).append(int(getattr(r, nid)))
    root = int(df.loc[df[par].isna(), nid].iloc[0])
    blen = {int(r[nid]): (r[ln] if ln in df.columns and pd.notna(r[ln]) else 1.0) for _, r in df.iterrows()}
    xpos, ypos, tips = {}, {}, []

    def walk(n, x):
        xpos[n] = x
        ch = kids.get(n, [])
        if not ch:
            ypos[n] = len(tips)
            tips.append(n)
            return
        for c in ch:
            walk(c, x + blen[c])
        ypos[n] = np.mean([ypos[c] for c in ch])

    import sys

    sys.setrecursionlimit(max(10000, 3 * len(df)))
    walk(root, 0.0)
    fig, ax = plt.subplots(figsize=fig_size(6.5, max(3, 0.22 * len(tips) + 1)))
    for n, ch in kids.items():
        ys = [ypos[c] for c in ch]
        ax.plot([xpos[n], xpos[n]], [min(ys), max(ys)], color="0.2", lw=0.9)
        for c in ch:
            ax.plot([xpos[n], xpos[c]], [ypos[c], ypos[c]], color="0.2", lw=0.9)
    rows = df.set_index(nid)
    if col:
        levels = ordered(rows.loc[tips, col].astype(str))
        cmap = dict(zip(levels, colors_for(levels, palette)))
        for lv in levels:
            ax.scatter([], [], color=cmap[lv], label=lv)
        place_legend(ax, title=col)
    xmax = max(xpos.values())
    for t in tips:
        c = cmap[str(rows.loc[t, col])] if col else "0.1"
        ax.plot(xpos[t], ypos[t], "o", color=c, ms=4)
        ax.text(xpos[t] + xmax * 0.01, ypos[t], str(rows.loc[t, nm]), va="center", fontsize=7, color=c)
    ax.set_xlim(-xmax * 0.02, xmax * 1.25)
    ax.set_yticks([])
    for s in ("left", "top", "right"):
        ax.spines[s].set_visible(False)
    ax.set_xlabel(p.get("xlabel") or "Branch length")
    summary["tips"] = len(tips)
    if p.get("title"):
        ax.set_title(p["title"])
    fig.tight_layout()
    return fig, summary
