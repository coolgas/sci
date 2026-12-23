"""Exercise the Codex CLI and hook protocol without starting Codex or running jobs."""

import json
import os
import re
import tempfile
import unittest
from contextlib import chdir, redirect_stderr, redirect_stdout
from io import BytesIO, StringIO, TextIOWrapper
from pathlib import Path
from unittest.mock import patch

import nbformat

from sci import cli, notebooks


class Codex(unittest.TestCase):
    topic = "physics/limit"
    job = "python simulate.py"
    remote = "ssh cluster sbatch batch.sh"

    def setUp(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(chdir(base))
        self.root = base / "demo"
        self.init = ["init", "--agent", "codex", "--no-sync", "-n", "demo", "-d", "Check a limit"]

    def invoke(self, *args, event=None, expected=0):
        stdin = TextIOWrapper(BytesIO(json.dumps(event).encode()))
        with stdin, patch("sys.stdin", stdin), patch("sys.argv", ["sci", *args]), \
                redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            self.assertEqual(cli.main(), expected, err.getvalue())
        return out.getvalue()

    def test_launch(self):
        with patch("sci.cli.shutil.which", side_effect=lambda name: name if name == "git" else None):
            self.invoke(*self.init, expected=1)
            self.assertFalse(self.root.exists())
        with patch("sci.cli.shutil.which", return_value="/bin/codex"), \
                patch("sci.cli.subprocess.call", return_value=0) as launch:
            self.invoke(*self.init)
        launch.assert_called_once_with(["/bin/codex", cli.START], cwd=self.root)

    def hook(self, name, session="first", **fields):
        event = dict(hook_event_name=name, session_id=session, cwd=str(self.root), **fields)
        output = json.loads(self.invoke("codex-hook", event=event)).get("hookSpecificOutput", {})
        if output:
            self.assertEqual(output["hookEventName"], name)
        return output

    def shell(self, command, *, denied=False, session="first"):
        result = self.hook("PreToolUse", session, tool_name="Bash", tool_input={"command": command})
        # A pass must preserve Codex's own permissions.
        self.assertEqual(result.get("permissionDecision"), "deny" if denied else None, command)
        if denied:
            self.assertTrue(result["permissionDecisionReason"])

    def start(self):
        self.enterContext(patch("sci.codex.state_dir", return_value=self.root.parent / "state"))
        self.enterContext(patch("sci.codex.os.environ", {**os.environ, "CODEX_THREAD_ID": "first"}))
        self.invoke(*self.init, "--no-open")
        self.enterContext(chdir(self.root))
        self.hook("SessionStart", source="startup")

    def plan(self, target="local"):
        self.start()
        self.path = notebooks.create(self.root, self.topic, "plan")
        book = notebooks.load(self.path)
        book.cells = [book.cells[0], nbformat.v4.new_markdown_cell("Compare with the exact limit.")]
        book.metadata.sci.spec = {
            "objective": "Check the limit", "method": {"solver": "ED"}, "model": {"lattice": "square"},
            "parameters": {"L": [2, 4]}, "observables": {"q": "overlap"}, "constraints": ["Exact only"],
            "validation": {"residual": {"max": 1e-12}}, "deliverables": {"scan": "plot"},
            "execution": {"target": target, "scope": "One small benchmark"},
        }
        nbformat.write(book, self.path)
        self.mirror = notebooks.sync(self.root, self.path.relative_to(self.root))

    def review(self):
        revision = notebooks.plan_pair(self.root, self.topic)[2]
        self.shell(f"sci review {self.topic}")
        output = self.invoke("review", self.topic)
        self.assertIn("One small benchmark", output)
        reply = re.search(r"Approve [a-f0-9]{8}", output).group()
        notice = notebooks.load(self.path).cells[1]
        self.assertEqual(notice.id, "sci-approval")
        self.assertIn(f"Reply in Codex: `{reply}`", notice.source)
        self.assertEqual(notebooks.plan_pair(self.root, self.topic)[2], revision)
        return reply

    def test_locked_preparation_and_memory(self):
        self.start()
        for command in ["cat README.md", "Get-Content .research/project.md", "ls notebooks",
                        "Get-ChildItem .research", "Get-Content -Encoding UTF8 .research/status.md",
                        "sci plan physics/limit",
                        "sci sync notebooks/physics/limit_plan.ipynb", "sci check"]:
            self.shell(command)
        for command in [self.job, self.remote, "sci check && python job.py", "cat README.md | python",
                        "Get-Content $(python job.py)", "sci plan test\npython job.py",
                        "sci align physics/limit --scope pilot"]:
            self.shell(command, denied=True)
        for tool in ["spawn_agent", "mcp__cluster__launch"]:
            output = self.hook("PreToolUse", tool_name=tool, tool_input={})
            self.assertEqual(output.get("permissionDecision"), "deny")
        os.utime(self.root / ".research/status.md", (0, 0))
        (self.root / "src/model.py").touch()
        reminder = self.hook("UserPromptSubmit", prompt="Discuss the limit.")
        self.assertIn("status.md", reminder["additionalContext"])

    def test_exact_session_reply_and_pause(self):
        self.plan()
        self.invoke("review", self.topic, expected=1)
        old = self.review()
        reply = self.review()
        self.hook("UserPromptSubmit", "other", prompt=reply)
        self.shell(self.job, denied=True, session="other")
        for prompt in [old, "yes", "Do not " + reply, reply + " later"]:
            self.hook("UserPromptSubmit", prompt=prompt)
            self.shell(self.job, denied=True)
        self.hook("UserPromptSubmit", prompt=reply)
        self.hook("SessionStart", source="compact")
        self.shell(self.job)
        self.shell(self.job, denied=True, session="other")
        self.shell(self.remote, denied=True)
        self.shell("sci align other --scope pilot", denied=True)
        self.shell("sci upgrade --apply", denied=True)
        self.hook("UserPromptSubmit", prompt="Pause jobs")
        self.hook("UserPromptSubmit", prompt=reply)
        self.shell(self.job, denied=True)

    def test_review_requires_a_complete_unchanged_pair(self):
        self.plan()
        notebooks.create(self.root, "draft", "plan")
        self.shell("sci review draft", denied=True)
        self.shell(f"sci review {self.topic}")
        self.invoke("review", "draft", expected=1)
        changed = self.path.read_bytes() + b"\n"
        self.path.write_bytes(changed)
        self.invoke("review", self.topic, expected=1)
        self.assertEqual(self.path.read_bytes(), changed)
        self.mirror.write_bytes(b"independent edits")
        self.shell(f"sci review {self.topic}", denied=True)
        self.shell(self.job, denied=True)

    def test_patch_preserves_hooks_and_requires_fresh_review(self):
        self.plan()
        self.hook("UserPromptSubmit", prompt=self.review())
        for path, expected in [(".codex/hooks.json", "deny"), ("notebooks/physics/limit_plan.ipynb", None)]:
            command = f"*** Begin Patch\n*** Delete File: {path}\n*** End Patch"
            output = self.hook("PreToolUse", tool_name="apply_patch", tool_input={"command": command})
            self.assertEqual(output.get("permissionDecision"), expected)
        self.shell(self.job, denied=True)

    def test_pair_changes_invalidate_review_and_grant(self):
        self.plan()
        reply = self.review()
        saved = self.mirror.read_bytes()
        self.mirror.write_bytes(saved + b"\n")
        self.hook("UserPromptSubmit", prompt=reply)
        self.shell(self.job, denied=True)
        self.mirror.write_bytes(saved)
        self.hook("UserPromptSubmit", prompt=self.review())
        self.shell(self.job)
        self.path.write_bytes(self.path.read_bytes() + b"\n")
        self.shell(self.job, denied=True)

    def test_remote_approval_ends_on_resume_or_exit(self):
        self.plan("local+remote")
        for name, fields in [("SessionStart", {"source": "resume"}), ("SessionEnd", {"reason": "exit"})]:
            self.hook("UserPromptSubmit", prompt=self.review())
            self.shell(self.remote)
            self.hook(name, **fields)
            self.shell(self.remote, denied=True)
