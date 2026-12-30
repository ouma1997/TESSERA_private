import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from core.harness import run
from plugins.bash_sandbox import BashSandboxPlugin


@unittest.skipUnless(Path("/usr/bin/bwrap").exists(), "Bubblewrap required")
class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def episode(self, name, scripts, previous=None, data=b"x\n5\n"):
        replies = [f"```bash\n{script}\n```" for script in scripts]
        replies.append(json.dumps(dict(
            steps=[len(scripts)], evidence="n=1", observation="One row", visual="Red",
            limitation="Fixture", update="Counted rows", next="Repeat?"
        )))
        client = Mock(model="fixture")
        client.chat.side_effect = [
            SimpleNamespace(content=reply, raw_usage={}) for reply in replies
        ]
        out = self.root / name
        run(client, data, "Test", out, plugins=[BashSandboxPlugin()], previous=previous)
        return out

    plot = """python - <<'PY'
from PIL import Image
Image.new("RGB", (10, 10), "red").save("plot.png")
print("n=" + str(len(open("/data.csv").readlines()) - 1))
PY"""

    def test_edit_after_failure_and_resume_without_mutating_parent(self):
        first = self.episode("first", [
            "mkdir src; echo 'print(missing)' > src/count.py; python src/count.py",
            """sed -i 's/missing/5/' src/count.py
python src/count.py > value
test "$(cat value)" = 5
test ! -w /data.csv
""" + self.plot,
        ])
        self.assertIn("NameError", (first / "step-1/console.txt").read_text())
        second = self.episode("second", [
            "test ! -e plot.png; test \"$(python src/count.py)\" = 5; echo 6 > value",
            'test "$(cat value)" = 6\n' + self.plot,
        ], previous=first)
        self.assertEqual((first / "work/value").read_text(), "5\n")
        self.assertEqual((second / "work/value").read_text(), "6\n")
        self.assertFalse((second / "step-1/plot.png").exists())
        self.episode("fresh", ["test ! -e value; test ! -e src\n" + self.plot])
        with self.assertRaisesRegex(ValueError, "Cannot mix datasets"):
            self.episode("changed", [], previous=first, data=b"x\n6\n")
        self.assertFalse((self.root / "changed").exists())

    def test_only_new_regular_plots_are_collected(self):
        out = self.episode("plots", [
            self.plot + "\ncp plot.png saved.png", "echo no-plot", "ln -s saved.png plot.png", self.plot
        ])
        self.assertTrue((out / "step-1/plot.png").exists())
        for step in (2, 3):
            self.assertFalse((out / f"step-{step}/plot.png").exists())
