# Pancreas Islet Physiology Protocols, Schemas, and Known Anomalies

Reference companion to [SKILL.md](../SKILL.md). Every specification derives from `_inventory/pancdb_analysis_inventory.md` (Modules 3, 10, 11, 12, 13) and `_inventory/local_sop_and_schema_inventory.md`.

---

## 1. UPenn vs Vanderbilt Dynamic Perifusion Comparison

| Dimension | UPenn Perifusion (Stoffers Lab) | Vanderbilt Perifusion (Powers & Brissova Group) |
|---|---|---|
| Metadata sheet | `PancDB_UPenn_Perifusion_metadata_2023-08-18.xlsx` (195 rows + template R2) | `PancDB_Vanderbilt_Perifusion_metadata_2023-12-22.xlsx` (160 rows; 97 with data) |
| Portal folder (`README.xlsx`) | `Islet Studies/Islet physiology studies/Perifusions` | `Islet Studies/Islet physiology studies/Islets to Vanderbilt/Islet perifusion at Vanderbilt` |
| Metadata folder quirk | Matches `README.xlsx` | Metadata sheet lists `.../Perifusions` instead of Vanderbilt subfolder |
| SOP HTML / PDF | `Islet physiology protocol 1.html` / `Perifusion.pdf` (rev. 2020-08-10) | `Vanderbilt_Perifusion_1.html` / `Analysis of Islet Function in Dynamic Perifusion System.pdf` (mod. 2020-08) |
| `protocols.io` DOIs | Not listed in `README.xlsx` (`islet-physiology-studies?protocol=1`) | INS: `https://dx.doi.org/10.17504/protocols.io.bz7bp9in`; GCG: `https://dx.doi.org/10.17504/protocols.io.bz9zp976` |
| Equipment | BioRad Econo pump LPC / `BioLogic LP (BioRad)`, 37 °C water bath, Waters fraction collector | Bio Rad Model 2110 fraction collector; Ismatec Model C.P. 78001-00 peristalsis pump |
| Readout / software | StatLIA Enterprise 3.2, GraphPad Prism 7, PowerPoint 2010, Excel 2010 | BMG Labtech CLARIOstar Plus plate reader, GraphPad Prism, Excel 2010 |
| Hormone assay kits | Not broken out per donor in metadata | INS (n=97): Mercodia ELISA `#10-1113-10` (71), Millipore RIA `#RI-13K` (25), Mercodia Ultrasensitive ELISA `#10-1132-01` (1). GCG (n=97): Mercodia ELISA `10-1281-01` (58), Millipore RIA `#GL-32K` (28), Cisbio HTRF `62CGLPEH` (11). |
| Raw extracted format | `.csv` (179 files / 179 donors) | `.xlsx` (97 files / 97 donors; sheets `Graphs`, `Insulin Results`, `Glucagon Results`) |
| Sampling grid | `dt = 1.0 min`, `t = 20..160` (141 rows; 161 donors) or `20..159` (140 rows; 18 donors) | `dt = 3 min`, `t = 3..150` (50 fractions) |
| Secretion units | INS: `ng/100 islets/min`; GCG: `pg/100 islets/min` | INS: `ng/mL`, `ng/100 IEQs/min`, `% content/min`; GCG: `pg/mL`, `pg/100 IEQs/min`, `% content/min` |
| Content normalization | Optional first-row columns: `DNA content (ng/islet)` (25/179), `Insulin Content (ng/islet)` (84/179), `Glucagon Content (pg/islet)` (71/179) | Footer R54–R56 `Islet extract` total content (`ng/mL`, `ng`, `ng/IEQ`, `Corrected for IEQ`; GCG in `pg`); some sheets include `Preperi IEQ` / `Postperi IEQ` |
| Stimulus protocol | No stim → 4 mM AAM → AAM + 3 mM Glu → AAM + 16.7 mM Glu → AAM + 16.7 mM Glu + 0.1 mM IBMX → No stim → 30 mM KCl | 5.6 mM Glu → 16.7 mM Glu → 5.6 mM Glu → 16.7 mM Glu + 100 µM IBMX → 5.6 mM Glu → 1.7 mM Glu + 1 µM Epi/HCl → 5.6 mM Glu → 5.6 mM Glu + 20 mM KCl → 5.6 mM Glu |
| Official processing code | `faryabiLab/hpapdata-utils/calculate_perifusion/calc_and_csv_perifusion.R` | `PanKbase/functional_data_processing_pipeline` (`TracePipeline`) |
| AUC method | Unweighted Riemann sum: `sum(test) - mean(base) * length(test)` | Trapezoidal rule on baseline-corrected curve (`curve - baseline` or `baseline - curve`) |
| Ratio metrics | `I_SI = max/base`; `G_SI = min/base` (Glu3, G16.7) vs `max/base` (AAM, IBMX, KCl) | `SI = peak_max / baseline` (`baseline > 0`); `II = baseline / valley_min` (`valley_min * baseline > 0`) |

**Rule:** Do not pool raw AUCs, secretion rates, or SI values across UPenn and Vanderbilt. Buffers, secretagogues, normalization denominators (`per 100 islets` vs `per 100 IEQs` vs `% content`), sampling intervals (`1 min` vs `3 min`), and integration rules differ.

---

## 2. Exact Buffer Compositions & Solution Recipes

### 2.1 UPenn Perifusion Krebs Buffer & Phases
- Base Krebs buffer (pH `7.4`): `114 mM NaCl`, `5 mM KCl`, `24 mM NaHCO3`, `1 mM MgCl2·6H2O`, `2.2 mM Ca2+`, `1 mM Pi`, `10 mM HEPES`, `0.25% BSA`.
- SOP buffer progression (Buffers A–E): no substrate → `4 mM AAM` → `4 mM AAM + 3 mM glucose` → `4 mM AAM + 16.7 mM glucose` → Buffer E (IBMX/KCl phases; exact CSV stimuli below).
- Raw CSV stimulus schedule (176/179 donors):
  1. `No Stimuli`: `t=20..29` (10 rows; 1-based data rows `1..10`)
  2. `Amino acid Mixure, 4 mM`: `t=30..60` (31 rows; data rows `11..41`)
  3. `Amino acid Mixure, 4 mM + Glucose, 3 mM`: `t=61..80` (20 rows; data rows `42..61`)
  4. `Amino acid Mixure, 4 mM + Glucose, 16.7 mM`: `t=81..100` (20 rows; data rows `62..81`)
  5. `Amino acid Mixure, 4 mM + Glucose, 16.7 mM + IBMX, 0.1 mM`: `t=101..120` (20 rows; data rows `82..101`)
  6. `No Stimuli`: `t=121..140` (20 rows; data rows `102..121`)
  7. `KCl, 30 mM`: `t=141..160` (20 rows; data rows `122..141`; 19 rows for `t=20..159`)

### 2.2 Vanderbilt Perifusion `Graphs` Legend & Schedule
- Exact `Graphs` legend across all 97 files:
  - `G 5.6 = 5.6 mM Glucose`
  - `G 16.7 = 16.7 mM Glucose`
  - `G 16.7 + IBMX 100 = 16.7 mM Glucose + 100 uM IBMX`
  - `G 1.7 + Epi 1 = 1.7 mM Glucose + 1 uM epinephrine`
  - `KCl 20 = 5.6mM Glucose + 20 mM KCl`
- Exact 50-fraction schedule (`dt = 3 min`, `t = 3..150 min`):
  - fr 1–3 (`t=3..9`): `5.6 mM Glu`
  - fr 4–13 (`t=12..39`): `16.7 mM Glu`
  - fr 14–20 (`t=42..60`): `5.6 mM Glu`
  - fr 21–23 (`t=63..69`): `16.7 mM Glu + 100 uM IBMX`
  - fr 24–30 (`t=72..90`): `5.6 mM Glu`
  - fr 31–33 (`t=93..99`): `1.7mM Glu + 1 uM Epinephrine/HCl`
  - fr 34–40 (`t=102..120`): `5.6 mM Glu`
  - fr 41–43 (`t=123..129`): `5.6 mM Glu + 20 mM KCl`
  - fr 44–50 (`t=132..150`): `5.6 mM Glu`

### 2.3 OCR & Calcium Imaging Buffers
- **OCR (Stoffers Lab):** Krebs buffer + `1% fatty-acid-free BSA`; `20% O2`, `5% CO2`, `N2` balance via artificial-lung gas exchanger at 37 °C. Sensor: `Oxyphor G3` (palladium-tetrabenzoporphyrin in gen-2 poly-arylglycine dendrimer) per SOP; metadata submitter comment also records a later batch switch to `PdG4` (`"New batch of PdG4 acquired, used for all future experiments"`).
- **Calcium Imaging (Stoffers Lab):** Krebs buffer + `0.25% BSA`, 37 °C, 5% CO₂. `Fura-2AM` dye (`340/380` ratio). SOP Buffers A–E: A (no substrate), B (`4 mM AAM`), C (`4 mM AAM + 3 mM glucose`), D (`4 mM AAM + 16.7 mM glucose`), E (subsequent phase; consult SOP PDF for exact composition). Metadata `Tissue treatment`: `media changed to RPMI with 10mM glucose` (91 rows).

### 2.4 Patch-seq Electrophysiology Solutions (MacDonald Lab, U. Alberta)
- **Extracellular (mM, pH 7.4):** `118 NaCl`, `20 TEA`, `5.6 KCl`, `1.2 MgCl2`, `2.6 CaCl2`, `5 HEPES`, `1 / 5 / 10 glucose`.
- **Pipette (mM, pH 7.15):** `125 Cs-glutamate`, `10 CsCl`, `10 NaCl`, `1 MgCl2`, `0.05 EGTA`, `5 HEPES`, `0.1 cAMP`, `3 Mg-ATP`.
- **Aspiration for Smart-seq2:** Lysis buffer with RNase inhibitor + `ERCC` spike-in (`1:600,000`).

---

## 3. Code Schemas & Hard-Coded Windows

### 3.1 `faryabiLab/hpapdata-utils/calculate_perifusion/calc_and_csv_perifusion.R`
- Runtime: R `>= 4.0`, `readr`.
- Expected columns (`HPAP-XXX_Perifusion_data.csv`): `TIME`, `STIMULUS`, `INSULIN_PER_100_ISLETS`, `GLUCAGON_PER_100_ISLETS`, `ISLET_NUMBER`, `DNA_CONTENT`, `INSULIN_CONTENT`, `GLUCAGON_CONTENT`.
- Hard-coded 1-based data-row windows:
  - `aam`: base `6:10`, test `11:41`
  - `Glu3`: base `37:41`, test `42:61`
  - `G16.7`: base `57:61`, test `62:81`
  - `ibmx`: base `77:81`, test `82:101`
  - `kcl`: base `117:121`, test `122:nrow(df)`
- Outputs: `HPAP-XXX_Perifusion_summary_with_inputs.csv` and `add_perifusion_calc_<YYMMDD>.sql` targeting `hpap_records.perifusion_calculated_values`. Same-day reruns overwrite the `.sql` file.

### 3.2 `PanKbase/functional_data_processing_pipeline` (`TracePipeline`)
- Runtime: Python `>= 3.7`, `numpy`, `pandas`, `scipy`, `matplotlib`, `openpyxl`.
- Input workbook: `HIPP_Report.xlsx` (`skiprows=4, header=[0,1]`); RRID-to-HPAP mapping via `Donor_Summary_197.xlsx`.
- Parameter CSV files:
  - `INS_IEQ_parameter.csv`
  - `INS_content_parameter.csv`
  - `GCG_IEQ_parameter.csv`
  - `GCG_content_parameter.csv`
- Exact parameter CSV columns:
  1. `PeakName`
  2. `PeakRange`
  3. `BaselineTime`
  4. `MinHeightRatio`
  5. `MinPeakLength`
  6. `BaselineOrPeak`
  7. `NegativePeak`
  8. `CalculateSIorII`
- Visualization scripts: `plot_grouped_traces.py`, `plot_traces.py`.

---

## 4. Exact Header Variants Across Local Extracted Files

### 4.1 UPenn Perifusion (`179` CSV files)
1. **2-row header (`155` donors, e.g., `HPAP-012`, `HPAP-021`, `HPAP-033`–`HPAP-219`):**
   - R1: `Time (min)` | `Stimulus` | `Insulin Release,` | `Glucagon Release` | `DNA content` | `Insulin Content` | `Glucagon Content`
   - R2: `""` | `""` | `(ng/100 islets/min)` | `(pg/100 islets/min)` | `(ng/islet)` | `(ng/islet)` | `(pg/islet)`
2. **1-row header (`24` donors: `HPAP-001`–`HPAP-011`, `HPAP-013`–`HPAP-020`, `HPAP-022`, `HPAP-024`, `HPAP-026`, `HPAP-027`, `HPAP-029`):**
   - R1: `Time (min)` | `Stimulus` | `Insulin Release (ng/100 islets/min)` | `Glucagon Release (pg/100 islets/min)` | `DNA content (ng/islet)` | `Insulin Content  (ng/islet)` *(double space)* | `Glucagon Content (pg/islet)`

### 4.2 Vanderbilt Perifusion (`97` XLSX files)
- `Insulin Results` (R1; R2 blank; R3–R52 data): `Fraction` | `Time (min)` | `Stimulus` | `Insulin  (ng/mL)` | `Insulin (ng/100 IEQs/min)` | `Insulin (% content/min)`
- `Glucagon Results` (R1; R2 blank; R3–R52 data): `Fraction` | `Time (min)` | `Stimulus` | `Glucagon  (pg/mL)` | `Glucagon (pg/100 IEQs/min)` | `Glucagon (% content/min)`
- Sheet sets: `('Graphs', 'Insulin Results', 'Glucagon Results')` (`95` donors); `('Graphs', 'Glucagon Results')` (`2` donors: `HPAP-032`, `HPAP-055`).

### 4.3 Oxygen Consumption / OCR (`109` XLSX files)
- Sheet sets: `('Calculations', 'Variable Factors')` (`108` donors); `('Sheet1',)` (`1` donor: `HPAP-021`).
- Standard header (R1 name / R2 unit; `106` `Calculations` + `HPAP-021` `Sheet1`): `Time (min)` | `Inflow PO2 (Torr)` | `Outflow PO2 (Torr)` | `Calculated OCR (nmol/min/100 islets)`.
- Header variants: `HPAP-061` (blank column 3 / Excel col `C`, 0-based col `2` header and unit, i.e., `Outflow PO2`); `HPAP-080` (column 3 `Outflow`, blank unit).
- `Variable Factors` rows: R1 `Number of Islets` (modal `1000` [n=57], range `450`–`1200+`), R2 `Flow Rate` (modal `60 µl/min` [n=70], unit-less `'60'`/`'58'`, `'58 ul/min'`, range `53.125`–`72.92 µl/min`), R3 `Average Inflow PO2` (Torr).

### 4.4 Calcium Imaging (`192` XLSX + `192` PDF, `82` donors)
- Filename patterns: `HPAP-XXX_Calcium-imaging-Whole-islets_RunN_data.xlsx` (`113`); `HPAP-XXX_Calcium-imaging-Whole-islets-RunN_data.xlsx` (`79`).
- Sheet names (11 variants): `Islet 1` (65), `Islet 2` (64), `Islet 3` (21), `Islet Run 1` (13), `Islet Run 2` (8), `Islet Run 3` (8), `Islet Run 4` (5), `Islet 4` (3), `Whole Islets 1` (2), `Whole Islets 2` (2), `Whole Islets 3` (1).
- Header variants (3):
  - Standard (`190`): R1 `Background Corrected`; R2 `340/380`; R3 `Time Stamp` | `Condition` | `Region 1`..`Region K` (`K=1..13`, mode `3`).
  - `HPAP-001` (`1`): starts at `Region 2` (`Region 2`, `Region 3`).
  - `HPAP-063` Run3 (`1`): R2 Excel autofill `['340/380', '340/380', '340/380', '340/381', '340/382']`.
- All 22 distinct `Condition` labels observed:
  - Standard/variant spellings: `No Substrate` (379), `KCl, 30mM` (187), `3mM Glucose + AAM` (176), `16.7mM Glucose + AAM` (174), `Amino Acid Mix 4mM (AAM)` (126), `Amino Acid Mix (AAM) 4mM` (34), `AAM, 4mM` (16), `G3, 3mM Glucose` (16), `G16.7, 16.7mM Glucose` (15), `Amino Acid Mix, 4mM (AAM)` (12), `16.7mM Glucose` (2, `HPAP-135` omits AAM), `4mM Glucose + AAM` (1, `HPAP-002`).
  - Event/typo labels: `10 seconds` (10), `Pause` (7), `10s` (1), `Amino Acid Mix , 4mM (AAM)` (1), `Amino acid Mix, 4mm (AAM)` (1), `Amino Acid Mimx, 4mM (AAM)` (1), `No Substrat` (1), `No Substrate:  33.71min  Clicked Button:` (1), `KCl, 30mM:  46.92min  Clicked Button:` (1), `Pause:  51.00min  ExecutionInformation: Pause\r\nResume:  54.77min  ExecutionInformation: Resume` (1).

---

## 5. Complete Known Anomaly Checklist

| Assay | Donor(s) / Scope | Anomaly | Action |
|---|---|---|---|
| UPenn Perifusion | `HPAP-196, 197, 198, 199, 200, 202, 205, 206, 207, 208, 209, 210, 211, 213, 214, 217, 218, 219` (18) | Truncated at `t=159` (140 rows, KCl has 19 rows) | Parse by `Time`/`Stimulus`; adjust KCl duration |
| UPenn Perifusion | 179/179 files | Verbatim typo `"Amino acid Mixure"` (present even in step 2 of `HPAP-021/022/024`) | Match case-insensitively with `mixure\|mixture\|aam` |
| UPenn Perifusion | `HPAP-021, 022, 024` (3) | Omit AAM during Glu3, G16.7, IBMX | Flag protocol variant; do not pool unadjusted |
| UPenn Perifusion | `HPAP-034` | 3 trailing blank CSV rows | Strip blank rows before windowing |
| UPenn Perifusion | `HPAP-012, 021`, others | Empty hormone values at `t=160` | Drop NaN/empty values before AUC/SI |
| UPenn Perifusion | `35/179` CSVs | UTF-8 BOM prefix (`\xef\xbb\xbf`) on CSV files | Read with `encoding="utf-8-sig"` |
| UPenn Perifusion | Metadata comments | `500 islets` (13), `Glucagon undetectable` (5) | Record assay comments as flags/covariates |
| Vanderbilt Perifusion | `HPAP-032, HPAP-055` | Missing `Insulin Results` sheet | Exclude from INS analyses; keep GCG only if valid |
| Vanderbilt Perifusion | 26 `Glucagon Results` sheets | Label `"16.7 mM Glu C3:C13"` at `t=33` (fr 11) | Strip `C3:C13` before stimulus grouping |
| Vanderbilt Perifusion | `HPAP-091` (1 donor) | Label `"5.6 mM Glu*"` at `t=33..39` | Strip `*` and inspect PDF/comment |
| Vanderbilt Perifusion | `masked donor` | Glucagon clamped at exact `20.0 pg/mL` (`29` fractions; min `19.8729`) | Flag left-censoring / LLOQ floor |
| Vanderbilt Perifusion | `masked donor` | Glucagon clamped at exact `20.0 pg/mL` (`4` fractions) | Flag left-censoring / LLOQ floor |
| Vanderbilt Perifusion | `masked donor` | Glucagon repeats min `0.693 pg/mL` (7 fractions) | Flag left-censoring / LLOQ floor |
| Vanderbilt Perifusion | `masked donor` | `Glucagon (pg/mL)` equals `pg/100 IEQs/min` | Exclude/quarantine until IEQ correction verified |
| OCR | `HPAP-021` | `Sheet1` only; no `Variable Factors` sheet | Parse `Sheet1`; mark islet count/flow rate missing |
| OCR | `HPAP-061` | Blank column 3 / Excel col `C` (`Outflow PO2`, 0-based col `2`) header and unit | Map col `C` cautiously after verifying PDF |
| OCR | `HPAP-080` | Column 3 `Outflow` header has blank unit | Assume Torr only after PDF check |
| OCR | `HPAP-183` | Row 3 contains `'HPAP183b'`, `'HPAP183data'` | Drop non-numeric metadata rows |
| OCR | Single files | `'Data Collection Starts at 20min'`, `'*remaining data absent...'`, `'Average 163.18'`, `'#VALUE!'` | Sanitize text/error cells before float cast |
| OCR | Metadata comments | Hardware upgrade (`OxyLED`) + `PdG4` batch change | Check upload date / metadata as batch covariate |
| Calcium Imaging | `HPAP-002` R1 vs `HPAP-003` R1 | **Duplicate trace**: `1,938/1,938` cells match `< 5e-7` (`max_abs_diff = 4.99802e-07`), different timestamps/labels (`400` vs `326` rows) | Quarantine both until source file verified |
| Calcium Imaging | `HPAP-100` R1 vs R2 | **Exact duplicate**: `1,590/1,590` cells (`max_abs_diff = 0`, 322 rows) | Deduplicate; retain at most one |
| Calcium Imaging | `HPAP-135` R1 vs R2 | **Exact duplicate**: `966/966` cells (`max_abs_diff = 0`, 325 rows) | Deduplicate; retain at most one |
| Calcium Imaging | `HPAP-001` | Starts at `Region 2` (`Region 2`, `Region 3`) | Parse columns by regex `^Region\s+\d+` |
| Calcium Imaging | `HPAP-063` Run3 | Autofill R2 `340/380..382` | Normalize ratio header after manual check |
| Calcium Imaging | 3 / 3 / `HPAP-058` / `HPAP-135` | Missing KCl / missing washout / repeated G3 / `16.7mM Glucose` omits AAM | Flag sequence deviations before summary stats |
| Patch-seq | `PancDB_Patch-seq_sequencing_metadata_2023-12-22.xlsx` | Prior Python XML segfault (209,053 B) | Do not parse with `ET.iterparse`; skip or inspect safely |
| Cross-assay | `V4.0.0` (2025-08-18) | Reclassified diagnoses: `HPAP-010`, `HPAP-069`, `HPAP-141`, `HPAP-157`, `HPAP-181` | Join latest donor clinical table before grouping |
| Cross-assay | `Donor_Summary_222.xlsx` / `PancDB_Donors.xlsx` | Missing `HPAP-170`; `proinsulin` 0/222 populated | Do not assume contiguous IDs |

---

## 6. Verified URLs, Repos, and DOIs

- **PANC-DB SOP paths** (host `https://hpap.pmacs.upenn.edu/explore/workflow/`):
  - `islet-physiology-studies?protocol=1` (UPenn Perifusion)
  - `islet-physiology-studies?protocol=2` (OCR)
  - `islet-physiology-studies?protocol=3` (Calcium Imaging)
  - `islet-physiology-studies?protocol=10` (Patch-seq patching; `hpap-public` archive also stores `Islet physiology protocol 5.html`)
- **Protocols.io DOIs:**
  - Vanderbilt Perifusion — Insulin: `https://dx.doi.org/10.17504/protocols.io.bz7bp9in`
  - Vanderbilt Perifusion — Glucagon: `https://dx.doi.org/10.17504/protocols.io.bz9zp976`
  - MacDonald Lab whole-cell patch clamp (dispersed human islet cells): `https://dx.doi.org/10.17504/protocols.io.bv3un8nw`
  - Related mouse perifusion reference (*Mouse Islet Perifusion (3-stimuli protocol) v1*, `2022-01-12`; **not** the HPAP human SOP DOI): `10.17504/protocols.io.n2bvj6yenlk5/v1`
- **Public code repositories:**
  - `https://github.com/faryabiLab/hpapdata-utils/tree/master/calculate_perifusion`
  - `https://github.com/PanKbase/functional_data_processing_pipeline`
- **Access & citation rules:**
  - Raw physiology downloads require PANC-DB login (`/explore/register`). Note `hpap.pmacs.upenn.edu/analysis` sits behind an Imperva anti-bot JS gate for headless HTTP; public SOPs live in `faryabiLab/hpap-public`.
  - Mandatory RRID donor citation starting `V2.0.1` (`2021-09-15`).
