# Small-sample inference recipes

## Repeated out-of-fold partial correlation

Use a complete numeric covariate matrix X without intercept and two aligned vectors y, w. Use one row per donor. This example fits both linear nuisance regressions on identical splits. For bootstrap samples pass the resampled original row positions as `groups` so copies stay together. Choose k so each training design remains estimable.

```python
import numpy as np
from sklearn.model_selection import KFold

def repeated_r(X, y, w, groups=None, k=5, repeats=200):
    A = np.column_stack((np.ones(len(X)), X)).astype(float)
    Y = np.column_stack((y, w)).astype(float)
    assert np.isfinite(A).all() and np.isfinite(Y).all()
    g = np.arange(len(Y)) if groups is None else np.asarray(groups)
    units = np.unique(g)
    scores = []
    for seed in range(repeats):
        resid = np.full_like(Y, np.nan)
        for _, test in KFold(k, shuffle=True, random_state=seed).split(units):
            held = np.isin(g, units[test])
            train = A[~held]
            coef, _, rank, _ = np.linalg.lstsq(train, Y[~held], rcond=None)
            assert len(train) > rank == A.shape[1]
            resid[held] = Y[held] - A[held] @ coef
        assert np.isfinite(resid).all() and (resid.std(0) > 0).all()
        scores.append(np.corrcoef(resid.T)[0, 1])
    return np.asarray(scores)
```

Report `r.mean()`, `r.std(ddof=1)` and `(r > 0).mean()` for the returned vector. For a bootstrap 95% CI, draw n positions with replacement per sample, rerun the full estimator and take the 2.5th and 97.5th percentiles of sample means. Report failures and simplify an unstable design before inference.

## Exact or Monte Carlo donor-label permutation

Use a Boolean treatment mask for exchangeable donors with fixed group sizes and no blocking. Test the absolute mean difference. Enumerate up to 100,000 allocations here, then switch to Monte Carlo for larger spaces. For blocked designs restrict assignments within strata. Refit any label-dependent steps for every allocation. Covariate imbalance can invalidate unrestricted shuffling.

```python
import numpy as np
from itertools import combinations
from math import comb

def label_test(values, treated):
    x = np.asarray(values, float)
    z = np.asarray(treated)
    assert z.dtype == bool
    n, m = len(x), int(z.sum())
    assert x.shape == z.shape == (n,) and np.isfinite(x).all()
    assert 0 < m < n
    def gap(mask):
        return abs(x[mask].mean() - x[~mask].mean())
    cutoff = gap(z) * (1 - 1e-14)
    total = comb(n, m)
    if total > 100_000:
        rng = np.random.default_rng(0)
        hits = sum(gap(rng.permutation(z)) >= cutoff for _ in range(9999))
        return (1 + hits) / 10000, "Monte Carlo"
    hits = 0
    for subset in combinations(range(n), m):
        mask = np.zeros(n, bool)
        mask[list(subset)] = True
        hits += int(gap(mask) >= cutoff)
    return hits / total, "exact"
```

## Within-ROI randomization

Fix coordinates and neighborhoods. Check complete group keys and labels. Seed `rng = np.random.default_rng(0)` once. Each draw starts from the original labels.

```python
shuffled = cells.groupby(["donor", "roi"], sort=False)["label"].transform(
    lambda s: rng.permutation(s.to_numpy()))
```

Recompute enrichment per donor, then average across donors. For B Monte Carlo draws report the null mean, SD and `(1 + count(null >= observed)) / (B + 1)` for prespecified upper-tail enrichment.
