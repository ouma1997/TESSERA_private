---
name: numerical-diagnostics
description: Test competing predictions with VIF, repeated cross-fitting and donor-aware inference in small samples.
---

## Discriminating predictions

Find one discrepancy across assays on matched donors. For weaker glucose responses despite similar beta-cell fractions, write discriminating predictions. Selective glucose dysfunction predicts preserved KCl response. Broad secretory loss predicts both fall. Before fitting, specify a meaningful gap and equivalence bounds for KCl. Test the group × stimulus contrast on paired raw responses in common units. Claim preservation only if the KCl effect CI lies inside both bounds.

## Shared subtrahend and mathematical coupling

Expand every outcome, predictor and adjustment into source terms. The shared subtrahend `ca_basal_mean` couples `ca_high_glu_delta` and `ca_kcl_delta`. Check for self-conditioning (`ocr_spare_capacity` includes `ocr_fccp_max_mean`), a shared numerator (`Y/X` vs `Y/Z`) or a shared denominator (`A/B` vs `C/B`). Even low VIF misses outcome leakage. Redesign with raw endpoints and justified baseline adjustment or an independent assay.

## VIF and collinearity

Check collinearity before fitting. Use a finite predictor matrix X without intercept or redundant dummy levels. Stop on rank loss. Review high correlations or VIF flags against the source formulas before simplifying.

```python
import numpy as np
X = np.asarray(X, float)
assert X.ndim == 2 and 0 < X.shape[1] < len(X) - 1
assert np.isfinite(X).all() and (X.std(0) > 0).all()
Z = (X - X.mean(0)) / X.std(0)
R = Z.T @ Z / len(X)
assert np.linalg.matrix_rank(R) == len(R)
vif = np.diag(np.linalg.inv(R))
flag = (vif > 5) | (np.abs(R - np.eye(len(R))).max(0) > .9)
```

## Multi-repeat cross-fitting

For learned residuals at n < 80 use multi-repeat K-fold cross-fitting (50–200 seeded repeats). Split by donor. Fit imputation, scaling and models inside training folds. For partial correlation residualize both variables against the same covariates. Compute one association across all held-out residuals per repeat. Report mean, split SD and sign stability. Repeats share donors. Never use split SD as a sampling CI.

## Donor overlap across centers

Check UPenn and Vanderbilt donor overlap before cross-center inference. Verify canonical keys and compute `len(set(upenn_ids) & set(vand_ids))`. Keep centers separate. For shared donors use paired inference or exclude overlaps from replication. Avoid independent Fisher-z tests on overlapping samples. See `pancreas/pancreas-analysis-router/references/center_overlap.md`.

## Donor permutation and bootstrap

For a prespecified donor-level OLS coefficient use HC3 95% CIs. With enough donors use cluster-robust CIs by donor for repeated measures. For learned scores bootstrap whole donors and refit every step, keeping copies together. An exact donor-label permutation enumerates every exchangeable allocation within design strata. For spatial tests shuffle cell labels within donor and ROI, preserving counts and coordinates.

Open `research/numerical-diagnostics/references/resampling.md` for executable folds and nulls.

## Follow-up experiment

Plot both responses and the contrast with 95% CIs. Leave out each donor in turn to detect influential observations. If both explanations fit, choose a follow-up experiment with divergent predictions. For example, does glucose-evoked calcium also fall (upstream defect), or stay intact despite weak secretion (downstream defect)? Treat this as a new hypothesis. For exploratory screens report the full test count and adjust for multiplicity. Freeze one prediction and its falsifier for independent validation.
