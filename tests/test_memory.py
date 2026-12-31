import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from core.harness import run
from plugins import PluginResult, memory


class FakePlot:
    name = "plot"
    prompt_hint = "Generate a test plot."

    def run(self, body, ctx):
        step = ctx.out_dir / f"step-{ctx.step}"
        step.mkdir()
        (step / "console.txt").write_text("n=5\n")
        (step / "plot.png").touch()
        return PluginResult("n=5", step_dir=step)


class MemoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.note = dict(steps=[1], evidence="n=5", observation="Five points",
                         visual="Flat", limitation="Small sample",
                         update="No change", next="Replicate?")

    def episode(self, name, previous=None):
        client = Mock(model="fake")
        client.chat.side_effect = [
            SimpleNamespace(content=reply, raw_usage={})
            for reply in ("```plot\ndraw\n```", json.dumps(self.note), json.dumps(self.note))
        ]
        out = self.root / name
        run(client, b"fixture", "Explore", out, plugins=[FakePlot()], previous=previous, budget=2)
        return out

    def test_rolling_notes(self):
        previous = None
        for i in range(5):
            previous = self.episode(str(i), previous)
            request = json.loads((previous / "request.json").read_text())
            self.assertEqual([p["episode"] for p in request["prior"]],
                             [str(j) for j in range(max(0, i - 3), i)])
            self.assertEqual(json.loads((previous / "memory.json").read_text())["note"], self.note)

    def test_reject_changed_inputs_and_evidence(self):
        out = self.episode("first")
        with self.assertRaisesRegex(ValueError, "Cannot mix datasets"):
            memory.recall(out, "different")
        (out / "step-1/console.txt").write_text("n=6")
        with self.assertRaisesRegex(ValueError, "Prior evidence changed"):
            self.episode("second", out)

    def test_rejected_note_leaves_no_memory(self):
        self.note["evidence"] = "n=7"
        with self.assertRaisesRegex(RuntimeError, "Budget exhausted"):
            self.episode("invalid")
        self.assertFalse((self.root / "invalid/memory.json").exists())

    def test_string_steps_rejected_with_type_error(self):
        bad = dict(self.note, steps="1")
        with self.assertRaisesRegex(ValueError, "JSON array of integer"):
            memory.validate_note(json.dumps(bad), {1: self.root})
