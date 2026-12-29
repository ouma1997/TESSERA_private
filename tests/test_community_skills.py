import io
import json
import unittest
import urllib.error
from unittest.mock import Mock

from agents import PhysiologyAgent
from agents.explorer import ask
from config import MODALITY_SKILLS, SKILLS_DIR, SYSTEM_ROOT
from core.llm import LLMResponse
from core.skills import SkillIndex, _parse_frontmatter, load_skills_for_modality, match_reference


class CommunitySkillsTests(unittest.TestCase):
    def test_bundled_resources(self):
        index = SkillIndex(SYSTEM_ROOT / "pancreas_analysis_skills")
        self.assertEqual(len(index.entries), 7)
        self.assertEqual(len(index.text), 26)
        scripts = {path for path in index.hashes if path.endswith(".py")}
        self.assertEqual(scripts, {
            "pancreas-clinical-and-genetics/scripts/audit_clinical_labels.py",
            "pancreas-islet-physiology/scripts/check_physiology_qc.py",
        })

    def test_no_prefix_limit(self):
        index = SkillIndex()
        loaded = set()
        for mode in MODALITY_SKILLS:
            docs = load_skills_for_modality(mode)
            context, receipt = index.context(docs, "insulin G16.7 protocol")
            self.assertEqual(receipt["mode"], "full_body")
            for doc in docs:
                loaded.add(doc.name)
                body = _parse_frontmatter(doc.path.read_text())[1]
                self.assertEqual(doc.body, body)
                self.assertIn(body, context)
        self.assertEqual(loaded, set(index.entries))
        self.assertEqual(len(index.text), 26)

    def test_source_locations(self):
        index = SkillIndex()
        docs = load_skills_for_modality("physiology")
        context, record = index.context(docs, "Vanderbilt glucose perifusion insulin g167 purity")
        self.assertIn("Step 7: Islet Isolation", context)
        self.assertIn("Standard Execution Sequence", context)
        self.assertTrue(any("community_literature" in r["path"] for r in record["references"]))
        for ref in record["references"]:
            text = (SKILLS_DIR / ref["path"]).read_text().splitlines()
            self.assertTrue(ref["text"].startswith(text[ref["line"] - 1].strip()))

    def test_section_retry_and_receipt(self):
        llm = Mock()
        problem = urllib.error.HTTPError(
            "http://localhost", 400, "Bad Request", {}, io.BytesIO(b"context length exceeded")
        )
        llm.chat.side_effect = [
            problem,
            LLMResponse(
                "mock", json.dumps(dict(choice="yes", reason="test", method_ref="R999")), False, {}
            ),
        ]
        agent = PhysiologyAgent(llm_client=llm)
        result = ask(agent, "Which calcium protocol?", {}, ["yes"])
        self.assertEqual(result["skills"]["mode"], "sections")
        self.assertIsNone(result["method_ref"])
        msgs = [c.args[0][0]["content"] for c in llm.chat.call_args_list]
        self.assertIn(agent.skills[-1].body, msgs[0])
        self.assertIn("Never pool raw UPenn", msgs[1])
        self.assertIn("Local-Only Privacy", msgs[1])
        self.assertNotIn("[truncated]", msgs[1])

    def test_unrelated_request_failure_is_not_silently_retried(self):
        llm = Mock()
        llm.chat.side_effect = urllib.error.HTTPError(
            "http://localhost", 400, "Bad Request", {}, io.BytesIO(b"invalid model")
        )
        with self.assertRaises(urllib.error.HTTPError):
            PhysiologyAgent(llm_client=llm).reason("OCR")
        self.assertEqual(llm.chat.call_count, 1)

    def test_reference_requires_verbatim_source(self):
        item = dict(id="R4", path="study.md", line=6, text="Results using training donors only.")
        receipt = {"references": [item]}
        obj = dict(method_ref="R4", method_quote="training donors only", method_use="method")
        self.assertEqual(match_reference(obj, receipt)["citation_status"], "excerpt_matched")
        obj["method_use"] = "other.md says this"
        self.assertIsNone(match_reference(obj, receipt)["method_ref"])
        obj["method_quote"] = "invented unrelated text"
        self.assertEqual(match_reference(obj, receipt)["citation_status"], "unmatched")
