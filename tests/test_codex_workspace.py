import json
import tempfile
import unittest
from contextlib import chdir, redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from sci import cli, workspace


class CodexWorkspace(unittest.TestCase):
    def setUp(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(chdir(base))
        self.root = base / "study"

    def command(self, *args, expected=0):
        output = StringIO()
        with patch("sys.argv", ["sci", *args]), redirect_stdout(output), redirect_stderr(output):
            self.assertEqual(cli.main(), expected, output.getvalue())
        return output.getvalue()

    def test_codex_init_and_detect(self):
        self.command("init", "--agent", "codex", "-n", "study", "-d", "Test", "--no-open", "--no-sync")
        skills = list(self.root.glob(".agents/skills/*/SKILL.md"))
        self.assertEqual(len(skills), 6)
        original = workspace.templates()
        for path in skills:
            self.assertEqual(path.read_bytes(), original[f".opencode/skills/{path.parent.name}/SKILL.md"])
        self.assertIn("sci review TOPIC", (self.root / "AGENTS.md").read_text(encoding="utf-8"))
        config = self.root / ".codex/hooks.json"
        hooks = json.loads(config.read_bytes())["hooks"]
        self.assertEqual(set(hooks), {"SessionStart", "UserPromptSubmit", "PreToolUse", "SessionEnd"})
        for groups in hooks.values():
            self.assertEqual(groups, [{"hooks": [{"type": "command", "command": "sci codex-hook"}]}])
        config.unlink()
        self.command("upgrade", "study", "--apply")
        self.assertTrue(config.is_file())
        self.assertFalse((self.root / ".opencode").exists())

    def test_add_codex_and_keep_both(self):
        cli.scaffold(self.root, "Test")
        config = self.root / ".codex/hooks.json"
        args = ("upgrade", "study", "--agent", "codex")
        self.assertIn("CREATE .codex/hooks.json", self.command(*args))
        self.assertFalse(config.exists())
        self.assertFalse((self.root / ".agents").exists())
        self.command(*args, "--apply")
        self.assertTrue(config.exists())
        plugin = self.root / ".opencode/plugins/sci-approval.js"
        plugin.unlink()
        config.unlink()
        self.command("upgrade", "study", "--apply")
        self.assertTrue(plugin.is_file())
        self.assertTrue(config.is_file())
        self.assertIn("No automatic changes", self.command("upgrade", "study"))

    def test_adopt_keeps_custom_hooks(self):
        config = self.root / ".codex/hooks.json"
        config.parent.mkdir(parents=True)
        config.write_bytes(b'{"hooks": {}}')
        args = ("upgrade", "study", "--agent", "codex", "--apply")
        self.command(*args, expected=1)
        report = self.command(*args, "--adopt", "-d", "Study", expected=2)
        self.assertIn("KEEP customized .codex/hooks.json", report)
        self.assertEqual(config.read_bytes(), b'{"hooks": {}}')
        self.assertTrue((self.root / ".agents/skills/sci-plan/SKILL.md").is_file())
        self.assertFalse((self.root / ".opencode").exists())
