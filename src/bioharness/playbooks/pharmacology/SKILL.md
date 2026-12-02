---
name: pharmacology
description: "Dose-response and pharmacology: IC50/EC50 fitting, comparing potency between compounds, enzyme kinetics (Michaelis-Menten), growth curves, synergy."
---
# Dose-response and pharmacology

| Question | Do this |
|---|---|
| "IC50 of each compound" | `dose_response` analysis (dose, response, group, model 4pl) -> EC50 with 95% CI, Hill, top, bottom, R², extrapolation flags. Plot with `dose_response` template. |
| "Is A more potent than B?" | same with `compare: true` (extra sum-of-squares F test of a shared EC50). Also compare CIs. |
| "Normalise to % of control" | in SQL: `100 * (x - mean_pos_ctrl) / (mean_vehicle - mean_pos_ctrl)` per plate; or `plate_qc` normalize. |
| "Km and Vmax" | `dose_response` with model `mm` (dose = substrate concentration, response = rate). |
| "Doubling time" | `dose_response` with model `exp` on early growth phase (time vs OD/confluence). |
| "Synergy" | Bliss excess per dose pair in SQL (`E_ab - (E_a + E_b - E_a*E_b)` on fractional inhibition), `heatmap` of the matrix. Loewe/ZIP need SynergyFinder. |

Report EC50s with units, flag fits whose EC50 lies outside the tested range or with poorly defined plateaus, and use 3PL (`model: 3pl`) if the bottom is known to be 0.
Pair with ChEMBL/PubChem MCP servers for literature potency values.
