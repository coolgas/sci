import json
import tempfile
import unittest
from contextlib import chdir, redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import nbformat
import yaml

from sci import cli, jobs, notebooks, workspace


def snapshot(root):
    return {p.relative_to(root): (p.stat().st_mtime_ns, p.read_bytes() if p.is_file() else None)
            for p in root.rglob("*")}


class Upgrade(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root = self.base / "workspace"
        cli.scaffold(self.root, "原始问题")
        self.enterContext(chdir(self.root))

    def upgrade(self, *args, expected=0):
        out = StringIO()
        with patch("sys.argv", ["sci", "upgrade", *args]), redirect_stdout(out), redirect_stderr(out), \
                patch("subprocess.run", side_effect=AssertionError("unexpected process")):
            code = cli.main()
        self.assertEqual(code, expected, out.getvalue())
        return out.getvalue()

    def test_current_and_preview_are_read_only(self):
        before = snapshot(self.root)
        self.assertIn("No automatic changes", self.upgrade("--apply"))
        self.assertEqual(snapshot(self.root), before)
        (self.root / "jobs").rmdir()
        (self.root / ".opencode/plugins/sci-memory.js").unlink()
        before = snapshot(self.root)
        out = self.upgrade()
        self.assertIn("MKDIR jobs/", out)
        self.assertIn("CREATE .opencode/plugins/sci-memory.js", out)
        with self.assertRaises(SystemExit):
            self.upgrade("--app")
        self.assertEqual(snapshot(self.root), before)
        self.upgrade("--apply")
        self.assertTrue((self.root / "jobs").is_dir())
        self.assertTrue((self.root / ".opencode/plugins/sci-memory.js").is_file())
        after = snapshot(self.root)
        self.upgrade("--apply")
        self.assertEqual(snapshot(self.root), after)

    def test_recognized_and_custom_files(self):
        name = "pyproject.toml"
        old = workspace.templates()[name].replace(b'    "PyYAML>=6",\n', b"")
        self.assertIn(jobs.sha(old), workspace.PREVIOUS[name])
        (self.root / name).write_bytes(old)
        protected = ["AGENTS.md", ".opencode/plugins/sci-approval.js", ".gitignore",
                     ".research/status.md", ".research/project.md", ".research/decisions.md",
                     "data/raw.bin", "src/simulation.py", "figures/plot.pdf", "papers/paper.pdf", "uv.lock"]
        for file in protected:
            (self.root / file).write_text(f"Human edits to {file}")
        before = snapshot(self.root)
        out = self.upgrade("--diff", expected=2)
        self.assertIn("KEEP customized AGENTS.md", out)
        self.assertIn("PyYAML", out)
        self.assertEqual(snapshot(self.root), before)
        self.upgrade("--apply", expected=2)
        self.assertEqual((self.root / name).read_bytes(), workspace.templates()[name])
        backup, = (self.root / ".sci-backups").iterdir()
        self.assertEqual((backup / "before" / name).read_bytes(), old)
        self.assertEqual(json.loads((backup / "changes.json").read_bytes())["files"][name]["before"], jobs.sha(old))
        after = snapshot(self.root)
        for file in protected:
            self.assertEqual(before[Path(file)], after[Path(file)])
        self.upgrade("--apply", expected=2)
        self.assertEqual(snapshot(self.root), after)

    def test_explicit_adoption(self):
        target = self.base / "已有项目"
        target.mkdir()
        (target / "existing.txt").write_text("notes")
        args = [str(target), "--adopt", "-d", "量子磁性"]
        self.upgrade(str(target), "--apply", expected=1)
        self.upgrade(str(target), "--adopt", "--apply", expected=1)
        self.upgrade(*args)
        self.assertEqual(list(target.iterdir()), [target / "existing.txt"])
        self.upgrade(*args, "--apply")
        self.assertIn("量子磁性", (target / ".research/project.md").read_text())
        self.assertFalse((target / ".git").exists())
        self.assertFalse((target / ".venv").exists())
        self.assertEqual((target / "existing.txt").read_text(), "notes")
        for path, content in workspace.templates().items():
            self.assertEqual((target / path).read_bytes(), content)
        self.upgrade(str(target), "--apply")
        self.upgrade(str(self.root / "src"), "--apply", expected=1)

    def test_collisions_and_symlinks_abort_before_any_writes(self):
        (self.root / "jobs").rmdir()
        outside = self.base / "outside"
        outside.mkdir()
        for path in (self.root / "jobs", self.root / ".sci-backups", self.root / "notebooks/alias.ipynb"):
            path.symlink_to(outside)
            before = snapshot(self.base)
            self.upgrade("--apply", expected=1)
            self.assertEqual(snapshot(self.base), before)
            path.unlink()
        (self.root / "jobs").write_text("unrelated")
        before = snapshot(self.root)
        self.upgrade("--apply", expected=1)
        self.assertEqual(snapshot(self.root), before)

    def test_rollback_and_concurrent_edits(self):
        old = b"earlier template"
        (self.root / "AGENTS.md").write_bytes(old)
        (self.root / "jobs").rmdir()
        (self.root / ".gitignore").unlink()
        (self.root / ".opencode/plugins/sci-memory.js").unlink()
        original = workspace.create_file

        def interrupt(path, data):
            if path.name == "sci-memory.js":
                path.write_text("concurrent human edit")
            original(path, data)

        with patch.dict(workspace.PREVIOUS, {"AGENTS.md": {jobs.sha(old)}}), \
                patch.object(workspace, "create_file", interrupt):
            self.upgrade("--apply", expected=1)
        self.assertEqual((self.root / "AGENTS.md").read_bytes(), old)
        self.assertFalse((self.root / ".gitignore").exists())
        self.assertFalse((self.root / "jobs").exists())
        self.assertEqual((self.root / ".opencode/plugins/sci-memory.js").read_text(), "concurrent human edit")

    def test_legacy_mirrors_keep_evidence_and_never_grant_approval(self):
        text = "# Test\n\nOriginal question."
        digest = jobs.sha((text + "\n").encode())
        archive = notebooks.snapshot(self.root, "model/test", digest)
        archive.parent.mkdir(parents=True)
        archive.write_bytes((text + "\n").encode())
        plan = self.root / "notebooks/model/test_plan.ipynb"
        result = self.root / "notebooks/model/plot_results.ipynb"
        plan.parent.mkdir()
        for path, info in [(plan, {"kind": "plan", "topic": "model/test"}),
                           (result, {"kind": "results", "topic": "model/plot", "plan": "model/test",
                                     "revision": digest})]:
            book = nbformat.v4.new_notebook(metadata={"sci": info}, cells=[nbformat.v4.new_markdown_cell(text)])
            if path == result:
                book.cells.append(nbformat.v4.new_code_cell(
                    "draw()", execution_count=1,
                    outputs=[nbformat.v4.new_output("display_data", data={"image/svg+xml": "<svg/>"})],
                ))
            nbformat.write(book, path)
        before = snapshot(self.root)
        self.upgrade("--apply", expected=2)
        after = snapshot(self.root)
        self.assertTrue((self.root / "src/model/test").is_dir())
        self.assertTrue((self.root / "src/model/plot").is_dir())
        for path in (plan, result, archive):
            self.assertEqual(before[path.relative_to(self.root)], after[path.relative_to(self.root)])
        mirror = notebooks.mirror_path(self.root, plan)
        result_data = yaml.safe_load(notebooks.mirror_path(self.root, result).read_bytes())
        self.assertEqual(result_data["status"], "legacy")
        self.assertEqual(result_data["revision"], digest)
        self.assertNotIn("spec", result_data)
        with self.assertRaisesRegex(ValueError, "Legacy"):
            notebooks.align(self.root, "model/test", "anything")
        with self.assertRaises(ValueError):
            notebooks.verify_snapshot(self.root, "model/test", digest)
        book = notebooks.load(plan)
        book.metadata.sci.spec = {
            "objective": "limits", "method": {"solver": "ED"}, "model": {"dimension": 2},
            "parameters": {"L": 4}, "observables": {"q": "overlap"}, "constraints": ["exact"],
            "validation": {"norm": "unity"}, "deliverables": {"plot": "energy"},
            "execution": {"target": "local", "scope": "benchmark"},
        }
        nbformat.write(book, plan)
        notebooks.sync(self.root, plan.relative_to(self.root))
        self.assertNotIn("status", yaml.safe_load(mirror.read_bytes()))
        with self.assertRaisesRegex(ValueError, "agreement"):
            notebooks.create(self.root, "new", "results", "model/test")
        (self.root / ".research/status.md").write_text("Reviewed")
        with redirect_stdout(StringIO()) as output:
            self.assertEqual(notebooks.check(self.root), 0)
            self.assertIn("Legacy results", output.getvalue())
        archive.write_text("modified")
        self.assertIn("modified legacy", self.upgrade(expected=2))

    def test_missing_and_conflicting_mirrors(self):
        plan = notebooks.create(self.root, "test", "plan")
        mirror = notebooks.mirror_path(self.root, plan)
        original = mirror.read_bytes()
        mirror.unlink()
        self.upgrade("--apply")
        self.assertEqual(mirror.read_bytes(), original)
        mirror.write_text("human edits")
        (self.root / "notebooks/unknown.ipynb").write_text("invalid")
        (self.root / "jobs/extra.yaml").write_text("other tool")
        before = snapshot(self.root)
        report = self.upgrade("--apply", expected=2)
        self.assertIn("independent changes", report)
        self.assertIn("unknown.ipynb", report)
        self.assertIn("extra.yaml", report)
        self.assertEqual(snapshot(self.root), before)
