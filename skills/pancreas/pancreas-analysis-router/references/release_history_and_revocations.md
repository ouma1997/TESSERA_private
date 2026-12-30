# Source Release History, Revocations, and Access Status (HPAP / PANC-DB)

Consolidated from `faryabiLab/hpap-public/history/index.html` (`V1.0.1`–`V4.1.1`), `faryabiLab/hpap-public/README` / `external_data/`, and direct HTTP checks recorded on `2026-12-28`.

## 1. Release Timeline (`V1.0.1`–`V4.1.1`)

| Version | Date | Live Donors (Accepted) | Key Data, Policy, QC, or Revocation Impact |
|---|---|---|---|
| `V4.1.1` | 2026-11-17 | Up to `HPAP-219` (`221`) | +33 bulk RNA-seq FASTQs (16 donors); +30 Immune scMultiome FASTQs (3 donors); +49 ONT `5hmC`/`5mC`/`5hmC+5mC` bigWig tracks on Genome Browser. |
| `V4.0.1` | 2025-12-10 | Up to `HPAP-196` (`201`) | +136 bulk RNA-seq FASTQs (52 donors); TCR-seq metadata/data update. |
| `V4.0.0` | 2025-08-18 | Up to `HPAP-193` (`195`) | **5 donor clinical diagnoses reclassified** (Section 2); WGS availability added (actual files on `dbGaP`); CODEX update. |
| `V3.1.3` | 2025-04-15 | Up to `HPAP-187` (`188`) | Added BCR-seq, Immune scMultiome (Spleen/PLN), TEA-seq (Spleen/PLN), Islet snMultiome, CODEX; updated TCR-seq metadata. |
| `V3.1.2` | 2024-05-30 | Up to `HPAP-171` (`176`) | Added Flow/Immune-lineage/Tetramer (`HPAP-149, 151, 154, 155, 156`); added new `methylSeq` (`alpha`/`beta`/`exocrine`, 45 sample entries). |
| `V3.1.1` | 2024-01-04 | Up to `HPAP-161` (`166`) | Added Vanderbilt Perifusion (97 donors), sorted RNA-seq, CODEX, scRNA-seq, CyTOF, IMC, Alberta Patch-seq + Stanford sequencing, CITE-seq, B/T Flow. Noted Patch-seq requires both sites. |
| `V2.1.2` | 2023-05-24 | Up to `HPAP-145` (`152`) | Added CITE-seq (18 donors), scMultiome, TEA-seq, TCR-seq, RNA-seq; updated Ca²⁺, OCR, UPenn Perifusion, Patch-seq metadata. |
| `V2.1.1` | 2022-06-15 | Up to `HPAP-120` (`126`) | **Raw-FASTQ-only policy shift**: archived legacy CellRanger scATAC-seq (27 donors) and scRNA-seq (34 donors); **replaced incorrect `HPAP-093` scRNA-seq FASTQs**; added scATAC/scRNA FASTQs, TCR-seq, Patch-seq metadata. |
| `V2.1.0` | 2022-01-10 | Up to `HPAP-107` (`111`) | **`MuSiC` deconvolution QC revocations** (`beta < 70%`, `alpha < 85%`): deleted 14 bulk RNA-seq / ATAC-seq / WGBS entries (Section 3); added scRNA-seq and bulk ATAC-seq. |
| `V2.0.1` | 2021-09-15 | Up to `HPAP-102` (`104`) | **Mandatory RRID citations** (up to `HPAP-093` in `PancDB_Donors.xlsx`); **revoked low-quality beta fraction** bulk RNA-seq (14 donors) and WGBS (13 donors) (Section 4); added Stanford T2D scRNA/ATAC/RNA/Patch-seq and CyTOF. |
| `V2.0.0` | 2021-07-09 | Up to `HPAP-095` (`100`) | Added SOP links to `README.xlsx` `Data_Path`; added RNA-seq counts, Patch-seq (patching), Ca²⁺ imaging, WGBS. |
| `V1.1.1` | 2021-04-15 | Up to `HPAP-087` (`91`) | Noted **14 missing bulk ATAC-seq fractions** due to limited material (Section 6); added UPenn Perifusion, OCR, IMC metadata. |
| `V1.1.0` | 2021-01-29 | (batch release) | Added scATAC-seq, WGBS, Sort-data, CyTOF metadata; **removed old WGBS data**. |
| `V1.0.3` | 2020-11-19 | (batch release) | Initial Flow Cytometry (Immune-lineage, B, T) and Tetramer metadata. |
| `V1.0.2` | 2020-09-21 / 09-26 | (batch release) | **Permanently removed Treg study folders**; **removed low-quality `HPAP-028` 10x scRNA-seq**; added/updated `HPAP-020, 021, 027, 029, 034` scRNA-seq FASTQs (replaced old `HPAP-020.*73876.*L005`). |
| `V1.0.1` | 2020-08-14 | (batch release) | **Removed outdated bulk RNA-seq read count files**. |

Legacy removed/archived datasets are indexed at `https://pub-data.faryabilab.com/hpap-history/` (`HTTP 200`, public directory listing).

## 2. `V4.0.0` Reclassified Clinical Diagnoses (`2025-08-18`)

Always override pre-2025 snapshots (including `grs_ancestry_04092024.csv` and older published metadata) with the updated diagnoses below.

| Donor ID | Old Diagnosis | New Diagnosis |
|---|---|---|
| `HPAP-010` | `T2DM LADA?` | `T1DM` |
| `HPAP-069` | `No Diabetes` | `T2DM` |
| `HPAP-141` | `No Diabetes` | `T1DM` |
| `HPAP-157` | `No Diabetes` | `T2DM` |
| `HPAP-181` | `T2DM` | `No Diabetes` |

## 3. `V2.1.0` `MuSiC` Deconvolution QC Revocations (`2022-01-10`)

HPAP applied `MuSiC` deconvolution to sorted bulk endocrine/exocrine samples.

- **Failure thresholds** (verbatim from `history/index.html`):
  - Beta samples: beta deconvolution percentage **`< 70%`** → failed (removed).
  - Alpha samples: alpha deconvolution percentage **`< 85%`** → failed (removed).
- **Deleted sample-assay entries (14 total):**

| Donor ID | Cell Fraction | Assay Revoked | Source Note |
|---|---|---|---|
| `HPAP-002` | `alpha` | `mRNAseq` | Failed `MuSiC` QC |
| `HPAP-003` | `beta` | `ATACseq` | Failed `MuSiC` QC |
| `HPAP-006` | `beta` | `ATACseq` | Failed `MuSiC` QC |
| `HPAP-007` | `beta` | `ATACseq` | Failed `MuSiC` QC |
| `HPAP-011` | `alpha` | `WGBS` | Failed `MuSiC` QC |
| `HPAP-011` | `alpha` | `mRNAseq` | Failed `MuSiC` QC |
| `HPAP-013` | `beta` | `ATACseq` | Failed `MuSiC` QC |
| `HPAP-015` | `alpha` | `WGBS` | Failed `MuSiC` QC |
| `HPAP-026` | `beta` | `mRNAseq` | Failed `MuSiC` QC |
| `HPAP-026` | `beta` | `WGBS` | Source HTML spells `HPAp-026` |
| `HPAP-029` | `beta` | `mRNAseq` | Failed `MuSiC` QC |
| `HPAP-029` | `beta` | `WGBS` | Failed `MuSiC` QC |
| `HPAP-036` | `alpha` | `WGBS` | Failed `MuSiC` QC |
| `HPAP-055` | `alpha` | `WGBS` | Failed `MuSiC` QC |

## 4. `V2.0.1` Low-Quality Beta Fraction Revocations (`2021-09-15`)

Removed for **beta cells only** due to low-quality beta cell fraction:

- **Bulk RNA-seq (`mRNAseq`, 14 donors):** `HPAP-001`, `HPAP-003`, `HPAP-004`, `HPAP-005`, `HPAP-006`, `HPAP-007`, `HPAP-008`, `HPAP-009`, `HPAP-010`, `HPAP-011`, `HPAP-012`, `HPAP-013`, `HPAP-014`, `HPAP-017`.
- **WGBS (13 donors):** `HPAP-002`, `HPAP-003`, `HPAP-004`, `HPAP-005`, `HPAP-006`, `HPAP-008`, `HPAP-009`, `HPAP-011`, `HPAP-012`, `HPAP-013`, `HPAP-014`, `HPAP-015`, `HPAP-017`.

*(Some beta/alpha/exocrine `methylSeq` and sorted RNA-seq datasets were subsequently re-added in `V3.1.1` and `V3.1.2`; verify active status against the current portal release before excluding.)*

## 5. `V2.1.1` Raw-FASTQ-Only Shift and Archived CellRanger Outputs (`2022-06-15`)

- Policy change: PANC-DB hosts **raw FASTQ files only** for genomic assays going forward.
- **Removed incorrect scRNA-seq FASTQs:** `HPAP-093` (old incorrect files deleted; verify replacement FASTQs are used).
- **Archived scATAC-seq CellRanger outputs (27 donors):** `HPAP-035`, `036`, `039`, `040`, `042`, `043`, `044`, `045`, `047`, `049`, `050`, `051`, `052`, `053`, `054`, `055`, `056`, `057`, `058`, `059`, `061`, `062`, `063`, `064`, `066`, `067`, `069`.
- **Archived scRNA-seq CellRanger outputs (34 donors):** `HPAP-019`, `020`, `021`, `022`, `023`, `024`, `026`, `027`, `028`, `029`, `032`, `034`, `035`, `036`, `037`, `038`, `039`, `040`, `042`, `043`, `044`, `045`, `047`, `049`, `050`, `051`, `052`, `053`, `054`, `055`, `056`, `057`, `058`, `059`.

## 6. Other Notable Removals, Gaps, and Non-HPAP Files

- **Treg studies (`V1.0.2`, `2020-09-21`):** folders permanently removed; no Treg studies performed going forward.
- **`HPAP-028` 10x scRNA-seq (`V1.0.2`, `2020-09-21`):** low-quality dataset removed.
- **`HPAP-020` scRNA-seq FASTQs (`V1.0.2`, `2020-09-26`):** old `HPAP-020.*73876.*L005` files replaced with updated FASTQs.
- **`V1.0.1` (`2020-08-14`):** outdated bulk RNA-seq read count files removed.
- **`V1.1.0` (`2021-01-29`):** old WGBS files removed and replaced.
- **`V1.1.1` (`2021-04-15`) missing bulk ATAC-seq due to limited material (14 sample fractions):** `HPAP-035` (`acinar`, `alpha`, `beta`), `HPAP-038` (`acinar`, `alpha`, `beta`), `HPAP-045` (`alpha`, `beta`), `HPAP-049` (`alpha`, `beta`), `HPAP-051` (`acinar`), `HPAP-056` (`alpha`), `HPAP-057` (`alpha`), `HPAP-062` (`beta`).
- **Missing donor ID:** `HPAP-170` is absent from both `PancDB_Donors.xlsx` and `Donor_Summary_222.xlsx`.
- **Non-HPAP local PDF:** `1-s2.0-S1550413122005009-main.pdf` is Olaniru et al. (2023), *Cell Metabolism* 35:184–199, DOI `10.1016/j.cmet.2022.11.009` (fetal 8–20 PCW overall; GEO `GSE197064`/`GSE197317`: 12–20 PCW; **not** HPAP).

## 7. Blocked, Auth-Gated, TLS-Broken, and Staging URLs

No access control, login, or bot check was bypassed.

| URL / Resource | Observed Status (`2026-12-28`) | Notes |
|---|---|---|
| `https://hpap.pmacs.upenn.edu/analysis` | Blocked by Imperva Incapsula JS gate (`HTTP/2 200`, `212 B`) | Anti-bot stub (`/_Incapsula_Resource?...`, cookies `visid_incap_2853655` / `incap_ses_806_2853655`). |
| `https://hpap.pmacs.upenn.edu/explore/workflow` | Blocked by Imperva Incapsula JS gate (`212 B`) | Identical stub. |
| `https://hpap.pmacs.upenn.edu/robots.txt` | Blocked by Imperva Incapsula JS gate (`212 B`) | Identical stub. |
| `https://api.github.com/repos/faryabiLab/hpap` | `HTTP 404` | Private/unavailable React/Node portal source. |
| `https://api.github.com/repos/faryabiLab/hpap-hub` | `HTTP 404` | Private/unavailable internal documentation hub. |
| `https://faryabi16.pmacs.upenn.edu/wugb/` | TLS error (`CERTIFICATE_VERIFY_FAILED`) | Hostname mismatch; referenced by `external_data/2025-12-09-manduchi.json`. |
| `https://pub-data.faryabilab.com/wugb/accessories/` | `HTTP 404` | Directory root unavailable; `2026-12-01-manduchi.json` references `.bw` URLs under `pub-data.faryabilab.com/wugb/manduchi/2026-12-01/`. |
| `https://hpap-test.pmacs.upenn.edu/explore/workflow/islet-molecular-phenotyping-studies?protocol=9` | Staging hostname in `README.xlsx` | `Data_Path` R27 (`Stanford_ATAC-seq`) lists `hpap-test` rather than production hostname. |
| `https://hpap.pmacs.upenn.edu/explore/register` | Login required | Portal registration/auth required for raw assay downloads. |
| `https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs002465.v2.p1` | Controlled access (`dbGaP`) | Human WGS/WES raw reads require dbGaP approval (`v1.p1` in older notes). |
| `https://pub-data.faryabilab.com/` and `/hpap-history/` | `HTTP 200` (public) | Accessible legacy archive index. |
| `https://api.github.com/repos/faryabiLab/hpap-public` | `HTTP 200` (public) | Primary public source (`5,459` files; pushed `2026-12-22`). |
