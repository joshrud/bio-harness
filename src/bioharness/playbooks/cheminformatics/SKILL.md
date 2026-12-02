---
name: cheminformatics
description: "Compound and SAR data (SDF/SMILES files, assay exports from Benchling, CDD Vault, Dotmatics): potency by series, property distributions, chemical space, matched pairs."
---
# Cheminformatics

- SDF -> one row per molecule with name and every SD property; with RDKit installed (`pip install "bioharness[chem]"`) also smiles, mol_weight, clogp, tpsa, hbd, hba.
- Potency: convert IC50 to pIC50 in SQL (`-log10(ic50_nM * 1e-9)`) before averaging or plotting.

| Question | Do this |
|---|---|
| "Which series is most potent?" | `boxplot` of pIC50 by series + `compare_groups`. |
| "Property space" | `scatter` of clogp vs mol_weight coloured by pIC50; Lipinski flags in SQL. |
| "Dose-response from the raw data" | `dose_response`. |
| "What does ChEMBL say about this target/compound?" | ChEMBL / PubChem MCP servers if connected. |
Structure drawing and similarity search need RDKit (custom code is not allowed to import it; ask the user to run it).
