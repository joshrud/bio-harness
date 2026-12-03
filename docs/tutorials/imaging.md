# Imaging and high-content screening

<a id="img-plate"></a>
## Cell Painting plate QC and hit finding

A plate map of cell counts, toxic compounds vs DMSO, and a PCA of the morphological profiles.

**Data:** Cell Painting: one compound plate from the JUMP pilot (~7.2 MB download). Image-based profiles of U2OS cells treated with 302 compounds on one 384-well plate (BR00116991) of the JUMP-Cell Painting pilot (CPJUMP1): ~5,800 CellProfiler features per well averaged over cells, with DMSO negative controls and positive-control compounds.  
**Source:** Chandrasekaran et al., Nat Methods 2024 (CPJUMP1); Cell Painting Gallery cpg0000. **Licence:** CC0 1.0 (Cell Painting Gallery). [More](https://github.com/jump-cellpainting/2024_Chandrasekaran_NatureMethods)

**You will learn:** plate maps for QC; normalising to plate controls; profiling with thousands of features.

```bash
bioharness tutorial img-plate
```

1. **Ask:** "Plate heatmap of cell count per well."

   **Expect:** Most wells look alike; a handful of compound wells are nearly empty, and edge wells average slightly more cells than interior ones (83 vs 74).

   ![Cell Painting plate QC and hit finding, step 1](../img/tutorials/img-plate-1.png)

2. **Ask:** "Which compounds reduce cell count the most relative to DMSO? Show the bottom 10 as percent of the DMSO median."

   **Expect:** Ponatinib, AR-12 and CYT-997 (a tubulin binder) leave only ~20% of the DMSO cell count; romidepsin and puromycin ~30%.

3. **Ask:** "PCA of the cell and nucleus features, coloured by control type."

   **Expect:** DMSO wells cluster together; positive controls and strong compounds move away from them.

   ![Cell Painting plate QC and hit finding, step 3](../img/tutorials/img-plate-3.png)
