---
name: pancreas-immune-and-multiome
description: Analyze HPAP / PANC-DB immunobiology and immune single-cell multimodal datasets end to end. Use whenever a task mentions PLN or Spleen Immune scMultiome (>302k / >328k cells, cellranger-arc-2.0.2), HPAP Flow Cytometry panels (Lineage 23, B-cell 12, CD8+ T 15, CD4+ T 14 markers), antigen-specific Tetramer FACS (Mix A-H), BD LSRII to Cytek Aurora transition (HPAP-129), Treg study removal (V1.0.2), BCR-seq (IgH FR1+JH, PMID 28829438), TCR-seq (TRB FR2+Jb, GLIPH, PMID 32267929), ImmuneDB, CITE-seq (RNA+ADT+HTO, TotalSeq-A, superloading), TEA-seq (ATAC+RNA+ADT, HPAP122 no-hyphen ID drift), or immune metadata sheets (stray Sheet1 bug, TCR-seq R2 header, Flow-Immune-lineage R4 header). Also trigger when joining immune assays with Donor_Summary_222.xlsx or testing disease differences across immune cells, donors, or replicates.
---

# Pancreas Immune & Multimodal Single-Cell Analysis

Run standardized, bias-checked workflows for HPAP/PANC-DB immunobiology assays: Immune `scMultiome` (PLN, Spleen, PBMC), Flow Cytometry & Tetramer FACS, bulk `BCR-seq` (`IgH`) and `TCR-seq` (`TRB`), `CITE-seq`, and `TEA-seq`.

Exact marker tables, `Tetramer Mix Key`, metadata header quirks, DOIs/PMIDs, release notes, and repository links live in [references/panels_and_metadata_quirks.md](references/panels_and_metadata_quirks.md). Verified community literature, external datasets, and 2026 quirks live in [references/community_literature_and_datasets.md](references/community_literature_and_datasets.md).

## 0. Access Boundary and Pre-Flight Rules

1. **Portal gate:** `https://hpap.pmacs.upenn.edu/analysis` and `/explore/workflow` sit behind an Imperva anti-bot JS gate for headless HTTP clients. Reconstruct methods from `faryabiLab/hpap-public`, partner repositories, and local `PancDB_metadata.zip`. Raw FASTQ and `.fcs` downloads require PANC-DB portal login (`/explore/register`).
2. **XLSX parser safety:** Never parse `PancDB_Patch-seq_sequencing_metadata_2023-12-22.xlsx` (causes XML segfault). Parse multi-sheet HPAP `.xlsx` metadata read-only with streaming `xml.parsers.expat` when `openpyxl` is unavailable.
3. **Canonical donor IDs:** Normalize no-hyphen IDs (`HPAP012`, `HPAP114`, `HPAP122`) to hyphenated `HPAP-XXX` before joining across assays or with `PancDB_Donors.xlsx` / `Donor_Summary_222.xlsx`.

```python
import re

def norm_hpap_id(raw: str) -> str:
    s = raw.strip()
    m = re.match(r"^HPAP-?(\d+)$", s, flags=re.IGNORECASE)
    return f"HPAP-{int(m.group(1)):03d}" if m else s
```

4. **Diagnosis & RRID check:** Reconcile donor disease status against release `V4.0.0` (2025-08-18) reclassifications (`HPAP-010`, `HPAP-069`, `HPAP-141`, `HPAP-157`, `HPAP-181`) rather than stale `Donor group` columns inside older assay sheets. Cite donor RRIDs in all manuscripts and outputs (mandatory since `V2.0.1`, 2021-09-15).
5. **Treg removal:** Do not search for or expect standalone Treg study folders on PANC-DB. They were permanently removed in `V1.0.2` (2020-09-21). Evaluate Treg subsets (`CD4+ CD25+ CD127- Foxp3+`) within the standardized CD4+ T-cell flow panel or single-cell modalities instead.
6. **Raw-FASTQ-only policy:** Starting `V2.1.1` (2022-06-15), PANC-DB hosts raw FASTQs only for sequencing assays. Treat hosted CELLxGENE objects as exploratory viewers and reprocess raw FASTQs for publication-grade inference.

---

## 1. Workflow A — Immune `scMultiome` (PLN, Spleen, PBMC)

Two separate interactive CELLxGENE viewers are published on `/analysis`:
- **Pancreatic Lymph Node (PLN) Multiome:** `>302,631` cells.
- **Spleen Multiome:** `>328,855` cells.

Metadata file: `PancDB_ScMultiome(ATAC+RNA)_Immune_metadata_2026-11-17.xlsx` (`Sheet1`, 71 rows, 70 columns, 32 unique donors). Major releases: `V3.1.3` (2025-04-15) and `V4.1.1` (2026-11-17, +30 new FASTQ files from 3 distinct donors).

### 1.1 Wet-Lab Pre-Processing SOP (`Immunobiology.protocol 8.html`, Vahedi Lab)
1. **Tissue preparation (`Immunobiology.protocol 5.html`, Betts Lab):**
   - **Blood:** Ficoll gradient in SepMate tube (1200 g, 10 min, RT) → ACK lysis (5 min) → freeze at `5–10×10^6/mL`.
   - **Lymph Node (PLN):** `50 μL` DNase in `50 mL` R10 → trim fat (save `~3–5 mm` PFA-fixed piece for HPAP histology) → syringe-mash through cell strainer → wash → freeze at `5–10×10^6/mL`.
   - **Spleen:** `50 μL` DNase + `50 μL` Collagenase in `50 mL` R10 → gentleMACS dissociation + 15 min at 37 °C + repeat → 100 μm filter → ACK lysis (5 min) → 70 μm filter → Ficoll (2200 rpm, 20 min, brake off) → freeze at `5–10×10^6/mL`.
2. **Thawing & optional FACS cleanup:** Warm cryovial in 37 °C water bath until one ice crystal remains → transfer to 10 mL warm R10 + 1 mL vial rinse → centrifuge `400 g`, 5 min, 4 °C → resuspend in 1 mL ice-cold staining buffer. Optionally FACS-sort to remove dead cells, debris, and granulocytes.
3. **Nuclei isolation & library prep:** Adjust to `1.5–5×10^6 cells/mL`, spin (`400 g`, 5 min, 4 °C), aliquot `1×10^6` cells into a 1.5 mL low-bind tube, isolate nuclei with fresh ice-cold buffers (`Nuclei_Isolation_ATAC_GEX_Sequencing_RevC.pdf`), and build libraries with 10x `Chromium Next GEM Single Cell Multiome ATAC + Gene Expression` (`RevE`).
4. **Sequencing layout:** Paired-end ATAC `50×49` and GEX `28×90` on NovaSeq 6000 (sheet typos record `NovaSeq600:S2`, `S1`, `SP`).

### 1.2 Metadata QC & Processing Steps
1. **Normalize IDs and biosample casing:** All 32 `DonorID` values lack hyphens (`HPAP008`–`HPAP140`). Collapse `spleen` (`n=3`: `HPAP128`, `HPAP132`, `HPAP135`) with `Spleen` (`n=22`), and note `PLNs` (`n=2`: `HPAP084`, `HPAP112`), `PLNH` (`25`), `PLNT` (`10`), `PLNB` (`6`), and `PBMC` (`3`: `HPAP116`, `HPAP119`, `HPAP127`).
2. **Track pipeline version drift:** 70/71 libraries ran `cellranger-arc-2.0.2` on `GRCh38`. One library (`HPAP116 PBMC` `Reseq`) ran **`cellranger-arc-2.0.0`**. Flag or reprocess that library to match `2.0.2` before pooling.
3. **Watch README copy-paste typos:** In `README.xlsx` `Annotations`, `R652` (`GEX.Median.UMI.counts.per.cell`) misdescribes median genes, and `R655` (`GEX.Q30.bases.in.UMI`) misdescribes median UMI counts. Trust the column names from `cellranger-arc` `summary.csv`.
4. **Companion preprocessing:** Exact Cell Ranger ARC flags, peak caller, WNN weights, and doublet parameters used for the hosted PLN/Spleen CELLxGENE objects are **not public** in `faryabiLab/hpap-public`. When reprocessing FASTQs, use `PanKbase/Multiome-Doublet-Detection-NextFlow` building blocks (`CellBender` ambient RNA removal → `DoubletFinder` → `demuxlet` where multiplexed → `Seurat`).
5. **Interactive viewer limits:** PLN and Spleen are separate viewers. Built-in CELLxGENE differential expression caps at **50,000 total cells** and runs cell-level tests that ignore donor pseudoreplication. Do not cite viewer p-values for disease comparisons.
6. **Multi-library donors:** `HPAP123` (`Spleen` ×2) and `HPAP135` (`Spleen` + `spleen`) have duplicate `donor × biosample` libraries. Sum counts per `donor × tissue × cell_type` (or model library as a technical batch) before donor-level testing.
7. **Published `GSE269540` numbering trap (`Abedi 2025`):** In GEO `GSE269540`, GSM titles number samples `Donor1..Donor168` sequentially. The repository contains **34** unique pLN/spleen donors (`13 ND`, `8 AAb+`, `13 T1D`), not 168 donors (paper reports 43 donors; bioRxiv v1 `10.1101/2024.05.31.596885` analyzed 34).

---

## 2. Workflow B — Flow Cytometry (4 Panels) & Tetramer FACS

All four metadata files are dated `2024-05-30` (`.fcs` outputs, `SOP Available=Y`, Betts/Locci/Luning Prak Labs). Staining SOPs: `Immunobiology.protocol 1.html` (ECS surface; Live/Dead Aqua 1:60, 50 μL antibody mix, 1% PFA fix) and `protocol 3.html` (ICS nuclear; Foxp3/TF buffer set, 800 g spins after perm).

### 2.1 Load Metadata Safely (Header-Offset & Duplicate-Column Quirks)
1. **`PancDB_Flow-cytometry-Immune-lineage_metadata_2024-05-30.xlsx` (`90` donors):** Header row sits on **`R4`** (not `R1`!). `R1` is a free-text note, `R5` is `(required)` template, `R6` holds descriptions, and `R7` is the first donor. `R4` has 24 columns because **`Date of upload` appears twice** (cols 20–21).
2. **`B-cell` (`91` donors), `T-cell` (`72` rows, `71` populated — `HPAP-082` blank), and `Tetramer` (`76` donors):** Header on `R1`, template on `R2`, first donor on `R3`. `Tetramer` inserts col 20 (`0`-indexed `19`): `Tetramer Mix Key`.
3. **Verify compensation status:** `Immune-lineage` (`44/90`) and `Tetramer` (`42/76`) state FlowJo manual compensation edits prior to upload; remaining rows and all `B-cell`/`T-cell` rows state `none` (compensated raw `.fcs`). Never double-apply acquisition spillover matrices to already-compensated files.

### 2.2 Use the 4 Standardized Panels (`Immunobiology.protocol 4.html`)
Apply gating and marker harmonization using the exact panel definitions (full tables in [references/panels_and_metadata_quirks.md](references/panels_and_metadata_quirks.md)):
1. **Lineage Panel (23 markers):** `CD45`, `CD123`, `CD34`, `CD45RA`, `CD14`, `CCR7`, `CD15`, `CD3`, `CD16`, `CD4`, `CD56`, `CD8`, `CD19`, `CD25`, `CD27`, `CD127`, `CD21`, `PD-1`, `CD38`, `CXCR5`, `HLA-DR`, `CD69`, `CD11c`.
2. **B-cell Panel (12 markers):** `CD19`, `CD27`, `CD21`, `IgM`, `IgD`, `CD38`, `CD95`, `CD69`, `Ki67`, `Tbet`, `Bcl6`, `CD5`.
3. **CD8+ T-cell Panel (15 markers):** `Tetramer-PE` (`TetramerPE` in HTML), `Tetramer-BV421` (`Tetramer BV421` in HTML), `CD3`, `CD4`, `CD8`, `CCR7`, `CD45RA`, `CD27`, `Ki67`, `Tbet`, `Eomes`, `Granzyme B`, `Perforin`, `CD69`, `CD103`.
4. **CD4+ T-cell Panel (14 markers):** `CD3`, `CD4`, `CD8`, `CCR7`, `CD45RA`, `CD69`, `CCR4`, `CCR6`, `CXCR5`, `PD-1`, `ICOS`, `CD25`, `CD127`, `Foxp3`.

### 2.3 Antigen-Specific Tetramer FACS (`Mix A–H`)
Parse the `Tetramer Mix Key` (`Mix, PE Tetramer, BV421 Tetramer, BUV395 Tetramer`) per donor before pooling antigen-specific frequencies (`InsB_10-18`, `GAD65_114-122`, `IGRP_228-236`, `IGRP_265-273`, `PPI_15-24`, `IAPP_5-13`, `Znt8_186-194`, `IA-2_797-805`, `EBV_BMLF1`, `MelanA_26-35`). Do **not** assume a fixed epitope in the PE, BV421, or BUV395 channel across donors.

### 2.4 Stratify or Adjust for Instrument and Prep Batch Effects
1. **T-cell Flow `BD LSRII` → `Cytek Aurora` transition at `HPAP-129`:** Penn Flow Core discontinued LSRII support. In `T-cell-studies_Flow-cytometry-for-T-cells_metadata_2024-05-30.xlsx`, `HPAP-129` onward transitions to `Cytek Aurora` (`n=16` vs `55` on `BD LSRII`). **Exception:** `HPAP-130` (`Locci Lab`) was still acquired on `BD LSRII`. Do not pool raw MFI or unharmonized gates across `BD LSRII` and `Cytek Aurora` without instrument-covariate adjustment or stratified sensitivity analysis.
2. **Other platform/prep covariates:** Track `BD Symphony` (`42`) vs `BD LSRII` (`34`) in Tetramer FACS, `fresh` vs `frozen` (`Tissue prep`), and `Lab` (`Betts` vs `Luning-Prak` in B-cell; `Betts` vs `Locci` in T-cell).
3. **`Golden 2025` Zenodo FCS filter:** Archive `10.5281/zenodo.15001886` (`36.54 GB`, 46 HPAP donors) includes excluded `PBMC`, `whole blood`, and `"Islet Sup"` FCS files. Filter sample metadata before replicating manuscript plots.

---

## 3. Workflow C — Bulk `BCR-seq` (`IgH`) and `TCR-seq` (`TRB`)

Both assays are bulk gDNA repertoire sequencing from cryopreserved spleen (`SPL`, `Sort=no`), generated by the Luning Prak Lab (UPenn) on Illumina `MiSeq Reagent Kit v3 (600-cycle)` (`2×300 bp` paired-end `.fastq.gz`, 2 files/replicate).

### 3.1 Strict Metadata Parsing Rules (Avoid Two Confirmed Bugs)
1. **Ignore stray `Sheet1` in BOTH workbooks:** `PancDB_BCRseq_metadata_2024-10-11.xlsx` and `PancDB_TCR-seq_metadata_2025-09-19.xlsx` both contain an **identical** stray `Sheet1` tab (40 nonempty rows) that mixes `TRB` / `FR1+Jb` / PMID `32267929` / `protocol=7` labels with `IgH` filenames (`17p-004-Betts-2022-10-21-human-IgH-HPAP015-...`) and an extra shifted `IgH` column. Always load sheet **`Format`** explicitly and drop `Sheet1`.
2. **Handle `TCR-seq` `Format` header on `R2`:**
   - `BCR-seq` `Format`: **`R1`** = column headers, `R2` = `(required)` template, `R3+` = data (`322` rows, `96` donors).
   - `TCR-seq` `Format`: `R1` = `(required)` template, **`R2`** = column headers, `R3+` = data (`402` rows, `93` donors).

```python
def select_repertoire_header(rows):
    # Find the row containing 'HPAP ID' rather than hard-coding R1.
    for i, r in enumerate(rows):
        if r and r[0].strip().startswith("HPAP ID"):
            return r, [x for x in rows[i + 1:] if x and x[0].strip().startswith("HPAP-")]
    raise ValueError("HPAP ID header row not found in Format sheet")
```

### 3.2 Assay Parameters & Analysis Pipelines
1. **BCR-seq (`IgH`, `Immunobiology.protocol 6.html`):**
   - DNA extraction: `QIAGEN Gentra Puregene Kit` (`158388`).
   - Amplicon: `IgH` **`FR1+JH`** primers (EuroClonality-adapted, Meng et al. 2017; PMID `28829438` — 6-donor BCR atlas cited strictly as protocol ref, not a T1D cohort; sorted populations in `Japp 2021`, PMID `33545036`).
   - Input mass: `100 ng` (`288` rows) or `200 ng` (`34` rows) per replicate. Record mass as a covariate when comparing clonal diversity/depth.
2. **TCR-seq (`TRB`, `Immunobiology.protocol 7.html`):**
   - Amplicon: `TRB` **`FR2+Jb`** primers in `Format` (PMID `32267929` resolves to **`Ritz 2020`**, *Blood Adv*, an aplastic-anemia case report cited strictly as the `FR2+Jβ` protocol ref, not a T1D cohort; GLIPH PCR details in PMID `30111633` and Meng et al. 2021).
   - Input mass: `100 ng` (`238` rows) or `400 ng` (`164` rows) per replicate. Run dates extend through `2025-08-21`.
   - Downstream specificity clustering: **GLIPH** analysis (`protocol 7`, `TCR-suppl1METHODS.pdf`); prefer **`GLIPH2`** (Huang 2020, PMID `32341563`) above `~10,000` TCRs.
3. **Database, AIRR archive & clonal analysis (both assays):** Process paired-end MiSeq reads with **`ImmuneDB`** (Rosenfeld 2018, PMID `30298069`; concordant with `MiXCR`, Bolotin 2015, PMID `25924071`). Exact `ImmuneDB`/`GLIPH` software versions are not pinned in the local metadata `.xlsx`. **2026 archive update:** HPAP AIRR Data Commons node (`IR-Prak-000001`) was sunset on **2026-08-24**; download `hpap.ireceptor.org.zip` (`99.2 MB`) from Zenodo `10.5281/zenodo.22048750` (Hanna 2025, PMID `39467874`).
4. **Replicate & input QC:** `BCR-seq` spans `Replicate-1` to `Replicate-16` (+ `vial2`, `Technical-1`/`2`); `TCR-seq` spans `Replicate-1` to `Replicate-6` (+ `vial2`, `Technical-1` `n=356` / `Technical-2` `n=46`). Deduplicate or collapse replicates to **donor level** (e.g., union/mean diversity after rarefaction or explicit input-mass adjustment) before disease tests.
5. **Reconcile `Donor group`:** Both sheets store legacy group labels (`Control`, `T2 Control`, `T2DM/LADA`, `T1DM/MODY`). Replace with harmonized `V4.0.0` clinical diagnoses from `Donor_Summary_222.xlsx`.

---

## 4. Workflow D — `CITE-seq` and `TEA-seq`

### 4.1 `CITE-seq` (RNA + ADT + HTO; `CITEseq-protocol.html`, Betts Lab)
Metadata: `PancDB_CITE-seq_metadata_2023-12-22.xlsx` (`draft_panc-db_metadata_sheet`, 92 rows, 18 donors, 46 paired RNA+ADT libraries; `pLN-H` 34, `Spleen` 30, `MES` 16, `pLN-T` 6, `SMA` 6).
1. **Assay chemistry:** 10x Dual-Index 3' HT v3.1 on Chromium X (`72` rows) or standard 3' v3.1 (`20` rows), paired with `BioLegend TotalSeq-A Human Universal Cocktail V1.0` (`399907`) and `TotalSeq-A` Hashtag Oligos (`HTO`, anti-`β2M` & `CD298`) for multiplexing and superloading (Stoeckius et al., *Nat Methods* 2017; *Genome Biol* 2018).
2. **Sequencing layout:** Paired-end `29×91` (`88` rows) or `30×27` (`4` rows) on NovaSeq (`S4`, `SP`, `S1`). ADT uses `Biolegend-TotalSeqA` index primers; RNA uses `10X-Dual-Index-Plate-TT`.
3. **Mandatory preprocessing:** Demultiplex hashed pools via HTO counts (`HTODemux` or equivalent) to separate pooled donors and remove inter-donor multiplets produced by superloading. Apply CLR normalization (or equivalent) to ADT counts separately from RNA counts before multimodal integration (e.g., WNN).
4. **Metadata gaps:** All 18 `DonorID` values lack hyphens (`HPAP012`–`HPAP114`). No pipeline version, genome build, or MD5 checksum columns are recorded; pin your own Cell Ranger / reference versions and checksums at runtime.

### 4.2 `TEA-seq` (ATAC + RNA + ADT; Vahedi Lab)
Metadata: `PancDB_TEA-seq_metadata_2025-01-24.xlsx` (`Sheet1`, 8 rows, 7 unique donors, all `Spleen`, `cellranger-arc-2.0.2`, `GRCh38`, ATAC `50×49`, GEX `28×90`).
1. **Fix no-hyphen ID drift:** **All 7 donors lack hyphens** (`HPAP113`, `HPAP114` [2 replicates: `Rep1B`, `Rep2B`], `HPAP116`, `HPAP117`, `HPAP119`, **`HPAP122`**, `HPAP127`). Join against `HPAP-122` (etc.) using `norm_hpap_id()` above; exact string joins silently drop all 7 donors.
2. **Audit missing ADT metadata rows:** Despite the `TEA-seq` label (ATAC + RNA + ADT), the spreadsheet contains **zero separate ADT library rows or columns** (only `GEX_Runs` records `FCSP_100_TEA_ADT_cDNA_Spleen` once for `HPAP116`). Verify whether ADT FASTQs exist in your raw download directory before expecting protein counts for all 7 donors.
3. **Handle replicate library:** `HPAP114` has two Spleen libraries (`Rep1B`: `8,302` estimated cells; `Rep2B`: `15,219` estimated cells). Do not treat them as two independent donors.

---

## 5. Same-Donor Overlap and Donor-Level Aggregation Rules

HPAP profiles the same donor across multiple immune assays and lymphoid sites. Treating cells, replicates, or overlapping assays as independent inflates effective sample size and yields false positives.

1. **Verified cross-modal donor overlaps (`PancDB_metadata.zip`):**
   - `Immune scMultiome` ∩ `TEA-seq`: **7/7** TEA-seq donors (`HPAP113`, `HPAP114`, `HPAP116`, `HPAP117`, `HPAP119`, `HPAP122`, `HPAP127`).
   - `Immune scMultiome` ∩ `CITE-seq`: **9** donors (`HPAP012`, `HPAP019`, `HPAP020`, `HPAP023`, `HPAP032`, `HPAP045`, `HPAP102`, `HPAP107`, `HPAP114`).
   - All 3 multimodal assays: **`HPAP114`**.
   - `BCR-seq` ∩ `TCR-seq`: **93/93** TCR-seq donors (all 93 appear in BCR-seq's 96).
   - `Immune scMultiome` ∩ `BCR-seq`: **26** donors; `Immune scMultiome` ∩ `TCR-seq`: **24** donors.
2. **Same-donor vs independent-donor inference:**
   - **Within-donor comparisons** (e.g., `PLN` vs `Spleen`, `PLNH` vs `PLNT`, `RNA` vs `ADT`, `scMultiome` vs `TEA-seq` validation): use paired/mixed-effects models grouped by canonical `HPAP-XXX` ID. Do **not** label `TEA-seq` or `CITE-seq` on overlapping donors as an independent replication cohort for `Immune scMultiome`.
   - **Independent replication:** Require disjoint donor IDs after `norm_hpap_id()`. State exact overlap counts (`n_shared`, `n_unique`) whenever combining two assays.
3. **Donor-level aggregation (mandatory for disease tests):**
   - **scMultiome / CITE-seq / TEA-seq:** Sum raw UMI/fragment counts per `donor × tissue × cell_type` into pseudobulk matrices (enforce minimum cell count, e.g., `≥20` cells/sample, matching PanKbase `EasyDE`). Test disease status (`ND`, `AAb+`, `T1DM`, `T2DM`) with donor-level models adjusting for age, sex, BMI, HLA/ancestry, and technical batch.
   - **Flow / Tetramer:** One summary value per `donor × tissue × population` (aggregate repeat vials/runs before testing). Adjust for `BD LSRII` vs `Cytek Aurora` (`T-cell` at `HPAP-129`), `BD Symphony` vs `BD LSRII` (`Tetramer`), and `fresh` vs `frozen`.
   - **BCR-seq / TCR-seq:** Collapse technical and biological gDNA replicates per `donor × locus` (report input mass `100 ng` vs `200 ng` / `400 ng`, sequence depth, and donor-level clonality/diversity metrics).

---

## 6. `HPAP-Native` vs `Community-Enhanced` Standards

Separate official HPAP/PANC-DB workflows from published community anchors and external validation cohorts (full table and DOIs in [references/community_literature_and_datasets.md](references/community_literature_and_datasets.md)).

| Domain | HPAP-Native Standard | Community-Enhanced Anchor / External Validation | Key Operational Rule |
| :--- | :--- | :--- | :--- |
| Integrated T1D islet + immune atlas | PANC-DB `scRNA-seq`, `CyTOF`, `IMC` | `Fasolino 2022` (*Nat Metab*, 24 HPAP donors, CELLxGENE `51544e44-...`) | Ductal MHC-II tolerogenic-DC-like signature; avoid double-counting against PANC-DB `scRNA-seq`. |
| pLN & spleen `scMultiome` | `cellranger-arc-2.0.2` (`GRCh38`) + CELLxGENE PLN/Spleen viewers | `Abedi 2025` (*Sci Immunol*, `GSE269540`, 34 GEO / 43 paper HPAP donors) | pLN-specific CD4+ `NFKB1`/`BACH2` remodeling; do **not** read `Donor1..168` GSM labels as 168 donors. |
| Flow + `CITE-seq` (pLN, mesLN, spleen) | 4 Flow panels + `TotalSeq-A` + HTO hashing | `Golden 2025` (*Nat Commun*, Zenodo `15001886`, 46 HPAP donors) | pLN Treg loss and stem-like CD8+ gain absent in spleen; exclude `PBMC`/blood/`Islet Sup` FCS when replicating. |
| Spatial pLN + pancreas interface | FFPE IMC / CODEX on PANC-DB | `Medina-Serpas 2026` (*Cell Rep*, `GSE296626`: 20 HPAP donors, 36 Visium); `Steenbuck 2026` (*Nat Metab*, 88 nPOD donors) | T1D pLN follicular B-cell *LTB* signature; `Medina-Serpas` Visium overlaps HPAP (`016/071/087/107` lack pLN); `Steenbuck` is independent nPOD. |
| `BCR-seq` / `TCR-seq` & specificity clustering | `FR1+JH` / `FR2+Jb` gDNA + `ImmuneDB` (`PMID:30298069`) + `GLIPH` (`protocol 7`) | `GLIPH2` (`Huang 2020`, `PMID:32341563`), `MiXCR` (`Bolotin 2015`, `PMID:25924071`), `Rawat 2026` (*Sci Adv*, 2,250 blood TCRβ + `phs003979.v1.p1`), `Hanna 2025` / Zenodo `22048750` | Use `GLIPH2` above `~10,000` TCRs; stratify by HLA; pull sunset HPAP AIRR node `IR-Prak-000001` from Zenodo `22048750`; note `Japp 2021` failed to replicate TCR+/BCR+ DE-cell enrichment. |
| Antigen-specific CD8+ T cells | Tetramer FACS (`Mix A–H`, `BD Symphony`/`LSRII`) | `Bender 2020` (*Sci Adv*, 22 HLA-A*02:01 nPOD); `Culina 2018` (*Sci Immunol*, blood vs pancreas) | Restrict tetramer pools by HLA-A*02:01; blood frequencies do not distinguish T1D from ND despite pancreas enrichment. |
| HLA class I hyperexpression & EVB | Donor clinical/HLA + bulk/scRNA-seq (`Manduchi 2024`, `PMID:39083653`) | `Foulis 1987`, `Richardson 2016` (26 T1D-ICI), `Marroqui 2017` (IFN-α/TYK2/STAT2); nPOD-Virus `Rodriguez-Calvo 2025` / `Richardson 2025` | `Manduchi 2024` (HPAP RNA-seq: no persistent EVB) contrasts nPOD-Virus IHC/joint detection (`VP1+` enriched in T1D-ICI/AAb++); report assay sensitivity explicitly. |
| Statistical inference | CELLxGENE exploratory viewer (`≤50k` DE cap) | `Squair 2021` & `Zimmerman 2021` (*Nat Commun*) pseudobulk/GLMM benchmarks | Batch correction does **not** fix donor pseudoreplication; aggregate at donor level before disease hypothesis tests. |
