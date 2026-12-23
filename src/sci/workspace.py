"""Shared scaffold and opt-in, offline workspace upgrades."""

import difflib
import json
import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from . import jobs, notebooks

DIRECTORIES = (".research", "notebooks", "jobs", "src", "data", "figures", "papers")
TEMPLATES = Path(__file__).with_name("templates")

# Only replace exact copies of earlier templates shipped by sci. Keep this
# history in the distribution: a project cannot declare a custom file safe.
PREVIOUS = {
    "AGENTS.md": {
        "29624c2283bd580a0bade3c9b40c188b311d4ee8e5fbd5543457b98c6fa7e3c1",
        "55f1900656803f35db1f583b3d37133e0d7ff50a7c6923e283cbab72c8b11a8a",
        "a49e1e0a842df8c25386189dcaaac82b78f731c6646ca0dfb5c75b5b8cd90ad4",
        "6ac802091d0b0348d55fb20e083f68ad42ecbc97fc737703b98e1f0fe63c7535",
        "51fb83b9e8b8ce44db4a2ab0f3497f0bd293c5b39b322431836451b5996bc537",
        "c2b9dce69d514d71bcb87c26a3404bafa7928dde81f9fb92225d4734a8dd214d",
    },
    "pyproject.toml": {"41ece00875658581725ef215d0cc6aad9d5283af2876c8d36d3635e4e37137c4"},
    ".opencode/plugins/sci-approval.js": {
        "958d53011ff79adad25cb2eb5ee363f057e7849e3ce0c1a5623ec21474839c5b",
        "e607510b4eaf0ad266146b44e933a60c20a0b8992bbcc09b466892c158e7a921",
        "c2ec012543305fb59fad24f317cad85389f3f7c8359f7ccd6e59704fb0c0f668",
        "e86b3e16d2a1ecf3b6f922463f9cc715a835889a4dc1c2fe4fb1abfadffb7ce9",
        "8e4b678455248cf79503c46932dc5b1ad7c437555ce95b824790b4d5f355687b",
    },
    ".opencode/plugins/sci-memory.js": {"2dfe48e8055a8638159d76da653005f5e58ed7642fa565aef0d070b5420d9744"},
    ".opencode/skills/sci-memory/SKILL.md": {
        "6640014783894e1b75a60cd0fef957d7e8b8ef635e8a2793c4b84c9656791157",
        "fe59c12c20d75cc611f8d3b16b9b5c4191cf6983035eb9f447bc169fb65a5302",
    },
    ".opencode/skills/sci-plan/SKILL.md": {
        "77206d918eee76a18aa22f7c789482f87ba7c83bf0715b384103a5df88506505",
        "c6db2bffce247922a7c6b5ff460875ec860d93601dd55607fd5da286f75073ac",
        "dc668ab782e6ef74ce9cd9d868e62527f50bd8b225e72dde87ec61ddddd03d8a",
        "d0fd67d3e659633b5ee34760580c6f7f6713fa9547164110114eff708845f03d",
        "b3c564c4ec7209d7c9f478cb10996c4ba59fba0c62da50ce9252487225d1baeb",
    },
    ".opencode/skills/sci-research/SKILL.md": {
        "390c24b1e026e98aa3cc7c33c4f148601bbbd5423a09c4223d653b70e7819ce8",
        "a16bdb0d9ba7628b03ccf4ca7b60a8b46b2b4d7fc79debefa8671df1244cf2ec",
        "afbd7ae5b7ca323db0b53cd0f6c80942fc80129a9257dd16e989d03f61a31a02",
        "913172739fd3692e6a85c2476ea0f5a3be9b011416685f4777bd04d27547ff88",
    },
    ".opencode/skills/sci-results/SKILL.md": {
        "a7cf8fbe8cf154651f6fec0bb5085d4e37ab2620c1bc5be73270d9cd3c81ae84",
        "c4166a49d3b4349f4c5f895ff1d0955d82795c08c114104446a60a037d649eec",
    },
    ".opencode/skills/sci-review/SKILL.md": {
        "3e7dca278228f78286c163c07b6eb2cd7c2517dbaabe9acb63550f13adfe688f",
        "69aeaf0d04fc561174e8e3c3adf5608a2ec454c9763f7a4380460b8d8a6c66f1",
    },
}


def templates(agent="opencode"):
    files = {"AGENTS.md": "AGENTS.md", "pyproject.toml": "project.toml", ".gitignore": "ignore.txt"}
    if agent == "codex":
        prefix = ".agents"
        files[".codex/hooks.json"] = "codex/hooks.json"
    elif agent == "opencode":
        prefix = ".opencode"
        for path in sorted(TEMPLATES.glob("plugins/sci-*.js")):
            files[f".opencode/plugins/{path.name}"] = f"plugins/{path.name}"
    else:
        raise ValueError(f"Unknown agent: {agent}")
    for path in sorted(TEMPLATES.glob("skills/sci-*/SKILL.md")):
        name = path.relative_to(TEMPLATES).as_posix()
        files[f"{prefix}/{name}"] = name
    # Keep new templates identical across Git checkouts with different autocrlf settings.
    return {name: (TEMPLATES / source).read_bytes().replace(b"\r\n", b"\n") for name, source in files.items()}


def memory(description, existing=False):
    initial = {
        "project": f"# Research question\n\n{description}\n",
        "notation": "# Notation, units and conventions\n",
        "decisions": "# Scientific decisions\n\nRecord the date, rationale and affected plan revision.\n",
        "status": "# Current state\n\nInitial discussion. No agreed plan yet.\n\n"
                  "## Next\n\nClarify the question, assumptions and first discriminating test.\n",
    }
    if existing:
        initial["status"] = "# Current state\n\nReview existing work and confirm scope before new calculations.\n"
    return {f".research/{key}.md": text.encode() for key, text in initial.items()}


def read(root, name):
    path = notebooks.local(root, name)
    if not path.exists():
        return None
    if not path.is_file():
        raise ValueError(f"Expected a regular file: {name}")
    return path.read_bytes()


def create_file(path, data):
    # Publish a complete file without overwriting a concurrently added one.
    with tempfile.NamedTemporaryFile(dir=path.parent) as temp:
        temp.write(data)
        temp.flush()
        os.link(temp.name, path)


@dataclass
class Changes:
    root: Path
    directories: list = field(default_factory=list)
    files: dict = field(default_factory=dict)
    sources: dict = field(default_factory=dict)
    warnings: list = field(default_factory=list)

    def directory(self, name):
        path = notebooks.local(self.root, name)
        if path.exists():
            if not path.is_dir():
                raise ValueError(f"Expected a directory: {name}")
        elif name not in self.directories:
            self.directory(path.parent.relative_to(self.root).as_posix())
            self.directories.append(name)

    def add(self, name, before, after):
        self.directory(Path(name).parent.as_posix())
        self.files[name] = (before, after)
        print("CREATE" if before is None else "UPDATE", name)

    def expect(self, name, before):
        if read(self.root, name) != before:
            raise ValueError(f"Concurrent edit: {name}. Preview again.")

    def apply(self):
        # Create the recovery record before changing any project files.
        base = notebooks.local(self.root, ".sci-backups")
        base.mkdir(mode=0o700, exist_ok=True)
        backup = Path(tempfile.mkdtemp(prefix="upgrade-", dir=base))
        print(f"Recovery files: {backup}")
        (backup / ".gitignore").write_text("*\n")
        manifest = {"directories": self.directories, "files": {}}
        for name, (before, after) in self.files.items():
            if before is not None:
                copy = backup / "before" / name
                copy.parent.mkdir(parents=True, exist_ok=True)
                copy.write_bytes(before)
            manifest["files"][name] = {"before": None if before is None else jobs.sha(before),
                                       "after": jobs.sha(after)}
        (backup / "changes.json").write_text(json.dumps(manifest, indent=2) + "\n")
        created, written = [], []
        try:
            for name in self.directories:
                notebooks.local(self.root, name).mkdir()
                created.append(name)
            for name, (before, after) in self.files.items():
                if name in self.sources:
                    source, digest = self.sources[name]
                    if jobs.sha(read(self.root, source) or b"") != digest:
                        raise ValueError(f"Notebook changed: {source}. Preview again.")
                self.expect(name, before)
                path = notebooks.local(self.root, name)
                if before is None:
                    create_file(path, after)
                else:
                    jobs.atomic_write(path, after)
                written.append(name)
            for name, (_, after) in self.files.items():
                self.expect(name, after)
        except BaseException:
            # Never undo a subsequent human edit or recursively remove folders.
            for name in reversed(written):
                before, after = self.files[name]
                try:
                    self.expect(name, after)
                    path = notebooks.local(self.root, name)
                    if before is None:
                        path.unlink()
                    else:
                        jobs.atomic_write(path, before)
                except (OSError, ValueError):
                    print(f"Check {name} manually against {backup}.")
            for name in reversed(created):
                try:
                    notebooks.local(self.root, name).rmdir()
                except (OSError, ValueError):
                    print(f"Kept {name}/; check its contents.")
            raise


def plan_mirrors(changes):
    root = changes.root
    for path in sorted((root / "notebooks").rglob("*.ipynb")):
        relative = path.relative_to(root)
        if ".ipynb_checkpoints" in relative.parts:
            continue
        name = notebooks.mirror_path(root, path).relative_to(root).as_posix()
        before = read(root, name)
        source = read(root, relative)
        if source is None:
            raise ValueError(f"Notebook disappeared: {relative}. Preview again.")
        try:
            book = notebooks.load(path)
            notebooks.identity(root, path, book, require_source=False)
            info = book.metadata.sci
            old = notebooks.legacy(info)
            data = jobs.render(book, relative, notebooks.narrative(book), legacy=old)
            if not old and info.kind != "overview" and "mirror_sha256" not in info:
                raise ValueError("Untracked specification. Review and use sci sync.")
            if "mirror_sha256" in info and info.mirror_sha256 != jobs.sha(data):
                raise ValueError("Saved mirror digest differs. Reconcile with sci sync.")
            if before is not None and before != data:
                raise ValueError(f"Preserved independent changes in {name}.")
            if info.kind != "overview":
                changes.directory(f"src/{info.topic}")
            if old and info.kind == "plan":
                changes.warnings.append(f"LEGACY {relative}: add metadata.sci.spec, sync and request fresh review.")
            elif old:
                print(f"LEGACY {relative}: historical record only; no execution specification.")
            if before is None:
                changes.add(name, None, data)
                changes.sources[name] = (relative, jobs.sha(source))
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            changes.warnings.append(f"{relative}: {error}")
    for path in sorted((root / "jobs").rglob("*.yaml")):
        relative = path.relative_to(root / "jobs")
        if not (root / "notebooks" / relative.with_suffix(".ipynb")).is_file():
            changes.warnings.append(f"KEEP jobs/{relative}; no matching notebook.")


def upgrade(args):
    root = args.path.expanduser().absolute()
    if root.is_symlink() or not root.is_dir() or root.resolve() in (Path.home().resolve(), Path(root.anchor)):
        raise ValueError("Choose an existing project directory, not a symlink, home or filesystem root.")
    root = root.resolve()
    changes = Changes(root)
    for name in DIRECTORIES:
        changes.directory(name)
    project = read(root, ".research/project.md")
    # A generic .codex/hooks.json can belong to another tool. Only infer an
    # installed workflow from sci-specific files.
    markers = {
        "opencode": (".opencode/skills/sci-plan/SKILL.md", ".opencode/plugins/sci-memory.js"),
        "codex": (".agents/skills/sci-plan/SKILL.md", ".agents/skills/sci-research/SKILL.md"),
    }
    agents = {agent for agent, names in markers.items()
              if project is not None and any(read(root, name) is not None for name in names)}
    known = bool(agents)
    if not known and not args.adopt:
        raise ValueError("No sci workspace here. Specify the exact root, or use --adopt for an existing folder.")
    description = (args.description or "").strip()
    if project is None and not description:
        raise ValueError("Supply -d 'research question' when creating .research/project.md.")
    if project is not None and args.description is not None:
        raise ValueError("Existing .research/project.md is preserved. Omit -d.")
    print(f"{'Apply' if args.apply else 'Preview only'}: {root}")
    if args.agent:
        agents.add(args.agent)
    files = {name: data for agent in sorted(agents or {"opencode"}) for name, data in templates(agent).items()}
    for name, data in files.items():
        before = read(root, name)
        if before == data or before == data.replace(b"\n", b"\r\n"):
            continue
        if before is None or (known and jobs.sha(before) in PREVIOUS.get(name, ())):
            changes.add(name, before, data)
        else:
            changes.warnings.append(f"KEEP customized {name}; compare with --diff and merge manually.")
        if args.diff:
            print("".join(difflib.unified_diff((before or b"").decode(errors="replace").splitlines(True),
                                               data.decode().splitlines(True), name, f"new/{name}")))
    for name, data in memory(description, existing=True).items():
        if read(root, name) is None:
            changes.add(name, None, data)
    plan_mirrors(changes)
    if changes.directories or changes.files:
        base = notebooks.local(root, ".sci-backups")
        if base.exists() and not base.is_dir():
            raise ValueError("Expected .sci-backups to be a local directory.")
    for name in changes.directories:
        print(f"MKDIR {name}/")
    for warning in changes.warnings:
        print("REVIEW:", warning)
    if not changes.directories and not changes.files:
        print("No automatic changes needed.")
    elif not args.apply:
        print("No files changed. To proceed, pause project edits and rerun with --apply.")
    else:
        changes.apply()
        print("Applied safe changes. Review outstanding items, run sci check, reload the project "
              "and obtain fresh approval.")
        if "codex" in agents:
            print("In Codex, review and trust the sci hooks via /hooks before starting research.")
    if changes.warnings:
        print("Manual review required. Keep calculations paused until resolved.")
    return 2 if changes.warnings else 0
