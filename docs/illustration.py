"""Rebuild the documentation figure from synthetic data only. Run from the repo root."""

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import rankdata, spearmanr

from core.synthetic import synthetic_frames
from research import partition


def synthetic_results():
    frames = synthetic_frames(1228)
    x, y = frames["clinical"].c_peptide_ng_ml, frames["physiology"].ins_kcl_peak
    ids = partition(frames["physiology"].dropna(how="all").index, 1228)[0]
    data = pd.DataFrame({"x": x, "y": y}).loc[ids].dropna()
    lo, hi = data.x.quantile([0.1, 0.9])
    keep = data.x.between(lo, hi)
    rng = np.random.default_rng(1228)
    paired = data.to_numpy()
    estimates = [spearmanr(z).statistic for z in (paired, paired[keep])]
    boot, null = [], []
    for _ in range(1000):
        sample = paired[rng.integers(len(paired), size=len(paired))]
        a, b = np.quantile(sample[:, 0], [0.1, 0.9])
        middle = sample[(sample[:, 0] >= a) & (sample[:, 0] <= b)]
        boot.append([spearmanr(z).statistic for z in (sample, middle)])
        null.append(spearmanr(paired[:, 0], rng.permutation(paired[:, 1])).statistic)
    intervals = np.percentile(boot, [2.5, 97.5], axis=0).T
    data["central"] = keep
    data[["x_rank", "y_rank"]] = rankdata(paired, axis=0)
    summary = pd.DataFrame(intervals, columns=["low", "high"], index=["all", "central"])
    summary["rho"] = estimates
    summary.loc["shuffled", ["low", "high"]] = np.percentile(null, [2.5, 97.5])
    return len(ids), data, summary


def draw(out, discovery_n, data, summary):
    keep = data.central

    ink, blue, rust, gray = "#162F41", "#006E83", "#B94C22", "#617486"
    plt.rcParams.update({
        "font.size": 8, "text.color": ink, "axes.labelcolor": ink,
        "axes.edgecolor": gray, "xtick.color": gray, "ytick.color": gray,
        "axes.spines.top": False, "axes.spines.right": False,
        "svg.fonttype": "none", "svg.hashsalt": "tessera", "pdf.fonttype": 42,
    })
    fig = plt.figure(figsize=(7.1, 3.95))
    fig.text(.025, .93, "Does the association survive a change of sample?", size=12, weight="bold")
    fig.text(.975, .93, "SYNTHETIC", ha="right", color=rust, weight="bold")
    fig.text(.025, .855, f"A    Discovery  {discovery_n}     →     Paired  {len(data)}"
             f"     →     Central 80% of X  {keep.sum()}", weight="bold")
    fig.text(.975, .855, "One point per simulated donor", ha="right", color=gray)
    fig.text(.025, .75, "B    Paired observations", weight="bold", size=9)
    fig.text(.51, .75, "C    Estimate and sensitivity", weight="bold", size=9)
    ax = fig.add_axes([.098, .245, .34, .45])
    u, v = data.x_rank, data.y_rank
    for mask, color, marker in [(keep, blue, "o"), (~keep, rust, "x")]:
        ax.scatter(u[mask], v[mask], color=color, marker=marker, s=11, linewidths=.8)
    ax.set(xlabel="Clinical feature X  (rank)", ylabel="Physiology feature Y  (rank)")
    ax = fig.add_axes([.63, .35, .32, .31])
    ax.axvline(0, color=gray, lw=.7, ls="--")
    for j, (key, color) in enumerate([("all", ink), ("central", blue)]):
        score = summary.loc[key, "rho"]
        limits = summary.loc[key, ["low", "high"]]
        ax.hlines(2-j, *limits, color=color, lw=1.7)
        ax.plot(score, 2-j, "o", color=color, ms=5)
        ax.text(.98, 2-j, f"{score:+.2f}", ha="right", va="center", color=color)
    ax.hlines(0, *summary.loc["shuffled", ["low", "high"]], lw=6, color="#BDCBD4")
    ax.set(yticks=[2, 1, 0], yticklabels=["All pairs", "Central X", "Shuffled"],
           xlim=(-1, 1), ylim=(-.55, 2.45), xticks=[-1, -.5, 0, .5, 1], xlabel="Spearman ρ")
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    fig.text(.51, .18, "Lines show 95% bootstrap intervals.\nBand shows the central 95% under shuffling.",
             color=gray, linespacing=1.4)
    fig.text(.025, .048, "×  X tails omitted in the sensitivity analysis", color=rust)
    fig.text(.975, .048, "Illustration only  /  No biological inference", ha="right", color=gray)
    fig.savefig(out, dpi=180, metadata={"Date": None} if out.suffix == ".svg" else {})
    plt.close(fig)
    if out.suffix == ".svg":
        lines = out.read_text(encoding="utf-8").splitlines()
        out.write_text("\n".join(line.rstrip() for line in lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    output = parser.parse_args().output
    n, points, estimates = synthetic_results()
    print(f"Discovery: {n}, paired: {len(points)}, central: {points.central.sum()}")
    print(estimates)
    draw(output, n, points, estimates)
