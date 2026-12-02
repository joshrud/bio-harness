# Flow cytometry

<a id="flow-tcells"></a>
## Find CD4 and CD8 T cells in a flow file

Scatter plot of all events, then CD4 vs CD8 among CD3+ cells with quadrant percentages.

**Data:** Flow cytometry: an 8-colour T-cell stimulation sample (~17.4 MB download). One FCS file (290,000 events) from an 8-colour intracellular cytokine staining panel: CD3, CD4, CD8, a viability dye (Aqua Amine), CD107a, IFN-gamma, TNF-alpha and IL-2, plus scatter. Raw, uncompensated values.  
**Source:** FlowKit example data (White et al., Front Immunol 2021). **Licence:** BSD-3-Clause (FlowKit). [More](https://github.com/whitews/FlowKit)

**You will learn:** FSC/SSC and density plots; arcsinh display; quadrant gates (and why they are judgement calls).

```bash
bioharness tutorial flow-tcells
```

1. **Ask:** "Density plot of forward vs side scatter."

   **Expect:** A dense lymphocyte cloud at low side scatter, debris at low forward scatter.

   ![Find CD4 and CD8 T cells in a flow file, step 1](../img/tutorials/flow-tcells-1.png)

2. **Ask:** "Among CD3-positive cells (CD3 above 1000), plot CD4 vs CD8 with quadrant gates at 1000."

   **Expect:** ~114,000 CD3+ events: 63% CD4+CD8-, 10% CD4-CD8+ and 23% apparently double positive. That large double-positive quadrant is mostly spillover, because these values are uncompensated: a real analysis compensates first, and these thresholds are illustrative, not validated gates.

   ![Find CD4 and CD8 T cells in a flow file, step 2](../img/tutorials/flow-tcells-2.png)
