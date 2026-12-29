---
name: pancreas-spatial-and-histology
description: Analyze, audit, and organize HPAP/PANC-DB spatial proteomics, suspension mass cytometry, and histology datasets, including TissueLab agentic H&E whole-slide analysis (arXiv:2509.20279, headless Python service and tissuelab_sdk wrappers), islet CyTOF (Fluidigm Helios, donor-card composition percentages, zero-encoded-missing checks), FFPE Imaging Mass Cytometry (IMC) with AnnoSpat v1.0.0 cell annotation and point-process spatial statistics, Vanderbilt CODEX/PhenoCycler-Fusion imaging (canonical DOIs, autofill anomaly audit, Pancreatlas cross-link), FFPE/OCT/islet-embedding histology with OpenSeadragon DZI previews, rename_histology.py/rename_imc.py upload helpers, and Head/Body/Tail donor-level spatial statistics. Use whenever the user asks about HPAP H&E slides, SVS/NDPI/TIFF/QPTIFF/OME-TIFF images, TissueLab, CyTOF, IMC, AnnoSpat, CODEX, PhenoCycler, Pancreatlas, islet-cell spatial neighborhoods, or regional pancreas sampling.
---

# Pancreas Spatial Omics, Imaging, and Histology

Use this skill for HPAP/PANC-DB imaging and mass cytometry assays (Modules 9, 19, 20, 21, and 22). Consult [references/panels_and_spatial_annotation.md](references/panels_and_spatial_annotation.md) for exact `AnnoSpat` CLI options, `TissueLab-SDK` entrypoints, metadata schemas, DOIs, and helper-script details. Consult [references/community_literature_and_datasets.md](references/community_literature_and_datasets.md) for API-verified 2013–2026 community benchmarks, spatial transcriptomics atlases, public repositories, and evidence caveats.

## Global Constraints Before Any Analysis

1. **Citation and access boundaries.** Cite donor RRIDs in all publications (mandatory since V2.0.1). Raw `.svs`, `.fcs`, `.ome.tiff`, `.qptiff`, and IMC `.tiff` files require PANC-DB login. Only preview files (`assets/histology/`, `assets/IMC/`) are public in `faryabiLab/hpap-public`.
2. **Verify donor diagnosis release.** Five diagnoses changed in V4.0.0 (2025-08-18): `HPAP-010` (`T2DM LADA?` → `T1DM`), `HPAP-069` (`No Diabetes` → `T2DM`), `HPAP-141` (`No Diabetes` → `T1DM`), `HPAP-157` (`No Diabetes` → `T2DM`), and `HPAP-181` (`T2DM` → `No Diabetes`). Always join imaging metadata against the latest donor table before grouping by `No Diabetes`, `AAb+`, `T1DM`, or `T2DM`.
3. **Normalize donor IDs.** Match `HPAP-XXX` (zero-padded, with hyphen) before joining across spreadsheets, `Donor_Summary_222.xlsx`, and image filenames.
4. **Prevent spatial pseudoreplication.** Multiple ROIs, tissue sections, or pancreatic regions (`HOP`, `BOP`, `TOP`) from one donor share genetic and clinical background. Aggregate ROI metrics to the donor level (or fit mixed-effects models with a donor random effect) before computing group p-values. Do not treat individual cells or ROIs from the same donor as independent replicates.
5. **Account for regional and preservation batches.** Separate Head (`HOP`), Body (`BOP`), and Tail (`TOP`) in stratified summaries because islet density and endocrine composition vary across regions. Never pool `OCT` (`8 μm`) and `FFPE` (`5 μm`) measurements without adjusting for preservation method.
6. **Do not assume unavailable code exists.** Public `faryabiLab/hpap-public` does not include pancreas-specific TissueLab model weights, CyTOF FCS gating code/software versions, or Vanderbilt CODEX segmentation/phenotyping code. Report those omissions plainly.

---

## 1. AI-Assisted H&E Histology — `TissueLab` (`arXiv:2509.20279`)

TissueLab is a co-evolving agentic system that runs segmentation, cell/object classification, and quantitative measurement on whole-slide images (WSIs). Corrections feed back at model, strategy, and slide levels without retraining underlying foundation models.

### Workflow
1. **Choose execution mode for headless Linux.**
   - Do **not** assume the Electron desktop GUI (`app/electron`) can run on a headless Linux server.
   - Start only the local Python service (`Python >=3.11`, `libvips` full build for `.svs`, `.ndpi`, `.mrxs`, and JPEG-2000 TIFF):
     ```bash
     cd TissueLab/app/service
     python main.py --port 5001 --host 127.0.0.1 --service-root /path/to/storage
     ```
   - The Electron/Next.js renderer (`Node >=24`) runs only when a browser or display is available. Cloud sign-in, profile, and Community features use the hosted TissueLab cloud; local slide analysis stays on disk.
   - Set `OPENAI_API_KEY` (and optional `OPENAI_BASE_URL` for OpenAI-compatible servers such as vLLM or Ollama) in `app/service/.env.local` to enable the LLM agent. Non-agent components run without it.
   - The **Research** panel requires Docker Engine and a cohort CSV with `program.md`.
   - Security warning: `main.py` has **no authentication** and binds `127.0.0.1` by default. Bind `--host 0.0.0.0` only on a trusted network.
2. **Load slides programmatically with `tissuelab_sdk`.**
   - Import wrappers from `tissuelab_sdk.wrapper` (`common.py`, `isyntax.py`, `windows.py`): `TiffSlideWrapper`, `DicomImageWrapper`, `NiftiImageWrapper`, `SimpleImageWrapper`, `ISyntaxImageWrapper`, and `CziImageWrapper`.
   - Use `wrapper.dimensions`, `wrapper.level_count`, `wrapper.properties`, `wrapper.read_region(location=(x, y), level=0, size=(w, h))`, and `wrapper.get_thumbnail((w, h))`.
   - Note OS constraint: `CziImageWrapper` is Windows-only.
3. **Run agentic analysis and co-evolution CLI.**
   - Interactive workflow: supply a WSI, optional regional bounding box, and a plain-language question. The agent builds a task-node pipeline (segmentation → classification → measurement) and outputs intermediate slide overlays for expert review.
   - Strategy-level skill distillation (headless CLI): `python -m app.services.agent.reflector_agent {evaluate,filter-all,learn}` using `--training-dir`, `--analysis`, and `--rounds`.
   - Slide-level workflow refinement (headless CLI): `python -m app.services.agent.discovery_agent --training-dir <dir> --name <run> --auto 20`.
4. **Audit HPAP deployment limits.**
   - Treat PANC-DB hosted TissueLab H&E outputs as unvalidated externally unless verified on local slides: pancreas-specific weights and H&E validation metrics are not published in `faryabiLab/hpap-public`.

---

## 2. Suspension Mass Cytometry — `CyTOF`

SOP: `imaging and mass cytometry.protocol 1.html` / `CyTOF Staining.pdf` (Kaestner Lab, updated 2021-01-11). Metadata: `PancDB_CyTOF_metadata_2022-11-27.xlsx` (150 unique donors).

### Workflow
1. **Verify wet-lab and file provenance.**
   - Protocol: ~5,000 IEQ handpicked islets → 0.05% trypsin dissociation (37 °C, 9 min) → stop with 100% FBS → strainer-cap filtration → metal-conjugated antibody staining → Fluidigm Helios (`CyTOF Mass Meter`), gated in `Cytobank`.
   - Outputs per donor: raw `.fcs` (69 donors populated), heatmap/t-SNE `.pdf` (`HPAP-XXX.Cytof.pdf`, 70 donors populated), pie chart `.jpg` (70 donors populated).
   - Check `Submitter comment` (`High purity (70%-95%)`). Verify exact antibody panel in the metadata/SOP PDF before comparing markers across cohorts.
2. **Audit donor-card composition percentages for zero-encoded missingness.**
   - `Donor_Summary_222.xlsx` sheet `donor` columns `[77]..[86]` store donor-card counts: `alpha_cell_count`, `beta_cell_count`, `delta_cell_count`, `epsilon_cell_count`, `pp_cell_count`, `b_cell_count`, `macrophage_count`, `NK_cell_count`, `t_cell_count`, and `total_immune_cells`.
   - **Mandatory check:** Do **not** treat `0` values as biological absence without cross-checking `PancDB_CyTOF_metadata_2022-11-27.xlsx`:
     - Flag donors with `File count == 0` (`33/150` rows have no CyTOF files).
     - Flag donors prior to `HPAP-035`: the metadata notes `"Endocrine cell count started from HPAP-035 onwards"`.
     - Flag the `5` donors annotated `"Staining not ideal after gating hence no tSNE"`.
     - Convert counts to proportions per donor only after filtering out missing/failed runs.
3. **Document software gap.**
   - The exact FCS preprocessing and gating pipeline versions used to produce the donor-card percentages are not published in `faryabiLab/hpap-public`. Report donor-card proportions as curated summaries unless recomputed from raw `.fcs` files.

---

## 3. Imaging Mass Cytometry (`IMC`) and `AnnoSpat` v1.0.0

SOP: `imaging and mass cytometry.protocol 2.html` / `IMC Staining.pdf` (Kaestner Lab, adapted from Fluidigm `PN101-5685-A1`, 2021-01-11). Metadata: `PancDB_Imaging-mass-cytometry_metadata_2023-12-22.xlsx` (use `Sheet1 (2)`: 54 unique donors; legacy `Sheet1` has 69 donors with incomplete `DK` draft rows).

### Wet-Lab & File Prep Workflow
1. **Verify staining metadata.**
   - FFPE pancreas sections → xylene deparaffinization → Tris-EDTA antigen retrieval (`10 mM Tris, 1 mM EDTA, pH 9.2, 95 °C, 30 min`; metadata contains literal typo `"10mM ETDA"`) → `10% BSA` block → metal-conjugated antibody cocktail → Iridium DNA intercalator (`Fluidigm 201192B`) → `Fluidigm Hyperion`.
   - Expect `3` pancreatic regions (`HOP`, `BOP`, `TOP`) × typically `3` ROIs per donor under `FFPE-Stain Panel 1`. Each ROI holds `37–46` per-metal `.tiff` files (e.g., `Dy161_CD20.tiff`; exported via `ImageJ` / `ome.tiff`).
   - Public preview TIFFs (`Endocrine`, `Immune`, `ECM` composites) live in `faryabiLab/hpap-public/assets/IMC/`.
2. **Organize IMC files for cloud-style paths if needed.**
   - Run `rename_imc.py <source_data_dir> <empty_target_data_dir>` from `faryabiLab/hpapdata-utils`.
   - Script expects `HPAP-*.tiff` names with at least `6` `_`-delimited tokens and maps `Indeterminate-of-pancreas` → `Pancreas-unsure-of-orientation`. Destination directory must not exist or must be empty.

### `AnnoSpat` v1.0.0 Annotation & Spatial Analysis Workflow
1. **Install and prepare input matrices.**
   - `pip install AnnoSpat==1.0.0` (Python 3.6+; dependencies: `typer`, `numpy`, `scikit-learn`, `pandas`).
   - Format input CSV/TSV: rows = segmented single cells; columns = metadata (`ROI` column, optional `disease` column, optional `x/y` coordinates) plus **all protein channels placed contiguously** between `<first_protein>` and `<last_protein>` (`raw_data_file.loc[:, p1:p2]`).
   - Format signature CSV: index = proteins; columns = cell types (for T1D IMC, use `signatures_T1D_withImmuneCelltypes_withNegMarkers_d.csv`).
   - Confirm `len(adaptive_th_vec)` equals the number of cell types (columns) in the signature matrix.
2. **Execute CLI (`generateLabels`).**
   ```bash
   mkdir -p outputdir
   AnnoSpat generateLabels \
     -i <matrix.csv> \
     -m <signatures_T1D_withImmuneCelltypes_withNegMarkers_d.csv> \
     -o outputdir \
     -f '<first_protein>' \
     -l '<last_protein>' \
     -r '<roi_col>' \
     -d '<disease_col>' \
     -c ELM \
     -t '[99.9,99.999,70]' \
     -a '[99.5,99.5,99.5,99.5,99.9,99,99.5,99,99,99.5,99.9,99.9,99.9,99.9,99.5,99.5]'
   ```
   - Omit unused channels with `-n <colsToNeglect>`. Change delimiter with `-b`. Alternative `-c` values in source: `MLP`, `RF`, `SVM_SGD_elasticPenalty`, `ssc_usingSavedCentroids` (default: `ELM`).
3. **Trace the exact internal algorithm (`classify_IMCcells.py`, `cluster_cells.py`).**
   1. Slice contiguous protein columns `p1:p2`.
   2. Split **unique ROIs** `50% / 50%` into train and test (`train_test_split`, `random_state=0`; stratified by `-d` when `>=2` disease conditions exist).
   3. Transform train cells: `np.log(1 + raw)` → row-wise L2 normalization (`preprocessing.normalize(..., norm='l2')`).
   4. Order cell types by decreasing abundance (`get_cell_type_abundance`), then run adaptive percentile thresholding (`th`, `adaptive_th_vec`) to assign initial supervised seed cells and centroids (`initial_labelling`).
   5. Run semi-supervised k-means (`ssKMeans`, `k = n_cell_types + 1` adding `Unknown`, `max_iter=10000`, `tol=1e-10`) on the 50% train ROIs, keeping seed labels fixed.
   6. Train classifier (default `ELM`, Extreme Learning Machine) on **raw** train protein values (`raw_data_tr`) and predict labels on test ROIs (`raw_data_te`).
   7. Inspect outputs: `centroids_<suffix>.csv` and `trte_labels_numericLabels_<classifier><suffix>.csv`.
4. **Run point-process spatial cell-cell statistics.**
   - Pass the annotated cell labels and coordinates into `TooManyCells` spatial point-process workflow (`https://gregoryschwartz.github.io/too-many-cells/#spatial`) to quantify inter-cellular enrichment/avoidance.
   - Aggregate cell-type neighborhood metrics to the **donor** level before comparing disease groups.
5. **Check hard-coded `AnnoSpat` caveats.**
   - `sampling_ratio = 0.5` is hard-coded in `run.py`; `logtr = 1` and `un = 1` are hard-coded in `classify_IMCcells.py`. None of these are CLI flags.
   - `ELM` trains on untransformed `raw_data_tr` while `ssKMeans` clusters `L2(log(1 + x))` values; verify scaling sensitivity when transferring panels.
   - The `run.py` default for `-t` is `'[99.9,99.999,70]'` (3 values), even though `README.md` help text prints `[99.999, 70]`.
   - `README.md` shows `99.9` as the last entry of `-a` in its commented example, whereas `run.py` defaults to `99.5`. Always pass `-t` and `-a` explicitly.
   - Cite Mongia et al., *Nature Communications* 2024 (`10.1038/s41467-024-47334-0`).

---

## 4. Multiplexed Imaging — `CODEX` / `PhenoCycler-Fusion` (Vanderbilt)

Metadata: `PancDB_CODEX_metadata_2025-06-11.xlsx` (`343` rows, `191` unique donors, `153` donors with `Data status new == Available`). Site: Powers & Brissova Research Group, Vanderbilt University Medical Center.

### Workflow
1. **Separate preservation types and file formats.**
   - Equipment: `PhenoCycler-Fusion (Akoya Biosciences)`.
   - Preservation & thickness: `4% PFA, OCT embedded` at `8 μm` (`182` rows) vs `FFPE` at `5 μm` (`112` rows). Analyze these cohorts separately.
   - File formats: `ome.tiff` (`254` rows) and `qptiff` (`40` rows).
   - Regions: `Tail-of-pancreas` (`128`), `Body-of-pancreas` (`89`), `Head-of-pancreas` (`75`), unspecified `pancreas` (`51`).
2. **Use canonical DOIs only — fix the autofill anomaly.**
   - Canonical Protocol DOI: `https://dx.doi.org/10.17504/protocols.io.36wgq7dryvk5/v1` (`269` rows).
   - Canonical Panel DOI: concept `https://zenodo.org/doi/10.5281/zenodo.10080470` (`269` rows; Zenodo v1 record `10.5281/zenodo.10080471` hosts `HPAP_CODEX-markers.{xlsx,csv}`).
   - **Autofill anomaly (must ignore/audit):** `25` FFPE rows increment monotonically down the spreadsheet from `/v2` to `/v32` (skipping `v4, v10, v13, v22, v25, v26`) and `zenodo.10080471` to `zenodo.10080501` (e.g., `HPAP-004` `v2`/`10080471` through `HPAP-186` Tail `v32`/`10080501`). Do **not** cite `/v2..v32` or `10080472..10080501` as separate protocols or panels unless externally verified.
   - Additional search-indexed protocols.io records: sectioning (`10.17504/protocols.io.eq2lyn8epvx9/v1`), staining & reporter plate (`10.17504/protocols.io.n92ldzro9v5b/v1`).
3. **Locate images and record tooling gaps.**
   - Cross-link full interactive CODEX and curated IMC images on **Pancreatlas**; PANC-DB viewer displays only subsets and raw downloads require login.
   - Automated Vanderbilt CODEX segmentation/phenotyping code is not published in `faryabiLab/hpap-public`.

---

## 5. Histology (`FFPE`, `OCT`, Islet Embedding) and Preview Utilities

SOPs (`faryabiLab/hpap-public/assets/workflow/Histology/`):
- UPenn FFPE (`Upenn_Histology-FFPE_1.html` / `Pancreas_tissue_fixation_and_block_prep.pdf`, Penn Medicine BioBank, 2021-07-01).
- Vanderbilt fixed OCT cryosections (`Vanderbilt_Histology1.html` / `Human Pancreas Processing for Fixed Cryosections (OCT).pdf`, 2020-08).
- Vanderbilt islet embedding (`Vanderbilt_Histology2.html` / `Islet Embedding for Histology.pdf`, 2020-08).

### Workflow
1. **Inspect public pyramid previews before downloading raw WSIs.**
   - OpenSeadragon DZI pyramid previews (`assets/openseadragon/`, `assets/histology/`, `813` files) are public in `faryabiLab/hpap-public`.
   - Raw whole-slide `.svs` files require PANC-DB login.
2. **Standardize `.ndpi` histology upload trees with `rename_histology.py`.**
   - Source: `faryabiLab/hpapdata-utils/rename_histology.py` (requires `openpyxl`).
   - Input: one source directory containing `.ndpi` files (`HPAP xxx_...`) and exactly one `.xlsx` manifest with `HPAP` and `Prep` columns.
   - Mapping rules: `OCT` → `OCT-flash-frozen`; strings containing `VAN` → `OCT-lightly-fixed`; parses anatomy tags for pancreas (`head`/`body`/`tail`/`unsure`), duodenum (`prox`/`mid`/`distal`/`unsure`), and lymph node (`sma`/`head`/`body`/`tail`/`mesentery`).
   - Fails fast on mixed donor IDs, duplicate filename keys, or non-empty destination directory. (Source bug note: line 217 repeats `if hpap_col is None:` instead of checking `prep_col is None`; inspect Excel manifests manually before running.)
3. **Link histology back to molecular assays.**
   - Pair histology sections by `DonorID` and pancreatic region (`HOP`/`BOP`/`TOP`) when comparing against IMC, CODEX, or H&E TissueLab metrics. Keep islet-embedding slides separate from intact-tissue pancreas blocks.

---

## 6. `HPAP-Native` vs `Community-Enhanced` Standards & External Benchmarks

Separate official PANC-DB workflows from newer community benchmarks and independent validation cohorts. Full citations, accessions, and caveats live in [references/community_literature_and_datasets.md](references/community_literature_and_datasets.md).

| Domain | `HPAP-Native` Official Workflow / Cohort | `Community-Enhanced` Standard / External Benchmark | Key Integration Rule |
| :--- | :--- | :--- | :--- |
| **IMC T1D Atlas** | `Wang 2019` (`18` HPAP donors, 33-plex); `FFPE-Stain Panel 1` | `Damond 2019` (`12` nPOD, 35-plex); **`Steenbuck 2026`** (*Nat Metab*, `88` nPOD donors, `16M` cells, 79-plex, Zenodo `21621291`) | Use nPOD IMC cohorts for independent validation; do not double-count `Wang 2019` with PANC-DB. |
| **IMC / CODEX Annotation** | **`AnnoSpat` v1.0.0** (`Mongia 2024`, `ELM` + point-process) | `CellCharter` (`Varrone 2024`), `BANKSY` (`Singhal 2024`), `Giotto Suite` (`Chen 2025`), `Squidpy` (`Palla 2022`), `MISTy` (`Tanevski 2022`) | Tune neighborhood radii/k to pancreas islet diameters (`~50–250 µm`); verify panel-specific marker signatures. |
| **Spatial Transcriptomics (T1D)** | None native on `/analysis` | **`Medina-Serpas 2026`** (*Cell Rep*, `GSE296626`: 36 Visium, **20 HPAP donors**, paired pancreas+pLN); **`Melton 2025`** (*Sci Adv*, `GSE273594/273597/273598` **nPOD** + CosMx Zenodo `14870961`, note 0 attached Zenodo files & `t1dspatialomics.com` timeout) | `GSE296626` overlaps HPAP (`HPAP-016/071/087/107` pancreas only); `GSE273597` is nPOD (independent). Serial CosMx sections are technical replicates. |
| **Visium Bleed & Segmentation QC** | Not bundled in PANC-DB | **`Howell 2025`** (*Sci Data*, `GSE264331`: *INS*/*GCG* bleed correction); **`SpotClean`** (`Ni 2022`); **`SegmentationBench`** (`Martínez-de-Morentin 2026` *Nat Methods*, 11 methods) | Adjust Visium counts for endocrine-to-exocrine transcript bleed before niche DE; audit dense islet boundaries after cell segmentation. |
| **Histology & Insulitis Scoring** | **`TissueLab`** (`arXiv:2509.20279`, preprint) + OpenSeadragon DZI | **`Campbell-Thompson 2013/2016`** consensus IHC (`>=15` CD45+ cells/islet in `>=3` islets); `Pancreatlas` (`Saunders 2020`); `Exeter` (`Morgan 2022`) | Require expert pathology review of `TissueLab` H&E calls; fixed CD45+ cutoffs miss sparse/diffuse infiltration. |
| **Spatial & Multi-Sample Inference** | `TooManyCells` `#spatial` | **`spatialFDA`** (`Emons 2026` *NAR*), **`STcompare`** (`Clifton 2026`), **`SOAAR`** (`Khatri 2026` preprint, autocorrelation-aware LR), **`Squair 2021` / `Zimmerman 2021`** | Within-slide permutations miss inter-donor variance. Aggregate ROI/spot statistics to the donor level (or fit donor random-effect models). |
| **Cohort Age & EVB Caveats** | Adult HPAP donors; **`Manduchi 2024`** (`PMID:39083653`, 0 persistent EVB RNA) | Pediatric `Saunders 2026` (`n=123`, birth–10 yr); mixed fetal+adult `Mereu 2026` (`n=57`); nPOD-Virus **`Rodriguez-Calvo 2025`** / **`Richardson 2025`** (VP1+/HLA-I IHC) | Segregate pediatric/fetal baselines from adult controls. Report the EVB RNA-vs-IHC discrepancy explicitly rather than assuming consensus. |
