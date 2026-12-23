import os
import tempfile
import unittest
from contextlib import chdir, redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import nbformat
import yaml

from sci import cli, notebooks


class Workflow(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name).resolve()
        self.enterContext(chdir(self.base))
        self.root = self.base / "demo"
        self.args = ["sci", "init", "--name", "demo", "--description", "Explore a phase transition",
                     "--no-sync", "--no-open"]
        self.assertEqual(self.run_cli(self.args), 0)

    def run_cli(self, args):
        with patch("sys.argv", args), \
                redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            return cli.main()

    def test_layout(self):
        self.assertIn("Explore a phase transition", (self.root / ".research/project.md").read_text())
        self.assertTrue((self.root / ".git").is_dir())
        self.assertFalse(list((self.root / "notebooks").iterdir()))
        self.assertEqual(len(list(self.root.glob(".opencode/skills/*/SKILL.md"))), 6)
        self.assertTrue((self.root / ".opencode/plugins/sci-memory.js").exists())
        self.assertTrue((self.root / ".opencode/plugins/sci-approval.js").exists())
        self.assertEqual({p.name for p in self.root.iterdir() if p.is_dir()},
                         {".research", ".opencode", ".git", "notebooks", "jobs", "src", "data", "papers", "figures"})
        self.assertEqual(notebooks.project_root(self.root / "src"), self.root)

    def test_short_flags_use_current_directory(self):
        args = ["sci", "init", "-d", "How does disorder affect ordering?", "-n",
                "Spin Glass", "--no-open", "--no-sync"]
        with chdir(self.root), patch.dict(os.environ, SCI_HOME=str(self.base)):
            self.assertEqual(self.run_cli(args), 0)
        self.assertIn(args[3], (self.root / "Spin Glass/.research/project.md").read_text())
        self.assertFalse((self.base / "Spin Glass").exists())

    def test_reject_paths_and_conflicting_descriptions(self):
        args = ["sci", "init", "-d", "Question", "--no-sync", "--no-open"]
        for name in ["../invalid", "nested/path", str(self.base / "absolute"), ".", ".."]:
            self.assertEqual(self.run_cli([*args, "-n", name]), 1)
        with self.assertRaises(SystemExit) as error:
            self.run_cli([*args, "Another question"])
        self.assertEqual(error.exception.code, 2)

    def test_collision_preserves_existing(self):
        target = self.root / ".research/project.md"
        target.write_text("Human edits")
        self.assertEqual(self.run_cli(self.args), 1)
        self.assertEqual(target.read_text(), "Human edits")

    def test_interactive_launch(self):
        text = "Investigate spin-glass phases in disordered Rydberg atom arrays"
        with patch("builtins.input", return_value=text), patch("sci.cli.os.execvp") as launch, \
                patch("sci.cli.os.chdir"), patch("sci.cli.shutil.which", return_value="/bin/tool"):
            self.assertEqual(self.run_cli(["sci", "init", "--no-sync"]), 0)
        name = self.base / "spin-glass-phases-disordered-rydberg-atom-arrays"
        self.assertIn(text, (name / ".research/project.md").read_text())
        launch.assert_called_once_with("opencode", ["opencode", str(name), "--prompt", cli.START])

    def test_unicode_and_empty_input(self):
        self.assertEqual(cli.slug("研究二维量子磁性"), "研究二维量子磁性")
        self.assertEqual(self.run_cli(["sci", "init", "   ", "--no-open"]), 1)

    def test_paths(self):
        for name in ["../../outside", "/absolute", "bad//topic", "bad-topic", "class"]:
            with self.assertRaises(ValueError):
                notebooks.create(self.root, name, "plan")
        (self.root / "src/linked").symlink_to(self.base, target_is_directory=True)
        with self.assertRaises(ValueError):
            notebooks.create(self.root, "linked/topic", "plan")
        self.assertFalse((self.base / "topic").exists())

    def fill(self, path, text, scope="benchmark"):
        book = notebooks.load(path)
        book.cells = [book.cells[0], nbformat.v4.new_markdown_cell(text)]
        book.metadata.sci.spec = {
            "objective": text, "method": {"solver": "ED"}, "model": {"lattice": "square"},
            "parameters": {"L": [2, 4], "strength": 1e-12},
            "observables": {"q": "mean overlap"}, "constraints": ["No truncation"],
            "validation": {"residual": {"max": 1e-12}}, "deliverables": {"scan": "plot"},
            "execution": {"target": "local", "scope": scope},
        }
        nbformat.write(book, path)
        return notebooks.sync(self.root, path.relative_to(self.root))

    def test_scientific_lifecycle(self):
        topic = "lattice/transition"
        plan = notebooks.create(self.root, topic, "plan")
        with self.assertRaises(ValueError):
            notebooks.align(self.root, topic, "benchmark")
        self.fill(plan, "Compare exact and numerical observables.")
        with self.assertRaises(ValueError):
            notebooks.create(self.root, topic, "results")
        snap = notebooks.align(self.root, topic, "benchmark")
        original = snap.read_bytes()
        result = notebooks.create(self.root, topic, "results")
        other = notebooks.create(self.root, "comparisons/new/benchmark", "results", topic)
        for path in [result, other]:
            book = notebooks.load(path)
            self.assertEqual(book.metadata.sci.revision, snap.stem)
            self.assertIn(os.path.relpath(plan, path.parent), book.cells[0].source)
            self.assertIn(os.path.relpath(snap, path.parent), book.cells[0].source)
        with self.assertRaises(ValueError):
            notebooks.create(self.root, topic, "results")
        self.fill(plan, "A changed observable.", "new scope")
        with self.assertRaises(ValueError):
            notebooks.create(self.root, "new_result", "results", topic)
        second = notebooks.align(self.root, topic, "new scope")
        self.assertNotEqual(snap, second)
        self.assertEqual(snap.read_bytes(), original)
        self.assertEqual(notebooks.load(result).metadata.sci.revision, snap.stem)
        second.write_text("corruption")
        with self.assertRaises(ValueError):
            notebooks.create(self.root, "new_result", "results", topic)

    def test_pair_integrity(self):
        plan = notebooks.create(self.root, "nested/test", "plan")
        mirror = self.fill(plan, "Check limits")
        self.assertEqual(mirror, self.root / "jobs/nested/test_plan.yaml")
        spec = yaml.safe_load(mirror.read_bytes())["spec"]
        self.assertEqual(spec["parameters"]["strength"], 1e-12)
        with self.assertRaisesRegex(ValueError, "Scope"):
            notebooks.align(self.root, "nested/test", "production")
        saved = notebooks.align(self.root, "nested/test", "benchmark")
        self.assertEqual(saved.with_suffix(".yaml").read_bytes(), mirror.read_bytes())
        book = notebooks.load(plan)
        book.metadata.sci.spec.parameters.L = [8]
        nbformat.write(book, plan)
        with self.assertRaisesRegex(ValueError, "table"):
            notebooks.align(self.root, "nested/test", "benchmark")
        notebooks.sync(self.root, plan.relative_to(self.root))
        with self.assertRaisesRegex(ValueError, "agreement"):
            notebooks.create(self.root, "nested/test", "results")
        updated = notebooks.align(self.root, "nested/test", "benchmark")
        self.assertNotEqual(saved, updated)
        updated.with_suffix(".yaml").write_text("corrupt")
        with self.assertRaisesRegex(ValueError, "agreement"):
            notebooks.create(self.root, "nested/test", "results")
        mirror.write_text("independent edit")
        with self.assertRaisesRegex(ValueError, "Independent"):
            notebooks.sync(self.root, plan.relative_to(self.root))
        self.assertEqual(mirror.read_text(), "independent edit")
        with self.assertRaisesRegex(ValueError, "disagree"):
            notebooks.align(self.root, "nested/test", "benchmark")

    def test_missing_mirrors_and_overview(self):
        overview = self.root / "notebooks/overview.ipynb"
        nbformat.write(nbformat.v4.new_notebook(cells=[nbformat.v4.new_markdown_cell("# Summary")]), overview)
        with redirect_stdout(StringIO()) as report:
            self.assertEqual(notebooks.check(self.root), 1)
            self.assertIn("Missing jobs/overview.yaml", report.getvalue())
        mirror = notebooks.sync(self.root, overview.relative_to(self.root))
        self.assertEqual(yaml.safe_load(mirror.read_bytes())["markdown"], "# Summary")
        overview.unlink()
        with redirect_stdout(StringIO()) as report:
            self.assertEqual(notebooks.check(self.root), 1)
            self.assertIn("missing notebook counterpart", report.getvalue())

    def test_recorded_results_and_drift(self):
        plan = notebooks.create(self.root, "testcase", "plan")
        approved = yaml.safe_load(self.fill(plan, "Check limits").read_bytes())["spec"]
        notebooks.align(self.root, "testcase", "benchmark")
        result = notebooks.create(self.root, "different/plot", "results", "testcase")
        book = notebooks.load(result)
        book.cells = [book.cells[0], nbformat.v4.new_code_cell(
            "draw()", execution_count=1,
            outputs=[nbformat.v4.new_output("display_data", data={"image/svg+xml": "<svg/>"})],
        )]
        book.metadata.sci.spec = {
            "actual": {k: approved[k] for k in ("model", "method", "parameters", "observables")},
            "validation": {"residual": {"passed": True, "evidence": 0}},
            "deliverables": {"scan": "figure 1"}, "figures": {"1": {"code": "draw", "data": "test"}},
            "uncertainty": "exact", "findings": ["test fixture"], "discrepancies": [],
        }
        def record():
            nbformat.write(book, result)
            notebooks.sync(self.root, result.relative_to(self.root))
            (self.root / ".research/status.md").write_text("Checked")
            return notebooks.load(result)
        book = record()
        with redirect_stdout(StringIO()):
            self.assertEqual(notebooks.check(self.root), 0)
        self.fill(plan, "Revision two")
        book.metadata.sci.spec.actual.parameters.L = [4]
        book.metadata.sci.spec.validation.residual.passed = False
        record()
        with redirect_stdout(StringIO()) as report:
            self.assertEqual(notebooks.check(self.root), 1)
            self.assertIn("Historical results", report.getvalue())
            self.assertIn("mismatch in parameters", report.getvalue())
            self.assertIn("failed validation", report.getvalue())
        book = notebooks.load(result)
        book.metadata.sci.spec.validation.residual = {"passed": True, "evidence": 0.01}
        record()
        with redirect_stdout(StringIO()) as report:
            self.assertEqual(notebooks.check(self.root), 1)
            self.assertIn("outside approved max", report.getvalue())

    def test_review_code_is_excluded_from_scientific_revision(self):
        topic = "lattice/test"
        path = notebooks.create(self.root, topic, "plan")
        self.fill(path, "Compare the two limits.")
        book = notebooks.load(path)
        original = notebooks.plan_text(book, topic)
        notice = nbformat.v4.new_markdown_cell(id="sci-approval")
        book.cells.insert(1, notice)
        for target, code in [("local", "abcd1234"), ("local+remote", "0123efab")]:
            notice.source = (f"> **Plan review ({target})** · Reply in OpenCode: "
                             f"`Approve {code}` · Valid only for this review.")
            nbformat.write(book, path)
            self.assertEqual(notebooks.plan_text(notebooks.load(path), topic), original)
        notice.source += " Added science"
        with self.assertRaises(ValueError):
            notebooks.plan_text(book, topic)

    def test_review_reminder(self):
        plan = notebooks.create(self.root, "testcase", "plan")
        self.fill(plan, "Check a limiting case.")
        status = self.root / ".research/status.md"
        os.utime(status, (0, 0))
        with redirect_stdout(StringIO()) as report:
            self.assertEqual(notebooks.check(self.root), 1)
            self.assertIn("sci-memory", report.getvalue())
            status.write_text("Plan drafted.")
            self.assertEqual(notebooks.check(self.root), 0)
            plan.write_text("invalid json")
            self.assertEqual(notebooks.check(self.root), 1)


if __name__ == "__main__":
    unittest.main()
