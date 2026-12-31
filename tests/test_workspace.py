import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from core.harness import run
from plugins import RunContext
from plugins.bash_sandbox import BashSandboxPlugin
from plugins.workspace import EditPlugin, ReadPlugin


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

    def test_read_edit_and_spill_to_file_logs(self):
        replies = [
            # Step 1: produce >4000 chars of output so it spills to /work/.logs/step-1.txt
            "```bash\npython -c 'for i in range(1, 201): print(f\"ROW_{i:03d}: \" + \"x\" * 25)'\n```",
            # Step 2: read middle lines from the spilled log via ReadPlugin
            '```read\n{"path": "/work/.logs/step-1.txt", "offset": 100, "limit": 5}\n```',
            # Step 3: create a script with EditPlugin (old="")
            '```edit\n'
            + json.dumps({
                "path": "src/calc.py",
                "old": "",
                "new": (
                    'from PIL import Image\n'
                    'Image.new("RGB", (10, 10), "blue").save("plot.png")\n'
                    'print("n=" + str(0))\n'
                ),
            })
            + "\n```",
            # Step 4: surgically fix the script with EditPlugin
            '```edit\n'
            + json.dumps({
                "path": "src/calc.py",
                "old": 'print("n=" + str(0))',
                "new": 'print("n=" + str(len(open("/data.csv").readlines()) - 1))',
            })
            + "\n```",
            # Step 5: run the edited script
            "```bash\npython src/calc.py\n```",
            json.dumps(dict(
                steps=[5], evidence="n=1", observation="One row", visual="Blue",
                limitation="Fixture", update="Used edit and read plugins", next="Repeat?"
            )),
        ]
        client = Mock(model="fixture")
        client.chat.side_effect = [
            SimpleNamespace(content=reply, raw_usage={}) for reply in replies
        ]
        out = self.root / "spill_edit"
        note = run(
            client,
            b"x\n5\n",
            "Test spill and edit",
            out,
            plugins=[BashSandboxPlugin(), ReadPlugin(), EditPlugin()],
            budget=7,
        )
        self.assertEqual(note["steps"], [5])
        self.assertTrue((out / "work/.logs/step-1.txt").is_file())
        events = [json.loads(line) for line in (out / "events.jsonl").read_text().splitlines()]
        self.assertTrue(events[0]["trimmed"])
        self.assertEqual(events[0]["log_path"], ".logs/step-1.txt")
        self.assertEqual(events[1]["action"], "read")
        self.assertEqual(events[1]["lines"], [100, 104])
        # Verify the spilled middle line was actually returned to the model in message history
        sent_messages = client.chat.call_args_list[-1].args[0]
        self.assertTrue(
            any("ROW_100:" in str(m["content"]) for m in sent_messages if m["role"] == "user")
        )

    def test_read_edit_security_and_validation(self):
        out = self.root / "sec"
        work = out / "work"
        work.mkdir(parents=True)
        (out / "secret.txt").write_text("top-secret\n")
        (work / "dup.py").write_text("x = 1\nx = 1\n")
        (work / "bin.dat").write_bytes(b"\x00\x01\x02")
        (work / "escape.link").symlink_to(out / "secret.txt")
        ctx = RunContext(step=1, out_dir=out)
        reader, editor = ReadPlugin(), EditPlugin()

        for bad in ("../secret.txt", "/etc/passwd", "escape.link"):
            with self.assertRaisesRegex(ValueError, "inside /work"):
                reader.run(json.dumps({"path": bad}), ctx)
            with self.assertRaisesRegex(ValueError, "inside /work|symlink"):
                editor.run(json.dumps({"path": bad, "old": "", "new": "hack"}), ctx)

        with self.assertRaisesRegex(ValueError, "Binary file"):
            reader.run("bin.dat", ctx)
        with self.assertRaisesRegex(ValueError, "matched 2 times"):
            editor.run(json.dumps({"path": "dup.py", "old": "x = 1", "new": "x = 2"}), ctx)
        with self.assertRaisesRegex(ValueError, "not found"):
            editor.run(json.dumps({"path": "dup.py", "old": "missing", "new": "x = 2"}), ctx)
        listing = reader.run(".", ctx)
        self.assertIn("dup.py", listing.observation)

    def test_parse_qwen_xml_tool_call_fallback(self):
        from core.harness import parse

        tools = ("bash", "read", "edit")
        action, body = parse(
            "Inspect files.\n<tool_call>\n<function=bash>\n<parameter=command>\nls /data\n</parameter>\n</function>\n</tool_call>",
            tools,
        )
        self.assertEqual((action, body), ("bash", "ls /data"))
        action, body = parse(
            "<tool_call><function=read><parameter=path>a.py</parameter><parameter=offset>5</parameter><parameter=limit>20</parameter></function></tool_call>",
            tools,
        )
        self.assertEqual(action, "read")
        self.assertEqual(json.loads(body), {"path": "a.py", "offset": 5, "limit": 20})
