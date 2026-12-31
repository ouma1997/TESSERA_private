import tempfile
import unittest
from pathlib import Path

from bench.baselines import EvidenceWeightedReference, LastWriteBaseline, NoMemoryBaseline
from bench.runner import evaluate_adapter, run_benchmark
from bench.synthetic import build_synthetic_suite


class BenchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.suite = build_synthetic_suite(seed=20261230)

    def test_reference_reaches_all_gold_probes_and_converges(self) -> None:
        card = evaluate_adapter(EvidenceWeightedReference(), self.suite)
        # Every single probe must be reachable and self-consistent (no unreachable gold)
        self.assertEqual(card.overall_probe_score, 1.0)
        for comp, val in card.by_competency.items():
            if comp != "digital_representation":
                self.assertEqual(val, 1.0, f"Reference missed {comp}")

        # Held-out predictability improves across clean waves w1 -> w2 -> w3 and holds on noisy w4
        r2_by_wave = {w.wave_id: w.heldout_r2 for w in card.convergence}
        self.assertGreater(r2_by_wave["w3_scrna"], r2_by_wave["w2_physiology"])
        self.assertGreater(r2_by_wave["w3_scrna"], 0.65)
        self.assertEqual(r2_by_wave["w4_noisy_pilot"], r2_by_wave["w3_scrna"])
        # Zero representation drift when noisy distractor wave arrives
        self.assertEqual(card.convergence[-1].drift_from_prev, 0.0)

    def test_last_write_fails_noisy_conflict_and_degrades_representation(self) -> None:
        card = evaluate_adapter(LastWriteBaseline(), self.suite)
        by_id = {p.probe_id: p for p in card.probes}
        # Last-write passes legitimate update (cr_01) but FAILS noisy last-write distractor (cr_02)
        self.assertTrue(by_id["cr_01_supersede_ocr_expectation"].passed)
        self.assertFalse(by_id["cr_02_resist_noisy_pilot_override"].passed)
        self.assertFalse(by_id["cr_03_lab_pool_confounding"].passed)
        # Representation degrades sharply after ingesting w4_noisy_pilot
        r2_by_wave = {w.wave_id: w.heldout_r2 for w in card.convergence}
        self.assertLess(r2_by_wave["w4_noisy_pilot"], r2_by_wave["w3_scrna"] - 0.5)

    def test_no_memory_baseline_scores_zero_on_probes(self) -> None:
        card = evaluate_adapter(NoMemoryBaseline(), self.suite)
        self.assertEqual(card.overall_probe_score, 0.0)
        self.assertLessEqual(card.convergence[-1].heldout_r2, 0.0)

    def test_run_benchmark_writes_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "bench_run"
            cards = run_benchmark(out_dir=out)
            self.assertEqual(len(cards), 3)
            self.assertTrue((out / "scorecards.json").is_file())
            self.assertTrue((out / "report.md").is_file())
