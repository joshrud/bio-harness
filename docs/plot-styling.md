# Plot styling

Every figure can be styled: journal presets, colour-blind-safe palettes, exact colours per group,
sizes in millimetres, fonts, axes, legends, panel letters and any matplotlib setting. Ask in plain
English ("make it Nature style, double column, vehicle in grey") and the assistant turns that into a
`style`. The resolved style is written into the figure's `script.py` and its provenance, so the figure
reruns identically without bio-harness and you can see exactly which colours and sizes were used.

![One boxplot: default style, Nature preset, a custom look, and the colour-vision preview of a palette that fails for red-green colour blindness](img/styling.png)

## Where a style comes from

Layers are applied in order, later wins:

1. built-in defaults (Okabe-Ito palette, seaborn `paper` context, 300 dpi)
2. `style:` in `harness.yaml`, the project default
3. the `style` passed with a figure request

Inside each layer, `journal` is applied first, then `theme`, then the layer's own keys. So
`{"journal": "nature", "font_size": 6}` is Nature's preset with 6 pt text.

## Journal presets

| journal | palette | column widths | notes |
|---|---|---|---|
| `nature` | `npg` | 89 / 120 / 183 mm | sans-serif 5-7 pt |
| `science` | `aaas` | 57 / 121 / 184 mm | Helvetica |
| `cell` | `okabe_ito` | 85 / 114 / 174 mm | Cell has no house palette |
| `pnas` | `okabe_ito` | 87 / 114 / 178 mm | |
| `plos` | `okabe_ito` | 5.2 in / 7.5 in | TIFF or EPS |
| `frontiers` | `frontiers` | 85 / 180 mm | |
| `nejm`, `lancet`, `jama`, `jco`, `bmj` | same name | set `width` yourself | colours and fonts only |

Presets set palette, font family and size, line widths, 600 dpi and single-column width. Use
`"width": "single" | "onehalf" | "double"` with a journal. Sizes are summaries of author guidelines and
can change; check the current guidelines before you submit. The journal palettes are the community
palettes from the [ggsci](https://nanx.me/ggsci/) R package and are not endorsed by the journals.

## Palettes and colour blindness

`palette` takes a name, a list of colours, or a `{group: colour}` mapping. `group_colors` pins colours
for specific groups (e.g. `{"vehicle": "grey"}`) while the rest follow the palette.

Colour-blind-safe palettes: `okabe_ito` (default), `tol_bright`, `tol_vibrant`, `tol_muted`, `tol_light`,
`tol_high_contrast`, `ibm`, `tableau_cb10`, `grey`. Journal palettes (`npg`, `aaas`, `nejm`, `lancet`,
`jama`, `jco`, `bmj`, `frontiers`) and `d3` are not colour-blind safe past the first few colours. Any
matplotlib or seaborn palette name (`Set2`, `tab20`, `husl` ...) also works.

After every figure, the harness takes the colours actually assigned to groups and simulates
deuteranopia, protanopia and tritanopia (Machado et al. 2009). Any two groups closer than ΔE2000 8 are
reported, and the assistant is told to mention it. `colorblind_preview: true` returns the figure as seen
with each deficiency and in greyscale, and the `check_palette` tool checks colours before you plot.

Continuous colour maps: `cmap` (heatmaps without z-scores, default `viridis`) and `diverging_cmap`
(z-scored heatmaps, default `RdBu_r`). `viridis`, `cividis`, `magma`, `vlag` and `PuOr_r` are safe choices.

## Every style key

| group | keys |
|---|---|
| presets | `journal`, `theme` |
| colour | `palette`, `group_colors`, `colors` (`up`, `down`, `ns`, `points`, `fit`, `threshold`), `cmap`, `diverging_cmap`, `background`, `transparent` |
| size | `width`, `height` (number = inches, or `"89mm"`, `"8.9cm"`, `"3.5in"`), `aspect`, `dpi` |
| text | `font_family`, `font_size`, `title_size`, `label_size`, `tick_size`, `legend_size`, `title_weight`, `label_weight`, `title_loc`, `context`, `font_scale` |
| marks | `linewidth`, `axes_linewidth`, `point_size`, `point_alpha`, `point_color`, `show_points`, `box_width`, `tick_length`, `tick_direction` |
| axes | `base`, `spines`, `grid`, `xlim`, `ylim`, `xscale`, `yscale`, `xticks`, `yticks`, `xtick_rotation`, `ytick_rotation`, `invert_x`, `invert_y` |
| legend | `legend`, `legend_loc` (`right`, `top`, `bottom`, `inside`, or a matplotlib location), `legend_title`, `legend_ncol`, `legend_frame` |
| panel | `panel_label`, `panel_label_size`, `panel_label_weight` |
| advanced | `rc` (any matplotlib rcParam except file paths, backends and LaTeX), `seed` |

Unknown keys and bad values are refused with a message naming the valid options. If the requested font
isn't installed, the figure still renders and the summary says which font was used instead.

Output formats: `png`, `svg`, `pdf`, `tiff` (LZW), `eps`, `jpg`. PDF, EPS and SVG keep text editable.

## Beyond style keys

- `tweak_code` (with `make_plot` / `restyle_plot`): Python run on the finished template figure with
  `fig`, `ax`, `df`, `summary` and `palette`, under the same sandbox rules as custom code. For one-off
  touches such as a reference line or a renamed tick label.
- `make_custom_plot`: the style is applied before your code runs. Use `colors_for(levels)` for group
  colours that honour `group_colors`, and `fig_size(w, h)` for the styled size.
- Edit `STYLE` at the top of a run's `script.py` and run `python script.py`.

## Restyling a figure

`restyle_plot` redraws an earlier template figure from its frozen `data.parquet` (no new query) with
style and params merged over the old ones. The new run records `restyled_from`, so the history of a
figure stays traceable.

## Saved themes

`save_theme` stores a style under a name; use it with `{"theme": "lab"}`. Themes can build on journals
and other themes.

| scope | location | use |
|---|---|---|
| `project` | `bioharness_themes/<name>.yaml` next to `harness.yaml` (`themes_dir` changes it) | commit it so the whole lab shares it |
| `user` | `~/.config/bioharness/themes/<name>.yaml` | your own look across projects |
| inline | `themes:` in `harness.yaml` | hand-written |

```yaml
# bioharness_themes/lab.yaml
description: Lab default for papers
style:
  journal: cell
  palette: tol_bright
  group_colors: {WT: black, KO: "#D55E00"}
  font_family: Arial
  legend_loc: top
```

Provenance records each theme's name, file and a hash of its contents, because a theme file can change
after the figure is made.
