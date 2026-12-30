---
name: pancreas-clinical-and-genetics
description: Harmonize, audit, and stratify HPAP/PANC-DB donor clinical metadata, autoantibody (AAb) staging, V4.0.0 diagnosis reclassifications, HLA typing, genetic risk scores (T1D-GRS2, T2D-GRS, partitioned scores), genetic ancestry, CyTOF zero-encoded missing counts, RRID citations, and dbGaP phs002465.v2.p1 boundaries. Use this skill whenever working with `Donor_Summary_222.xlsx`, `PancDB_Donors.xlsx`, `grs_ancestry_04092024.csv`, `aab_lookup`, `hla`, `confirmatory_results`, HPAP cohort labels (`ND`, `T1D control`, `T2D control`, `AAb+`, `T1DM`, `T2DM`), cross-assay donor joins, or genetic risk and ancestry covariates in pancreas studies—even if the user only mentions "HPAP donor table", "AAb+ staging", "GRS", "HLA", or "disease covariates".
---

# Pancreas Clinical Metadata and Genetics

Use this skill to harmonize HPAP/PANC-DB clinical tables, audit autoantibody and diagnosis labels, integrate HLA and GRS/ancestry tables, and enforce citation and controlled-access boundaries.

Read [references/schema_and_cutoffs.md](references/schema_and_cutoffs.md) for exact column lists, lookup tables, V4.0.0 reclassification records, cohort counts, and verified URLs/DOIs.

Read [references/community_literature_and_datasets.md](references/community_literature_and_datasets.md) for verified community genetics/staging benchmarks, errata, and external replication cohorts.

Run [scripts/audit_clinical_labels.py](scripts/audit_clinical_labels.py) before any downstream grouping, differential expression, or physiology modeling.

## Hard Boundaries

1. **Controlled-access genomic data (dbGaP `phs002465.v2.p1`)**: Raw WGS and WES reads reside on dbGaP under controlled access. PANC-DB shows availability status only. Keep any local controlled-access files strictly local; do not upload, publish, or share individual-level genotypes or raw reads.
2. **Access controls**: Never bypass PANC-DB login (`/explore/register`), dbGaP authorization, or the Imperva Incapsula JS gate on `hpap.pmacs.upenn.edu`. Use public mirrors (`faryabiLab/hpap-public`) or user-provided local exports.
3. **Mandatory RRID citations**: Starting with release V2.0.1 (`2021-09-15`), cite donor RRIDs (`rrid` / `RRID#`) in manuscripts and public outputs. Flag donors with missing RRIDs before publication.
4. **Read-only source data**: Never modify files under `00.dataset/` or legacy metadata exports. Write derived tables and audit reports to a separate analysis directory.
5. **No invented metadata**: Never fill missing `proinsulin`, `prs_score`, `Source`, `rrid`, or GRS columns with guessed values. Leave missing values explicit (`NA`).

## Step 1: Parse and Harmonize Donor Tables

1. **Choose the XML parser carefully**: Under Python 3.13, `xml.etree.ElementTree.iterparse` with `elem.clear()` caused heap errors / SIGSEGV on large HPAP workbooks. Parse `.xlsx` files with stdlib `zipfile` + `xml.parsers.expat` (as implemented in `scripts/audit_clinical_labels.py`), or use verified exported CSVs.
2. **Load authoritative donor snapshots**:
   - Local clinical master: `Donor_Summary_222.xlsx` (14 sheets; `donor` has 222 rows and 89 columns; spans `HPAP-001` to `HPAP-223`, missing `HPAP-170`).
   - Metadata archive donor table: `PancDB_Donors.xlsx` in `PancDB_metadata.zip` (195 rows, 10 columns; spans `HPAP-001` to `HPAP-196`, missing `HPAP-170`; `RRID#` populated for 170/195 donors).
   - Portal release reference: V4.1.1 (`2026-11-17`) lists donors up to `HPAP-219` live on PANC-DB (`221` accepted, awaiting clinical finalization for the remainder; typical lag ~14 days post-acceptance).
   - Companion viewer: `PanKbase/PanKbase-donor-summary` (`https://pankbase.org/donor-metadata.html`).
3. **Normalize donor ID join keys**:
   - `Donor_Summary_222.xlsx` and `PancDB_Donors.xlsx` use hyphenated IDs (`HPAP-001`).
   - `grs_ancestry_04092024.csv` (`IID`) and several assay tables (e.g., `PancDB_CITE-seq_metadata_2023-12-22.xlsx`) omit the hyphen (`HPAP001`).
   - Map every join key to canonical `HPAP-NNN` before merging. Preserve the original ID column for traceability.
4. **Expect `HPAP-170` to be absent**: Both `Donor_Summary_222.xlsx` and `PancDB_Donors.xlsx` skip `HPAP-170`. Treat it as a known numbering gap, not a silent join failure.
5. **Check field completeness**:
   - In `Donor_Summary_222.xlsx`, `c_peptide_ng_ml` is populated for 216/222, `hba1c` for 215/222, `total_islet_yield_IEQ` for 205/222, `gsir_si` for 201/222, `prs_score` and `score_sans_hla` for 116/222, and `proinsulin` for **0/222**.
   - Check `allocation_via` (`nPOD` vs `UPENN`), `dbd`/`dcd`, `sex`, `age_years`, `bmi`, `race`, `hba1c`, `cold_ischemia_time_DDHHMMSS`, `total_islet_yield_IEQ`, and `islet_viability_percent` as potential confounders.

## Step 2: Apply and Verify V4.0.0 Diagnosis Reclassifications

Release V4.0.0 (`2025-08-18`) reclassified five donor diagnoses. Always check older tables (including `grs_ancestry_04092024.csv`, snapshot date `2024-04-09`, and pre-V4.0.0 metadata sheets) against these updates:

| Donor | Pre-V4.0.0 Diagnosis | Post-V4.0.0 Diagnosis |
|---|---|---|
| `HPAP-010` | `T2DM LADA?` | `T1DM` |
| `HPAP-069` | `No Diabetes` | `T2DM` |
| `HPAP-141` | `No Diabetes` | `T1DM` |
| `HPAP-157` | `No Diabetes` | `T2DM` |
| `HPAP-181` | `T2DM` | `No Diabetes` |

1. Verify all five IDs after joining any external snapshot or publication metadata.
2. Flag any dataset or manuscript table dated before `2025-08-18` that retains pre-V4.0.0 labels.
3. Keep subtype strings visible (`T1DM (recent DKA)`, `T1DM Recent onset`, `Recent T1DM Unsuspected`, `T1DM or MODY, undetermined`, `T2DM Gastric bypass`, `T2DM polycystic ovaries`, `T2DM (? prediabetic)`, `T2D control (gestational diabetes)`). Do not collapse ambiguous cases (e.g., `T1DM or MODY, undetermined`, `T2D control (gestational diabetes)`) into primary groups without documenting the rule.

## Step 3: Stage Autoantibodies (`AAb+`) and Control Groups Using `aab_lookup`

1. **Apply exact `aab_lookup` cutoffs** from `Donor_Summary_222.xlsx`:
   - `GADA-65` (`aab_gada_level`, `aab_gada`): cutoff **`20`** (positive if value `>= 20`).
   - `IA-2` (`aab_ia_2_level`, `aab_ia_2`): cutoff **`5`** (positive if value `>= 5`).
   - `Insulin AAB` (`aab_iaa_level`, `aab_iaa`): cutoff **`0.01`** (positive if value `>= 0.01`).
   - `ZnT8` (`aab_znt8_level`, `aab_znt8`): cutoff **`0.02`** (positive if value `>= 0.02`).
2. **Parse `value/cutoff` strings and audit denominators**:
   - Split `aab_*_level` on `/` into numeric numerator and denominator.
   - Compare every denominator against `aab_lookup`. Known outliers in `Donor_Summary_222.xlsx`:
     - `masked donor`: `aab_iaa_level = value/0.001` (denominator `0.001` instead of `0.01`; flag `0`).
     - `masked donor`: `aab_znt8_level = value/0.010` (denominator `0.010` instead of `0.02`; flag `0`).
   - Verify binary `aab_*` flags agree with `numerator >= aab_lookup_cutoff`. Do not trust the embedded denominator blindly.
3. **Separate `T1D control`, `T2D control`, and `AAb+` donors**:
   - In `Donor_Summary_222.xlsx`, `T1D control` (`n=62`) and `T2D control` (`n=47`) include autoantibody-positive donors.
   - In `PancDB_Donors.xlsx`, `DiseaseStatus = NO HX DIAB` means no history of diabetes **regardless of AAb status**.
   - Never treat all `T1D control`, `T2D control`, or `NO HX DIAB` donors as AAb-negative `ND`.
   - Derive explicit analytic stage labels using all four binary AAb flags:
     - `ND` (AAb-negative control): control diagnosis and `n_aab_pos == 0`.
     - `AAb+ (single)`: control diagnosis and `n_aab_pos == 1` (check both `T1D control` and `T2D control`).
     - `AAb+ (multiple)`: control diagnosis and `n_aab_pos >= 2`.
     - Retain `T1DM` / `T2DM` diagnosis alongside `n_aab_pos` (do not reclassify `T2DM` with `n_aab_pos == 1` as `AAb+` control without explicit study justification).
   - Keep `T1D control` and `T2D control` distinct when matching age/BMI distributions; report which control group was used.
4. **Cross-check `confirmatory_results` numerically**:
   - The `confirmatory_results` sheet stores numeric assay results (`860` rows, `215` donors, 4 rows per donor), **not** binary `0/1` flags.
   - Compare `confirmatory_results.results` against the parsed numerator of `donor.aab_*_level`, not against binary `donor.aab_*` flags (a titer of `1` for GADA-65 or IA-2 is negative). Values in `confirmatory_results` are rounded to 2 decimal places; use a tolerance of `0.0051` to separate rounding differences from true numeric discrepancies.

## Step 4: Audit CyTOF Counts for Zero-Encoded Missingness

1. Inspect the 10 CyTOF cell count columns on sheet `donor`:
   `alpha_cell_count`, `beta_cell_count`, `delta_cell_count`, `epsilon_cell_count`, `pp_cell_count`, `b_cell_count`, `macrophage_count`, `NK_cell_count`, `t_cell_count`, `total_immune_cells`.
2. Flag every donor where all 10 columns are `0` (and none are blank or non-zero). Missing CyTOF data in `Donor_Summary_222.xlsx` are encoded as `0`, not `NA` (verified: 149 nonzero, 73 all-zero, 0 all-blank).
3. Recode all-zero rows to `NA` before computing cell-type proportions, correlations, or regression summaries.
4. Note from `PancDB_CyTOF_metadata_2022-11-27.xlsx`: endocrine cell counting started from `HPAP-035` onwards, and 5 donors note `"Staining not ideal after gating hence no tSNE"`. Cross-check `File count` (`0` for 33/150 rows) when filtering CyTOF analyses.

## Step 5: Process HLA Typing Fields (`hla` Sheet)

1. Load sheet `hla` (`3,932` rows, `221` unique donors): columns `donor_ID`, `class`, `locus`, `assay_type`, `source_org`, `allele_1`, `allele_2`.
2. **Stratify by `assay_type` and `source_org`** before collapsing alleles:
   - `assay_type`: `RT-PCR` (`2,695`), `NGS` (`1,224`), `SSO` (`13`).
   - `source_org`: `OPO` (`2,697`), `UPENN` (`1,235`).
   - Prefer `UPENN` `NGS` (higher-resolution 4-digit/two-field calls, e.g., `02:01`) over lower-resolution `OPO` `RT-PCR`/`SSO` calls (e.g., `2`, `3`) when both exist for the same donor and locus.
3. **Standardize inconsistent locus labels**: Canonical loci include `A`, `B`, `C`, `DQA1`, `DQB1`, `DPA1`, `DPB1`, `DR`, `DRB1`, `DRB3`, `DRB4`, `DRB5`, `Bw4`, `Bw6`, `DR51`, `DR52`, `DR53`. Map or flag variant labels: `DQB`, `DQA`, `DPB`, `Bw`, `DPB Ambiguity`, `DRW`, `DPA`.
4. Never mix 2-digit serologic/RT-PCR strings and 4-digit NGS allele strings in the same haplotype-level comparison without explicit field truncation or imputation.

## Step 6: Use GRS and Ancestry Tables Safely

Use `grs_ancestry_04092024.csv` (`faryabiLab/hpap-public/genetic-risk-score/`, `n=156`) with `Data_Dictionary_TGD_GRS.pdf` (TGD Lab Pipeline; exact CLI scripts/versions are not publicly released). See [references/schema_and_cutoffs.md](references/schema_and_cutoffs.md) for all 50 exact columns.

1. **T1D-GRS2 (67 SNPs + HLA interaction; Sharp et al., *Diabetes Care* 2019, `10.2337/dc18-1785`)**:
   - Components: `HLA DR/DQ` (interaction model), `HLA Class 1`, `HLA Class 2` (excluding DR/DQ haplotypes), `Non-HLA`, and total `T1D-GRS`.
   - Do not add `HLA DR/DQ`, `HLA Class 1`, `HLA Class 2`, and `Non-HLA` blindly without verifying the exact sum against `T1D-GRS`.
2. **T2D-GRS (338 multi-ancestry signals; Mahajan et al., *Nature Genetics* 2022, `10.1038/s41588-022-01058-3`) and 5 partitioned polygenic scores (DiCorpo et al., *Diabetes Care* 2022, `10.2337/dc21-1395`)**:
   - Total: `T2D-GRS`.
   - Partitioned scores: `BETA_CELL`, `PROINSULIN`, `OBESITY`, `LIPODYSTROPHY`, `LIVER_LIPID`.
3. **Do not conflate `Donor_Summary_222.xlsx` PRS columns with `grs_ancestry_04092024.csv`**:
   - `Donor_Summary_222.xlsx` contains `prs_score` and `score_sans_hla` (`116/222` donors populated, small float scale) without a published TGD-style component breakdown in local inventories. Keep them clearly labeled by source file; do not pool them with `T1D-GRS` or `T2D-GRS`.
4. **Normalize and interpret scaled GRS columns cautiously**:
   - `Data_Dictionary_TGD_GRS.pdf` defines `T1D-GRS%` / `T2D-GRS%` as cohort centiles.
   - The actual CSV contains `T1D-GRS_norm` / `T2D-GRS_norm`, which are min-max scaled **within the 156-donor CSV cohort**, not against an external reference population.
   - Recompute ranks/quantiles only within your defined analytic subset if reporting cohort-relative position, and label them as cohort-internal.
5. **Account for ancestry probabilities and EUR transferability**:
   - Use 5 superpopulation probabilities (`1_AFR`, `1_AMR`, `1_EAS`, `1_EUR`, `1_SAS`) and 26 1000 Genomes subpopulation probabilities (`2_ACB`–`2_YRI`), plus `SuperPopulationClass` (`EUR: 91`, `AMR: 34`, `AFR: 28`, `EAS: 3`) and `PopulationClass`.
   - Note that dbGaP separately runs GRAF-pop for ancestry inference (`phs002465`). Do not mix GRAF-pop labels and TGD 1000G probabilities without documenting the source.
   - **Transferability caveat**: `41.7%` of donors in `grs_ancestry_04092024.csv` are non-EUR (`65/156`). Polygenic weights derived predominantly from EUR GWAS transfer unevenly to `AMR`, `AFR`, and `EAS` donors. Stratify or adjust for continuous ancestry probabilities (`1_AFR`, `1_AMR`, `1_EAS`, `1_EUR`, `1_SAS`) and report EUR-only sensitivity checks when sample size permits.
6. **Check mixed genotyping `Source` and snapshot lag**:
   - `grs_ancestry_04092024.csv` mixes `WGS` (`n=116`), `Array` (`n=17`), and blank `Source` (`n=23`). Include `Source` in QC summaries and sensitivity checks.
   - The CSV snapshot date (`2024-04-09`) predates V4.0.0 diagnosis reclassifications and newer donors (`HPAP-157` to `HPAP-219`). Always join GRS values to the latest harmonized clinical table, not to the stale `diagnosis` column inside the GRS CSV.

## Step 7: Distinguish Official HPAP Outputs from Community Benchmarks and External Cohorts

Keep HPAP/PANC-DB official pipeline outputs separate from newer community scores and external cohorts when interpreting labels, staging, or GRS weights. Full citations, DOIs, PMIDs, donor counts, and HTTP/access statuses appear in [references/community_literature_and_datasets.md](references/community_literature_and_datasets.md).

1. **T1D genetic risk & HLA context**:
   - *Official PANC-DB CSV (`grs_ancestry_04092024.csv`)*: `T1D-GRS2` (67 SNPs + HLA interaction; Sharp et al., 2019, `PMID:30655379`; supersedes Oram et al., 2016, `PMID:26577414`).
   - *Community fine-mapping & subgroup context*: Chiou et al. (2021, *Nature*, `PMID:34012112`, T1D GWAS + pancreas/PBMC snATAC-seq), Robertson et al. (2021, *Nat Genet*, `PMID:34127860`, 78 T1D regions incl. `BACH2` `rs72928038`), McGrail et al. (2025, `PMID:39626097`, non-DR3/DR4 T1D, `n=12,316`), and Luckett et al. (2025, `PMID:39531505`, `DR3-DQ2` in monogenic autoimmune diabetes relevant to `T1DM or MODY, undetermined`).
2. **T2D genetic risk & partitioned scores**:
   - *Official PANC-DB CSV*: Mahajan et al. (2022, *Nat Genet*, `PMID:35551307`, `338` signals) and DiCorpo et al. (2022, `PMID:35085396`, `5` partitioned polygenic scores).
   - *Newer community benchmarks (not yet in `grs_ancestry_04092024.csv`)*: Suzuki et al. (2024, *Nature*, `PMID:38374256`, `1,289` signals across `611` loci, 8 clusters), Smith et al. (2024, *Nat Med*, `PMID:38443691`, `650` variants × `110` traits → 12 multi-ancestry clusters; **cite author correction `PMID:38760590`**), and foundational bNMF clustering (Udler et al., 2018, `PMID:30240442`).
3. **Cross-ancestry transferability & joint T1D+T2D modeling**:
   - Martin et al. (2019, *Nat Genet*, `PMID:30926966`) documents multi-fold lower EUR-derived PRS accuracy in non-EUR populations (`41.7%` of `grs_ancestry_04092024.csv`).
   - Squires et al. (2026, *Diabetes Care*, `PMID:41543924`) flags population-specific T1D GRS thresholds in African-ancestry cohorts; verify exact AUCs/cutoffs in full text before quoting numbers (EuropePMC abstract is empty).
   - Triolo et al. (2026, *Diabetes*, `PMID:41369591`, TrialNet `n=4,324`) shows `T2D-GRS` modulates C-peptide AUC and T1D progression even in AAb+ cohorts; model `T2D-GRS`, BMI, sex (Chen et al., 2026, `PMID:41866299`), and endocrine cell composition/δ-cell fraction (Evans-Molina et al., 2026, `PMID:42120367`, IIDP `n=299` ND) when relating GRS to islet traits.
4. **Clinical staging & misclassification rationale**:
   - *Official staging reference*: Insel et al. (2015, `PMID:26404926`) defines Stage 1 (`≥2` AAbs + normoglycemia), Stage 2 (`≥2` AAbs + dysglycemia), and Stage 3 (symptomatic T1D). Organ donors lack longitudinal OGTT; single-AAb+ (`GADA+`) falls outside Stage 1–3.
   - *Progression & donor heterogeneity*: Ziegler et al. (2013, `PMID:23780460`, pre-2015 pediatric benchmark), Steck et al. (2026, `PMID:40632818`, TrialNet stage transitions), Sims et al. (2026, `PMID:42684379`, single-AAb+ heterogeneity), Doliba et al. (2022, `PMID:35642629`, HPAP single `GADA+` α-cell defects), Campbell-Thompson et al. (2016, `PMID:26581594`, nPOD insulitis), and Jacobsen et al. (2026, `PMID:42485182`, nPOD misclassification review supporting V4.0.0 reclassifications).
5. **External cohorts & portal access caveats**:
   - Separate canonical HPAP (`PANC-DB`, `dbGaP phs002465.v2.p1`) from high-overlap aggregators (`PanKbase`, `Pancreatlas`), partial-overlap consortia (`IIDP/HIPP` `RRID:SCR_014387`; `HTTP 403` WAF on headless HEAD; `HumanIslets.com`, `n=547`), and independent cohorts (`nPOD`, `Prodo`, `T1DGC` `phs000180`/`phs000911`, `TEDDY` `phs001442` etc., `TrialNet`).
   - Deduplicate donors by RRID before pooling HPAP with `PanKbase`, `IIDP`, `HumanIslets.com`, or `nPOD`.
   - Use `https://t1d.hugeamp.org/` for T1D GWAS summary stats; `https://t1dkp.org/` failed DNS resolution on `2026-12-28`.

## Step 8: Detect Cross-Source Conflicts and Run the Audit Script

Run the bundled stdlib script on `Donor_Summary_222.xlsx` (or exported CSVs) plus any companion tables:

```bash
python3 scripts/audit_clinical_labels.py \
  --input /path/to/Donor_Summary_222.xlsx \
  --pancdb-donors /path/to/PancDB_metadata.zip \
  --grs-csv /path/to/grs_ancestry_04092024.csv \
  --json-out ./clinical_audit.json
```

For exported CSVs instead of `.xlsx`:

```bash
python3 scripts/audit_clinical_labels.py \
  --input ./donor.csv \
  --aab-lookup ./aab_lookup.csv \
  --confirmatory ./confirmatory_results.csv \
  --hla ./hla.csv
```

Verify that the audit covers:
1. Missing donor numbering gaps (expected: `HPAP-170`).
2. V4.0.0 reclassification status for `HPAP-010`, `HPAP-069`, `HPAP-141`, `HPAP-157`, `HPAP-181`.
3. `aab_*_level` denominator outliers, `value >= cutoff` vs binary flag agreement, and numeric `confirmatory_results` vs numerator agreement.
4. `T1D control` and `T2D control` donors carrying `>= 1` positive autoantibody (`AAb+` single vs multiple).
5. All-zero CyTOF count rows requiring recoding to `NA`.
6. Missing `rrid` entries (mandatory citation check) and completeness of `proinsulin`, `prs_score`, `score_sans_hla`.
7. `hla` locus label inconsistencies (`DQB`, `DQA`, `DPB`, `Bw`, `DPB Ambiguity`, `DRW`, `DPA`).
8. Cross-source conflicts (coarse diagnosis, `sex`, `race`, `rrid`) across `Donor_Summary_222.xlsx`, `PancDB_Donors.xlsx`, and `grs_ancestry_04092024.csv` (normalizing `HPAP001` → `HPAP-001` and treating `NO HX DIAB` as compatible with `T1D control`/`T2D control`).

Add `--strict` in CI/automated pipelines to exit with code `1` if flag-vs-cutoff mismatches or unverified pre-V4.0.0 diagnoses occur.

## Step 9: Standard Reporting Checklist

Before handing clinical labels or GRS tables to downstream analyses, confirm:
- Donor release/file version cited (e.g., `Donor_Summary_222.xlsx`, PANC-DB V4.1.1 / `2026-11-17`).
- RRIDs attached for every included donor; missing RRIDs explicitly listed; donors deduplicated by RRID if combined with `PanKbase`, `IIDP`, `HumanIslets.com`, or `nPOD`.
- V4.0.0 reclassifications verified (`HPAP-010/069/141/157/181`).
- `AAb+` staging derived from `aab_lookup` cutoffs with `T1D control` and `T2D control` reported separately, and single-AAb+ kept distinct from multiple-AAb+ (Stage 1–2 consensus).
- Zero-encoded CyTOF count rows converted to `NA`.
- HLA resolution (`NGS` vs `RT-PCR`/`SSO`) and locus normalization documented.
- GRS source (`WGS`/`Array`/blank), snapshot date (`2024-04-09`), cohort-internal `_norm` scaling, official HPAP weights vs newer community scores (`Suzuki 2024`, `Smith 2024` + erratum `PMID:38760590`), and EUR-transferability caveats stated explicitly.
- No dbGaP `phs002465.v2.p1` controlled-access individual-level genomic files exposed or redistributed.
- **Reporting & prompt serialization units**: Pass raw physical units with explicit suffixes (`hba1c_pct`, `c_peptide_ng_ml`, `age_years`, `bmi_kg_m2`, `cold_ischemia_hours`) to LLM prompts and human-readable reports. Keep log-transformed features inside numerical models only; if a transformed value must be shown, suffix the key with `_log` and state the inverse transform explicitly so `ln(HbA1c)` is never read as `%`.
- Do not cite `1-s2.0-S1550413122005009-main.pdf` (Olaniru et al. 2023, fetal 8–20 PCW overall; GEO `GSE197064`/`GSE197317`: 12–20 PCW) as an HPAP/PANC-DB methods paper.
