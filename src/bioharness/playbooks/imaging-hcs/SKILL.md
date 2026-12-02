---
name: imaging-hcs
description: "High-content screening, microscopy and digital pathology measurement tables (CellProfiler, Harmony/Columbus, QuPath): per-well aggregation, plate effects, Z', hit calling, morphology profiles."
---
# Imaging / HCS

- Per-object tables (CellProfiler `Nuclei.csv`, QuPath detections) are large: aggregate per image/well in SQL (median per well) before plotting.
- `plate_heatmap` per plate to spot edge effects and gradients (summary gives edge vs interior means).
- `plate_qc` with control wells -> Z' per plate (>= 0.5 good), percent activity and robust z per well for hit calling (|robust z| > 3 is a common cut-off).
- Dose-response on the per-well readout: `dose_response`.
- Morphology profiles: z-score features per plate against DMSO wells, `pca` / `embedding`, `heatmap` of feature profiles.
Segmentation and feature extraction are upstream.
