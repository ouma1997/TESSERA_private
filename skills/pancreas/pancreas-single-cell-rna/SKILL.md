---
name: pancreas-single-cell-rna
description: Use this skill whenever a task involves HPAP or PANC-DB pancreatic islet single-cell RNA-seq (scRNA-seq), islet snMultiome (ATAC+RNA), Stanford Smart-seq2, Fluidigm C1, CELLxGENE interactive viewing or DE limits, TooManyCells (v3.0.0.0) or TooManyPeaks clustering/trees/diversity/differential/paths, HPAP-scRNA-seq-Workflow-2022 (Seurat, scDblFinder, SCTransform, scSorter), Gaulton Lab SoupX/Scrublet/DESeq2/Azimuth pipeline, or PanKbase downstream workflows (EasyDE pseudobulk DESeq2+RUVSeq+apeglm+fGSEA, Easy_CM, PCA-Explorer, snRNAseq-NextFlow, PanKbase-scRNA-seq). Always trigger for HPAP-019 hg19 drift, HPAP-028/093 revocations, cellranger 7.1.0 vs 3.1.0, cellranger-arc-2.0.2, or cross-platform Smart-seq2 vs 10x integration checks.
---

# Pancreas Single-Cell RNA-seq Workflows

Follow these steps to analyze HPAP / PANC-DB pancreatic islet single-cell transcriptomes without mixing incompatible platforms, genome builds, or cell-level vs donor-level statistics.

> **Access boundary:** `https://hpap.pmacs.upenn.edu/analysis` returns an Imperva Incapsula JS stub on headless HTTP (no bypass attempted). Raw FASTQs require PANC-DB login (`/explore/register`). Workflows below are reconstructed from `faryabiLab/hpap-public`, official companion GitHub repos, and local `PancDB_metadata.zip` sheets. See [parameters_and_repos.md](references/parameters_and_repos.md) for exact parameter tables, marker lists, URLs, and DOIs, and [community_literature_and_datasets.md](references/community_literature_and_datasets.md) for API-verified literature, benchmarking studies, and public cohorts.

---

## 1. Pre-Flight Metadata & QC Gate (Always Run First)

1. **Normalize donor IDs and cite RRIDs.**
   - Convert unhyphenated IDs (`DonorID_nohyphen`, e.g. `HPAP019`) to canonical `HPAP-XXX` before joining metadata tables.
   - Cite donor RRIDs in all outputs and manuscripts (mandatory starting release **V2.0.1**, `2021-09-15`).
2. **Apply release revocations and replacements before selecting donors.**
   - Exclude revoked `HPAP-028` 10x scRNA-seq (`V1.0.2`, `2020-09-21/26`).
   - Confirm `HPAP-020`, `HPAP-029`, and `HPAP-034` use updated FASTQs (`V1.0.2`).
   - Confirm `HPAP-093` uses replaced scRNA-seq FASTQs (`V2.1.1`, `2022-06-15`).
   - Do not expect precomputed Cell Ranger outputs on PANC-DB: starting **V2.1.1**, PANC-DB hosts raw FASTQs only for genomic assays; legacy outputs are archived externally.
3. **Verify clinical diagnoses against release V4.0.0 (`2025-08-18`) or later.**
   - Five diagnoses were reclassified: `HPAP-010` (`T2DM LADA?` → `T1DM`), `HPAP-069` (`No Diabetes` → `T2DM`), `HPAP-141` (`No Diabetes` → `T1DM`), `HPAP-157` (`No Diabetes` → `T2DM`), `HPAP-181` (`T2DM` → `No Diabetes`).
   - Cross-check donor disease groups using the `pancreas-clinical-and-genetics` skill before running disease contrasts.
4. **Separate `cellranger 7.1.0` (`GRCh38`) from `3.1.0` (`hg19`) and Fluidigm C1.**
   - In `PancDB_scRNA-seq_metadata_2023-12-22.xlsx` (`101` rows, `100` unique donors):
     - `81` rows run `cellranger 7.1.0` with `GRCh38` / `refdata-gex-GRCh38-2020-A` (`ExpectedCells=5000`).
     - **`1` row (`HPAP-019` R21, `Beta cells`, `10X-Chromium-GEX-3p-v2`) runs `cellranger 3.1.0` with `hg19` / `hg19-3.0.0`.** Do not merge its count matrix directly with `GRCh38` matrices; realign FASTQs to `refdata-gex-GRCh38-2020-A` first.
     - `19` rows are `Fluidigm C1 800HT mRNA` (single-ended, `NA` for Cell Ranger metrics), including `HPAP-019` R20 (`HPAP-019` is the only donor with 2 rows in this sheet).
   - Ignore metadata typos cleanly: `Release` contains `2020-09-310` (`n=34`) and Excel serial `44531` (`2021-12-01`); `AOPID` mixes `AOPID:` and `APOID:`.

---

## 2. Platform & Modality Selection Boundary

Do not concatenate raw counts across the four HPAP islet single-cell transcriptomic modalities:

| Modality | Chemistry / Pipeline | Genome Build | Count Type | Primary Metadata File |
|---|---|---|---|---|
| UPenn 10x islet scRNA-seq | Chromium 3' v2 (`15`), v3 (`40`), v3.1 (`27`); `cellranger 7.1.0` (except `HPAP-019` R21 `3.1.0`) | `GRCh38` (`hg19` on `HPAP-019` R21) | 3' UMI counts | `PancDB_scRNA-seq_metadata_2023-12-22.xlsx` |
| UPenn islet Fluidigm C1 | `Fluidigm C1 800HT mRNA` (`19` rows, single-ended) | No Cell Ranger build recorded (`NA`) | Full-length C1 reads | `PancDB_scRNA-seq_metadata_2023-12-22.xlsx` |
| UPenn islet `snMultiome` (ATAC+RNA) | Chromium Next GEM Multiome ATAC+GEX (~7,000 IEQ, nuclei, 0.05% trypsin); `cellranger-arc-2.0.2` (`49` donors; GEX `28x90`) | `GRCh38` | Single-nucleus 3' UMI counts | `PancDB_snMultiome(ATAC+RNA)_Islets_metadata_2024-12-31.xlsx` |
| Stanford `Smart-seq2` (T2D donors only) | SONY FACS single cells in 384-well plates; `Smartseq 2`, paired-end `100` bp; `STAR` + `htseq` (Ensembl 100) | `GRCh38` | Full-length non-UMI read counts (`.txt`) | `PancDB_Stanford_scRNASeq_metadata_2025-04-21.xlsx` (`6,046` rows, `21` donors) |

Enforce these boundary rules:
1. **Treat `snMultiome` vs `scRNA-seq` as distinct assays.** Single-nucleus RNA contains higher intronic fraction and misses cytoplasmic transcripts relative to whole-cell 10x scRNA-seq.
2. **Do not pool 10x UMI counts with Stanford `Smart-seq2` read counts.** Account for platform, gene-length bias, and T2D-only cohort ascertainment separately; use explicit normalization and batch correction (or separate discovery and replication cohorts).
3. **Use the 2025 Stanford metadata file, not the 2022 file.** `PancDB_Stanford_scRNA-seq_metadata_2022-06-15.xlsx` is padded to `1,048,576` rows (`1,046,584` blank rows; only `1,991` real cells across 6 donors). The 2025 file supersedes it with `6,046` cells across `21` donors.
4. **Watch `snMultiome` README typos.** `ReagentKit` is truncated to `Chromium Next GEM Single Cell Multiome ATAC` (omits `+ Gene Expression`). In `README.xlsx`, R652 (`GEX.Median.UMI.counts.per.cell`) and R655 (`GEX.Q30.bases.in.UMI`) contain copy-paste descriptions; read values strictly by header name.

---

## 3. Workflow A: Official `HPAP-scRNA-seq-Workflow-2022` (Seurat / scSorter)

Use this workflow to reproduce the legacy PANC-DB islet scRNA-seq object (`hpap@67`, `36,601` genes, `AAB=10`, `CTL=31`, `T1D=9`, `T2D=17`; portal later expanded to `>270,000` cells from `>70` donors). Source: `faryabiLab/HPAP-scRNA-seq-Workflow-2022/index.Rmd`.

1. **Initialize Seurat object.**
   ```r
   panc <- CreateSeuratObject(counts = panc_data, min.cells = 3, min.features = 200)
   ```
   - **Known prose-vs-code mismatch:** Line 68 prose states *"at least three fifty features"*, whereas line 73 code executes `min.features = 200`. Document which threshold you use; `200` reproduces the published R Markdown.
2. **Compute mitochondrial fraction.**
   - Run `PercentageFeatureSet(panc, pattern = "^MT-")` and store as `percent.mt`.
3. **Remove doublets per donor with `scDblFinder`.**
   ```r
   panc.sce <- as.SingleCellExperiment(panc)
   panc.sce <- scDblFinder(panc.sce, samples = "sample_id", clusters = FALSE, BPPARAM = MulticoreParam(10))
   panc_seurat <- as.Seurat(panc.sce, counts = "counts", data = "logcounts")
   panc <- subset(panc_seurat, subset = scDblFinder.class == "singlet")
   ```
4. **Apply cell-level QC filter.**
   ```r
   panc_new <- subset(panc, subset = nFeature_RNA > 200 & nFeature_RNA < 9000 &
                        percent.mt < 25 & nCount_RNA < 100000)
   ```
   - Note: `index.Rmd` line 363 recomputes `panc[["percent.mt"]]` after `panc_new` is already created; do not rely on that post-hoc overwrite.
5. **Normalize with `SCTransform` (regressing mitochondrial %).**
   ```r
   panc_new_sct <- SCTransform(panc_new, method = "glmGamPoi",
                               variable.features.n = 3000,
                               vars.to.regress = "percent.mt", verbose = FALSE)
   ```
6. **Reduce dimensions and cluster.**
   ```r
   panc_new_sct <- RunPCA(panc_new_sct)
   panc_new_sct <- RunUMAP(panc_new_sct, dims = 1:20, verbose = FALSE)
   panc_new_sct <- FindNeighbors(panc_new_sct, dims = 1:20, verbose = FALSE)
   panc_new_sct <- FindClusters(panc_new_sct, resolution = 0.8, method = "igraph", verbose = FALSE)
   ```
7. **Annotate cell types with semi-supervised `scSorter`.**
   - Load marker table (`./annot/anno.csv`, dropping column 1; note this CSV is not publicly present on `main` at the time of inventory).
   - Extract `expr <- panc_new_sct@assays$SCT@data`.
   - Select `topgenes <- head(panc_new_sct@assays$SCT@var.features, 3000)` and retain genes detected in `>10%` of cells (`rowSums(expr[topgenes, ] != 0) > ncol(expr) * 0.1`).
   - Subset `expr` to `unique(c(anno$Marker, topgenes))` and run `rts <- scSorter(expr, anno)`.
   - Assign `panc_new_sct$cell_type <- rts$Pred_Type`.
   - Post-process composition plots: exclude `Unknown`, rename `Stellates_Mesenchymal` → `Stellates`, and rename `PP_Gamma` → `PP`.
8. **Verify annotations with the 20 canonical marker genes plotted in `FeaturePlot`.**
   - Acinar: `PRSS1`, `REG1A`, `CPA1`, `CPA2`
   - Alpha: `GCG`, `GC`, `TTR`
   - Beta: `INS`, `IAPP`
   - Epsilon: `GHRL`
   - Stellate / Mesenchymal: `COL1A1`, `PDGFRB`, `RGS10`, `THY1`
   - Endothelial: `VWF`, `CD93`
   - PP / Gamma: `PPY`
   - Delta: `SST`
   - Immune: `NCF2`, `PTPRC`
9. **Account for Workflow A limitations before inference.**
   - Workflow A does **not** perform ambient RNA removal (`SoupX` / `CellBender`).
   - Workflow A does **not** perform cross-donor batch integration (`Harmony` / Seurat `RPCA` / `CCA`).
   - For high-ambient-RNA pancreatic acinar/endocrine samples or multi-chemistry datasets (`v2`/`v3`/`v3.1`), prefer Workflow B or Workflow E.

---

## 4. Workflow B: Gaulton Lab Companion Pipeline (`Gaulton-Lab/HPAP-scRNA-seq`)

Use this companion path (Elgamal et al., *Diabetes* 2023, `10.2337/db23-0130`, `PMID:37582230`; 65 HPAP donors, 192,203 cells, 1,701 DEGs; earlier bioRxiv `10.1101/2023.02.03.526994`; `www.isletgenomics.org`) when ambient RNA removal, donor-level pseudobulk DE, or `Azimuth` label transfer is needed.

1. Run `HPAP-Initial-Clustering.R` — Cell Ranger on raw FASTQs, basic filtering, batch correction, and initial clustering.
2. Run `HPAP-SoupX.R` — ambient RNA decontamination per individual donor sample (critical in pancreas due to abundant `PRSS1`/`REG1A`/`INS` leakage).
3. Run `HPAP-Scrublet.R` (calls `Python_Scrublet_Script.py`) — doublet modeling and removal per sample.
4. Run `HPAP-Post-Processing.R` — cleanup and final clustering.
5. Run `HPAP-DESeq.R` — donor-level pseudobulk count aggregation per cluster and `DESeq2` differential expression.
6. Optional: Run `HPAP-Azimuth-Reference.R` — format the final Seurat object into an `Azimuth` reference for mapping new islet datasets.

---

## 5. Workflow C: `CELLxGENE` Interactive Viewer Rules

Use `CELLxGENE` only for exploratory inspection of hosted `.h5ad` objects (`Seurat` `.rds` converted to `AnnData` `.h5ad`).

1. **Inspect embeddings and metadata.** View UMAP, t-SNE, or PCA; color or subset by `cell_type`, `disease_state`, `hpap_id`, continuous gene expression, lasso selection, or bivariate scatterplots (e.g., `INS` vs `GCG` to spot doublets).
2. **Respect the 50,000-cell differential expression cap.** PANC-DB `CELLxGENE` interactive DE enforces a hard upper limit of **50,000 total cells** across population 1 + population 2 (`getting_started/index.html`). Subset or use offline pseudobulk for larger comparisons.
3. **Never treat interactive DE p-values as valid biological inference.** Standard `CELLxGENE` runs cell-level Welch's t-tests that treat every cell as independent and ignore donor pseudoreplication. For publishable disease or trait DE, always aggregate counts to donor-level pseudobulk and run `DESeq2` (`HPAP-DESeq.R` or `PanKbase/EasyDE`).

---

## 6. Workflow D: `TooManyCells` v3.0.0.0 & `TooManyPeaks`

Use `faryabiLab/too-many-cells` (Haskell, GPL-3.0; Schwartz et al., *Nat Methods* 2020 & *Cell Reports* 2021) for divisive spectral hierarchy trees, rare-subpopulation detection, clade diversity, and `TooManyPeaks` scATAC-seq analysis.

### Installation Constraint
- Use **Nix** or **Docker** (`default.nix`, `docker.nix`). Haskell `stack` is **unsupported** for `too-many-cells >= v2.0.0.0`.
- Parallelize with Haskell runtime flags `+RTS -N<threads>`.

### Step-by-Step CLI Workflow

1. **Build the divisive Newman-Girvan modularity tree (`make-tree`).**
   - Input via `--matrix-path <dir_or_csv>` (repeat flag to merge matrices; directory expects `matrix.mtx`, `genes.tsv`, `barcodes.tsv`).
   - Supply `--labels-file labels.csv` (`item,label` header), or pair `-Z <label>` with each `-m` matrix plus `--labels-output`.
   - Default normalization is **TF-IDF**. In v3.0.0.0, chain composable `--normalization` flags (`QuantileNorm`, `MinMaxNorm`, `TransposeNorm`, `UQNorm`, `NoneNorm`); e.g.:
     ```bash
     too-many-cells make-tree \
       --matrix-path ./filtered_feature_bc_matrix \
       --labels-file labels.csv \
       --normalization QuantileNorm \
       --normalization TransposeNorm \
       --normalization MinMaxNorm \
       --normalization TransposeNorm \
       --output out_tree +RTS -N8
     ```
   - Partitioning stops recursively when Newman-Girvan modularity `Q <= 0` or falls below `--min-modularity`.
   - Key outputs: `cluster_tree.json`, `cluster_info.csv`, `node_info.csv`, `cluster_diversity.csv`, `clumpiness.csv`, `dendrogram.svg`.
2. **Prune and re-plot without rebuilding — always pass `--prior`.**
   - **Rule:** Without `--prior <out_dir>`, every visualization rerun recomputes the entire spectral clustering tree from scratch.
   - Use `--smart-cutoff 4 --min-size 1` (`--smart-cutoff` enables a `4×` MAD-based minimum node size; the numeric value passed to `--min-size`, `--max-proportion`, or similar cutoff flag is ignored when `--smart-cutoff` is active).
   ```bash
   too-many-cells make-tree \
     --prior out_tree \
     --matrix-path ./filtered_feature_bc_matrix \
     --labels-file labels.csv \
     --smart-cutoff 4 --min-size 1 \
     --draw-node-number \
     --draw-leaf "DrawItem DrawDiversity" \
     --output out_pruned
   ```
   - Avoid `too-many-cells interactive` except for quick checks; upstream docs mark it as legacy and slow.
3. **Run differential expression (`differential`, uses `edgeR`).**
   - Requires both `--matrix-path` and `--prior`. Writes CSV to `stdout`.
   - Compare explicit node groups with `-n "([ref_nodes], [target_nodes])"` (node IDs from `--draw-node-number`); pass `-n "([], [])"` to test every node vs all other cells with `--top-n`.
   - Filter within node comparisons using `--labels "([\"LabelA\"], [\"LabelA\"])"`. Plot single features with `--features` and `--plot-output`.
4. **Compare clade diversity across trees (`diversity`).**
   - Uses plural **`--priors`** (not `--prior`), repeated once per tree directory:
     ```bash
     too-many-cells diversity --priors out1 --priors out2 -o out_diversity_stats
     ```
5. **Compute tree pseudotime (`paths`).**
   ```bash
   too-many-cells paths --prior out_pruned --labels-file labels.csv -o out_paths
   ```
6. **Optional entrypoints:** `classify` (cosine-similarity scoring of single cells against bulk reference bedGraphs/matrix via `--reference-file`), `spatial` (v3.0.0.0 cell-cell spatial relationships via `-j spatial.csv` and feature matrix).
7. **Run `TooManyPeaks` for scATAC-seq (paired with `pancreas-epigenomics`).**
   - Build tree with `--lsa 50 --normalization NoneNorm`.
   - Call node peaks via `too-many-cells peaks --prior ./out --labels-file ./out/labels.csv -f fragments.tsv.gz --genome <chrom_sizes> --bedgraph --all-nodes --peak-node <id> -o out_peaks`.
   - Find enriched motifs via `too-many-cells motifs --diff-file ./diff_out.csv --motif-genome <genome.fa> --top-n 1000 --motif-command "findMotifs.pl %s fasta %s" -o motifs` (HOMER recommended over default MEME for speed).

---

## 7. Workflow E: PanKbase Preprocessing & Pseudobulk Inference

Use these official PanKbase Snakemake/Nextflow repos when integrating HPAP with IIDP/Prodo or running donor-level statistical DE:

1. **Upstream droplet QC & integration:**
   - `PanKbase/snRNAseq-NextFlow`: `STARsolo` QC, `emptyDrops_wCellBender.R`, and barcode rank plots.
   - `PanKbase/PanKbase-scRNA-seq`: modified `CellBender`, `HTODemux`, `DoubletFinder`, and integration benchmarking (v3.3 islet map, Zenodo `15596314`).
2. **Donor-level pseudobulk DE (`PanKbase/EasyDE`, Snakemake, 9 steps):**
   - Pipeline: `01` validate config → `02` filter/preflight → `03` base `DESeq2` → `04` `RUVSeq` (`RUVg`) + `k` selection → `05` final `DESeq2` with `W` factors → `06` `fGSEA` → `07` optional signature benchmark (`fgsea::fora`) → `08` aggregate + HTML drilldowns → `09` summary heatmap.
   - **Mandatory QC gates enforced automatically in step 02:**
     - `min_cells_per_sample = 20`.
     - Random seeded donor deduplication in unpaired mode.
     - `min_group >= 3` donors per group.
     - Zero-inflation check triggering `poscounts` size factors for sparse matrices.
     - Logical-to-factor coercion for autoantibody columns (`GADA`, `IA-2`, `IAA`, `ZnT8`).
     - Second-pass `droplevels()` covariate validation to avoid rank deficiency.
   - **`RUVSeq` (`RUVg`) controls (unpaired mode only):**
     - Negative control genes: base `DESeq2` `p > 0.5` (`ruvseq.empirical_pval_threshold`).
     - Tests `k = 1..10` (`ruvseq.max_latent_factors`) and picks elbow of the RLE one-way ANOVA F-statistic curve.
     - Excludes any `W` factor associated with the contrast variable via omnibus F-test (`lm(W ~ variable)` vs `lm(W ~ 1)`, `raw p < 0.05`).
     - Falls back gracefully to base `DESeq2` (`success_base_only`) on `RUVSeq` rank deficiency; step 08 records `model` (`"RUVseq"` or `"Base"`) and `formula`.
   - **Paired mode (`paired_analysis: true`):** Fits `~ donor_accession + treatment` and **automatically skips `RUVSeq` (steps 04–05)** to avoid absorbing biological signal.
   - **Continuous contrasts:** Leave `control_grp` and `experimental_grp` blank (e.g., Age, BMI, HbA1c).
   - **Effect shrinkage & GSEA:** Reports MLE and `apeglm`-shrunk LFCs with BH-adjusted p-values; `fGSEA` excludes `RPL`, `RPS`, and `MT-` genes.
3. **Pseudobulk cell-type markers (`PanKbase/Easy_CM`, Snakemake, 6 steps):**
   - Consumes `cell_mtx/` and `allbut_mtx/` TSVs inside the `EasyDE` micromamba environment.
   - Fits paired `~ subtype + sample` (interest vs all other cells in the same donor), filters `>=5` counts in `>=25%` of interest samples, deduplicates donors with `set.seed(123)`, shrinks LFCs with `apeglm`, and runs `fGSEA` (Reactome + KEGG).
4. **Exploratory pseudobulk PCA (`PanKbase/PanKbase-RNA-expression-PCA-Explorer`):**
   - Shiny app for pseudobulk CPM PCA inspection (`https://pankbase.org/pca-explorer.html`).

---

## 8. `HPAP-Native` vs `Community-Enhanced` Standards & External Cohorts

Always label whether an analysis step reproduces an **HPAP-native** portal workflow or adopts a **community-enhanced** best practice or external cohort (full verified tables in [community_literature_and_datasets.md](references/community_literature_and_datasets.md)):

| Step / Resource | `HPAP-Native` (PANC-DB / faryabiLab) | `Community-Enhanced` Standard / Verified Benchmark |
|---|---|---|
| Ambient RNA removal | None in `HPAP-scRNA-seq-Workflow-2022` | `SoupX` (Young 2020) or `CellBender` (Fleming 2023) on raw unfiltered matrices to remove `INS`/`GCG`/`SST`/`PRSS1` leakage |
| Doublet detection | `scDblFinder` per donor (Germain 2021) | `scDblFinder` or `Scrublet` per library/sample (`Gaulton-Lab`, `PanKbase-scRNA-seq`); cannot detect homotypic doublets |
| Batch integration | None in `HPAP-scRNA-seq-Workflow-2022` | `Harmony` (Korsunsky 2019), Seurat v4 `WNN` / v5 bridge (Hao 2021, 2024), or `Luecken 2022` benchmark metrics (`scANVI`/`Scanorama`/`scVI`) |
| Differential expression | `CELLxGENE` Welch's t-test (50k cap; ignores donor!) or `TooManyCells` `edgeR` node DE | Donor-level pseudobulk `DESeq2` (Love 2014) + `RUVSeq` (Risso 2014) + `apeglm` (Zhu 2019) + `fgsea` (Korotkevich 2016) via `PanKbase/EasyDE`; justified by `Squair 2021` & `Zimmerman 2021` pseudoreplication benchmarks |
| Bulk deconvolution | `MuSiC` (Wang 2019): `β >= 70%`, `α >= 85%` (V2.1.0 purity QC) | Keep `MuSiC` thresholds before comparing sorted bulk vs scRNA-derived pseudobulk |
| Tree clustering | `TooManyCells` (Schwartz 2020) & `TooManyPeaks` (Schwartz 2021) | Pair tree discovery with donor-level clumpiness/composition & pseudobulk DE before biological claims |
| Core HPAP atlases | `hpap@67` / portal `>270k` cells; `Fasolino 2022` (24 donors, `GSE148073`, CELLxGENE 65,266 cells, incl. flagged `HPAP-028`) | `Patil 2023` (`PMID:37188822`), `Elgamal 2023` (65 donors, 192,203 cells, `1,701` DEGs), `Manduchi/Kaestner 2024` (0 enterovirus B reads in 243 bulk + 79 scRNA libs), `Vu/Parker 2026` PanKbase Integrated Map (140 donors, 448,935 cells, preprint) |
| External adult cohorts | — | **`Melton/Gaulton 2025` *Sci Adv*** (`GSE273597`/`273594`/`273598`, exact paper for local `GSE273597`: 32 nPOD **whole-pancreas** donors, 853,005 cells — check overlap with HPAP `allocation_via=nPOD`); `Bandesh/Stitzel 2026` (`GSE221156`, 48 donors, 245,878 cells); classic `Segerstolpe`/`Baron`/`Muraro`/`Xin`/`Lawlor`/`Enge`; `Kang 2023` (snRNA vs scRNA); `Weng 2023` |
| **Segregate (do NOT pool w/ adult T1D/T2D)** | — | `Olaniru 2023` (fetal 8–20 PCW overall; GEO `GSE197064`/`GSE197317`: 12–20 PCW), `Balboa 2022` (SC-islets/xenograft, `GSE167880`), `Mummey 2026` (CF/CFRD contrast), `Tritschler 2022` (cross-species), `Mereu/Eils 2026` (mixed fetal+adult, separate fetal before adult benchmarking) |

---

## 9. Common Failure Modes & Hard Rules

| Mistake | Impact | Required Action |
|---|---|---|
| Merging `HPAP-019` R21 with other 10x donors | `hg19` (`cellranger 3.1.0`) vs `GRCh38` (`7.1.0`) gene-symbol/build drift | Realign `HPAP-019` R21 FASTQs to `refdata-gex-GRCh38-2020-A` or exclude |
| Using `HPAP-028` or pre-V2.1.1 `HPAP-093` | Low-quality revoked data or wrong donor FASTQs | Exclude `HPAP-028`; confirm V2.1.1 `HPAP-093` replacement |
| Pooling 10x, `snMultiome`, and `Smart-seq2` raw counts | Severe UMI/read-length/nuclear-fraction/T2D-cohort confounding | Analyze separately or apply explicit normalization + batch correction |
| Treating local `GSE273597` as isolated HPAP islets | Whole-pancreas nPOD tissue (high acinar share) & possible nPOD overlap | Cite `Melton/Gaulton 2025` *Sci Adv* (`PMID:40929272`); deduplicate vs `allocation_via=nPOD` |
| Reporting `CELLxGENE` DE p-values as donor significance | Ignores donor pseudoreplication (`Squair 2021`); fails above `50,000` cells | Run `HPAP-DESeq.R` or `PanKbase/EasyDE` pseudobulk |
| Running `TooManyCells` without `--prior` | Recomputes entire spectral tree on every plot tweak | Pass `--prior <out_dir>` for pruning, plotting, `differential`, `paths` |
| Running `EasyDE` with `RUVSeq` in paired mode | Redundant with donor blocking; removes biological signal | Set `paired_analysis: true` to skip steps 04–05 |
| Treating `HPAP-scRNA-seq-Workflow-2022` prose as code | Sets `min.features = 350` instead of actual `200` | Record explicit threshold; code runs `min.features = 200` |
| Using `2022-06-15` Stanford scRNA-seq spreadsheet | Loads `1,046,584` blank padded rows and misses 15 donors | Use `PancDB_Stanford_scRNASeq_metadata_2025-04-21.xlsx` |
| Citing local `1-s2.0-S1550413122005009-main.pdf` as HPAP | That PDF is Olaniru et al. 2023 fetal 8–20 PCW overall (GEO `GSE197064`/`GSE197317`: 12–20 PCW) | Cite `Kaestner 2019`, `Fasolino 2022`, `Patil 2023`, or `Elgamal 2023` |
