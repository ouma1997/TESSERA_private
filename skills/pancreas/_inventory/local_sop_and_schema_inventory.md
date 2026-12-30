# Local SOP and Schema Inventory (HPAP / PANC-DB)

Read-only inventory generated from three local sources under `00.dataset/`:

1. `PancDB_metadata.zip` (30 `.xlsx` files; 29 parsed with stdlib `zipfile` + `xml.parsers.expat`, 1 skipped).
2. `04.Clinical/Donor_Summary_222.xlsx` (14 sheets).
3. `05.Islet_Physiology/extracted/hpapdata/` (769 files across 187 donors).

No files in `00.dataset/` were modified. `02.agent_dev/tessera/` was not accessed.

> **Skipped file**: `metadata/PancDB_Patch-seq_sequencing_metadata_2023-12-22.xlsx` (209,053 bytes) was skipped per instruction because Python XML parsing previously segfaulted on it.
>
> **Parser note**: Standard `xml.etree.ElementTree.iterparse` with `elem.clear()` caused a heap error / SIGSEGV under Python 3.13 when scanning multi-sheet workbooks containing 1M+ rows. All workbooks reported below were parsed with streaming `xml.parsers.expat`.

---

## 1. `PancDB_metadata.zip` — Complete File Listing

Total entries: 30 `.xlsx` files.

| File | Size (B) | Status |
|---|---:|---|
| `metadata/README.xlsx` | 223,342 | Parsed (3 sheets) |
| `metadata/PancDB_Donors.xlsx` | 48,447 | Parsed |
| `metadata/PancDB_ATAC-seq_metadata_2022-06-15.xlsx` | 17,826 | Parsed |
| `metadata/PancDB_B-cell-studies_Flow-cytometry-for-B cells_metadata_2024-05-30.xlsx` | 41,997 | Parsed |
| `metadata/PancDB_BCRseq_metadata_2024-10-11.xlsx` | 68,686 | Parsed (2 sheets) |
| `metadata/PancDB_CITE-seq_metadata_2023-12-22.xlsx` | 22,623 | Parsed |
| `metadata/PancDB_CODEX_metadata_2025-06-11.xlsx` | 64,943 | Parsed |
| `metadata/PancDB_Calcium-Imaging_metadata_2023-05-24.xlsx` | 654,892 | Parsed |
| `metadata/PancDB_CyTOF_metadata_2022-11-27.xlsx` | 31,450 | Parsed |
| `metadata/PancDB_Flow-cytometry-Immune-lineage_metadata_2024-05-30.xlsx` | 42,233 | Parsed |
| `metadata/PancDB_Imaging-mass-cytometry_metadata_2023-12-22.xlsx` | 28,858 | Parsed (2 sheets) |
| `metadata/PancDB_Oxygen-Consumption_metadata_2023-08-18.xlsx` | 52,396 | Parsed |
| `metadata/PancDB_Patch-seq_patching_metadata_2023-12-22.xlsx` | 19,515 | Parsed (2 sheets) |
| `metadata/PancDB_Patch-seq_sequencing_metadata_2023-12-22.xlsx` | 209,053 | **SKIPPED** (prior XML segfault) |
| `metadata/PancDB_RNA-seq_metadata_2026-07-16.xlsx` | 45,937 | Parsed |
| `metadata/PancDB_ScMultiome(ATAC+RNA)_Immune_metadata_2026-11-17.xlsx` | 63,385 | Parsed |
| `metadata/PancDB_Stanford_ATAC-seq_metadata_2022-06-15.xlsx` | 8,910 | Parsed |
| `metadata/PancDB_Stanford_RNA-seq_metadata_2022-06-15.xlsx` | 9,385 | Parsed |
| `metadata/PancDB_Stanford_scRNA-seq_metadata_2022-06-15.xlsx` | 5,602,513 | Parsed (1,048,576 padded rows; 1,991 real cells) |
| `metadata/PancDB_Stanford_scRNASeq_metadata_2025-04-21.xlsx` | 427,822 | Parsed |
| `metadata/PancDB_T-cell-studies_Flow-cytometry-for-T-cells_metadata_2024-05-30.xlsx` | 23,721 | Parsed |
| `metadata/PancDB_T-cell-studies_Tetramer-Ag-specific-studies-by-FACS_metadata_2024-05-30.xlsx` | 51,635 | Parsed |
| `metadata/PancDB_TCR-seq_metadata_2025-09-19.xlsx` | 83,684 | Parsed (2 sheets) |
| `metadata/PancDB_TEA-seq_metadata_2025-01-24.xlsx` | 16,442 | Parsed |
| `metadata/PancDB_UPenn_Perifusion_metadata_2023-08-18.xlsx` | 37,640 | Parsed |
| `metadata/PancDB_Vanderbilt_Perifusion_metadata_2023-12-22.xlsx` | 31,014 | Parsed |
| `metadata/PancDB_scATAC-seq_metadata_2022-06-15.xlsx` | 26,822 | Parsed |
| `metadata/PancDB_scRNA-seq_metadata_2023-12-22.xlsx` | 82,058 | Parsed |
| `metadata/PancDB_snMultiome(ATAC+RNA)_Islets_metadata_2024-12-31.xlsx` | 72,041 | Parsed |
| `metadata/PancDB_sort-data_metadata_2022-06-15.xlsx` | 18,521 | Parsed |

---

## 2. `README.xlsx` — Exact Contents (All 3 Sheets)

### 2.1 Sheet `Updates` (total_rows=48, nonempty=8, cols=2)

- **Version**: `V4.1.1`
- **Date**: Excel serial `46343` (`2026-11-17`)
- **Changes**:
  1. `Added new donors to PANC-DB: donors up to HPAP-219 are now live on PANC-DB ((we have accepted up to 221 donors and are awaiting clinical data for the remainder)`
  2. `Added data and updated metadata for bulk RNA-seq: added 33 new fastq files for bulk RNA-Seq for 16 distinct donors`
  3. `Added data and updated metadata for scMultiome (ATAC+RNA)-Immune cells: added 30 new fastq files for 10x_Multiome for 3 distinct donors`
  4. (unnumbered R11) `Added bigwig tracks derived from ONT data: 5hmC, 5mC, and 5hmC+5mC tracks for 49 new samples sequenced with ONT have been added to the Genome Browser`

### 2.2 Sheet `Data_Path` (total_rows=40, nonempty=34, cols=3)

Base donor web folder: `https://hpap.pmacs.upenn.edu/explore/download?donor`.

| Row | Assay | Path in donor web folder (`Data_Path`) | SOPs on PANC-DB or protocols.io |
|---:|---|---|---|
| R2 | ATAC-seq | `Islet Studies/Islet molecular phenotyping studies/Sequencing data for sorted cells/ATACseq` | `https://hpap.pmacs.upenn.edu/explore/workflow/islet-molecular-phenotyping-studies?protocol=1` |
| R3 | B cell receptor repertoire IgH Vregion seq (BCR-seq) | `B cell studies/B cell receptor repertoire IgH Vregion seq` | `https://hpap.pmacs.upenn.edu/explore/workflow/immunobiology?protocol=6` |
| R4 | Flow panel for B cells | `B cell studies/Flow panels for B cells` | `https://hpap.pmacs.upenn.edu/explore/workflow/immunobiology?protocol=2` |
| R5–R6 | Flow panels for T cells | `T cell studies/Flow panels for T cells` | `https://hpap.pmacs.upenn.edu/explore/workflow/immunobiology?protocol=4` ; `https://hpap.pmacs.upenn.edu/explore/workflow/immunobiology?protocol=2` |
| R7 | Flow cytometry - Immune lineage | `Flow cytometry - Immune lineage (root directory)` | `https://hpap.pmacs.upenn.edu/explore/workflow/immunobiology?protocol=1` |
| R8 | CITE-seq (RNA+ADT) | `Immune Profiling/CITE-seq (RNA+ADT)` | (blank) |
| R9–R10 | CODEX | `CODEX Staining (root directory)` | `https://dx.doi.org/10.17504/protocols.io.36wgq7dryvk5/v1` ; `https://zenodo.org/doi/10.5281/zenodo.10080470` |
| R11 | CyTOF | `Islet studies/Islet molecular phenotyping studies/CyTOF` | `https://hpap.pmacs.upenn.edu/explore/workflow/imaging-mass-cytometry?protocol=1` |
| R12 | DNA Methylome Analysis (Methyl-seq) | `Islet Studies/Islet molecular phenotyping studies/Sequencing data for sorted cells/DNA methylome analysis/Upenn_Methylseq` | `https://hpap.pmacs.upenn.edu/explore/workflow/islet-molecular-phenotyping-studies?protocol=3` |
| R13–R15 | Imaging mass cytometry | `Imaging mass cytometry/Head of pancreas/FFPE-Stain Panel 1/ROI` ; `Imaging mass cytometry/Body of pancreas/FFPE-Stain Panel 1/ROI` ; `Imaging mass cytometry/Tail of pancreas/FFPE-Stain Panel 1/ROI` | `https://hpap.pmacs.upenn.edu/explore/workflow/imaging-mass-cytometry?protocol=2` |
| R16–R17 | Islet Perifusion (Vanderbilt University) | `Islet Studies/Islet physiology studies/Islets to Vanderbilt/Islet perifusion at Vanderbilt` | Insulin assay: `https://dx.doi.org/10.17504/protocols.io.bz7bp9in` ; Glucagon assay: `https://dx.doi.org/10.17504/protocols.io.bz9zp976` |
| R18 | Islet Perifusion (Upenn) | `Islet Studies/Islet physiology studies/Perifusions` | Perifusion at Upenn (pre-shipment): `https://hpap.pmacs.upenn.edu/explore/workflow/islet-physiology-studies?protocol=1` |
| R19 | Oxygen consumption | `Islet Studies/Islet physiology studies/Oxygen consumption` | `https://hpap.pmacs.upenn.edu/explore/workflow/islet-physiology-studies?protocol=2` |
| R20–R21 | Patch-seq (patching) studies | `Islet Studies/Islet physiology studies/Electrophysiology/Patch-Seq studies/Patch-Seq recording` ; `Islet Studies/Islet physiology studies/Electrophysiology/Patch-Seq studies/Patch-Seq data analysis` | `https://hpap.pmacs.upenn.edu/explore/workflow/islet-physiology-studies?protocol=10` |
| R22 | Patch-seq (sequencing) studies | `Islet Studies/Islet physiology studies/Electrophysiology/Patch-Seq studies/Patch-Seq sequencing` | (blank) |
| R23 | scATAC-seq | `Islet Studies/Islet molecular phenotyping studies/Single-cell ATACseq/Upenn_scATACseq` | `https://hpap.pmacs.upenn.edu/explore/workflow/islet-molecular-phenotyping-studies?protocol=5` |
| R24 | scMultiome (ATAC+RNA)- Immune cells | `Immune Profiling/Single-cell Multiome (ATAC+RNA)` | `https://hpap.pmacs.upenn.edu/explore/workflow/immunobiology?protocol=8` |
| R25 | snMultiome (ATAC+RNA)- Islet cells | `Islet studies/Islet molecular phenotyping studies/Single-cell Multiome (ATAC+RNA)/Upenn_Multiome` | `https://hpap.pmacs.upenn.edu/explore/workflow/islet-molecular-phenotyping-studies?protocol=8` |
| R26 | Sort data | `Islet Studies/Islet molecular phenotyping studies/Sequencing data for sorted cells/Sort data` | `https://hpap.pmacs.upenn.edu/explore/workflow/islet-molecular-phenotyping-studies?protocol=2` |
| R27 | Stanford_ATAC-seq | `Islet Studies/Islet molecular phenotyping studies/Sequencing data for sorted cells/ATACseq/Stanford_ATACseq` | `https://hpap-test.pmacs.upenn.edu/explore/workflow/islet-molecular-phenotyping-studies?protocol=9` *(note: staging hostname `hpap-test` in source)* |
| R28 | TEA-seq (ATAC+RNA+ADT) | `Immune Profiling/TEA-seq (ATAC+RNA+ADT)` | (blank) |
| R29 | T cell receptor repertoire TCRb Vregion seq (TCR-seq) | `T cell studies/T cell receptor repertoire TCRb Vregion seq` | `https://hpap.pmacs.upenn.edu/explore/workflow/immunobiology?protocol=7` |
| R30–R31 | Tetramer Ag specific studies by FACS | `T cell studies/Tetramer Ag specific studies by FACS` | `https://hpap.pmacs.upenn.edu/explore/workflow/immunobiology?protocol=3` ; `https://hpap.pmacs.upenn.edu/explore/workflow/immunobiology?protocol=4` |
| R32 | Whole Exome Sequencing (WES) | dbGaP: `https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs002465.v2.p1` | (dbGaP accession listed in Path column) |

*(Note: Calcium Imaging `protocol=3` is not in `Data_Path`, but appears inside `PancDB_Calcium-Imaging_metadata_2023-05-24.xlsx` as `https://hpap.pmacs.upenn.edu/explore/workflow/islet-physiology-studies?protocol=3`.)*

### 2.3 Sheet `Annotations` (total_rows=671, nonempty=644, max_col=16384)

> Formatting anomaly: four rows (R86, R294, R358, R437) contain repeated horizontal fills extending to column 16,384. All distinct definitions are preserved below.

#### Version (`Vx.y.z`, R1–R5)
- `PancDB_metadata_[Vx.y.z].xlsx`: metadata file name format (e.g., `PancDB_metadata_V1.0.0.xlsx`).
- `x`: study type number; starting `9/15/2020`, `x=1` covers B cell studies, Clinical data, Flow cytometry - Immune lineage, Histology, Imaging mass cytometry, Islet Studies, T cell studies.
- `y`: donor number; starting `9/15/2020`, `y=0` covers `HPAP-001` to `HPAP-062`.
- `z`: data update number; `z=0` for all data in PANC-DB by `9/15/2020`.

#### `Donors` (R7–R21)
- `DonorID`, `Biosample`, `TissuePrep` (frozen/fresh/cultured), `TissueTreatment`, `TissueSource` (institute), `CultureStartDate`, `CultureHarvestDate`, `Description`, `SampleSex`, `SampleAge`, `SampleEthnicity`.
- `DiseaseStatus`: `NO HX DIAB` = No history of diabetes (regardless of Aab status); `T1DM` = Type 1 diabetes mellitus; `T2DM` = Type 2 diabetes mellitus.
- Color legends: `No islets isolated` (no molecular data requiring primary cells); `Insufficient islets isolated` (low quality/yield; some assays prioritized).

#### `scRNA-seq` (R24–R72)
- Identification/sequencing: `DonorID`, `PI`, `Institute`, `Biosample`, `SAMP` (internal sequencing library accession), `AOPID` (anonymous operator id), `ReagentKit`, `Run`, `RunType`, `Platform`, `ReadLength` (`mxn` for paired-end), `DemuxReadLength`, `SequenceRawDataFiles` (semicolon separates runs; comma separates files within a run), `SequenceProcessedDataFiles`, `ProcessingSteps`, `GenomeBuild`, `CrCodeVersion` (10x `cellranger` version), `CrGenomeVersion` (genome release supplied to `cellranger count`), `Release`.
- Cell Ranger count QC: `ExpectedCells`, `EstimatedNumberOfCells`, `MeanReadsPerCell`, `MedianGenesPerCell`, `NumberOfReads`, `ValidBarcodes`, `SequencingSaturation`, `Q30BasesInBarcode`, `Q30BasesInRnaRead`, `Q30BasesInSampleIndex`, `Q30BasesInUmi`, `ReadsMappedToGenome`, `ReadsMappedConfidentlyToGenome`, `ReadsMappedConfidentlyToIntergenicRegions`, `ReadsMappedConfidentlyToIntronicRegions`, `ReadsMappedConfidentlyToExonicRegions`, `ReadsMappedConfidentlyToTranscriptome`, `ReadsMappedAntisenseToGene`, `FractionReadsInCells`, `TotalGenesDetected`, `MedianUmiCountsPerCell`.
- Additional QC (no description text in README): `MitoMeanPct`, `MitoMedianPct`, `MitoQ25Pct`, `MitoQ75Pct`, `MitoSdPct`, `RankCor`, `NcountCor`, `NfeatCor`.

#### `RNA-seq` (R74–R88)
- `DonorID`, `PI`, `Institute`, `Biosample`, `SAMP`, `AOPID`, `ReagentKit`, `Run`, `RunType`, `Platform`, `ReadLength`, `DemuxReadLength`, `SequenceRawDataFiles`, `md5sums` (inline or separate file).

#### `ATACseq` (R90–R104)
- `DonorID`, `PI`, `Institute`, `Biosample`, `AOPID`, `ReagentKit`, `Run`, `RunType`, `Platform`, `ReadLength`, `SequenceRawDataFiles`, `SequenceProcessedDataFiles`, `GenomeBuild`, `ProcessingSteps`.

#### Immune Flow Cytometry Sections (shared 23-field template)
- `B cell studies- Flow cytometry for B cells` (R106–R129)
- `T cell studies- Flow cytometry for T cells` (R131–R154)
- `T cell studies- Tetramer Ag specific studies by FACS` (R156–R179)
- `Flow cytometry - Immune lineage` (R181–R204)
- Fields: `HPAP ID`, `Award/Grant #`, `Lab`, `University`, `Biosample`, `Biosample type`, `Tissue prep`, `Tissue treatment`, `Culture start date` (`YYYY-MM-DD` or `"no culture performed"`), `Culture harvest date`, `Description`, `Submitter comment`, `Assay name`, `Equipment used`, `Software used`, `Output file type`, `Data file location on PANC-DB`, `File count`, `Data file names on PANC-DB`, `Date of upload` (note legacy text: `"Blackfyn"`/`"Blackfynn"`), `Processing steps`, `Resulting file names`, `SOP available (Y/N)`.

#### `methylSeq` (R206–R220)
- `DonorID`, `PI`, `Institute`, `Biosample`, `ReadLength`, `RunType`, `Platform`, `SequenceRawDataFiles`, `SequenceRawDataFilesMd5`, `SequenceRawDataFilesUncMd5`, `SequenceProcessedDataFiles`, `SequenceProcessedDataFilesMd5`, `GenomeBuild`, `ProcessingSteps`. *(No corresponding `methylSeq` `.xlsx` metadata sheet is present in `PancDB_metadata.zip`.)*

#### `scATAC-Seq` (R222–R290)
- Core: `DonorID`, `PI`, `Institute`, `Biosample`, `SAMP`, `ReagentKit`, `ReadLength`, `RunType`, `Platform`, `ProcessingSteps`, `GenomeBuild`, `DemuxReadLength`, `SequenceRawDataFiles`, `SequenceProcessedDataFiles`.
- Two Cell Ranger ATAC QC schemas documented:
  - v1-style snake_case (`R237–R265`): `TenX.atac-count.annotated_cells`, `bc_q30_bases_fract`, `cells_detected`, `frac_cut_fragments_in_peaks`, `frac_fragments_nfr`, `frac_fragments_nfr_or_nuc`, `frac_fragments_nuc`, `frac_fragments_overlapping_peaks`, `frac_fragments_overlapping_targets`, `frac_mapped_confidently`, `frac_waste_chimeric`, `frac_waste_duplicate`, `frac_waste_lowmapq`, `frac_waste_mitochondrial`, `frac_waste_no_barcode`, `frac_waste_non_cell_barcode`, `frac_waste_overall_nondup`, `frac_waste_total`, `frac_waste_unmapped`, `median_fragments_per_cell`, `median_per_cell_unique_fragments_at_30000_RRPC`, `num_fragments`, `r1_q30_bases_fract`, `r2_q30_bases_fract`, `si_q30_bases_fract`, `total_usable_fragments`, `tss_enrichment_score`, `median_per_cell_unique_fragments_at_50000_RRPC`, `median_per_cell_total_library_complexity`.
  - v2-style camelCase (`R266–R290`, used in actual file): `Pipelineversion`, `EstimatednumberOfcells`, `Confidentlymappedreadpairs` (MAPQ > 30), `Estimatedbulklibrarycomplexity`, `FractionOfgenomeInpeaks`, `FractionOfhighqualityfragmentsIncells`, `FractionOfhighqualityfragmentsoverlappingTSS`, `FractionOfhighqualityfragmentsoverlappingpeaks`, `FractionOftranspositioneventsInpeaksincells`, `Fragmentsflankingasinglenucleosome` (147–294 bp), `FragmentsInnucleosomefreeregions` (<147 bp), `MeanrawreadpairsPercell`, `MedianhighqualityfragmentsPercell`, `Nonnuclearreadpairs`, `NumberOfpeaks`, `Percentduplicates`, `Q30basesInbarcode` (i5), `Q30basesInread1`, `Q30basesInread2`, `Q30basesInsampleindexi1` (i7), `Sequencedreadpairs`, `Sequencingsaturation`, `TSSenrichmentscore` (max signal in 2,000 bp window around TSS normalized by min signal), `Unmappedreadpairs`, `Validbarcodes`.

#### `Sort data` (R293–R312)
- `DonorID`, `Award/Grant #`, `Lab`, `University`, `Biosample`, `Biosample type`, `Tissue prep`, `Culture start date`, `Culture harvest date`, `Description`, `Submitter comment`, `Assay name`, `Equipment used`, `Software used`, `Data file location on PANC-DB`, `File count`, `Data file names on PANC-DB`, `Output file type`, `SOP available (Y/N)`.

#### `CyTOF` (R314–R343)
- `DonorID`, `Award/Grant #`, `Lab`, `University`, `Biosample`, `Biosample type`, `Tissue prep`, `Islet isolaton date`, `Culture harvest date` (date islets trypsinized), `Islet staining date`, `Description`, `Submitter comment`, `Assay name`, `Equipment used`, `Software used`, `Data file location on PANC-DB`, `File count`, `Data file names for raw data on PANC-DB`, `Output file type for raw data`, `Data file names for tSNE plot on PANC-DB`, `Output file type for tSNE plots`, `Data file names for figure-pie plot`, `Output file type for figure-pie plots`, `Date of upload`, `SOP available (Y/N)`. Color legends: No islets isolated, Insufficient islets, Experiment failure, Data pending.

#### `Islet Perifusion (Upenn)` (R345–R368)
- `DonorID`, `Award/Grant #`, `Lab`, `University`, `Biosample`, `Biosample type`, `Tissue prep`, `Culture start date`, `Culture harvest date`, `Description`, `Submitter comment`, `Assay name`, `Equipment used`, `Software used`, `Data file location on PANC-DB`, `File count`, `Output file type`, `Date of upload`, `SOP available (Y/N)`, 4 color legends.

#### `Islet Perifusion (Vanderbilt University)` (R370–R396)
- Adds `Assays Performed`, `Type of INS assay`, `Type of GCG assay`, `Data filename on PANC-DB`. `Date of upload` notes legacy `"Dropbox"`. Uses same 4 color legends.

#### `Oxygen consumption` (R399–R422)
- `DonorID`, `Award/Grant #`, `Lab`, `University`, `Biosample`, `Biosample type`, `Tissue prep`, `Culture start date`, `Culture harvest date`, `Description`, `Submitter comment`, `Assay name`, `Equipment used`, `Software used`, `Data file location on PANC-DB`, `File count`, `Output file type`, `Date of upload`, `SOP available (Y/N)`, 4 color legends.

#### `Imaging mass cytometry` (R424–R448)
- Adds `Tissue pre-processing (required)` (antigen retrieval and buffer), `Pancreas fixation date`, `Tissue section staining date (required)`, `Total file count` and `Sample file name` separately for `Head of pancreas (HOP)`, `Body of pancreas (BOP)`, `Tail of pancreas (TOP)`.

#### `Patch-seq (patching) studies` (R450–R473)
- Adds `Raw data file names on`, `Raw data file location on PANC-DB`, `Analysis steps`, `Analysis data file location`. Color legend: Data pending.

#### `Patch-seq (sequencing) study` (R475–R492)
- `DonorID`, `Award/Grant #`, `Lab`, `University`, `Biosample`, `Assay name`, `Raw data file location on PANC-DB`, `SOP available (Y/N)`, `Reagent kit`, `Read length`, `Run type`, `Platform`, `SAMP (Cell ID)`, `Sequence raw data files`, `Sequence processed data files`, `Genome build`, `Processing steps`.

#### `Calcium Imaging` (R494–R520)
- Same structure as Patch-seq (patching) with `Raw data file names on PANC-DB`, `Analysis steps`, `Analysis data file location`, 4 color legends.

#### `Stanford_RNA-seq` (R522–R534), `Stanford_ATAC-seq` (R536–R548), `Stanford_scRNA-seq` (R550–R562)
- Common: `DonorID`, `Lab/PI`, `Institute`, `Biosample`, `ReadLength`, `RunType`, `Platform`, `SequenceRawDataFiles`, `SequenceProcessedDataFiles`, `GenomeBuild`, `ProcessingSteps`.
- Bulk sheets add `RawFilesLoctionOnPancdb` (sic); `Stanford_scRNA-seq` adds `SAMP (cell ID)`.

#### `CITE-seq` (R564–R581)
- `DonorID`, `Biosample`, `PI`, `Institute`, `LibraryType`, `AssayGroupID`, `ReagentKit`, `ADTab` (surface antigen antibody cocktail), `SeqRun`, `WellID` (10x GEM well), `RunType`, `Platform`, `IndexPrimerSource`, `IndexPrimers1_2`, `ReadLength`, `DemuxReadLength`, `seqfiles`.

#### `CODEX` (R583–R599)
- `HPAP ID`, `RRID`, `Lab`, `University`, `Biosample`, `Biosample type`, `Pancreas region`, `Processing` (fixation/preservation), `Block ID`, `Section thickness`, `Assay name`, `Equipment`, `Data file`, `File type`, `Protocol DOI`, `Panel DOI`.

#### `scMultiome(ATAC+RNA) / TEA-seq(ATAC+RNA+ADT)` (R601–R671)
- Sample/run fields: `Donor`, `PI`, `Institute`, `Biosample`, `ATAC_SAMP`, `GEX_SAMP`, `ATAC_AOPID`, `GEX_AOPID`, `ReagentKit`, `ATAC_Runs`, `GEX_Runs`, `ATAC_RunTypes`, `GEX_RunTypes`, `ATAC_Platforms`, `GEX_Platforms`, `ATAC_ReadLengths`, `GEX_ReadLengths`, `ATAC_DemuxReadLengths`, `GEX_DemuxReadLengths`, `ATAC_SequenceRawDataFiles`, `ATAC_Checksums`, `GEX_SequenceRawDataFiles`, `GEX_Checksums`.
- Cell Ranger ARC summary fields (`cellranger-arc-2.0.2 summary.csv`): `Genome`, `Pipeline.version`, `Estimated.number.of.cells`, `Feature.linkages.detected`, `Linked.genes`, `Linked.peaks`, 19 `ATAC.*` metrics, 22 `GEX.*` metrics.
- *README copy-paste typos*: R652 (`GEX.Median.UMI.counts.per.cell`) describes median genes instead of UMIs; R655 (`GEX.Q30.bases.in.UMI`) describes median UMI counts instead of Q30 bases.

---

## 3. Assay Metadata Sheets in `PancDB_metadata.zip`

### 3.1 `PancDB_Donors.xlsx`
- Sheet: `Donors` (`195` data rows, `10` cols; `HPAP-001` to `HPAP-196`, missing `HPAP-170`).
- Headers: `DonorID`, `RRID#`, `SampleSex`, `SampleAge`, `SampleEthnicity`, `DiseaseStatus`, `Award`, `TissueSource`, `CultureStartDate`, `CultureHarvestDate`.
- Awards: `U01-DK-123594` (90), `UC4 DK112217` (56), `UC4-DK112217` (48).
- TissueSource: `nPod` (111), `UPenn` (81), `Penn` (2).
- `RRID#` populated for 170/195 donors.

### 3.2 `PancDB_ATAC-seq_metadata_2022-06-15.xlsx`
- Sheet: `PancDB_ATAC-seq_metadata` (`49` rows, `16` cols, `33` unique donors).
- Headers: `DonorID`, `PI`, `Institute`, `Biosample`, `SAMP`, `AOPID`, `ReagentKit`, `Run`, `RunType`, `Platform`, `ReadLength`, `DemuxReadLength`, `SequenceRawDataFiles`, `SequenceProcessedDataFiles`, `GenomeBuild`, `ProcessingSteps`.
- PI/Institute: `Klaus Kaestner` / `Upenn`.
- Biosample: `Islet alpha cells` (29), `Islet beta cells` (16), `Islet exocrine cells` (4).
- `ReagentKit`: empty for all rows. `AOPID:0919` on 10 rows.
- RunType/Platform/ReadLength: paired-end; `NextSeq` (76×76, n=10), `HiSeq:HighOutput4K:Vn` (151×151), `NovaSeq:SP` / `S1` / `S1:XP` / `S1-XP` (51×51, 50×49; demux 50×50 or 50×49).
- Processed files/GenomeBuild/ProcessingSteps (10 rows): `.bw`, `GRCh38`.
  - Exact `ProcessingSteps`: `"Mapping was done with Bowtie2 with option '-N 1'. Then duplicate reads, Mitochodria reads, and reads in Encode blacklist were removed. The bigWig files were created with bedGraphToBigWig."`

### 3.3 `PancDB_Stanford_ATAC-seq_metadata_2022-06-15.xlsx`
- Sheet: `Sheet1` (`4` rows, `9` cols; `HPAP-051`, `HPAP-052`).
- Headers: `DonorID`, `Lab/PI`, `Institute`, `Biosample`, `ReadLength`, `RunType`, `Platform`, `SequenceRawDataFiles`, `RawFilesLoctionOnPancdb`.
- PI/Institute: `Seung Kim` / `Stanford University`. Biosample: `Islet alpha cells` (2), `Islet beta cells` (2).
- Platform/ReadLength: `HiSeq4000`, paired-ended, `75`. No processed files, genome build, or processing steps recorded.

### 3.4 `PancDB_RNA-seq_metadata_2026-07-16.xlsx`
- Sheet: `PancDB_RNA-seq_metadata_Oct2022` (`315` rows, `14` cols, `128` unique donors).
- Headers: `DonorID`, `PI`, `Institute`, `Biosample`, `SAMP`, `AOPID`, `ReagentKit`, `Run`, `RunType`, `Platform`, `ReadLength`, `DemuxReadLength`, `SequenceRawDataFiles`, `md5sums`.
- PI/Institute: `Klaus Kaestner` / `Upenn`.
- Biosample: `alpha` (114), `exocrine` (108), `beta` (93).
- ReagentKit: `NEBNext-Ultra-II-Directional-RNA` (213), `Clontech-Pico` (35), `NEBNext-Ultra-II-Directional-RNA-UMI` (33), `riboZero+truSeqStranded` (32), `UNKNOWN` (1), `RiboStrandedHT-truSeq` (1).
- RunType/Platform/ReadLength: `single-ended`; `NovaSeq:S2`, `NovaSeq:S1`, `NovaSeq:S1:XP`, `NovaSeq:SP`, `NovaSeq:SP:XP`, `NovaSeqX+:B1` (33 rows), `HiSeq:HighOutput4K:Vn`; raw `100`/`101`, demux `100`.
- `md5sums`: populated on 136/315 rows. No processed files, genome build, or processing steps columns.

### 3.5 `PancDB_Stanford_RNA-seq_metadata_2022-06-15.xlsx`
- Sheet: `Sheet1` (`6` rows, `12` cols; `HPAP-051`, `HPAP-053`, `HPAP-057`).
- Headers: `DonorID`, `Lab/PI`, `Institute`, `Biosample`, `ReadLength`, `RunType`, `Platform`, `SequenceRawDataFiles`, `SequenceProcessedDataFiles`, `GenomeBuild`, `ProcessingSteps`, `RawFilesLoctionOnPancdb`.
- PI/Institute: `Seung Kim` / `Stanford University`. Biosample: `Islet alpha cells` (3), `Islet beta cells` (3).
- Platform/ReadLength: `HiSeq4000`, paired-ended, `100`. Output: `.txt`. GenomeBuild: `GRCh38`.
- Exact `ProcessingSteps`: `"STAR(--outFilterMulitmapNmax 20; --outFilterMismatchNmax 10; --outFilterMismatchNoverLmax 0.3) RSEM(--star -p 8 --paired-end --star-gzipped-read-file --no-bam-output --keep-intermediate-files)"` *(note typo `Mulitmap` in sheet)*.

### 3.6 `PancDB_scRNA-seq_metadata_2023-12-22.xlsx`
- Sheet: `Default` (`101` rows, `48` cols, `100` unique donors).
- Headers: `DonorID`, `PI`, `Institute`, `Biosample`, `SAMP`, `AOPID`, `ReagentKit`, `Run`, `RunType`, `Platform`, `ReadLength`, `DemuxReadLength`, `SequenceRawDataFiles`, `ProcessingSteps`, `GenomeBuild`, `CrCodeVersion`, `CrGenomeVersion`, `Release`, `ExpectedCells`, `EstimatedNumberOfCells`, `MeanReadsPerCell`, `MedianGenesPerCell`, `NumberOfReads`, `ValidBarcodes`, `SequencingSaturation`, `Q30BasesInBarcode`, `Q30BasesInRNARead`, `Q30BasesInSampleIndex`, `Q30BasesInUMI`, `ReadsMappedToGenome`, `ReadsMappedConfidentlyToGenome`, `ReadsMappedConfidentlyToIntergenicRegions`, `ReadsMappedConfidentlyToIntronicRegions`, `ReadsMappedConfidentlyToExonicRegions`, `ReadsMappedConfidentlyToTranscriptome`, `ReadsMappedAntisenseToGene`, `FractionReadsInCells`, `TotalGenesDetected`, `MedianUMICountsPerCell`, `MitoMeanPct`, `MitoMedianPct`, `MitoQ25Pct`, `MitoQ75Pct`, `MitoSdPct`, `RankCor`, `NcountCor`, `NfeatCor`, `DonorID_nohyphen`.
- PI/Institute: `Klaus Kaestner` / `Upenn`.
- Biosample: `Islet cells` (100), `Beta cells` (1: `HPAP-019` R21).
- ReagentKit: `10X-Chromium-GEX-3p-v3` (40), `10X-Chromium-GEX-3p-v3.1` (27), `Fluidigm C1 800HT mRNA` (19, single-ended, `NA` for Cell Ranger metrics), `10X-Chromium-GEX-3p-v2` (15).
- Pipeline & genome versions:
  - `cellranger` `7.1.0` + `GRCh38` / `refdata-gex-GRCh38-2020-A` (`ExpectedCells=5000`): 81 rows.
  - `cellranger` `3.1.0` + `hg19` / `hg19-3.0.0` (`ExpectedCells=5000`): 1 row (`HPAP-019` R21, `Beta cells`, `10X-Chromium-GEX-3p-v2`).
  - `NA`: 19 Fluidigm C1 rows (including `HPAP-019` R20, making `HPAP-019` the only donor with 2 rows).
- Platforms: `HiSeq:HighOutput4K:Vn`, `HiSeq:HighOutput:V4`, `HiSeq:Rapid:V2`, `NovaSeq:S1`, `S1:XP`, `S2`, `S2:XP`, `S2-XP`, `SP`.
- Anomalies: `Release` contains typo `2020-09-310` (n=34) and Excel serial `44531` (`2021-12-01`). `AOPID` mixes `AOPID:` and `APOID:`.

### 3.7 `PancDB_Stanford_scRNA-seq_metadata_2022-06-15.xlsx` and `PancDB_Stanford_scRNASeq_metadata_2025-04-21.xlsx`
- Both share sheet `Sheet1` and exact 13 headers: `Donor ID`, `PI`, `Institute`, `Biosample`, `Reagent kit`, `Read length`, `Run type`, `Platform`, `Sequence raw data files`, `Sequence processed data files`, `Genome build`, `Processing steps`, `SAMP (Cell ID)`.
- **2022 file** (5.6 MB): `total_rows=1,048,576`, of which `1,046,584` rows have empty `Donor ID`; only `1,991` real cell rows across 6 donors (`HPAP-051/052/053/054/057/058`). Superseded by the 2025 file.
- **2025 file** (`6,046` data rows, `21` donors: `HPAP-051/052/053/054/057/058/059/062/063/065/074/075/077/079/081/090/106/116/118/121/124`).
- PI/Institute: `Seung K Kim` / `Stanford University`. Biosample: `Islet cells`.
- Reagent kit: `Smartseq 2`, `Read length=100`, `Paired-ended`.
- Platform column stores kit names: `NovaSeq 6000 S4 Reagent Kit` (4,055), `NovaSeq 6000 S2 Reagent Kit v1.5` (1,991).
- Genome build: `GRCh38`. Output: `.txt`.
- Exact `Processing steps`: `"STAR (alignment, filtering: --outFilterMultimapNmax 20, --outFilterMismatchNmax 999, --outFilterMismatchNoverLmax 0.04); htseq (count, GTF annotation with Ensembl 100 release genes)"`

### 3.8 `PancDB_scATAC-seq_metadata_2022-06-15.xlsx`
- Sheet: `PancDB_scATAC-Seq_metadata_0330` (`48` rows, `37` cols, `48` unique donors).
- Headers: `DonorID`, `PI`, `Institute`, `Biosample`, `SAMP`, `ReagentKit`, `ReadLength`, `DemuxReadLength`, `RunType`, `Platform`, `SequenceRawDataFiles`, `ProcessingSteps`, `GenomeBuild`, plus 24 `TenX.atac-count.*` camelCase columns (identical to README R267–R290).
- PI/Institute: `Klaus Kaestner` / `Upenn`. Biosample: `Islet cells`.
- ReagentKit: `10x Chromium single cell ATAC`.
- Pipeline/GenomeBuild: `cellranger-atac-2.0.0`, `hg38` (all 48 rows).
- Platforms: `HiSeq:HighOutput4K:Vn`, `NovaSeq:S1`, `S1:XP`, `S2`, `S2:XP`, `SP`. Raw read lengths include `51x8x24x51`, `51x8x16x51`, `50x8x24x49`, `50x8x16x49`, `150x8x16x150`; demux `50x50` or `50x49`.

### 3.9 `PancDB_snMultiome(ATAC+RNA)_Islets_metadata_2024-12-31.xlsx`
- Sheet: `pancDB-multiome-20241231.metada` (`49` rows, `70` cols, `49` unique donors).
- Headers: exact 70-column schema from README R602–R671 (`DonorID`, `PI`, `Institute`, `Biosample`, `ATAC_SAMP`, `GEX_SAMP`, `ATAC_AOPID`, `GEX_AOPID`, `ReagentKit`, `ATAC_Runs`, `GEX_Runs`, `ATAC_RunTypes`, `GEX_RunTypes`, `ATAC_Platforms`, `GEX_Platforms`, `ATAC_ReadLengths`, `GEX_ReadLengths`, `ATAC_DemuxReadLengths`, `GEX_DemuxReadLengths`, `ATAC_SequenceRawDataFiles`, `ATAC_Checksums`, `GEX_SequenceRawDataFiles`, `GEX_Checksums`, `Genome`, `Pipeline.version`, `Estimated.number.of.cells`, `Feature.linkages.detected`, `Linked.genes`, `Linked.peaks`, 19 `ATAC.*`, 22 `GEX.*`).
- PI/Institute: `Klaus Kaestner` / `University of Pennsylvania`. Biosample: `islets`.
- ReagentKit: `Chromium Next GEM Single Cell Multiome ATAC` *(truncated string lacking `+ Gene Expression`)*.
- Pipeline/Genome: `cellranger-arc-2.0.2`, `GRCh38` (all 49 rows).
- Read lengths: ATAC `50x49`, `51x51`, `100x100` (demux `50x49`, `50x50`, `51x51`); GEX `28x90`.
- Platforms: `NovaSeq:S2`, `NovaSeq-S2`, `S2:XP`, `S1`, `S1:XP`, `SP`. Checksums present on all 49 rows.

### 3.10 `PancDB_ScMultiome(ATAC+RNA)_Immune_metadata_2026-11-17.xlsx`
- Sheet: `Sheet1` (`71` rows, `70` cols, `32` unique donors).
- Headers: identical 70-column schema as Section 3.9.
- PI/Institute: `Golnaz Vahedi` / `University of Pennsylvania`.
- Biosample: `PLNH` (25), `Spleen` (22), `PLNT` (10), `PLNB` (6), `PBMC` (3), `spleen` (3, lowercase duplicate), `PLNs` (2).
- ReagentKit: `Chromium Next GEM Single Cell Multiome ATAC + Gene Expression`.
- Pipeline/Genome: `cellranger-arc-2.0.2` (70), `cellranger-arc-2.0.0` (1); `GRCh38` (71).
- Platforms: `NovaSeq600:S2`, `NovaSeq600:S1`, `NovaSeq600:SP` *(typo `600` for `6000`)*.
- Read lengths: ATAC `50x49`, GEX `28x90` (paired-end). Checksums present on all 71 rows.

### 3.11 `PancDB_TEA-seq_metadata_2025-01-24.xlsx`
- Sheet: `Sheet1` (`8` rows, `70` cols, `7` unique donors).
- Headers: identical 70-column schema as Section 3.9. *(No ADT library rows/columns present in this sheet despite TEA-seq name; `GEX_Runs` includes `FCSP_100_TEA_ADT_cDNA_Spleen` once.)*
- PI/Institute: `Golnaz Vahedi` / `University of Pennsylvania`. Biosample: `Spleen` (8).
- ReagentKit: `Chromium Next GEM Single Cell Multiome ATAC + Gene Expression`.
- Pipeline/Genome: `cellranger-arc-2.0.2`, `GRCh38` (all 8).
- Platforms: `NovaSeq600:SP`, `NovaSeq600:S1`. Read lengths: ATAC `50x49`, GEX `28x90`.

### 3.12 `PancDB_CITE-seq_metadata_2023-12-22.xlsx`
- Sheet: `draft_panc-db_metadata_sheet` (`92` rows, `17` cols, `18` unique donors; 46 paired RNA+ADT libraries).
- Headers: `DonorID`, `Biosample`, `PI`, `Institute`, `LibraryType`, `AssayGroupID`, `ReagentKit`, `ADTab`, `SeqRun`, `WellID`, `RunType`, `Platform`, `IndexPrimerSource`, `IndexPrimers1_2`, `ReadLength`, `DemuxReadLength`, `seqfiles`.
- PI/Institute: `Michael Betts` / `UPENN`.
- Biosample: `pLN-H` (34), `Spleen` (30), `MES` (16), `pLN-T` (6), `SMA` (6).
- LibraryType: `ADT` (46), `RNA` (46).
- ReagentKit: `Chromium_Next_GEM_Single_Cell_3p_HT_Kit_v3.1` (72), `Chromium_Next_GEM_Single_Cell_3p_Kit_v3.1` (20).
- ADTab (on ADT rows): `Biolegend-TotalSeqA-V1.0` (46).
- IndexPrimerSource: `Biolegend-TotalSeqA` (ADT), `10X-Dual-Index-Plate-TT` (RNA).
- Platforms/ReadLength: `NovaSeq-S4`, `NovaSeq-SP`, `NovaSeq-S1`; paired-end `29x91` (88 rows) or `30x27` (4 rows).
- No `DonorID` hyphen (`HPAP012`). No pipeline/genome/checksum columns.

### 3.13 `PancDB_sort-data_metadata_2022-06-15.xlsx`
- Sheet: `Sheet1` (`52` data rows + template R2, `18` cols, `52` unique donors).
- Headers: `HPAP ID`, `Culture start date`, `Culture harvest date`, `Biosample`, `Biosample type`, `Tissue prep`, `Submitter comment`, `Assay name`, `Equipment used`, `Softwares used`, `Data file location`, `File count`, `Data file names on`, `Output File type`, `SOP Link`, `Award/Grant#`, `Lab`, `University`.
- Lab/University: `Kaestner Lab` / `University of Pennsylvania`. Biosample: `Pancreatic islets` (`Primary`, `Cultured`).
- Submitter comment: `Medium-high purity islets (50-95%)`.
- Assay/Equipment/Software/Output: `FACS`, `Aria II or Astrios`, `FACSDiva from BD Biosciences`, `PDF` (layout/neg-ctrl/report). `SOP Link=Y`.

### 3.14 `PancDB_CyTOF_metadata_2022-11-27.xlsx`
- Sheet: `Sheet1` (`150` data rows + template R2, `23` cols, `150` unique donors).
- Headers: `HPAP ID`, `Award/Grant#`, `Lab`, `University`, `Biosample`, `Biosample type`, `Tissue prep`, `Islet isolation date`, `Islet staining date`, `Description`, `Submitter comment`, `Assay name`, `Equipment used`, `Softwares used`, `Data file location`, `File count`, `Data file names for raw data`, `Output file type` (raw), `Data file names for tSNE plot`, `Output file type` (tSNE), `Data file names for figure-pie plot`, `Output file type` (pie), `SOP link`.
- Lab/University: `Kaestner Lab` / `University of Pennsylvania`. Biosample: `Dispersed Islets` (`Primary cell`, `cultured`).
- Assay/Equipment/Software: `Flow CyTOF`, `CyTOF Mass Meter`, `Cytobank`.
- Outputs: `.fcs` (raw; 69 donors populated), `.pdf` (heatmap/tSNE; 70 donors populated, 5 noted `"Staining not ideal after gating hence no tSNE"`), `.jpg` (pie; 70 donors populated). `File count`: 3 (64), 2 (53), 0 (33).
- Submitter comment: `High purity (70%-95%)`. Note: `"Endocrine cell count started from HPAP-035 onwards"`. `SOP link=Y` (no URL in sheet; see `Data_Path`: `imaging-mass-cytometry?protocol=1`).

### 3.15 `PancDB_Imaging-mass-cytometry_metadata_2023-12-22.xlsx`
- Two sheets: `Sheet1 (2)` (`54` data rows + R2, `23` cols, `54` unique donors) and legacy `Sheet1` (`70` data rows + R2, `24` cols, `69` unique donors; includes extra `Award/Grant#` and trailing `Lab`/`University` cols, plus incomplete rows marked `DK, 7/13/2023?` / `DK`).
- `Sheet1 (2)` headers: `HPAP ID`, `Lab`, `University`, `Biosample`, `Biosample type`, `Tissue prep`, `Tissue pre-processing`, `Pancreas fixation date`, `Tissue section staining date`, `Description`, `Submitter comment`, `Assay name`, `Equipment used`, `Softwares used`, `Output File type`, `Data file location on`, `Total file count` ×3 (`HOP`/`BOP`/`TOP`), `Sample file name` ×3 (`HOP`/`BOP`/`TOP`), `SOP Available (Y/N)`.
- Lab/University: `Kaestner Lab` / `University of Pennsylvania`. Biosample: `Pancreatic islets` (`Primary`, `FFPE sections`, n=52; `Pending`, n=2).
- `Tissue pre-processing`: `"10mM ETDA, pH 9.2, 30min at 95deg"` *(typo `ETDA`)*.
- Equipment/Software/Output: `Fluidigm Hyperion`, `ImageJ`, `ome.tiff` (sample names show individual `.tiff` per metal/marker, e.g., `Dy161_CD20.tiff`, 37–46 files/ROI, typically 3 ROIs per HOP/BOP/TOP under `FFPE-Stain Panel 1`).
- `SOP Available=Y` (no URL in sheet; see `Data_Path`: `imaging-mass-cytometry?protocol=2`).

### 3.16 `PancDB_CODEX_metadata_2025-06-11.xlsx`
- Sheet: `20250611_PancDB_CODEX_metadata` (`343` rows, `20` cols, `191` unique donors; `153` donors with `Data status new == Available`).
- Headers: `HPAP ID`, `Biosample`, `RRID`, `Lab`, `University`, `Data status`, `Data status comment`, `Data status new`, `Data status new comment`, `Biosample type`, `pancreas region`, `Processing`, `Block ID`, `Section thickness`, `Assay name`, `Equipment`, `Data file`, `File type`, `Protocol DOI`, `Panel DOI`.
- Lab/University: `Powers & Brissova Research Group` / `Vanderbilt University Medical Center`.
- Biosample/Region: `Tail-of-pancreas` (128), `Body-of-pancreas` (89), `Head-of-pancreas` (75), `pancreas` (51).
- Processing & Section thickness: `4% PFA, OCT embedded` at `8 μm` (182 rows) and `FFPE` at `5 μm` (112 rows).
- Equipment: `PhenoCycler-Fusion (Akoya Biosciences)`. File type: `ome.tiff` (254), `qptiff` (40).
- `Protocol DOI` & `Panel DOI`:
  - 269 rows: `https://dx.doi.org/10.17504/protocols.io.36wgq7dryvk5/v1` and `https://zenodo.org/doi/10.5281/zenodo.10080470`.
  - **Autofill anomaly**: 25 FFPE rows increment monotonically in row order from `/v2` to `/v32` (skipping v4, v10, v13, v22, v25, v26) and `zenodo.10080471` to `zenodo.10080501` (exact pairs: `HPAP-004` v2/10080471, `HPAP-010` v3/10080472, ..., `HPAP-186` Tail v32/10080501). Treat `/v1` and `zenodo.10080470` as canonical unless verified externally.

### 3.17 `PancDB_BCRseq_metadata_2024-10-11.xlsx`
- Sheet `Format`: `322` data rows + template R2, `30` cols, `96` unique donors (`Control` 168, `T1DM` 134, `T2DM` 12, `T2DM/LADA` 4, `T1DM/MODY` 2, `T2 Control` 2).
- Headers: `HPAP ID`, `Sample`, `Technical replicate`, `Lab/PI`, `University`, `Donor group`, `GAD65`, `IA-2`, `mIAA`, `ZnT8`, `Biosample type`, `Tissue (e.g., SPL)`, `Sort (yes/no)`, `Sort markers`, `Template`, `Locus`, `Primer positions`, `Publication PMID (with method)`, `Cell input`, `ng input (per replicate)`, `link out to ADC?`, `Assay name`, `Output File type`, `File count`, `Raw data file location on`, `Sequence Raw Data Files`, `Sequencing kit`, `Sequencing run date`, `Notes`, `Link to SOP`.
- Lab/University: `Luning Prak Lab` / `University of Pennsylvania`.
- Assay parameters: `cryopreserved cells`, `SPL` (spleen), `Sort=no`, `Template=gDNA`, `Locus=IgH`, `Primer positions=FR1+JH`, `ng input=100ng` (288) or `200ng` (34), `fastq.gz` (2 files/replicate), `MiSeq Reagent Kit v3 (600-cycle)`.
- **`Publication PMID (with method)`**: `28829438`.
- **`Link to SOP`**: `https://hpap.pmacs.upenn.edu/explore/workflow/immunobiology?protocol=6`.
- `link out to ADC?`: `"In progress, link out to samples (not replicates)"`.
- **Stray tab `Sheet1`** (`40` nonempty rows, unlabelled header): contains 39 rows mixing `TRB` / `FR1+Jb` / PMID `32267929` / `protocol=7` with `IgH` filenames (`17p-004-Betts-2022-10-21-human-IgH-HPAP015...`) and `IgH` in col 25. Same stray tab appears in `PancDB_TCR-seq_metadata_2025-09-19.xlsx`.

### 3.18 `PancDB_TCR-seq_metadata_2025-09-19.xlsx`
- Sheet `Format`: `402` data rows, `30` cols, `93` unique donors (`Control` 244, `T1DM` 138, `T2DM` 12, `T2DM/LADA` 4, `T1DM/MODY` 4).
- **Row-order anomaly**: R1 contains the `(required)` template annotations and **R2** contains the actual column headers (same 30 headers as BCR-seq).
- Assay parameters: `Luning Prak Lab` / `University of Pennsylvania`, `cryopreserved cells`, `SPL`, `Sort=no`, `Template=gDNA`, `Locus=TRB`, `Primer positions=FR2+Jb`, `ng input=100ng` (238) or `400ng` (164), `fastq.gz` (2 files/rep), `MiSeq Reagent Kit v3 (600-cycle)`. Run dates up to Excel serial `45890` (`2025-08-21`).
- **`Publication PMID (with method)`**: `32267929`.
- **`Link to SOP`**: `https://hpap.pmacs.upenn.edu/explore/workflow/immunobiology?protocol=7`.
- **Stray tab `Sheet1`**: identical 39-row copy-paste artifact noted in Section 3.17.

### 3.19 Flow Cytometry Metadata Sheets (4 files, all dated `2024-05-30`)

Common schema (23 cols; `Tetramer` adds col 19 `Tetramer Mix Key`): `HPAP ID`, `Award/Grant#`, `Lab`, `University`, `Biosample`, `Biosample type`, `Tissue prep`, `Tissue treatment`, `Culture start date`, `Culture harvest date`, `Description`, `Submitter comment`, `Assay name`, `Equipment used`, `Softwares used`, `Output File type`, `Data file location`, `File count`, `Data file names on`, `Date of upload`, `Processing steps`, `Resulting file names`, `SOP Available (Y/N)`.

| File | Donors | Labs | Prep | Equipment | Software | Processing steps | Special notes |
|---|---:|---|---|---|---|---|---|
| `Flow-cytometry-Immune-lineage` | 90 | Betts Lab | fresh (48), frozen (42) | `BD FACSymphony` | `BD FACSDiva` | `none` (46); `Comepnsation parameters manually edited in FlowJo before data upload` (44) | Header sits on **R4** (R1 is a note; R5 template; R6 descriptions; R7 first donor). Path: `Flow cytometry - Immune lineage`. |
| `B-cell-studies_Flow-cytometry-for-B cells` | 91 | Betts Lab (48), Luning-Prak Lab (43) | frozen (50), fresh (40) | `BD LSRII` | `BD FACSDiva` | `none` (91) | Path: `B cell studies/Flow panels for B cells`. `Description`: `Compensated raw flow cytometry data`. |
| `T-cell-studies_Flow-cytometry-for-T-cells` | 72 (71 populated) | Locci Lab (38), Betts Lab (34) | fresh (47), frozen (24) | `BD LSRII` (55), `Cytek Aurora` (16) | `BD FACSDiva` | `none` (71) | Note: `"from HPAP-129 onward, the panel was starting to transition to the Cytek Aurora due to the BD LSRII maintenance no longer being supported by the Penn Flow Cytometry Core"`. |
| `T-cell-studies_Tetramer-Ag-specific-studies-by-FACS` | 76 | Betts Lab | fresh (44), frozen (32) | `BD Symphony` (42), `BD LSRII` (34) | `BD FACSDiva` | FlowJo manual compensation edit (42); `none` (34) | Exact `Tetramer Mix Key (Mix, PE Tetramer, BV421 Tetramer, BUV395 Tetramer)`: `A,InsB_10-18,GAD65_114-122,; B,IGRP_228-236,IGRP_265-273,; C,InsB_10-18,GAD65_114-122,EBV_BMLF1; D,IGRP_228-236,IGRP_265-273,PPI_15-24; E,InsB_10-18,GAD65_114-122,IAPP_5-13; F,EBV_BMLF1,Znt8_186-194,MelanA_26-35; G,IGRP_228-236,IGRP_265-273,EBV_BMLF1; H,EBV_BMLF1,Znt8_186-194,IA-2_797-805`. |

All four sheets list `Output File type=.fcs`, `Resulting file names=n/a`, `SOP Available=Y` (URLs in `README.xlsx` `Data_Path`: `immunobiology?protocol=1..4`).

### 3.20 `PancDB_UPenn_Perifusion_metadata_2023-08-18.xlsx`
- Sheet: `Sheet1` (`195` data rows + template R2, `18` cols, `HPAP-001`..`HPAP-195`).
- Headers: `HPAP ID`, `Lab`, `University`, `Biosample`, `Biosample type`, `Tissue prep`, `Culture start date`, `Culture harvest date`, `Description`, `Submitter comment`, `Assay name`, `Equipment used`, `Softwares used`, `Output File type`, `Data file location`, `File count`, `Data file names on`, `Date of upload`.
- Lab/University: `Pancreatic Islet Cell Biology Core- Stoffers` / `University of Pennsylvania`. Biosample: `Whole islets` (`Primary cell`, `Cultured`).
- Equipment: `BioLogic LP (BioRad)`.
- Softwares: `"Hormone content measured by StatLIA Enterprise 3.2, Data analyzed and pzfx files generated by Graphpad Prism 7, pptx files generated by Microsoft Powerpoint 2010, csv files generated by Microsoft Excel 2010"`.
- Output File type: `csv ; pdf` (135), `NO DATA` (22), `docx ; csv ; pptx ; pdf` (21), `docx ; csv ; pdf` (3), `Data pending` (2), `pdf` (1).
- Key comments: `500 islets` (13), `Glucagon undetectable` (5), `Amino acids was not added during glucose and IBMX interventions` (2 + 1 with undetectable hormones), `pptx and pdf files have the same content so we decided to drop the pptx files in future files` (1).

### 3.21 `PancDB_Vanderbilt_Perifusion_metadata_2023-12-22.xlsx`
- Sheet: `Sheet1` (`160` data rows + template R2, `24` cols, `160` unique donors; `97` with data).
- Headers: `HPAP ID`, `Award/Grant#`, `Lab`, `University`, `Biosample`, `Biosample type`, `Tissue prep`, `Tissue treatment`, `Culture start date`, `Culture harvest date`, `Description`, `Assays Performed`, `Type of INS assay`, `Type of GCG assay`, `Assay name`, `Equipment used`, `Softwares used`, `Output File type`, `Data file location`, `File count`, `Data file names on`, `Date of upload`, `SOP Available (Y/N)`, `Protocols.io links`.
- Lab/University: `Human Islet Phenotyping Program- Powers & Brissova Research Group` / `Vanderbilt University Medical Center`.
- **`Type of INS assay`** (n=97): `Mercodia ELISA (#10-1113-10)` (71), `Millipore RIA (#RI-13K)` (25), `Mercodia Ultrasensitive ELISA (#10-1132-01)` (1).
- **`Type of GCG assay`** (n=97): `Mercodia ELISA (10-1281-01)` (58), `Millipore RIA (#GL-32K)` (28), `Cisbio HTRF (62CGLPEH)` (11).
- Equipment: `Bio Rad Model 2110 fraction collector; Ismatec Model C.P. 78001-00 peristalsis pump`.
- Softwares: `"Hormone content measured by BMG Labtech CLARIOstar Plus plate reader, Data analyzed and pzfx files generated by Graphpad Prism, xlsx files generated by Microsoft Excel 2010"`.
- Output: `xlsx ; pdf` (97); `NO DATA` (63). All 97 uploaded on `2023-10-20` (`45219`).
- **Protocols.io DOIs**: `https://dx.doi.org/10.17504/protocols.io.bz7bp9in` (insulin) and `https://dx.doi.org/10.17504/protocols.io.bz9zp976` (glucagon).
- *Path discrepancy*: metadata sheet lists `Islet Studies/Islet physiology studies/Perifusions`, whereas `README.xlsx` and local files use `Islet Studies/Islet physiology studies/Islets to Vanderbilt/Islet perifusion at Vanderbilt`.

### 3.22 `PancDB_Oxygen-Consumption_metadata_2023-08-18.xlsx`
- Sheet: `Sheet1` (`193` data rows + template R2, `18` cols, `193` unique donors).
- Headers: same 18 columns as UPenn Perifusion (Section 3.20).
- Lab/University: `Pancreatic Islet Cell Biology Core- Stoffers` / `University of Pennsylvania`. Biosample: `Whole islets` (`Primary cell`, `Cultured`).
- Assay: `Respirometry with perifusion` (`"quenching phosphorescence method to allow simultaneous measurement of oxygen consumption and hormone secretion rates"`).
- Equipment: `OxyLED (Oxygen Enterprises Ltd.)`.
- Softwares: `"Oxygen tension measured by OxyLED, Hormone content measured by StatLIA Enterprise 3.2, Data analyzed and pzfx files generated by Graphpad Prism 7, pptx files generated by Microsoft Powerpoint 2010, csv files generated by Microsoft Excel 2010"`.
- Submitter comments note batch/hardware changes: `"Upgraded OxyLED system for all future experiments"` (n=1), `"System maintenance; New batch of PdG4 acquired, used for all future experiments"` (n=1), `"Sodium azide effect was not recorded due to minor technical issue"` (n=1), `"Rate of oxygen consumption very low"` (n=2), `"Recording noisy"` (n=1).
- Output: `xlsx; pdf` (105), `NO DATA` (21), `Data pending` (6). Upload dates through `2025-08-11` (`45880`).

### 3.23 `PancDB_Calcium-Imaging_metadata_2023-05-24.xlsx`
- Sheet: `Sheet1` (`101` data rows + template R2, `21` cols, `101` unique donors).
- Headers: `HPAP ID`, `Award/Grant#`, `Lab`, `University`, `Biosample`, `Biosample type`, `Tissue prep`, `Tissue treatment`, `Culture start date`, `Culture harvest date`, `Description`, `Submitter comment`, `Assay name`, `Equipment used`, `Softwares used`, `Data file location on`, `File count`, `Data file names on`, `Output File type`, `Date of upload`, `SOP Available (Y/N)`.
- Lab/University: `Pancreatic Islet Cell Biology Core- Stoffers` / `University of Pennsylvania`.
- `Tissue prep`/`Tissue treatment`: `Cultured` (92), `media changed to RPMI with 10mM glucose` (91 combined casings).
- Equipment: `Zeiss Axio Observer.Z1`. Softwares: `Axiovision Software, MsOffice 2010, GraphPad Prism 7`.
- Biosample: `Intact Islets` (50), `Whole Islets` (26), `Whole and Dispersed Islets` (8), combinations with sorted alpha/beta cells (10), `NA` (7).
- Output: `xlsx, pdf` (52), `csv, xls, pzf, ppt, pdf` (28), `NA` (21).
- SOP URL (col 20, n=80): `https://hpap.pmacs.upenn.edu/explore/workflow/islet-physiology-studies?protocol=3`.

### 3.24 `PancDB_Patch-seq_patching_metadata_2023-12-22.xlsx`
- Sheet `metadata` (`45` data rows + template R2, `23` cols, `44` unique donors starting at `HPAP-051`) + Sheet `Annotation` (`21` rows defining fields).
- Headers: `HPAP ID`, `Award/Grant#`, `Lab`, `University`, `Biosample`, `Biosample type`, `Tissue prep`, `Culture start date`, `Culture harvest date`, `Description`, `Submitter comment`, `Assay name`, `Equipment used`, `Softwares used`, `Output file type`, `File count`, `Raw data file location`, `Raw data file names on`, `Analysis steps`, `Analysis data file location`, `Analysis file name`, `Date of upload`, `SOP Available (Y/N)`.
- Lab/University: `MacDonald Lab` / `University of Alberta`. Biosample: `Dispersed single islets cells` (`Primary cell`, cultured 1–4 nights).
- Equipment: `HEKA EPC10 double amplifier (HEKA Instruments Inc., Lambrecht/Pfalz, Germany)`.
- Softwares: `PatchMaster(v1.2) and FitMaster(v2x90.5) (HEKA Instruments Inc., Lambrecht/Pfalz, Germany)`.
- Output: `asc; xlsx` (43), `asc; txt; xlsx` (1).
- Analysis steps: `"Raw recordings traces acquired in PatchMaster are opened in FitMaster for analysis; analysis includes capacitance increase, ion channel current amplitue, curve fitting"`.
- Submitter comment: patched cells collected in lysis buffer and sent to Stanford for single-cell sequencing.
- Paths: `Files/Islet Studies/Islet physiology studies/Electrophysiology/Patch-Seq studies/Patch-Seq recording` and `.../Patch-Seq data analysis`. `SOP Available=Y` (36 rows; URL in `Data_Path`: `islet-physiology-studies?protocol=10`).

---

## 4. `04.Clinical/Donor_Summary_222.xlsx` — All 14 Sheets

Donor ID range: `HPAP-001` to `HPAP-223` (missing `HPAP-170`, matching `PancDB_Donors.xlsx`).

| # | Sheet Name | Data Rows | Cols | Unique Donors | Exact Columns |
|---:|---|---:|---:|---:|---|
| 1 | `donor` | 222 | 89 | 222 | Listed in Section 4.1 |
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

### 4.1 Sheet 1 `donor` — All 89 Columns

`[0] donor_ID`, `[1] rrid`, `[2] recovery_opo`, `[3] donor_ID_second`, `[4] unos_ID`, `[5] sex`, `[6] weight_kg`, `[7] height_cm`, `[8] bmi`, `[9] age_years`, `[10] race`, `[11] hba1c`, `[12] clinical_diagnosis`, `[13] disease_duration`, `[14] aab_gada_level`, `[15] aab_gada`, `[16] aab_ia_2_level`, `[17] aab_ia_2`, `[18] aab_iaa_level`, `[19] aab_iaa`, `[20] aab_znt8_level`, `[21] aab_znt8`, `[22] allocation_via`, `[23] dbd`, `[24] dcd`, `[25] admission_datetime_est`, `[26] cross_clamp_datetime_est`, `[27] abo_rh`, `[28] cause_of_death`, `[29] preservation_solution`, `[30] mechanism_of_injury`, `[31] cardiac_arrest`, `[32] cardiac_arrest_downtime`, `[33] liver_pancreas_removal_time_minutes`, `[34] cpr`, `[35] cpr_time`, `[36] estimated_downtime_minutes`, `[37] blood_culture`, `[38] phs_high_risk`, `[39] acute_lung_injury`, `[40] donor_card_display`, `[41] curator_discretion`, `[42] surgical_history`, `[43] past_clinical_record`, `[44] avg_low_bp_during_hospitalization_duration_minutes`, `[45] avg_low_bp_in_OR_duration_minutes`, `[46] avg_HR_in_OR`, `[47] abg_ph_range`, `[48] avg_bp_during_hospitalization_sys`, `[49] avg_bp_during_hospitalization_dias`, `[50] avg_low_bp_during_hospitalization_sys`, `[51] avg_low_bp_during_hospitalization_dias`, `[52] avg_bp_in_OR_sys`, `[53] avg_bp_in_OR_dias`, `[54] avg_low_bp_in_OR_sys`, `[55] avg_low_bp_in_OR_dias`, `[56] initial_aab_screen_npod_gada_65`, `[57] initial_aab_screen_npod_ia_2`, `[58] c_peptide_ng_ml`, `[59] proinsulin`, `[60] total_islet_yield_IEQ`, `[61] islet_distribution_penn_IEQ`, `[62] islet_distribution_vanderbilt_IEQ`, `[63] islet_distribution_stanford_IEQ`, `[64] islet_distribution_alberta_IEQ`, `[65] cold_ischemia_time_DDHHMMSS`, `[66] dcd_donor_warm_ischemia_time_DDHHMMSS`, `[67] pancreas_condition`, `[68] pancreas_weight_trimmed_grams`, `[69] islet_viability_percent`, `[70] gsir_si`, `[71] dna_content_ng_per_IEQ`, `[72] endotoxin_eu_per_ml`, `[73] sterility_test`, `[74] biopsy_islet_isolation_datetime_est`, `[75] intra_ductal_enzyme_infusion_datetime_est`, `[76] ieq_per_gram_pancreas`, `[77] alpha_cell_count`, `[78] beta_cell_count`, `[79] delta_cell_count`, `[80] epsilon_cell_count`, `[81] pp_cell_count`, `[82] b_cell_count`, `[83] macrophage_count`, `[84] NK_cell_count`, `[85] t_cell_count`, `[86] total_immune_cells`, `[87] prs_score`, `[88] score_sans_hla`.

Key distributions and completeness in `donor`:
- `sex`: Male (120), Female (102).
- `race`: Caucasian (127), Hispanic (47), African American (39), Asian (5), Biracial (3), American Indian or Alaska Native (1).
- `clinical_diagnosis` (12 raw strings): `T1D control` (62), `T2DM` (55), `T1DM` (47), `T2D control` (47), `T1DM (recent DKA)` (3), `T2DM Gastric bypass` (2), `T2DM polycystic ovaries` (1), `Recent T1DM Unsuspected` (1), `T1DM or MODY, undetermined` (1), `T2DM (? prediabetic)` (1), `T1DM Recent onset` (1), `T2D control (gestational diabetes)` (1).
- `allocation_via`: `nPOD` (123), `UPENN` (98), blank (1). `dbd`: Yes (189). `dcd`: Yes (30).
- Binary AAB positivity flags: `aab_gada` = 1 (45/222), `aab_ia_2` = 1 (21/222), `aab_iaa` = 1 (29/222), `aab_znt8` = 1 (12/222).
- Completeness: `c_peptide_ng_ml` (216/222), `hba1c` (215/222), `total_islet_yield_IEQ` (205/222), `gsir_si` (201/222), `prs_score` (116/222), `score_sans_hla` (116/222), `proinsulin` (**0/222**).
- `aab_*_level` denominator format (`value/cutoff`, n=216):
  - `aab_gada_level`: `/20` (216).
  - `aab_ia_2_level`: `/5` (216).
  - `aab_iaa_level`: `/0.010` (175), `/0.01` (40), **`/0.001` (1: `masked donor`, value `value/0.001`, flag `0`)**.
  - `aab_znt8_level`: `/0.020` (172), `/0.02` (43), **`/0.010` (1: `masked donor`, value `value/0.010`, flag `0`)**.

### 4.2 Sheet 4 `aab_lookup` — Exact Cutoff Rows

| Row | `aab` | `cutoff` |
|---:|---|---:|
| R1 | `aab` | `cutoff` |
| R2 | `GADA-65` | `20` |
| R3 | `IA-2` | `5` |
| R4 | `Insulin AAB` | `0.01` |
| R5 | `ZnT8` | `0.02` |

### 4.3 Summary of Remaining Sheets (2, 3, 5–14)

- `hla`: `class` 2 (2,473) / 1 (1,459); `assay_type`: `RT-PCR` (2,695), `NGS` (1,224), `SSO` (13); `source_org`: `OPO` (2,697), `UPENN` (1,235). Loci include `A/B/C` (341 each), `DQA1/DQB1` (326 each), `DPB1` (323), `DR` (216), `Bw4/Bw6` (213 each), `DR51/DR53` (211 each), `DPA1/DR52` (210 each), `DRB1` (123), `DRB3` (103), `DRB4` (99), `DRB5` (84), plus inconsistent labels (`DQB`, `DQA`, `DPB`, `Bw`, `DPB Ambiguity`, `DRW`, `DPA`).
- `confirmatory_results`: 4 rows per donor (`GADA-65`, `IA-2`, `Insulin AAB`, `ZnT8`), 215 donors.
- `family_medical_history`: `Diabetes` (126), `CAD` (76), `Auto immune disease` (24), `Others` (1).
- `infectious_disease_serology`: 10 standardized/variant result strings (`Non-Reactive`, `Negative`, `Positive`, `Not-Determined`, `Undetected`, `Pending`, etc.).
- `interventions`: `Before organ recovery` (621), `Intraoperative transfusion` (332).
- `islet_quality_yield`: `High` (158), `Low` (142), `Medium` (62), `Very Low` (46), `Very High` (14).
- `laboratory_panel`: 87 unique `lab_test` strings (units/reference ranges embedded in test names, e.g., `Glucose(65-150 mg/dL)`).
- `medical_history`: `Type of Diabetes` (194), `Hypertension` (105), `Hyperlipidemia` (72), `Autoimmune disease` (48), `CAD` (46), `History of Cancer` (45).
- `medical_history_medications`: contains typos (`Hyptertension`, `Ceiliac diasease`) and free-text `compliance` strings.
- `organs_rec_disc`: `Pancreas` (218), `Kidney` (209), `Liver` (191), `Heart` (113), `Lung` (110), `Intestine` (12), `Right Lung` (2), `Left Lung` (1); `recovered` (844), `discarded` (12).
- `urinalysis`: `Glucose` (694), `Ketones` (4); `measure_num` 1–11.

---

## 5. `05.Islet_Physiology/extracted/hpapdata/` — File Schemas, Units, and Stimuli

Total: **769 files** across **187 donors** (`.xlsx`: 398, `.pdf`: 192, `.csv`: 179).

| Assay | Directory under `<DONOR>/` | Files | Donors | Format |
|---|---|---:|---:|---|
| UPenn Perifusion | `Islet Studies/Islet physiology studies/Perifusions` | 179 | 179 | `.csv` |
| Vanderbilt Perifusion | `Islet Studies/Islet physiology studies/Islets to Vanderbilt/Islet perifusion at Vanderbilt` | 97 | 97 | `.xlsx` |
| Oxygen Consumption (OCR) | `Islet Studies/Islet physiology studies/Oxygen consumption` | 109 | 109 | `.xlsx` |
| Calcium Imaging | `Islet Studies/Islet physiology studies/Calcium imaging` | 192 + 192 | 82 | `.xlsx` + `.pdf` |

### 5.1 UPenn Perifusion (`179` CSV files, `179` donors)

- **Header variants (2)**:
  1. **2-row header** (`155` donors, e.g., `HPAP-012`, `HPAP-021`, `HPAP-033`–`HPAP-219`):
     - R1: `Time (min)` | `Stimulus` | `Insulin Release,` | `Glucagon Release` | `DNA content` | `Insulin Content` | `Glucagon Content`
     - R2: `""` | `""` | `(ng/100 islets/min)` | `(pg/100 islets/min)` | `(ng/islet)` | `(ng/islet)` | `(pg/islet)`
  2. **1-row header** (`24` donors: `HPAP-001`–`HPAP-011`, `HPAP-013`–`HPAP-020`, `HPAP-022`, `HPAP-024`, `HPAP-026`, `HPAP-027`, `HPAP-029`):
     - R1: `Time (min)` | `Stimulus` | `Insulin Release (ng/100 islets/min)` | `Glucagon Release (pg/100 islets/min)` | `DNA content (ng/islet)` | `Insulin Content  (ng/islet)` *(double space)* | `Glucagon Content (pg/islet)`
- **Units**: insulin release `ng/100 islets/min`; glucagon release `pg/100 islets/min`; DNA content `ng/islet`; insulin content `ng/islet`; glucagon content `pg/islet` (content columns populated in first data row only when present).
- **Content column completeness**: DNA content `25/179`, Insulin content `84/179`, Glucagon content `71/179`.
- **Sampling grid & time range**: `dt = 1.0 min`.
  - `t = 20..160 min` (141 rows): `161` donors.
  - `t = 20..159 min` (140 rows): `18` recent donors (`HPAP-196`, `HPAP-197`, `HPAP-198`, `HPAP-199`, `HPAP-200`, `HPAP-202`, `HPAP-205`, `HPAP-206`, `HPAP-207`, `HPAP-208`, `HPAP-209`, `HPAP-210`, `HPAP-211`, `HPAP-213`, `HPAP-214`, `HPAP-217`, `HPAP-218`, `HPAP-219`).
- **Standard stimulus protocol** (176/179 donors; verbatim typo `"Amino acid Mixure"` across all files):
  1. `No Stimuli`: `t=20..29` (10 rows)
  2. `Amino acid Mixure, 4 mM`: `t=30..60` (31 rows)
  3. `Amino acid Mixure, 4 mM + Glucose, 3 mM`: `t=61..80` (20 rows)
  4. `Amino acid Mixure, 4 mM + Glucose, 16.7 mM`: `t=81..100` (20 rows)
  5. `Amino acid Mixure, 4 mM + Glucose, 16.7 mM + IBMX, 0.1 mM`: `t=101..120` (20 rows)
  6. `No Stimuli`: `t=121..140` (20 rows)
  7. `KCl, 30 mM`: `t=141..160` (20 rows; 19 rows for the 18 `t_end=159` donors)
- **Protocol variant** (`3` donors: `HPAP-021`, `HPAP-022`, `HPAP-024`): steps 3–5 omit AAM and read `Glucose, 3 mM`, `Glucose, 16.7 mM`, and `Glucose, 16.7 mM + IBMX, 0.1 mM`.
- **Other anomaly**: `HPAP-034` has 3 trailing blank CSV rows. Some donors (e.g., `HPAP-012`, `HPAP-021`) have empty hormone values on row `t=160`.

### 5.2 Vanderbilt Perifusion (`97` XLSX files, `97` donors)

- **Sheet sets (2)**:
  - `('Graphs', 'Insulin Results', 'Glucagon Results')`: `95` donors.
  - `('Graphs', 'Glucagon Results')`: `2` donors (`HPAP-032`, `HPAP-055` lack `Insulin Results`).
- **`Graphs` legend (identical across all 97 files)**:
  - `G 5.6 = 5.6 mM Glucose`
  - `G 16.7 = 16.7 mM Glucose`
  - `G 16.7 + IBMX 100 = 16.7 mM Glucose + 100 uM IBMX`
  - `G 1.7 + Epi 1 = 1.7 mM Glucose + 1 uM epinephrine`
  - `KCl 20 = 5.6mM Glucose + 20 mM KCl`
- **Column headers & units** (R1; R2 blank; R3–R52 fractions 1–50):
  - `Insulin Results`: `Fraction` | `Time (min)` | `Stimulus` | `Insulin  (ng/mL)` | `Insulin (ng/100 IEQs/min)` | `Insulin (% content/min)`
  - `Glucagon Results`: `Fraction` | `Time (min)` | `Stimulus` | `Glucagon  (pg/mL)` | `Glucagon (pg/100 IEQs/min)` | `Glucagon (% content/min)`
  - Footer (typically R54–R56): `Islet extract` total hormone content (`Insulin ng/mL`, `Content (ng)`, `Content (ng/IEQ)`, `Corrected for IEQ`; glucagon in `pg/mL`, `pg`, `pg/IEQ`). Some sheets include `Preperi IEQ` / `Postperi IEQ`.
  - First fraction's `Stimulus` cell embeds donor annotation (e.g., `5.6 mM Glu, AAB-29yM-HPAP-003`).
- **Stimulus protocol** (50 fractions, `dt = 3 min`, `t = 3..150 min`):
  1. `5.6 mM Glu`: fr 1–3 (`t=3..9`)
  2. `16.7 mM Glu`: fr 4–13 (`t=12..39`)
  3. `5.6 mM Glu`: fr 14–20 (`t=42..60`)
  4. `16.7 mM Glu + 100 uM IBMX`: fr 21–23 (`t=63..69`)
  5. `5.6 mM Glu`: fr 24–30 (`t=72..90`)
  6. `1.7mM Glu + 1 uM Epinephrine/HCl`: fr 31–33 (`t=93..99`)
  7. `5.6 mM Glu`: fr 34–40 (`t=102..120`)
  8. `5.6 mM Glu + 20 mM KCl`: fr 41–43 (`t=123..129`)
  9. `5.6 mM Glu`: fr 44–50 (`t=132..150`)
- **Anomalies**:
  - `26` `Glucagon Results` sheets contain literal label `"16.7 mM Glu C3:C13"` at `t=33` (fraction 11).
  - `1` donor contains `"5.6 mM Glu*"` at `t=33..39` on both hormone sheets.
  - Lower-limit floor clamping observed: `masked donor` glucagon clamped at exact `20.0 pg/mL` (multiple fractions); `masked donor` glucagon repeats min `0.693 pg/mL` (7 fractions).
  - `masked donor` `Glucagon (pg/mL)` equals `Glucagon (pg/100 IEQs/min)` numerically.

### 5.3 Oxygen Consumption / OCR (`109` XLSX files, `109` donors)

- **Sheet sets (2)**:
  - `('Calculations', 'Variable Factors')`: `108` donors.
  - `('Sheet1',)`: `1` donor (`HPAP-021`, no `Variable Factors` sheet).
- **Column headers & units** (R1 name, R2 unit):
  - Standard (`106` `Calculations` + `HPAP-021` `Sheet1`): `Time (min)` | `Inflow PO2 (Torr)` | `Outflow PO2 (Torr)` | `Calculated OCR (nmol/min/100 islets)`.
  - Variant headers: `HPAP-061` has blank col 2 header/unit; `HPAP-080` has `Outflow` with blank unit.
- **`Variable Factors` keys** (present in all 108 files):
  - R1: `Number of Islets` (modal `1000` [n=57], `1200` [n=12], `1100`/`800`/`500` [n=4 each], range `450`–`1200+`).
  - R2: `Flow Rate` (modal `60 µl/min` [n=70], `55 µl/min` [n=14], `59`/`65 µl/min` [n=3 each], plus unit-less `'60'` [2], `'58'` [1], `'58 ul/min'` [1], decimals `53.125`–`72.92 µl/min`).
  - R3: `Average Inflow PO2` (Torr).
- **Sampling grid**: `dt = 0.1667 min` (`10 s`) across **all 109 files**; `t_min = 0.0`, `t_max = 314.5 min`; modal length `1,153` data rows (`71/109` files, ~192 min).
- **Stimuli**: **No stimulus column or injection timestamps exist inside the `.xlsx` data files.** Only metadata/figure PDFs record protocol stages (metadata notes `"Sodium azide effect"` once).
- **Cell anomalies**: `HPAP-183` row 3 contains strings `'HPAP183b'` and `'HPAP183data'` in PO2 columns; single occurrences of `'Data Collection Starts at 20min'`, `'*remaining data absent due to minor technical issue'`, `'Average 163.18'`, and `'#VALUE!'`.

### 5.4 Calcium Imaging (`192` XLSX + `192` PDF files, `82` donors)

- **Filename patterns (2)**:
  - `HPAP-XXX_Calcium-imaging-Whole-islets_RunN_data.xlsx` (`113` files)
  - `HPAP-XXX_Calcium-imaging-Whole-islets-RunN_data.xlsx` (`79` files)
- **Sheets per workbook**: `1` (all 192 files). Sheet names vary: `Islet 1` (65), `Islet 2` (64), `Islet 3` (21), `Islet Run 1` (13), `Islet Run 2` (8), `Islet Run 3` (8), `Islet Run 4` (5), `Islet 4` (3), `Whole Islets 1` (2), `Whole Islets 2` (2), `Whole Islets 3` (1).
- **Header variants (3)**:
  - Standard (`190` files): R1 `Background Corrected` (across region cols); R2 `340/380`; R3 `Time Stamp` | `Condition` | `Region 1` .. `Region K`.
  - `HPAP-001` (`1` file): starts at `Region 2` (`Region 2`, `Region 3`).
  - `HPAP-063` Run3 (`1` file): Excel autofill bug produces R2 labels `['340/380', '340/380', '340/380', '340/381', '340/382']`.
- **Units & ROI counts**:
  - Values: background-corrected Fura-2 fluorescence ratio (`340/380`).
  - `Time Stamp`: Excel fractional day (`value * 86400 = seconds`, `value * 1440 = minutes`). Modal `dt = 10.0 s` (`133/192` files); some early files show a short first interval (e.g., `1.77 s -> 2.31 s -> 12.31 s -> 22.31 s`) before settling at `10.0 s`. Typical trace length `316`–`334` rows.
  - Number of Region (ROI) columns ranges `1`–`13` (mode `3` [n=48], `6` [n=35], `2` [n=31]).
- **Standard stimulus sequence** (after label normalization):
  `No Substrate` → `Amino Acid Mix 4mM (AAM)` → `3mM Glucose + AAM` → `16.7mM Glucose + AAM` → `No Substrate` → `KCl, 30mM`.
- **All 22 distinct `Condition` labels observed**:
  - Standard/variant spellings: `No Substrate` (379), `KCl, 30mM` (187), `3mM Glucose + AAM` (176), `16.7mM Glucose + AAM` (174), `Amino Acid Mix 4mM (AAM)` (126), `Amino Acid Mix (AAM) 4mM` (34), `AAM, 4mM` (16), `G3, 3mM Glucose` (16), `G16.7, 16.7mM Glucose` (15), `Amino Acid Mix, 4mM (AAM)` (12), `16.7mM Glucose` (2, `HPAP-135` omits AAM), `4mM Glucose + AAM` (1, `HPAP-002`).
  - Recording events / typos: `10 seconds` (10), `Pause` (7), `10s` (1), `Amino Acid Mix , 4mM (AAM)` (1), `Amino acid Mix, 4mm (AAM)` (1), `Amino Acid Mimx, 4mM (AAM)` (1), `No Substrat` (1), `No Substrate:  33.71min  Clicked Button:` (1), `KCl, 30mM:  46.92min  Clicked Button:` (1), `Pause:  51.00min  ExecutionInformation: Pause\r\nResume:  54.77min  ExecutionInformation: Resume` (1).
  - Non-standard sequences: `3` files omit final KCl; `3` files omit the washout `No Substrate` before KCl; `HPAP-058` repeats `3mM Glucose + AAM` twice.
- **Confirmed duplicate trace pairs (3 — must be flagged in QC)**:
  1. `HPAP-002` Run1 vs `HPAP-003` Run1: `1,938 / 1,938` overlapping numeric ratio cells match within `5e-7` (`max_abs_diff = 4.99802e-07`, 6-decimal rounding). `HPAP-002` has `400` rows (ends at `No Substrate`, `4mM Glucose + AAM`, no KCl); `HPAP-003` has `326` rows with different timestamps (`1.77, 2.31, 12.31 s...`, matching `HPAP-001/004`) and different condition labels (`3mM Glucose + AAM`, `KCl, 30mM`).
  2. `HPAP-100` Run1 vs Run2 (`Islet 1` vs `Islet 2`): `1,590 / 1,590` numeric cells identical (`max_abs_diff = 0`, `322` rows each).
  3. `HPAP-135` Run1 vs Run2 (`Islet 1` vs `Islet 2`): `966 / 966` numeric cells identical (`max_abs_diff = 0`, `325` rows each).

---

## 6. Consolidated External Identifiers (DOIs, PMIDs, dbGaP)

Extracted across all 29 parsed workbooks in `PancDB_metadata.zip`:

| Assay | Identifier Type | Exact Value(s) |
|---|---|---|
| CODEX | Protocol DOI (canonical) | `https://dx.doi.org/10.17504/protocols.io.36wgq7dryvk5/v1` *(25 FFPE rows autofill `/v2`..`/v32`)* |
| CODEX | Panel DOI (canonical) | `https://zenodo.org/doi/10.5281/zenodo.10080470` *(25 FFPE rows autofill `10080471`..`10080501`)* |
| Vanderbilt Perifusion (Insulin) | Protocol DOI | `https://dx.doi.org/10.17504/protocols.io.bz7bp9in` |
| Vanderbilt Perifusion (Glucagon) | Protocol DOI | `https://dx.doi.org/10.17504/protocols.io.bz9zp976` |
| BCR-seq (`IgH`, FR1+JH) | Publication PMID | `28829438` |
| TCR-seq (`TRB`, FR2+Jb) | Publication PMID | `32267929` |
| Whole Exome Sequencing (WES) | dbGaP Study | `phs002465.v2.p1` (`https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs002465.v2.p1`) |
| PANC-DB SOP Pages | Workflow URLs | `immunobiology?protocol=1,2,3,4,6,7,8`; `islet-molecular-phenotyping-studies?protocol=1,2,3,5,8,9*` (*`hpap-test`*); `islet-physiology-studies?protocol=1,2,3,10`; `imaging-mass-cytometry?protocol=1,2` |
