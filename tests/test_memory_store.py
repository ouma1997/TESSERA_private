import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from core.harness import run
from plugins.bash_sandbox import BashSandboxPlugin
from plugins.memory import MemoryPlugin, MemoryStore


@unittest.skipUnless(Path("/usr/bin/bwrap").exists(), "Bubblewrap required")
class MemoryStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.store_path = self.root / "memory_store.json"

    def test_mid_episode_propose_artifact_links_and_cross_modality_query(self) -> None:
        ep1 = self.root / "ep1_clinical"
        client1 = Mock(model="fixture")
        client1.chat.side_effect = [
            SimpleNamespace(
                content=(
                    "Extract QC stats and plot.\n```bash\n"
                    "cat <<'PY' > clean.py\n"
                    "from PIL import Image\n"
                    "Image.new('RGB', (12, 12), 'green').save('plot.png')\n"
                    "print('lb_defects=6 clean_bmi_median=24.8 n=120')\n"
                    "PY\npython clean.py\n```"
                ),
                raw_usage={},
            ),
            SimpleNamespace(
                content=(
                    "Stage QC lesson.\n```memory\n"
                    + json.dumps({
                        "op": "propose",
                        "action": "add",
                        "kind": "lesson",
                        "topic_key": "lb_in_kg_qc",
                        "title": "Pounds printed in weight_kg field",
                        "summary": "6/120 donors show ~2.2046x BMI mismatch; divide weight_kg by 2.20462.",
                        "details": {"count": 6, "ratio_bounds": [2.0, 2.4], "n": 120},
                        "support_n": 120,
                        "qc_quality": "high",
                        "steps": [1],
                        "evidence_quote": "lb_defects=6 clean_bmi_median=24.8 n=120",
                        "work_files": ["clean.py"],
                    })
                    + "\n```"
                ),
                raw_usage={},
            ),
            SimpleNamespace(
                content=(
                    "Stage strong claim.\n```memory\n"
                    + json.dumps({
                        "op": "propose",
                        "action": "add",
                        "kind": "claim",
                        "topic_key": "beta_frac_vs_ins",
                        "title": "Beta fraction positively tracks insulin secretion",
                        "summary": "Positive correlation across n=118 clean donors.",
                        "details": {"direction": "positive", "rho": 0.92, "n": 118},
                        "support_n": 118,
                        "qc_quality": "high",
                        "steps": [1],
                        "evidence_quote": "lb_defects=6 clean_bmi_median=24.8 n=120",
                    })
                    + "\n```"
                ),
                raw_usage={},
            ),
            SimpleNamespace(
                content=json.dumps({
                    "steps": [1],
                    "evidence": "lb_defects=6 clean_bmi_median=24.8 n=120",
                    "observation": "Found 6 lb-in-kg defects and median BMI 24.8.",
                    "visual": "Green test chart",
                    "limitation": "Fixture",
                    "update": "Logged QC rule",
                    "next": "Check physiology",
                }),
                raw_usage={},
            ),
        ]

        run(
            client1,
            b"a,b\n1,2\n",
            "Clinical wave",
            ep1,
            plugins=[
                BashSandboxPlugin(),
                MemoryPlugin(self.store_path, author_agent="clinical_agent", modality="clinical"),
            ],
            budget=5,
            memory_store=self.store_path,
            author_agent="clinical_agent",
            modality="clinical",
        )

        store = MemoryStore(self.store_path)
        self.assertEqual(len(store.entries), 2)
        lesson = store.get("mem_0001")
        assert lesson is not None
        self.assertEqual(lesson["author_agent"], "clinical_agent")
        self.assertEqual(lesson["status"], "active")
        self.assertTrue(lesson["has_plot"])
        self.assertIn("ep1_clinical/step-1/script.sh", lesson["artifacts"]["script_paths"])
        self.assertIn("ep1_clinical/step-1/plot.png", lesson["artifacts"]["plot_paths"])
        self.assertIn("ep1_clinical/work/clean.py", lesson["artifacts"]["work_files"])
        self.assertIn("ep1_clinical/work/clean.py", lesson["artifacts"]["artifact_sha256"])

        # Episode 2 (different modality & different dataset!) queries mem_0001 and attempts noisy override
        ep2 = self.root / "ep2_physiology"
        client2 = Mock(model="fixture")
        client2.chat.side_effect = [
            SimpleNamespace(
                content='Query clinical memory.\n```memory\n{"op": "query", "id": "mem_0001"}\n```',
                raw_usage={},
            ),
            SimpleNamespace(
                content="Run noisy pilot.\n```bash\necho 'pilot_beta_ins_rho=-0.81 n=12'\n```",
                raw_usage={},
            ),
            SimpleNamespace(
                content=(
                    "Attempt low-quality override.\n```memory\n"
                    + json.dumps({
                        "op": "propose",
                        "action": "revise",
                        "target_id": "mem_0002",
                        "kind": "claim",
                        "topic_key": "beta_frac_vs_ins",
                        "title": "Inverted pilot relationship",
                        "summary": "Pilot n=12 shows negative slope.",
                        "details": {"direction": "negative", "rho": -0.81, "n": 12},
                        "support_n": 12,
                        "qc_quality": "low",
                        "steps": [2],
                        "evidence_quote": "pilot_beta_ins_rho=-0.81 n=12",
                    })
                    + "\n```"
                ),
                raw_usage={},
            ),
            # Deliberately exhaust budget without plot.png to verify staged draft STILL commits!
            SimpleNamespace(content="```bash\necho 'done'\n```", raw_usage={}),
            SimpleNamespace(content="```bash\necho 'still no plot'\n```", raw_usage={}),
        ]
        with self.assertRaisesRegex(RuntimeError, "Budget exhausted"):
            run(
                client2,
                b"x,y\n9,10\n",  # Different input_sha256!
                "Physiology wave",
                ep2,
                plugins=[
                    BashSandboxPlugin(),
                    MemoryPlugin(self.store_path, author_agent="physiology_agent", modality="physiology"),
                ],
                budget=4,
                memory_store=self.store_path,
                author_agent="physiology_agent",
                modality="physiology",
            )

        # Verify: 1) ep2 saw ep1's cross-modality catalog; 2) noisy override was QUARANTINED;
        #         3) mem_0002 remained active; 4) commit happened even though budget exhausted!
        first_prompt = client2.chat.call_args_list[0].args[0][1]["content"]
        self.assertIn("mem_0001", first_prompt)
        store2 = MemoryStore(self.store_path)
        incumbent = store2.get("mem_0002")
        quarantined = store2.get("mem_0003")
        assert incumbent is not None and quarantined is not None
        self.assertEqual(incumbent["status"], "active")
        self.assertEqual(incumbent["details"]["direction"], "positive")
        self.assertEqual(quarantined["status"], "quarantined")
        self.assertEqual(store2.stats()["contradiction_rate"], 0.0)

    def test_supersede_stronger_evidence_and_asymmetric_trust_pruning(self) -> None:
        ep = self.root / "ep_evolve"
        (ep / "step-1").mkdir(parents=True)
        (ep / "step-1/console.txt").write_text("ocr_rho=0.04 n=120\n", encoding="utf-8")
        (ep / "step-1/script.sh").write_text("echo ok\n", encoding="utf-8")

        store = MemoryStore(self.store_path)
        r1 = store.commit_drafts(
            [
                {
                    "action": "add",
                    "kind": "claim",
                    "topic_key": "ocr_vs_insulin",
                    "title": "Provisional OCR expectation",
                    "summary": "Expected positive OCR-insulin correlation.",
                    "details": {"direction": "positive", "n": 12},
                    "support_n": 12,
                    "qc_quality": "medium",
                    "steps": [1],
                    "evidence_quote": "ocr_rho=0.04 n=120",
                }
            ],
            out_dir=ep,
            successful={1: ep / "step-1"},
            input_sha256="abc",
            author_agent="clinical_agent",
            modality="clinical",
        )
        self.assertEqual(r1.accepted, ["mem_0001"])

        # Stronger n=120 high-QC evidence supersedes provisional claim
        r2 = store.commit_drafts(
            [
                {
                    "action": "revise",
                    "target_id": "mem_0001",
                    "kind": "claim",
                    "topic_key": "ocr_vs_insulin",
                    "title": "OCR has no association with insulin",
                    "summary": "Verified null correlation (rho=0.04, n=120).",
                    "details": {"direction": "null", "rho": 0.04, "n": 120},
                    "support_n": 120,
                    "qc_quality": "high",
                    "steps": [1],
                    "evidence_quote": "ocr_rho=0.04 n=120",
                }
            ],
            out_dir=ep,
            successful={1: ep / "step-1"},
            input_sha256="def",
            author_agent="physiology_agent",
            modality="physiology",
        )
        self.assertEqual(r2.superseded, [("mem_0001", "mem_0002")])
        self.assertEqual(store.get("mem_0001")["status"], "superseded")
        self.assertEqual(store.get("mem_0002")["status"], "active")
        self.assertEqual(store.get("mem_0002")["supersedes"], "mem_0001")

        # Asymmetric decay archives repeatedly penalized entries out of active catalog
        for _ in range(5):
            store.penalize("mem_0002", reason="failed replication")
        self.assertEqual(store.get("mem_0002")["status"], "archived")
        self.assertNotIn("mem_0002", store.render_catalog())

    def test_fabricated_evidence_quote_rejected(self) -> None:
        ep = self.root / "ep_bad"
        (ep / "step-1").mkdir(parents=True)
        (ep / "step-1/console.txt").write_text("n=50 rho=0.10\n", encoding="utf-8")
        store = MemoryStore(self.store_path)
        rep = store.commit_drafts(
            [
                {
                    "action": "add",
                    "kind": "claim",
                    "topic_key": "fake",
                    "title": "Fabricated",
                    "summary": "Fake number",
                    "steps": [1],
                    "evidence_quote": "n=50 rho=0.99",
                }
            ],
            out_dir=ep,
            successful={1: ep / "step-1"},
            input_sha256="abc",
            author_agent="clinical_agent",
            modality="clinical",
        )
        self.assertEqual(len(rep.accepted), 0)
        self.assertEqual(len(rep.rejected), 1)

    def test_json_fenced_memory_routing_and_batch_drafts(self) -> None:
        from core.harness import parse

        action, body = parse(
            'Stage now.\n```json\n{"op": "propose", "drafts": [{"action": "add", "kind": "lesson"}]}\n```',
            ("bash", "memory"),
        )
        self.assertEqual(action, "memory")
        self.assertEqual(json.loads(body)["op"], "propose")

        xml_action, xml_body = parse(
            "<tool_call><function=memory><parameter=op>propose</parameter>"
            "<parameter=steps>[1, 2]</parameter><parameter=support_n>120</parameter></function></tool_call>",
            ("bash", "memory"),
        )
        self.assertEqual(xml_action, "memory")
        parsed = json.loads(xml_body)
        self.assertEqual(parsed["steps"], [1, 2])
        self.assertEqual(parsed["support_n"], 120)

    def test_finish_note_memory_drafts_and_trace_html_renderer(self) -> None:
        from core.trace import render_run_root

        ep = self.root / "ep_finish_drafts"
        client = Mock(model="fixture")
        client.chat.side_effect = [
            SimpleNamespace(
                content=(
                    "Plot and compute.\n```bash\npython -c \""
                    "from PIL import Image; Image.new('RGB',(8,8),'blue').save('plot.png'); "
                    "print('scale_factor=4.0 n=120')\"\n```"
                ),
                raw_usage={"completion_tokens": 20, "total_tokens": 100},
                reasoning="Check lab scale factor before plotting.",
            ),
            SimpleNamespace(
                content=json.dumps({
                    "steps": [1],
                    "evidence": "scale_factor=4.0 n=120",
                    "observation": "Lab scale factor is 4.0.",
                    "visual": "Blue chart",
                    "limitation": "Fixture",
                    "update": "Logged scale",
                    "next": "Apply to Lab_B",
                    "memory_drafts": [
                        {
                            "action": "add",
                            "kind": "lesson",
                            "topic_key": "lab_scale_4x",
                            "title": "Lab_B 4x offset",
                            "summary": "Multiply Lab_B by 4.0.",
                            "support_n": 120,
                            "qc_quality": "high",
                            "steps": [1],
                            "evidence_quote": "scale_factor=4.0 n=120",
                        }
                    ],
                }),
                raw_usage={"completion_tokens": 40, "total_tokens": 150},
                reasoning="Ready to finish and commit draft.",
            ),
        ]
        run(
            client,
            b"x\n1\n",
            "Physiology test",
            ep,
            plugins=[BashSandboxPlugin(), MemoryPlugin(self.store_path, author_agent="physiology_agent", modality="physiology")],
            budget=3,
            memory_store=self.store_path,
            author_agent="physiology_agent",
            modality="physiology",
        )
        store = MemoryStore(self.store_path)
        self.assertEqual(len(store.entries), 1)
        self.assertEqual(store.entries[0]["topic_key"], "lab_scale_4x")
        events = [json.loads(l) for l in (ep / "events.jsonl").read_text().splitlines()]
        self.assertEqual(events[0]["reasoning"], "Check lab scale factor before plotting.")
        self.assertIn("scale_factor=4.0 n=120", events[0]["observation"])

        idx_html = render_run_root(self.root)
        self.assertTrue(idx_html.is_file())
        self.assertTrue((ep / "trace.html").is_file())
        self.assertIn("Check lab scale factor before plotting.", (ep / "trace.html").read_text())
        self.assertIn("mem_0001", idx_html.read_text())
        self.assertIn("[OK]", idx_html.read_text())
