"""Summarize frozen experiments without changing the exploration memory."""

import json
import os
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from config import SYSTEM_ROOT
from core.schema import sha256_file, sha256_json

LABELS = {
    "c_peptide_ng_ml": "C-peptide",
    "gcg_g167_mean": "Glucagon G16.7",
    "ins_g167_mean": "Insulin G16.7",
    "ins_kcl_peak": "Insulin KCl",
    "cold_ischemia_hours": "Cold ischemia",
    "male": "Sex indicator",
    "islet_viability_percent": "Viability",
    "ocr_mean": "Oxygen use",
    "ca_kcl_ratio": "Calcium KCl",
    "ca_g167_ratio": "Calcium G16.7",
    "hba1c": "HbA1c",
}


def summarize(out):
    rows = []
    for scenario in ("exploration", "no_memory", "ranking"):
        sub = out / scenario
        trace = json.loads((sub / "trace.json").read_text())
        frozen = json.loads((sub / "frozen.json").read_text())
        if sha256_file(sub / "trace.json") != frozen["trace_sha"]:
            raise ValueError("Changed trace")
        part = json.loads((sub / "partition.json").read_text())
        if sha256_json(part) != frozen["release"]:
            raise ValueError("Changed partition")
        prev = "0" * 64
        for line in (sub / "memory.jsonl").read_text().splitlines():
            event = json.loads(line)
            digest = event.pop("event_hash")
            if event["prev_hash"] != prev or sha256_json(event) != digest:
                raise ValueError("Corrupt memory")
            prev = digest
        audit = pd.read_csv(sub / "audit.csv")
        for i, r in enumerate(trace):
            assert r["target"] == audit.target.iloc[i]
            assert not set(part["test"]).intersection(r["used_ids"])
            assert set(r["request"]["reference_entity_ids"]) <= set(part["discovery"])
            check = r["challenge"]
            rows.append(
                dict(
                    scenario=scenario,
                    step=i + 1,
                    owner=r["owner"],
                    target=r["target"],
                    block=r["action"]["choice"],
                    check=check["choice"],
                    outcome=check["status"],
                    response=r["decision"],
                    validation=r["validation"]["r2"],
                    recheck=check.get("matched_alternative", {}).get("r2"),
                    test=audit.r2.iloc[i],
                    n=audit.n.iloc[i],
                    learned_axes=",".join(r["learned_axes"]),
                )
            )
    trials = pd.DataFrame(rows)
    trials.to_csv(out / "trials.csv", index=False)
    plot(out, trials)
    files = [*SYSTEM_ROOT.glob("*.py"), *SYSTEM_ROOT.glob("*/*.py"), SYSTEM_ROOT / "reproduce.sh"]
    files += [p for p in out.rglob("*") if p.is_file() and p.name != "checksums.json"]
    hashes = {
        str(p.relative_to(SYSTEM_ROOT) if p.is_relative_to(SYSTEM_ROOT) else p): sha256_file(p)
        for p in files
    }
    (out / "checksums.json").write_text(json.dumps(hashes, indent=2))


def plot(out, trials):
    plt.rcParams.update(
        {
            "font.size": 10,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.spines.left": False,
            "text.color": "#19374c",
            "axes.edgecolor": "#bac7cc",
        }
    )
    fig, (ax, b) = plt.subplots(1, 2, figsize=(13.6, 5.8))
    fig.subplots_adjust(left=0.065, right=0.965, bottom=0.225, top=0.765, wspace=0.54)
    fig.text(
        0.055, 0.91, "Pancreas Agent   /   What changed after review?", weight="bold", fontsize=19
    )
    fig.text(
        0.055,
        0.85,
        "HPAP    •    110 discovery, 37 validation and 37 test donors    •    8 questions per condition",
        color="#526f80",
    )
    for key, name, color, mark in [
        ("no_memory", "Qwen, no history", "#e68a58", "o"),
        ("ranking", "Ranking + memory", "#9faab8", "s"),
        ("exploration", "Qwen + memory", "#057973", "o"),
    ]:
        g = trials[trials.scenario == key]
        counts = [g.target.iloc[:i].nunique() for i in range(1, len(g) + 1)]
        ax.plot(
            g.step, counts, label=name, color=color, marker=mark, lw=2, ms=10 if mark == "s" else 6
        )
    ax.set_xticks(range(1, 9))
    ax.set_yticks(range(1, 9))
    ax.set_xlabel("Research round")
    ax.set_ylabel("Distinct endpoints tested")
    ax.grid(axis="y", alpha=0.2)
    ax.set_title("A    Exploration coverage", loc="left", weight="bold", pad=16)
    ax.legend(loc="upper left", frameon=False)
    g = trials[trials.scenario == "exploration"].iloc[::-1]
    y = np.arange(len(g))
    for i, (_, r) in enumerate(g.iterrows()):
        b.plot([r.validation, r.recheck], [i, i], color="#adbdc4", lw=1.5)
        if r.response == "keep_exploratory_direction":
            b.axhspan(i - 0.43, i + 0.43, color="#ddf3ed", zorder=-2)
    b.scatter(g.validation, y, color="#26445e", label="Validation", zorder=3)
    b.scatter(g.recheck, y, color="#dc814b", label="Stress test", marker="D", zorder=3)
    b.axvline(0, color="#83959f", lw=0.9)
    b.set_yticks(y, [str(r.step) + "   " + LABELS.get(r.target, r.target) for _, r in g.iterrows()])
    b.set_xlabel("R² on target ranks")
    b.set_title("B    Qwen + memory decisions", loc="left", weight="bold", pad=16)
    b.legend(frameon=False, loc="lower right")
    fig.text(
        0.06,
        0.075,
        "Both memory policies exclude previously tried endpoints. Green bands mark retained directions. Round 6 had no informative stress test.",
        fontsize=10,
    )
    for ext in ["png", "pdf"]:
        fig.savefig(out / ("research_review." + ext), dpi=170)
    plt.close(fig)


if __name__ == "__main__":
    summarize(Path(os.environ.get("PANCREAS_OUT", "runs/m2")))
