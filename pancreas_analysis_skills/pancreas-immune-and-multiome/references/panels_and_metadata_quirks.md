# Pancreas Immune & Multimodal Reference: Panels, Metadata Quirks, DOIs, and Releases

Companion reference for [../SKILL.md](../SKILL.md). All facts are verified against `_inventory/pancdb_analysis_inventory.md`, `_inventory/local_sop_and_schema_inventory.md`, read-only inspection of `00.dataset/PancDB_metadata.zip`, and `faryabiLab/hpap-public/assets/workflow/Immunobiology/`. For verified community papers, external cohorts, and 2026 repository caveats, see [community_literature_and_datasets.md](community_literature_and_datasets.md).

---

## 1. Four Standardized Flow Cytometry Panels (Verbatim)

Source: `assets/workflow/Immunobiology/Immunobiology.protocol 4.html` (Michael Betts Lab, University of Pennsylvania, submitted 2019-05-19). Used on mixed cell suspensions of HPAP tissues.

### Table 1: Lineage Panel (23 markers)
`CD45`, `CD123`, `CD34`, `CD45RA`, `CD14`, `CCR7`, `CD15`, `CD3`, `CD16`, `CD4`, `CD56`, `CD8`, `CD19`, `CD25`, `CD27`, `CD127`, `CD21`, `PD-1`, `CD38`, `CXCR5`, `HLA-DR`, `CD69`, `CD11c`

### Table 2: B-cell Panel (12 markers)
`CD19`, `CD27`, `CD21`, `IgM`, `IgD`, `CD38`, `CD95`, `CD69`, `Ki67`, `Tbet`, `Bcl6`, `CD5`

### Table 3: CD8+ T-cell Panel (15 markers)
`Tetramer-PE`, `Tetramer-BV421`, `CD3`, `CD4`, `CD8`, `CCR7`, `CD45RA`, `CD27`, `Ki67`, `Tbet`, `Eomes`, `Granzyme B`, `Perforin`, `CD69`, `CD103`

*(Note: verbatim HTML cells read `TetramerPE` and `Tetramer BV421`.)*

### Table 4: CD4+ T-cell Panel (14 markers)
`CD3`, `CD4`, `CD8`, `CCR7`, `CD45RA`, `CD69`, `CCR4`, `CCR6`, `CXCR5`, `PD-1`, `ICOS`, `CD25`, `CD127`, `Foxp3`

---

## 2. Tetramer Mix Key (`Mix A–H`)

Source: `PancDB_T-cell-studies_Tetramer-Ag-specific-studies-by-FACS_metadata_2024-05-30.xlsx`, column 20 (`0`-indexed `19`):
`Tetramer Mix Key (Mix, PE Tetramer, BV421 Tetramer, BUV395 Tetramer)`.

| Mix | PE Tetramer | BV421 Tetramer | BUV395 Tetramer |
|---|---|---|---|
| `A` | `InsB_10-18` | `GAD65_114-122` | *(empty)* |
| `B` | `IGRP_228-236` | `IGRP_265-273` | *(empty)* |
| `C` | `InsB_10-18` | `GAD65_114-122` | `EBV_BMLF1` |
| `D` | `IGRP_228-236` | `IGRP_265-273` | `PPI_15-24` |
| `E` | `InsB_10-18` | `GAD65_114-122` | `IAPP_5-13` |
| `F` | `EBV_BMLF1` | `Znt8_186-194` | `MelanA_26-35` |
| `G` | `IGRP_228-236` | `IGRP_265-273` | `EBV_BMLF1` |
| `H` | `EBV_BMLF1` | `Znt8_186-194` | `IA-2_797-805` |

---

## 3. Metadata Spreadsheet Inventory & Quirks (`PancDB_metadata.zip`)

| Workbook | Sheet to Use | Header Row | Data Rows / Unique Donors | ID Format | Key Quirks / Batch Notes |
|---|---|---|---|---|---|
| `PancDB_ScMultiome(ATAC+RNA)_Immune_metadata_2026-11-17.xlsx` | `Sheet1` | `R1` | `71` / `32` | No hyphen (`HPAP008`–`HPAP140`) | `cellranger-arc-2.0.2` (70) vs `2.0.0` (1: `HPAP116 PBMC Reseq`); `GRCh38` (71); lowercase `spleen` (`3`: `HPAP128`, `132`, `135`) vs `Spleen` (`22`); `PLNs` (`2`: `HPAP084`, `112`); `NovaSeq600` typo for `NovaSeq6000`; multi-library `HPAP123 spleen` ×2 and `HPAP135 spleen` ×2; `README.xlsx` `R652`/`R655` copy-paste typos. |
| `PancDB_TEA-seq_metadata_2025-01-24.xlsx` | `Sheet1` | `R1` | `8` / `7` | No hyphen (`HPAP113`, `114`, `116`, `117`, `119`, **`122`**, `127`) | All `Spleen`, `cellranger-arc-2.0.2`, `GRCh38`; `HPAP114` has 2 replicates (`Rep1B`, `Rep2B`); **no ADT library rows/cols** despite TEA-seq name (`GEX_Runs` lists `FCSP_100_TEA_ADT_cDNA_Spleen` once for `HPAP116`). |
| `PancDB_CITE-seq_metadata_2023-12-22.xlsx` | `draft_panc-db_metadata_sheet` | `R1` | `92` / `18` (`46` RNA+ADT pairs) | No hyphen (`HPAP012`–`HPAP114`) | `pLN-H` (`34`), `Spleen` (`30`), `MES` (`16`), `pLN-T` (`6`), `SMA` (`6`); HT v3.1 (`72`) vs standard v3.1 (`20`); `29×91` (`88`) vs `30×27` (`4`); no pipeline, genome, or MD5 columns. |
| `PancDB_Flow-cytometry-Immune-lineage_metadata_2024-05-30.xlsx` | `Sheet1` | **`R4`** | `90` / `90` | Hyphen (`HPAP-001`+) | `R1` note, `R2–R3` blank, **`R4` header (24 cols; `Date of upload` duplicated in cols 20–21)**, `R5` template, `R6` descriptions, `R7` first donor; `BD FACSymphony`; `fresh` (`48`) / `frozen` (`42`); FlowJo manual compensation edits (`44`) vs `none` (`46`). |
| `PancDB_B-cell-studies_Flow-cytometry-for-B cells_metadata_2024-05-30.xlsx` | `Sheet1` | `R1` | `91` / `91` | Hyphen | `R2` template, `R3` first donor; `Betts Lab` (`48`) / `Luning-Prak Lab` (`43`); `BD LSRII`; `frozen` (`50`) / `fresh` (`40`); `Processing steps=none` (`91`). |
| `PancDB_T-cell-studies_Flow-cytometry-for-T-cells_metadata_2024-05-30.xlsx` | `Sheet1` | `R1` | `72` (`71` populated) | Hyphen | `HPAP-082` (`R42`) blank; `Locci Lab` (`38`) / `Betts Lab` (`34`); `fresh` (`47`) / `frozen` (`24`); **`BD LSRII` (`55`) → `Cytek Aurora` (`16`) transition at `HPAP-129`** (`HPAP-130` stays `BD LSRII`; `HPAP-131`–`156` on `Aurora`). |
| `PancDB_T-cell-studies_Tetramer-Ag-specific-studies-by-FACS_metadata_2024-05-30.xlsx` | `Sheet1` | `R1` | `76` / `76` | Hyphen | Adds col 20 `Tetramer Mix Key` (24 cols); `BD Symphony` (`42`) vs `BD LSRII` (`34`); `fresh` (`44`) / `frozen` (`32`); FlowJo manual compensation (`42`) vs `none` (`34`). |
| `PancDB_BCRseq_metadata_2024-10-11.xlsx` | **`Format`** *(ignore `Sheet1`)* | `R1` | `322` / `96` | Hyphen | `R2` template, `R3` data; `IgH`, `FR1+JH`, `gDNA`, `SPL`, `Sort=no`, `100ng` (`288`) / `200ng` (`34`); `Technical-1` (`320`) / `Technical-2` (`2`); up to `Replicate-16`. **Stray `Sheet1` (40 rows) mixes `TRB`/`FR1+Jb`/PMID `32267929` with `IgH` filenames.** |
| `PancDB_TCR-seq_metadata_2025-09-19.xlsx` | **`Format`** *(ignore `Sheet1`)* | **`R2`** | `402` / `93` | Hyphen | **`R1` is `(required)` template, `R2` is header**, `R3` data; `TRB`, `FR2+Jb`, `gDNA`, `SPL`, `Sort=no`, `100ng` (`238`) / `400ng` (`164`); `Technical-1` (`356`) / `Technical-2` (`46`); run dates up to `2025-08-21`. **Identical stray `Sheet1` bug as BCR-seq.** |

### 3.1 `T-cell` Flow Cytometer Detail (`HPAP-129` Onward)
Verbatim comment on `R58` (`HPAP-129`): `"from HPAP-129 onward, the panel was starting to transition to the Cytek Aurora due to the BD LSRII maintenance no longer being supported by the Penn Flow Cytometry Core"`.
- `HPAP-122`, `HPAP-123` (`Betts Lab`): `BD LSRII`.
- `HPAP-129` (`Locci Lab`): `Cytek Aurora`.
- **`HPAP-130` (`Locci Lab`): `BD LSRII`** *(transition exception)*.
- `HPAP-131`, `132`, `135`, `136`, `137`, `139`, `140`, `141`, `146`, `148`, `149`, `151`, `154`, `155`, `156` (`Locci Lab`): `Cytek Aurora`.

### 3.2 `README.xlsx` Donor-Folder Paths & SOP URLs
Base web folder: `https://hpap.pmacs.upenn.edu/explore/download?donor`.

| Assay | `Data_Path` | SOP URL |
|---|---|---|
| Flow - Immune lineage | `Flow cytometry - Immune lineage (root directory)` | `https://hpap.pmacs.upenn.edu/explore/workflow/immunobiology?protocol=1` |
| Flow - B cells | `B cell studies/Flow panels for B cells` | `https://hpap.pmacs.upenn.edu/explore/workflow/immunobiology?protocol=2` |
| Tetramer Ag-specific FACS | `T cell studies/Tetramer Ag specific studies by FACS` | `.../immunobiology?protocol=3` ; `.../immunobiology?protocol=4` |
| Flow - T cells | `T cell studies/Flow panels for T cells` | `.../immunobiology?protocol=4` ; `.../immunobiology?protocol=2` |
| BCR-seq (`IgH`) | `B cell studies/B cell receptor repertoire IgH Vregion seq` | `https://hpap.pmacs.upenn.edu/explore/workflow/immunobiology?protocol=6` |
| TCR-seq (`TRB`) | `T cell studies/T cell receptor repertoire TCRb Vregion seq` | `https://hpap.pmacs.upenn.edu/explore/workflow/immunobiology?protocol=7` |
| Immune `scMultiome` | `Immune Profiling/Single-cell Multiome (ATAC+RNA)` | `https://hpap.pmacs.upenn.edu/explore/workflow/immunobiology?protocol=8` |
| `CITE-seq` (RNA+ADT) | `Immune Profiling/CITE-seq (RNA+ADT)` | *(blank in `README.xlsx`; `CITEseq-protocol.html` in `faryabiLab/hpap-public`)* |
| `TEA-seq` (ATAC+RNA+ADT) | `Immune Profiling/TEA-seq (ATAC+RNA+ADT)` | *(blank in `README.xlsx`)* |

*(Note: `Immunobiology.protocol 2.html` returns HTTP 404 in `faryabiLab/hpap-public`, though `protocol=2` is cited in `README.xlsx`.)*

---

## 4. DOIs, PMIDs, and External Citations

| Assay / Method | Identifier | Description |
|---|---|---|
| HPAP tissue/blood processing v2 | DOI `10.17504/protocols.io.8epv5zoydv1b/v2` | Blood, spleen, and PLN processing/freezing SOP (2024-04-20). |
| BCR-seq (`IgH` FR1+JH) | PMID `28829438` | `Meng 2017` (*Nat Biotechnol*) — 6-donor BCR atlas cited strictly as wet-bench `IGH` protocol ref, not a T1D cohort. |
| BCR-seq sorted populations | PMID `33545036` | `Japp 2021` (*Cell*) — sorted cell population definitions referenced by `protocol 6`; negative replication of DE-cell enrichment. |
| TCR-seq (`TRB` FR2+Jb) | PMID `32267929` | `Ritz 2020` (*Blood Adv*) — aplastic-anemia case report cited strictly as `FR2+Jβ` protocol ref, not a T1D cohort. |
| GLIPH / TCR PCR primers | PMID `30111633` | Primers and GLIPH analysis details referenced by `protocol 7` (also Meng et al. 2021). |
| ImmuneDB pipeline | PMID `30298069` | Recommended database/analysis pipeline for `IgH` and `TRB` repertoire data. |
| CITE-seq / Cell Hashing | Stoeckius et al., *Nat Methods* 2017; *Genome Biol* 2018 | ADT surface protein profiling and HTO hashing foundations cited in `CITEseq-protocol.html`. |
| HPAP T1D multi-omics | Fasolino et al., *Nature Metabolism* 2022 (`4(2):284–299`) | Early HPAP T1D single-cell multi-omics study. |

---

## 5. Relevant Portal Release History (`history/index.html`)

| Release | Date | Immune / Multimodal Impact |
|---|---|---|
| `V1.0.2` | 2020-09-21/26 | **Treg study folders permanently removed.** |
| `V1.0.3` | 2020-11-19 | Initial Flow Cytometry and Tetramer metadata added. |
| `V2.0.1` | 2021-09-15 | Mandatory RRID donor citations introduced. |
| `V2.1.1` | 2022-06-15 | Policy shift: PANC-DB hosts raw FASTQs only for genomic assays. |
| `V2.1.2` | 2023-05-24 | Added `CITE-seq`, `scMultiome`, `TEA-seq`, and `TCR-seq`. |
| `V3.1.1` | 2024-01-04 | Updated `CITE-seq` metadata. |
| `V3.1.2` | 2024-05-30 | Added Flow/Tetramer data (`HPAP-149–156`). |
| `V3.1.3` | 2025-04-15 | Added `BCR-seq`, `TCR-seq` update, Immune `scMultiome` (`Spleen`/`PLN`), and `TEA-seq`. |
| `V4.0.0` | 2025-08-18 | Five donor clinical diagnoses reclassified: `HPAP-010`, `069`, `141`, `157`, `181`. |
| `V4.0.1` | 2025-12-10 | Donors up to `HPAP-196` live; `TCR-seq` metadata updated. |
| `V4.1.1` | 2026-11-17 | Donors up to `HPAP-219` live (`221` accepted); **+30 Immune `scMultiome` FASTQ files (3 donors)**. |

---

## 6. Official & Companion Repositories

- `https://github.com/faryabiLab/hpap-public` — Public PANC-DB static assets (`assets/workflow/Immunobiology/`, `history/index.html`, `getting_started/index.html`).
- `https://github.com/PanKbase/Multiome-Doublet-Detection-NextFlow` — Companion Nextflow building blocks (`CellBender`, `DoubletFinder`, `demuxlet`, `Seurat`).
- `https://github.com/PanKbase/EasyDE` — Snakemake pseudobulk `DESeq2` + `RUVSeq` + `apeglm` + `fGSEA` pipeline (`min_cells_per_sample = 20`, donor-level inference reference).
- `https://github.com/faryabiLab/hpap` & `hpap-hub` — HTTP 404 (private; portal React/API code is not public).
