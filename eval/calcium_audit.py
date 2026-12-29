"""Retrospective review only. This donor never enters discovery memory."""

import json
import os
import sys
import zipfile
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from agents.base import read_snapshot_table
from config import PROJECT_ROOT, SKILLS_DIR
from core.schema import sha256_file

sys.path.insert(0, str(SKILLS_DIR / "pancreas-islet-physiology/scripts"))
import check_physiology_qc as qc


def audit(out):
    paths = sorted(
        PROJECT_ROOT.glob("00.dataset/05*/extracted/hpapdata/HPAP-122/*/*/Calcium*/*xlsx")
    )
    if len(paths) != 2:
        raise ValueError("Expected the two original HPAP-122 workbooks")
    reports = []
    fig, axes = plt.subplots(2, 1, figsize=(10, 5.6), sharey=True, layout="constrained")
    for ax, path in zip(axes, paths):
        with zipfile.ZipFile(path) as z:
            rows = qc.read_xlsx_sheet_rows(
                z, qc._read_workbook_sheets(z)[0][1], qc._read_shared_strings(z), max_rows=3000
            )
        frame = pd.DataFrame(rows[3:]).rename(columns=rows[2])
        phases = frame.Condition.replace("", np.nan).ffill()
        regions = frame.filter(regex="^Region").astype(float)
        if not np.isfinite(regions).all().all() or not ((regions > 0) & (regions < 20)).all().all():
            raise ValueError("Review calcium QC before using ratios")
        trace = regions.mean(axis=1)
        base = trace[phases.str.startswith("3mM Glucose")].mean()
        g = trace[phases.str.startswith("16.7mM Glucose")]
        k = trace[phases.str.startswith("KCl")]
        reports.append(
            dict(
                file=path.name,
                sha256=sha256_file(path),
                regions=regions.shape[1],
                frames=len(trace),
                baseline=base,
                glucose=g.mean() / base,
                kcl=k.quantile(0.95) / base,
            )
        )
        ax.plot(regions, alpha=0.55, lw=1)
        ax.plot(trace, color="#193852", lw=1.6)
        for part, label in [(g, "16.7 mM"), (k, "KCl")]:
            ax.axvspan(part.index.min(), part.index.max(), alpha=0.10, color="#188279")
            ax.text(part.index.min() + 2, 3.65, label)
        ax.set_ylim(0.5, 4.05)
        ax.set_ylabel("340 / 380")
        ax.set_title(
            f"Run {len(reports)}   |   {regions.shape[1]} region(s)   |   Glucose / baseline {g.mean() / base:.2f}   |   KCl P95 / baseline {k.quantile(0.95) / base:.2f}",
            loc="left",
        )
    ax.set_xlabel("Frame within run")
    fig.savefig(out / "calcium_122.png", dpi=160)
    plt.close(fig)
    x = pd.DataFrame(reports)
    cols = ["glucose", "kcl"]
    original = read_snapshot_table("calcium_summary").loc[
        "HPAP-122", ["ca_g167_ratio", "ca_kcl_ratio"]
    ]
    avg = x[cols].mean()
    np.testing.assert_allclose(avg, original.to_numpy(float), atol=0.00011)
    report = {
        "runs": reports,
        "equal_run": avg.to_dict(),
        "region_count_weighted_run_ratios": dict(
            zip(cols, np.average(x[cols], axis=0, weights=x.regions).tolist())
        ),
    }
    (out / "calcium_122.json").write_text(json.dumps(report, indent=2))
    print(report)


if __name__ == "__main__":
    out = Path(os.environ.get("PANCREAS_OUT", "runs/m2"))
    out.mkdir(exist_ok=True, parents=True)
    audit(out)
