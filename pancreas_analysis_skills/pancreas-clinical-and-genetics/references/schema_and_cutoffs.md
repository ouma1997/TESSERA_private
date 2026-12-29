# Pancreas Clinical and Genetics Schema, Cutoffs, and Verified References

Reference data compiled strictly from `_inventory/pancdb_analysis_inventory.md`, `_inventory/local_sop_and_schema_inventory.md`, and the public header of `grs_ancestry_04092024.csv`.

---

## 1. `Donor_Summary_222.xlsx` — Sheet Overview (14 Sheets)

Range: `HPAP-001` to `HPAP-223` (missing `HPAP-170`; `222` donors).

| # | Sheet Name | Data Rows | Cols | Unique Donors | Exact Columns |
|---:|---|---:|---:|---:|---|
| 1 | `donor` | 222 | 89 | 222 | See Section 1.1 |
| 2 | `hla` | 3,932 | 7 | 221 | `donor_ID`, `class`, `locus`, `assay_type`, `source_org`, `allele_1`, `allele_2` |
| 3 | `confirmatory_results` | 860 | 3 | 215 | `donor_ID`, `aab`, `results` |
| 4 | `aab_lookup` | 4 | 2 | — | `aab`, `cutoff` |
| 5 | `family_medical_history` | 227 | 4 | 146 | `donor_ID`, `condition`, `value`, `notes` |
| 6 | `infectious_disease_serology` | 2,952 | 4 | 221 | `donor_ID`, `test`, `result`, `hemo_qualified` |
| 7 | `interventions` | 953 | 6 | 213 | `donor_ID`, `drug`, `administered`, `amount_ml`, `units`, `total_ml` |
| 8 | `islet_quality_yield` | 422 | 4 | 203 | `donor_ID`, `quality`, `percent`, `yield` |
| 9 | `laboratory_panel` | 3,061 | 5 | 222 | `donor_ID`, `lab_test`, `value_initial`, `value_peak`, `value_terminal` |
| 10 | `medical_history` | 510 | 4 | 206 | `donor_ID`, `condition`, `value`, `duration` |
| 11 | `medical_history_medications` | 213 | 4 | 125 | `donor_ID`, `condition`, `medication`, `compliance` |
| 12 | `medications_during_hospitalizat` | 797 | 3 | 210 | `donor_ID`, `drug`, `value` |
| 13 | `organs_rec_disc` | 856 | 3 | 218 | `donor_ID`, `organ`, `type` |
| 14 | `urinalysis` | 698 | 4 | 213 | `donor_ID`, `molecule`, `measure_num`, `value` |

### 1.1 Sheet `donor` — All 89 Exact Columns

`[0] donor_ID`, `[1] rrid`, `[2] recovery_opo`, `[3] donor_ID_second`, `[4] unos_ID`, `[5] sex`, `[6] weight_kg`, `[7] height_cm`, `[8] bmi`, `[9] age_years`, `[10] race`, `[11] hba1c`, `[12] clinical_diagnosis`, `[13] disease_duration`, `[14] aab_gada_level`, `[15] aab_gada`, `[16] aab_ia_2_level`, `[17] aab_ia_2`, `[18] aab_iaa_level`, `[19] aab_iaa`, `[20] aab_znt8_level`, `[21] aab_znt8`, `[22] allocation_via`, `[23] dbd`, `[24] dcd`, `[25] admission_datetime_est`, `[26] cross_clamp_datetime_est`, `[27] abo_rh`, `[28] cause_of_death`, `[29] preservation_solution`, `[30] mechanism_of_injury`, `[31] cardiac_arrest`, `[32] cardiac_arrest_downtime`, `[33] liver_pancreas_removal_time_minutes`, `[34] cpr`, `[35] cpr_time`, `[36] estimated_downtime_minutes`, `[37] blood_culture`, `[38] phs_high_risk`, `[39] acute_lung_injury`, `[40] donor_card_display`, `[41] curator_discretion`, `[42] surgical_history`, `[43] past_clinical_record`, `[44] avg_low_bp_during_hospitalization_duration_minutes`, `[45] avg_low_bp_in_OR_duration_minutes`, `[46] avg_HR_in_OR`, `[47] abg_ph_range`, `[48] avg_bp_during_hospitalization_sys`, `[49] avg_bp_during_hospitalization_dias`, `[50] avg_low_bp_during_hospitalization_sys`, `[51] avg_low_bp_during_hospitalization_dias`, `[52] avg_bp_in_OR_sys`, `[53] avg_bp_in_OR_dias`, `[54] avg_low_bp_in_OR_sys`, `[55] avg_low_bp_in_OR_dias`, `[56] initial_aab_screen_npod_gada_65`, `[57] initial_aab_screen_npod_ia_2`, `[58] c_peptide_ng_ml`, `[59] proinsulin`, `[60] total_islet_yield_IEQ`, `[61] islet_distribution_penn_IEQ`, `[62] islet_distribution_vanderbilt_IEQ`, `[63] islet_distribution_stanford_IEQ`, `[64] islet_distribution_alberta_IEQ`, `[65] cold_ischemia_time_DDHHMMSS`, `[66] dcd_donor_warm_ischemia_time_DDHHMMSS`, `[67] pancreas_condition`, `[68] pancreas_weight_trimmed_grams`, `[69] islet_viability_percent`, `[70] gsir_si`, `[71] dna_content_ng_per_IEQ`, `[72] endotoxin_eu_per_ml`, `[73] sterility_test`, `[74] biopsy_islet_isolation_datetime_est`, `[75] intra_ductal_enzyme_infusion_datetime_est`, `[76] ieq_per_gram_pancreas`, `[77] alpha_cell_count`, `[78] beta_cell_count`, `[79] delta_cell_count`, `[80] epsilon_cell_count`, `[81] pp_cell_count`, `[82] b_cell_count`, `[83] macrophage_count`, `[84] NK_cell_count`, `[85] t_cell_count`, `[86] total_immune_cells`, `[87] prs_score`, `[88] score_sans_hla`.

### 1.2 Key Distributions and Completeness (`Donor_Summary_222.xlsx`, sheet `donor`)

- `sex`: `Male` (`120`), `Female` (`102`).
- `race`: `Caucasian` (`127`), `Hispanic` (`47`), `African American` (`39`), `Asian` (`5`), `Biracial` (`3`), `American Indian or Alaska Native` (`1`).
- `allocation_via`: `nPOD` (`123`), `UPENN` (`98`), blank (`1`). `dbd`: `Yes` (`189`). `dcd`: `Yes` (`30`).
- `clinical_diagnosis` (12 raw strings):
  - `T1D control` (`62`), `T2DM` (`55`), `T1DM` (`47`), `T2D control` (`47`)
  - `T1DM (recent DKA)` (`3`), `T2DM Gastric bypass` (`2`)
  - `T2DM polycystic ovaries` (`1`), `Recent T1DM Unsuspected` (`1`), `T1DM or MODY, undetermined` (`1`), `T2DM (? prediabetic)` (`1`), `T1DM Recent onset` (`1`), `T2D control (gestational diabetes)` (`1`)
- Autoantibody binary flags (`== 1`): `aab_gada` (`45/222`), `aab_ia_2` (`21/222`), `aab_iaa` (`29/222`), `aab_znt8` (`12/222`).
- Completeness: `c_peptide_ng_ml` (`216/222`), `hba1c` (`215/222`), `total_islet_yield_IEQ` (`205/222`), `gsir_si` (`201/222`), `prs_score` (`116/222`), `score_sans_hla` (`116/222`), `proinsulin` (`0/222`).
- `rrid`: 19 donors blank (203/222 populated; verified read-only).
- CyTOF count columns (`[77]–[86]`): 149 donors nonzero, 73 donors all-zero, 0 donors all-blank (verified read-only).

### 1.3 Sheet `aab_lookup` — Exact Cutoffs and Denominator Outliers

| Row | `aab` | `cutoff` | `donor` Level Col | `donor` Flag Col | Observed Denominators (`n=216`) | Outliers |
|---:|---|---:|---|---|---|---|
| R2 | `GADA-65` | `20` | `aab_gada_level` | `aab_gada` | `/20` (216) | None |
| R3 | `IA-2` | `5` | `aab_ia_2_level` | `aab_ia_2` | `/5` (216) | None |
| R4 | `Insulin AAB` | `0.01` | `aab_iaa_level` | `aab_iaa` | `/0.010` (175), `/0.01` (40), `/0.001` (1) | **`masked donor`**: `value/0.001`, flag `0` |
| R5 | `ZnT8` | `0.02` | `aab_znt8_level` | `aab_znt8` | `/0.020` (172), `/0.02` (43), `/0.010` (1) | **`masked donor`**: `value/0.010`, flag `0` |

### 1.4 Sheet `hla` — Typing Breakdown

- Columns: `donor_ID`, `class`, `locus`, `assay_type`, `source_org`, `allele_1`, `allele_2`.
- `class`: `2` (`2,473`), `1` (`1,459`).
- `assay_type`: `RT-PCR` (`2,695`), `NGS` (`1,224`), `SSO` (`13`).
- `source_org`: `OPO` (`2,697`), `UPENN` (`1,235`).
- Common loci: `A`/`B`/`C` (`341` each), `DQA1`/`DQB1` (`326` each), `DPB1` (`323`), `DR` (`216`), `Bw4`/`Bw6` (`213` each), `DR51`/`DR53` (`211` each), `DPA1`/`DR52` (`210` each), `DRB1` (`123`), `DRB3` (`103`), `DRB4` (`99`), `DRB5` (`84`).
- Inconsistent locus strings: `DQB`, `DQA`, `DPB`, `Bw`, `DPB Ambiguity`, `DRW`, `DPA`.

### 1.5 Sheet `confirmatory_results`

- Columns: `donor_ID`, `aab`, `results`.
- Contains 4 rows per donor (`GADA-65`, `IA-2`, `Insulin AAB`, `ZnT8`) across `215` donors (`860` rows).
- `results` stores numeric assay values rounded to 2 decimal places (not binary `0/1` flags). Compare against the numeric numerator of `donor.aab_*_level` with tolerance `0.0051` (`scripts/audit_clinical_labels.py --confirmatory-tol 0.0051`).

### 1.6 Secondary Clinical Sheets — Notable Data Quality Notes

- `family_medical_history`: `Diabetes` (`126`), `CAD` (`76`), `Auto immune disease` (`24`), `Others` (`1`).
- `infectious_disease_serology`: 10 variant result strings (`Non-Reactive`, `Negative`, `Positive`, `Not-Determined`, `Undetected`, `Pending`, etc.).
- `laboratory_panel`: 87 unique `lab_test` strings; units and reference ranges embedded in test names (e.g., `Glucose(65-150 mg/dL)`).
- `medical_history_medications`: contains typos (`Hyptertension`, `Ceiliac diasease`) and free-text `compliance` values.
- `urinalysis`: `Glucose` (`694`), `Ketones` (`4`); `measure_num` `1–11`.

---

## 2. `PancDB_Donors.xlsx` (inside `PancDB_metadata.zip`)

- Sheet: `Donors` (`195` data rows, `10` cols; `HPAP-001` to `HPAP-196`, missing `HPAP-170`).
- Exact headers: `DonorID`, `RRID#`, `SampleSex`, `SampleAge`, `SampleEthnicity`, `DiseaseStatus`, `Award`, `TissueSource`, `CultureStartDate`, `CultureHarvestDate`.
- `DiseaseStatus` values documented in `README.xlsx` (`Annotations`):
  - `NO HX DIAB`: No history of diabetes (regardless of AAb status).
  - `T1DM`: Type 1 diabetes mellitus.
  - `T2DM`: Type 2 diabetes mellitus.
- `Award`: `U01-DK-123594` (`90`), `UC4 DK112217` (`56`), `UC4-DK112217` (`48`).
- `TissueSource`: `nPod` (`111`), `UPenn` (`81`), `Penn` (`2`).
- `RRID#`: populated for `170/195` donors.

---

## 3. `grs_ancestry_04092024.csv` — Exact 50 Columns and Dictionary

- Source URL: `https://raw.githubusercontent.com/faryabiLab/hpap-public/master/genetic-risk-score/grs_ancestry_04092024.csv`
- Dictionary URL: `https://raw.githubusercontent.com/faryabiLab/hpap-public/master/genetic-risk-score/Data_Dictionary_TGD_GRS.pdf`
- Rows: `156` donors. Snapshot date: `2024-04-09` (predates V4.0.0 updates and donors `HPAP-157` to `HPAP-219`).
- Pipeline label: "TGD Lab Pipeline" (exact CLI versions and scripts are not published in `faryabiLab/hpap-public`). dbGaP separately runs GRAF-pop for ancestry inference (`phs002465`).

### 3.1 Exact 50 Columns (in File Order)

| Index | Column Group | Exact Column Names |
|---|---|---|
| 0–5 | Identifiers & Labels | `IID` (no hyphen, e.g., `HPAP001`), `race`, `diagnosis`, `Source`, `SuperPopulationClass`, `PopulationClass` |
| 6–10 | Superpopulation Probabilities (5) | `1_AFR`, `1_AMR`, `1_EAS`, `1_EUR`, `1_SAS` |
| 11–36 | 1000G Subpopulation Probabilities (26) | `2_ACB`, `2_ASW`, `2_BEB`, `2_CDX`, `2_CEU`, `2_CHB`, `2_CHS`, `2_CLM`, `2_ESN`, `2_FIN`, `2_GBR`, `2_GIH`, `2_GWD`, `2_IBS`, `2_ITU`, `2_JPT`, `2_KHV`, `2_LWK`, `2_MSL`, `2_MXL`, `2_PEL`, `2_PJL`, `2_PUR`, `2_STU`, `2_TSI`, `2_YRI` |
| 37–41 | T1D-GRS2 Components (67 SNPs) | `HLA DR/DQ`, `HLA Class 1`, `HLA Class 2`, `Non-HLA`, `T1D-GRS` |
| 42–47 | T2D-GRS (338 signals) + 5 Partitioned Scores | `BETA_CELL`, `PROINSULIN`, `OBESITY`, `LIPODYSTROPHY`, `LIVER_LIPID`, `T2D-GRS` |
| 48–49 | Scaled Scores | `T1D-GRS_norm`, `T2D-GRS_norm` *(dictionary describes `T1D-GRS%` / `T2D-GRS%` cohort centiles; CSV contains cohort-internal min-max scaled `_norm` columns)* |

### 3.2 Cohort Breakdown (`n=156`)

- `Source`: `WGS` (`116`), `Array` (`17`), empty (`23`).
- `SuperPopulationClass`: `EUR` (`91`, `58.3%`), `AMR` (`34`), `AFR` (`28`), `EAS` (`3`) → `41.7%` non-EUR (`65/156`).
- `diagnosis` (stale pre-V4.0.0 snapshot):
  - `No Diabetes` (`81`), `T2DM` (`35`), `T1DM` (`30`), `T1DM (recent DKA)` (`3`), `T2DM Gastric bypass` (`2`)
  - `T2DM LADA?` (`1`), `T2DM polycystic ovaries` (`1`), `Recent T1DM Unsuspected` (`1`), `T1DM or MODY, undetermined` (`1`), `T2DM (? prediabetic)` (`1`)

---

## 4. V4.0.0 Diagnosis Reclassification Table (`2025-08-18`)

| Donor ID | Pre-V4.0.0 | Post-V4.0.0 | `Donor_Summary_222.xlsx` Observed Value |
|---|---|---|---|
| `HPAP-010` | `T2DM LADA?` | `T1DM` | `T1DM` |
| `HPAP-069` | `No Diabetes` | `T2DM` | `T2DM` |
| `HPAP-141` | `No Diabetes` | `T1DM` | `T1DM` |
| `HPAP-157` | `No Diabetes` | `T2DM` | `T2DM` |
| `HPAP-181` | `T2DM` | `No Diabetes` | `T2D control` |

---

## 5. Key Release Milestones & Caveats

| Version | Date | Relevant Clinical / Genetic Impact |
|---|---|---|
| `V2.0.1` | `2021-09-15` | Mandatory RRID donor citations instituted. |
| `V4.0.0` | `2025-08-18` | 5 donor diagnoses reclassified (`HPAP-010`, `069`, `141`, `157`, `181`); WGS status linked to dbGaP (`phs002465.v2.p1`; `v1.p1` appears in older release notes). |
| `V4.0.1` | `2025-12-10` | Donors up to `HPAP-196` live. |
| `V4.1.1` | `2026-11-17` | Donors up to `HPAP-219` live (`221` accepted; ~14-day clinical lag post-acceptance). |

Additional caveats:
- `Donor_Summary_222.xlsx` `prs_score` and `score_sans_hla` (`116/222` populated) are distinct from `grs_ancestry_04092024.csv` columns. Do not pool them.
- `grs_ancestry_04092024.csv` `_norm` scores are min-max scaled within the `n=156` file, not against an external reference cohort.
- EUR GWAS weights transfer unevenly to `AMR`/`AFR`/`EAS` donors (`41.7%` of `grs_ancestry_04092024.csv`).
- CyTOF endocrine cell counting started from `HPAP-035` onwards (`PancDB_CyTOF_metadata_2022-11-27.xlsx`); missing CyTOF counts in `Donor_Summary_222.xlsx` are encoded as `0` (`73` donors).
- Local PDF `1-s2.0-S1550413122005009-main.pdf` is Olaniru et al. (2023), *Cell Metabolism* 35:184–199, DOI `10.1016/j.cmet.2022.11.009` (fetal 8–20 PCW overall; GEO `GSE197064`/`GSE197317`: 12–20 PCW) — **not** an HPAP/PANC-DB paper.

---

## 6. Verified URLs, Access Status, and DOIs

### Portal, Data, and Repositories
- PANC-DB Analysis (Imperva Incapsula JS gate on automated HTTP): `https://hpap.pmacs.upenn.edu/analysis`
- PANC-DB Donor Explore: `https://hpap.pmacs.upenn.edu/explore/donor?by_donor`
- PANC-DB Data Status: `https://hpap.pmacs.upenn.edu/explore/download?dataStatus`
- PANC-DB Registration (login required for raw downloads): `https://hpap.pmacs.upenn.edu/explore/register`
- Private repos (HTTP 404): `https://api.github.com/repos/faryabiLab/hpap`, `https://api.github.com/repos/faryabiLab/hpap-hub`
- Public front-end asset mirror (HTTP 200): `faryabiLab/hpap-public`
- GRS CSV: `https://raw.githubusercontent.com/faryabiLab/hpap-public/master/genetic-risk-score/grs_ancestry_04092024.csv`
- GRS Dictionary: `https://raw.githubusercontent.com/faryabiLab/hpap-public/master/genetic-risk-score/Data_Dictionary_TGD_GRS.pdf`
- PanKbase Donor Summary repo: `https://github.com/PanKbase/PanKbase-donor-summary`
- PanKbase Donor Metadata page: `https://pankbase.org/donor-metadata.html`
- dbGaP Controlled-Access Study (`phs002465.v2.p1`): `https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs002465.v2.p1`

### Published Citations and DOIs
- Kaestner et al. (2019), *Diabetes* — HPAP program design: `10.2337/db19-0058`
- Shapira et al. (2022), *Cell Metabolism* 34(12):1906–1913 — HPAP-T2D phenotyping (no DOI listed in inventory)
- Sharp et al. (2019), *Diabetes Care* — T1D-GRS2 (67 SNPs + HLA interaction): `10.2337/dc18-1785`
- Mahajan et al. (2022), *Nature Genetics* — T2D multi-ancestry GWAS (338 signals): `10.1038/s41588-022-01058-3`
- DiCorpo et al. (2022), *Diabetes Care* — T2D partitioned polygenic scores: `10.2337/dc21-1395`
