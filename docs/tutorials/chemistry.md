# Cheminformatics

<a id="chem-solubility"></a>
## What makes a molecule soluble?

Distribution of solubility, how well ESOL predicts it, and which descriptors matter.

**Data:** ESOL: aqueous solubility of 1,128 small molecules (~0.1 MB download). Measured aqueous solubility (log mol/L) of 1,128 organic compounds with SMILES and simple descriptors (weight, H-bond donors, rings, rotatable bonds, polar surface area), plus the ESOL model's prediction. A MoleculeNet benchmark.  
**Source:** Delaney, J Chem Inf Comput Sci 2004;44:1000; Wu et al., MoleculeNet, Chem Sci 2018. **Licence:** MIT (DeepChem / MoleculeNet distribution). [More](https://moleculenet.org/datasets-1)

**You will learn:** descriptor-property relationships; model vs measurement; multiple regression.

```bash
bioharness tutorial chem-solubility
```

1. **Ask:** "Histogram of measured solubility."

   **Expect:** logS spans about -11.6 to +1.6 (median -2.9).

   ![What makes a molecule soluble?, step 1](../img/tutorials/chem-solubility-1.png)

2. **Ask:** "Scatter of ESOL-predicted against measured solubility with the correlation."

   **Expect:** A strong linear relationship (Pearson r = 0.91).

   ![What makes a molecule soluble?, step 2](../img/tutorials/chem-solubility-2.png)

3. **Ask:** "Regress measured solubility on molecular weight, rings, rotatable bonds, H-bond donors and polar surface area."

   **Expect:** R2 ~0.68. Each extra ring lowers logS by ~0.47, each 100 Da by ~1.3 and each rotatable bond by ~0.15; polar surface area raises it; H-bond donors add nothing once PSA is in the model.
