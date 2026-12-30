"""Tests for the minimal plugin-driven harness, bash sandbox, skills, search, and loaders."""

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from core.harness import finish, recall, run
from loaders.clinical import load_dataset
from plugins.bash_sandbox import BashSandboxPlugin, execute
from plugins.search import SearchPlugin, public_query
from plugins.skills import SkillIndex, SkillsPlugin

NOTE = dict(
    steps=["2"],
    evidence="n=2",
    observation="two observations",
    visual="upward",
    limitation="tiny",
    update="uncertain",
    next="more data?",
)


class HarnessTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_synthetic_has_no_identifier(self):
        data, _ = load_dataset(real=False)
        self.assertNotIn(b"SYN-", data)
        self.assertNotIn(b"donor_id", data)
        self.assertEqual(len(data.splitlines()[0].split(b",")), 8)

    def test_citations_require_console_and_plot(self):
        (self.root / "console.txt").write_text("n=2\n")

        def check(**kwargs):
            return finish(json.dumps({**NOTE, **kwargs}), {2: self.root})

        with self.assertRaisesRegex(ValueError, "chart"):
            check()
        (self.root / "plot.png").touch()
        with self.assertRaisesRegex(ValueError, "successful"):
            check(steps=[1])
        with self.assertRaisesRegex(ValueError, "console line"):
            check(evidence="n=3")
        self.assertEqual(check()["steps"], [2])

    def test_budget_exhaustion_does_not_write_memory(self):
        client = Mock(model="offline")
        client.chat.return_value = SimpleNamespace(content="not a tool", raw_usage={})
        with self.assertRaisesRegex(RuntimeError, "Budget"):
            run(client, b"", "demo", self.root / "out", plugins=[BashSandboxPlugin()], budget=1)
        self.assertFalse((self.root / "out" / "memory.json").exists())

    @patch("plugins.bash_sandbox.subprocess.run", side_effect=FileNotFoundError)
    def test_missing_isolation_fails_closed(self, mocked):
        with self.assertRaises(FileNotFoundError):
            execute("echo hi", b"x", self.root / "trial")
        mocked.assert_called_once()

    def test_public_query_rejects_free_text(self):
        self.assertEqual(public_query(["insulin", "perifusion"]), "human islets insulin secretion perifusion")
        with self.assertRaises(ValueError):
            public_query(["HPAP-001"])

    @unittest.skipUnless(Path("/usr/bin/bwrap").exists(), "Linux bubblewrap required")
    def test_bash_isolation_debug_image_and_restart(self):
        trial = self.root / "first"
        script = """test ! -e /home && test ! -e /mnt
head -n 1 /data.csv > /dev/null
python - <<'PY'
import socket
assert not socket.if_nameindex()[1:]
try:
    open('/data.csv', 'w')
except OSError:
    pass
else:
    raise AssertionError('writable data')
import pandas as pd
import matplotlib.pyplot as plt
data = pd.read_csv('/data.csv')
print('n=' + str(len(data)))
plt.plot(data.x)
plt.savefig('plot.png')
PY
"""
        client = Mock(model="test")

        def chat(messages, **opts):
            last = messages[-1]["content"]
            if isinstance(last, list):
                self.assertTrue(last[1]["image_url"]["url"].startswith("data:image/png;base64,"))
                text = json.dumps(NOTE)
            else:
                self.assertIn("exit", last)
                text = "```bash\n" + script + "```"
            return SimpleNamespace(content=text, raw_usage={})

        client.chat.side_effect = chat
        run(
            client,
            b"x\n1\n2",
            "test",
            trial,
            plugins=[BashSandboxPlugin()],
            starter="```bash\nfalse\n```",
            budget=3,
        )
        memory = json.loads((trial / "memory.json").read_text())
        digest = memory["input_sha256"]
        self.assertEqual(recall(trial, digest)[0]["note"]["next"], NOTE["next"])
        with self.assertRaisesRegex(ValueError, "datasets"):
            recall(trial, "other")
        (trial / "step-2" / "plot.png").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "changed"):
            recall(trial, digest)

    @unittest.skipUnless(Path("/usr/bin/bwrap").exists(), "Linux bubblewrap required")
    def test_plugins_bash_skill_and_search(self):
        trial = self.root / "with_plugins"
        turns = iter(
            [
                "Read research skill.\n```skill\nchallenge-interpretation\n```",
                "Search offline literature.\n```search\ninsulin perifusion\n```",
                "Try invalid free-text search.\n```search\nHPAP-001 secret\n```",
                (
                    "Inspect csv and plot with bash+python.\n```bash\n"
                    "wc -l /data.csv\n"
                    "python - <<'PY'\n"
                    "import pandas as pd, matplotlib.pyplot as plt\n"
                    "df = pd.read_csv('/data.csv')\n"
                    "print('n=' + str(len(df)))\n"
                    "plt.plot(df.x); plt.savefig('plot.png')\n"
                    "PY\n```"
                ),
                json.dumps({**NOTE, "steps": [4]}),
            ]
        )
        seen = []
        client = Mock(model="test")

        def chat(messages, **opts):
            if len(messages) > 2:
                seen.append(messages[-1]["content"])
            return SimpleNamespace(content=next(turns), raw_usage={})

        client.chat.side_effect = chat
        idx = SkillIndex()
        note = run(
            client,
            b"x\n1\n2",
            "test plugins",
            trial,
            plugins=[BashSandboxPlugin(), SkillsPlugin(idx), SearchPlugin(idx, online=False)],
            budget=6,
        )
        self.assertEqual(note["steps"], [4])
        self.assertIn("challenge-interpretation", seen[0])
        self.assertIn("search result:", seen[1])
        self.assertIn("vocabulary keys", seen[2])


if __name__ == "__main__":
    unittest.main()
