# Structural biology

<a id="struct-capsid"></a>
## Explore a protein structure without a molecular viewer

Residue composition, B-factor (flexibility) along the chain, and a contact map from CA distances.

**Data:** Crystal structure of the HIV-1 capsid C-terminal domain (PDB 1A8O) (~0.1 MB download). Atomic coordinates of the dimerisation domain of the HIV-1 capsid protein, solved by X-ray crystallography at 1.7 A (Gamble et al. 1997). One chain, ~70 residues, with B-factors.  
**Source:** Gamble et al., Science 1997;278:849; PDB 1A8O (file from the Biopython test suite). **Licence:** PDB data: CC0 1.0 (wwPDB); Biopython test files under the Biopython licence. [More](https://www.rcsb.org/structure/1A8O)

**You will learn:** what a B-factor tells you; contact maps; working with atom tables.

```bash
bioharness tutorial struct-capsid
```

1. **Ask:** "How many residues and atoms are in the structure, and which amino acids are most common?"

   **Expect:** 66 residues with coordinates (capsid residues 152-220, a few unresolved); Thr, Leu, Ala and Glu are the most common.

2. **Ask:** "Line plot of B-factor along the chain."

   **Expect:** B-factors are low overall (~20 A^2, a well-ordered crystal); the peaks near residues 176, 197 and 204-205 mark the more flexible loops between helices.

   ![Explore a protein structure without a molecular viewer, step 2](../img/tutorials/struct-capsid-2.png)

3. **Ask:** "Contact map: heatmap of CA-CA distances between all residue pairs."

   **Expect:** Bands parallel to the diagonal are helices; off-diagonal patches show helices packing together.

   ![Explore a protein structure without a molecular viewer, step 3](../img/tutorials/struct-capsid-3.png)
