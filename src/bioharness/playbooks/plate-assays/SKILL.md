---
name: plate-assays
description: "Plate-reader assays (ELISA, MSD, AlphaLISA, luminescence, absorbance, BCA, viability): plate layouts, standard curves and back-calculation, Z', normalisation to controls, plate heatmaps."
---
# Plate-reader assays

## Getting the data in
- Plate-shaped grids (A-H x 1-12, or 384) in CSV/XLSX are detected automatically and become one row per well: block, block_label, row, col, well, value. Several plates/reads in one file are separate blocks.
- A plate map (well -> sample, type, concentration, dilution) is usually a second sheet or file: join on `well` (and block/plate).

## Usual questions -> tools
| Question | Do this |
|---|---|
| "What are my sample concentrations?" (ELISA/MSD/BCA) | `standard_curve` (signal, concentration (NULL for unknowns), sample, dilution, model 4pl; `blank: auto` if there are 0 standards). Result: mean concentration, CV and range flags per sample. Plot with `standard_curve` template (union standards and unknowns in SQL with the calculated value). |
| "Is the assay good?" | `plate_qc` with positive/negative control labels -> Z', S/B, CVs. |
| "Normalise to controls" | `plate_qc` with `normalize: true` -> percent activity per well. |
| "Plate effects?" | `plate_heatmap`. |
| "Compare conditions" | `compare_groups` / `bar` on the back-calculated concentrations. |

## Pitfalls
- Report values outside the standard range as "< LLOQ"/"> ULOQ", not as numbers.
- Replicate CV > 20% deserves a flag.
- Check the curve direction (competitive assays decrease with concentration).
