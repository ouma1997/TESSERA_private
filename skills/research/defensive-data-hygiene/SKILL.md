---
name: defensive-data-hygiene
description: Check diagnosis labels, Arrow numerics, assay dropout and error bars before reporting a group difference.
---

## Substring diagnosis bugs and exact label mapping

Never use a substring for diagnosis. `str.contains("T1D")` merges controls with cases. Extend this exact mapping only from the codebook. Stop on missing or unknown labels. Check the cross-tab against expected counts before filtering.

```python
import pandas as pd
labels = {"T1D control": "control", "T1DM": "T1D"}
mapped_dx = raw_dx.map(labels)
assert mapped_dx.notna().all()
tab = pd.crosstab(raw_dx, mapped_dx)
assert tab.to_numpy().sum() == len(raw_dx)
for label, n in raw_dx.value_counts().items():
    if n:
        assert tab.at[label, labels[label]] == n
```

## Pandas 3 and Arrow dtype safety

In Pandas 3 with PyArrow, normalize missing tokens. Keep left-censored limits. Convert every Arrow or string dtype before testing finiteness.

```python
import numpy as np
assert len(cols) > 0
s = df[cols].astype("string").apply(lambda c: c.str.strip())
is_left_censored = s.apply(lambda c: c.str.startswith("<", na=False))
num = s.apply(lambda c: pd.to_numeric(
    c.str.replace(r"^<\s*", "", regex=True), errors="coerce"))
a = num.to_numpy(dtype=float, na_value=np.nan)
finite = np.isfinite(a)
invalid = s.notna().to_numpy() & ~finite
assert not invalid.any(), int(invalid.sum())
```

## All-zero panel dropout

Flag an all-zero panel only across complete uncensored measurements. Never fill missing entries with zeros.

```python
complete = finite.all(axis=1)
censored = is_left_censored.any(axis=1).to_numpy(dtype=bool)
zero_panel = complete & ~censored & (a == 0).all(axis=1)
```

Report missing, censored and flagged counts with denominators by diagnosis and center. Verify dropout in metadata. Compare effects retaining vs masking suspect panels. Use a censored model and check LOD/2 sensitivity. If the sign changes, investigate detection limits before claiming biology.

## Exact physical units

Read exact physical units from the catalog/header for each axis. Preserve `ng/100 islets/min`, including denominator and time. A mass conversion alone cannot yield `pg/islet`. Keep IEQs distinct from islet counts. Convert lists to arrays before scaling to avoid `float * list`.

## Matplotlib errorbar and tight layout

Use (2, N) errorbar distances. Clip only roundoff. For CIs excluding the estimate use `vlines` and point markers.

```python
est, lo, hi = (np.asarray(v, dtype=float) for v in (est, lo, hi))
assert est.ndim == 1 and est.shape == lo.shape == hi.shape
assert np.isfinite([lo, est, hi]).all()
yerr = np.vstack([est - lo, hi - est])
assert (yerr >= -np.spacing(np.abs(est))).all()
ax.errorbar(np.arange(est.size), est, yerr=np.clip(yerr, 0, None), fmt="o")
fig.tight_layout()
fig.savefig("/work/plot.png", bbox_inches="tight")
```

## Sandbox and evidence

Run `python3 -W ignore /work/analyze.py` and optionally `/work/plot.py`. Avoid `| grep` and `| head`. Read spills at `.logs/step-N.txt`. Inspect the saved labels. Print one aggregate line with n, effect, 95% CI, p and verdict. Copy it verbatim to `evidence` and `memory_drafts` → `evidence_quote`. Omit identifiers and rows.
