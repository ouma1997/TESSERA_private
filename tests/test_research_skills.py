import re
import tempfile
import unittest
from pathlib import Path

from plugins import RunContext
from plugins.skills import SkillIndex, SkillsPlugin


EXPECTED_RESEARCH_SKILLS = (
    "assess-source-fit",
    "challenge-interpretation",
    "defensive-data-hygiene",
    "design-fair-comparison",
    "form-open-questions",
    "numerical-diagnostics",
    "scientific-coding-workflow",
)

HYGIENE = "research/defensive-data-hygiene/SKILL.md"
DIAGNOSTICS = "research/numerical-diagnostics/SKILL.md"
RESAMPLING = "research/numerical-diagnostics/references/resampling.md"
CENTER_OVERLAP = "pancreas/pancreas-analysis-router/references/center_overlap.md"


class ResearchSkillsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.index = SkillIndex()
        cls.plugin = SkillsPlugin(cls.index, modality="clinical")

    def test_discovers_all_research_skills_cleanly(self) -> None:
        discovered = self.index.names(group="research")
        self.assertEqual(discovered, EXPECTED_RESEARCH_SKILLS)

        for name in EXPECTED_RESEARCH_SKILLS:
            entry = self.index.entries[name]
            self.assertEqual(entry.group, "research")
            self.assertEqual(entry.path.parent.name, name)
            self.assertTrue(entry.description.strip(), f"{name} missing description")
            raw = entry.path.read_text(encoding="utf-8")
            self.assertLess(len(raw), 3800, name)
            header = f"---\nname: {name}\ndescription: {entry.description}\n---\n"
            self.assertTrue(raw.startswith(header), name)
            body, digest = self.index.load_skill(name)
            self.assertEqual(len(digest), 64)
            self.assertLess(
                len(body),
                3800,
                f"{name} exceeds SkillsPlugin 3800-char observation window ({len(body)} chars)",
            )

    def test_prompt_hint_lists_all_research_skills_without_truncation(self) -> None:
        research_lines = [
            line for line in self.plugin.prompt_hint.splitlines() if "(research" in line
        ]
        self.assertEqual(len(research_lines), len(EXPECTED_RESEARCH_SKILLS))
        for name in EXPECTED_RESEARCH_SKILLS:
            matched = [line for line in research_lines if f"* {name} (research):" in line]
            self.assertEqual(len(matched), 1, f"{name} missing from prompt_hint")
            self.assertNotIn("…", matched[0], f"{name} short description truncated in prompt_hint")
            description = self.index.entries[name].description
            first_sentence = re.split(r"(?<=[.!?])\s+", description, maxsplit=1)[0]
            self.assertLessEqual(len(first_sentence), 120, name)
            self.assertTrue(matched[0].endswith(first_sentence), name)

    def test_exact_search_hits_for_core_methodology_queries(self) -> None:
        expected_top_hits = {
            "circularity": "research/design-fair-comparison/SKILL.md",
            "spatial permutation": "research/design-fair-comparison/SKILL.md",
            "cross-center replication": "research/design-fair-comparison/SKILL.md",
            "residual heterogeneity": "research/form-open-questions/SKILL.md",
            "underpowered vs falsified": "research/challenge-interpretation/SKILL.md",
            "left-censored": "research/design-fair-comparison/SKILL.md",
            "cross-fitted residual": "research/design-fair-comparison/SKILL.md",
            "memory_drafts": "research/scientific-coding-workflow/SKILL.md",
            "diagnostic plot.png": "research/scientific-coding-workflow/SKILL.md",
        }
        for query, expected_path in expected_top_hits.items():
            hits = self.index.search(query, limit=4)
            self.assertTrue(hits, f"No search hits returned for query: {query!r}")
            self.assertEqual(
                hits[0]["path"],
                expected_path,
                f"Query {query!r} top hit was {hits[0]['path']} (score={hits[0]['score']}), "
                f"expected {expected_path}",
            )

    def test_engineering_search_ranks_complete_recipes_first(self) -> None:
        queries = {
            HYGIENE: (
                "substring diagnosis", "exact diagnosis mapping", "arrow dtype",
                "pandas 3 pyarrow", "all-zero panel", "errorbar", "tight layout",
                "exact physical units",
            ),
            DIAGNOSTICS: (
                "vif collinearity", "shared subtrahend", "shared denominator",
                "ocr_spare_capacity", "multi-repeat cross-fitting", "cross-center donor overlap",
                "exact donor-label permutation", "HC3", "cluster-robust",
                "discriminating predictions", "follow-up experiment",
            ),
            CENTER_OVERLAP: ("donor overlap", "Fisher-z"),
        }
        for path, terms in queries.items():
            for query in terms:
                with self.subTest(query=query):
                    hits = self.index.search(query, limit=1)
                    self.assertTrue(hits)
                    self.assertEqual(hits[0]["path"], path)
                    # The plugin only shows the first 600 characters of a search hit.
                    self.assertLessEqual(len(hits[0]["text"]), 600)

    def test_diagnostics_references_are_linked_and_served_in_full(self) -> None:
        body, _ = self.index.load_skill("numerical-diagnostics")
        with tempfile.TemporaryDirectory() as tmp:
            ctx = RunContext(step=1, out_dir=Path(tmp))
            for path in (RESAMPLING, CENTER_OVERLAP):
                with self.subTest(path=path):
                    self.assertIn(path, body)
                    reference = self.index.read_reference(path)
                    self.assertLess(len(reference), 3800)
                    result = self.plugin.run(path, ctx)
                    self.assertEqual(result.meta["mode"], "reference")
                    self.assertTrue(result.observation.endswith(reference))

    def test_python_recipes_compile(self) -> None:
        for path in (HYGIENE, DIAGNOSTICS, RESAMPLING, CENTER_OVERLAP):
            with self.subTest(path=path):
                text = self.index.read_reference(path)
                recipes = re.findall(r"^```python\n(.*?)^```$", text, re.MULTILINE | re.DOTALL)
                self.assertTrue(recipes)
                self.assertEqual(len(recipes), text.count("```python"))
                for recipe in recipes:
                    compile(recipe, path, "exec")

    def test_core_methodological_rules_encoded(self) -> None:
        form_body, _ = self.index.load_skill("form-open-questions")
        self.assertIn("Residual heterogeneity", form_body)
        self.assertIn("Cross-modal", form_body)
        self.assertIn("H1 vs H2", form_body)
        self.assertIn("Cold ischemia", form_body)

        design_body, _ = self.index.load_skill("design-fair-comparison")
        self.assertIn("Y/X", design_body)
        self.assertIn("Y/Z", design_body)
        self.assertIn("cross-fitting", design_body)
        self.assertIn("UPenn", design_body)
        self.assertIn("Vanderbilt", design_body)
        self.assertIn("composition-preserving spatial permutation null", design_body)
        self.assertIn("is_left_censored", design_body)

        challenge_body, _ = self.index.load_skill("challenge-interpretation")
        self.assertIn("95% CI", challenge_body)
        self.assertIn("Falsified", challenge_body)
        self.assertIn("Underpowered / inconclusive", challenge_body)

        workflow_body, _ = self.index.load_skill("scientific-coding-workflow")
        self.assertIn("/work/analyze.py", workflow_body)
        self.assertIn("/work/plot.py", workflow_body)
        self.assertIn("/work/plot.png", workflow_body)
        self.assertIn("budget - 3", workflow_body)
        self.assertIn("Turn 9", workflow_body)
        self.assertIn("python3 -W ignore", workflow_body)
        self.assertIn(".logs/step-N.txt", workflow_body)
        self.assertIn("pd.to_numeric", workflow_body)
        self.assertIn("4-way inner join", workflow_body)
        self.assertIn("read", workflow_body)
        self.assertIn("edit", workflow_body)
        self.assertIn("memory_drafts", workflow_body)

    def test_skills_plugin_serves_research_skill_and_search(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ctx = RunContext(step=1, out_dir=Path(tmp))
            for name in EXPECTED_RESEARCH_SKILLS:
                with self.subTest(name=name):
                    body, _ = self.index.load_skill(name)
                    res_load = self.plugin.run(name, ctx)
                    self.assertTrue(res_load.ok)
                    self.assertEqual(res_load.meta["mode"], "skill")
                    self.assertTrue(body.startswith(f"## {name}\n"))
                    self.assertTrue(res_load.observation.endswith(body))

            res_search = self.plugin.run("underpowered vs falsified", ctx)
            self.assertTrue(res_search.ok)
            self.assertEqual(res_search.meta["mode"], "search")
            self.assertGreaterEqual(res_search.meta["n_hits"], 1)
            self.assertIn("research/challenge-interpretation/SKILL.md", res_search.observation)


if __name__ == "__main__":
    unittest.main()
