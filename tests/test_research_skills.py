"""Tests for unified skills/ discovery, loading, reference reading, and search."""

import unittest
from pathlib import Path

from plugins import RunContext
from plugins.search import search
from plugins.skills import SkillIndex, SkillsPlugin


class UnifiedSkillTests(unittest.TestCase):
    def setUp(self):
        self.index = SkillIndex()

    def test_discovers_all_research_and_pancreas_skills(self):
        self.assertEqual(
            set(self.index.names("research")),
            {
                "assess-source-fit",
                "challenge-interpretation",
                "design-fair-comparison",
                "form-open-questions",
            },
        )
        self.assertEqual(
            set(self.index.names("pancreas")),
            {
                "pancreas-analysis-router",
                "pancreas-clinical-and-genetics",
                "pancreas-epigenomics",
                "pancreas-immune-and-multiome",
                "pancreas-islet-physiology",
                "pancreas-single-cell-rna",
                "pancreas-spatial-and-histology",
            },
        )
        self.assertEqual(len(self.index.literature_paths), 3)

    def test_skills_plugin_reads_skill_reference_and_search(self):
        plugin = SkillsPlugin(self.index, modality="clinical")
        self.assertIn("[active modality]", plugin.prompt_hint)
        ctx = RunContext(step=1, out_dir=Path("."), data=b"")

        # 1. Read research skill
        r1 = plugin.run("design-fair-comparison", ctx)
        self.assertTrue(r1.ok)
        self.assertIn("design-fair-comparison", r1.observation)

        # 2. Read domain pancreas skill (shows references list)
        r2 = plugin.run("pancreas-islet-physiology", ctx)
        self.assertTrue(r2.ok)
        self.assertIn("protocols_and_anomalies.md", r2.observation)

        # 3. Read a specific reference file directly
        r3 = plugin.run("pancreas/pancreas-islet-physiology/references/protocols_and_anomalies.md", ctx)
        self.assertTrue(r3.ok)
        self.assertIn("UPenn", r3.observation)

        # 4. Path traversal rejected
        with self.assertRaises(ValueError):
            plugin.run("../README.md", ctx)

        # 5. Full-text search
        r4 = plugin.run("Vanderbilt perifusion", ctx)
        self.assertTrue(r4.ok)
        self.assertIn("skill result:", r4.observation)

    def test_offline_literature_search_covers_all_inventories(self):
        res = search([["insulin", "perifusion"]], self.index, online=False, limit=3)
        self.assertGreaterEqual(len(res["papers"]), 1)
