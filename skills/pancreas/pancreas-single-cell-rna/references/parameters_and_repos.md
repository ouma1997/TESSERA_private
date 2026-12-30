# Parameters, Canonical Markers, Repositories, and Release Notes

Reference sheet for [SKILL.md](../SKILL.md) (`pancreas-single-cell-rna`). All values come from `faryabiLab/hpap-public`, official companion GitHub repositories, and local `PancDB_metadata.zip` (`README.xlsx` V4.1.1, `2026-11-17`).

---

## 1. Assay Metadata & Alignment Parameters (`PancDB_metadata.zip`)

| Assay / Sheet | Rows / Donors | Lab / Site | Reagent Kit / Platform | Alignment / Pipeline | Genome Build | Key Anomalies |
|---|---|---|---|---|---|---|
| `PancDB_scRNA-seq_metadata_2023-12-22.xlsx` (sheet `Default`, 48 cols) | 101 rows / 100 donors (`HPAP-019` has 2 rows) | Kaestner Lab / UPenn | `10X-Chromium-GEX-3p-v3` (40), `v3.1` (27), `v2` (15); `Fluidigm C1 800HT mRNA` (19, SE); HiSeq/NovaSeq | `cellranger 7.1.0` (`81` rows, `ExpectedCells=5000`); `cellranger 3.1.0` (`1` row: `HPAP-019` R21, `Beta cells`, `v2`); `NA` (`19` C1 rows) | `GRCh38` / `refdata-gex-GRCh38-2020-A` (81); `hg19` / `hg19-3.0.0` (1: `HPAP-019` R21); `NA` (19) | `Release` typo `2020-09-310` (n=34) & serial `44531` (`2021-12-01`); `AOPID`/`APOID` mix; `DonorID_nohyphen` col |
| `PancDB_snMultiome(ATAC+RNA)_Islets_metadata_2024-12-31.xlsx` (sheet `pancDB-multiome-20241231.metada`, 70 cols) | 49 rows / 49 donors | Kaestner Lab / UPenn | `Chromium Next GEM Single Cell Multiome ATAC` *(truncated; lacks `+ Gene Expression`)*; NovaSeq S2/S1/SP; ATAC `50x49`/`51x51`/`100x100`, GEX `28x90` | `cellranger-arc-2.0.2` (all 49 rows); checksums populated for all 49 rows | `GRCh38` | `README.xlsx` copy-paste typos on R652 (`GEX.Median.UMI.counts.per.cell`) & R655 (`GEX.Q30.bases.in.UMI`); SOP `imp_p7.html` vs `Data_Path` `protocol=8` |
| `PancDB_Stanford_scRNASeq_metadata_2025-04-21.xlsx` (sheet `Sheet1`, 13 cols) | 6,046 rows / 21 T2D-cohort donors | Kim Lab / Stanford | `Smartseq 2`, PE `100` bp; `NovaSeq 6000 S4` (4,055), `S2 v1.5` (1,991) | `STAR (--outFilterMultimapNmax 20, --outFilterMismatchNmax 999, --outFilterMismatchNoverLmax 0.04)` + `htseq (count, Ensembl 100 GTF)` → `.txt` | `GRCh38` | Supersedes `2022-06-15` file (`1,048,576` padded rows; `1,046,584` blank; `1,991` real cells, 6 donors) |

Stanford 2025 donor list (21 donors): `HPAP-051`, `052`, `053`, `054`, `057`, `058`, `059`, `062`, `063`, `065`, `074`, `075`, `077`, `079`, `081`, `090`, `106`, `116`, `118`, `121`, `124`.

`scRNA-seq` Cell Ranger QC column group (21 metrics in `README.xlsx` R24–R72): `ExpectedCells`, `EstimatedNumberOfCells`, `MeanReadsPerCell`, `MedianGenesPerCell`, `NumberOfReads`, `ValidBarcodes`, `SequencingSaturation`, `Q30BasesInBarcode`, `Q30BasesInRnaRead` (header `Q30BasesInRNARead`), `Q30BasesInSampleIndex`, `Q30BasesInUmi` (header `Q30BasesInUMI`), `ReadsMappedToGenome`, `ReadsMappedConfidentlyToGenome`, `ReadsMappedConfidentlyToIntergenicRegions`, `ReadsMappedConfidentlyToIntronicRegions`, `ReadsMappedConfidentlyToExonicRegions`, `ReadsMappedConfidentlyToTranscriptome`, `ReadsMappedAntisenseToGene`, `FractionReadsInCells`, `TotalGenesDetected`, `MedianUmiCountsPerCell` (header `MedianUMICountsPerCell`), plus 8 undocumented QC metrics: `MitoMeanPct`, `MitoMedianPct`, `MitoQ25Pct`, `MitoQ75Pct`, `MitoSdPct`, `RankCor`, `NcountCor`, `NfeatCor`.

---

## 2. `HPAP-scRNA-seq-Workflow-2022` Exact Parameters (`index.Rmd`)

| Step | Function / Code | Exact Parameters | Notes |
|---|---|---|---|
| Dataset | `hpap@67` (April 2022) | `36,601` genes; `AAB=10`, `CTL=31`, `T1D=9`, `T2D=17` | Portal later expanded to `>270,000` cells from `>70` donors |
| Object init | `CreateSeuratObject` | `min.cells = 3, min.features = 200` | **Mismatch:** line 68 prose says `"three fifty"`, line 73 code runs `200` |
| Mito % | `PercentageFeatureSet` | `pattern = "^MT-"` | Re-assigned to `panc` at line 363 *after* `panc_new` subsetting |
| Doublet detection | `scDblFinder::scDblFinder` | `samples="sample_id", clusters=FALSE, BPPARAM=MulticoreParam(10)` | Converted via `as.SingleCellExperiment` / `as.Seurat(counts="counts", data="logcounts")` |
| Doublet filter | `subset` | `scDblFinder.class == "singlet"` | — |
| Cell QC filter | `subset` | `nFeature_RNA > 200 & nFeature_RNA < 9000 & percent.mt < 25 & nCount_RNA < 100000` | No SoupX/CellBender; no Harmony/RPCA/CCA integration |
| Normalization | `SCTransform` | `method = "glmGamPoi", variable.features.n = 3000, vars.to.regress = "percent.mt"` | — |
| Embedding | `RunPCA` → `RunUMAP` | `dims = 1:20` (re-run with `reduction = "pca", dims = 1:20` at line 651) | — |
| Clustering | `FindNeighbors` → `FindClusters` | `dims = 1:20`; `resolution = 0.8, method = "igraph"` | — |
| Annotation | `scSorter(expr, anno)` | `expr = SCT@data`; `topgenes = head(var.features, 3000)` filtered to `>10%` cells (`> ncol(expr)*.1`); `picked_genes = unique(c(anno$Marker, topgenes))` | Reads `./annot/anno.csv`, drops col 1 (`anno.csv` returned HTTP 404 on GitHub `main` and was not inspected) |
| Label cleanup | Post-`scSorter` bar plot | Exclude `Unknown`; `Stellates_Mesenchymal` → `Stellates`; `PP_Gamma` → `PP` | Stored in `panc_new_sct_umap$cell_type` |

### Canonical 20-Gene Marker List (`index.Rmd` lines 707–710)

| Cell Type | Markers |
|---|---|
| Acinar | `PRSS1`, `REG1A`, `CPA1`, `CPA2` |
| Alpha | `GCG`, `GC`, `TTR` |
| Beta | `INS`, `IAPP` |
| Epsilon | `GHRL` |
| Stellate / Mesenchymal | `COL1A1`, `PDGFRB`, `RGS10`, `THY1` |
| Endothelial | `VWF`, `CD93` |
| PP / Gamma | `PPY` |
| Delta | `SST` |
| Immune | `NCF2`, `PTPRC` |

---

## 3. `Gaulton-Lab/HPAP-scRNA-seq` Step Table

| Step Script | Role |
|---|---|
| `HPAP-Initial-Clustering.R` | Cell Ranger on raw FASTQs, basic filtering, batch correction, initial clustering |
| `HPAP-SoupX.R` | Per-sample ambient RNA removal (`SoupX`) |
| `HPAP-Scrublet.R` / `Python_Scrublet_Script.py` | Per-sample doublet modeling and removal (`Scrublet`) |
| `HPAP-Post-Processing.R` | Cleanup and final clustering |
| `HPAP-DESeq.R` | Donor-level pseudobulk matrix generation per cluster and `DESeq2` DE |
| `HPAP-Azimuth-Reference.R` | Convert final Seurat object into an `Azimuth` reference |

---

## 4. `TooManyCells` v3.0.0.0 & `TooManyPeaks` CLI Reference

Source: `faryabiLab/too-many-cells` (`master/README.org`, license `GPL-3.0`). Install via Nix or Docker (`stack` unsupported for `>= v2.0.0.0`). Runtime parallelism: `+RTS -N<threads>`.

| Entrypoint | Purpose | Key Flags Verified |
|---|---|---|
| `make-tree` | Divisive spectral clustering (Newman-Girvan modularity, stops at `Q <= 0` or `--min-modularity`) | `--matrix-path`/`-m` (dir or CSV, repeatable), `--labels-file`, `-Z` + `--labels-output`, `--normalization` (default TF-IDF; composable v3.0.0.0: `QuantileNorm`, `MinMaxNorm`, `TransposeNorm`, `UQNorm`, `NoneNorm`), `--min-modularity`, `--min-size`, `--max-proportion`, `--smart-cutoff` (e.g. `4`, overrides numeric value of `--min-size`/`--max-proportion`), `--filter-thresholds "(250, 1)"`, `--prior`, `--draw-node-number`, `--draw-leaf "DrawItem DrawDiversity"`, `--lsa 50` (for scATAC-seq), `--output`/`-o` |
| `interactive` | Legacy GUI tree plot | `--prior`, `--labels-file` *(slow; limited use recommended)* |
| `differential` | `edgeR` DE between node sets (writes CSV to `stdout`) | `--matrix-path`, `--prior`, `--filter-thresholds`, `-n "([ref],[target])"` (or `"([],[])"` for all nodes vs rest), `--labels "([\"A\"],[\"A\"])"`, `--labels-file`, `--top-n`, `--features`, `--plot-output`, `+RTS -N<k>` |
| `diversity` | Clade diversity / rarefaction across trees (Shannon/Simpson/Gini) | **`--priors`** (plural, repeated per tree dir), `-o` |
| `paths` | Tree-based pseudotime / 1D path distances | `--prior`, `--labels-file`, `-o` |
| `classify` | Cosine-similarity cell scoring vs bulk references | `--reference-file` (repeatable bedGraphs, or single matrix with `--single-reference-matrix`), `-m`, `--normalization "NoneNorm"`, `--blacklist-regions-file` |
| `spatial` | v3.0.0.0 spatial cell-cell relationships & projections | `-j spatial.csv` + feature matrix (outputs `projections/` & `relationships/`) |
| `peaks` | `TooManyPeaks` node fragment extraction & peak calling | `--prior`, `--labels-file`, `-f fragments.tsv.gz`, `--genome` (`chrN\tSIZE`), `--bedgraph`, `--all-nodes`, `--peak-node`, `--peak-node-labels`, `-o` |
| `motifs` | Motif enrichment on differential peaks | `--diff-file`, `--motif-genome` (FASTA), `--top-n`, `--motif-command` (e.g. `"homer/homer-4.9/bin/findMotifs.pl %s fasta %s"`, faster than default MEME), `-o` |

`make-tree` output files: `cluster_tree.json`, `cluster_info.csv`, `node_info.csv`, `cluster_diversity.csv`, `clumpiness.csv`, `dendrogram.svg` (rename for PNG/PS etc.). `peaks` output files: `cluster_fragments/`, `cluster_bedgraphs/`, `cluster_peaks/union.bdg`, `cluster_peaks/union_fragments.tsv.gz`, `cluster_peaks/`.

Composable v3.0.0.0 normalization example from `README.org`:
`--normalization QuantileNorm --normalization TransposeNorm --normalization MinMaxNorm --normalization TransposeNorm`.

Note: R wrapper `GregorySchwartz/tooManyCellsR` is referenced upstream.

---

## 5. `PanKbase` Downstream Workflow Parameters

| Repo | Engine / Env | Key Parameters & Rules |
|---|---|---|
| `PanKbase/snRNAseq-NextFlow` | Nextflow | `STARsolo` QC, `emptyDrops_wCellBender.R`, barcode rank plots |
| `PanKbase/PanKbase-scRNA-seq` | Nextflow / Python / R | Modified `CellBender`, `HTODemux`, `DoubletFinder`, integration metrics; v3.3 islet map (`Zenodo 15596314`) |
| `PanKbase/EasyDE` | Snakemake (9 steps), `EasyDE` micromamba env | `min_cells_per_sample = 20`; random seeded donor dedup (unpaired); `min_group >= 3`; zero-inflation `poscounts`; logical→factor coercion for AAb columns; second-pass `droplevels()`; `RUVg` negative controls (`base DESeq2 p > 0.5`, `ruvseq.empirical_pval_threshold`), `k = 1..10` (`ruvseq.max_latent_factors`) chosen at RLE ANOVA F-statistic elbow; omnibus F-test (`lm(W ~ variable)` vs `lm(W ~ 1)`) drops contrast-associated `W` (`raw p < 0.05`); fallback to base `DESeq2` (`success_base_only`) on rank deficiency; paired mode (`~ donor_accession + treatment`, `paired_analysis: true`) skips steps 04–05 (`RUVSeq`); blank `control_grp`/`experimental_grp` triggers continuous contrast; MLE + `apeglm` LFCs + BH padj; `fGSEA` excludes `RPL`/`RPS`/`MT-`; optional `fgsea::fora` benchmark |
| `PanKbase/Easy_CM` | Snakemake (6 steps), `EasyDE` micromamba env | Inputs `data/counts/{cell_mtx,allbut_mtx}/{CellType}_persample_RNA_counts.tsv` from `EasyPseudobulk` + `data/sample_metadata.csv`; paired `~ subtype + sample` (interest vs all other cells in donor); filter `>=5` counts in `>=25%` of interest samples; donor dedup `set.seed(123)`; `apeglm` LFC shrinkage; optional `fGSEA` (Reactome+KEGG) |
| `PanKbase/PanKbase-RNA-expression-PCA-Explorer` | R Shiny | Pseudobulk CPM PCA explorer (`https://pankbase.org/pca-explorer.html`) |

---

## 6. Verified Repositories, URLs, DOIs, and Papers

| Resource | URL / Identifier |
|---|---|
| PANC-DB Analysis Page *(Imperva JS stub on headless HTTP)* | `https://hpap.pmacs.upenn.edu/analysis` |
| PANC-DB Public Assets | `https://github.com/faryabiLab/hpap-public` |
| PANC-DB Archive / Revoked Legacy Releases | `https://pub-data.faryabilab.com/hpap-history/` |
| HPAP scRNA-seq Workflow (2022) | `https://github.com/faryabiLab/HPAP-scRNA-seq-Workflow-2022` |
| Gaulton Lab HPAP scRNA-seq | `https://github.com/Gaulton-Lab/HPAP-scRNA-seq` (`www.isletgenomics.org`) |
| TooManyCells / TooManyPeaks | `https://github.com/faryabiLab/too-many-cells` (upstream: `GregorySchwartz/too-many-cells`) |
| PanKbase EasyDE | `https://github.com/PanKbase/EasyDE` |
| PanKbase Easy_CM | `https://github.com/PanKbase/Easy_CM` |
| PanKbase PCA Explorer | `https://github.com/PanKbase/PanKbase-RNA-expression-PCA-Explorer` (`https://pankbase.org/pca-explorer.html`) |
| PanKbase snRNAseq-NextFlow | `https://github.com/PanKbase/snRNAseq-NextFlow` |
| PanKbase-scRNA-seq | `https://github.com/PanKbase/PanKbase-scRNA-seq` (`Zenodo 15596314`) |

### Papers & DOIs
- **Kaestner et al. (2019)**, *Diabetes* — HPAP program design: `10.2337/db19-0058`
- **Schwartz et al. (2020)**, *Nature Methods* — TooManyCells: `10.1038/s41592-020-0748-5`
- **Schwartz et al. (2021)**, *Cell Reports* — TooManyPeaks: `10.1016/j.celrep.2021.109575`
- **Fasolino et al. (2022)**, *Nature Metabolism* 4(2):284–299 — HPAP T1D single-cell multi-omics: `10.1038/s42255-022-00531-x` (`PMID:35228745`, `PMC8938904`, `GSE148073`)
- **Shapira et al. (2022)**, *Cell Metabolism* 34(12):1906–1913 — HPAP T2D phenotyping: `10.1016/j.cmet.2022.09.013` (`PMID:36206763`, `PMC9742126`)
- **Patil et al. (2023)**, *Nature Metabolism* — HPAP islet scRNA-seq resource: `10.1038/s42255-023-00806-x` (`PMID:37188822`, `PMC10731597`)
- **Elgamal et al. (2023)**, *Diabetes* — Gaulton Lab islet reference map: `10.2337/db23-0130` (`PMID:37582230`, `PMC10588282`; earlier bioRxiv `10.1101/2023.02.03.526994`)
- **Picelli et al. (2014)**, *Nature Protocols* 9:171–181 — Smart-seq2 protocol (cited by Stanford SOP)
- **Exclusion note:** Local PDF `1-s2.0-S1550413122005009-main.pdf` is **Olaniru et al. (2023)**, *Cell Metabolism* 35:184–199 (`10.1016/j.cmet.2022.11.009`, `PMID:36513063`), fetal 8–20 PCW overall (GEO `GSE197064`/`GSE197317`: 12–20 PCW) — **not** an HPAP/PANC-DB methods paper. See [community_literature_and_datasets.md](community_literature_and_datasets.md) for the full verified literature and dataset tables.

---

## 7. Relevant PANC-DB Release Milestones (`history/index.html`)

| Release | Date | Impact on scRNA-seq / snMultiome / TooManyCells |
|---|---|---|
| `V1.0.2` | 2020-09-21/26 | Revoked low-quality `HPAP-028` 10x scRNA-seq; updated `HPAP-020/029/034` FASTQs; Treg folders permanently removed |
| `V2.0.1` | 2021-09-15 | **Mandatory RRID donor citations**; added Stanford T2D scRNA-seq |
| `V2.1.1` | 2022-06-15 | **FASTQ-only policy** for genomic assays (legacy Cell Ranger outputs archived); replaced incorrect `HPAP-093` scRNA-seq FASTQs |
| `V3.1.3` | 2025-04-15 | Added Islet `snMultiome` (ATAC+RNA) release |
| `V4.0.0` | 2025-08-18 | **5 donor diagnoses reclassified:** `HPAP-010`, `HPAP-069`, `HPAP-141`, `HPAP-157`, `HPAP-181` |
| `V4.0.1` | 2025-12-10 | Donors through `HPAP-196` live |
| `V4.1.1` | 2026-11-17 | Donors through `HPAP-219` live (`221` accepted) |
