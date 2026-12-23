"""Notebook creation, links to agreed plans, and read-only consistency checks."""

import copy
import keyword
import os
import re
from datetime import UTC, datetime

import nbformat
import yaml
from nbformat.v4 import new_markdown_cell, new_notebook

from . import jobs

SECTIONS = {
    "plan": [
        (None, "Pose the scientific question and explain why the answer matters."),
        ("Model and assumptions", "Write the governing equations. Define symbols, units, assumptions and limits."),
        ("From model to prediction", "Derive the observable. Justify normalization, averages and approximations."),
        ("Decisive test", "Which outcomes distinguish the hypotheses? Give controls and precision criteria."),
    ],
    "results": [
        (None, "Lead with the main finding and its quantitative limits."),
        ("Measurement", "Derive the plotted estimator and its uncertainty. Give inputs and data provenance."),
        ("Evidence", "Show the plot, explain the comparison and report the relevant convergence check."),
        ("Interpretation", "What does the evidence resolve? Which alternative still needs testing?"),
    ],
}


def project_root(cwd):
    for path in (cwd, *cwd.parents):
        if (path / ".research/project.md").is_file() and (path / "AGENTS.md").is_file():
            return path
    raise ValueError("Run this inside a sci project.")


def valid(topic):
    if not isinstance(topic, str) or any(
        not re.fullmatch(r"[a-z][a-z0-9_]*", part) or keyword.iskeyword(part)
        for part in topic.split("/")
    ):
        raise ValueError("Use slash-separated Python names like kagome/ancilla.")
    return topic


def local(root, relative):
    path = root / relative
    if path.resolve() != path or not path.is_relative_to(root):
        raise ValueError(f"Expected a local project path: {relative}")
    return path


def book_path(root, topic, kind):
    return local(root, f"notebooks/{valid(topic)}_{kind}.ipynb")


def link(origin, target):
    return os.path.relpath(target, origin.parent)


def load(path):
    if not path.is_file():
        raise ValueError(f"Missing notebook: {path.name}")
    try:
        book = nbformat.read(path, as_version=4)
        nbformat.validate(book)
    except (nbformat.ValidationError, nbformat.reader.NotJSONError, KeyError,
            TypeError, AttributeError, nbformat.NBFormatError) as exc:
        raise ValueError(f"Invalid notebook {path.name}: {str(exc)[:140]}") from exc
    return book


def plan_text(book, topic):
    meta = book.metadata.get("sci")
    if not isinstance(meta, dict) or meta.get("kind") != "plan" or meta.get("topic") != topic:
        raise ValueError("Check the plan's metadata.sci topic and kind before recording agreement.")
    if not book.cells or any(c.cell_type != "markdown" or c.get("attachments") for c in book.cells):
        raise ValueError("Use Markdown plan cells and link any illustrations under figures/.")
    # The plugin refreshes this line at each review. Only the scientific text
    # belongs in the stable Markdown snapshot linked from results.
    cells = []
    for cell in book.cells:
        if cell.get("id") == "sci-approval":
            if not re.fullmatch(
                r"> \*\*Plan review \(local(?:\+remote)?\)\*\* · Reply in (?:OpenCode|Codex): "
                r"`Approve [a-f0-9]{8}` · Valid only for this review\.", cell.source
            ):
                raise ValueError("Unexpected content in the generated review cell.")
            continue
        cells.append(cell.source.strip())
    if not any(line.strip() and not line.startswith("#") for c in book.cells
               if c.get("id") not in ("sci-spec", "sci-approval") for line in c.source.splitlines()):
        raise ValueError("Write the plan narrative before review.")
    return "\n\n".join(cells).strip() + "\n"


def mirror_path(root, path):
    relative = path.relative_to(root / "notebooks")
    if relative.suffix != ".ipynb" or ".." in relative.parts or ".ipynb_checkpoints" in relative.parts:
        raise ValueError("Expected a notebook under notebooks/.")
    return local(root, "jobs" / relative.with_suffix(".yaml"))


def narrative(book):
    if book.metadata.sci.kind == "plan":
        return plan_text(book, book.metadata.sci.topic)
    return "\n\n".join(c.source.strip() for c in book.cells if c.cell_type == "markdown").strip() + "\n"


def legacy(info):
    return (info.get("kind") in ("plan", "results") and "spec" not in info
            and "mirror_sha256" not in info and "table_sha256" not in info)


def identity(root, path, book, *, require_source=True):
    info = book.metadata.get("sci", {})
    if path.name == "overview.ipynb":
        expected = path.relative_to(root / "notebooks").with_suffix("").as_posix()
        if not info:
            book.metadata.sci = {"kind": "overview", "topic": expected}
        elif not isinstance(info, dict) or info.get("kind") != "overview" or info.get("topic") != expected:
            raise ValueError("Unexpected overview metadata.")
        return
    if not isinstance(info, dict) or info.get("kind") not in ("plan", "results"):
        raise ValueError("Missing sci plan/results metadata.")
    topic, kind = valid(info.get("topic")), info["kind"]
    if path != book_path(root, topic, kind) or (require_source and not local(root, f"src/{topic}").is_dir()):
        raise ValueError("Check topic, filename and matching source package.")
    if kind == "results":
        parent, digest = valid(info.get("plan")), info.get("revision")
        if legacy(info):
            # A Markdown-only agreement can establish historical provenance
            # but must never authorize a new results notebook.
            archive = snapshot(root, parent, digest)
            if not archive.is_file() or jobs.sha(archive.read_bytes()) != digest:
                raise ValueError("Missing or modified legacy plan archive.")
        else:
            verify_snapshot(root, parent, digest)


def sync(root, relative):
    if relative.is_absolute():
        raise ValueError("Use a project-relative notebook path.")
    path = local(root, relative)
    mirror = mirror_path(root, path)
    before = path.read_bytes()
    book = load(path)
    identity(root, path, book)
    info = book.metadata.sci
    previous = mirror.read_bytes() if mirror.exists() else None
    # Upgrade leaves notebook bytes intact. A first sync can take ownership
    # only while the original narrative still matches the generated record.
    if (previous is not None and jobs.sha(previous) != info.get("mirror_sha256")
            and ("mirror_sha256" in info or info.kind == "results"
                 or previous != jobs.render(book, relative, narrative(book), legacy=info.kind == "plan"))):
        raise ValueError(f"Independent changes in {mirror}. Reconcile and move it aside before syncing.")
    if info.kind != "overview":
        jobs.validate(info.get("spec"), info.kind)
    if info.kind == "plan":
        plan_text(book, info.topic)
        jobs.refresh_table(book)
    contents = jobs.render(book, relative, narrative(book))
    digest = jobs.sha(contents)
    if previous == contents and info.get("mirror_sha256") == digest:
        return mirror
    if info.kind == "plan" and digest != info.get("mirror_sha256"):
        book.cells = [c for c in book.cells if c.get("id") != "sci-approval"]
    info.mirror_sha256 = digest
    updated = nbformat.writes(book).encode() + b"\n"
    if path.read_bytes() != before or (mirror.read_bytes() if mirror.exists() else None) != previous:
        raise ValueError("Concurrent edit during sync. Recheck both files.")
    if previous != contents:
        jobs.atomic_write(mirror, contents)
    if before != updated:
        jobs.atomic_write(path, updated)
    return mirror


def verified_mirror(root, path, book):
    mirror = mirror_path(root, path)
    if not mirror.is_file():
        raise ValueError(f"Missing {mirror.relative_to(root).as_posix()}. Run sci sync {path.relative_to(root).as_posix()}.")
    info = book.metadata.sci
    if legacy(info):
        raise ValueError("Legacy notebook: supply metadata.sci.spec and sync before review.")
    if info.kind != "overview":
        jobs.validate(info.get("spec"), info.kind)
    if info.kind == "plan":
        tables = [cell.source for cell in book.cells if cell.get("id") == "sci-spec"]
        if tables != [jobs.table(info.spec)] or jobs.sha(tables[0].encode()) != info.get("table_sha256"):
            raise ValueError(f"Missing or stale execution table. Run sci sync {path.relative_to(root)}.")
    text = narrative(book)
    payload = mirror.read_bytes()
    if ((info.kind != "overview" or "mirror_sha256" in info) and jobs.sha(payload) != info.get("mirror_sha256")
            or payload != jobs.render(book, path.relative_to(root), text)):
        raise ValueError(f"Notebook and {mirror.relative_to(root)} disagree. Review before syncing.")
    return text, payload


def plan_pair(root, topic):
    path = book_path(root, topic, "plan")
    book = load(path)
    identity(root, path, book)
    text, payload = verified_mirror(root, path, book)
    return text, payload, jobs.pair_revision(text, payload)


def snapshot(root, topic, digest):
    if not isinstance(digest, str) or not re.fullmatch("[a-f0-9]{64}", digest):
        raise ValueError("Missing or invalid plan revision.")
    return local(root, f".research/{valid(topic)}/plans/{digest}.md")


def log(root, topic, message):
    path = local(root, f".research/{valid(topic)}/history.md")
    path.parent.mkdir(parents=True, exist_ok=True)
    now = datetime.now(UTC).isoformat(timespec="seconds")
    with path.open("a", encoding="utf-8") as f:
        f.write(f"- {now} — {message}\n")


def align(root, topic, scope):
    if not scope.strip():
        raise ValueError("Record the scope the human agreed to.")
    text, payload, digest = plan_pair(root, topic)
    if scope != yaml.safe_load(payload)["spec"]["execution"]["scope"]:
        raise ValueError("Scope must match spec.execution.scope exactly.")
    if "TODO:" in text or not text.strip():
        raise ValueError("Finish the plan before recording agreement.")
    path = snapshot(root, topic, digest)
    path.parent.mkdir(parents=True, exist_ok=True)
    archived = local(root, path.with_suffix(".yaml"))
    if path.exists() or archived.exists():
        verify_snapshot(root, topic, digest)
    else:
        with path.open("xb") as f:
            f.write(text.encode())
        with archived.open("xb") as f:
            f.write(payload)
    log(root, topic, f"Agreed [{digest[:12]}](plans/{path.name}) · [YAML](plans/{archived.name}): {' '.join(scope.split())}")
    return path


def verify_snapshot(root, topic, digest):
    path = snapshot(root, topic, digest)
    archived = local(root, path.with_suffix(".yaml"))
    if (not path.is_file() or not archived.is_file()
            or jobs.pair_revision(path.read_text(encoding="utf-8"), archived.read_bytes()) != digest):
        raise ValueError(f"No intact agreement for this revision of {topic}. Review with the human.")
    return path


def create(root, topic, kind, parent=None):
    path = book_path(root, topic, kind)
    mirror = mirror_path(root, path)
    if path.exists() or mirror.exists():
        raise ValueError(f"{path.name} or {mirror.name} exists. Edit in place or choose a new topic.")
    meta = {"topic": topic, "kind": kind, "spec": copy.deepcopy(jobs.PLAN if kind == "plan" else jobs.RESULTS)}
    title = topic.rsplit("/", 1)[-1].replace("_", " ").capitalize()
    heading = f"# {title}: {kind}"
    if kind == "results":
        parent = parent or topic
        plan = book_path(root, parent, "plan")
        _, _, digest = plan_pair(root, parent)
        agreed = verify_snapshot(root, parent, digest)
        meta.update(plan=parent, revision=digest)
        heading += (f"\n\n[Agreed revision]({link(path, agreed)}) · "
                    f"[Current plan]({link(path, plan)})")
    book = new_notebook(
        metadata={"sci": meta, "kernelspec": {
            "name": "python3", "language": "python", "display_name": "Python 3"}},
        cells=[new_markdown_cell(heading)] + [
            new_markdown_cell((f"## {name}\n\n" if name else "") + f"TODO: {prompt}")
            for name, prompt in SECTIONS[kind]
        ],
    )
    source = local(root, f"src/{topic}")
    history = local(root, f".research/{topic}/history.md")
    path.parent.mkdir(parents=True, exist_ok=True)
    source.mkdir(parents=True, exist_ok=True)
    package = source
    while package != root / "src":
        init = local(root, package.relative_to(root) / "__init__.py")
        if not init.exists():
            init.touch(exist_ok=False)
        package = package.parent
    payload = jobs.render(book, path.relative_to(root), narrative(book))
    book.metadata.sci.mirror_sha256 = jobs.sha(payload)
    mirror.parent.mkdir(parents=True, exist_ok=True)
    with mirror.open("xb") as f:
        f.write(payload)
    with path.open("x", encoding="utf-8") as f:
        nbformat.write(book, f)
    log(root, topic, f"Created [{kind} draft]({link(history, path)}) · [YAML]({link(history, mirror)}) · [source]({link(history, source)}/)")
    if kind == "results" and parent != topic:
        origin = root / ".research" / parent / "history.md"
        log(root, parent, f"Linked [{topic} results draft]({link(origin, path)}) to {digest[:12]}.")
    return path


def inspect_book(root, path, coverage):
    book = load(path)
    identity(root, path, book)
    info = book.metadata.sci
    topic, kind = info.topic, info.kind
    if any("TODO:" in c.source for c in book.cells):
        raise ValueError("Draft sections remain.")
    if legacy(info):
        if mirror_path(root, path).read_bytes() != jobs.render(book, path.relative_to(root), narrative(book), legacy=True):
            raise ValueError("Missing or stale legacy mirror. Review both files.")
        if kind == "plan":
            raise ValueError("Legacy plan: add metadata.sci.spec, sync and request fresh review.")
        print(f"Legacy results: {topic} ({info.revision[:12]}). Historical record only; no verified specification.")
        check_outputs(book)
        return
    text, payload = verified_mirror(root, path, book)
    if kind == "overview":
        return
    if kind == "plan":
        digest = jobs.pair_revision(text, payload)
        agreed = snapshot(root, topic, digest)
        if agreed.exists() or agreed.with_suffix(".yaml").exists():
            verify_snapshot(root, topic, digest)
        else:
            print(f"Draft (awaiting agreement): {topic}")
        return
    parent, digest = valid(info.get("plan")), info.get("revision")
    archive = snapshot(root, parent, digest).with_suffix(".yaml")
    approved = yaml.safe_load(archive.read_bytes())["spec"]
    if local(root, f"jobs/{parent}_plan.yaml").read_bytes() != archive.read_bytes():
        print(f"Historical results: {topic} uses {digest[:12]} of {parent}.")
    missing = coverage.setdefault((parent, digest), set(approved["deliverables"]))
    differences = jobs.compare(info.spec, approved)
    if differences:
        raise ValueError("; ".join(differences))
    check_outputs(book)
    missing.difference_update(info.spec["deliverables"])


def check_outputs(book):
    code = [c for c in book.cells if c.cell_type == "code" and c.source.strip()]
    if not code or any(c.execution_count is None for c in code):
        raise ValueError("Missing or unexecuted analysis cells.")
    outputs = [o for c in code for o in c.outputs]
    if any(o.output_type == "error" for o in outputs):
        raise ValueError("Execution error in saved outputs.")
    if not any(key.startswith("image/") for o in outputs for key in o.get("data", {})):
        raise ValueError("No embedded plot in saved outputs.")


def stale_status(root):
    status = root / ".research/status.md"
    if not status.is_file():
        return True
    since = status.stat().st_mtime_ns
    for folder, pattern in (("notebooks", "*.ipynb"), ("jobs", "*.yaml"),
                            ("src", "*.py"), (".research", "history.md")):
        for path in (root / folder).rglob(pattern):
            if ".ipynb_checkpoints" not in path.parts and path.stat().st_mtime_ns > since:
                return True
    return False


def check(root):
    issues = []
    coverage = {}
    books = [p for p in sorted((root / "notebooks").rglob("*.ipynb")) if ".ipynb_checkpoints" not in p.parts]
    mirrors = sorted((root / "jobs").rglob("*.yaml"))
    for path in mirrors:
        if not (root / "notebooks" / path.relative_to(root / "jobs").with_suffix(".ipynb")).is_file():
            issues.append(f"{path.relative_to(root)}: missing notebook counterpart.")
    for path in books:
        try:
            inspect_book(root, local(root, path), coverage)
        except (ValueError, OSError, yaml.YAMLError) as exc:
            issues.append(f"{path.relative_to(root)}: {exc}")
    for (parent, digest), missing in coverage.items():
        if missing:
            issues.append(f"{parent} ({digest[:12]}): missing deliverables: {', '.join(sorted(missing))}")
    if stale_status(root):
        issues.append("Review .research/status.md against recent work (sci-memory).")
    for issue in issues:
        print(issue)
    if not issues:
        print("Structural checks passed. Scientific validation is separate.")
    return int(bool(issues))
