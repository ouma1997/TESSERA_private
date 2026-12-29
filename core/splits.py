"""Donor-level splits, memory isolation guards, and source deduplication."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence

from sklearn.model_selection import KFold


@dataclass(frozen=True)
class DonorSplit:
    fold: int
    train_donors: tuple[str, ...]
    test_donors: tuple[str, ...]


def make_donor_kfold(
    donor_ids: Sequence[str], n_splits: int = 5, seed: int = 1228
) -> list[DonorSplit]:
    """Split strictly by unique donor_id (cells and slices never inflate donor count)."""
    unique = sorted(set(donor_ids))
    if len(unique) < n_splits:
        raise ValueError(f"Need at least {n_splits} unique donors, got {len(unique)}")
    splits: list[DonorSplit] = []
    for fold, (tr_idx, te_idx) in enumerate(
        KFold(n_splits=n_splits, shuffle=True, random_state=seed).split(unique)
    ):
        tr = tuple(unique[i] for i in tr_idx)
        te = tuple(unique[i] for i in te_idx)
        assert_no_donor_overlap(tr, te, context=f"fold {fold} train/test")
        splits.append(DonorSplit(fold=fold, train_donors=tr, test_donors=te))
    return splits


def assert_no_donor_overlap(
    source_donors: Iterable[str],
    eval_donors: Iterable[str],
    context: str = "memory/eval",
) -> None:
    """Hard isolation guard blocking test-donor leakage across splits or memory."""
    overlap = set(source_donors) & set(eval_donors)
    if overlap:
        sample = ", ".join(sorted(overlap)[:5])
        raise ValueError(
            f"Donor leakage detected in {context}: {len(overlap)} overlapping ({sample})"
        )


def dedup_by_source_root(items: Sequence[dict]) -> list[dict]:
    """Collapse reports derived from the same source_root_id into one independent entry."""
    seen: set[str] = set()
    kept: list[dict] = []
    for item in items:
        root = str(item.get("source_root_id") or item.get("claim_id") or id(item))
        if root not in seen:
            seen.add(root)
            kept.append(item)
    return kept
