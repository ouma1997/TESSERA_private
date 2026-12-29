---
name: pancreas-analysis-router
description: Entrypoint router and universal QC guardrails for all HPAP (Human Pancreas Analysis Program) and PANC-DB analysis tasks. Trigger whenever a user asks about HPAP donors, PANC-DB `/analysis` modules, clinical summaries, HbA1c, C-peptide, autoantibodies (GADA, IA-2A, ZnT8A, IAA), HLA, GRS/ancestry, WGS/WES, perifusion (UPenn or Vanderbilt), OCR, calcium imaging, Patch-seq, islet sorting/viability, scRNA-seq, TooManyCells, CELLxGENE, PanKbase EasyDE/Easy_CM, snMultiome, bulk RNA-seq, ATAC-seq, scATAC-seq, WGBS/EM-Seq/ONT methylome, WashU Epigenome Browser, PanKgraph SuSiE/coloc, TissueLab H&E histology, CyTOF, IMC/AnnoSpat, CODEX, flow cytometry, tetramer FACS, BCR-seq, TCR-seq, CITE-seq, TEA-seq, RRID citation, release revocations (V1.0.1–V4.1.1), or local `00.dataset/` HPAP files — even if the user does not name a specific modality skill.
---

# Pancreas Analysis Router

Route any HPAP or PANC-DB analysis task to the correct modality skill and enforce universal data-integrity, privacy, and citation rules before running code or interpreting results.

## 1. Source Transparency and Access Constraints

- `https://hpap.pmacs.upenn.edu/analysis`, `/explore/workflow`, and `/robots.txt` return an Imperva Incapsula anti-bot JavaScript stub (`HTTP/2 200`, `212 bytes`, `/_Incapsula_Resource?...`). Do not attempt to bypass this gate.
- `faryabiLab/hpap` and `faryabiLab/hpap-hub` on GitHub return `HTTP 404` (private or unavailable).
- Methods in this skill suite are reconstructed honestly from public sources:
  1. `faryabiLab/hpap-public` (5,459 files; pushed `2026-12-22`), including `assets/interactive-analysis/`, `assets/workflow/`, `history/index.html`, `genetic-risk-score/`, and `external_data/`.
  2. Official companion repositories under `faryabiLab`, `PanKbase`, `Gaulton-Lab`, and `zhihuanglab`.
  3. Local read-only metadata and physiology files under `00.dataset/`.
- All portal releases are tracked through **V4.1.1 (`2026-11-17`)**, with donors up to `HPAP-219` live (`221` accepted).
- The full list of blocked, auth-gated, TLS-broken, and staging URLs is recorded in [release_history_and_revocations.md](references/release_history_and_revocations.md).
- Deduplicated community human pancreas cohorts, public registries, non-adult/non-primary comparator segregation, and 2026 endpoint traps are consolidated in [community_dataset_registry.md](references/community_dataset_registry.md).

## 2. Routing Table (All 26 Modules → 6 Modality Skills)

Match the user's question, assay, or input file to the target skill below and read that skill's `SKILL.md` before proceeding.

| Target Skill | Modules Covered | `/analysis` Card(s) | Literature Guide | Assays, Tools, and Trigger Keywords |
|---|---|---|---|---|
| **`pancreas-clinical-and-genetics`** | 1, 2, 26 | `data_analysis.jpg`, `grs.jpg` | [community_literature_and_datasets.md](../pancreas-clinical-and-genetics/references/community_literature_and_datasets.md) | `Donor_Summary_222.xlsx`, `PancDB_Donors.xlsx`, demographics, HbA1c, C-peptide, `aab_lookup` cutoffs (GADA, IA-2A, ZnT8A, IAA), disease staging (`ND`/`AAb+`/`T1D`/`T2D`), `V4.0.0` reclassifications, HLA typing, T1D-GRS2 (67 SNPs), T2D-GRS (338 signals + 5 partitioned scores), `grs_ancestry_04092024.csv`, ancestry probabilities, WGS/WES status (`dbGaP phs002465.v2.p1`) |
| **`pancreas-islet-physiology`** | 3, 10, 11, 12, 13 | `perifusion.jpg` | [community_literature_and_datasets.md](../pancreas-islet-physiology/references/community_literature_and_datasets.md) | UPenn dynamic perifusion (`calc_and_csv_perifusion.R`), Vanderbilt perifusion (`PanKbase/functional_data_processing_pipeline` TracePipeline, `HIPP_Report.xlsx`), OCR (`OxyLED`/`Oxyphor G3`), Fura-2AM `Ca2+` imaging (`340/380` + duplicate-trace QC), Patch-clamp / Patch-seq (U. Alberta + Stanford linkage), DTZ/IEQ/FDA-PI/Trypan Blue/sorting covariates |
| **`pancreas-single-cell-rna`** | 4, 5, 17, 18 (1–6) | `cellXGene_RNA.jpg`, `toomanycells.jpg` | [community_literature_and_datasets.md](../pancreas-single-cell-rna/references/community_literature_and_datasets.md) | 10x islet scRNA-seq (`HPAP-scRNA-seq-Workflow-2022`, Seurat/`SCTransform`/`scDblFinder`/`scSorter`), Gaulton Lab `SoupX`/`Scrublet`/`DESeq2`/`Azimuth`, CELLxGENE viewer (50k-cell DE cap), `too-many-cells` v3.0.0.0 (TF-IDF, modularity tree, `--prior`, `TooManyPeaks`), `PanKbase/EasyDE` (`DESeq2`+`RUVSeq`+`apeglm`+`fGSEA`), `Easy_CM`, `PCA-Explorer`, islet `snMultiome` (`cellranger-arc-2.0.2`), Stanford `Smart-seq2` |
| **`pancreas-epigenomics`** | 8, 14, 15, 16, 18 (7) | `genome_browser.jpg` | [community_literature_and_datasets.md](../pancreas-epigenomics/references/community_literature_and_datasets.md) | Bulk RNA-seq WDL (`TrimGalore 0.6.10` → `STAR 2.7.10b` → `Picard 3.1.0` → `featureCounts 2.0.2`) + `MuSiC` purity QC, Bulk ATAC-seq WDL (`bwa mem`, `HOMER`, `MACS2`), Stanford Bowtie2 `-N 1` / STAR+RSEM, islet `scATAC-seq` (`cellranger-atac-2.0.0`, Harmony, ChromVAR, JASPAR 2022), DNA methylome (`WGBS`, `EM-Seq`, `ONT` 5mC/5hmC), WashU Epigenome Browser (`wugb-utils`, `dna_modification.json`), UCSC track hubs, `PanKgraph-finemap-coloc` (`SuSiE`/`coloc`) |
| **`pancreas-spatial-and-histology`** | 9, 19, 20, 21, 22 | `tissue_lab.jpg` | [community_literature_and_datasets.md](../pancreas-spatial-and-histology/references/community_literature_and_datasets.md) | `TissueLab` (`arXiv:2509.20279`, `tissuelab_sdk`) agentic H&E analysis, CyTOF suspension mass cytometry (`Fluidigm Helios`), IMC FFPE imaging (`Fluidigm Hyperion`) + `AnnoSpat` v1.0.0 (`ssKMeans`, `ELM`), CODEX / PhenoCycler-Fusion (Vanderbilt DOIs & Pancreatlas), FFPE/OCT/islet-embedding histology, OpenSeadragon DZI previews, Head/Body/Tail spatial sampling |
| **`pancreas-immune-and-multiome`** | 6, 7, 23, 24, 25 | `cellXGene_lymph.jpg`, `cellXGene_spleen.jpg` | [community_literature_and_datasets.md](../pancreas-immune-and-multiome/references/community_literature_and_datasets.md) | PLN (`>302,631` cells) and Spleen (`>328,855` cells) immune `scMultiome` (`cellranger-arc-2.0.2`), 4 standardized flow cytometry panels (Lineage 23, B-cell 12, CD8+ T 15, CD4+ T 14 markers), tetramer antigen-specific FACS, `HPAP-129` LSRII → Cytek Aurora transition, BCR-seq (`IgH`, PMID `28829438`), TCR-seq (`TRB`, GLIPH, PMID `32267929`), CITE-seq (RNA+ADT+HTO), TEA-seq (ATAC+RNA+ADT) |

### Cross-Modal Routing Rules

1. Pair `pancreas-clinical-and-genetics` with any assay skill whenever you stratify by `ND`/`AAb+`/`T1D`/`T2D`, adjust for clinical confounders (age, sex, BMI, ancestry, HbA1c, cold ischemia time), or attach donor RRIDs.
2. Route Patch-seq questions to `pancreas-islet-physiology` for electrophysiology/metadata linkage and to `pancreas-single-cell-rna` for Stanford Smart-seq2 expression analysis.
3. Route islet `snMultiome (ATAC+RNA)` to `pancreas-single-cell-rna`, and route PLN/Spleen/PBMC immune `scMultiome (ATAC+RNA)` to `pancreas-immune-and-multiome`.
4. Route `TooManyPeaks` questions to `pancreas-single-cell-rna` (CLI) or `pancreas-epigenomics` (scATAC-seq biological context).
5. Route `PanKgraph-finemap-coloc` (`SuSiE`/`coloc`) to `pancreas-epigenomics`, not `pancreas-single-cell-rna`.
6. Route `CyTOF` zero-encoded-missing count audits to `pancreas-clinical-and-genetics` when reading `Donor_Summary_222.xlsx`, and to `pancreas-spatial-and-histology` for wet-lab staining, FCS files, and t-SNE plots.

## 3. Universal HPAP Rules (Apply to Every Task)

### Rule 1: Mandatory RRID Donor Citation
- Starting in `V2.0.1` (`2021-09-15`), every analysis, figure, or manuscript referencing HPAP donors must cite donor RRIDs.
- Pull RRIDs from `PancDB_Donors.xlsx` (`RRID#`, populated for `170/195` donors) or `04.Clinical/Donor_Summary_222.xlsx` (`rrid`).
- If a donor lacks an RRID in the local table, flag it explicitly as missing instead of fabricating one.

### Rule 2: Canonical Donor ID Normalization
- Normalize all donor identifiers to the canonical hyphenated, 3-digit zero-padded form `HPAP-NNN` before joining tables or files.
- Known non-canonical forms across local files and PANC-DB sheets:
  - No hyphen: `HPAP122`, `HPAP012` (`CITE-seq`), `DonorID_nohyphen` (`scRNA-seq`), `HPAP188` (`02.WGS` and `03.IHC` filenames), `HPAP183b` (OCR cell glitch).
  - Underscore: `HPAP_173_178` (`02.WGS` folder).
  - Typo in source metadata/notes: `HPAp-026` (`history/index.html` V2.1.0), `HPA-P105` (`history/index.html` V3.1.1).
- `HPAP-170` is absent from both `PancDB_Donors.xlsx` (`195` rows, `HPAP-001`–`HPAP-196`) and `Donor_Summary_222.xlsx` (`222` rows, `HPAP-001`–`HPAP-223`). Verify whether absence is intentional before flagging a join failure.

### Rule 3: Same-Donor Cross-Modal vs Independent-Donor Inference
1. Compute the exact set intersection of canonical `HPAP-NNN` IDs across modalities before running any cross-modal analysis.
2. **Same-donor cross-modal** (`donor_i` appears in both assays): use paired/within-donor models, explicitly report the overlap `n`, and verify tissue/cell-fraction compatibility (e.g., UPenn vs Vanderbilt perifusion are not directly poolable without harmonization).
3. **Independent-donor** (disjoint `HPAP-NNN` sets): compare cohorts using donor-level unpaired tests or covariate-adjusted models. Never pair observations by row order, diagnosis label, or summary centroid.
4. **No pseudoreplication**: aggregate cell-, nucleus-, islet-, ROI-, trace-, or technical-replicate rows to the donor level (pseudobulk, donor median/mean, or donor random effect) before computing p-values. Do not treat CELLxGENE cell-level tests as donor-level inference.

### Rule 4: Local-Only Privacy and Controlled-Access Boundary
- Controlled human WGS (`dbGaP phs002465.v2.p1`; local `00.dataset/02.WGS/` covering `HPAP-122`, `HPAP-173`, `HPAP-178`, `HPAP-188`) and donor clinical PDFs (`00.dataset/04.Clinical/hpap_pdfs/` and `HPAP-*` donor folders) are **local-only**.
- Do not upload, paste, embed, or transmit individual-level genotypes, raw genomic reads, or clinical PDF text to external APIs, public URLs, or cloud notebooks.
- PANC-DB raw assay downloads require an authenticated account at `https://hpap.pmacs.upenn.edu/explore/register`. Never store or request user credentials.

### Rule 5: `V1.0.1–V4.1.1` Release and Revocation Checklist
Before finalizing any cohort or sample list, run through [release_history_and_revocations.md](references/release_history_and_revocations.md):
1. **Reclassified diagnoses (`V4.0.0`, `2025-08-18`)**: verify `HPAP-010`, `HPAP-069`, `HPAP-141`, `HPAP-157`, and `HPAP-181` use updated diagnoses, not pre-2025 snapshots (such as `grs_ancestry_04092024.csv`).
2. **`MuSiC` purity revocations (`V2.1.0`, `2022-01-10`) & beta QC (`V2.0.1`, `2021-09-15`)**: exclude revoked bulk RNA-seq, bulk ATAC-seq, and WGBS samples failing `beta < 70%` or `alpha < 85%` purity QC.
3. **Raw-FASTQ-only policy shift (`V2.1.1`, `2022-06-15`)**: PANC-DB archived legacy CellRanger scRNA-seq (`34` donors) and scATAC-seq (`27` donors) outputs; reprocess from raw FASTQs or document legacy archive provenance (`pub-data.faryabilab.com/hpap-history/`).
4. **Removed Treg studies (`V1.0.2`, `2020-09-21`)**: Treg study folders were permanently removed because no Treg studies continued.
5. **Donor-specific scRNA-seq fixes**: exclude revoked low-quality `HPAP-028` 10x scRNA-seq (`V1.0.2`); confirm `HPAP-093` uses replaced FASTQs (`V2.1.1`), not the removed incorrect ones.
6. **Earlier dataset removals**: note `V1.0.1` removed outdated bulk RNA-seq read counts, `V1.1.0` replaced old WGBS files, and `V1.1.1` recorded `14` missing bulk ATAC-seq fractions due to low material.
7. **Known local file traps**:
   - Do **not** parse `PancDB_Patch-seq_sequencing_metadata_2023-12-22.xlsx` with Python XML parsers (prior segfault).
   - Use streaming `xml.parsers.expat` instead of `ElementTree.iterparse` on large PANC-DB `.xlsx` workbooks (`1M+` padded rows).
   - Do **not** cite `1-s2.0-S1550413122005009-main.pdf` as HPAP methods; it is Olaniru et al. (2023), fetal 8–20 PCW overall (GEO `GSE197064`/`GSE197317`: 12–20 PCW), DOI `10.1016/j.cmet.2022.11.009`.
   - Local `GSE273597` (`00.dataset/01.ST_sc/sc_datasets/sci_adv_2026/`) is **Melton/Gaulton 2025 *Sci Adv*** (`10.1126/sciadv.ady0080`, `PMID:40929272`): nPOD whole-pancreas multiome + spatial, **independent of HPAP**.
   - HPAP AIRR Data Commons node (`IR-Prak-000001`) was sunset on **`2026-08-24`**; pull archived `TRB` files from Zenodo `10.5281/zenodo.22048750`.
   - Consult [community_dataset_registry.md](references/community_dataset_registry.md) before combining external datasets, citing protocol-only PMIDs (`Ritz 2020`, `Meng 2017`), or reusing `t1dkp.org` / `t1dspatialomics.com` / `IIDP` links.

### Rule 6: Universal PanKgraph KG API Access (All Agents)
- Every modal agent may query the public read-only PanKgraph openCypher API (`POST https://api.pankgraph.org/12/14/26/query`, no API key required; docs: `https://pankgraph.org/docs/KG_API`) via `agent.lookup_kg_gene(symbol)` or `core.pankgraph.PanKgraphClient`.
- Use it to retrieve external gene context: `T1D_DEG_IN` (`log2fc`, `p_adj`, `direction`, `data_source`, `data_version`), `MARKER_GENE_OF`, `EFFECTOR_GENE_OF`, and `FUNCTION_ANNOTATION` (`Reactome_pathway` / `GO_term`).
- **Query constraints**: `CALL db.labels()` and parameterized `LIMIT $limit` return HTTP 400 on the public validator; use bounded integer literals `LIMIT N` (1–1000).
- **Privacy & trust ceiling**: run `assert_deidentified_egress(..., allow_local_host=False)` before every call (no donor IDs, PHI, or local controlled paths). Record returned KG facts in the claim ledger strictly as **`origin_tier=2` (`LIT:`, trust ceiling `0.60`)**, never above local raw measurements (`tier 0`) or deterministic scripts (`tier 1`).

## 4. Standard Execution Sequence

1. **Normalize and classify**: convert donor IDs to `HPAP-NNN` and record the assay list plus local file paths.
2. **Audit release status**: check the cohort against `V4.0.0` diagnosis updates, `V2.0.1`/`V2.1.0` revocations, `V2.1.1` FASTQ policy, and `HPAP-028`/`HPAP-093`.
3. **Dispatch**: load the matched modality skill (and `pancreas-clinical-and-genetics` if grouping, covariates, or RRIDs are involved).
4. **Verify boundaries**: enforce the local-only boundary on WGS/clinical PDFs and choose same-donor paired vs independent-donor inference.
5. **Report cleanly**: state PANC-DB release version, exact donor overlap `n`, RRID coverage, excluded/revoked samples, and any platform or host caveats.
