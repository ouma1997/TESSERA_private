import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

from agents import ClinicalAgent, PhysiologyAgent
from agents.explorer import curiosity, fit_direction, project
from core.ledger import BiTemporalClaimLedger
from core.synthetic import synthetic_frames
from eval.decision_point_1 import _knn_feature, shuffle_within_fold
from research import history_from, main, partition, run_round


class ResearchTests(unittest.TestCase):
    def test_fold_shuffle(self):
        ids = list("abcdef")
        x = pd.DataFrame({"id": ids}, index=ids)
        shuffled = shuffle_within_fold(x, ids[:3], ids[3:], np.random.default_rng(12))
        self.assertEqual(set(shuffled.loc[ids[:3], "id"]), set(ids[:3]))
        self.assertEqual(set(shuffled.loc[ids[3:], "id"]), set(ids[3:]))

    def test_knn_missing_query_excludes_self(self):
        agent = PhysiologyAgent(attach_skills=False)
        x = pd.DataFrame({"x": [np.nan, 1.0, 2.0]}, index=list("abc"))
        y = pd.Series([999.0, 2.0, 4.0], index=x.index)
        self.assertEqual(_knn_feature(agent, x, list(x.index), y, ["a"])[0], 3.0)

    def test_absent_view_stays_missing(self):
        x = pd.DataFrame({"a": np.arange(24.0)})
        m = fit_direction(x, x.a)
        self.assertTrue(project(x * np.nan, m).isna().all())
        self.assertGreater(project(x, m).corr(x.a), 0.99)

    def test_memory_novelty(self):
        x = pd.DataFrame({"a": np.arange(32.0), "b": np.random.default_rng(1).normal(size=32)})
        before = {r["target"]: r["score"] for r in curiosity(x, [])}
        after = {r["target"]: r["score"] for r in curiosity(x, [], {"axis": x.a})}
        self.assertLess(after["a"], before["a"] / 2)

    def test_held_out_perturbation(self):
        agents = [PhysiologyAgent(attach_skills=False), ClinicalAgent(attach_skills=False)]
        frames = synthetic_frames(1228)
        tr, va, te = partition(frames["physiology"].dropna(how="all").index, 1228)
        r = run_round(agents, frames, tr, va, [])
        for x in frames.values():
            x.loc[te, :] = 1e6
        self.assertEqual(r, run_round(agents, frames, tr, va, []))
        self.assertFalse(set(r["request"]["reference_entity_ids"]) & set(te + va))

    def test_persistence_isolation_and_freeze(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            args = ["research.py", "--demo", "--out", tmp, "--steps", "1"]
            with patch("sys.argv", args):
                main()
            with patch("sys.argv", args + ["--freeze"]):
                main()
            self.assertEqual(json.loads((out / "summary.json").read_text())["loaded"], 1)
            trace = json.loads((out / "trace.json").read_text())
            self.assertEqual(trace[1]["previous_claims"], [trace[0]["claim_id"]])
            with patch("sys.argv", args), self.assertRaises(RuntimeError):
                main()
            ledger = BiTemporalClaimLedger(out / "memory.sqlite", out / "memory.jsonl")
            try:
                release = json.loads((out / "frozen.json").read_text())["release"]
                with self.assertRaises(ValueError):
                    history_from(ledger, release, trace[0]["used_ids"][:1])
            finally:
                ledger.close()
