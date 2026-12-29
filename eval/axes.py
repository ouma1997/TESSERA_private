"""Cross-fitted axis projections with endpoint centroids refit under each permutation."""

import numpy as np
import pandas as pd
from scipy.stats import rankdata
from sklearn.model_selection import KFold

from run_full import fit_em_latent, transform_em

ADJUST = ["age_years", "bmi", "weighted_purity_pct", "islet_viability_percent"]


def project_folds(frame, stages, order, covariates, seed=1228, permutations=999):
    ids = frame.index[stages.reindex(frame.index).isin(order)]
    x = frame.loc[ids].to_numpy()
    label = stages.loc[ids].map({s: i for i, s in enumerate(order)}).to_numpy()
    ranks = np.tile(label, (permutations + 1, 1))
    rng = np.random.default_rng(seed)
    ranks[1:] = rng.permuted(ranks[1:], axis=1)
    projected = np.zeros_like(ranks, dtype=float)
    folds = np.empty(len(ids), int)
    for fold, (tr, te) in enumerate(KFold(5, shuffle=True, random_state=seed).split(x)):
        folds[te] = fold
        state = fit_em_latent(x[tr], return_state=True)
        z = transform_em(x[tr], state)
        held = transform_em(x[te], state)

        def center(group):
            membership = (ranks[:, tr] == group).astype(float)
            return (membership @ z) / membership.sum(axis=1, keepdims=True)

        start = center(0)
        direction = center(len(order) - 1) - start
        projected[:, te] = ((direction @ held.T) - (direction * start).sum(1)[:, None]) / (
            direction**2
        ).sum(1)[:, None]
    if not np.isfinite(projected).all():
        raise ValueError("Degenerate axis or insufficient endpoint donors")

    def corr(a, b, adjust=None):
        def residual(v):
            v = rankdata(v, axis=1)
            v -= v.mean(1, keepdims=True)
            if adjust is not None:
                v -= (v @ adjust) @ adjust.T
            return v / np.linalg.norm(v, axis=1, keepdims=True)

        return (residual(a) * residual(b)).sum(1)

    raw = corr(ranks, projected)
    cov = covariates.loc[ids, ADJUST].rank()
    keep = cov.notna().all(axis=1).to_numpy()
    q = np.linalg.qr((cov.loc[keep] - cov.loc[keep].mean()).to_numpy())[0]
    adjusted = corr(ranks[:, keep], projected[:, keep], q)
    result = {
        "n": len(ids),
        "rho": float(raw[0]),
        "p_permutation": float((abs(raw) >= abs(raw[0])).mean()),
        "permutations": permutations,
        "partial_rho": float(adjusted[0]),
        "complete_n": int(keep.sum()),
        "covariates": ADJUST,
        "partial_rho_note": "Descriptive rank residual correlation on complete cases; no conditional test.",
        "stages": {},
    }
    tab = pd.DataFrame(dict(stage=stages.loc[ids], fold=folds, projection=projected[0]))
    for s in order:
        vals = tab.loc[tab.stage == s, "projection"]
        result["stages"][s] = dict(n=len(vals), median=float(vals.median()))
    return result, tab
