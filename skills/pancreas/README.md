# Pancreas Multi-Modal Analysis Skills

A suite of 7 reusable agent skills covering all 26 analysis modules identified across `https://hpap.pmacs.upenn.edu/analysis`, `/explore/workflow`, PANC-DB release **V4.1.1 (`2026-11-17`, `HPAP-219` live / `221` accepted)**, official companion repositories, and local `00.dataset/` metadata.

## 1. Access and Source Transparency

- `https://hpap.pmacs.upenn.edu/analysis`, `/explore/workflow`, and `/robots.txt` return an Imperva Incapsula anti-bot JavaScript stub (`HTTP/2 200`, `212 bytes`). No access controls were bypassed.
- `faryabiLab/hpap` and `faryabiLab/hpap-hub` return `HTTP 404` (private or unavailable).
- Methods were reconstructed from public `faryabiLab/hpap-public` (pushed `2026-12-22`), companion repos (`faryabiLab`, `PanKbase`, `Gaulton-Lab`, `zhihuanglab`), and local read-only files under `00.dataset/`.

## 2. Skill Index (7 Skills)

| Skill | Directory | Role | Modules Covered | Scripts | References |
|---|---|---|---|---|---|
| `pancreas-analysis-router` | `pancreas-analysis-router/` | Entrypoint router & universal rules | All 26 modules (dispatch + RRID, ID, privacy, revocations, external dataset registry) | — | `references/release_history_and_revocations.md`, `references/community_dataset_registry.md` |
| `pancreas-clinical-and-genetics` | `pancreas-clinical-and-genetics/` | Modality skill | 1 (Clinical), 2 (GRS & Ancestry), 26 (WGS/WES/HLA status) | `scripts/audit_clinical_labels.py` | `references/schema_and_cutoffs.md`, `references/community_literature_and_datasets.md` |
| `pancreas-islet-physiology` | `pancreas-islet-physiology/` | Modality skill | 3 (Perifusion), 10 (OCR), 11 (`Ca2+`), 12 (Patch-seq), 13 (Isolation/Sort) | `scripts/check_physiology_qc.py` | `references/protocols_and_anomalies.md`, `references/community_literature_and_datasets.md` |
| `pancreas-single-cell-rna` | `pancreas-single-cell-rna/` | Modality skill | 4 (scRNA-seq CELLxGENE), 5 (TooManyCells), 17 (Islet snMultiome / Smart-seq2), 18 (1–6: PanKbase EasyDE/Easy_CM/PCA) | — | `references/parameters_and_repos.md`, `references/community_literature_and_datasets.md` |
| `pancreas-epigenomics` | `pancreas-epigenomics/` | Modality skill | 8 (WashU Browser), 14 (Bulk RNA-seq), 15 (Bulk/scATAC-seq), 16 (WGBS/EM-Seq/ONT), 18 (7: `PanKgraph-finemap-coloc`) | — | `references/wdl_and_tracks.md`, `references/community_literature_and_datasets.md` |
| `pancreas-spatial-and-histology` | `pancreas-spatial-and-histology/` | Modality skill | 9 (TissueLab H&E), 19 (CyTOF), 20 (IMC / AnnoSpat), 21 (CODEX), 22 (FFPE/OCT Histology) | — | `references/panels_and_spatial_annotation.md`, `references/community_literature_and_datasets.md` |
| `pancreas-immune-and-multiome` | `pancreas-immune-and-multiome/` | Modality skill | 6 (PLN Multiome), 7 (Spleen Multiome), 23 (Flow / Tetramer), 24 (BCR/TCR-seq), 25 (CITE-seq / TEA-seq) | — | `references/panels_and_metadata_quirks.md`, `references/community_literature_and_datasets.md` |

A machine-readable catalog is provided in [manifest.json](manifest.json) (`v1.1.0`). Underlying technical inventories are stored under `_inventory/` (`pancdb_analysis_inventory.md`, `local_sop_and_schema_inventory.md`). API-verified community literature inventories are stored under `_literature/`:

- [clinical_grs_and_physiology_lit.md](_literature/clinical_grs_and_physiology_lit.md)
- [scrna_epigenomics_lit.md](_literature/scrna_epigenomics_lit.md)
- [spatial_imaging_immune_lit.md](_literature/spatial_imaging_immune_lit.md)

Deduplicated counts across the three `_literature/*.md` inventories (checked programmatically): **176** unique DOIs (**161** publication/preprint DOIs excluding Zenodo/protocols.io/Mendeley/OMAP), **25** `GSE` series, **3** pancreas `E-MTAB` accessions, **2** `EGAS` accessions, **11** `phs` dbGaP accessions, **12** Zenodo record/concept IDs, and **6** CELLxGENE UUIDs. All **47** unique dataset/registry rows (11 HPAP/overlapping, 30 independent adult, 6 segregated non-adult/non-primary/non-T1D-T2D comparators) are indexed in [community_dataset_registry.md](pancreas-analysis-router/references/community_dataset_registry.md).

### Documented Evidence Gaps & 2026 Status Caveats

- No standalone 2015–2026 human Oxyphor G3 OCR benchmark paper or HPAP Fura-2AM `Ca2+` imaging benchmark paper surfaced on EuropePMC.
- No standalone peer-reviewed HPAP ONT `5hmC` benchmark paper surfaced (PANC-DB `V4.1.1` added `49` ONT bigWig tracks).
- `PanKgraph 2026` entries (`10.2337/db26-2395-P`, `10.2337/db26-42-PUB`) are ADA conference abstracts, not full peer-reviewed papers.
- HPAP AIRR Data Commons node `IR-Prak-000001` was sunset on `2026-08-24` (archived at Zenodo `10.5281/zenodo.22048750`); `t1dkp.org` failed DNS (use `t1d.hugeamp.org`); `iidp.coh.org` returned HTTP 403 WAF on headless HEAD; `t1dspatialomics.com` timed out.
- Local `GSE273597` (`00.dataset/01.ST_sc/sc_datasets/sci_adv_2026/`) maps to Melton/Gaulton 2025 *Sci Adv* (`10.1126/sciadv.ady0080`, `PMID:40929272`), an **nPOD whole-pancreas** cohort independent of HPAP.

## 3. Installation and Usage in Agent Frameworks

TESSERA loads this bundled copy automatically. Paths under `00.dataset/` are relative to the local project root. For other frameworks, start in this directory.

1. Register or symlink all 7 skill directories into your agent framework's skills folder:
   ```bash
   for s in pancreas-analysis-router pancreas-clinical-and-genetics pancreas-islet-physiology \
            pancreas-single-cell-rna pancreas-epigenomics \
            pancreas-spatial-and-histology pancreas-immune-and-multiome; do
     ln -s "$PWD/$s" "<AGENT_SKILLS_DIR>/$s"
   done
   ```
2. Start any HPAP or PANC-DB task by triggering `pancreas-analysis-router`. It routes the query to the correct modality skill(s) and enforces universal QC, privacy, and citation rules.
3. For programmatic discovery, read `manifest.json` (`skills[].name`, `path`, `modules_covered`, `primary_inputs`, `key_tools`, `scripts`, `references`).
4. Run the read-only Python QC helpers directly from the shell when auditing local data:
   - `python3 pancreas-clinical-and-genetics/scripts/audit_clinical_labels.py --help`
   - `python3 pancreas-islet-physiology/scripts/check_physiology_qc.py --help`
   *(Both scripts target standard-library/minimal Python environments; pass exact local input paths and confirm read-only usage.)*

## 4. Local Data-Coverage Map (`00.dataset/`)

| Local Path | Size | Contents and Coverage | Mapped Skill(s) | Privacy Boundary |
|---|---|---|---|---|
| `PancDB_metadata.zip` | 7.8 MB | 30 `.xlsx` files: `README.xlsx` (`V4.1.1`), `PancDB_Donors.xlsx` (`195` donors, `HPAP-001`–`HPAP-196`, missing `HPAP-170`), 28 assay metadata sheets *(skip `PancDB_Patch-seq_sequencing_metadata_2023-12-22.xlsx` in Python XML parsers)* | All 6 modality skills | Metadata only |
| `01.ST_sc/` | 37 GB | `pancreas_atlas_combined_raw_20251011.h5ad` (2.7 GB); `sc_datasets/scRNA_seq_T1D_T2D_public_HPAP.h5ad` (10.0 GB); `sc_datasets/sci_adv_2026/` (`GSE273597` = Melton/Gaulton 2025 *Sci Adv*, nPOD whole-pancreas, independent of HPAP) | `pancreas-single-cell-rna` | Public/de-identified |
| `02.WGS/` | 394 GB | `HPAP_173_178/JAML-HumanSpleen-HPAP-202504-WGS/` and `JAML-HPAP188-HPAP122-wgs/` (`4` donors: `HPAP-122`, `HPAP-173`, `HPAP-178`, `HPAP-188`) | `pancreas-clinical-and-genetics` | **Local-only** (controlled access, `dbGaP phs002465.v2.p1`) |
| `03.IHC/` | 249 MB | `HPAP173_178.pptx` (119 MB), `HPAP188_122_OCT.pptx` (131 MB) (`4` donors) | `pancreas-spatial-and-histology` | Local project slides |
| `04.Clinical/` | 477 MB | `Donor_Summary_222.xlsx` (14 sheets, `222` donors: `HPAP-001`–`HPAP-223`, missing `HPAP-170`); `hpap_pdfs/hpapdata/` (`216` donor folders, `417` PDFs); `_raw/pancdb_clinical_pdfs_2026-12-28.zip` (237 MB); donor folders `HPAP-122` (2), `HPAP-173` (7), `HPAP-178` (7), `HPAP-188` (2) | `pancreas-clinical-and-genetics` | **Local-only** for clinical PDFs / donor docs |
| `05.Islet_Physiology/` | 172 MB | `_raw/pancdb_islet_physiology_2026-12-28.zip` (89 MB); `extracted/hpapdata/` (`769` files, `187` donors: `179` UPenn perifusion CSV, `97` Vanderbilt perifusion XLSX, `109` OCR XLSX, `192` `Ca2+` XLSX + `192` PDF across `82` donors) | `pancreas-islet-physiology` | Summary/assay data |

Not stored locally as raw files (metadata-only in `PancDB_metadata.zip`): bulk RNA-seq FASTQs, bulk/scATAC-seq FASTQs, WGBS/EM-Seq/ONT reads, islet `snMultiome` FASTQs, Stanford `Smart-seq2` files, `CyTOF` `.fcs` files, `IMC` `.ome.tiff` files, `CODEX` `.ome.tiff`/`.qptiff` files, Flow/Tetramer `.fcs` files, `BCR-seq`/`TCR-seq` FASTQs, `CITE-seq`/`TEA-seq` FASTQs, and immune `scMultiome` FASTQs. Raw downloads require PANC-DB login (`https://hpap.pmacs.upenn.edu/explore/register`) or `dbGaP` approval (`phs002465.v2.p1`).

## 5. Universal Rules Summary

1. **Cite donor RRIDs** (`V2.0.1`, `2021-09-15`) from `PancDB_Donors.xlsx` (`RRID#`) or `Donor_Summary_222.xlsx` (`rrid`).
2. **Normalize IDs** to `HPAP-NNN` before any join (e.g., `HPAP122` / `HPAP012` / `HPAP_173` → `HPAP-122` / `HPAP-012` / `HPAP-173`).
3. **Separate same-donor vs independent-donor inference**, and aggregate cells, ROIs, traces, or replicates to the donor level to avoid pseudoreplication.
4. **Enforce local-only privacy** for `00.dataset/02.WGS/` and `00.dataset/04.Clinical/` PDFs.
5. **Check release revocations (`V1.0.1`–`V4.1.1`)**, especially `V4.0.0` reclassified diagnoses (`HPAP-010`, `069`, `141`, `157`, `181`), `V2.1.0` `MuSiC` purity revocations (`beta < 70%`, `alpha < 85%`), `V2.1.1` raw-FASTQ-only policy, `V1.0.2` Treg removal and `HPAP-028`, and `V2.1.1` `HPAP-093` FASTQ replacement.
6. **Do not cite** `1-s2.0-S1550413122005009-main.pdf` as HPAP methods; it is Olaniru et al. (2023), fetal 8–20 PCW overall (GEO `GSE197064`/`GSE197317`: 12–20 PCW), DOI `10.1016/j.cmet.2022.11.009`.
