"""Cross-sectional stage ordering (ND -> pre-D -> diabetic) and semantic gradient check.

Caveat: HPAP donors are cross-sectional. Stage ordering describes group differences
along an axis, NOT longitudinal disease progression.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agents.clinical import ClinicalAgent
from agents.physiology import PhysiologyAgent
from eval.axes import project_folds
from run_full import fit_em_latent

OUT_DIR = (
    Path(os.environ.get("PANCREAS_OUT", Path(__file__).resolve().parent.parent / "runs" / "m2"))
    / "trajectory"
)

FEATURES_TO_TEST = [
    ("ins_g167_mean", "UPenn INS G16.7 (log)", "phys"),
    ("ins_kcl_peak", "UPenn INS KCl (log)", "phys"),
    ("gcg_g167_mean", "UPenn GCG G16.7 (log)", "phys"),
    ("v_ins_g167_mean", "Vandy INS G16.7 (log)", "phys"),
    ("v_ins_kcl_peak", "Vandy INS KCl (log)", "phys"),
    ("ca_g167_ratio", "Ca2+ G16.7 ratio", "phys"),
    ("ca_kcl_ratio", "Ca2+ KCl ratio", "phys"),
    ("ocr_mean", "OCR mean", "phys"),
    ("c_peptide_ng_ml", "C-peptide (log)", "clin"),
    ("hba1c", "HbA1c (log)", "clin"),
    ("age_years", "Age (yr)", "confound"),
    ("bmi", "BMI (kg/m²)", "confound"),
    ("weighted_purity_pct", "Purity (%)", "confound"),
    ("islet_viability_percent", "Viability (%)", "confound"),
]


def _stage_stats(
    df: pd.DataFrame, stage_col: str, order: list[str], cols: list[tuple[str, str, str]]
) -> pd.DataFrame:
    rank_map = {s: i for i, s in enumerate(order)}
    sub = df[df[stage_col].isin(order)].copy()
    sub["_rank"] = sub[stage_col].map(rank_map).astype(float)
    rows = []
    for col, label, group in cols:
        if col not in sub.columns:
            continue
        valid = sub[["_rank", col]].dropna()
        if len(valid) < 10:
            continue
        rho, pval = spearmanr(valid["_rank"], valid[col])
        medians = {s: round(float(sub.loc[sub[stage_col] == s, col].median()), 4) for s in order}
        counts = {s: int(sub.loc[sub[stage_col] == s, col].notna().sum()) for s in order}
        rows.append(
            {
                "feature": col,
                "label": label,
                "group": group,
                "n_total": int(len(valid)),
                "spearman_rho": round(float(rho), 4),
                "p_value": float(pval),
                "medians": medians,
                "counts": counts,
            }
        )
    return pd.DataFrame(rows)


def _plot(
    joint_df: pd.DataFrame,
    t1d_stage: pd.Series,
    t2d_stage: pd.Series,
    t1d_stats: pd.DataFrame,
    t2d_stats: pd.DataFrame,
    out_png: Path,
    out_pdf: Path,
) -> None:
    plt.rcParams.update({"font.size": 8.5, "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(2, 2, figsize=(12.2, 8.8), dpi=160)

    t1d_order = ["ND_AAb_neg", "ND_single_AAb", "ND_multi_AAb", "T1DM"]
    t1d_colors = {
        "ND_AAb_neg": "#2b6cb0",
        "ND_single_AAb": "#d69e2e",
        "ND_multi_AAb": "#dd6b20",
        "T1DM": "#c53030",
    }
    t2d_order = ["ND_HbA1c<5.7", "ND_5.7-6.4", "T2DM"]
    t2d_colors = {"ND_HbA1c<5.7": "#2b6cb0", "ND_5.7-6.4": "#d69e2e", "T2DM": "#2f855a"}

    # Panel A: T1D axis in Joint EM space
    ax = axes[0, 0]
    other = ~t1d_stage.isin(t1d_order)
    ax.scatter(
        joint_df.loc[other, "z1"],
        joint_df.loc[other, "z2"],
        s=14,
        color="#cbd5e0",
        alpha=0.5,
        label="Other (T2DM)",
    )
    centroids = []
    for st in t1d_order:
        m = t1d_stage == st
        if m.any():
            sub = joint_df.loc[m]
            ax.scatter(
                sub["z1"],
                sub["z2"],
                s=26,
                color=t1d_colors[st],
                alpha=0.78,
                edgecolors="white",
                linewidths=0.3,
                label=f"{st} (n={int(m.sum())})",
            )
            cx, cy = sub["z1"].mean(), sub["z2"].mean()
            centroids.append((cx, cy, st))
            ax.scatter(
                [cx], [cy], s=90, color=t1d_colors[st], edgecolors="black", linewidths=1.0, zorder=5
            )
    for (x0, y0, _), (x1, y1, _) in zip(centroids, centroids[1:]):
        ax.annotate(
            "",
            xy=(x1, y1),
            xytext=(x0, y0),
            arrowprops=dict(arrowstyle="->", color="black", lw=1.4),
            zorder=6,
        )
    ax.set_title("A. T1D groups (Joint EM Space)", fontweight="bold")
    ax.set_xlabel("z1 (secretion / HbA1c axis)")
    ax.set_ylabel("z2 (Ca2+ / age axis)")
    ax.legend(frameon=False, fontsize=7.2, loc="lower left")
    ax.grid(alpha=0.2)

    # Panel B: Glycemic / T2D axis in Joint EM space
    ax = axes[0, 1]
    other = ~t2d_stage.isin(t2d_order)
    ax.scatter(
        joint_df.loc[other, "z1"],
        joint_df.loc[other, "z2"],
        s=14,
        color="#cbd5e0",
        alpha=0.5,
        label="Other (T1DM / NA)",
    )
    centroids = []
    for st in t2d_order:
        m = t2d_stage == st
        if m.any():
            sub = joint_df.loc[m]
            ax.scatter(
                sub["z1"],
                sub["z2"],
                s=26,
                color=t2d_colors[st],
                alpha=0.78,
                edgecolors="white",
                linewidths=0.3,
                label=f"{st} (n={int(m.sum())})",
            )
            cx, cy = sub["z1"].mean(), sub["z2"].mean()
            centroids.append((cx, cy, st))
            ax.scatter(
                [cx], [cy], s=90, color=t2d_colors[st], edgecolors="black", linewidths=1.0, zorder=5
            )
    for (x0, y0, _), (x1, y1, _) in zip(centroids, centroids[1:]):
        ax.annotate(
            "",
            xy=(x1, y1),
            xytext=(x0, y0),
            arrowprops=dict(arrowstyle="->", color="black", lw=1.4),
            zorder=6,
        )
    ax.set_title("B. T2D groups (HbA1c used in grouping) (Joint EM Space)", fontweight="bold")
    ax.set_xlabel("z1 (secretion / HbA1c axis)")
    ax.set_ylabel("z2 (Ca2+ / age axis)")
    ax.legend(frameon=False, fontsize=7.2, loc="lower left")
    ax.grid(alpha=0.2)

    # Panel C & D: Semantic gradient (Spearman rho across ordered stages)
    grp_colors = {"phys": "#2b6cb0", "clin": "#c53030", "confound": "#718096"}
    for ax, stats_df, title in (
        (axes[1, 0], t1d_stats, "C. Semantic Gradient: ND → AAb+ → T1DM"),
        (axes[1, 1], t2d_stats, "D. Semantic Gradient: ND → Prediabetic → T2DM"),
    ):
        s = stats_df.sort_values("spearman_rho")
        y = np.arange(len(s))
        colors = [grp_colors[g] for g in s["group"]]
        ax.barh(y, s["spearman_rho"], color=colors, alpha=0.85, height=0.68)
        ax.axvline(0, color="black", lw=0.8)
        ax.set_yticks(y)
        ax.set_yticklabels(s["label"], fontsize=7.8)
        ax.set_xlim(-0.88, 0.88)
        ax.set_xlabel("Spearman ρ across ordered stages (cross-sectional)")
        ax.set_title(title, fontweight="bold")
        for idx, (_, row) in enumerate(s.iterrows()):
            star = (
                "***"
                if row["p_value"] < 1e-3
                else ("**" if row["p_value"] < 1e-2 else ("*" if row["p_value"] < 0.05 else ""))
            )
            if star:
                off = 0.02 if row["spearman_rho"] >= 0 else -0.02
                ha = "left" if row["spearman_rho"] >= 0 else "right"
                ax.text(
                    row["spearman_rho"] + off,
                    idx,
                    star,
                    va="center",
                    ha=ha,
                    fontsize=8,
                    fontweight="bold",
                )
        ax.grid(axis="x", alpha=0.2)

    handles = [
        plt.Rectangle((0, 0), 1, 1, color=grp_colors["phys"], label="Physiology"),
        plt.Rectangle((0, 0), 1, 1, color=grp_colors["clin"], label="Clinical glycemic"),
        plt.Rectangle((0, 0), 1, 1, color=grp_colors["confound"], label="Covariate / QC"),
    ]
    axes[1, 1].legend(handles=handles, frameon=False, fontsize=7.3, loc="lower right")

    fig.suptitle(
        "Descriptive full-data scatter and unadjusted gradients (HPAP, n=221; non-longitudinal)",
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
    clin_agent = ClinicalAgent(attach_skills=False)
    phys_agent = PhysiologyAgent(attach_skills=False)
    clin_x, clin_meta = clin_agent.load(log_transform=True)
    phys_x, _ = phys_agent.load(log_transform=True)

    # Joint 2D EM space (same as full run)
    joint_x = clin_x.join(phys_x, how="left")
    z_joint, _ = fit_em_latent(joint_x.to_numpy(dtype=float), k=2, steps=80)
    joint_df = pd.DataFrame(z_joint, index=joint_x.index, columns=["z1", "z2"])

    # Physiology-only 2D EM space (no HbA1c, no C-peptide, no diagnosis -> non-circular check)
    phys_obs = phys_x[phys_x.notna().any(axis=1)]
    df = joint_x.join(clin_meta[["coarse_dx", "aab_stage"]]).join(joint_df)
    df["t1d_stage"] = df["aab_stage"].where(
        df["aab_stage"].isin(["ND_AAb_neg", "ND_single_AAb", "ND_multi_AAb"]), None
    )
    df.loc[df["coarse_dx"] == "T1DM", "t1d_stage"] = "T1DM"

    hba1c_raw = clin_meta["hba1c"]
    df["t2d_stage"] = None
    df.loc[(df["coarse_dx"] == "ND_control") & (hba1c_raw < 5.7), "t2d_stage"] = "ND_HbA1c<5.7"
    df.loc[
        (df["coarse_dx"] == "ND_control") & (hba1c_raw >= 5.7) & (hba1c_raw < 6.5), "t2d_stage"
    ] = "ND_5.7-6.4"
    df.loc[df["coarse_dx"] == "T2DM", "t2d_stage"] = "T2DM"

    t1d_order = ["ND_AAb_neg", "ND_single_AAb", "ND_multi_AAb", "T1DM"]
    t2d_order = ["ND_HbA1c<5.7", "ND_5.7-6.4", "T2DM"]

    t1d_stats = _stage_stats(df, "t1d_stage", t1d_order, FEATURES_TO_TEST)
    t2d_stats = _stage_stats(df, "t2d_stage", t2d_order, FEATURES_TO_TEST)

    t1d_stats.to_csv(OUT_DIR / "t1d_semantic_gradients.csv", index=False)
    t2d_stats.to_csv(OUT_DIR / "t2d_semantic_gradients.csv", index=False)

    summary = {
        "caveat": "Cross-sectional. Full-data scatter is descriptive. Axis scores use 5-fold OOF. Joint T2D includes HbA1c used in staging; no independent inference."
    }
    for axis, order in [("t1d", t1d_order), ("t2d", t2d_order)]:
        for name, frame in [("joint", joint_x), ("phys_only", phys_obs)]:
            key = axis + "_axis_" + name
            stats, tab = project_folds(frame, df[axis + "_stage"], order, clin_meta)
            if key == "t2d_axis_joint":
                stats.pop("p_permutation")
            summary[key] = stats
            tab.to_csv(OUT_DIR / (key + ".csv"))
    (OUT_DIR / "trajectory_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )

    _plot(
        joint_df,
        df["t1d_stage"],
        df["t2d_stage"],
        t1d_stats,
        t2d_stats,
        OUT_DIR / "trajectory_gradients.png",
        OUT_DIR / "trajectory_gradients.pdf",
    )

    print(json.dumps(summary, indent=2))
    print("\n=== T1D Semantic Gradients ===")
    print(
        t1d_stats[["feature", "group", "n_total", "spearman_rho", "p_value"]]
        .sort_values("spearman_rho")
        .to_string(index=False)
    )
    print("\n=== T2D Semantic Gradients ===")
    print(
        t2d_stats[["feature", "group", "n_total", "spearman_rho", "p_value"]]
        .sort_values("spearman_rho")
        .to_string(index=False)
    )


if __name__ == "__main__":
    main()
