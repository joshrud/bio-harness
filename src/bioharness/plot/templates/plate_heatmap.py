from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Plate heatmap: a 96/384/1536-well plate drawn as a grid coloured by a value, to spot edge effects, "
    "gradients, pipetting errors and outlier wells. Wells can be named 'B03' or given as row/column. One panel "
    "per plate with `plate`."
)
PARAMS = {
    "value": "required: numeric column",
    "well": "well id column like A01/B3 (or give row and col)",
    "row / col": "row letter and column number columns",
    "plate": "optional: one panel per plate",
    "annotate": "print values in wells (default true for 96-well)",
    "title": "optional",
}


def plot(df, p, palette):
    v, w, pl = p["value"], p.get("well"), p.get("plate")
    require(df, v, w, p.get("row"), p.get("col"), pl)
    summary = {"template": "plate_heatmap"}
    df = drop_na(df, [v], summary).copy()
    if w:
        m = df[w].astype(str).str.upper().str.extract(r"^([A-Z]{1,2})0*(\d+)$")
        df["_r"], df["_c"] = m[0], pd.to_numeric(m[1])
    else:
        df["_r"], df["_c"] = df[p["row"]].astype(str).str.upper(), pd.to_numeric(df[p["col"]])
    bad = df["_r"].isna() | df["_c"].isna()
    if bad.any():
        summary.setdefault("warnings", []).append(f"{int(bad.sum())} rows without a recognisable well id")
        df = df[~bad]
    df["_ri"] = df["_r"].map(lambda r: (ord(r[0]) - 65) if len(r) == 1 else 26 + ord(r[1]) - 65)
    nr, nc = df["_ri"].max() + 1, df["_c"].max()
    nr, nc = (8, 12) if nr <= 8 and nc <= 12 else (16, 24) if nr <= 16 and nc <= 24 else (32, 48)
    plates = ordered(df[pl]) if pl else [None]
    k = len(plates)
    ncol = min(k, 3)
    nrow = int(np.ceil(k / ncol))
    fig, axes = plt.subplots(nrow, ncol, figsize=fig_size(4.8 * ncol, 3.4 * nrow), squeeze=False)
    vmin, vmax = df[v].quantile(0.01), df[v].quantile(0.99)
    for i, plate in enumerate(plates):
        ax = axes[i // ncol][i % ncol]
        d = df if plate is None else df[df[pl] == plate]
        M = np.full((nr, nc), np.nan)
        for _, r in d.iterrows():
            M[int(r["_ri"]), int(r["_c"]) - 1] = r[v]
        im = ax.imshow(M, cmap="viridis", vmin=vmin, vmax=vmax, aspect="equal")
        ax.set_xticks(range(nc))
        ax.set_xticklabels(range(1, nc + 1), fontsize=6 if nc > 12 else 8)
        ax.set_yticks(range(nr))
        ax.set_yticklabels([chr(65 + j) if j < 26 else "A" + chr(65 + j - 26) for j in range(nr)], fontsize=6 if nr > 8 else 8)
        ax.tick_params(length=0)
        for sp in ax.spines.values():
            sp.set_visible(False)
        if p.get("annotate", nr == 8):
            for (a, b), val in np.ndenumerate(M):
                if not np.isnan(val):
                    ax.text(b, a, f"{val:.3g}", ha="center", va="center", fontsize=5.5,
                            color="white" if val < (vmin + vmax) / 2 else "black")
        if plate is not None:
            ax.set_title(str(plate), fontsize=9)
        # edge vs interior
        edge = np.zeros_like(M, bool)
        edge[[0, -1], :] = True
        edge[:, [0, -1]] = True
        if np.isfinite(M[edge]).any() and np.isfinite(M[~edge]).any():
            summary.setdefault("edge_vs_interior_mean", {})[str(plate)] = [round(float(np.nanmean(M[edge])), 4),
                                                                           round(float(np.nanmean(M[~edge])), 4)]
    for j in range(k, nrow * ncol):
        axes[j // ncol][j % ncol].axis("off")
    fig.colorbar(im, ax=axes.ravel().tolist(), shrink=0.7, label=v)
    summary["format"] = f"{nr * nc}-well"
    if p.get("title"):
        fig.suptitle(p["title"])
    return fig, summary
