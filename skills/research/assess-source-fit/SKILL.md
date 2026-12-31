---
name: assess-source-fit
description: Evaluate whether a cited paper, figure, or table truly supports a claim and transfers to the target human cohort. Use when grounding topics or comparing findings with literature.
---

# Assess Source Fit

State the narrowest claim a source actually supports. Record the exact comparison, species, tissue, age range, independent unit, assay denominator, and time scale evidenced in the text, figure, or table. A shared keyword or a methods sentence alone does not establish a finding.

## Transferability and Mismatch Checks

Compare the cited source against the target human pancreas cohort and name the mismatch most likely to change the inference:
- **Setting and species**: separate adult human primary islets from mouse models, fetal pancreas, stem-cell-derived islets, or immortalized beta-cell lines.
- **Assay and unit alignment**: verify whether secretion metrics use `per 100 islets`, `per 100 IEQs`, `% content`, or `per DNA`, and whether glucose stimuli match (`16.7 mM` vs `11 mM` vs `20 mM`).
- **Aggregation level**: separate cell-level differential expression from donor-level pseudobulk or physiological comparisons.

Classify source alignment as direct support, contextual relevance, contradiction under comparable conditions, or insufficient information. Limit claims strictly to inspected material.

## Cohort Overlap and Disconfirming Search

- Check whether two papers reuse the same underlying donors (e.g., overlapping HPAP, PanKbase, IIDP, or nPOD donors); keep uncertain independence explicit rather than treating reused cohorts as independent replication.
- When literature search is available, query for at least one paper that challenges the favored mechanism and explain why it is informative. A search miss never proves novelty.
