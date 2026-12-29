"""Decision Point 1 (Clinical <-> Physiology): does numeric neighbor messaging help?

Compares on identical donor-level 5-fold CV splits (target group masked):
  1. clinical_only: ridge using ClinicalAgent features only.
  2. clinical_plus_numeric: clinical + kNN neighbor summary from PhysiologyAgent non-target views.
  3. clinical_plus_shuffled: same pipeline with Physiology donor rows shuffled in train/test.

Optional --use-llm mode calls local single-GPU official Qwen4 (:8003) on one held-out donor.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agents.clinical import ClinicalAgent
from agents.physiology import PHYS_VIEWS, PhysiologyAgent
from core.llm import LocalQwenClient
from core.splits import assert_no_donor_overlap, make_donor_kfold


def _r2(y: np.ndarray, p: np.ndarray) -> float:
    denom = float(np.sum((y - y.mean()) ** 2))
    return float(1.0 - np.sum((y - p) ** 2) / denom) if denom > 0 else float("nan")


def _ridge(
    train_x: np.ndarray, train_y: np.ndarray, test_x: np.ndarray, alpha: float = 10.0
) -> np.ndarray:
    mu = np.nanmean(train_x, axis=0)
    sd = np.nanstd(train_x, axis=0)
    sd = np.where((sd == 0) | ~np.isfinite(sd), 1.0, sd)
    a = np.nan_to_num((train_x - mu) / sd, nan=0.0)
    b = np.nan_to_num((test_x - mu) / sd, nan=0.0)
    y_mu = float(train_y.mean())
    w = np.linalg.solve(a.T @ a + alpha * np.eye(a.shape[1]), a.T @ (train_y - y_mu))
    return y_mu + b @ w


def _knn_feature(
    agent: PhysiologyAgent,
    phys_src: pd.DataFrame,
    train_donors: list[str],
    train_y: pd.Series,
    query_donors: list[str],
    k: int = 5,
) -> np.ndarray:
    """Compute leak-free distance-weighted neighbor target mean from PhysiologyAgent NumericMessage."""
    agent.fit_scaler(phys_src, train_donors)
    out = np.full(len(query_donors), float(train_y.mean()), dtype=float)
    # Leave self out even when all source dimensions are missing.
    for idx, qd in enumerate(query_donors):
        if qd in train_y.index:
            out[idx] = (train_y.sum() - train_y.loc[qd]) / (len(train_y) - 1)
        if qd not in phys_src.index:
            continue
        if phys_src.loc[qd].isna().all():
            continue
        msg = agent.build_neighbor_message(phys_src, qd, train_donors, receiver="clinical", k=k)
        nbrs = [
            n
            for n in msg.payload["neighbors"]
            if np.isfinite(n["dist"]) and n["donor_id"] in train_y.index
        ]
        if not nbrs:
            continue
        weights = np.array([1.0 / (n["dist"] + 0.1) for n in nbrs], dtype=float)
        vals = np.array([float(train_y.loc[n["donor_id"]]) for n in nbrs], dtype=float)
        out[idx] = float(np.sum(weights * vals) / np.sum(weights))
    return out


def shuffle_within_fold(frame, tr, te, rng):
    assert_no_donor_overlap(tr, te)
    out = frame.copy()
    for ids in (tr, te):
        out.loc[ids] = frame.loc[rng.permutation(ids)].to_numpy()
    return out


def run_quantitative(
    target_view: str = "penn",
    n_splits: int = 5,
    k: int = 5,
    seed: int = 1228,
) -> dict:
    """Run donor-level CV comparing clinical_only vs +numeric vs +shuffled_numeric."""
    if target_view not in PHYS_VIEWS:
        raise ValueError(f"Unknown target_view: {target_view}")
    target_col = PHYS_VIEWS[target_view][0]
    src_cols = [c for v, cols in PHYS_VIEWS.items() if v != target_view for c in cols]

    clin_agent = ClinicalAgent(attach_skills=False)
    phys_agent = PhysiologyAgent(attach_skills=False)
    clin_x, _ = clin_agent.load()
    phys_x, _ = phys_agent.load()

    joined = clin_x.join(phys_x[[target_col]], how="inner").dropna(subset=[target_col])
    donors = list(joined.index)
    splits = make_donor_kfold(donors, n_splits=n_splits, seed=seed)

    rng = np.random.default_rng(seed)
    preds = {
        name: pd.Series(index=joined.index, dtype=float)
        for name in ("clinical_only", "plus_numeric", "plus_shuffled", "direct_features")
    }
    phys_src = phys_x.reindex(index=joined.index, columns=src_cols)

    for sp in splits:
        tr = list(sp.train_donors)
        te = list(sp.test_donors)
        assert_no_donor_overlap(tr, te, context=f"decision_point_1 fold {sp.fold}")
        x_tr = clin_x.loc[tr].to_numpy(dtype=float)
        y_tr = joined.loc[tr, target_col]
        x_te = clin_x.loc[te].to_numpy(dtype=float)

        preds["clinical_only"].loc[te] = _ridge(x_tr, y_tr.to_numpy(dtype=float), x_te)

        # Real NumericMessage kNN feature
        z_tr = _knn_feature(phys_agent, phys_src, tr, y_tr, tr, k=k)
        z_te = _knn_feature(phys_agent, phys_src, tr, y_tr, te, k=k)
        preds["plus_numeric"].loc[te] = _ridge(
            np.column_stack([x_tr, z_tr]),
            y_tr.to_numpy(dtype=float),
            np.column_stack([x_te, z_te]),
        )

        direct = clin_x.join(phys_src)
        preds["direct_features"].loc[te] = _ridge(
            direct.loc[tr].to_numpy(), y_tr.to_numpy(), direct.loc[te].to_numpy()
        )
        phys_shuf = shuffle_within_fold(phys_src, tr, te, rng)
        s_tr = _knn_feature(phys_agent, phys_shuf, tr, y_tr, tr, k=k)
        s_te = _knn_feature(phys_agent, phys_shuf, tr, y_tr, te, k=k)
        preds["plus_shuffled"].loc[te] = _ridge(
            np.column_stack([x_tr, s_tr]),
            y_tr.to_numpy(dtype=float),
            np.column_stack([x_te, s_te]),
        )

    y_all = joined[target_col].to_numpy(dtype=float)
    r2_scores = {
        name: round(_r2(y_all, s.loc[joined.index].to_numpy(dtype=float)), 4)
        for name, s in preds.items()
    }
    return {
        "target_view": target_view,
        "target_col": target_col,
        "source_cols": src_cols,
        "n_donors": len(joined),
        "n_donors_with_src": int(phys_src.notna().any(axis=1).sum()),
        "n_splits": n_splits,
        "k": k,
        "seed": seed,
        "r2": r2_scores,
        "delta_r2_numeric_vs_clinical": round(
            r2_scores["plus_numeric"] - r2_scores["clinical_only"], 4
        ),
        "delta_r2_numeric_vs_shuffled": round(
            r2_scores["plus_numeric"] - r2_scores["plus_shuffled"], 4
        ),
    }


def run_llm_probe(target_view: str = "penn", query_donor: str | None = None, k: int = 5) -> dict:
    """Optional qualitative check using local single-GPU official Qwen4 (:8003)."""
    llm = LocalQwenClient()
    if not llm.is_available():
        return {
            "skipped": True,
            "reason": f"LLM endpoint not reachable at {llm.base_url} ({llm.model})",
        }

    clin_agent = ClinicalAgent(llm_client=llm, attach_skills=True)
    phys_agent = PhysiologyAgent(llm_client=llm, attach_skills=True)
    clin_x, _ = clin_agent.load()
    phys_x, _ = phys_agent.load()
    target_col = PHYS_VIEWS[target_view][0]
    src_cols = [c for v, cols in PHYS_VIEWS.items() if v != target_view for c in cols]
    eligible = sorted(clin_x.index.intersection(phys_x.dropna(subset=[target_col]).index))
    phys_src = phys_x.reindex(index=eligible, columns=src_cols)
    eligible_with_src = [d for d in eligible if phys_src.loc[d].notna().any()]
    qd = query_donor or eligible_with_src[0]
    refs = [d for d in eligible_with_src if d != qd]

    phys_agent.fit_scaler(phys_src, refs)
    real_msg = phys_agent.build_neighbor_message(phys_src, qd, refs, receiver="clinical", k=k)
    rng = np.random.default_rng(1228)
    shuf = shuffle_within_fold(phys_src, refs, [qd], rng)
    phys_agent.fit_scaler(shuf, refs)
    shuf_msg = phys_agent.build_neighbor_message(shuf, qd, refs, receiver="clinical", k=k)

    clin_raw, _ = clin_agent.load(log_transform=False)
    phys_raw, _ = phys_agent.load(log_transform=False)
    ref_target = phys_raw.loc[refs, target_col]

    def evidence(msg):
        # Same distance weighting and transformed target as the quantitative arm.
        ns = msg.payload["neighbors"]
        if not ns:
            return {"n": 0}
        vals = ref_target.loc[[n["donor_id"] for n in ns]].to_numpy()
        weights = [1 / (n["dist"] + 0.1) for n in ns]
        estimate = (
            np.exp(np.average(np.log(vals), weights=weights))
            if target_view in ("penn", "vandy")
            else np.average(vals, weights=weights)
        )
        return {
            "n": len(ns),
            "distance_weighted_estimate_raw_units": float(estimate),
            "shared_dimensions": [n["n_shared"] for n in ns],
        }

    unit_map = {
        "age_years": "age_years",
        "male": "sex_male_binary",
        "bmi": "bmi_kg_m2",
        "cold_ischemia_hours": "cold_ischemia_hours",
        "weighted_purity_pct": "weighted_purity_pct",
        "islet_viability_percent": "islet_viability_percent",
        "c_peptide_ng_ml": "c_peptide_ng_ml",
        "hba1c": "hba1c_pct",
    }
    raw_row = clin_raw.loc[qd]
    clin_dict = {
        unit_map.get(col, col): (None if pd.isna(raw_row[col]) else round(float(raw_row[col]), 3))
        for col in clin_raw.columns
    }
    base_ctx = {
        "donor_id": qd,
        "clinical_features_raw_units": clin_dict,
        "training_median_raw_units": float(ref_target.median()),
        "note": "g167 / G16.7 means 16.7 mM glucose (never 167 mM). UPenn rate is ng/100 islets/min; Vanderbilt rate is ng/100 IEQs/min.",
    }
    if target_view not in ("penn", "vandy"):
        raise ValueError("LLM probe is defined for perifusion only")
    prompt = (
        f"Assess whether {qd} is expected to show preserved or reduced {target_col} ({target_view}, 16.7 mM glucose). "
        "State uncertainty, missingness, and one falsifiable follow-up check in <=5 short bullet points."
    )
    out = {"model": llm.model, "donor_id": qd, "conditions": {}}
    for name, extra in (
        ("text_only", {}),
        ("text_plus_numeric", {"numeric_message": evidence(real_msg)}),
        ("text_plus_shuffled_numeric", {"numeric_message": evidence(shuf_msg)}),
    ):
        resp = clin_agent.reason(prompt, context={**base_ctx, **extra})
        out["conditions"][name] = {
            **extra,
            "skills": clin_agent.last_skill_context,
            "content": resp.content,
            "truncated_think": resp.truncated_think,
        }
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", default="penn", choices=list(PHYS_VIEWS.keys()))
    ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--use-llm", action="store_true")
    ap.add_argument("--donor", default=None)
    args = ap.parse_args()

    res = run_quantitative(target_view=args.target, k=args.k)
    if args.use_llm:
        res["llm_probe"] = run_llm_probe(target_view=args.target, query_donor=args.donor, k=args.k)
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
