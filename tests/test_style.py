"""Figure styling: journal presets, palettes, themes, colour-blind checks, restyling."""

import anyio
import pytest
from mcp.client.client import Client

from bioharness.plot.palettes import JOURNALS, PALETTES, check_colors, simulate
from bioharness.plot.sandbox import CodeRejected
from bioharness.plot.service import make_figure, restyle
from bioharness.plot.styles import StyleError, ThemeStore, catalog, resolve_style

from .conftest import IL6_SQL

BOX = {"x": "treatment", "y": "log2_cpm"}


@pytest.fixture()
def themes(tmp_path):
    return ThemeStore(tmp_path / "project", inline={"inline_one": {"palette": "grey"}}, user_dir=tmp_path / "user")


# ----------------------------------------------------------------------------- resolution
def test_journal_preset_and_override_order():
    s, info = resolve_style([{"dpi": 300, "font_size": 12}, {"journal": "nature", "font_size": 6}])
    assert info["journal"] == "nature" and s["dpi"] == 600  # journal in the later layer beats config
    assert s["font_size"] == 6  # explicit key beats the journal in the same layer
    assert s["palette"][0] == PALETTES["npg"]["colors"][0] and s["palette_name"] == "npg"
    assert s["width"] == pytest.approx(89 / 25.4, abs=1e-3)  # single column by default


@pytest.mark.parametrize("value,inches", [(3.5, 3.5), ("89mm", 3.5039), ("8.9 cm", 3.5039), ("2in", 2.0), ("144pt", 2.0)])
def test_lengths(value, inches):
    s, _ = resolve_style([{"width": value}])
    assert s["width"] == pytest.approx(inches, abs=1e-3)


def test_named_column_widths():
    s, _ = resolve_style([{"journal": "science", "width": "double"}])
    assert s["width"] == pytest.approx(184 / 25.4, abs=1e-3)
    with pytest.raises(StyleError, match="needs a journal"):
        resolve_style([{"width": "double"}])


def test_palette_forms():
    s, _ = resolve_style([{"palette": {"vehicle": "grey", "drug_a": "#d55e00"}}])
    assert s["group_colors"] == {"vehicle": "#808080", "drug_a": "#D55E00"}
    assert s["palette_name"] == "okabe_ito"
    s, _ = resolve_style([{"palette": ["red", "#00ff00"]}])
    assert s["palette"] == ["#FF0000", "#00FF00"] and s["palette_name"] == "custom"
    s, _ = resolve_style([{"palette": "Set2"}])  # any seaborn palette
    assert len(s["palette"]) == 10
    s, _ = resolve_style([{"palette": "Nature"}])  # alias
    assert s["palette_name"] == "npg"


@pytest.mark.parametrize(
    "style,msg",
    [
        ({"colour": "red"}, "Unknown style keys"),
        ({"palette": "nope"}, "Unknown palette"),
        ({"palette": ["red", "notacolour"]}, "Not colours"),
        ({"group_colors": {"a": "zz"}}, "group_colors"),
        ({"journal": "nature_neuro_fake"}, "Unknown journal"),
        ({"font_size": "big"}, "must be a number"),
        ({"legend_loc": "somewhere"}, "legend_loc"),
        ({"ylim": [0]}, "ylim"),
        ({"cmap": "not_a_cmap"}, "Unknown colour map"),
        ({"rc": {"savefig.directory": "/tmp"}}, "can't be set"),
        ({"rc": {"text.usetex": True}}, "can't be set"),
        ({"rc": {"lines.linewidth": "thick"}}, "invalid"),
        ({"rc": {"not.a.param": 1}}, "not a matplotlib rcParam"),
        ({"dpi": 10_000}, "dpi"),
        ({"theme": "missing"}, "No saved theme"),
    ],
)
def test_bad_styles_are_explained(style, msg):
    with pytest.raises(StyleError, match=msg):
        resolve_style([style], ThemeStore(None, user_dir=None))


def test_old_theme_key_means_seaborn_base():
    s, _ = resolve_style([{"theme": "whitegrid"}])
    assert s["base"] == "whitegrid" and "theme" not in s


# ----------------------------------------------------------------------------- themes
def test_theme_save_layering_and_scopes(themes):
    themes.save("lab", {"journal": "cell", "group_colors": {"vehicle": "grey"}, "font_size": 8}, "our lab look")
    themes.save("lab_talk", {"theme": "lab", "font_size": 14}, scope="user")
    s, info = resolve_style([{"theme": "lab_talk", "legend_loc": "top"}], themes)
    assert s["font_size"] == 14 and s["journal"] == "cell" and s["group_colors"] == {"vehicle": "#808080"}
    assert [t["name"] for t in info["themes"]] == ["lab_talk", "lab"]
    assert all(len(t["sha256"]) == 64 for t in info["themes"])
    assert set(themes.all()) == {"lab", "lab_talk", "inline_one"}
    assert (themes.project_dir / "lab.yaml").exists() and (themes.user_dir / "lab_talk.yaml").exists()
    with pytest.raises(StyleError, match="already exists"):
        themes.save("lab", {"font_size": 9})
    themes.save("lab", {"font_size": 9}, overwrite=True)
    assert themes.get("lab").style == {"font_size": 9}


def test_theme_validation(themes):
    with pytest.raises(StyleError):
        themes.save("../escape", {"font_size": 8})
    with pytest.raises(StyleError, match="built-in"):
        themes.save("nature", {"font_size": 8})
    with pytest.raises(StyleError, match="Unknown style keys"):
        themes.save("bad", {"fontsize": 8})
    themes.save("loop_a", {"font_size": 8})
    (themes.project_dir / "loop_a.yaml").write_text("style: {theme: loop_b}\n")
    (themes.project_dir / "loop_b.yaml").write_text("style: {theme: loop_a}\n")
    with pytest.raises(StyleError, match="too deeply"):
        resolve_style([{"theme": "loop_a"}], themes)


def test_catalog_lists_everything(themes):
    c = catalog(themes)
    assert {"nature", "science", "cell", "nejm", "lancet"} <= set(c["journals"])
    assert c["palettes"]["okabe_ito"]["colorblind_safe"] and not c["palettes"]["d3"]["colorblind_safe"]
    assert "inline_one" in c["themes"] and "legend_loc" in c["style_keys"]["legend"]


# ----------------------------------------------------------------------------- colour checks
def test_colorblind_check():
    assert check_colors(PALETTES["okabe_ito"]["colors"])["cvd_ok"]
    r = check_colors(["#1F77B4", "#FF7F0E", "#2CA02C", "#D62728"], ["a", "b", "c", "d"])  # tab10 red/green
    assert not r["cvd_ok"]
    assert any("c and d" in w for w in r["warnings"])
    # same colour twice on purpose is not a problem
    assert check_colors(["#000000", "#000000", "#E69F00"], ["x", "y", "z"])["cvd_ok"]


def test_simulation_keeps_greys_and_alpha():
    import numpy as np

    grey = np.array([[0.5, 0.5, 0.5, 1.0]])
    for v in ("deuteranopia", "protanopia", "tritanopia", "greyscale"):
        out = simulate(grey, v)
        assert out.shape == (1, 4) and np.allclose(out[0, :3], 0.5, atol=0.01)


def test_every_journal_palette_resolves():
    for name in JOURNALS:
        s, _ = resolve_style([{"journal": name}])
        assert s["palette"], name


# ----------------------------------------------------------------------------- figures
def test_styled_figure_provenance_and_rerun(cfg, engine, store):
    style = {"journal": "nature", "width": "double", "height": "60mm", "group_colors": {"vehicle": "grey"},
             "panel_label": "a", "legend": False, "ylim": [0, 9], "grid": "y", "rc": {"axes.titlepad": 2.0}}
    r = make_figure(cfg, engine, store, IL6_SQL, template="boxplot", params=BOX, style=style,
                    formats=["png", "svg", "pdf", "tiff", "eps", "jpg"], request="nature style IL6")
    assert r["ok"], r.get("error")
    assert set(r["figures"]) == {"png", "svg", "pdf", "tiff", "eps", "jpg"}
    assert r["summary"]["style"]["colors_used"]["vehicle"] == "#808080"
    assert r["color_check"]["colorblind_ok"] is not None
    meta = store.get_run(r["run_id"])
    st = meta["style"]
    assert st["requested"] == style and st["journal"] == "nature" and st["palette"] == "npg"
    assert st["resolved"]["width"] == pytest.approx(183 / 25.4, abs=1e-3)
    assert st["font_used"]
    script = (store.run_path(r["run_id"]) / "script.py").read_text()
    assert "STYLE = {" in script and "'group_colors': {'vehicle': '#808080'}" in script
    v = store.verify_run(r["run_id"])
    assert v["rerun_ok"] and set(v["outputs"].values()) == {"identical"}, v


def test_figure_size_and_dpi_are_applied(cfg, engine, store):
    from matplotlib.image import imread

    r = make_figure(cfg, engine, store, "SELECT * FROM dose_response", template="line",
                    params={"x": "concentration_um", "y": "viability_pct", "hue": "compound", "log_x": True},
                    style={"width": 4, "height": 3, "dpi": 100, "legend_loc": "inside"})
    assert r["ok"], r.get("error")
    h, w = imread(r["figures"]["png"]).shape[:2]
    # bbox_inches="tight" trims or grows the edges a little; the canvas starts at 400 x 300 px
    assert 330 <= w <= 470 and 240 <= h <= 360, (w, h)


def test_colorblind_warning_and_preview(cfg, engine, store):
    r = make_figure(cfg, engine, store, IL6_SQL, template="boxplot", params=BOX,
                    style={"palette": ["#2CA02C", "#D62728", "#1F77B4"]}, cvd_preview=True)
    assert r["ok"]
    assert not r["color_check"]["colorblind_ok"]
    assert r["cvd_preview"].endswith("cvd_preview.png")
    meta = store.get_run(r["run_id"])
    assert "cvd_preview.png" not in meta["outputs"]  # derived check, not part of the reproducible output
    assert not meta["color_check"]["cvd_ok"]


@pytest.mark.parametrize("template,sql,params", [
    ("volcano", "SELECT * FROM de_results", {"fc": "log2_fold_change", "p": "padj", "label": "gene", "highlight": ["GAPDH"]}),
    ("heatmap", "SELECT e.gene, s.sample_id, s.treatment, e.log2_cpm FROM expression e JOIN samples s USING (sample_id) "
                "WHERE gene IN ('IL6','TNF','CXCL8','GAPDH')",
     {"row": "gene", "col": "sample_id", "value": "log2_cpm", "col_annotation": "treatment", "title": "t"}),
    ("pca", "SELECT s.sample_id, s.treatment, e.gene, e.log2_cpm FROM expression e JOIN samples s USING (sample_id)",
     {"sample": "sample_id", "feature": "gene", "value": "log2_cpm", "hue": "treatment", "label": True,
      "hue_order": ["vehicle", "drug_a", "drug_b"], "components": [1, 3]}),
])
def test_templates_take_style(cfg, engine, store, template, sql, params):
    style = {"journal": "science", "colors": {"up": "#AA3377", "down": "#4477AA"}, "diverging_cmap": "vlag",
             "legend_loc": "top", "panel_label": "B", "point_size": 3}
    r = make_figure(cfg, engine, store, sql, template=template, params=params, style=style)
    assert r["ok"], r.get("error")
    if template == "volcano":
        assert "GAPDH" in r["summary"]["labelled"]
        assert r["summary"]["style"]["colors_used"]["up"] == "#AA3377"
    if template == "pca":
        assert list(r["summary"]["style"]["colors_used"]) == ["vehicle", "drug_a", "drug_b"]


def test_restyle_reuses_frozen_data(cfg, engine, store):
    r0 = make_figure(cfg, engine, store, IL6_SQL, template="boxplot", params=BOX, style={"palette": "d3"},
                     tweak_code="ax.axhline(4, ls=':')\nsummary['tweaked'] = True", request="original")
    assert r0["ok"] and r0["summary"]["tweaked"]
    r1 = restyle(cfg, engine, store, r0["run_id"], style={"journal": "cell"}, params={"title": "new"})
    assert r1["ok"], r1.get("error")
    m1 = store.get_run(r1["run_id"])
    assert m1["restyled_from"] == r0["run_id"] and m1["request"] == "original"
    assert m1["style"]["requested"] == {"palette": "d3", "journal": "cell"}
    assert m1["params"]["title"] == "new" and m1["tweak_code"]
    assert m1["data_sha256"] == store.get_run(r0["run_id"])["data_sha256"]
    r2 = restyle(cfg, engine, store, r0["run_id"], style={"journal": "cell"}, replace_style=True, tweak_code="")
    assert store.get_run(r2["run_id"])["style"]["requested"] == {"journal": "cell"}
    assert not store.get_run(r2["run_id"])["tweak_code"]


def test_custom_code_gets_style_helpers(cfg, engine, store):
    code = (
        "fig, ax = plt.subplots()\n"
        "levels = sorted(df.compound.unique())\n"
        "for c, k in zip(colors_for(levels), levels):\n"
        "    g = df[df.compound == k].groupby('concentration_um').viability_pct.mean()\n"
        "    ax.plot(g.index, g.values, 'o-', color=c, label=k)\n"
        "ax.set_xscale('log'); ax.legend()\n"
    )
    r = make_figure(cfg, engine, store, "SELECT * FROM dose_response", code=code,
                    style={"group_colors": {"drug_c": "black"}, "legend_loc": "bottom", "ylim": [0, 120]})
    assert r["ok"], r.get("error")
    assert r["summary"]["style"]["colors_used"]["drug_c"] == "#000000"


def test_tweak_code_is_sandboxed(cfg, engine, store):
    with pytest.raises(CodeRejected):
        make_figure(cfg, engine, store, IL6_SQL, template="boxplot", params=BOX, tweak_code="import os")
    with pytest.raises(CodeRejected, match="goes with a template"):
        make_figure(cfg, engine, store, IL6_SQL, code="plt.plot([1])", tweak_code="ax.grid()")


def test_bad_format_rejected(cfg, engine, store):
    with pytest.raises(ValueError, match="Unknown formats"):
        make_figure(cfg, engine, store, IL6_SQL, template="boxplot", params=BOX, formats=["bmp"])


# ----------------------------------------------------------------------------- MCP
def _text(res):
    return "\n".join(c.text for c in res.content if c.type == "text")


def test_style_tools_over_mcp(demo_dir, monkeypatch, tmp_path):
    from bioharness.servers import plot_server
    from bioharness.servers.common import App

    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    app = App(demo_dir / "harness.yaml")

    async def go():
        async with Client(plot_server.build(app)) as c:
            tools = {t.name for t in (await c.list_tools()).tools}
            assert {"list_styles", "check_palette", "save_theme", "restyle_plot"} <= tools
            assert '"okabe_ito"' in _text(await c.call_tool("list_styles", {}))
            res = await c.call_tool("check_palette", {"colors": "d3"})
            assert '"cvd_ok": false' in _text(res) and any(x.type == "image" for x in res.content)
            assert "Error" in _text(await c.call_tool("check_palette", {"colors": ["red", "nope"]}))
            saved = _text(await c.call_tool("save_theme", {"name": "mcp_lab", "style": {"journal": "pnas", "palette": "tol_bright"},
                                                           "description": "test"}))
            assert "Saved theme 'mcp_lab'" in saved
            assert (demo_dir / "bioharness_themes" / "mcp_lab.yaml").exists()
            res = await c.call_tool("make_plot", {"sql": IL6_SQL, "template": "boxplot", "params": BOX,
                                                  "style": {"theme": "mcp_lab"}, "colorblind_preview": True})
            txt = _text(res)
            assert "Figure saved" in txt and "mcp_lab" in txt and "Colour-blind check: OK" in txt
            assert sum(x.type == "image" for x in res.content) == 2
            run_id = txt.split("(run ", 1)[1].split(",", 1)[0]
            res = await c.call_tool("restyle_plot", {"run_id": run_id, "style": {"palette": "d3"}})
            assert "Colour-blind check: PROBLEMS" in _text(res)
            bad = await c.call_tool("make_plot", {"sql": IL6_SQL, "template": "boxplot", "params": BOX,
                                                  "style": {"fontsize": 9}})
            assert "Unknown style keys" in _text(bad)

    anyio.run(go)
