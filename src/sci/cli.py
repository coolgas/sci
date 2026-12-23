"""Human entry points: sci init and the optional sci upgrade."""

import argparse
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

from . import notebooks, workspace

START = (
    "Begin our research discussion. Load sci-discuss and read .research/project.md "
    "and .research/status.md. Briefly frame the scientific question in my language "
    "and ask one specific question that will help us agree on the formulation. "
    "Wait for my input before creating a plan or running calculations."
)


def slug(text):
    words = re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).lower())
    ignore = {"a", "an", "the", "of", "in", "on", "and", "to", "for", "with",
              "investigate", "study", "explore", "investigating", "studying"}
    significant = [w for w in words if w not in ignore] or words
    return "-".join(significant[:7])[:60].rstrip("-") or "research"


def scaffold(root, description, agent="opencode"):
    root.mkdir(parents=True, exist_ok=False)
    for name in workspace.DIRECTORIES:
        (root / name).mkdir()
    for name, data in {**workspace.templates(agent), **workspace.memory(description)}.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)


def initialize(args):
    description = args.description if args.description is not None else args.text
    if description is None:
        description = input("What would you like to investigate? ")
    description = description.strip()
    if not description:
        raise ValueError("A project description is required.")
    name = args.name if args.name is not None else slug(description)
    if not re.fullmatch(r"[\w][\w .-]*", name) or name.endswith((" ", ".")):
        raise ValueError("Use a single folder name without a path, e.g. spin-glasses.")
    root = Path.cwd() / name
    if root.exists() or root.is_symlink():
        raise ValueError(f"{root} already exists. Choose another --name or open it with {args.agent}.")
    if not shutil.which("git"):
        raise ValueError("Git is required to initialize the project.")
    if not args.no_open:
        executable = shutil.which(args.agent)
        if not executable:
            label = "Codex CLI" if args.agent == "codex" else "OpenCode"
            raise ValueError(f"{label} is unavailable. Install it or use --no-open.")
    scaffold(root, description, args.agent)
    print(f"Research project: {root}", flush=True)
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    if not args.no_sync:
        env = os.environ.copy()
        for key in ("UV_PROJECT_ENVIRONMENT", "VIRTUAL_ENV"):
            env.pop(key, None)
        try:
            subprocess.run(["uv", "sync", "--quiet", "--python", sys.executable],
                           cwd=root, check=True, env=env)
        except (OSError, subprocess.CalledProcessError) as error:
            print(f"Environment setup incomplete: {error}. The agent can retry `uv sync` "
                  "before numerical work.", file=sys.stderr)
    if args.agent == "codex":
        print("Review .codex/hooks.json and trust the project hooks in /hooks before computing.", flush=True)
        if not args.no_open:
            # subprocess preserves the positional prompt as one argument on Windows.
            return subprocess.call([executable, START], cwd=root)
    if not args.no_open:
        os.chdir(root)
        os.execvp("opencode", ["opencode", str(root), "--prompt", START])
    return 0


def main():
    parser = argparse.ArgumentParser(prog="sci", description="Start a research conversation with sci init.")
    sub = parser.add_subparsers(required=True, dest="command")
    init = sub.add_parser(
        "init", help="create a project and open OpenCode or Codex",
        epilog='Example: sci init -n spin-glasses -d "Study spin-glass phases in Rydberg arrays"',
    )
    init.add_argument("-n", "--name", help="new folder under the current directory (default: derived from description)")
    description = init.add_mutually_exclusive_group()
    description.add_argument("-d", "--description", help="research question; prompted if omitted")
    description.add_argument("text", nargs="?", help="alternative positional description")
    init.add_argument("--agent", choices=("opencode", "codex"), default="opencode",
                      help="project agent and launcher (default: opencode)")
    init.add_argument("--no-open", action="store_true", help="skip opening the agent")
    init.add_argument("--no-sync", action="store_true", help="defer environment setup")
    upgrade = sub.add_parser(
        "upgrade", allow_abbrev=False, help="preview an optional upgrade of an existing folder",
        description="Preview local changes. Only --apply writes files. No jobs or package installs.",
    )
    upgrade.add_argument("path", nargs="?", type=Path, default=Path("."), help="exact project root (default: .)")
    upgrade.add_argument("--apply", action="store_true", help="back up and apply the safe changes")
    upgrade.add_argument("--adopt", action="store_true", help="allow a folder not initialized by sci")
    upgrade.add_argument("--agent", choices=("opencode", "codex"), help="add support for this agent")
    upgrade.add_argument("-d", "--description", help="research question when adopting a folder")
    upgrade.add_argument("--diff", action="store_true", help="show template diffs, including preserved custom files")
    plan = sub.add_parser("plan", help="agent: create a draft plan")
    plan.add_argument("topic")
    align = sub.add_parser("align", help="agent: archive a reviewed plan (never grants execution permission)")
    align.add_argument("topic")
    align.add_argument("--scope", required=True, help="human-approved scope and limits")
    results = sub.add_parser("results", help="agent: create a results notebook for an agreed plan")
    results.add_argument("topic")
    results.add_argument("--plan", help="parent plan topic; defaults to the results topic")
    sync = sub.add_parser("sync", help="agent: refresh a YAML mirror and plan's visible specification")
    sync.add_argument("notebook", help="project-relative path, e.g. notebooks/kagome/ancilla_plan.ipynb")
    sub.add_parser("check", help="agent: check notebooks, plan revisions and memory freshness")
    review = sub.add_parser("review", help="Codex: request human review of a synced plan")
    review.add_argument("topic")
    sub.add_parser("codex-hook", help="handle a Codex project hook on stdin")
    args = parser.parse_args()
    try:
        if args.command == "init":
            return initialize(args)
        elif args.command == "upgrade":
            return workspace.upgrade(args)
        elif args.command in ("codex-hook", "review"):
            from . import codex
            if args.command == "codex-hook":
                return codex.hook()
            codex.review(Path.cwd().resolve(), args.topic)
        else:
            root = notebooks.project_root(Path.cwd())
            if args.command == "check":
                return notebooks.check(root)
            if args.command == "sync":
                path = notebooks.sync(root, Path(args.notebook))
            elif args.command == "align":
                path = notebooks.align(root, args.topic, args.scope)
            else:
                path = notebooks.create(root, args.topic, args.command, getattr(args, "plan", None))
            print(path.relative_to(root))
    except (OSError, ValueError, EOFError, subprocess.CalledProcessError) as exc:
        print(f"sci: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
