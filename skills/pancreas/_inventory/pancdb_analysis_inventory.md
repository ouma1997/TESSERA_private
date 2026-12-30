# PANC-DB / HPAP Analysis Method Inventory

**Generated:** 2026-12-28
**Scope:** Complete inventory of interactive analysis modules on `https://hpap.pmacs.upenn.edu/analysis`, workflow/SOP modules on `/explore/workflow`, assay metadata releases through **V4.1.1 (2026-11-17)**, and official companion code repositories (`faryabiLab`, `PanKbase`, `Gaulton-Lab`, `zhihuanglab`).
**Companion file:** [local_sop_and_schema_inventory.md](../_inventory/local_sop_and_schema_inventory.md) (local metadata spreadsheets and physiology raw data schemas, owned by `local-sop-miner`).
**Constraint note:** This inventory does not reference any code under `02.agent_dev/tessera/`.

---

## 1. Access, Network Status, and Auth Audit (Honest Record)

No access controls, bot checks, logins, or CAPTCHAs were bypassed.

| Target URL / Resource | Method | Status / Response | Notes |
|---|---|---|---|
| `https://hpap.pmacs.upenn.edu/analysis` | `curl -sS -i -L` | **Blocked by anti-bot JS gate** (`HTTP/2 200`, `212 bytes`) | Returns Imperva Incapsula stub: `/_Incapsula_Resource?SWJIYLWA=5074a744e2e3d891814e9a2dace20bd4,719d34d31c8e3a6e6fffd425f7e032f3`, cookies `visid_incap_2853655` and `incap_ses_806_2853655`, `META robots noindex,nofollow`. |
| `https://hpap.pmacs.upenn.edu/explore/workflow` | `curl -sS -i -L` | **Blocked by anti-bot JS gate** (`HTTP/2 200`, `212 bytes`) | Identical Imperva Incapsula stub. |
| `https://hpap.pmacs.upenn.edu/robots.txt` | `curl -sS -L` | **Blocked by anti-bot JS gate** (`212 bytes`) | Identical Imperva Incapsula stub. |
| `https://api.github.com/repos/faryabiLab/hpap-public` | GitHub API / `raw.githubusercontent.com` | **Public, HTTP 200** | Official contents of the PANC-DB front-end `public/` folder (5,459 files; last pushed `2026-12-22`). Primary source for `assets/interactive-analysis/`, `assets/workflow/`, `assets/getting_started/`, `assets/metadata/latest/`, `history/index.html`, `genetic-risk-score/`, and `external_data/`. |
| `https://api.github.com/repos/faryabiLab/hpap` | GitHub API | **HTTP 404** | Private or unavailable; front-end/back-end React/Node source code is not publicly readable. |
| `https://api.github.com/repos/faryabiLab/hpap-hub` | GitHub API | **HTTP 404** | Private or unavailable; internal HPAP documentation hub is not publicly readable. |
| `https://pub-data.faryabilab.com/` | Python `urllib` | **Public, HTTP 200** | Accessible directly (`35 bytes`). |
| `https://pub-data.faryabilab.com/hpap-history/` | Python `urllib` | **Public, HTTP 200** | Open directory index hosting legacy revoked datasets (`V1.0.1/`, `V1.0.2/`, `V1.1.0/`, `V2.0.1/`, `V2.1.0/`, etc.). |
| `https://pub-data.faryabilab.com/wugb/accessories/` | Python `urllib` | **HTTP 404** | Path not listed/available at that directory root; track URLs under `pub-data.faryabilab.com/wugb/manduchi/2026-12-01/*.bw` are referenced in `external_data/2026-12-01-manduchi.json`. |
| `https://faryabi16.pmacs.upenn.edu/wugb/` | Python `urllib` | **SSL Error** | `CERTIFICATE_VERIFY_FAILED`: hostname mismatch against TLS certificate. Referenced in `external_data/2025-12-09-manduchi.json`. |
| PANC-DB raw file downloads | Portal policy (`getting_started/index.html`) | **Login required** | Users must register/login at `https://hpap.pmacs.upenn.edu/explore/register` to download raw assay files. |
| Controlled-access human WGS / raw genomic data | dbGaP `phs002465.v2.p1` (also `v1.p1` in older release notes) | **Controlled access (dbGaP)** | Actual WGS files reside on dbGaP; PANC-DB displays only availability/data status (`V4.0.0`). |

### Data Verification Note on Local PDF
- `1-s2.0-S1550413122005009-main.pdf` is **Olaniru et al. (2023)**, *Cell Metabolism* 35:184–199, DOI `10.1016/j.cmet.2022.11.009` ("Single-cell transcriptomic and spatial landscapes of the developing human pancreas", fetal 8–20 PCW). It is **not** an HPAP/PANC-DB methods paper and is excluded from HPAP method citations below.

---

## 2. Master Overview Table

### 2.1 The 9 Interactive Analysis Cards on `https://hpap.pmacs.upenn.edu/analysis`

Confirmed directly from the 9 card thumbnails in `faryabiLab/hpap-public/assets/interactive-analysis/` plus search-indexed summaries of `/analysis`. Sub-route paths inside the React SPA are not publicly exposed because `faryabiLab/hpap` returns HTTP 404 and `/analysis` serves the Incapsula stub.

| # | Card Asset (`assets/interactive-analysis/`) | Module Name | Primary Tool / Engine | Auth Required | Public Companion Source |
|---|---|---|---|---|---|
| 1 | `data_analysis.jpg` | Clinical Data Analysis | PANC-DB interactive dashboard | Public view (login for raw download) | `assets/metadata/latest/PancDB_Donors.xlsx`; `PanKbase/PanKbase-donor-summary` |
| 2 | `grs.jpg` | Ancestry & Genetic Risk Score (GRS) | TGD Lab GRS & ancestry pipeline | Public CSV & dictionary in GitHub | `faryabiLab/hpap-public/genetic-risk-score/` |
| 3 | `perifusion.jpg` | Islet Function / Perifusion Analysis | R AUC/SI script (UPenn) + TracePipeline (PanKbase) | Public view (login for raw CSV) | `faryabiLab/hpapdata-utils/calculate_perifusion/`; `PanKbase/functional_data_processing_pipeline` |
| 4 | `cellXGene_RNA.jpg` | Islet scRNA-seq (CELLxGENE) | Seurat/sctransform + scDblFinder + scSorter → AnnData → CELLxGENE | Public view (download gated) | `faryabiLab/HPAP-scRNA-seq-Workflow-2022`; `Gaulton-Lab/HPAP-scRNA-seq` |
| 5 | `toomanycells.jpg` | Islet scRNA-seq (TooManyCells) | `too-many-cells` (Haskell, hierarchical spectral clustering) | Public view | `faryabiLab/too-many-cells` |
| 6 | `cellXGene_lymph.jpg` | Pancreatic Lymph Node (PLN) Multiome | 10x Multiome (ATAC+RNA) → CELLxGENE (>302,631 cells) | Public view (raw FASTQ gated) | `assets/workflow/Immunobiology/Immunobiology.protocol 8.html` |
| 7 | `cellXGene_spleen.jpg` | Spleen Multiome | 10x Multiome (ATAC+RNA) → CELLxGENE (>328,855 cells) | Public view (raw FASTQ gated) | `assets/workflow/Immunobiology/Immunobiology.protocol 8.html` |
| 8 | `genome_browser.jpg` | Genome Browsing (WGBS, EM-Seq, ONT, Bulk RNA-seq, Bulk ATAC-seq) | WashU Epigenome Browser (WUGB) | Public track JSON (raw FASTQ gated) | `faryabiLab/wugb-utils`; `external_data/*.json`; `PanKbase-UCSC-Genome-Track-Hubs` |
| 9 | `tissue_lab.jpg` | AI-Assisted H&E Histology Analysis | TissueLab agentic AI system | Cloud sign-in for hosted features; local Python service | `zhihuanglab/TissueLab`; `zhihuanglab/TissueLab-SDK` |

### 2.2 Additional PANC-DB / HPAP Assay & Workflow Modules

Derived from `faryabiLab/hpap-public/assets/workflow/` (34 HTML + PDF SOPs), `assets/metadata/latest/` (29 spreadsheets + `README.xlsx`), `history/index.html`, and official partner repositories.

| # | Module | Metadata Spreadsheet (`assets/metadata/latest/`) | Primary Site / Lab | Auth Required |
|---|---|---|---|---|
| 10 | Oxygen Consumption Rate (OCR) | `PancDB_Oxygen-Consumption_metadata_2023-08-18.xlsx` | UPenn (Stoffers Lab) | Login for raw download |
| 11 | Intracellular Ca²⁺ & Hoshi Electrophysiology | `PancDB_Calcium-Imaging_metadata_2023-05-24.xlsx` | UPenn (Stoffers & Hoshi Labs) | Login for raw download |
| 12 | Whole-Cell Patch-Clamp & Patch-seq | `PancDB_Patch-seq_patching_metadata_2023-12-22.xlsx`, `PancDB_Patch-seq_sequencing_metadata_2023-12-22.xlsx` | U. Alberta (MacDonald Lab) + Stanford (Kim Lab) | Login for raw download |
| 13 | Islet Quality, Viability & Sorting | `PancDB_sort-data_metadata_2022-06-15.xlsx` (+ Isolation PDFs) | Vanderbilt (Powers/Brissova), UPenn (Kaestner), Stanford (Kim) | Login for raw download |
| 14 | Bulk RNA-seq (Whole Islet & Sorted Cells) | `PancDB_RNA-seq_metadata_2026-07-16.xlsx`, `PancDB_Stanford_RNA-seq_metadata_2022-06-15.xlsx` | UPenn (Kaestner), Stanford (Kim) | Login for raw download |
| 15 | Bulk ATAC-seq & Islet scATAC-seq | `PancDB_ATAC-seq_metadata_2022-06-15.xlsx`, `PancDB_Stanford_ATAC-seq_metadata_2022-06-15.xlsx`, `PancDB_scATAC-seq_metadata_2022-06-15.xlsx` | UPenn (Kaestner), Stanford (Kim) | Login for raw download |
| 16 | DNA Methylome & Modifications (WGBS, EM-Seq, ONT) | Listed in `external_data/dna_modification.json` & dbGaP | UPenn (Kaestner / Manduchi) | Public bigWig JSON; raw reads on dbGaP |
| 17 | Islet snMultiome (ATAC+RNA) & Stanford Smart-seq2 scRNA-seq | `PancDB_snMultiome(ATAC+RNA)_Islets_metadata_2024-12-31.xlsx`, `PancDB_Stanford_scRNASeq_metadata_2025-04-21.xlsx`, `PancDB_Stanford_scRNA-seq_metadata_2022-06-15.xlsx` | UPenn (Kaestner), Stanford (Kim) | Login for raw download |
| 18 | PanKbase Downstream scRNA-seq / Pseudobulk DEG / PCA / Fine-mapping | PanKbase Data Library (`data.pankbase.org`) | PanKbase (Parker, Gaulton, et al.) | Public code & selected matrices |
| 19 | CyTOF (Islet Suspension Mass Cytometry) | `PancDB_CyTOF_metadata_2022-11-27.xlsx` | UPenn (Kaestner) | Login for raw download |
| 20 | Imaging Mass Cytometry (IMC) & AnnoSpat | `PancDB_Imaging-mass-cytometry_metadata_2023-12-22.xlsx` | UPenn (Kaestner / Faryabi) | Public preview TIFFs in GitHub; raw files gated |
| 21 | CODEX Multiplexed Imaging | `PancDB_CODEX_metadata_2025-06-11.xlsx` | Vanderbilt (Powers/Brissova) | Login / Pancreatlas cross-link |
| 22 | FFPE / OCT / Islet-Embedding Histology | `assets/histology/` (813 preview files); SVS raw | Penn Medicine BioBank, Vanderbilt | Preview public; raw SVS gated |
| 23 | Flow Cytometry (Lineage, B-cell, CD8⁺ T, CD4⁺ T) & Tetramer FACS | 4 files dated `2024-05-30` (`Immune-lineage`, `B cells`, `T-cells`, `Tetramer-Ag-specific`) | UPenn (Betts Lab) | Login for raw download |
| 24 | BCR-seq (IGH V-region) & TCR-seq (TRB V-region) | `PancDB_BCRseq_metadata_2024-10-11.xlsx`, `PancDB_TCR-seq_metadata_2025-09-19.xlsx` | UPenn (Luning Prak Lab) | Login for raw download |
| 25 | CITE-seq (RNA+ADT+HTO) & TEA-seq (ATAC+RNA+ADT) & Immune scMultiome | `PancDB_CITE-seq_metadata_2023-12-22.xlsx`, `PancDB_TEA-seq_metadata_2025-01-24.xlsx`, `PancDB_ScMultiome(ATAC+RNA)_Immune_metadata_2026-11-17.xlsx` | UPenn (Betts, Vahedi Labs) | Login for raw download |
| 26 | Whole Genome Sequencing (WGS) / WES / HLA | Availability on PANC-DB; raw files on dbGaP | HPAP Consortium | **dbGaP controlled access (`phs002465.v2.p1`)** |

---

## 3. Detailed Module Specifications

### Module 1: Clinical Data Analysis (`data_analysis.jpg`)
- **URLs:** `https://hpap.pmacs.upenn.edu/analysis`; `https://hpap.pmacs.upenn.edu/explore/donor?by_donor`; `https://hpap.pmacs.upenn.edu/explore/download?dataStatus`.
- **Auth:** Interactive summary view is public; downloading `.docx`/`.xlsx` donor files requires login.
- **Inputs:** Donor clinical tables (`PancDB_Donors.xlsx`; local `Donor_Summary_222.xlsx` documented in companion inventory). Fields include demographics (age, sex, race/ethnicity, BMI), clinical diagnosis, HbA1c, C-peptide, autoantibodies (GADA, IA-2A, ZnT8A, IAA), HLA typing, medications/treatment history, serology, and islet quality/isolation metrics.
- **Preprocessing / QC:** Donors become live on PANC-DB only after clinical data are finalized (~14-day lag post-acceptance). Release V4.1.1 (2026-11-17) lists donors up to `HPAP-219` live (`221` accepted). RRIDs became mandatory citations starting V2.0.1 (2021-09-15).
- **Tools / Versions:** PANC-DB portal frontend (private repo). PanKbase companion Shiny app: `https://github.com/PanKbase/PanKbase-donor-summary` (live at `https://pankbase.org/donor-metadata.html`).
- **Statistical Tests / Groupings:** Stratifies by disease group (`No Diabetes`, `AAb+`, `T1DM`, `T2DM`; sub-diagnoses include `T1DM (recent DKA)`, `T2DM Gastric bypass`, `T2DM LADA?`, etc.). Standard confounders: age, sex, BMI, race/ancestry, HbA1c, cold ischemia time, islet purity/viability. Specific hypothesis test implementations in the SPA are not specified in public docs.
- **Visualizations:** Donor filter sidebar, donor summary cards (with CyTOF endocrine pie snapshot), per-donor tabs (Clinical, Islet Isolation, Islet Function, Islet Composition, IMC, Histology, Sequencing Data), Data Status matrix (`Available`, `Pending`, `Never`, `Revoked`).
- **Papers / Citations:** Kaestner et al., *Diabetes* 2019 (`10.2337/db19-0058`); Shapira et al., *Cell Metabolism* 2022 (34(12):1906–1913, HPAP-T2D).
- **Caveats / Limitations:** Five donor diagnoses were reclassified in **V4.0.0 (2025-08-18)**: `HPAP-010` (`T2DM LADA?` → `T1DM`), `HPAP-069` (`No Diabetes` → `T2DM`), `HPAP-141` (`No Diabetes` → `T1DM`), `HPAP-157` (`No Diabetes` → `T2DM`), `HPAP-181` (`T2DM` → `No Diabetes`). Always verify diagnosis against the latest donor release table.

---

### Module 2: Ancestry & Genetic Risk Score (GRS) (`grs.jpg`)
- **URLs:** `https://hpap.pmacs.upenn.edu/analysis`; raw table `https://raw.githubusercontent.com/faryabiLab/hpap-public/master/genetic-risk-score/grs_ancestry_04092024.csv`; dictionary `https://raw.githubusercontent.com/faryabiLab/hpap-public/master/genetic-risk-score/Data_Dictionary_TGD_GRS.pdf`.
- **Auth:** Summary CSV and data dictionary are public on GitHub. Raw individual-level WGS files are controlled access on dbGaP (`phs002465.v2.p1`).
- **Inputs:** WGS (`n=116` donors) or SNP Array (`n=17` donors) genotypes; `23` donors in `grs_ancestry_04092024.csv` have empty `Source` field (total `156` donor rows).
- **Preprocessing / QC & Columns:**
  - Ancestry probabilities across 5 superpopulations (`1_AFR`, `1_AMR`, `1_EAS`, `1_EUR`, `1_SAS`) and 26 1000 Genomes subpopulations (`2_ACB` through `2_YRI`). Primary assigned classes: `SuperPopulationClass` (`EUR: 91`, `AMR: 34`, `AFR: 28`, `EAS: 3`), `PopulationClass`.
  - T1D-GRS components: `HLA DR/DQ` (interaction model), `HLA Class 1`, `HLA Class 2` (excluding DR/DQ haplotypes), `Non-HLA`, total `T1D-GRS` (67 variants, Sharp et al. 2019 GRS2).
  - T2D-GRS components: total `T2D-GRS` (338 variants, Mahajan et al. 2022) and 5 partitioned polygenic scores (DiCorpo et al. 2022): `BETA_CELL`, `PROINSULIN`, `OBESITY`, `LIPODYSTROPHY`, `LIVER_LIPID`.
  - Scaled outputs: `T1D-GRS%` / `T2D-GRS%` (cohort centile in dictionary; note CSV file itself contains `T1D-GRS_norm` / `T2D-GRS_norm`, min-max scaled across all samples in the file).
- **Tools / Versions:** "TGD Lab Pipeline" (exact CLI version and software scripts are not published in `hpap-public`). dbGaP separately runs GRAF-pop for ancestry inference (`phs002465`).
- **Statistical Tests / Groupings:** Cohort breakdown in CSV: `No Diabetes` (`81`), `T2DM` (`35`), `T1DM` (`30`), `T1DM (recent DKA)` (`3`), `T2DM Gastric bypass` (`2`), `T2DM LADA?` (`1`), `T2DM polycystic ovaries` (`1`), `Recent T1DM Unsuspected` (`1`), `T1DM or MODY, undetermined` (`1`), `T2DM (? prediabetic)` (`1`).
- **Visualizations:** Ancestry probability stacked bars and GRS distributions / scatter plots across disease groups (interactive card on `/analysis`).
- **DOIs / Papers:**
  - Sharp et al., *Diabetes Care* 2019 (`10.2337/dc18-1785`) — T1D-GRS2 (67 SNPs + HLA interaction).
  - Mahajan et al., *Nature Genetics* 2022 (`10.1038/s41588-022-01058-3`) — 338 multi-ancestry T2D signals.
  - DiCorpo et al., *Diabetes Care* 2022 (`10.2337/dc21-1395`) — T2D partitioned polygenic scores.
- **Caveats / Limitations:**
  - Mixed genotyping source (`WGS` vs `Array` vs blank) in the same file.
  - `T1D-GRS_norm` / `T2D-GRS_norm` are min-max scaled **within the specific CSV cohort** (`n=156`), not against an external reference population.
  - Risk scores derived predominantly from EUR GWAS weights transfer unevenly to `AMR`/`AFR`/`EAS` donors (`41.7%` of this file is non-EUR).
  - Note snapshot date `2024-04-09`: predates V4.0.0 diagnosis updates and later donors (`HPAP-157` to `HPAP-219`).

---

### Module 3: Islet Function / Dynamic Perifusion Data Analysis (`perifusion.jpg`)
- **URLs:** `https://hpap.pmacs.upenn.edu/analysis`; UPenn R code `https://github.com/faryabiLab/hpapdata-utils/tree/master/calculate_perifusion`; PanKbase Python code `https://github.com/PanKbase/functional_data_processing_pipeline`; IIDP link-out viewer from donor tab.
- **Auth:** Plots public; raw CSV download requires login.
- **SOP Files (`assets/workflow/Islet Physiology Studies/`):**
  - UPenn (Doris Stoffers Lab, revised 2020-08-10): `Islet physiology protocol 1.html` / `Perifusion.pdf`.
  - Vanderbilt (Powers & Brissova Group, modified 2020-08): `Vanderbilt_Perifusion_1.html` / `Analysis of Islet Function in Dynamic Perifusion System.pdf`.
- **Protocols & Equipment:**
  - **UPenn:** BioRad Econo pump LPC system (37 °C water bath, Waters fraction collector). Krebs buffer (pH 7.4, 114 mM NaCl, 5 mM KCl, 24 mM NaHCO₃, 1 mM MgCl₂·6H₂O, 2.2 mM Ca²⁺, 1 mM Pi, 10 mM HEPES, 0.25% BSA). Buffers A–E: no substrate → 4 mM AAM → 4 mM AAM + 3 mM glucose → 4 mM AAM + 16.7 mM glucose → Buffer E (IBMX/KCl phases; exact row windows below).
  - **Vanderbilt:** Dynamic perifusion normalized by IEQ and hormone content (`pg/100 IEQ/min` and `% content/min`).
- **Input Data Formats:**
  - UPenn CSV (`HPAP-XXX_Perifusion_data.csv`): `TIME` (min), `STIMULUS`, `INSULIN_PER_100_ISLETS`, `GLUCAGON_PER_100_ISLETS`, `ISLET_NUMBER`, `DNA_CONTENT`, `INSULIN_CONTENT`, `GLUCAGON_CONTENT`.
  - PanKbase/HIPP Excel (`HIPP_Report.xlsx`, sheets including `Glucagon Results` and insulin results, `skiprows=4, header=[0,1]`).
- **Exact Tools, Versions & Algorithms:**
  - **UPenn (`calc_and_csv_perifusion.R`, R ≥ 4.0, `readr`):** Hard-coded row indices:
    - `aam`: base `6:10`, test `11:41`
    - `Glu3`: base `37:41`, test `42:61`
    - `G16.7`: base `57:61`, test `62:81`
    - `ibmx`: base `77:81`, test `82:101`
    - `kcl`: base `117:121`, test `122:nrow(df)`
    - Formulas:
      - `I_AUC = sum(ins_test) - mean(ins_base) * length(ins_test)` (unweighted Riemann sum assuming 1-min steps)
      - `I_SI = max(ins_test) / mean(ins_base)`
      - `G_AUC = sum(gluc_test) - mean(gluc_base) * length(gluc_test)`
      - `G_SI = min(gluc_test) / mean(gluc_base)` for `Glu3` and `G16.7`; `max(gluc_test) / mean(gluc_base)` for `aam`, `ibmx`, `kcl`.
    - Exports `HPAP-XXX_Perifusion_summary_with_inputs.csv` and `add_perifusion_calc_<YYMMDD>.sql` for `hpap_records.perifusion_calculated_values`.
  - **PanKbase (`functional_data_processing_pipeline` / TracePipeline, Python ≥ 3.7, `numpy`, `pandas`, `scipy`, `matplotlib`, `openpyxl`):**
    - Parameter CSVs (`INS_IEQ_parameter.csv`, `INS_content_parameter.csv`, `GCG_IEQ_parameter.csv`, `GCG_content_parameter.csv`) specify `PeakName`, `PeakRange`, `BaselineTime`, `MinHeightRatio`, `MinPeakLength`, `BaselineOrPeak`, `NegativePeak`, `CalculateSIorII`.
    - Uses trapezoidal rule AUC on baseline-corrected curve (`curve - baseline` for positive peaks; `baseline - curve` for negative peaks).
    - `SI = peak_max / baseline` (requires `baseline > 0`); `II = baseline / valley_min` (requires `valley_min * baseline > 0`).
    - Maps RRID to HPAP ID via `Donor_Summary_197.xlsx`.
- **Visualizations:** Time-series insulin and glucagon secretion traces overlaid by stimulus blocks; grouped trace plots (`plot_grouped_traces.py`, `plot_traces.py`).
- **Protocols.io:** Related islet perifusion protocol cited in search index: `10.17504/protocols.io.n2bvj6yenlk5` (mouse/multi-stimulus dynamic perifusion reference; verify exact human HPAP DOI in `local_sop_and_schema_inventory.md`).
- **Caveats / Limitations:**
  - `calc_and_csv_perifusion.R` uses **hard-coded row numbers** (`6:10`, `11:41`, ..., `122:nrow(df)`), assuming fixed 1-min sampling and identical protocol timing across donors. Missing rows or different durations silently shift stimulus windows.
  - UPenn and Vanderbilt protocols differ in buffers, stimuli, normalization (`per 100 islets` vs `per 100 IEQ` vs `% content`), and AUC formulas (step sum vs trapezoidal integration with peak detection). Do not pool raw AUCs across centers without harmonization.
  - `G_SI` directionality flips in UPenn R script (minimum ratio for glucose, maximum ratio for AAM/IBMX/KCl), whereas TracePipeline separates `SI` vs `II` (`baseline / valley_min`).
  - `calc_and_csv_perifusion.R` overwrites the same-day `.sql` file on reruns.

---

### Module 4: Islet scRNA-seq — CELLxGENE (`cellXGene_RNA.jpg`)
- **URLs:** `https://hpap.pmacs.upenn.edu/analysis`; workflow R Markdown `https://github.com/faryabiLab/HPAP-scRNA-seq-Workflow-2022` (also rendered at `assets/workflow/scRNAseq/index.html`); companion Gaulton Lab repo `https://github.com/Gaulton-Lab/HPAP-scRNA-seq` (`www.isletgenomics.org`).
- **Auth:** Interactive CELLxGENE viewer is public; raw FASTQ downloads require PANC-DB login.
- **Wet-lab SOP (`assets/workflow/Islet Molecular Phenotyping Studies/imp_p4.html`):** Kaestner Lab, ~5,000 IEQ handpicked islets; Chromium Single Cell 3' v3 / Next GEM v3.1 (earlier donors used Fluidigm C1 HT v2).
- **Input Formats:** 10x Cell Ranger `filtered_feature_bc_matrix/` (`36,601` genes in April 2022 `hpap@67` aggregation: `AAB=10`, `CTL=31`, `T1D=9`, `T2D=17`). Portal later expanded to `>270,000` cells from `>70` donors (`getting_started/index.html`). Converted from Seurat `.rds` to AnnData `.h5ad` for CELLxGENE.
- **Exact Preprocessing / QC (`HPAP-scRNA-seq-Workflow-2022/index.Rmd`):**
  1. `CreateSeuratObject(counts = panc_data, min.cells = 3, min.features = 200)` (prose mentions "three fifty", but code runs `min.features = 200`).
  2. Compute `percent.mt` via `PercentageFeatureSet(..., pattern = "^MT-")`.
  3. Doublet detection per donor (`samples = "sample_id"`) via `scDblFinder::scDblFinder(panc.sce, samples="sample_id", clusters=FALSE, BPPARAM=MulticoreParam(10))`; keep `scDblFinder.class == "singlet"`.
  4. Cell filter: `nFeature_RNA > 200 & nFeature_RNA < 9000 & percent.mt < 25 & nCount_RNA < 100000`.
  5. Normalization: `SCTransform(panc_new, method = "glmGamPoi", variable.features.n = 3000, vars.to.regress = "percent.mt")`.
  6. Dimensionality reduction & clustering: `RunPCA()` → `RunUMAP(dims = 1:20)` → `FindNeighbors(dims = 1:20)` → `FindClusters(resolution = 0.8, method = "igraph")`.
  7. Annotation: semi-supervised marker-based `scSorter(expr, anno)` using SCT normalized matrix + `topgenes` (top 3,000 HVGs expressed in `>10%` of cells, unioned with canonical markers in `anno.csv`). Note `Unknown` cells excluded from stacked composition bar plot; `Stellates_Mesenchymal` renamed to `Stellates`, `PP_Gamma` to `PP`.
  8. Canonical markers plotted: `PRSS1`, `REG1A`, `CPA1`, `CPA2`, `GCG`, `GC`, `TTR`, `INS`, `IAPP`, `GHRL`, `COL1A1`, `PDGFRB`, `RGS10`, `THY1`, `VWF`, `CD93`, `PPY`, `SST`, `NCF2`, `PTPRC`.
- **Companion Pipeline (`Gaulton-Lab/HPAP-scRNA-seq`):**
  - Steps: `HPAP-Initial-Clustering.R` → `HPAP-SoupX.R` (ambient RNA removal) → `HPAP-Scrublet.R` / `Python_Scrublet_Script.py` (doublets) → `HPAP-Post-Processing.R` → `HPAP-DESeq.R` (pseudobulk DE) → `HPAP-Azimuth-Reference.R`.
- **Statistical Tests / Visuals (CELLxGENE):** UMAP, t-SNE, PCA embeddings; color/subset by `cell_type`, `disease_state`, `hpap_id`, continuous gene counts, lasso selection; bivariate gene scatterplots (e.g., `INS` vs `GCG`); built-in interactive differential expression (Welch's t-test in standard CELLxGENE).
- **DOIs / Papers:**
  - Fasolino et al., *Nature Metabolism* 2022 (4(2):284–299) — HPAP T1D multi-omics.
  - Patil et al., *Nature Metabolism* 2023 (`10.1038/s42255-023-00806-x`) — HPAP islet scRNA-seq resource.
  - Elgamal et al., *bioRxiv* 2023 (`10.1101/2023.02.03.526994`) — Gaulton Lab islet reference map.
- **Caveats / Limitations:**
  - CELLxGENE interactive differential expression has a **50,000-cell upper limit** across population 1 + population 2 (`getting_started/index.html`). It also runs cell-level tests that ignore donor pseudoreplication; use donor-level pseudobulk (`DESeq2` / `EasyDE`) for inference.
  - `HPAP-scRNA-seq-Workflow-2022` does **not** run ambient RNA removal (SoupX/CellBender) or batch integration (Harmony/Seurat RPCA/CCA). Also note a minor prose/code mismatch (`min.features`: prose says "three fifty", code uses `200`).
  - Legacy CellRanger output files were archived and removed from PANC-DB starting **V2.1.1 (2022-06-15)**; PANC-DB now hosts raw FASTQs for genomic assays only.
  - Donor `HPAP-028` scRNA-seq was revoked (V1.0.2); `HPAP-093` old FASTQs were replaced (V2.1.1).

---

### Module 5: Islet scRNA-seq — TooManyCells (`toomanycells.jpg`)
- **URLs:** `https://hpap.pmacs.upenn.edu/analysis`; repo `https://github.com/faryabiLab/too-many-cells` (Haskell, Nix/Docker builds; v3.0.0.0).
- **Auth:** Interactive tree view is public.
- **Inputs:** Filtered count matrix (`--matrix-path`, supports 10x Market Matrix directory or CSV; multiple matrices accepted), optional cell labels (`--labels-file`).
- **Exact Algorithm & Parameters:**
  1. Normalization (`--normalization`): defaults to TF-IDF; v3.0.0.0 adds composable normalizations (`QuantileNorm`, `MinMaxNorm`, `TransposeNorm`, `UQNorm`, `NoneNorm` for pre-normalized data).
  2. Recursive bi-partitioning via hierarchical spectral clustering maximizing Newman-Girvan modularity (`--min-modularity`; splits stop when modularity ≤ 0 or below threshold).
  3. Tree pruning via `--min-size` (minimum leaf cell count), `--smart-cutoff` (e.g. `4`× MAD-based minimum node size), `--max-proportion`. Re-visualizations reuse cached tree via `--prior <out_dir>`.
  4. Subcommands: `make-tree` (tree + `cluster_tree.json`, `cluster_info.csv`, `node_info.csv`, `cluster_diversity.csv`, `clumpiness.csv`, `dendrogram.svg`, `graph.dot`), `interactive`, `differential` (node/clade vs clade DE), `diversity` (Shannon/Simpson/Gini clade diversity across priors), `paths` (shortest path / distance on tree), `classify`, `peaks` / `--lsa` (**TooManyPeaks** for scATAC-seq), `motifs` (HOMER/MEME wrapper), `spatial` (**AnnoSpat** integration).
- **Visualizations:** Pruned radial/cladogram dendrograms (`dendrogram.svg`), pie-chart nodes by donor/disease/cell type, modularity-colored trees, gene-expression overlays, clumpiness heatmaps.
- **DOIs / Papers:**
  - Schwartz et al., *Nature Methods* 2020 (`10.1038/s41592-020-0748-5`) — TooManyCells.
  - Schwartz et al., *Cell Reports* 2021 (`10.1016/j.celrep.2021.109575`) — TooManyPeaks.
- **Caveats / Limitations:** Installation requires Nix or Docker (`stack` unsupported for `>= v2.0.0.0`). Without `--prior`, every visualization re-runs the full tree construction. `differential` and `gene expression` overlays require `--matrix-path` alongside `--prior`.

---

### Modules 6 & 7: Pancreatic Lymph Node (PLN) Multiome & Spleen Multiome (`cellXGene_lymph.jpg`, `cellXGene_spleen.jpg`)
- **URLs:** `https://hpap.pmacs.upenn.edu/analysis` (two separate CELLxGENE cards: **PLN Multiome: >302,631 cells**; **Spleen Multiome: >328,855 cells**).
- **Auth:** Public CELLxGENE viewers; raw FASTQs require PANC-DB login.
- **SOP Files (`assets/workflow/Immunobiology/`):** `Immunobiology.protocol 8.html`, `Single-cell Multiome (ATAC+RNA).pdf`, `Chromium_NextGEM_Multiome_ATAC_GEX_User_Guide_RevE.pdf`, `Nuclei_Isolation_ATAC_GEX_Sequencing_RevC.pdf` (Vahedi Lab, 2022-06-28).
- **Metadata:** `PancDB_ScMultiome(ATAC+RNA)_Immune_metadata_2026-11-17.xlsx` (updated V4.1.1 with 30 new FASTQ files from 3 donors; earlier major release in V3.1.3 on 2025-04-15).
- **Inputs & Wet-Lab Prep:** Frozen single-cell suspensions from peri-pancreatic lymph nodes (PLN) and spleen thawed at 37 °C, washed (400 g, 5 min, 4 °C), optional FACS cleanup for dead cells/debris/granulocytes, nuclei isolation → 10x Chromium Next GEM Single Cell Multiome ATAC + Gene Expression.
- **Computational Processing:** Specific Cell Ranger ARC version, doublet tool, peak caller, WNN parameters, and cell-type marker table for the hosted PLN/Spleen CELLxGENE objects are **not specified in public `hpap-public` repos** (hosted in private/upstream repos). Partner PanKbase repo `PanKbase/Multiome-Doublet-Detection-NextFlow` shows CellBender + DoubletFinder + demuxlet + Seurat Nextflow building blocks.
- **Visualizations:** CELLxGENE UMAP/embeddings, cell-type/donor/disease coloring, gene expression, interactive DE (subject to 50,000-cell limit).
- **Caveats / Limitations:** Tissue-specific multiome datasets (PLN vs spleen) are hosted as separate viewers; verify donor IDs across releases V3.1.3 and V4.1.1. Downstream statistical inference must aggregate at donor level, not cell level.

---

### Module 8: Genome Browsing — WashU Epigenome Browser (`genome_browser.jpg`)
- **URLs:** `https://hpap.pmacs.upenn.edu/analysis`; WashU Epigenome Browser `https://epigenomegateway.wustl.edu/browser/`; utility repo `https://github.com/faryabiLab/wugb-utils`; track JSONs in `faryabiLab/hpap-public/external_data/`; PanKbase UCSC hubs `https://github.com/PanKbase/PanKbase-UCSC-Genome-Track-Hubs` (`01-ATAC-Seq`, `02-ATAC-Seq-cCRE`, `hg38`).
- **Auth:** Public track loading via JSON / BigWig URLs (note `faryabi16.pmacs.upenn.edu` TLS mismatch caveat in Section 1; `pub-data.faryabilab.com` is HTTP 200). Raw sequencing files require login or dbGaP.
- **Available Track Types:**
  - **DNA Methylome / Modifications** (`external_data/dna_modification.json`, `92` donors):
    - `2025-12-09-manduchi.json` (`296` tracks): `WGBS` (`156` tracks; `78` donor×cell_type entries) and `EM-Seq` (`140` tracks; `70` donor×cell_type entries), reporting `5hmC+5mC` methylation fraction and coverage bigWigs (`estimated_purity` quartile tags e.g. `0%-25%`, `75%-100%`).
    - `2026-12-01-manduchi.json` (`147` tracks, released V4.1.1): `ONT` long-read methylation for `49` donor×cell_type samples (`5hmC`, `5mC`, and `5hmC+5mC`, fixed scale `yMin=0, yMax=100`, `snp_filt`).
  - **Bulk RNA-seq** bigWigs (RPM/normalized stranded tracks; see Module 14).
  - **Bulk ATAC-seq** bigWigs (see Module 15).
- **Tools / Scripts:** `wugb-utils/make_wugb_json.py` scans server directories for `.bw` (`bigwig`), `.cool` (`cool`), and `.hic` (`hic`) files to emit `wugb.json` + `wugb_url.txt`. `external_data/merge_dna_modification.py` merges new Manduchi JSON batches into `dna_modification.json` (Python 3.9+).
- **Caveats / Limitations:** Track server URL migration in progress (`2025-12-09` JSON points to `faryabi16.pmacs.upenn.edu` which failed TLS hostname verification; `2026-12-01` JSON points to `pub-data.faryabilab.com`). Always inspect `estimated_purity` metadata on sorted-cell tracks before comparing alpha vs beta methylation. Note `external_data/README.md` describes `dna_modification.json` as representing the "fake" [i.e. synthetic/mock-schema-aligned or legacy-renamed] metadata wrapper used by front-end and back-end; treat individual track URLs as authoritative.

---

### Module 9: AI-Assisted H&E Histology Analysis — TissueLab (`tissue_lab.jpg`)
- **URLs:** `https://hpap.pmacs.upenn.edu/analysis`; platform `https://www.tissuelab.org`; repos `https://github.com/zhihuanglab/TissueLab` and `https://github.com/zhihuanglab/TissueLab-SDK`; experiments `https://github.com/zhihuanglab/TissueLab-Experiment`.
- **Auth:** Core engine runs as a local Python (`>=3.11`) + Node (`>=24`) Electron/web service; sign-in, profile, and Community features use the hosted TissueLab cloud. License: Penn Academic.
- **Inputs:** Whole-slide histology images (SVS/TIFF, DICOM, iSyntax via `tissuelab_sdk.wrapper.{common,isyntax,windows}`), regional bounding boxes, and natural-language research questions.
- **Architecture / Workflow:** Co-evolving agentic AI system:
  1. User asks a research question about a slide.
  2. Agent plans an executable workflow of task nodes (tissue segmentation, cell/object classification, quantitative measurement).
  3. Intermediate visual overlays are displayed on the slide.
  4. Expert reviews and corrects outputs; corrections feed back at model-, strategy-, and slide-level without retraining the underlying foundation model.
- **DOIs / Papers:** TissueLab preprint `arXiv:2509.20279` (`https://arxiv.org/abs/2509.20279`).
- **Caveats / Limitations:** TissueLab's desktop GUI/Electron app requires a local browser/display; on headless Linux CLI, programmatic use requires inspecting/invoking the local Python task-node service or `tissuelab_sdk` wrappers directly. Exact pancreas-specific model weights and H&E validation metrics deployed inside PANC-DB are not published in `faryabiLab/hpap-public`.

---

### Module 10: Oxygen Consumption Rate (OCR)
- **SOP:** `assets/workflow/Islet Physiology Studies/Islet physiology protocol 2.html` / `Oxygen Consumption.pdf` (Doris Stoffers Lab, revised 2020-08-18).
- **Metadata:** `PancDB_Oxygen-Consumption_metadata_2023-08-18.xlsx`.
- **Assay / Equipment:** Phosphorescence quenching using Oxyphor G3 (palladium-tetrabenzoporphyrin encapsulated in gen-2 poly-arylglycine dendrimer). Peristaltic pump perfusion at 37 °C with artificial-lung gas exchanger (20% O₂, 5% CO₂, N₂ balance) in Krebs buffer + 1% fatty-acid-free BSA.
- **Analysis / Metrics:** Measures oxygen partial pressure difference (OCR) across metabolic substrates/inhibitors (exact file columns/headers documented in `local_sop_and_schema_inventory.md`). No separate public OCR processing script exists in `faryabiLab` or `PanKbase` GitHub repos.

---

### Module 11: Intracellular Ca²⁺ Imaging & Hoshi Electrophysiology
- **SOPs:** `Islet physiology protocol 3.html` / `Intracellular Calcium Measurement.pdf` (Stoffers Lab, 2020-08-19); `Islet physiology protocol 4.html` / `Intracellular Calcium Flux and Electrophysiology.pdf` (Hoshi Lab, 2020-07-15).
- **Metadata:** `PancDB_Calcium-Imaging_metadata_2023-05-24.xlsx`.
- **Assay / Equipment:** Fura-2AM dual-wavelength ratiometric fluorescence imaging on Zeiss Observer.Z1 with perfusion stage (37 °C, 5% CO₂) and AxioVision software. Krebs buffer (0.25% BSA): Buffer A (no substrate), B (4 mM AAM), C (4 mM AAM + 3 mM glucose), D (4 mM AAM + 16.7 mM glucose), E (subsequent phase; see SOP PDF).
- **Analysis:** Ratio time-series per islet / dispersed cell; exact header variants documented in `local_sop_and_schema_inventory.md`. No public automated Ca²⁺ analysis script found in `faryabiLab` or `PanKbase`.

---

### Module 12: Whole-Cell Patch-Clamp & Patch-seq
- **SOPs:** `Islet physiology protocol 5.html` / `.pdf` (MacDonald Lab, U. Alberta, revised 2020-09-09); sequencing via Stanford Smart-seq2 (`Stanford_scRNAseq.html`, Kim Lab, 2021-08-11).
- **Metadata:** `PancDB_Patch-seq_patching_metadata_2023-12-22.xlsx` and `PancDB_Patch-seq_sequencing_metadata_2023-12-22.xlsx` (note: do not parse the sequencing Excel with crashing XML library — see companion inventory warning).
- **Equipment / Solutions:** HEKA EPC10 amplifier, Zeiss inverted microscope, Sutter MP-225 micromanipulator, PatchMaster/Fitmaster software. Extracellular (mM): 118 NaCl, 20 TEA, 5.6 KCl, 1.2 MgCl₂, 2.6 CaCl₂, 5 HEPES, 1/5/10 glucose (pH 7.4). Pipette (mM): 125 Cs-glutamate, 10 CsCl, 10 NaCl, 1 MgCl₂, 0.05 EGTA, 5 HEPES, 0.1 cAMP, 3 Mg-ATP (pH 7.15). Cytoplasm aspirated into lysis buffer with RNase inhibitor + ERCC (1:600,000) for Smart-seq2.
- **Protocols.io:** `10.17504/protocols.io.bv3un8nw` (whole-cell patch clamp of dispersed human islet cells, MacDonald Lab).
- **Caveat (V3.1.1 release note):** A complete Patch-seq dataset requires linking **both** University of Alberta patching/electrophysiology records **and** Stanford single-cell RNA-seq records for the same donor/cell.

---

### Module 13: Islet Isolation, Quality, Viability & FACS Sorting
- **SOPs (`assets/workflow/Islet Physiology Studies/` & `Islet Molecular Phenotyping Studies/`):**
  - `Vanderbilt_Physiology1.html` — Islet composition and purity by immunofluorescence.
  - `Vanderbilt_Physiology2.html` — Qualitative/quantitative DTZ assessment (IEQ definition).
  - `Vanderbilt_Physiology3.html` — Qualitative viability by FDA/PI staining.
  - `Vanderbilt_Physiology4.html` — Quantitative viability by Trypan Blue.
  - `imp_p2.html` / `Human Islet Sorting.pdf` (Kaestner Lab, adapted from Grompe lab) — Sorting alpha, beta, and acinar cells.
  - `Stanford_islet_sorting.html` (Kim Lab, T2D donors) — SONY sorter, NearIR live/dead gating.
- **Metadata:** `PancDB_sort-data_metadata_2022-06-15.xlsx`; per-donor PDFs `HPAP-XXX.Islet.Isolation.pdf`.
- **Key Metrics:** Islet equivalent (IEQ), purity %, viability %, cold ischemia time, culture time, sorted fraction counts/purity. Use as technical covariates in downstream transcriptomic and physiological models.

---

### Module 14: Bulk RNA-seq (Whole Islets & Sorted Endocrine/Exocrine Cells)
- **Metadata:** `PancDB_RNA-seq_metadata_2026-07-16.xlsx` (updated V4.1.1 with 33 new FASTQs across 16 donors); `PancDB_Stanford_RNA-seq_metadata_2022-06-15.xlsx` (T2D donors).
- **SOPs:** `imp_p6.html` / `Bulk RNA sequencing.pdf` (Kaestner Lab, modified 2024-08-26; 250k–500k cells; Illumina TruSeq Stranded Total RNA Gold); `Stanford_bulk_RNAseq.html` (Kim Lab, SMARTer Stranded Total RNA-Seq Kit v2).
- **Official WDL Pipeline (`https://github.com/faryabiLab/dockerize-workflows`, `workflows/rna_seq/rnaseq.wdl`):**
  1. **Trim/QC:** `TrimGalore v0.6.10` + `cutadapt` + `FastQC` (`-q 15 --paired --fastqc --phred33 --gzip --stringency 5 --illumina -e 0.1 --length 20`).
  2. **Alignment:** `STAR v2.7.10b` (`--outFilterType BySJout --outFilterIntronMotifs RemoveNoncanonicalUnannotated --alignIntronMax 100000 --outSAMstrandField intronMotif --outSAMunmapped Within --chimSegmentMin 25 --outSAMtype BAM Unsorted`).
  3. **Filtering:** `samtools` (`-F 4 -f 2`, MAPQ `-q 20`, `fixmate -r`, remove scaffolds via `ChromNoPatch.txt`), `Picard v3.1.0` `MarkDuplicates` (`VALIDATION_STRINGENCY=SILENT`), remove duplicates/QC-fail (`-F 516`), optional `bedtools v2.31.0` blacklist subtraction (`intersect -v`).
  4. **Quantification:** `subread featureCounts v2.0.2` (`-t exon -g gene_id -s 1`, adding `-O -p` for paired-end).
  5. **Browser tracks:** normalized BedGraph → BigWig (`make_bigWig.wdl`).
- **Companion QC — Deconvolution (`history/index.html` V2.1.0):** HPAP ran **MuSiC** deconvolution on sorted bulk RNA-seq and WGBS samples. Pass thresholds: **beta fraction ≥ 70%** for sorted beta samples; **alpha fraction ≥ 85%** for sorted alpha samples. Failed samples were revoked in V2.0.1 and V2.1.0 (legacy copies archived at `pub-data.faryabilab.com/hpap-history/`).
- **Caveat:** Check `V2.0.1` and `V2.1.0` revocation lists and **always** perform cell-type deconvolution QC on sorted bulk RNA-seq before differential expression. Note `V1.0.1` removed outdated read count files.

---

### Module 15: Bulk ATAC-seq & Islet scATAC-seq
- **Metadata:** `PancDB_ATAC-seq_metadata_2022-06-15.xlsx`; `PancDB_Stanford_ATAC-seq_metadata_2022-06-15.xlsx`; `PancDB_scATAC-seq_metadata_2022-06-15.xlsx`.
- **SOPs:** `imp_p1.html` / `ATAC Sequencing.pdf` (Kaestner Lab, 2020-02-20); `Stanford_bulk_ATACseq.html`; `imp_p5.html` / `scATAC Sequencing.pdf` (~5,000 IEQ, Chromium Single Cell ATAC Rev D).
- **Bulk ATAC-seq / ChIP-seq WDL Pipeline (`faryabiLab/dockerize-workflows`, `workflows/chip_atac_seq/chipseq.wdl` + `peak_calling/peakcalling.wdl`):**
  1. `TrimGalore v0.6.10` + `FastQC` (`-q 15 --stringency 5 --length 20`).
  2. `bwa mem` (`-k 19 -w 100 -d 100 -r 1.5 -c 10000 -A 1 -B 4 -O 6 -E 1 -L 5 -T 30`).
  3. Filtering: `samtools` (`-F 4 -f 2`, MAPQ `-q 20`, `fixmate -r`, scaffold removal), `Picard v3.1.0` `MarkDuplicates`, `samtools -F 516`, optional `bedtools v2.31.0` blacklist filter.
  4. Peak calling: `HOMER` `makeTagDirectory` fragment-size estimation → `MACS2` (`-g hs --qvalue 0.05 --call-summits --keep-dup=1`, `--format BAMPE` for paired-end or `BAM` for single-end; optional `--broad` and `--nomodel --shift 0 --extsize <fragsize> --bw 300`). Dockerfiles also include `Bowtie2` and `SEACR`.
  5. BigWig track generation.
- **scATAC-seq Companion Pipeline (`https://github.com/PanKbase/HPAP-scATAC-seq`):**
  - `cellranger-atac-2.0.0 count --reference refdata-cellranger-arc-GRCh38-2020-A-2.0.0`.
  - Notebooks: `01_Seurat_snATAC_windows_Harmony_reducePCs.ipynb` → `02_Removing_multiplets.ipynb` → `03_Seurat_snATAC_peaks_Harmony_reducePCs_all_samples_final.ipynb` → `04_ChromVAR_01_Run_ChromVAR.ipynb` / `motif_analysis/{01_chromVAR_scATAC_Analysis.R, 02_motif_Analysis_celltype.R, 03_motif_Analysis_disease.R}` (JASPAR 2022).
  - Alternative tree-based clustering: `too-many-peaks` (`too-many-cells --lsa --normalization NoneNorm`).
- **Caveats:** `V1.1.1` notes missing bulk ATAC-seq for several low-material donors (`HPAP-035`, `038`, `045`, `049`, `051`, `056`, `057`, `062`). `V2.1.0` revoked failed alpha/beta ATAC samples (`HPAP-003/006/007/013` beta) for failing MuSiC purity QC. `V2.1.1` archived legacy CellRanger-ATAC outputs.

---

### Module 16: DNA Methylome & Modifications (WGBS, EM-Seq, ONT)
- **SOP:** `imp_p3.html` / `Whole Genome Bisulfite Sequencing.pdf` (Kaestner Lab, 2020-07-15; Covaris fragmented gDNA).
- **Data Access:** `external_data/dna_modification.json` (`92` donors; `78` WGBS, `70` EM-Seq, `49` ONT donor×cell_type entries) and dbGaP `phs002465.v2.p1`.
- **Assays & Outputs:**
  - `WGBS` & `EM-Seq`: Illumina short-read bisulfite / enzymatic conversion; outputs `5hmC+5mC` methylation fraction and coverage bigWigs.
  - `ONT`: Oxford Nanopore long-read sequencing; outputs SNP-filtered (`snp_filt`) separated `5hmC`, `5mC`, and `5hmC+5mC` modification percentage bigWigs (`0–100%`, released V4.1.1, 2026-11-17).
- **Caveats:** WGBS and EM-Seq cannot distinguish `5mC` from `5hmC`; only ONT separates them. Check `estimated_purity` tags (`0%-25%`, `25%-50%`, `50%-75%`, `75%-100%`) and note V2.0.1/V2.1.0 beta/alpha WGBS revocations from low-purity sorted fractions.

---

### Module 17: Islet snMultiome (ATAC+RNA) & Stanford Smart-seq2 scRNA-seq
- **Metadata:** `PancDB_snMultiome(ATAC+RNA)_Islets_metadata_2024-12-31.xlsx`; `PancDB_Stanford_scRNASeq_metadata_2025-04-21.xlsx`; `PancDB_Stanford_scRNA-seq_metadata_2022-06-15.xlsx`.
- **SOPs:**
  - `imp_p7.html` (Kaestner Lab, 2024-08-05): ~7,000 IEQ starting material, 0.05% trypsin dissociation, nuclei isolation, 10x Multiome ATAC+GEX.
  - `Stanford_scRNAseq.html` (Kim Lab, 2021-08-11, T2D donors only): SONY FACS single alpha/beta cells into 384-well plates, Smart-seq2 (Picelli et al., *Nature Protocols* 2014, 9:171–181), dual-indexing, Bioanalyzer QC.
- **Caveat:** Do not merge UMI-based 10x droplet counts directly with full-length Smart-seq2 read counts without explicit normalization/integration and platform batch correction.

---

### Module 18: PanKbase Downstream scRNA-seq, Pseudobulk DEG, PCA & Fine-mapping
Companion official repositories that process HPAP (combined with IIDP and Prodo) islet data:
1. **`PanKbase/snRNAseq-NextFlow`:** STARsolo QC, `emptyDrops_wCellBender.R`, barcode rank plots.
2. **`PanKbase/Multiome-Doublet-Detection-NextFlow`:** CellBender h5→MM, `doubletfinder.R`, `demuxlet` processing, Seurat clustering overlays.
3. **`PanKbase/PanKbase-scRNA-seq`:** Modified CellBender, `HTODemux`, DoubletFinder, integration metrics (Zenodo `15596314`, v3.3 islet map).
4. **`PanKbase/EasyDE` (Snakemake):** Pseudobulk cell-type differential expression across donors (`DESeq2` + `RUVSeq` `RUVg` + `apeglm` shrinkage + `fGSEA` excluding `RPL`/`RPS`/`MT-` + `fgsea::fora` signature benchmarking).
   - QC: `min_cells_per_sample = 20`; random seeded donor deduplication in unpaired mode; `min_group >= 3`; zero-inflation `poscounts` check; logical-to-factor coercion for autoantibody columns; second-pass `droplevels()` covariate validation; omnibus F-test to exclude contrast-associated `W` factors (`raw p < 0.05`); fallback to base `DESeq2` on `RUVSeq` rank deficiency.
   - Paired mode (`~ donor_accession + treatment`) skips `RUVSeq` automatically.
5. **`PanKbase/Easy_CM` (Snakemake):** Cell-type marker discovery (`~ subtype + sample`, interest vs all other cells in same donor; filter `>=5` counts in `>=25%` of interest samples; donor dedup `set.seed(123)`).
6. **`PanKbase/PanKbase-RNA-expression-PCA-Explorer`:** Pseudobulk CPM PCA Shiny app (`https://pankbase.org/pca-explorer.html`).
7. **`PanKbase/PanKgraph-finemap-coloc`:** `SuSiE` fine-mapping for GTEx pancreas eQTL/sQTL, InsPIRE islet eQTL/exonQTL, T1D GWAS, and `coloc` colocalization.

---

### Module 19: CyTOF (Islet Suspension Mass Cytometry)
- **SOP:** `assets/workflow/Imaging and Mass Cytometry/imaging and mass cytometry.protocol 1.html` / `CyTOF Staining.pdf` (Kaestner Lab, updated 2021-01-11).
- **Metadata:** `PancDB_CyTOF_metadata_2022-11-27.xlsx`; per-donor PDFs `HPAP-XXX.Cytof.pdf` (pie chart + t-SNE shown on Donor Information tab).
- **Assay:** ~5,000 IEQ handpicked islets dissociated with 0.05% trypsin (37 °C, 9 min), stopped with 100% FBS, filtered through strainer cap, metal-conjugated antibody staining → Fluidigm Helios mass cytometer (exact antibody panel in metadata/SOP PDF).
- **Caveat:** Specific CyTOF gating/FCS preprocessing software version used to generate the donor-card percentages is not published in `faryabiLab/hpap-public`.

---

### Module 20: Imaging Mass Cytometry (IMC) & AnnoSpat
- **SOP:** `imaging and mass cytometry.protocol 2.html` / `IMC Staining.pdf` (Kaestner Lab, adapted from Fluidigm `PN101-5685-A1`, 2021-01-11).
- **Metadata:** `PancDB_Imaging-mass-cytometry_metadata_2023-12-22.xlsx`. Preview TIFFs (`Endocrine`, `Immune`, `ECM` composites across Head/Body/Tail ROIs) in `faryabiLab/hpap-public/assets/IMC/`. Helper `faryabiLab/hpapdata-utils/rename_imc.py`.
- **Assay:** FFPE pancreas sections, xylene deparaffinization, Tris-EDTA antigen retrieval (10 mM Tris, 1 mM EDTA, pH 9.2, 95 °C), 10% BSA block, metal-conjugated antibody cocktail, Iridium DNA intercalator (`Fluidigm 201192B`), 3 regions × typically 3 ROIs per donor (Head/Body/Tail).
- **Official Spatial Analysis Tool (`https://github.com/faryabiLab/AnnoSpat`, v1.0.0):**
  - CLI: `AnnoSpat generateLabels -i <matrix.csv> -m <signatures.csv> -o <out> -f <first_protein> -l <last_protein> -r <roi_col> -d <disease_col> -c ELM -t '[99.9,99.999,70]' -a '[...]'`.
  - Algorithm: `log(1 + x)` transform → L2 row normalization → adaptive percentile thresholding per marker → initial signature labeling → semi-supervised k-means (`ssKMeans`, `k = n_cell_types + 1` including Unknown, `max_iter=10000`, `tol=1e-10`) on 50% stratified ROI train split → trains classifier (default `ELM`, Extreme Learning Machine) to annotate remaining 50% test ROIs → point-process spatial cell-cell relationship quantification.
  - Includes T1D IMC signature matrix (`signatures_T1D_withImmuneCelltypes_withNegMarkers_d.csv`).
- **DOI / Paper:** Mongia et al., *Nature Communications* 2024 (`10.1038/s41467-024-47334-0`).
- **Caveat:** Only a curated subset of IMC images displays in PANC-DB's viewer; full images are on Pancreatlas or raw download. `AnnoSpat` hard-codes `sampling_ratio=0.5`, `logtr=1`, `un=1` in `run.py`/`classify_IMCcells.py` and expects protein columns in contiguous slice `p1:p2`.

---

### Module 21: CODEX / PhenoCycler Multiplexed Imaging
- **Metadata:** `PancDB_CODEX_metadata_2025-06-11.xlsx` (new batches in V3.1.1, V3.1.3, V4.0.0).
- **Site:** Vanderbilt University (Powers & Brissova Research Group, Islet and Pancreas Analysis Core).
- **Protocols.io DOIs (search-indexed):** Overview `10.17504/protocols.io.36wgq7dryvk5`; sectioning `10.17504/protocols.io.eq2lyn8epvx9`; staining & reporter plate `10.17504/protocols.io.n92ldzro9v5b`.
- **Viewer / Access:** Cross-linked with Pancreatlas; raw files require PANC-DB login.
- **Caveat:** Automated segmentation/phenotyping code for Vanderbilt CODEX is not hosted in `faryabiLab/hpap-public`; check exact `Panel DOI` and software metadata in `local_sop_and_schema_inventory.md`.

---

### Module 22: FFPE, OCT Cryosection & Islet-Embedding Histology
- **SOPs (`assets/workflow/Histology/`):**
  - `Upenn_Histology-FFPE_1.html` / `Pancreas_tissue_fixation_and_block_prep.pdf` (Penn Medicine BioBank, 2021-07-01).
  - `Vanderbilt_Histology1.html` / `Human Pancreas Processing for Fixed Cryosections (OCT).pdf` (2020-08).
  - `Vanderbilt_Histology2.html` / `Islet Embedding for Histology.pdf` (2020-08).
- **Viewer / Previews:** OpenSeadragon DZI pyramid viewer (`assets/openseadragon/`, `assets/histology/`, 813 files); helper `hpapdata-utils/rename_histology.py`. Raw `.svs` whole-slide files require login. For AI-assisted analysis, see Module 9 (`TissueLab`).

---

### Module 23: Flow Cytometry (4 Panels) & Antigen-Specific Tetramer FACS
- **SOPs (`assets/workflow/Immunobiology/`, Michael Betts Lab):**
  - `Immunobiology.protocol 1.html` / `ECS for Surface Antigens.pdf` (2018-09-18).
  - `Immunobiology.protocol 3.html` / `ICS for Nuclear Antigens.pdf` (2018-09-21).
  - `Immunobiology.protocol 4.html` / `.pdf` (2019-05-19) — **4 standardized panels**:
    1. **Lineage (23 markers):** CD45, CD123, CD34, CD45RA, CD14, CCR7, CD15, CD3, CD16, CD4, CD56, CD8, CD19, CD25, CD27, CD127, CD21, PD-1, CD38, CXCR5, HLA-DR, CD69, CD11c.
    2. **B-cell (12 markers):** CD19, CD27, CD21, IgM, IgD, CD38, CD95, CD69, Ki67, Tbet, Bcl6, CD5.
    3. **CD8⁺ T-cell (15 markers):** Tetramer-PE, Tetramer-BV421, CD3, CD4, CD8, CCR7, CD45RA, CD27, Ki67, Tbet, Eomes, Granzyme B, Perforin, CD69, CD103.
    4. **CD4⁺ T-cell (14 markers):** CD3, CD4, CD8, CCR7, CD45RA, CD69, CCR4, CCR6, CXCR5, PD-1, ICOS, CD25, CD127, Foxp3.
  - `Immunobiology.protocol 5.html` / `HPAP Tissue processing.pdf` (2020-09-15; blood, spleen, PLN processing/freezing/thawing).
- **Protocols.io DOI:** `10.17504/protocols.io.8epv5zoydv1b` (HPAP lymphoid tissue/blood processing v2).
- **Metadata:** 4 Excel files dated `2024-05-30` (`Immune-lineage`, `B cells`, `T-cells`, `Tetramer-Ag-specific`).
- **Caveat:** FCS compensation/gating templates (`.wsp`) and FlowJo/cytometer QC metrics should be verified from `local_sop_and_schema_inventory.md`. **Treg study folders were permanently removed in V1.0.2 (2020-09-21).**

---

### Module 24: Adaptive Immune Repertoire — BCR-seq (IGH) & TCR-seq (TRB)
- **SOPs (`assets/workflow/Immunobiology/`, Luning Prak Lab):**
  - `Immunobiology.protocol 6.html` / `BCR.pdf` (revised 2022-06-13): bulk gDNA (`QIAGEN Gentra Puregene 158388`), FR1+JH EuroClonality-adapted primers (~100 ng DNA/replicate), Illumina MiSeq v3 2×300 bp (600-cycle). References PMIDs `28829438`, `30298069`, `33545036`.
  - `Immunobiology.protocol 7.html` / `TCR-seq.pdf` + `TCR-suppl1METHODS.pdf` + `TCR-suppl2.pdf` + `TCR-paper.pdf` (revised 2022-06-30): bulk TRB V-region from gDNA, GLIPH specificity clustering analysis. References PMIDs `30111633`, `30298069`, `32267929`.
- **Metadata:** `PancDB_BCRseq_metadata_2024-10-11.xlsx`; `PancDB_TCR-seq_metadata_2025-09-19.xlsx`.
- **Caveat:** Check exact ImmuneDB / MiXCR / GLIPH versions inside `TCR-suppl1METHODS.pdf` or `local_sop_and_schema_inventory.md` before building the skill.

---

### Module 25: Immune Multimodal Single-Cell (CITE-seq, TEA-seq) & WGS/WES/HLA
- **CITE-seq (`CITEseq-protocol.html` / `.pdf`, Betts Lab, May 2023):** Dual-index 3' HT scRNA-seq (10x Chromium X) + BioLegend TotalSeq-A ADTs + HTO cell hashing (anti-β2M & CD298 antibodies) for superloading and multiplet filtering. Cites Stoeckius et al., *Nat Methods* 2017 & *Genome Biol* 2018. Metadata: `PancDB_CITE-seq_metadata_2023-12-22.xlsx`.
- **TEA-seq (ATAC + RNA + ADT):** Released in V2.1.2 / V3.1.3 (`Spleen` and `PLN` immune cells). Metadata: `PancDB_TEA-seq_metadata_2025-01-24.xlsx`.
- **Immune scMultiome:** See Modules 6 & 7 (`PancDB_ScMultiome(ATAC+RNA)_Immune_metadata_2026-11-17.xlsx`).
- **WGS / WES / HLA:** WGS availability added to PANC-DB in V4.0.0 (`2025-08-18`); raw files reside under controlled access on dbGaP (`phs002465.v2.p1`, `https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs002465.v2.p1`). High-resolution HLA typing is visible on individual donor clinical pages and used in T1D-GRS (Module 2).

---

## 4. Key Portal Release Milestones & Cross-Cutting Caveats (`history/index.html`)

| Version | Date | Major Method / QC / Data Impact |
|---|---|---|
| `V1.0.1` | 2020-08-14 | Outdated bulk RNA-seq read count files removed. |
| `V1.0.2` | 2020-09-21/26 | **Treg study folders removed permanently**; low-quality `HPAP-028` 10x scRNA-seq revoked; `HPAP-020/029/034` FASTQs updated. |
| `V1.0.3` | 2020-11-19 | Initial Flow Cytometry & Tetramer metadata. |
| `V1.1.0` | 2021-01-29 | Added scATAC-seq, WGBS, Sort-data, CyTOF metadata; replaced old WGBS files. |
| `V1.1.1` | 2021-04-15 | Added Perifusion, OCR, IMC metadata; noted missing bulk ATAC-seq due to low material. |
| `V2.0.0` | 2021-07-09 | Added SOP links to `README.xlsx`; added Patch-seq, Ca²⁺ imaging, WGBS. |
| `V2.0.1` | 2021-09-15 | **Mandatory RRID donor citations**; revoked low-quality sorted **beta** bulk RNA-seq (14 donors) and WGBS (13 donors); added Stanford T2D scRNA/ATAC/RNA/Patch-seq. |
| `V2.1.0` | 2022-01-10 | **MuSiC deconvolution QC revocations** (beta < 70%, alpha < 85%) removing bulk RNA-seq, bulk ATAC-seq, and WGBS files (archived at `pub-data.faryabilab.com/hpap-history/`). |
| `V2.1.1` | 2022-06-15 | Policy shift: **PANC-DB hosts raw FASTQs only for genomic assays**; legacy CellRanger scRNA-seq and scATAC-seq outputs archived. Replaced incorrect `HPAP-093` scRNA-seq FASTQs. |
| `V2.1.2` | 2023-05-24 | Added CITE-seq, scMultiome, TEA-seq, TCR-seq, bulk RNA-seq, updated physiology metadata. |
| `V3.1.1` | 2024-01-04 | Added Vanderbilt Perifusion, CODEX, Alberta Patch-seq + Stanford sequencing, CyTOF, CITE-seq. |
| `V3.1.2` | 2024-05-30 | Added Flow/Tetramer (`HPAP-149–156`), new methylSeq (`alpha`/`beta`/`exocrine`). |
| `V3.1.3` | 2025-04-15 | Added BCR-seq, TCR-seq update, Immune scMultiome (Spleen/PLN), TEA-seq, Islet snMultiome, CODEX. |
| `V4.0.0` | 2025-08-18 | **5 donor clinical diagnoses reclassified** (`HPAP-010, 069, 141, 157, 181`); WGS status linked to dbGaP; CODEX update. |
| `V4.0.1` | 2025-12-10 | Donors up to `HPAP-196` live; 136 new bulk RNA-seq FASTQs (52 donors); TCR-seq update. |
| `V4.1.1` | 2026-11-17 | Donors up to **`HPAP-219` live** (`221` accepted); +33 bulk RNA-seq FASTQs; +30 Immune scMultiome FASTQs; **+49 ONT 5hmC / 5mC / 5hmC+5mC bigWig tracks**. |

---

## 5. Additional Key Published HPAP References
- **Kaestner et al. (2019)**, *Diabetes* — HPAP program design. DOI: `10.2337/db19-0058`.
- **Fasolino et al. (2022)**, *Nature Metabolism* 4(2):284–299 — Single-cell multi-omics of human islets in T1D.
- **Shapira et al. (2022)**, *Cell Metabolism* 34(12):1906–1913 — HPAP-T2D multidimensional phenotyping.
- **Patil et al. (2023)**, *Nature Metabolism* — HPAP islet scRNA-seq reference. DOI: `10.1038/s42255-023-00806-x`.
- **Kaestner et al. (2024)**, *Diabetes* — Enteroviral B RNA-seq evaluation in T1D/AAb+ islets. DOI: `10.2337/db24-0076`.
- **Schwartz et al. (2020)**, *Nature Methods* — TooManyCells. DOI: `10.1038/s41592-020-0748-5`.
- **Schwartz et al. (2021)**, *Cell Reports* — TooManyPeaks. DOI: `10.1016/j.celrep.2021.109575`.
- **Mongia et al. (2024)**, *Nature Communications* — AnnoSpat. DOI: `10.1038/s41467-024-47334-0`.
- **TissueLab (2025)**, *arXiv* — Agentic AI medical image analysis. `arXiv:2509.20279`.
- **Sharp et al. (2019)**, *Diabetes Care* — T1D-GRS2 (67 SNPs). DOI: `10.2337/dc18-1785`.
- **Mahajan et al. (2022)**, *Nature Genetics* — T2D multi-ancestry GWAS (338 signals). DOI: `10.1038/s41588-022-01058-3`.
- **DiCorpo et al. (2022)**, *Diabetes Care* — T2D partitioned polygenic scores. DOI: `10.2337/dc21-1395`.
- **Elgamal et al. (2023)**, *bioRxiv* — Gaulton Lab HPAP islet scRNA-seq map. DOI: `10.1101/2023.02.03.526994`.
