"""Full-cohort run: Clinical + Physiology agents, ledger, embeddings, plots, and Decision Point 1."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from uuid import uuid4

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from agents.clinical import ClinicalAgent
from agents.physiology import PhysiologyAgent
from core.ledger import BiTemporalClaimLedger
from core.schema import ClaimProposal, sha256_file
from eval.decision_point_1 import run_llm_probe, run_quantitative

OUT_DIR = (
    Path(os.environ.get("PANCREAS_OUT", Path(__file__).resolve().parent / "runs" / "m2"))
    / "full_run"
)
DX_COLORS = {
    "ND_control": "#2b6cb0",
    "AAb_pos": "#d69e2e",
    "T1DM": "#c53030",
    "T2DM": "#2f855a",
}


def fit_masked_pca(df: pd.DataFrame, n_components: int = 2) -> tuple[pd.DataFrame, np.ndarray]:
    """Standardize observed columns, zero-fill missing entries for PCA coordinates, return (coords, evr)."""
    mu = df.mean()
    sd = df.std().replace(0, 1.0)
    z = ((df - mu) / sd).fillna(0.0).to_numpy(dtype=float)
    u, s, _ = np.linalg.svd(z, full_matrices=False)
    var = s**2
    evr = var[:n_components] / var.sum()
    coords = u[:, :n_components] * s[:n_components]
    cols = [f"PC{i + 1}" for i in range(n_components)]
    return pd.DataFrame(coords, index=df.index, columns=cols), evr


def fit_em_latent(x: np.ndarray, k: int = 2, steps: int = 80, return_state: bool = False):
    """Minimal Gaussian latent factor model (matching 05.world_model/model.py)."""
    mu = np.nanmean(x, axis=0)
    sd = np.nanstd(x, axis=0)
    sd = np.where((sd == 0) | ~np.isfinite(sd), 1.0, sd)
    a = (x - mu) / sd
    seen = np.isfinite(a).astype(float)
    y = np.nan_to_num(a, nan=0.0)
    count = np.maximum(seen.sum(axis=0), 1.0)
    w = np.linalg.svd(y, full_matrices=False)[2][:k].T * 0.6
    noise = np.ones(a.shape[1], dtype=float)
    for _ in range(steps):
        precision = np.eye(k) + np.einsum("nd,di,dj->nij", seen / noise, w, w)
        cov = np.linalg.inv(precision)
        z = np.einsum("nij,nj->ni", cov, (y / noise) @ w)
        zz = cov + z[:, :, None] * z[:, None, :]
        lhs = np.einsum("nd,nij->dij", seen, zz) + 2.0 * np.eye(k)
        rhs = y.T @ z
        w = np.linalg.solve(lhs, rhs[..., None])[..., 0]
        noise = np.maximum(0.08, 1.0 - (w * rhs).sum(axis=1) / count)
    state = (mu, sd, w, noise)
    return state if return_state else (transform_em(x, state), w)


def transform_em(x, state):
    mu, sd, w, noise = state
    a = (x - mu) / sd
    seen = np.isfinite(a).astype(float)
    precision = np.eye(w.shape[1]) + np.einsum("nd,di,dj->nij", seen / noise, w, w)
    return np.einsum("nij,nj->ni", np.linalg.inv(precision), (np.nan_to_num(a) / noise) @ w)


def populate_ledger(
    ledger: BiTemporalClaimLedger,
    clin_agent: ClinicalAgent,
    phys_agent: PhysiologyAgent,
    clin_meta: pd.DataFrame,
    dp1_penn: dict,
    dp1_vandy: dict,
) -> dict:
    db_sha = sha256_file(clin_agent.db_path)
    donors = list(clin_meta.index)
    run_id = ledger.record_run(
        run_id="full_" + uuid4().hex,
        step="full_clinical_physiology",
        script_sha256=sha256_file(Path(__file__)),
        input_sha256=db_sha,
        output_sha256=None,
        unit_of_analysis="donor",
        donor_ids=donors,
        status="ok",
    )
    for label, payload in (
        ("qc.clinical", clin_agent.summarize_qc()),
        ("qc.physiology", phys_agent.summarize_qc()),
        ("dp1.penn", dp1_penn),
        ("dp1.vandy", dp1_vandy),
    ):
        ledger.commit_claim(
            ClaimProposal(
                cohort_release="hpap_v01",
                slot_key=label,
                subject_entity="cohort",
                predicate="summary",
                value=payload,
                status="supported",
                origin_tier=1,
                requested_score=0.90,
                donor_ids=tuple(donors),
                falsification_ref="recompute_on_holdout_donors",
                valid_from="2026-12-29",
                receipt_run_id=run_id,
                source_id=run_id,
                source_root_id="clinical_phys_snapshot.sqlite",
            )
        )
    ok, n_events = ledger.verify_hash_chain()
    return {"run_id": run_id, "hash_chain_ok": ok, "n_events": n_events}


def plot_dashboard(
    clin_pca: pd.DataFrame,
    clin_evr: np.ndarray,
    phys_pca: pd.DataFrame,
    phys_evr: np.ndarray,
    joint_df: pd.DataFrame,
    dx: pd.Series,
    dp1_penn: dict,
    dp1_vandy: dict,
    out_png: Path,
    out_pdf: Path,
) -> None:
    plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(2, 2, figsize=(11.5, 8.8), dpi=160)
    highlight = ("HPAP-001", "HPAP-122", "HPAP-173", "HPAP-178", "HPAP-188")

    def _scatter(ax, coords: pd.DataFrame, title: str, xlabel: str, ylabel: str) -> None:
        labels = dx.reindex(coords.index).fillna("unknown")
        for grp in ("ND_control", "AAb_pos", "T2DM", "T1DM"):
            mask = labels == grp
            if mask.any():
                sub = coords[mask]
                ax.scatter(
                    sub.iloc[:, 0],
                    sub.iloc[:, 1],
                    s=28,
                    alpha=0.80,
                    linewidths=0.4,
                    edgecolors="white",
                    color=DX_COLORS.get(grp, "#718096"),
                    label=f"{grp} (n={int(mask.sum())})",
                )
        for hid in highlight:
            if hid in coords.index:
                px, py = coords.loc[hid].iloc[0], coords.loc[hid].iloc[1]
                ax.scatter([px], [py], s=48, facecolors="none", edgecolors="black", linewidths=1.0)
                ax.annotate(
                    hid.replace("HPAP-", ""),
                    (px, py),
                    xytext=(4, 3),
                    textcoords="offset points",
                    fontsize=7.5,
                )
        ax.set_title(title, fontsize=10.5, fontweight="bold")
        ax.set_xlabel(xlabel)
        ax.set_ylabel(ylabel)
        ax.grid(alpha=0.2)

    _scatter(
        axes[0, 0],
        clin_pca,
        f"A. Clinical Local Space (n={len(clin_pca)})",
        f"PC1 ({clin_evr[0] * 100:.1f}%)",
        f"PC2 ({clin_evr[1] * 100:.1f}%)",
    )
    axes[0, 0].legend(frameon=False, fontsize=7.5, loc="best")

    _scatter(
        axes[0, 1],
        phys_pca,
        f"B. Physiology Local Space (n={len(phys_pca)})",
        f"PC1 ({phys_evr[0] * 100:.1f}%)",
        f"PC2 ({phys_evr[1] * 100:.1f}%)",
    )

    _scatter(
        axes[1, 0],
        joint_df,
        f"C. Joint Clinical+Physiology EM Latent Space (n={len(joint_df)})",
        "z1 (latent factor 1)",
        "z2 (latent factor 2)",
    )

    ax = axes[1, 1]
    targets = ["UPenn G16.7\n(n=174)", "Vanderbilt G16.7\n(n=64)"]
    x = np.arange(len(targets))
    w = 0.20
    clin_vals = [dp1_penn["r2"]["clinical_only"], dp1_vandy["r2"]["clinical_only"]]
    num_vals = [dp1_penn["r2"]["plus_numeric"], dp1_vandy["r2"]["plus_numeric"]]
    shuf_vals = [dp1_penn["r2"]["plus_shuffled"], dp1_vandy["r2"]["plus_shuffled"]]
    b1 = ax.bar(x - 1.5 * w, clin_vals, width=w, color="#4a5568", label="clinical_only")
    b2 = ax.bar(x - 0.5 * w, num_vals, width=w, color="#2b6cb0", label="plus_numeric (kNN)")
    b3 = ax.bar(x + 0.5 * w, shuf_vals, width=w, color="#a0aec0", label="plus_shuffled")
    b4 = ax.bar(
        x + 1.5 * w,
        [r["r2"]["direct_features"] for r in (dp1_penn, dp1_vandy)],
        width=w,
        color="#178776",
        label="direct features",
    )
    for bars in (b1, b2, b3, b4):
        for bar in bars:
            h = bar.get_height()
            va = "bottom" if h >= 0 else "top"
            offset = 0.015 if h >= 0 else -0.015
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                h + offset,
                f"{h:.3f}",
                ha="center",
                va=va,
                fontsize=6.5,
            )
    ax.axhline(0, color="black", linewidth=0.8)
    ax.set_xticks(x)
    ax.set_xticklabels(targets)
    ax.set_ylim(-0.18, 0.70)
    ax.set_ylabel("Donor-level 5-fold OOF R²")
    ax.set_title("D. Decision Point 1: Numeric Messaging Control", fontsize=10.5, fontweight="bold")
    ax.legend(frameon=False, fontsize=7.5, loc="upper right")
    ax.grid(axis="y", alpha=0.2)

    fig.suptitle(
        "Pancreas System Full Run — Clinical & Physiology (n=221 donors; HPAP-192 excluded)",
        fontsize=12,
        fontweight="bold",
        y=0.98,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(out_png)
    fig.savefig(out_pdf)
    plt.close(fig)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    clin_agent = ClinicalAgent()
    phys_agent = PhysiologyAgent()
    clin_x, clin_meta = clin_agent.load()
    phys_x, phys_meta = phys_agent.load()

    # Keep only donors with at least one observed physiology measurement for Panel B
    phys_obs = phys_x[phys_x.notna().any(axis=1)]
    clin_pca, clin_evr = fit_masked_pca(clin_x, n_components=2)
    phys_pca, phys_evr = fit_masked_pca(phys_obs, n_components=2)

    # Joint 2D EM latent representation on all 221 donors (handles missing values natively)
    joint_x = clin_x.join(phys_x, how="left")
    z, loadings = fit_em_latent(joint_x.to_numpy(dtype=float), k=2, steps=80)
    joint_df = pd.DataFrame(z, index=joint_x.index, columns=["z1", "z2"])

    # Export donor embeddings table
    emb = clin_meta[["coarse_dx", "sex", "age_years", "bmi", "hba1c", "c_peptide_ng_ml"]].copy()
    emb = (
        emb.join(clin_pca.add_prefix("clin_"))
        .join(phys_pca.add_prefix("phys_"))
        .join(joint_df.add_prefix("joint_"))
    )
    emb.to_csv(OUT_DIR / "embeddings.csv")

    # Export factor loadings
    load_df = pd.DataFrame(loadings, index=joint_x.columns, columns=["z1", "z2"]).round(4)
    load_df.to_csv(OUT_DIR / "joint_loadings.csv")

    # Decision Point 1 quantitative + live Qwen4 probe
    dp1_penn = run_quantitative(target_view="penn", n_splits=5, k=5, seed=1228)
    dp1_vandy = run_quantitative(target_view="vandy", n_splits=5, k=5, seed=1228)
    (OUT_DIR / "decision_point_1.json").write_text(
        json.dumps({"penn": dp1_penn, "vandy": dp1_vandy}, indent=2), encoding="utf-8"
    )

    llm_probe = run_llm_probe(target_view="vandy", query_donor="HPAP-001", k=5)
    (OUT_DIR / "llm_probe_hpap001.json").write_text(
        json.dumps(llm_probe, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # Ledger population
    ledger = BiTemporalClaimLedger(OUT_DIR / "ledger.sqlite", OUT_DIR / "ledger.jsonl", reset=False)
    try:
        ledger_info = populate_ledger(
            ledger, clin_agent, phys_agent, clin_meta, dp1_penn, dp1_vandy
        )
    finally:
        ledger.close()

    # Figure
    plot_dashboard(
        clin_pca,
        clin_evr,
        phys_pca,
        phys_evr,
        joint_df,
        clin_meta["coarse_dx"],
        dp1_penn,
        dp1_vandy,
        OUT_DIR / "embeddings_dashboard.png",
        OUT_DIR / "embeddings_dashboard.pdf",
    )

    summary = {
        "n_donors_clinical": int(len(clin_x)),
        "n_donors_physiology_any": int(len(phys_obs)),
        "clin_pca_evr": [round(float(v), 4) for v in clin_evr],
        "phys_pca_evr": [round(float(v), 4) for v in phys_evr],
        "clinical_qc": clin_agent.summarize_qc(),
        "physiology_qc": phys_agent.summarize_qc(),
        "ledger": ledger_info,
        "dp1_penn": dp1_penn,
        "dp1_vandy": dp1_vandy,
        "llm_probe_skipped": bool(llm_probe.get("skipped", False)),
        "artifacts": sorted(p.name for p in OUT_DIR.iterdir()),
    }
    (OUT_DIR / "run_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
