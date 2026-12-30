"""Unit tests for harness, chat clients, generic inputs, and plugins."""

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from core.harness import finish, recall, run
from core.llm import LocalQwenClient, OpenAIClient, PrivacyEgressError, is_local_url, make_client
from plugins.bash_sandbox import BashSandboxPlugin, execute
from plugins.search import SearchPlugin, sanitize_query
from plugins.skills import SkillIndex, SkillsPlugin
from run import prepare_inputs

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

    def test_synthetic_fixture_has_no_identifier(self):
        data, mounts, _ = prepare_inputs([], debug_fixture=True)
        self.assertIsNotNone(data)
        self.assertEqual(mounts, {})
        self.assertNotIn(b"SYN-", data)
        self.assertNotIn(b"donor_id", data)
        self.assertEqual(len(data.splitlines()[0].split(b",")), 8)

    def test_generic_csv_split_and_drop_cols_and_multi_mount(self):
        csv_p = self.root / "cohort.csv"
        csv_p.write_text("donor_id,x,label\nD1,1.0,A\nD2,2.0,B\nD3,3.0,A\n")
        split_p = self.root / "split.json"
        split_p.write_text(json.dumps({"discovery": ["D1", "D2"], "test": ["D3"]}))
        data, mounts, _ = prepare_inputs(
            [csv_p], split_file=split_p, split_key="discovery", drop_cols=["label"]
        )
        self.assertEqual(mounts, {})
        text = data.decode()
        self.assertNotIn("D3", text)
        self.assertNotIn("donor_id", text)
        self.assertNotIn("label", text)
        self.assertEqual(len(text.splitlines()), 3)  # header + 2 discovery rows

        # Multi-file / arbitrary-format read-only mounts
        other = self.root / "assay.bin"
        other.write_bytes(b"binary-content")
        data2, mounts2, desc2 = prepare_inputs([csv_p, other])
        self.assertIsNone(data2)
        self.assertEqual(set(mounts2), {"cohort.csv", "assay.bin"})
        self.assertIn("/data/assay.bin", desc2)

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

    def test_search_query_sanitizer_allows_markers_and_blocks_ids_or_floats(self):
        self.assertEqual(sanitize_query("T1D HbA1c C-peptide CD3"), "T1D HbA1c C-peptide CD3")
        self.assertEqual(sanitize_query("human islets insulin perifusion"), "human islets insulin perifusion")
        for bad in ("HPAP-001 insulin", "nPOD 6123", "hba1c 8.50", "/etc/passwd", "donor_id test"):
            with self.assertRaises(ValueError):
                sanitize_query(bad)

    def test_local_qwen_and_openai_clients_inherit_base(self):
        self.assertTrue(is_local_url("http://127.0.0.1:8003/v1"))
        self.assertTrue(is_local_url("http://localhost:11434/v1"))
        self.assertFalse(is_local_url("https://api.openai.com/v1"))

        # LocalQwenClient refuses remote URLs and includes Qwen chat_template_kwargs.
        with self.assertRaises(ValueError):
            LocalQwenClient("https://api.openai.com/v1", "qwen4-35b-a3b-official")
        local_c = make_client("http://127.0.0.1:8003/v1", "qwen4-35b-a3b-official")
        self.assertIsInstance(local_c, LocalQwenClient)
        p_loc = local_c._build_payload([{"role": "user", "content": "hi"}], 0.0, 256)
        self.assertIn("chat_template_kwargs", p_loc)
        self.assertEqual(p_loc["max_tokens"], 256)
        self.assertNotIn("Authorization", local_c._headers())

        # OpenAIClient omits chat_template_kwargs, uses Bearer auth, and enforces remote privacy.
        rem_blocked = make_client("https://api.openai.com/v1", "gpt-4o", api_key="sk-test", allow_remote=False)
        self.assertIsInstance(rem_blocked, OpenAIClient)
        with self.assertRaises(PrivacyEgressError):
            rem_blocked.chat([{"role": "user", "content": "hi"}])

        rem_ok = OpenAIClient("gpt-5", api_key="sk-test", allow_remote=True)
        self.assertEqual(rem_ok._headers()["Authorization"], "Bearer sk-test")
        p_rem = rem_ok._build_payload([{"role": "user", "content": "hi"}], 0.0, 512)
        self.assertNotIn("chat_template_kwargs", p_rem)
        self.assertEqual(p_rem["max_completion_tokens"], 512)
        with self.assertRaises(PrivacyEgressError):
            rem_ok.chat([{"role": "user", "content": 'path "hpap_pdfs" leaked'}])

    @unittest.skipUnless(Path("/usr/bin/bwrap").exists(), "Linux bubblewrap required")
    def test_bash_isolation_generic_mount_image_and_restart(self):
        trial = self.root / "first"
        extra_file = self.root / "meta.txt"
        extra_file.write_text("hello_mount\n")
        script = """test ! -e /home && test ! -e /mnt
grep -q hello_mount /data/meta.txt
python - <<'PY'
import socket
assert not socket.if_nameindex()[1:]
for target in ('/data.csv', '/data/meta.txt'):
    try:
        open(target, 'w')
    except OSError:
        pass
    else:
        raise AssertionError('writable ' + target)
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
            mounts={"meta.txt": extra_file},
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
        self.assertIn("donor/sample IDs", seen[2])


if __name__ == "__main__":
    unittest.main()
