---
name: design-fair-comparison
description: Design valid donor-level comparisons avoiding circularity, raw center pooling, spatial confounding, and censoring. Use before specifying statistical tests or feature definitions.
---

# Design Fair Comparison

Define the target population, independent biological units, comparison, outcome, and covariates before writing analysis code. Aggregate cells, islets, ROIs, or technical replicates to the donor level (or fit donor random effects) to prevent pseudoreplication. Verify paired cross-modal overlap by canonical `HPAP-NNN` donor IDs; never infer pairing from row order or similar `n`.

## Anti-Circularity and Mathematical Coupling

Guard explicitly against shared-numerator, shared-denominator, and self-conditioned circularity:
- Never regress `Y/X` on `Y/Z`, `A/B` on `C/B`, `A/B` on `1/B`, or `insulin/beta` on `insulin/IEQ`. Shared terms induce spurious correlation even under independent noise.
- Never condition a quantity on a noisy version of itself or on a post-outcome collider.
- Replace coupled ratios with regression of the numerator on the predictor while adjusting for the denominator as a covariate, or use strictly orthogonal denominators measured from independent assays.

## Cross-Fitted Out-of-Sample Residual Scores

When testing residual heterogeneity (e.g., residual secretion or residual HbA1c after clinical or compositional adjustment):
- Compute residuals via K-fold cross-fitting (out-of-sample predictions from training folds applied to held-out donors) rather than in-sample OLS residuals.
- Keep scaling, imputation, and feature selection strictly inside each training fold to prevent data leakage into downstream associations.
- Check whether residual associations survive permutation or bootstrap resampling at the donor level.

## Cross-Center Replication Without Raw Pooling

Never pool raw functional assays across centers with different protocols, buffers, sampling intervals, or denominators:
- Keep UPenn (`ng/100 islets/min`, 1-min steps) and Vanderbilt (`ng/100 IEQs/min` or `% content`, 3-min steps) perifusion tables strictly separate.
- For cross-center replication, fit and discover in one center (e.g., UPenn), then test independent replication of direction and standardized effect size in the second center (e.g., Vanderbilt).
- If combining evidence across centers, standardize within each center separately (rank or z-score) or meta-analyze center-specific estimates rather than pooling raw values.

## Composition-Preserving Spatial Permutation Null Models

When testing spatial colocalization, niche enrichment, or cell-cell proximity in histology, IMC, CODEX, or spatial transcriptomics:
- Compare observed spatial statistics against a composition-preserving spatial permutation null model.
- Permute cell labels or coordinates strictly within each donor and ROI (or islet mask) while holding cell-type counts and total cell density constant.
- Report the observed statistic, null mean/SD, and empirical permutation p-value so spatial organization is separated from shifts in cell-type abundance.

## Left-Censored Assay Values and Floor Clamps

Clinical and physiology assays frequently contain left-censored strings (e.g., `<0.05`, `<0.1`, `<20.0`) or lower-limit floor clamps:
- Never silently coerce `<` strings to `NaN` or drop censored donors without logging exact censored counts per group.
- Parse numeric limits explicitly, store a binary `is_left_censored` indicator, and verify primary conclusions across sensitivity analyses (LOD/2 substitution, rank-based non-parametric tests, or censored/Tobit bounds).
