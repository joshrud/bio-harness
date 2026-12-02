---
name: flow-cytometry
description: "Flow, spectral and mass cytometry (.fcs files or FlowJo exports): population frequencies, MFI comparisons, 2-D density plots with gates, marker distributions."
---
# Flow / mass cytometry

## Tables
- Each `.fcs` -> events table with columns named by marker (PnS, e.g. CD8) or channel (PnN), plus `<file>_channels` (channel -> marker). Large files are subsampled (see notes). Several FCS files in a folder are stacked into `fcs_events` with a `file` column.
- Raw values are linear; reader option `arcsinh_cofactor: 150` (flow) or `5` (CyTOF) transforms them, or the `density2d` template does it for plotting.
- FlowJo population tables (CSV/XLSX: sample, population, % of parent, count, MFI) are the most common input for statistics.

| Question | Do this |
|---|---|
| "Show CD4 vs CD8" | `density2d` (x=CD4, y=CD8, facet=file), add gate_x/gate_y (raw units, e.g. 1000) to get quadrant %. |
| "Is % CD8+ different between groups?" | From FlowJo export: `boxplot` + `compare_groups` (paired by donor if the design is paired). From events: compute % above a threshold per file in SQL, then the same. |
| "Marker intensity per sample" | `histogram` with hue=file (kind density) or median per file + `compare_groups`. |
| "Clusters / UMAP" | upstream (FlowSOM, OMIQ, cytofkit); plot their exported tables with `embedding` and `heatmap`. |

Gating, compensation and scale choices drive the numbers: state them. Thresholds the assistant picks are not validated gates.
