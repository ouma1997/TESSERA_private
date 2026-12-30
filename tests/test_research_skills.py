import unittest
from hashlib import sha256
from pathlib import Path

import research_skills
from plugins import RunContext
from plugins.skills import SkillsPlugin


class ResearchSkillTests(unittest.TestCase):
    def test_selected_methods_keep_order_and_hash_the_file(self):
        selected = ("challenge-interpretation", "assess-source-fit")
        text, receipt = research_skills.load(selected)
        self.assertEqual(tuple(receipt), selected)
        self.assertLess(text.index(selected[0]), text.index(selected[1]))
        for name in selected:
            path = Path(research_skills.__file__).parent / name / "SKILL.md"
            self.assertEqual(receipt[name], sha256(path.read_bytes()).hexdigest())
            self.assertIn(path.read_text().split("---", 2)[2].strip(), text)
        self.assertNotIn("design-fair-comparison", text)
        with self.assertRaises(ValueError):
            research_skills.load(("../unregistered",))

    def test_skills_plugin_reads_research_and_domain_skills(self):
        plugin = SkillsPlugin()
        ctx = RunContext(step=1, out_dir=Path("."), data=b"")
        res1 = plugin.run("design-fair-comparison", ctx)
        self.assertTrue(res1.ok)
        self.assertIn("design-fair-comparison", res1.observation)
        res2 = plugin.run("perifusion KCl", ctx)
        self.assertTrue(res2.ok)
        self.assertIn("skill result:", res2.observation)
