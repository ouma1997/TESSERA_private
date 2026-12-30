# Pancreas Spatial Omics, Imaging, and Histology Reference

Verified from `pancdb_analysis_inventory.md` (Modules 9, 19, 20, 21, 22), `local_sop_and_schema_inventory.md`, and public companion repositories (`faryabiLab/AnnoSpat`, `faryabiLab/hpapdata-utils`, `zhihuanglab/TissueLab`, `zhihuanglab/TissueLab-SDK`).

---

## 1. `AnnoSpat` v1.0.0 — Exact CLI, Defaults, and Internals

- **Repository:** `https://github.com/faryabiLab/AnnoSpat`
- **PyPI:** `https://pypi.org/project/AnnoSpat/1.0.0/` (`pip install AnnoSpat==1.0.0`, Python `3.6+`, deps: `typer`, `numpy`, `scikit-learn`, `pandas`)
- **Paper:** Mongia et al., *Nature Communications* 2024 (`10.1038/s41467-024-47334-0`)
- **Signature matrix example (T1D IMC):** `signatures_T1D_withImmuneCelltypes_withNegMarkers_d.csv`
- **Point-process spatial follow-up:** `TooManyCells` spatial mode (`https://gregoryschwartz.github.io/too-many-cells/#spatial`)

### 1.1 `AnnoSpat generateLabels` Options (`AnnoSpat/run.py`)

| Flag | Long Flag | Required | Exact `run.py` Default | Notes |
|---|---|---|---|---|
| `-i` | `--inputfile` | Yes | — | Single-cell proteomics CSV/TSV (`index_col=0`). |
| `-m` | `--markerfile` | Yes | — | Canonical marker signature CSV (`index_col=0`; rows = markers, cols = cell types). |
| `-o` | `--outputdir` | Yes | — | Output directory (create before running). |
| `-f` | `--firstprotein` | Yes | — | First protein column in contiguous slice `p1:p2`. |
| `-l` | `--lastprotein` | Yes | — | Last protein column in contiguous slice `p1:p2`. |
| `-r` | `--roicol` | Yes | — | ROI identifier column name. |
| `-n` | `--colsToNeglect` | No | `''` | Protein column(s) to drop after slicing `p1:p2`. |
| `-d` | `--diseasecol` | No | `''` | Optional disease-status column used to stratify the 50/50 ROI split. |
| `-s` | `--suffix` | No | `_Data_AnnoSpat` | Suffix appended to output CSV filenames. |
| `-c` | `--classifier` | No | `ELM` | Supported branches in `helper_functions.py`: `ELM`, `MLP` (`MLPClassifier(random_state=1, max_iter=300)`), `RF`, `SVM_SGD_elasticPenalty`, `ssc_usingSavedCentroids`. |
| `-t` | `--thresholdmaxandunknown` | No | `'[99.9,99.999,70]'` | 3-value list parsed as `th[0], th[1], th[2]`. Note: `README.md` help text is stale and prints `[99.999, 70]`. |
| `-a` | `--thresholdadaptive` | No | `'[99.5,99.5,99.5,99.5,99.9,  99,99.5,  99,99,  99.5,99.9,  99.9,99.9,99.9,  99.5,99.5]'` | 16 values; length must match number of cell types in signature matrix. Note: commented `README.md` example ends with `99.9` instead of `99.5`. |
| `-b` | `--fileseparator` | No | `,` | Input delimiter. |

### 1.2 Hard-Coded Parameters & Algorithm Steps

| Parameter / Step | File | Exact Value / Behavior |
|---|---|---|
| `sampling_ratio` | `AnnoSpat/run.py` | Hard-coded `0.5` (`train_test_split` on **unique ROIs**, `random_state=0`, stratified on `-d` if `>=2` conditions). |
| `logtr` | `AnnoSpat/classify_IMCcells.py` | Hard-coded `1` (`np.log(1 + raw_data_tr)`). |
| `un` | `AnnoSpat/classify_IMCcells.py` | Hard-coded `1` (`sklearn.preprocessing.normalize(..., norm='l2')`). |
| `k` | `AnnoSpat/classify_IMCcells.py` | `signatures.shape[1] + 1` (adds one `Unknown` cluster). |
| `ssKMeans` | `AnnoSpat/dependencies/cluster_cells.py` | `max_iter=10000`, `random_state=0`, `tol=1e-10`; seed labels (`assigned_centroids != -1`) remain fixed in `_e_step`. |
| Classifier input | `AnnoSpat/classify_IMCcells.py` | Trains classifier on **untransformed** `raw_data_tr`, predicts on `raw_data_te`. |
| Output files | `AnnoSpat/classify_IMCcells.py` | `centroids_<suffix>.csv`, `trte_labels_numericLabels_<classifier><suffix>.csv`, plus initial label file from `write_initial_labels`. |

---

## 2. `CODEX` / `PhenoCycler-Fusion`, `IMC`, and `CyTOF` Schemas & DOIs

### 2.1 `CODEX` (`PancDB_CODEX_metadata_2025-06-11.xlsx`)
- **Sheet:** `20250611_PancDB_CODEX_metadata` (`343` rows, `20` cols, `191` unique donors; `153` with `Data status new == Available`).
- **Headers:** `HPAP ID`, `Biosample`, `RRID`, `Lab`, `University`, `Data status`, `Data status comment`, `Data status new`, `Data status new comment`, `Biosample type`, `pancreas region`, `Processing`, `Block ID`, `Section thickness`, `Assay name`, `Equipment`, `Data file`, `File type`, `Protocol DOI`, `Panel DOI`.
- **Site / Equipment:** `Powers & Brissova Research Group`, `Vanderbilt University Medical Center`; `PhenoCycler-Fusion (Akoya Biosciences)`.
- **Counts:**
  - Preservation / thickness: `4% PFA, OCT embedded` at `8 μm` (`182` rows); `FFPE` at `5 μm` (`112` rows).
  - File types: `ome.tiff` (`254`), `qptiff` (`40`).
  - Regions: `Tail-of-pancreas` (`128`), `Body-of-pancreas` (`89`), `Head-of-pancreas` (`75`), `pancreas` (`51`).
- **Canonical DOIs (269 rows):**
  - Protocol DOI: `https://dx.doi.org/10.17504/protocols.io.36wgq7dryvk5/v1`
  - Panel DOI (concept): `https://zenodo.org/doi/10.5281/zenodo.10080470` (Zenodo v1 record `10.5281/zenodo.10080471` hosts `HPAP_CODEX-markers.{xlsx,csv}`)
- **Additional search-indexed protocols.io DOIs:**
  - Sectioning: `10.17504/protocols.io.eq2lyn8epvx9/v1`
  - Staining & reporter plate: `10.17504/protocols.io.n92ldzro9v5b/v1`
- **Autofill anomaly (25 FFPE rows):** Monotonically increments down spreadsheet rows from `/v2` to `/v32` (skipping `v4, v10, v13, v22, v25, v26`) and `zenodo.10080471` to `zenodo.10080501` (exact endpoint examples: `HPAP-004` `v2`/`10080471`, `HPAP-010` `v3`/`10080472`, ..., `HPAP-186` Tail `v32`/`10080501`). Treat `/v1` and concept `zenodo.10080470` (v1 `10080471`) as canonical unless verified externally.
- **Viewer / Path:** Cross-linked with Pancreatlas; PANC-DB `Data_Path`: `CODEX Staining (root directory)`.
- **Gap:** Automated segmentation/phenotyping code for Vanderbilt CODEX is not hosted in `faryabiLab/hpap-public`.

### 2.2 `IMC` (`PancDB_Imaging-mass-cytometry_metadata_2023-12-22.xlsx`)
- **Preferred sheet:** `Sheet1 (2)` (`54` data rows + R2 template, `23` cols, `54` unique donors). Legacy `Sheet1` (`70` data rows, `24` cols, `69` unique donors) contains incomplete draft rows marked `DK, 7/13/2023?` / `DK`.
- **Headers (`Sheet1 (2)`):** `HPAP ID`, `Lab`, `University`, `Biosample`, `Biosample type`, `Tissue prep`, `Tissue pre-processing`, `Pancreas fixation date`, `Tissue section staining date`, `Description`, `Submitter comment`, `Assay name`, `Equipment used`, `Softwares used`, `Output File type`, `Data file location on`, `Total file count` ×3 (`HOP`/`BOP`/`TOP`), `Sample file name` ×3 (`HOP`/`BOP`/`TOP`), `SOP Available (Y/N)`.
- **Protocol / Equipment:** Kaestner Lab (UPenn), adapted from Fluidigm `PN101-5685-A1` (`2021-01-11`); `FFPE sections` (`52`; `Pending`: `2`); antigen retrieval `10 mM Tris, 1 mM EDTA, pH 9.2, 95 °C, 30 min` (metadata literal typo `"10mM ETDA, pH 9.2, 30min at 95deg"`); `10% BSA` block; Iridium DNA intercalator (`Fluidigm 201192B`); `Fluidigm Hyperion`; `ImageJ`; `ome.tiff` (per-metal `.tiff`, e.g., `Dy161_CD20.tiff`, `37–46` files/ROI, typically `3` ROIs per `HOP`/`BOP`/`TOP`).
- **SOP URL (`README.xlsx` `Data_Path`):** `https://hpap.pmacs.upenn.edu/explore/workflow/imaging-mass-cytometry?protocol=2`
- **Cloud paths:** `Imaging mass cytometry/{Head,Body,Tail} of pancreas/FFPE-Stain Panel 1/ROI`
- **Public preview assets:** `faryabiLab/hpap-public/assets/IMC/` (`Endocrine`, `Immune`, `ECM` composites).

### 2.3 `CyTOF` (`PancDB_CyTOF_metadata_2022-11-27.xlsx`)
- **Sheet:** `Sheet1` (`150` data rows + R2 template, `23` cols, `150` unique donors).
- **Headers:** `HPAP ID`, `Award/Grant#`, `Lab`, `University`, `Biosample`, `Biosample type`, `Tissue prep`, `Islet isolation date`, `Islet staining date`, `Description`, `Submitter comment`, `Assay name`, `Equipment used`, `Softwares used`, `Data file location`, `File count`, `Data file names for raw data`, `Output file type` (raw), `Data file names for tSNE plot`, `Output file type` (tSNE), `Data file names for figure-pie plot`, `Output file type` (pie), `SOP link`.
- **Protocol / Equipment:** Kaestner Lab (UPenn), `~5,000 IEQ` handpicked islets, `0.05% trypsin` (37 °C, 9 min), stopped with `100% FBS`, strainer cap, metal-conjugated antibody staining; `CyTOF Mass Meter` (Fluidigm Helios); `Cytobank`.
- **Outputs / Completeness:** `.fcs` (`69` donors populated), `.pdf` heatmap/t-SNE (`70` donors populated), `.jpg` pie chart (`70` donors populated). `File count`: `3` (`64`), `2` (`53`), `0` (`33`).
- **Zero-encoded-missing check fields (`Donor_Summary_222.xlsx`, sheet `donor`, cols `[77]..[86]`):** `alpha_cell_count`, `beta_cell_count`, `delta_cell_count`, `epsilon_cell_count`, `pp_cell_count`, `b_cell_count`, `macrophage_count`, `NK_cell_count`, `t_cell_count`, `total_immune_cells`.
- **Key flags in CyTOF metadata:** `"Endocrine cell count started from HPAP-035 onwards"`; `5` donors marked `"Staining not ideal after gating hence no tSNE"`; `Submitter comment`: `"High purity (70%-95%)"`.
- **SOP URL (`README.xlsx` `Data_Path`):** `https://hpap.pmacs.upenn.edu/explore/workflow/imaging-mass-cytometry?protocol=1`
- **Cloud path:** `Islet studies/Islet molecular phenotyping studies/CyTOF`
- **Gap:** Gating/FCS preprocessing software version used for donor-card percentages is not published in `faryabiLab/hpap-public`.

---

## 3. `TissueLab` and `TissueLab-SDK` Entrypoints

- **Platform / Preprint:** `https://www.tissuelab.org`, `https://arxiv.org/abs/2509.20279` (`Li et al., 2025`, Penn Academic License).
- **Repos:**
  - `https://github.com/zhihuanglab/TissueLab`
  - `https://github.com/zhihuanglab/TissueLab-SDK` (MIT License)
  - `https://github.com/zhihuanglab/TissueLab-Experiment`
- **Runtime requirements:** `Python >=3.11`, `Node.js >=24` (Electron shell + Next.js renderer only), `libvips` full build (`.svs`, `.ndpi`, `.mrxs`, JPEG-2000 TIFF), NVIDIA GPU recommended for task nodes (service runs on CPU), Docker Engine for the Research panel.

### 3.1 Headless Python Service (`TissueLab/app/service/main.py`)
| Flag | Purpose |
|---|---|
| `--dev` | Development mode on port `5501`. |
| `--port N` | Custom HTTP port (default `5001`). |
| `--host H` | Bind address (default `127.0.0.1`; **no authentication**). |
| `--env NAME` | Environment file suffix `.env.{NAME}` (default `local`). |
| `--service-root DIR` | Storage directory for slides, registry, and logs. |

Key environment variables (`app/service/.env.local`): `OPENAI_API_KEY`, `OPENAI_BASE_URL` (vLLM/Ollama/LM Studio), `LLM_MODEL`, `LLM_API` (`chat` or `responses`), `TL_SERVICE_ROOT`, `TL_HOST`, `TL_RENDERER_PORTS`, `TL_ALLOWED_ORIGINS`, `PUBLIC_DATA_PATH`, `TL_BUNDLE_BASE_URL`, `CODEEXEC_DOCKER`.

### 3.2 Co-Evolution CLI Modules
- Strategy-level skill distillation: `python -m app.services.agent.reflector_agent {evaluate,filter-all,learn}` (`--training-dir`, `--analysis`, `--out`, `--prompt`, `--name`, `--rounds`).
- Slide-level workflow refinement: `python -m app.services.agent.discovery_agent --training-dir <dir> --name <run> --auto 20`.

### 3.3 `tissuelab_sdk` Wrapper Entrypoints
- **Submodules under `tissuelab_sdk/wrapper/`:** `__init__.py`, `common.py`, `isyntax.py`, `windows.py`.
- **Classes (`from tissuelab_sdk.wrapper import ...`):**
  - `TiffSlideWrapper` (TIFF / tiled TIFF)
  - `DicomImageWrapper` (DICOM)
  - `NiftiImageWrapper` (NIfTI)
  - `SimpleImageWrapper` (JPEG, PNG, BMP, etc.)
  - `ISyntaxImageWrapper` (Philips iSyntax)
  - `CziImageWrapper` (Zeiss CZI — **Windows only**)
- **Shared interface:** context manager (`with ... as wrapper:`), properties `dimensions`, `level_count`, `properties`; methods `read_region(location=(x, y), level=0, size=(w, h))`, `get_thumbnail((w, h))`.

---

## 4. Histology & IMC Reorganization Helpers (`faryabiLab/hpapdata-utils`)

| Script | CLI / Input | Key Rules & Caveats |
|---|---|---|
| `rename_histology.py` | Requires `openpyxl`. Expects 1 source dir with `.ndpi` files (`HPAP xxx_...`) and 1 `.xlsx` manifest (`HPAP` + `Prep` cols). | Maps `OCT` → `OCT-flash-frozen`, `VAN` → `OCT-lightly-fixed`. Parses pancreas (`head`/`body`/`tail`/`unsure`), duodenum (`prox`/`mid`/`distal`/`unsure`), lymph node (`sma`/`head`/`body`/`tail`/`mesentery`). Rejects non-empty destination or mixed donor IDs. Source bug: line 217 checks `if hpap_col is None:` twice instead of `prep_col is None`. |
| `rename_imc.py` | `rename_imc.py <source_data_dir> <target_data_dir>` | Copies `HPAP-*.tiff` files with `>=6` `_`-delimited tokens into `<donor>/Imaging mass cytometry/<anatomy>/FFPE-Stain Panel 1/<region>/`. Maps `Indeterminate-of-pancreas` → `Pancreas-unsure-of-orientation`. Destination must be absent or empty. |

---

## 5. Histology SOPs, Previews, and Primary Papers

- **SOP files in `faryabiLab/hpap-public/assets/workflow/`:**
  - `Histology/Upenn_Histology-FFPE_1.html` / `Pancreas_tissue_fixation_and_block_prep.pdf` (Penn Medicine BioBank, 2021-07-01)
  - `Histology/Vanderbilt_Histology1.html` / `Human Pancreas Processing for Fixed Cryosections (OCT).pdf` (2020-08)
  - `Histology/Vanderbilt_Histology2.html` / `Islet Embedding for Histology.pdf` (2020-08)
  - `Imaging and Mass Cytometry/imaging and mass cytometry.protocol 1.html` / `CyTOF Staining.pdf` (2021-01-11)
  - `Imaging and Mass Cytometry/imaging and mass cytometry.protocol 2.html` / `IMC Staining.pdf` (2021-01-11)
- **OpenSeadragon viewer / previews:** `faryabiLab/hpap-public/assets/openseadragon/` and `assets/histology/` (`813` preview files). Raw `.svs` slides require PANC-DB login.
- **Key release milestones affecting imaging & donor labels:**
  - `V1.1.0` (2021-01-29): CyTOF metadata added.
  - `V1.1.1` (2021-04-15): IMC metadata added.
  - `V2.0.1` (2021-09-15): Mandatory RRID donor citations.
  - `V3.1.1` (2024-01-04): CODEX and CyTOF updates.
  - `V3.1.3` (2025-04-15): CODEX update.
  - `V4.0.0` (2025-08-18): CODEX update + 5 donor diagnosis reclassifications (`HPAP-010, 069, 141, 157, 181`).
- **Key papers:**
  - Kaestner et al. (2019), *Diabetes*, `10.2337/db19-0058` (HPAP design).
  - Fasolino et al. (2022), *Nature Metabolism* 4(2):284–299 (T1D multi-omics).
  - Shapira et al. (2022), *Cell Metabolism* 34(12):1906–1913 (HPAP-T2D phenotyping).
  - Mongia et al. (2024), *Nature Communications*, `10.1038/s41467-024-47334-0` (AnnoSpat).
  - Li et al. (2025), `arXiv:2509.20279` (TissueLab).
