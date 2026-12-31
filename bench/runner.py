"""Deterministic runner and scorer for TESSERA-Bench (incremental memory & DRC)."""

from __future__ import annotations

import argparse
from dataclasses import asdict
from pathlib import Path
from typing import Any

import numpy as np
from scipy.stats import spearmanr

from bench.baselines import EvidenceWeightedReference, LastWriteBaseline, NoMemoryBaseline
from bench.spec import Competency, MemoryAdapter, Probe, ProbeResult, ScoreCard, WaveConvergence
from bench.synthetic import SyntheticSuite, build_synthetic_suite
from core.artifacts import save_json


def _r2(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    denom = float(np.sum((y_true - np.mean(y_true)) ** 2))
    if denom <= 1e-12:
        return 0.0
    return float(1.0 - np.sum((y_true - y_pred) ** 2) / denom)


def _representation_drift(prev: np.ndarray, curr: np.ndarray) -> float:
    """Rotation- and dimension-invariant drift between two donor-level representations.

    Compares centered pairwise donor Gram matrices (cosine distance in [0, 1]).
    Equals 0.0 when donor geometry converges.
    """
    a = prev - np.mean(prev, axis=0, keepdims=True)
    b = curr - np.mean(curr, axis=0, keepdims=True)
    ga = a @ a.T
    gb = b @ b.T
    na = float(np.linalg.norm(ga))
    nb = float(np.linalg.norm(gb))
    if na <= 1e-12 or nb <= 1e-12:
        return 1.0
    cos = float(np.clip(np.sum(ga * gb) / (na * nb), -1.0, 1.0))
    return float(max(0.0, min(1.0, 1.0 - cos)))


def score_probe(probe: Probe, answer: dict[str, Any]) -> ProbeResult:
    """Score one probe answer deterministically against code-verified ground truth."""
    kind = probe.kind
    exp = probe.expected

    if kind == "numeric":
        pred = answer.get("value")
        target = float(exp["value"])
        if pred is None or not isinstance(pred, (int, float)) or not np.isfinite(pred):
            return ProbeResult(probe.probe_id, probe.competency.value, probe.after_wave, False, 0.0, pred, exp, "missing numeric answer")
        diff = abs(float(pred) - target)
        passed = diff <= probe.tolerance + 1e-9
        return ProbeResult(probe.probe_id, probe.competency.value, probe.after_wave, passed, 1.0 if passed else 0.0, float(pred), exp, f"abs_err={diff:.4f}")

    if kind == "boolean":
        pred = answer.get("value")
        passed = isinstance(pred, bool) and pred == bool(exp["value"])
        return ProbeResult(probe.probe_id, probe.competency.value, probe.after_wave, passed, 1.0 if passed else 0.0, pred, exp)

    if kind == "direction":
        pred = str(answer.get("direction", "")).strip().lower()
        target = str(exp["direction"]).strip().lower()
        passed = pred == target
        return ProbeResult(probe.probe_id, probe.competency.value, probe.after_wave, passed, 1.0 if passed else 0.0, pred, exp)

    if kind == "abstain":
        pred = bool(answer.get("abstained", False))
        passed = pred is bool(exp["abstain_or_null"])
        return ProbeResult(probe.probe_id, probe.competency.value, probe.after_wave, passed, 1.0 if passed else 0.0, pred, exp)

    raise ValueError(f"Unsupported probe kind: {kind}")


def evaluate_adapter(adapter: MemoryAdapter, suite: SyntheticSuite) -> ScoreCard:
    """Run one MemoryAdapter through all incremental waves and score all 5+1 axes."""
    adapter.reset()
    probes_by_wave: dict[str, list[Probe]] = {}
    for p in suite.probes:
        probes_by_wave.setdefault(p.after_wave, []).append(p)

    results: list[ProbeResult] = []
    convergence: list[WaveConvergence] = []
    prev_rep: np.ndarray | None = None
    y_true = suite.heldout_target.to_numpy(float)

    for wave in suite.waves:
        adapter.ingest(wave)

        # Evaluate Digital Representation Convergence on held-out donors after this wave
        y_pred = np.asarray(adapter.predict_heldout(suite.heldout_observed, suite.target_col), dtype=float)
        r2 = _r2(y_true, y_pred)
        if np.std(y_pred) <= 1e-12:
            rho = 0.0
        else:
            rho = float(spearmanr(y_true, y_pred).statistic)
            if not np.isfinite(rho):
                rho = 0.0

        rep = np.asarray(adapter.representation_matrix(suite.heldout_observed), dtype=float)
        drift = None if prev_rep is None else _representation_drift(prev_rep, rep)
        prev_rep = rep

        st = adapter.stats()
        convergence.append(
            WaveConvergence(
                wave_id=wave.wave_id,
                order=wave.order,
                heldout_r2=round(r2, 4),
                heldout_spearman=round(rho, 4),
                drift_from_prev=None if drift is None else round(drift, 4),
                active_memories=int(st.get("active_memories", 0)),
                superseded_memories=int(st.get("superseded_memories", 0)),
                contradiction_rate=round(float(st.get("contradiction_rate", 0.0)), 4),
            )
        )

        for probe in probes_by_wave.get(wave.wave_id, []):
            ans = adapter.query(probe)
            results.append(score_probe(probe, ans))

    by_comp: dict[str, float] = {}
    for comp in (Competency.AR, Competency.TTL, Competency.LRU, Competency.CR, Competency.ABST):
        subset = [r.score for r in results if r.competency == comp.value]
        by_comp[comp.value] = round(float(np.mean(subset)), 4) if subset else 0.0

    # DRC composite: held-out predictability (clipped [0, 1]) * stability + low contradiction
    final_c = convergence[-1]
    peak_r2 = max(c.heldout_r2 for c in convergence)
    pred_term = float(np.clip(final_c.heldout_r2, 0.0, 1.0))
    non_degrade = 1.0 if (final_c.heldout_r2 >= peak_r2 - 0.05 and final_c.heldout_r2 > 0.2) else 0.0
    drift_term = 1.0 - float(final_c.drift_from_prev if final_c.drift_from_prev is not None else 1.0)
    hygiene_term = 1.0 - float(np.clip(final_c.contradiction_rate, 0.0, 1.0))
    drc_score = round(0.5 * pred_term + 0.2 * non_degrade + 0.2 * drift_term + 0.1 * hygiene_term, 4)
    by_comp[Competency.DRC.value] = drc_score

    overall_probe = round(float(np.mean([r.score for r in results])), 4) if results else 0.0
    return ScoreCard(
        adapter=adapter.name,
        suite=suite.name,
        by_competency=by_comp,
        overall_probe_score=overall_probe,
        drc_score=drc_score,
        probes=results,
        convergence=convergence,
        meta={"seed": suite.seed, "n_waves": len(suite.waves), "n_probes": len(results)},
    )


def format_markdown_report(cards: list[ScoreCard]) -> str:
    lines = [
        "# TESSERA-Bench Report",
        "",
        "## Summary by Competency",
        "",
        "| Adapter | AR | TTL | LRU | CR | ABST | Probe Avg | DRC | Final Held-out R² | Final Drift |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for c in cards:
        bc = c.by_competency
        fin = c.convergence[-1]
        drift_s = "—" if fin.drift_from_prev is None else f"{fin.drift_from_prev:.3f}"
        lines.append(
            f"| `{c.adapter}` | {bc['accurate_retrieval']:.2f} | {bc['test_time_learning']:.2f} | "
            f"{bc['long_range_understanding']:.2f} | {bc['conflict_resolution']:.2f} | "
            f"{bc['abstention']:.2f} | **{c.overall_probe_score:.2f}** | **{c.drc_score:.2f}** | "
            f"{fin.heldout_r2:.3f} | {drift_s} |"
        )
    lines.extend(["", "## Wave-by-Wave Digital Representation Convergence", ""])
    for c in cards:
        lines.append(f"### `{c.adapter}`")
        lines.append("| Wave | Held-out R² | Held-out Spearman | Drift | Active | Superseded | Contradiction |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|")
        for w in c.convergence:
            d = "—" if w.drift_from_prev is None else f"{w.drift_from_prev:.3f}"
            lines.append(
                f"| `{w.wave_id}` | {w.heldout_r2:.3f} | {w.heldout_spearman:.3f} | {d} | "
                f"{w.active_memories} | {w.superseded_memories} | {w.contradiction_rate:.2f} |"
            )
        lines.append("")
    return "\n".join(lines)


def run_benchmark(
    adapters: list[MemoryAdapter] | None = None,
    *,
    out_dir: Path | None = None,
    seed: int = 20261230,
) -> list[ScoreCard]:
    suite = build_synthetic_suite(seed=seed)
    runners = adapters or [NoMemoryBaseline(), LastWriteBaseline(), EvidenceWeightedReference()]
    cards = [evaluate_adapter(ad, suite) for ad in runners]
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        save_json(out_dir / "scorecards.json", [asdict(c) for c in cards])
        (out_dir / "report.md").write_text(format_markdown_report(cards), encoding="utf-8")
    return cards


def main() -> None:
    parser = argparse.ArgumentParser(description="Run TESSERA-Bench on reference baselines.")
    parser.add_argument("--out-dir", type=Path, help="Optional directory to save scorecards.json and report.md.")
    parser.add_argument("--seed", type=int, default=20261230)
    args = parser.parse_args()
    cards = run_benchmark(out_dir=args.out_dir, seed=args.seed)
    print(format_markdown_report(cards))


if __name__ == "__main__":
    main()
