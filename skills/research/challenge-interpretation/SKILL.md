---
name: challenge-interpretation
description: Test competing hypotheses (H1 vs H2) and separate falsified claims from underpowered or inconclusive results. Use when auditing causal, mechanistic, or negative findings.
---

# Challenge Interpretation

State the strongest plausible alternative before accepting a biological explanation. A claim is informative only when the same test predicts diverging observable outcomes under the biological hypothesis (`H1`) and the competing technical or confounding explanation (`H2`). If both predict the same pattern, redesign the check or mark the distinction unresolved.

## Competing Biological vs Technical Explanations (H1 vs H2)

Explicitly pit biological mechanisms against technical and structural artifacts:
- **Selection and range restriction**: conditioning on diagnosis, disease duration, or extreme C-peptide can narrow variance and mechanically weaken or invert an association.
- **Mathematical coupling**: check whether shared denominators, composite indices, or in-sample residuals manufacture the effect (verify with orthogonal variables or cross-fitted residuals).
- **Batch, kit, and center confounding**: test whether apparent phenotypes track assay kit, isolation center (UPenn vs Vanderbilt), cold ischemia time, or cell-type composition rather than donor biology.
- **Differential missingness and censoring**: verify that left-censored (`<`) values or assay missingness do not differ systematically across comparison groups.

## Falsified vs Underpowered and Inconclusive Results

Never equate `p >= 0.05` with equivalence or falsification. Before running the primary test, preregister a minimum biologically meaningful effect size (SESOI) and report the point estimate with its 95% confidence interval (`95% CI`) and sample size (`n`):
- **Supported**: the `95% CI` lies on the predicted side of zero and covers or exceeds the preregistered effect threshold, surviving key confounder and sensitivity checks.
- **Falsified**: the `95% CI` excludes the preregistered meaningful effect size in the predicted direction (tight precision around zero or opposite sign).
- **Underpowered / inconclusive**: the `95% CI` spans both zero (or the opposite direction) and the preregistered meaningful effect size. State explicitly that the cohort lacks power to distinguish `H1` from `H2`, and report the sample size or variance reduction needed.

Justify effect thresholds independently of observed results. Narrow the claim whenever the evidence tests robustness rather than mechanism.
