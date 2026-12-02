"""Bio file-format readers: each format becomes queryable tables through the normal engine."""

import gzip
import json

import numpy as np
import pandas as pd
import pytest

from bioharness.cli import main
from bioharness.config import load_config
from bioharness.data.engine import DataEngine
from bioharness.data.readers import match

VCF = """##fileformat=VCFv4.2
##INFO=<ID=DP,Number=1,Type=Integer,Description="Total depth">
##INFO=<ID=ANN,Number=.,Type=String,Description="Functional annotations: 'Allele | Annotation | Annotation_Impact | Gene_Name | Gene_ID | Feature_Type | Feature_ID | Transcript_BioType | Rank | HGVS.c | HGVS.p'">
##FORMAT=<ID=GT,Number=1,Type=String,Description="Genotype">
##FORMAT=<ID=AD,Number=R,Type=Integer,Description="Allelic depths">
##FORMAT=<ID=DP,Number=1,Type=Integer,Description="Read depth">
#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\ttumor1\ttumor2
17\t7675088\trs28934578\tC\tT\t99\tPASS\tDP=60;ANN=T|missense_variant|MODERATE|TP53|ENSG1|transcript|ENST1|protein_coding|5/11|c.524G>A|p.Arg175His\tGT:AD:DP\t0/1:20,10:30\t0/0:30,0:30
12\t25245350\t.\tC\tA\t50\tPASS\tDP=40;ANN=A|missense_variant|MODERATE|KRAS|ENSG2|transcript|ENST2|protein_coding|2/6|c.35G>T|p.Gly12Val\tGT:AD:DP\t./.:.:.\t0/1:12,8:20
"""


@pytest.fixture(scope="module")
def eng(tmp_path_factory):
    d = tmp_path_factory.mktemp("readers")
    data = d / "data"
    (data / "flow").mkdir(parents=True)
    (data / "variants.vcf").write_text(VCF)
    with gzip.open(data / "cohort.vcf.gz", "wt") as f:
        f.write(VCF)
    (data / "muts.maf").write_text("#version 2.4\nHugo_Symbol\tTumor_Sample_Barcode\tVariant_Classification\n"
                                   "TP53\tS1\tMissense_Mutation\nKRAS\tS2\tMissense_Mutation\n")
    (data / "peaks.narrowPeak").write_text("chr1\t100\t600\tp1\t500\t.\t12.5\t30.1\t28.0\t250\n"
                                           "chr2\t1000\t1300\tp2\t300\t.\t5.0\t8.0\t6.0\t120\n")
    (data / "genes.gtf").write_text('#!genome\n1\tens\tgene\t11869\t14409\t.\t+\t.\tgene_id "ENSG00000223972"; gene_name "DDX11L1"; gene_biotype "lncRNA";\n'
                                    '1\tens\texon\t11869\t12227\t.\t+\t.\tgene_id "ENSG00000223972"; transcript_id "ENST1"; exon_number "1";\n')
    (data / "hallmark.gmt").write_text("SET_A\turl\tTP53\tKRAS\tEGFR\nSET_B\turl\tMYC\n")
    # Excel workbook with two sheets and a plate layout
    with pd.ExcelWriter(data / "assay.xlsx") as w:
        pd.DataFrame({"sample": ["a", "b"], "od": [0.1, 0.2]}).to_excel(w, sheet_name="Results", index=False)
        pd.DataFrame({"sample": ["a", "b"], "group": ["x", "y"]}).to_excel(w, sheet_name="Sample map", index=False)
    grid = [["Plate 1"] + [None] * 12, [None] + list(range(1, 13))]
    for i, r in enumerate("ABCDEFGH"):
        grid.append([r] + [round(i + j / 10, 2) for j in range(12)])
    pd.DataFrame(grid).to_csv(data / "plate_read.csv", header=False, index=False)
    # SAS transport with labels
    import pyreadstat

    adsl = pd.DataFrame({"USUBJID": ["01-001", "01-002"], "AGE": [54.0, 61.0], "TRT01A": ["Drug", "Placebo"]})
    pyreadstat.write_xport(adsl, str(data / "adsl.xpt"), table_name="ADSL",
                           column_labels=["Unique Subject Identifier", "Age", "Actual Treatment"])
    # AnnData
    import anndata as ad
    import scipy.sparse as sp

    X = sp.random(50, 20, density=0.2, format="csr", random_state=0)
    a = ad.AnnData(X=X, obs=pd.DataFrame({"leiden": pd.Categorical(["0", "1"] * 25)}, index=[f"c{i}" for i in range(50)]),
                   var=pd.DataFrame(index=[f"G{i}" for i in range(20)]))
    a.obsm["X_umap"] = np.random.default_rng(0).normal(size=(50, 2))
    a.write_h5ad(data / "pbmc.h5ad")
    # 10x h5
    import h5py

    Xc = sp.random(20, 30, density=0.3, format="csc", random_state=1)  # genes x cells
    with h5py.File(data / "filtered_feature_bc_matrix.h5", "w") as f:
        g = f.create_group("matrix")
        g["data"], g["indices"], g["indptr"], g["shape"] = Xc.data, Xc.indices, Xc.indptr, Xc.shape
        g["barcodes"] = np.array([f"AAAC{i}".encode() for i in range(30)])
        ft = g.create_group("features")
        ft["name"] = np.array([f"G{i}".encode() for i in range(20)])
        ft["id"] = np.array([f"ENSG{i}".encode() for i in range(20)])
        ft["feature_type"] = np.array([b"Gene Expression"] * 20)
    # FCS x2
    import flowio

    for k in range(2):
        ev = np.random.default_rng(k).lognormal(5, 1, size=(300, 3)).astype(np.float32)
        with open(data / "flow" / f"sample{k}.fcs", "wb") as fh:
            flowio.create_fcs(fh, ev.flatten(), ["FSC-A", "FL1-A", "FL2-A"], opt_channel_names=[None, "CD3", "CD8"])
    # BIOM json + kraken + metaphlan
    biom = {"id": None, "format": "Biological Observation Matrix 1.0.0", "type": "OTU table", "matrix_type": "sparse",
            "shape": [2, 2], "data": [[0, 0, 5], [1, 1, 7]],
            "rows": [{"id": "OTU1", "metadata": {"taxonomy": ["k__Bacteria", "p__Firmicutes"]}},
                     {"id": "OTU2", "metadata": {"taxonomy": ["k__Bacteria", "p__Bacteroidetes"]}}],
            "columns": [{"id": "S1", "metadata": None}, {"id": "S2", "metadata": None}]}
    (data / "otus.biom").write_text(json.dumps(biom))
    (data / "s1.kreport").write_text(" 10.00\t100\t100\tU\t0\tunclassified\n 90.00\t900\t5\tR\t1\troot\n"
                                     " 50.00\t500\t500\tS\t562\t      Escherichia coli\n")
    (data / "mpa_s1.txt").write_text("#mpa_v31_CHOCOPhlAn_201901\n#clade_name\tNCBI_tax_id\trelative_abundance\tadditional_species\n"
                                     "k__Bacteria\t2\t100.0\t\nk__Bacteria|p__Firmicutes\t2|1239\t60.0\t\n")
    # sequences, tree, structure, molecules
    (data / "contigs.fasta").write_text(">c1 first\nACGTGGCC\nGG\n>c2\nATATAT\n")
    (data / "reads.fastq").write_text("@r1\nACGT\n+\nIIII\n@r2\nGGNN\n+\n!!II\n")
    (data / "tree.nwk").write_text("((A:0.1,B:0.2)90:0.3,C:0.4);")
    (data / "model.pdb").write_text(
        "ATOM      1  N   MET A   1      11.104  13.207   2.100  1.00 85.00           N\n"
        "ATOM      2  CA  MET A   1      12.560  13.207   2.100  1.00 87.00           C\n"
        "ATOM      3  CA  GLY A   2      13.560  14.207   3.100  1.00 45.00           C\n")
    (data / "cpds.sdf").write_text("aspirin\n  test\n\n  2  1  0  0  0  0  0  0  0  0999 V2000\n"
                                   "    0.0000    0.0000    0.0000 C   0  0\n    1.0000    0.0000    0.0000 O   0  0\n"
                                   "  1  2  1  0\nM  END\n> <IC50_nM>\n120\n\n$$$$\n")
    (data / "broken.h5").write_bytes(b"not hdf5")
    assert main(["init", str(d), "--client", "none"]) == 0
    return DataEngine(load_config(d / "harness.yaml"))


def q(eng, sql):
    return eng.fetch_df(sql)


def test_all_formats_visible(eng):
    names = {t["name"] for t in eng.tables()}
    for v in ["variants", "variants_genotypes", "cohort", "muts", "peaks", "genes", "hallmark", "assay_results",
              "assay_sample_map", "adsl", "pbmc_obs", "pbmc_var", "pbmc_expression",
              "filtered_feature_bc_matrix_expression", "sample0", "sample0_channels", "fcs_events", "otus",
              "otus_taxonomy", "s1", "mpa_s1", "contigs", "reads", "tree", "model", "model_residues", "cpds"]:
        assert v in names, (v, sorted(names))
    notes = [n for a in eng.attached.values() for n in a.notes]
    assert any("broken.h5" in n and "could not be read" in n for n in notes)


def test_vcf(eng):
    v = q(eng, "SELECT * FROM variants ORDER BY chrom")
    assert list(v.gene) == ["KRAS", "TP53"] and v.loc[1, "hgvs_p"] == "p.Arg175His" and v.info_DP.dtype.kind in "if"
    g = q(eng, "SELECT * FROM variants_genotypes WHERE is_alt ORDER BY sample")
    assert len(g) == 2 and abs(g.loc[0, "vaf"] - 1 / 3) < 1e-9
    assert eng.describe("variants")["columns"][7]["description"]  # INFO description from the header


def test_tables_from_lab_and_clinical_files(eng):
    assert q(eng, "SELECT count(*) n FROM plate_read").n[0] == 96
    w = q(eng, "SELECT * FROM plate_read WHERE well = 'B03'")
    assert w.value[0] == 1.2 and w.block_label[0] == "Plate 1"
    adsl = eng.describe("adsl")
    assert {c["column"]: c["description"] for c in adsl["columns"]}["AGE"].startswith("Age (e.g.")
    assert q(eng, "SELECT * FROM assay_sample_map").shape == (2, 2)


def test_omics_and_cells(eng):
    obs = q(eng, "SELECT * FROM pbmc_obs")
    assert {"cell", "leiden", "UMAP_1", "UMAP_2"} <= set(obs.columns)
    assert q(eng, "SELECT count(DISTINCT gene) n FROM pbmc_expression").n[0] <= 20
    assert q(eng, "SELECT count(*) n FROM filtered_feature_bc_matrix_barcodes").n[0] == 30
    ev = q(eng, "SELECT file, count(*) n, avg(CD8) m FROM fcs_events GROUP BY 1")
    assert len(ev) == 2 and (ev.n == 300).all()
    assert q(eng, "SELECT * FROM otus_taxonomy ORDER BY taxon").phylum.tolist() == ["Firmicutes", "Bacteroidetes"]
    assert q(eng, "SELECT name FROM s1 WHERE rank = 'S'").name[0] == "Escherichia coli"
    assert q(eng, "SELECT taxon FROM mpa_s1 WHERE rank = 'phylum'").taxon[0] == "Firmicutes"
    assert q(eng, "SELECT count(*) n FROM hallmark").n[0] == 4
    assert q(eng, "SELECT gene_name FROM genes WHERE type = 'gene'").gene_name[0] == "DDX11L1"
    assert q(eng, "SELECT width FROM peaks ORDER BY chrom").width.tolist() == [500, 300]


def test_sequences_trees_structures(eng):
    c = q(eng, "SELECT * FROM contigs ORDER BY id")
    assert c.length.tolist() == [10, 6] and c.gc_percent[0] == 80.0
    r = q(eng, "SELECT * FROM reads ORDER BY id")
    assert r.mean_quality[0] == 40 and r.n_count[1] == 2
    t = q(eng, "SELECT * FROM tree WHERE is_tip ORDER BY name")
    assert t.name.tolist() == ["A", "B", "C"] and abs(t.root_distance[0] - 0.4) < 1e-9
    res = q(eng, "SELECT * FROM model_residues ORDER BY resnum")
    assert res.b_factor.tolist() == [86.0, 45.0]
    assert q(eng, "SELECT IC50_nM FROM cpds").IC50_nM[0] == 120


def test_cache_reused(eng, tmp_path):
    cache = eng.cache_dir
    assert cache.exists() and len(list(cache.iterdir())) > 10


def test_match_and_formats(tmp_path):
    p = tmp_path / "plate.txt"
    p.write_text("x")
    assert match(p) is None
    assert match(p, {"format": "plate"}).__name__ == "read_plate"
    with pytest.raises(ValueError):
        match(p, {"format": "nope"})
