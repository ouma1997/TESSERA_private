# Donor overlap and Fisher-z tests between UPenn and Vanderbilt

Compute donor overlap on the two eligible cohorts before any comparison. Verify a common key namespace, reject missing keys and aggregate to one record per donor per center. Keep keys in memory and report counts only. With overlap, independent Fisher-z tests are invalid. Keep assays separate even when overlap is zero.
```python
u, v = set(upenn_ids), set(vand_ids)
shared = u & v
n_shared = len(shared)
n_discovery, n_replication = len(u), len(v - u)
assert n_replication + n_shared == len(v)
```

## Choose the comparison before fitting

- **Independent replication.** Freeze the UPenn hypothesis, direction, effect threshold and adjustment set. Use only Vanderbilt donors outside discovery. Report eligible and retained counts. If none remain, independent replication is unavailable.
- **Paired agreement.** Align shared donors by key and check compatible stimuli, timing and denominators. Resample pairs together. Agreement on shared donors tests protocol robustness. It cannot establish generalization to new donors.
- **Partial overlap.** For a contrast using both full cohorts, resample within the shared, UPenn-only and Vanderbilt-only sets separately. Apply the same draw from the shared set to both centers. Preserve multiplicities and refit each center before differencing comparable effects. Report a donor bootstrap 95% CI. If units differ, predefine a comparable estimand or report separate estimates.

If agreement appears only among shared donors, compare eligibility, measurement range and precision across subsets. Treat this as a selection hypothesis to test in a new cohort.
