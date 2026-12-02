---
name: structural-biology
description: "Protein structures and biophysics: PDB/mmCIF/AlphaFold models (per-residue B-factor or pLDDT), mutations mapped to residues, thermal shift and binding curves."
---
# Structural biology

- PDB/mmCIF -> `<name>` (atoms) and `<name>_residues` (chain, resnum, resname, mean B-factor, CA coordinates). For AlphaFold models the B-factor column is pLDDT (> 90 very high, 70-90 confident, < 50 likely disordered).
- `line` of pLDDT/B-factor along resnum per chain; shade/annotate domains or mutation positions joined from a variant table.
- Contact maps: CA-CA distances in SQL (self-join, `sqrt(...)` < 8 Å) -> `heatmap`.
- Thermal shift: melt curves via `line`; Tm by fitting `dose_response` (4PL) on temperature vs signal (Tm = EC50).
- SPR/BLI kinetics need dedicated fitting; report vendor-fitted KD tables.
Pair with PDB / AlphaFold / UniProt MCP servers for public structures and annotations. 3D rendering stays in PyMOL/ChimeraX.
