# Pancreas Epigenomics, Bulk RNA-seq, Methylome, and Browser Reference

Exact parameters, metadata schemas, host status, release milestones, repositories, and citations extracted from `_inventory/pancdb_analysis_inventory.md` and `_inventory/local_sop_and_schema_inventory.md`. No values outside those inventories are assumed.

---

## 1. Bulk RNA-seq Pipeline Parameters & Metadata

### 1.1 Official WDL Pipeline (`faryabiLab/dockerize-workflows`)
- Workflow files: `workflows/rna_seq/rnaseq.wdl` and `make_bigWig.wdl`
- Repository: `https://github.com/faryabiLab/dockerize-workflows`

| Stage | Tool & Version | Exact Flags / Notes |
|---|---|---|
| Trimming & QC | `TrimGalore v0.6.10` + `cutadapt` + `FastQC` | `-q 15 --paired --fastqc --phred33 --gzip --stringency 5 --illumina -e 0.1 --length 20` (omit `--paired` for single-end) |
| Alignment | `STAR v2.7.10b` | `--outFilterType BySJout --outFilterIntronMotifs RemoveNoncanonicalUnannotated --alignIntronMax 100000 --outSAMstrandField intronMotif --outSAMunmapped Within --chimSegmentMin 25 --outSAMtype BAM Unsorted` |
| Alignment filter | `samtools` | `-F 4 -f 2`, MAPQ `-q 20`, `fixmate -r`, scaffold removal via `ChromNoPatch.txt` (omit `-f 2` / `fixmate -r` for single-end) |
| Duplicate marking | `Picard v3.1.0` `MarkDuplicates` | `VALIDATION_STRINGENCY=SILENT`, followed by `samtools -F 516` |
| Blacklist filter | `bedtools v2.31.0` | Optional `intersect -v` |
| Quantification | `subread featureCounts v2.0.2` | `-t exon -g gene_id -s 1` (add `-O -p` for paired-end) |
| Tracks | `make_bigWig.wdl` | Normalized BedGraph → BigWig |
| Purity QC | `MuSiC` (V2.1.0 standard) | Sorted beta: `beta >= 70%`; sorted alpha: `alpha >= 85%` |

### 1.2 UPenn Bulk RNA-seq Metadata (`PancDB_RNA-seq_metadata_2026-07-16.xlsx`)
- Sheet: `PancDB_RNA-seq_metadata_Oct2022` (`315` rows, `14` cols, `128` unique donors)
- Headers: `DonorID`, `PI`, `Institute`, `Biosample`, `SAMP`, `AOPID`, `ReagentKit`, `Run`, `RunType`, `Platform`, `ReadLength`, `DemuxReadLength`, `SequenceRawDataFiles`, `md5sums`
- PI / Institute: `Klaus Kaestner` / `Upenn`
- Biosample counts: `alpha` (114), `exocrine` (108), `beta` (93)
- RunType: `single-ended`; raw read length `100` / `101`, demux `100`
- ReagentKit counts: `NEBNext-Ultra-II-Directional-RNA` (213), `Clontech-Pico` (35), `NEBNext-Ultra-II-Directional-RNA-UMI` (33), `riboZero+truSeqStranded` (32), `UNKNOWN` (1), `RiboStrandedHT-truSeq` (1)
- Platforms: `NovaSeq:S2`, `NovaSeq:S1`, `NovaSeq:S1:XP`, `NovaSeq:SP`, `NovaSeq:SP:XP`, `NovaSeqX+:B1` (33 rows), `HiSeq:HighOutput4K:Vn`
- Checksums: `md5sums` populated on `136/315` rows
- Missing columns: no processed files, genome build, or processing steps recorded in this sheet
- SOP: `imp_p6.html` / `Bulk RNA sequencing.pdf` (Kaestner Lab, modified `2024-08-26`, 250k–500k cells, Illumina TruSeq Stranded Total RNA Gold)

### 1.3 Stanford Bulk RNA-seq Metadata (`PancDB_Stanford_RNA-seq_metadata_2022-06-15.xlsx`)
- Sheet: `Sheet1` (`6` rows, `12` cols; `HPAP-051`, `HPAP-053`, `HPAP-057`)
- Headers: `DonorID`, `Lab/PI`, `Institute`, `Biosample`, `ReadLength`, `RunType`, `Platform`, `SequenceRawDataFiles`, `SequenceProcessedDataFiles`, `GenomeBuild`, `ProcessingSteps`, `RawFilesLoctionOnPancdb` *(sic)*
- PI / Institute: `Seung Kim` / `Stanford University`
- Biosample: `Islet alpha cells` (3), `Islet beta cells` (3); `HiSeq4000`, `paired-ended`, read length `100`; output `.txt`; `GRCh38`
- SOP: `Stanford_bulk_RNAseq.html` (Kim Lab, SMARTer Stranded Total RNA-Seq Kit v2)
- Exact `ProcessingSteps` string in sheet:
  `"STAR(--outFilterMulitmapNmax 20; --outFilterMismatchNmax 10; --outFilterMismatchNoverLmax 0.3) RSEM(--star -p 8 --paired-end --star-gzipped-read-file --no-bam-output --keep-intermediate-files)"` *(verbatim typo `Mulitmap` in source)*

---

## 2. Bulk ATAC-seq Pipeline Parameters & Metadata

### 2.1 Official WDL Pipeline (`faryabiLab/dockerize-workflows`)
- Workflow files: `workflows/chip_atac_seq/chipseq.wdl` and `peak_calling/peakcalling.wdl`

| Stage | Tool & Version | Exact Flags / Notes |
|---|---|---|
| Trimming & QC | `TrimGalore v0.6.10` + `FastQC` | `-q 15 --stringency 5 --length 20` |
| Alignment | `bwa mem` | `-k 19 -w 100 -d 100 -r 1.5 -c 10000 -A 1 -B 4 -O 6 -E 1 -L 5 -T 30` |
| Alignment filter | `samtools` | `-F 4 -f 2`, MAPQ `-q 20`, `fixmate -r`, scaffold removal |
| Duplicate marking | `Picard v3.1.0` `MarkDuplicates` | Followed by `samtools -F 516` |
| Blacklist filter | `bedtools v2.31.0` | Optional blacklist filter |
| Fragment size | `HOMER` `makeTagDirectory` | Fragment-size estimation |
| Peak calling | `MACS2` | `-g hs --qvalue 0.05 --call-summits --keep-dup=1`, `--format BAMPE` (paired-end) or `BAM` (single-end); optional `--broad` and `--nomodel --shift 0 --extsize <fragsize> --bw 300` |
| Other container tools | `Bowtie2`, `SEACR` | Included in Dockerfiles |

### 2.2 UPenn Bulk ATAC-seq Metadata (`PancDB_ATAC-seq_metadata_2022-06-15.xlsx`)
- Sheet: `PancDB_ATAC-seq_metadata` (`49` rows, `16` cols, `33` unique donors)
- Headers: `DonorID`, `PI`, `Institute`, `Biosample`, `SAMP`, `AOPID`, `ReagentKit`, `Run`, `RunType`, `Platform`, `ReadLength`, `DemuxReadLength`, `SequenceRawDataFiles`, `SequenceProcessedDataFiles`, `GenomeBuild`, `ProcessingSteps`
- PI / Institute: `Klaus Kaestner` / `Upenn`
- Biosample counts: `Islet alpha cells` (29), `Islet beta cells` (16), `Islet exocrine cells` (4)
- `ReagentKit`: empty for all rows; `AOPID:0919` on 10 rows
- RunType / Platform / ReadLength: paired-end; `NextSeq` (`76x76`, n=10), `HiSeq:HighOutput4K:Vn` (`151x151`), `NovaSeq:SP` / `S1` / `S1:XP` / `S1-XP` (`51x51`, `50x49`; demux `50x50` or `50x49`)
- Processed rows (`10` rows): `.bw`, `GRCh38`, exact `ProcessingSteps`:
  `"Mapping was done with Bowtie2 with option '-N 1'. Then duplicate reads, Mitochodria reads, and reads in Encode blacklist were removed. The bigWig files were created with bedGraphToBigWig."` *(verbatim typo `Mitochodria` in source)*
- `Data_Path`: `Islet Studies/Islet molecular phenotyping studies/Sequencing data for sorted cells/ATACseq`
- SOP URL: `https://hpap.pmacs.upenn.edu/explore/workflow/islet-molecular-phenotyping-studies?protocol=1` (`imp_p1.html` / `ATAC Sequencing.pdf`, Kaestner Lab, `2020-02-20`)

### 2.3 Stanford Bulk ATAC-seq Metadata (`PancDB_Stanford_ATAC-seq_metadata_2022-06-15.xlsx`)
- Sheet: `Sheet1` (`4` rows, `9` cols; `HPAP-051`, `HPAP-052`)
- Headers: `DonorID`, `Lab/PI`, `Institute`, `Biosample`, `ReadLength`, `RunType`, `Platform`, `SequenceRawDataFiles`, `RawFilesLoctionOnPancdb` *(sic)*
- PI / Institute: `Seung Kim` / `Stanford University`
- Biosample: `Islet alpha cells` (2), `Islet beta cells` (2); `HiSeq4000`, `paired-ended`, read length `75`
- Processed files / genome build / processing steps: **none recorded**
- `Data_Path`: `Islet Studies/Islet molecular phenotyping studies/Sequencing data for sorted cells/ATACseq/Stanford_ATACseq`
- SOP URL in `README.xlsx`: `https://hpap-test.pmacs.upenn.edu/explore/workflow/islet-molecular-phenotyping-studies?protocol=9` *(note staging hostname `hpap-test` in source; file `Stanford_bulk_ATACseq.html`)*

### 2.4 Bulk ATAC-seq Gaps & Revocations
- **V1.1.1 (2021-04-15)** low-material missing donors: `HPAP-035`, `HPAP-038`, `HPAP-045`, `HPAP-049`, `HPAP-051`, `HPAP-056`, `HPAP-057`, `HPAP-062`
- **V2.1.0 (2022-01-10)** MuSiC revocations: failed alpha/beta ATAC samples, including `HPAP-003`, `HPAP-006`, `HPAP-007`, `HPAP-013` beta

---

## 3. Islet scATAC-seq Parameters & Metadata

### 3.1 Metadata (`PancDB_scATAC-seq_metadata_2022-06-15.xlsx`)
- Sheet: `PancDB_scATAC-Seq_metadata_0330` (`48` rows, `37` cols, `48` unique donors)
- Core headers (13): `DonorID`, `PI`, `Institute`, `Biosample`, `SAMP`, `ReagentKit`, `ReadLength`, `DemuxReadLength`, `RunType`, `Platform`, `SequenceRawDataFiles`, `ProcessingSteps`, `GenomeBuild`
- QC headers (24 camelCase `TenX.atac-count.*` columns, matching `README.xlsx` R267–R290; `README.xlsx` R266 also defines `Pipelineversion` for a total of 25 camelCase entries): `EstimatednumberOfcells`, `Confidentlymappedreadpairs` (MAPQ > 30), `Estimatedbulklibrarycomplexity`, `FractionOfgenomeInpeaks`, `FractionOfhighqualityfragmentsIncells`, `FractionOfhighqualityfragmentsoverlappingTSS`, `FractionOfhighqualityfragmentsoverlappingpeaks`, `FractionOftranspositioneventsInpeaksincells`, `Fragmentsflankingasinglenucleosome` (147–294 bp), `FragmentsInnucleosomefreeregions` (<147 bp), `MeanrawreadpairsPercell`, `MedianhighqualityfragmentsPercell`, `Nonnuclearreadpairs`, `NumberOfpeaks`, `Percentduplicates`, `Q30basesInbarcode` (i5), `Q30basesInread1`, `Q30basesInread2`, `Q30basesInsampleindexi1` (i7), `Sequencedreadpairs`, `Sequencingsaturation`, `TSSenrichmentscore` (max/min in 2,000 bp window around TSS), `Unmappedreadpairs`, `Validbarcodes` *(actual `.xlsx` has 13 core + 24 QC = 37 cols, without `Pipelineversion` as a separate QC column)*
- `README.xlsx` also documents legacy v1 snake_case fields (R237–R265, e.g., `frac_cut_fragments_in_peaks`, `tss_enrichment_score`, `median_per_cell_unique_fragments_at_30000_RRPC` / `_50000_RRPC`)
- PI / Institute: `Klaus Kaestner` / `Upenn`; Biosample: `Islet cells`; Kit: `10x Chromium single cell ATAC`
- Pipeline / GenomeBuild: `cellranger-atac-2.0.0`, `hg38` (all 48 rows)
- Platforms: `HiSeq:HighOutput4K:Vn`, `NovaSeq:S1`, `S1:XP`, `S2`, `S2:XP`, `SP`
- Read lengths: raw `51x8x24x51`, `51x8x16x51`, `50x8x24x49`, `50x8x16x49`, `150x8x16x150`; demux `50x50` or `50x49`
- `Data_Path`: `Islet Studies/Islet molecular phenotyping studies/Single-cell ATACseq/Upenn_scATACseq`
- SOP URL: `https://hpap.pmacs.upenn.edu/explore/workflow/islet-molecular-phenotyping-studies?protocol=5` (`imp_p5.html` / `scATAC Sequencing.pdf`, ~5,000 IEQ, Chromium Single Cell ATAC Rev D)

### 3.2 PanKbase scATAC-seq & TooManyPeaks
- `https://github.com/PanKbase/HPAP-scATAC-seq`:
  - `cellranger-atac-2.0.0 count --reference refdata-cellranger-arc-GRCh38-2020-A-2.0.0`
  - `01_Seurat_snATAC_windows_Harmony_reducePCs.ipynb`
  - `02_Removing_multiplets.ipynb`
  - `03_Seurat_snATAC_peaks_Harmony_reducePCs_all_samples_final.ipynb`
  - `04_ChromVAR_01_Run_ChromVAR.ipynb`
  - `motif_analysis/01_chromVAR_scATAC_Analysis.R`
  - `motif_analysis/02_motif_Analysis_celltype.R`
  - `motif_analysis/03_motif_Analysis_disease.R` (JASPAR 2022)
- `https://github.com/faryabiLab/too-many-cells` (v3.0.0.0, Haskell; Nix/Docker build required):
  - **TooManyPeaks**: `too-many-cells --lsa --normalization NoneNorm`

---

## 4. DNA Methylome & WashU Epigenome Browser Track Structure

### 4.1 DNA Modification JSONs (`faryabiLab/hpap-public/external_data/`)
- Combined index: `external_data/dna_modification.json` (`92` donors; wrapper described in `external_data/README.md` as the legacy/mock-schema-aligned `"fake"` metadata wrapper shared by front-end and back-end; treat track URLs as authoritative)
- Batch merge script: `external_data/merge_dna_modification.py` (Python 3.9+)
- `2025-12-09-manduchi.json` (`296` tracks):
  - `WGBS`: `156` tracks (`78` donor × cell type entries); `5hmC+5mC` methylation fraction + coverage bigWigs; `estimated_purity` quartile tags (e.g., `0%-25%`, `25%-50%`, `50%-75%`, `75%-100%`)
  - `EM-Seq`: `140` tracks (`70` donor × cell type entries); `5hmC+5mC` methylation fraction + coverage bigWigs; `estimated_purity` quartile tags
  - Host referenced: `https://faryabi16.pmacs.upenn.edu/wugb/` (**TLS mismatch**)
- `2026-12-01-manduchi.json` (`147` tracks, V4.1.1):
  - `ONT`: `49` donor × cell type samples; SNP-filtered (`snp_filt`), separated `5hmC`, `5mC`, and `5hmC+5mC` percentage bigWigs, fixed scale `yMin=0, yMax=100`
  - Host referenced: `pub-data.faryabilab.com/wugb/manduchi/2026-12-01/*.bw`
- SOP: `imp_p3.html` / `Whole Genome Bisulfite Sequencing.pdf` (Kaestner Lab, `2020-07-15`, Covaris fragmented gDNA)
- `Data_Path`: `Islet Studies/Islet molecular phenotyping studies/Sequencing data for sorted cells/DNA methylome analysis/Upenn_Methylseq`
- SOP URL: `https://hpap.pmacs.upenn.edu/explore/workflow/islet-molecular-phenotyping-studies?protocol=3`
- `README.xlsx` `methylSeq` fields (R206–R220): `DonorID`, `PI`, `Institute`, `Biosample`, `ReadLength`, `RunType`, `Platform`, `SequenceRawDataFiles`, `SequenceRawDataFilesMd5`, `SequenceRawDataFilesUncMd5`, `SequenceProcessedDataFiles`, `SequenceProcessedDataFilesMd5`, `GenomeBuild`, `ProcessingSteps` *(no corresponding `methylSeq` `.xlsx` file is present in `PancDB_metadata.zip`)*

### 4.2 Track Builders & Browser Host Status
- WashU Epigenome Browser: `https://epigenomegateway.wustl.edu/browser/`
- `wugb-utils`: `https://github.com/faryabiLab/wugb-utils` — `make_wugb_json.py` scans `.bw` (`bigwig`), `.cool` (`cool`), and `.hic` (`hic`) files to emit `wugb.json` and `wugb_url.txt`
- UCSC hubs: `https://github.com/PanKbase/PanKbase-UCSC-Genome-Track-Hubs` (`01-ATAC-Seq`, `02-ATAC-Seq-cCRE`, `hg38`)

| Host / URL | Observed HTTP / TLS Status | Notes |
|---|---|---|
| `https://hpap.pmacs.upenn.edu/analysis` | Imperva Incapsula JS stub (`HTTP/2 200`, 212 B) | Anti-bot gate; not bypassed |
| `https://hpap.pmacs.upenn.edu/explore/workflow` | Imperva Incapsula JS stub (`HTTP/2 200`, 212 B) | Anti-bot gate; not bypassed |
| `https://api.github.com/repos/faryabiLab/hpap-public` | Public, `HTTP 200` | Official public portal assets (5,459 files, pushed `2026-12-22`) |
| `https://api.github.com/repos/faryabiLab/hpap` | `HTTP 404` | Private / unavailable |
| `https://api.github.com/repos/faryabiLab/hpap-hub` | `HTTP 404` | Private / unavailable |
| `https://faryabi16.pmacs.upenn.edu/wugb/` | **SSL Error** (`CERTIFICATE_VERIFY_FAILED`) | TLS hostname mismatch; referenced by `2025-12-09-manduchi.json` |
| `https://pub-data.faryabilab.com/wugb/accessories/` | **`HTTP 404`** | Path not listed at directory root |
| `https://pub-data.faryabilab.com/` | Public, `HTTP 200` | Root accessible (35 B); `2026-12-01` ONT JSON targets `/wugb/manduchi/2026-12-01/*.bw` |
| `https://pub-data.faryabilab.com/hpap-history/` | Public, `HTTP 200` | Hosts legacy revoked archives (`V1.0.1/`, `V1.0.2/`, `V1.1.0/`, `V2.0.1/`, `V2.1.0/`, etc.) |
| `phs002465.v2.p1` (dbGaP) | Controlled access | Raw WGS / human genomic & methylome reads |

---

## 5. Relevant Portal Release & Revocation Milestones (`history/index.html`)

| Version | Date | Impact on Bulk RNA-seq / ATAC / scATAC / Methylome / Tracks |
|---|---|---|
| `V1.0.1` | 2020-08-14 | Outdated bulk RNA-seq read count files removed |
| `V1.1.0` | 2021-01-29 | Added scATAC-seq, WGBS, Sort-data, CyTOF metadata; replaced old WGBS files |
| `V1.1.1` | 2021-04-15 | Noted missing bulk ATAC-seq due to low material (`HPAP-035`, `038`, `045`, `049`, `051`, `056`, `057`, `062`) |
| `V2.0.0` | 2021-07-09 | Added SOP links to `README.xlsx`; added WGBS |
| `V2.0.1` | 2021-09-15 | Mandatory RRID donor citations; revoked low-quality sorted beta bulk RNA-seq (14 donors) and WGBS (13 donors); added Stanford T2D bulk RNA/ATAC |
| `V2.1.0` | 2022-01-10 | MuSiC deconvolution QC revocations (`beta < 70%`, `alpha < 85%`) removing bulk RNA-seq, bulk ATAC-seq (incl. `HPAP-003/006/007/013` beta), and WGBS; archived at `pub-data.faryabilab.com/hpap-history/` |
| `V2.1.1` | 2022-06-15 | Raw-FASTQ-only policy for genomic assays; legacy CellRanger-ATAC outputs archived |
| `V2.1.2` | 2023-05-24 | Updated bulk RNA-seq and portal metadata |
| `V3.1.2` | 2024-05-30 | Added new methylSeq (`alpha`, `beta`, `exocrine`) |
| `V4.0.0` | 2025-08-18 | 5 donor clinical diagnoses reclassified (`HPAP-010`, `069`, `141`, `157`, `181`); WGS status linked to dbGaP |
| `V4.0.1` | 2025-12-10 | Donors up to `HPAP-196` live; +136 bulk RNA-seq FASTQs (52 donors) |
| `V4.1.1` | 2026-11-17 | Donors up to `HPAP-219` live (`221` accepted); +33 bulk RNA-seq FASTQs (16 donors); +49 ONT `5hmC`, `5mC`, `5hmC+5mC` bigWig tracks |

---

## 6. Official Repositories, Accessions, and Citations

### Repositories
- `https://github.com/faryabiLab/hpap-public`
- `https://github.com/faryabiLab/dockerize-workflows`
- `https://github.com/faryabiLab/wugb-utils`
- `https://github.com/faryabiLab/too-many-cells`
- `https://github.com/PanKbase/HPAP-scATAC-seq`
- `https://github.com/PanKbase/PanKbase-UCSC-Genome-Track-Hubs`
- `https://github.com/PanKbase/PanKgraph-finemap-coloc` (`SuSiE` fine-mapping for GTEx pancreas eQTL/sQTL, InsPIRE islet eQTL/exonQTL, T1D GWAS; `coloc` colocalization)

### Accessions & Links
- PANC-DB registration/login: `https://hpap.pmacs.upenn.edu/explore/register`
- dbGaP controlled access: `phs002465.v2.p1` (`https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs002465.v2.p1`; `v1.p1` appears in older release notes)
- WashU Epigenome Browser: `https://epigenomegateway.wustl.edu/browser/`

### Verified Citations & DOIs
- Kaestner et al. (2019), *Diabetes* — HPAP program design. DOI: `10.2337/db19-0058`
- Fasolino et al. (2022), *Nature Metabolism* 4(2):284–299 — HPAP T1D multi-omics
- Shapira et al. (2022), *Cell Metabolism* 34(12):1906–1913 — HPAP-T2D phenotyping
- Kaestner et al. (2024), *Diabetes* — Enteroviral B RNA-seq evaluation in T1D/AAb+ islets. DOI: `10.2337/db24-0076`
- Schwartz et al. (2020), *Nature Methods* — TooManyCells. DOI: `10.1038/s41592-020-0748-5`
- Schwartz et al. (2021), *Cell Reports* — TooManyPeaks. DOI: `10.1016/j.celrep.2021.109575`
