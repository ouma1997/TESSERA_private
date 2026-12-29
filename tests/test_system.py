"""Focused unit and integration tests for TESSERA."""

from __future__ import annotations

import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from agents import ClinicalAgent, IHCAgent, PhysiologyAgent, ScRNAAgent, SpatialAgent, WGSAgent
from config import SKILLS_DIR, SNAPSHOT_DB
from core.ledger import BiTemporalClaimLedger
from core.llm import LocalQwenClient
from core.pankgraph import PanKgraphClient
from core.schema import (
    ClaimProposal,
    ConceptSpec,
    NumericMessage,
    PrivacyEgressError,
    assert_deidentified_egress,
    cap_effective_trust,
    norm_hpap_id,
)
from core.skills import load_skills_for_modality
from core.splits import assert_no_donor_overlap, dedup_by_source_root, make_donor_kfold
from eval.decision_point_1 import run_quantitative


class TestPancreasSystem(unittest.TestCase):
    def test_schema_and_privacy(self) -> None:
        self.assertEqual(norm_hpap_id("hpap012"), "HPAP-012")
        self.assertEqual(cap_effective_trust(3, 0.99), 0.30)
        self.assertEqual(cap_effective_trust(1, 0.95), 0.90)
        with self.assertRaises(PrivacyEgressError):
            assert_deidentified_egress({"path": "00.dataset/02.WGS/sample.bam"})
        assert_deidentified_egress({"path": "00.dataset/02.WGS/sample.bam"}, allow_local_host=True)

        msg = NumericMessage(
            msg_id="nm_1",
            sender="clinical",
            receiver="physiology",
            object_level="donor",
            match_granularity="same_donor",
            model_version="v0.1",
            reference_entity_ids=("HPAP-001", "HPAP-002"),
            payload_type="knn_rank",
            payload={"neighbors": []},
        )
        self.assertEqual(msg.sender, "clinical")
        spec = ConceptSpec(
            concept_id="c_u17", version="v1", status="unnamed_shared", object_level="region"
        )
        self.assertIsNone(spec.name)

    def test_ledger_gates_cascade_and_isolation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = pathlib.Path(tmp)
            ledger = BiTemporalClaimLedger(t / "l.sqlite", t / "l.jsonl", reset=True)
            try:
                ledger.record_run(
                    "run_1", "qc", "s1", "i1", "o1", "donor", ["HPAP-001", "HPAP-002"]
                )
                dm1, _ = ledger.upsert_manifest(
                    "HPAP-001", "hpap", "v1", "ND", {"age": 40}, {}, "sha1", "2025-01-01"
                )

                # Missing receipt forces tentative + tier 3
                r_bad = ledger.commit_claim(
                    ClaimProposal(
                        cohort_release="v1",
                        slot_key="s_bad",
                        subject_entity="HPAP-001",
                        predicate="dx",
                        value={"dx": "ND"},
                        status="supported",
                        origin_tier=1,
                        requested_score=0.9,
                        donor_ids=("HPAP-001",),
                        falsification_ref="f1",
                        valid_from="2025-01-01",
                        receipt_run_id="missing",
                    )
                )
                self.assertEqual(r_bad["status"], "tentative")
                self.assertEqual(r_bad["origin_tier"], 3)

                # Valid claim linked to manifest
                r1 = ledger.commit_claim(
                    ClaimProposal(
                        cohort_release="v1",
                        slot_key="s_dx",
                        subject_entity="HPAP-001",
                        predicate="dx",
                        value={"dx": "ND"},
                        status="supported",
                        origin_tier=1,
                        requested_score=0.9,
                        donor_ids=("HPAP-001",),
                        falsification_ref="f1",
                        valid_from="2025-01-01",
                        receipt_run_id="run_1",
                        source_root_id="src_A",
                    ),
                    depends_on=(dm1,),
                )
                self.assertEqual(r1["status"], "supported")

                # Conflicting claim keeps both contested
                r2 = ledger.commit_claim(
                    ClaimProposal(
                        cohort_release="v1",
                        slot_key="s_dx",
                        subject_entity="HPAP-001",
                        predicate="dx",
                        value={"dx": "T1DM"},
                        status="supported",
                        origin_tier=1,
                        requested_score=0.8,
                        donor_ids=("HPAP-001",),
                        falsification_ref="f2",
                        valid_from="2025-01-01",
                        receipt_run_id="run_1",
                        source_root_id="src_A",
                    )
                )
                self.assertTrue(r2["contested"])
                self.assertEqual(ledger.count_independent_sources("s_dx", "v1"), 1)
                self.assertEqual(
                    len(ledger.get_ranked_conflict_pack("s_dx", "v1", exclude_donors={"HPAP-001"})),
                    0,
                )

                # Manifest update cascades needs_recheck
                _, cascaded = ledger.upsert_manifest(
                    "HPAP-001", "hpap", "v2", "T1DM", {"age": 40}, {}, "sha2", "2025-08-18"
                )
                self.assertGreaterEqual(cascaded, 1)

                ok, n_ev = ledger.verify_hash_chain()
                self.assertTrue(ok)
                self.assertGreaterEqual(n_ev, 4)
                rebuilt_path = ledger.rebuild_from_jsonl(t / "rebuilt.sqlite")
                self.assertTrue(rebuilt_path.exists())
            finally:
                ledger.close()

    def test_splits_and_dedup(self) -> None:
        donors = [f"HPAP-{i:03d}" for i in range(1, 21)]
        splits = make_donor_kfold(donors, n_splits=5, seed=1228)
        self.assertEqual(len(splits), 5)
        with self.assertRaises(ValueError):
            assert_no_donor_overlap(["HPAP-001"], ["HPAP-001", "HPAP-002"])
        deduped = dedup_by_source_root(
            [
                {"claim_id": "c1", "source_root_id": "r1"},
                {"claim_id": "c2", "source_root_id": "r1"},
                {"claim_id": "c3", "source_root_id": "r2"},
            ]
        )
        self.assertEqual(len(deduped), 2)

    @unittest.skipUnless((SKILLS_DIR / "manifest.json").is_file(), "Requires local HPAP resources")
    def test_skills_and_llm_guard(self) -> None:
        c_skills = [s.name for s in load_skills_for_modality("clinical")]
        p_skills = [s.name for s in load_skills_for_modality("physiology")]
        self.assertIn("pancreas-clinical-and-genetics", c_skills)
        self.assertIn("pancreas-islet-physiology", p_skills)

        client = LocalQwenClient()
        self.assertEqual(client.model, "qwen4-35b-a3b-official-ud-iq4_xs")
        with self.assertRaises(ValueError):
            LocalQwenClient(model="qwen4-35b-a3b-uncensored-heretic-v3-ud-iq4_xs")

    @unittest.skipUnless(
        SNAPSHOT_DB.is_file() and (SKILLS_DIR / "manifest.json").is_file(),
        "Requires local HPAP resources",
    )
    def test_clinical_physiology_and_tbd_agents(self) -> None:
        ca = ClinicalAgent()
        pa = PhysiologyAgent()
        cx, _ = ca.load()
        px, _ = pa.load()
        self.assertGreater(len(cx), 200)
        self.assertGreater(len(px), 200)
        self.assertEqual(len(ca.skills), 2)
        self.assertEqual(len(pa.skills), 2)

        common = sorted(cx.index.intersection(px.dropna(subset=["ins_g167_mean"]).index))
        ca.fit_scaler(cx, common[1:])
        msg = ca.build_neighbor_message(cx, common[0], common[1:], receiver="physiology", k=3)
        self.assertEqual(len(msg.payload["neighbors"]), 3)

        for cls in (ScRNAAgent, SpatialAgent, IHCAgent, WGSAgent):
            agent = cls(attach_skills=False)
            self.assertEqual(agent.status, "TBD")
            with self.assertRaises(NotImplementedError):
                agent.load()

    @unittest.skipUnless(SNAPSHOT_DB.is_file(), "Requires local HPAP resources")
    def test_decision_point_1_quantitative(self) -> None:
        res = run_quantitative(target_view="penn", n_splits=5, k=5, seed=1228)
        self.assertGreater(res["n_donors"], 100)
        self.assertIn("clinical_only", res["r2"])
        self.assertIn("plus_numeric", res["r2"])
        self.assertIn("plus_shuffled", res["r2"])

    def test_pankgraph_egress_and_claim_proposal(self) -> None:
        kg = PanKgraphClient()
        with self.assertRaises(PrivacyEgressError):
            kg.query("MATCH (g:Gene {name:$s}) RETURN g.id", {"s": "02.wgs"})
        with self.assertRaises(ValueError):
            kg.gene_pathways("INS", kind="InvalidLabel")
        prop = kg.to_claim_proposal(
            cohort_release="hpap_v01",
            symbol="INS",
            predicate="t1d_deg",
            value={"cell": "CL_0000169"},
            release_id="PanKgraph_20261209_local_review",
            valid_from="2026-12-29",
        )
        self.assertEqual(prop.origin_tier, 2)
        self.assertEqual(prop.tag_prefix, "LIT:")
        self.assertEqual(prop.requested_score, 0.60)
        ca = ClinicalAgent(attach_skills=False)
        self.assertIsInstance(ca.kg, PanKgraphClient)


if __name__ == "__main__":
    unittest.main()
