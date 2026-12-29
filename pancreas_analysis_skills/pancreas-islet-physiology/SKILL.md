---
name: pancreas-islet-physiology
description: Use this skill for ANY HPAP or PANC-DB islet physiology analysis, QC, parsing, or harmonization task—including UPenn dynamic perifusion (calc_and_csv_perifusion.R, I_AUC/I_SI/G_AUC/G_SI, Amino acid Mixure typo, t=20..159), Vanderbilt/HIPP perifusion (PanKbase TracePipeline, trapezoidal AUC, SI/II, missing Insulin sheets, C3:C13 glitch, floor clamping, unit bugs), oxygen consumption rate (OCR, OxyLED, Oxyphor G3/PdG4), intracellular Ca2+ imaging (Fura-2AM 340/380, duplicate-trace detection), Patch-seq (U. Alberta electrophysiology + Stanford Smart-seq2 linkage), or islet isolation/DTZ/IEQ/viability/FACS sorting covariates. Always invoke before aggregating secretion traces across UPenn and Vanderbilt or trusting hard-coded row windows.
---

# Pancreas Islet Physiology Analysis & QC

Standardized workflow for parsing, quality-controlling, quantifying, and harmonizing HPAP/PANC-DB functional islet assays. Full schema tables, exact headers, buffer recipes, DOIs, and anomaly checklists are in [references/protocols_and_anomalies.md](references/protocols_and_anomalies.md). Verified community benchmark papers, GEO series (`GSE106148`, `GSE124742`, `GSE164875`), external portals, and explicit literature gaps are in [references/community_literature_and_datasets.md](references/community_literature_and_datasets.md).

## Hard Rules (Read First)

1. **Never pool raw UPenn and Vanderbilt perifusion metrics.** Buffers, secretagogues, normalization (`per 100 islets` vs `per 100 IEQs` vs `% content`), sampling (`1 min` vs `3 min`), and integration formulas differ. Harmonize within each center separately.
2. **Run QC before computing any AUC, SI, II, OCR, or Ca²⁺ summary.** Execute [scripts/check_physiology_qc.py](scripts/check_physiology_qc.py) read-only on extracted `hpapdata/` before downstream modeling.
3. **Join updated clinical labels and include isolation covariates.** Apply `V4.0.0` (`2025-08-18`) diagnosis reclassifications (`HPAP-010`, `HPAP-069`, `HPAP-141`, `HPAP-157`, `HPAP-181`) from the latest donor summary table, normalize donor IDs to `HPAP-XXX`, and cite donor RRIDs (mandatory since `V2.0.1`).
4. **Never parse `PancDB_Patch-seq_sequencing_metadata_2023-12-22.xlsx` with `xml.etree.ElementTree.iterparse`.** It previously segfaulted under Python XML parsing; use streaming `xml.parsers.expat` only when reading `.xlsx` metadata, and skip that file unless explicitly inspected with a non-crashing parser.
5. **Preserve raw data.** Never edit files under `00.dataset/`. Write outputs and QC JSON reports to a separate working directory.
6. **Separate `HPAP-native` standards from `community-enhanced` benchmarks.** Label whether a workflow, cutoff, or replication cohort comes from HPAP/PANC-DB SOPs (`calc_and_csv_perifusion.R`, `Doliba 2022`, `Walker 2023`, `Chen 2026`) or external resources (`IIDP/HIPP`, `HumanIslets.com`, `ADI IsletCore`). Always deduplicate by donor **RRID** before pooling PanKbase, IIDP, HumanIslets.com, and HPAP data.
7. **Keep raw physical units and glucose concentrations explicit in LLM prompts and reports.** Feature keys containing `g167` or `G16.7` mean **16.7 mM** glucose (never `167 mM`). Pass raw physical units with explicit unit suffixes (e.g., `ins_g167_mean_ng_100islets_min`, `v_ins_g167_mean_ng_100ieq_min`, `hba1c_pct`, `c_peptide_ng_ml`) to LLM prompts and summaries; keep log-transformed values inside numerical models or tag them explicitly with `_log`.

---

## `HPAP-Native` vs `Community-Enhanced` Standards

| Layer | `HPAP-Native` (Consortium SOP / Data) | `Community-Enhanced` Benchmark / External Cohort |
|---|---|---|
| Perifusion | UPenn `calc_and_csv_perifusion.R` (`per 100 islets`) & Vanderbilt `TracePipeline` (`per 100 IEQs`, `% content`); `Doliba 2022` (HPAP `GADA+`), `Walker 2023` (HPAP `RFX6`) | `Evans-Molina 2026` (IIDP/HIPP `n=299` ND; δ-cell fraction, sex, ancestry), `Saunders 2026` (pediatric `n=123`), `Kolic 2024` (`n=140`; 9% AA-, 8% FA-dominant), `Brissova 2018` (`GSE106148`), `Henquin 2019/2021` |
| Patch-seq | MacDonald Lab (U. Alberta) + Kim Lab (Stanford Smart-seq2), `bv3un8nw` | `Camunas-Soler 2020` (`GSE124742`, `1,369` cells / `34` donors), `Dai 2022` (`GSE164875`, α-cell P/Q Ca²⁺), `Dos Santos 2025` (T1D), `Schukarucha Gomes 2025` (`15 mM` glucose culture effect) |
| OCR / Ca²⁺ | Stoffers Lab `OxyLED` (`Oxyphor G3` / `PdG4`) & `Fura-2AM` (`340/380`) SOPs | **Literature gap:** no standalone 2015–2026 human `Oxyphor G3` OCR or HPAP `Fura-2AM` Ca²⁺ benchmark paper surfaced on EuropePMC; `Chen 2026` (*Endocrinology*, HPAP+HumanIslets) flags sex effects on T2D mitochondrial function |
| Isolation & QC | Vanderbilt IF/DTZ/FDA-PI/Trypan Blue, `PancDB_sort-data`, `Donor_Summary_222.xlsx` | `Ewald 2025` (`HumanIslets.com`, `n=547`), `Lyon 2024` (`n=197`; median `75%` post-culture IEQ recovery), `Hart & Powers 2019` (>200-paper reporting audit) |

---

## Step 1: Run Automated Read-Only QC

Run [scripts/check_physiology_qc.py](scripts/check_physiology_qc.py) against extracted `hpapdata/` (stdlib `zipfile` + `xml.parsers.expat`, no `openpyxl` required):

```bash
python3 scripts/check_physiology_qc.py \
  --root /path/to/05.Islet_Physiology/extracted/hpapdata \
  --json-out /path/to/workdir/physiology_qc_report.json
```

Override individual folders with `--upenn-dir`, `--vanderbilt-dir`, `--ocr-dir`, or `--calcium-dir`. Add `--strict` to exit `1` on critical issues (missing sheets, R-window shifts, unit bugs, header autofills, non-numeric OCR cells, duplicate Ca²⁺ traces).

---

## Step 2: UPenn Dynamic Perifusion (`Stoffers Lab`)

**SOP & Metadata:** `Islet physiology protocol 1.html` / `Perifusion.pdf` (rev. `2020-08-10`); `PancDB_UPenn_Perifusion_metadata_2023-08-18.xlsx` (`195` rows); equipment BioRad Econo pump LPC / `BioLogic LP (BioRad)`, 37 °C water bath, Waters fraction collector; readout StatLIA Enterprise 3.2.

### Protocol & Buffers
- Base Krebs buffer (pH `7.4`): `114 mM NaCl`, `5 mM KCl`, `24 mM NaHCO3`, `1 mM MgCl2·6H2O`, `2.2 mM Ca2+`, `1 mM Pi`, `10 mM HEPES`, `0.25% BSA`.
- Standard 1-min stimulus sequence (Buffers A–E; `176/179` CSVs, `dt = 1.0 min`):
  1. `No Stimuli`: `t=20..29` (10 rows; data rows `1:10`)
  2. `Amino acid Mixure, 4 mM` *(verbatim typo)*: `t=30..60` (31 rows; `11:41`)
  3. `Amino acid Mixure, 4 mM + Glucose, 3 mM`: `t=61..80` (20 rows; `42:61`)
  4. `Amino acid Mixure, 4 mM + Glucose, 16.7 mM`: `t=81..100` (20 rows; `62:81`)
  5. `Amino acid Mixure, 4 mM + Glucose, 16.7 mM + IBMX, 0.1 mM`: `t=101..120` (20 rows; `82:101`)
  6. `No Stimuli`: `t=121..140` (20 rows; `102:121`)
  7. `KCl, 30 mM`: `t=141..160` (20 rows; `122:141`; 19 rows for `t=20..159`)

### Official Calculation (`calc_and_csv_perifusion.R`)
Repo: `https://github.com/faryabiLab/hpapdata-utils/tree/master/calculate_perifusion` (R `>= 4.0`, `readr`).
- Hard-coded 1-based data-row indices:
  - `aam`: base `6:10`, test `11:41`
  - `Glu3`: base `37:41`, test `42:61`
  - `G16.7`: base `57:61`, test `62:81`
  - `ibmx`: base `77:81`, test `82:101`
  - `kcl`: base `117:121`, test `122:nrow(df)`
- Exact formulas (unweighted Riemann sum assuming 1-min steps):
  - `I_AUC = sum(ins_test) - mean(ins_base) * length(ins_test)`
  - `I_SI = max(ins_test) / mean(ins_base)`
  - `G_AUC = sum(gluc_test) - mean(gluc_base) * length(gluc_test)`
  - `G_SI = min(gluc_test) / mean(gluc_base)` for `Glu3` and `G16.7`; `max(gluc_test) / mean(gluc_base)` for `aam`, `ibmx`, `kcl`.
- Note directionality: `G_SI` flips between suppression (`min/base`) for glucose phases and stimulation (`max/base`) for AAM/IBMX/KCl.
- Outputs: `HPAP-XXX_Perifusion_summary_with_inputs.csv` and `add_perifusion_calc_<YYMMDD>.sql` (caveat: same-day reruns overwrite the `.sql` file).

### Safer Stimulus-Label Parsing Workflow (Required for Production)
Do **not** rely on raw row indices directly:
1. Read CSV with `utf-8-sig` (strips UTF-8 BOM present on `35/179` extracted CSVs).
2. Detect header variant: `2-row` (`155` donors, `Insulin Release,` on R1 and `(ng/100 islets/min)` on R2) vs `1-row` (`24` donors, double space in `Insulin Content  (ng/islet)`).
3. Strip trailing blank rows (e.g., `HPAP-034` has 3 trailing blank rows).
4. Cast `Time (min)` to float; verify `dt = 1.0 min` and flag `t=20..159` (`18` recent donors: `HPAP-196..200, 202, 205..211, 213, 214, 217..219`).
5. Normalize `Stimulus` case-insensitively (`mixure|mixture|aam`), handling the `3` protocol-variant donors (`HPAP-021`, `HPAP-022`, `HPAP-024`) that omit AAM during Glu3/G16.7/IBMX.
6. Drop empty/NaN hormone cells (e.g., `t=160` empty on `HPAP-012`, `HPAP-021`) before computing baseline means or AUCs; compute `AUC` using exact `t` intervals when `dt != 1.0`.
7. Track content availability (`DNA`: `25/179`, `Insulin`: `84/179`, `Glucagon`: `71/179`) and metadata notes (`500 islets` [13], `Glucagon undetectable` [5]).

---

## Step 3: Vanderbilt Dynamic Perifusion & PanKbase `TracePipeline`

**SOP, DOIs & Metadata:** `Vanderbilt_Perifusion_1.html`; `PancDB_Vanderbilt_Perifusion_metadata_2023-12-22.xlsx` (`97` donors with data); Bio Rad Model 2110 fraction collector + Ismatec Model C.P. 78001-00 pump.
- Canonical DOIs: Insulin `https://dx.doi.org/10.17504/protocols.io.bz7bp9in`; Glucagon `https://dx.doi.org/10.17504/protocols.io.bz9zp976`. (Ignore `10.17504/protocols.io.n2bvj6yenlk5/v1` for human HPAP SOP citation; it is *Mouse Islet Perifusion (3-stimuli protocol) v1*, `2022-01-12`.)
- Assay kits (n=97) create potential batch effects—include as covariates:
  - INS: `Mercodia ELISA (#10-1113-10)` (71), `Millipore RIA (#RI-13K)` (25), `Mercodia Ultrasensitive ELISA (#10-1132-01)` (1).
  - GCG: `Mercodia ELISA (10-1281-01)` (58), `Millipore RIA (#GL-32K)` (28), `Cisbio HTRF (62CGLPEH)` (11).
- Note metadata folder discrepancy: sheet lists `.../Perifusions`, whereas `README.xlsx` and local files use `.../Islets to Vanderbilt/Islet perifusion at Vanderbilt`.

### File Structure & PanKbase `TracePipeline`
1. Load `Insulin Results` and `Glucagon Results` (50 fractions, `dt = 3 min`, `t = 3..150 min`; R3–R52). Columns report concentration (`ng/mL` or `pg/mL`), IEQ-normalized rate (`ng/100 IEQs/min` or `pg/100 IEQs/min`), and `% content/min`. Footer R54–R56 stores `Islet extract` total hormone content (and sometimes `Preperi IEQ` / `Postperi IEQ`).
2. When running PanKbase `functional_data_processing_pipeline` (`https://github.com/PanKbase/functional_data_processing_pipeline`, Python `>= 3.7`, `numpy`, `pandas`, `scipy`, `matplotlib`, `openpyxl`):
   - Reads `HIPP_Report.xlsx` (`skiprows=4, header=[0,1]`) and maps RRID to HPAP ID using `Donor_Summary_197.xlsx`.
   - Uses parameter CSVs (`INS_IEQ_parameter.csv`, `INS_content_parameter.csv`, `GCG_IEQ_parameter.csv`, `GCG_content_parameter.csv`) with columns: `PeakName`, `PeakRange`, `BaselineTime`, `MinHeightRatio`, `MinPeakLength`, `BaselineOrPeak`, `NegativePeak`, `CalculateSIorII`.
   - Computes **trapezoidal rule AUC** on baseline-corrected curve (`curve - baseline` for positive peaks; `baseline - curve` for negative peaks).
   - Computes `SI = peak_max / baseline` (requires `baseline > 0`) and `II = baseline / valley_min` (requires `valley_min * baseline > 0`).
3. Apply Vanderbilt-specific anomaly gates before inference:
   - **Missing `Insulin Results` sheet:** `HPAP-032` and `HPAP-055` have `('Graphs', 'Glucagon Results')` only.
   - **Label glitch `C3:C13`:** `26` `Glucagon Results` sheets read `"16.7 mM Glu C3:C13"` at `t=33` (fraction 11); strip before grouping. Also strip trailing `"*"` (`"5.6 mM Glu*"` on `HPAP-091` at `t=33..39`).
   - **Lower-limit floor clamping:** Flag repeated exact values at or below the median (`>= 3` fractions), notably `masked donor` glucagon clamped at `20.0 pg/mL` (`29` fractions; min `19.8729`), `masked donor` glucagon at `20.0 pg/mL` (`4` fractions), and `masked donor` glucagon repeating `0.693 pg/mL` (`7` fractions). Treat as left-censored when computing `II` or log-transformed metrics.
   - **Unit/normalization bug:** `masked donor` `Glucagon (pg/mL)` numerically equals `Glucagon (pg/100 IEQs/min)`. Quarantine from quantitative IEQ-normalized glucagon modeling.

---

## Step 4: Oxygen Consumption Rate (`OCR`, `OxyLED`)

**SOP & Metadata:** `Islet physiology protocol 2.html` / `Oxygen Consumption.pdf` (Stoffers Lab, rev. `2020-08-18`); `PancDB_Oxygen-Consumption_metadata_2023-08-18.xlsx` (`193` rows; `109` extracted `.xlsx`). No public automated OCR script exists in `faryabiLab` or `PanKbase`.

1. **Method & probe batch:** Phosphorescence quenching using `Oxyphor G3` (SOP) in Krebs buffer + `1% fatty-acid-free BSA` at 37 °C (`20% O2`, `5% CO2`, `N2` balance) on `OxyLED` (Oxygen Enterprises Ltd.). Check metadata submitter comments for hardware/batch shifts (`"Upgraded OxyLED system"` and `"New batch of PdG4"`).
2. **Parse sheets cleanly:**
   - Standard (`108/109`): `Calculations` (`Time (min)`, `Inflow PO2 (Torr)`, `Outflow PO2 (Torr)`, `Calculated OCR (nmol/min/100 islets)`) + `Variable Factors` (`Number of Islets`, `Flow Rate`, `Average Inflow PO2`).
   - **`HPAP-021` glitch:** `Sheet1` only; no `Variable Factors` sheet.
3. **Apply header and cell hygiene:**
   - **`HPAP-061`:** Blank column 3 / Excel col `C` (`Outflow PO2`, 0-based col `2`) header and unit; verify against PDF before using outflow PO₂.
   - **`HPAP-080`:** Column 3 / Excel col `C` (`Outflow`) header has blank unit.
   - **`HPAP-183`:** Row 3 contains `'HPAP183b'` and `'HPAP183data'` inside PO₂ columns; drop non-numeric rows.
   - Sanitize single-file text/error tokens (`'Data Collection Starts at 20min'`, `'*remaining data absent due to minor technical issue'`, `'Average 163.18'`, `'#VALUE!'`).
   - Normalize `Flow Rate` strings (`'60'`, `'58'`, `'58 ul/min'`, `'60 µl/min'`).
4. **Do not infer stimuli from `.xlsx`.** Sampling is `dt = 0.1667 min` (10 s) across all 109 files (modal `1,153` rows, `t_max = 314.5 min`), but **no stimulus column or injection timestamps exist inside the `.xlsx` files**. Align stimulus phases (e.g., sodium azide) using paired PDFs and metadata comments.

---

## Step 5: Intracellular Ca²⁺ Imaging (`Fura-2AM`)

**SOPs & Metadata:** `Islet physiology protocol 3.html` (Stoffers Lab, `2020-08-19`); `protocol 4.html` (Hoshi Lab electrophysiology, `2020-07-15`); `PancDB_Calcium-Imaging_metadata_2023-05-24.xlsx` (`101` rows); `192` `.xlsx` + `192` `.pdf` across `82` donors. No public automated Ca²⁺ script exists in `faryabiLab` or `PanKbase`.

1. **Acquisition & units:** `Fura-2AM` dual-wavelength ratiometric imaging (`340/380`, background-corrected) on `Zeiss Axio Observer.Z1` (37 °C, 5% CO₂, Axiovision). Convert `Time Stamp` from Excel fractional day (`* 86400 = s`, `* 1440 = min`). Modal `dt = 10.0 s` (`133/192`), with short first intervals in some early runs (`1.77 → 2.31 → 12.31 s`).
2. **Handle filename, sheet, and header variants:**
   - Two filename patterns (`_RunN_` `113`, `-RunN_` `79`) and 11 sheet-name styles (`Islet 1`, `Islet Run 1`, `Whole Islets 1`, etc.).
   - Match region columns by regex `^Region\s+\d+` (`1`–`13` regions, mode `3`). **`HPAP-001`** starts at `Region 2`.
   - **`HPAP-063` Run3:** Excel autofill corrupts R2 labels to `340/380, 340/381, 340/382`.
3. **Normalize all `22` `Condition` spellings** (full list in [references/protocols_and_anomalies.md](references/protocols_and_anomalies.md)) to the standard sequence: `No Substrate` → `AAM 4mM` → `3mM Glucose + AAM` → `16.7mM Glucose + AAM` → `No Substrate` → `KCl 30mM`. Flag deviations: missing final KCl (`3` files), missing pre-KCl washout (`3` files), repeated `3mM Glucose + AAM` (`HPAP-058`), omitted AAM (`HPAP-135` `16.7mM Glucose`), `4mM Glucose + AAM` (`HPAP-002`), and `Pause`/`Clicked Button` events.
4. **Enforce duplicate-trace QC before analysis.** Pairwise numeric comparison (`max_abs_diff <= 1e-6`, implemented in `check_physiology_qc.py`) catches **3 confirmed duplicate pairs**:
   - **`HPAP-002` Run1 vs `HPAP-003` Run1** (`cross-donor`): `1,938/1,938` overlapping cells match within `5e-7` (`max_abs_diff = 4.99802e-07`), despite `400` vs `326` rows and different timestamps/labels. Quarantine both pending source verification.
   - **`HPAP-100` Run1 vs Run2** (`within-donor`): `1,590/1,590` exact matches (`max_abs_diff = 0`). Deduplicate.
   - **`HPAP-135` Run1 vs Run2** (`within-donor`): `966/966` exact matches (`max_abs_diff = 0`). Deduplicate.

---

## Step 6: Patch-seq (`U. Alberta + Stanford`)

1. **SOP & DOI:** `Islet physiology protocol 5.html` (MacDonald Lab, U. Alberta, rev. `2020-09-09`; `Data_Path` cites `protocol=10`); `https://dx.doi.org/10.17504/protocols.io.bv3un8nw` (whole-cell patch clamp of dispersed human islet cells). Equipment: `HEKA EPC10 double amplifier`, Zeiss inverted microscope, Sutter MP-225 micromanipulator, `PatchMaster(v1.2)` / `FitMaster(v2x90.5)`.
2. **Metadata linkage rule (`V3.1.1`):** A complete Patch-seq dataset requires joining **both**:
   - **Electrophysiology:** `PancDB_Patch-seq_patching_metadata_2023-12-22.xlsx` (`45` rows, `44` donors starting `HPAP-051`; outputs `.asc; .xlsx` [43], `.asc; .txt; .xlsx` [1]; folders `Patch-Seq recording` and `Patch-Seq data analysis`).
   - **Transcriptomics:** Stanford Smart-seq2 (`Stanford_scRNAseq.html`, Kim Lab; cytoplasm aspirated into RNase-inhibitor lysis buffer + `ERCC 1:600,000`; linked via `SAMP (Cell ID)` under `Patch-Seq sequencing`).
3. **Aggregation rule:** Multiple patched cells share one donor. Use donor-aware mixed models or donor-level summaries when comparing ND/AAb+/T1D/T2D groups to avoid cell-level pseudoreplication.
4. **Safety caveat:** Do not run `ET.iterparse` on `PancDB_Patch-seq_sequencing_metadata_2023-12-22.xlsx` (prior segfault; skipped in local schema inventory).

---

## Step 7: Islet Isolation, Viability, Sorting & Model Covariates

Before fitting group comparisons across ND, AAb+, T1D, and T2D donors, extract and evaluate these SOP-defined technical covariates:

- **IF composition & purity:** `Vanderbilt_Physiology1.html`.
- **DTZ staining & IEQ definition:** `Vanderbilt_Physiology2.html` (qualitative/quantitative).
- **FDA/PI qualitative viability:** `Vanderbilt_Physiology3.html`.
- **Trypan Blue quantitative viability:** `Vanderbilt_Physiology4.html`.
- **FACS sorting:** `imp_p2.html` / `Human Islet Sorting.pdf` (Kaestner Lab, Grompe-adapted; `PancDB_sort-data_metadata_2022-06-15.xlsx`, `52` donors, `Aria II or Astrios`, `FACSDiva`, purity `50-95%`); `Stanford_islet_sorting.html` (Kim Lab T2D, SONY sorter, NearIR live/dead).
- **Donor-level isolation fields (`Donor_Summary_222.xlsx`):** `total_islet_yield_IEQ`, `islet_distribution_{penn,vanderbilt,stanford,alberta}_IEQ`, `cold_ischemia_time_DDHHMMSS`, `dcd_donor_warm_ischemia_time_DDHHMMSS`, `pancreas_weight_trimmed_grams`, `islet_viability_percent`, `gsir_si`, `dna_content_ng_per_IEQ`, `endotoxin_eu_per_ml`, `sterility_test`, `ieq_per_gram_pancreas`, `islet_quality_yield`, and culture duration (`Culture start date` → `Culture harvest date`).
- **Clinical confounders:** Age (nonlinear pediatric-to-adult maturation, `Saunders 2026`), biological sex (higher ND female α-cell proportion and sex-dependent T2D mitochondrial function, `Chen 2026` *Endocrinology*), BMI, race/ancestry, HbA1c, C-peptide, endocrine cell composition (especially `δ`-cell abundance, `Evans-Molina 2026`), autoantibody status (stratify single-`GADA+` separately from Stage 1–2 multiple-AAb+, `Doliba 2022`), `T2D-GRS`, and assay-specific batch (`INS`/`GCG` kit at Vanderbilt; `OxyLED`/`PdG4` transition for OCR; AAM omission for UPenn).
- **Culture, normalization & nutrient-response caveats:** Expect ~`25%` median post-culture IEQ loss (`Lyon 2024`: median yield `252,876` IEQ, purity `85%`, recovery `75%`), check for high-glucose culture artifacts (`15 mM` mimics T2D β-cell dysfunction, `Schukarucha Gomes 2025`), follow `Hart & Powers 2019` metadata reporting, compare `per IEQ` vs `DNA` vs `% content` explicitly (`Henquin 2019/2021`), and note single-stimulus GSIS misses AA-/FA-dominant donors (`9%`/`8%`, `Kolic 2024`).
- **Reporting discipline:** State exact center, normalization denominator, sample count `n`, excluded/clamped/duplicate donors, `HPAP-native` vs external source (`IIDP`/`HumanIslets.com`/`nPOD`), and RRIDs. Note `Donor_Summary_222.xlsx` lacks `HPAP-170`, `proinsulin` is `0/222` populated, and `https://iidp.coh.org/` returns HTTP `403` to headless HEAD (use browser access).
