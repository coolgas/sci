"""Local Codex project hooks. Only hook events change the per-session grant."""

import json
import os
import re
import secrets
import sys
from pathlib import Path

import nbformat

from . import jobs, notebooks

LOCKED = "Jobs locked. Run sci review TOPIC on a synced plan and wait for the human's exact reply."
PREPARATION = re.compile(r"sci (?:check|plan [a-z][a-z0-9_/]*|sync notebooks/[a-z][a-z0-9_/]*\.ipynb)")
# One plain path. Keep shell expansion, UNC paths and chaining out.
READ = re.compile(r"(?:ls|Get-ChildItem|cat|Get-Content(?: -Encoding UTF8)?)(?: -LiteralPath)? "
                  r"(?![/\\]{2})(?:[A-Za-z]:)?[\w./\\][\w./\\-]*")
REMOTE = re.compile(r"\b(?:ssh(?:pass)?|sftp|scp|rsync|sbatch|srun|salloc|qsub|bsub|kubectl|curl|wget|mosh|paramiko|fabric)\b", re.I)


def state_dir():
    return Path.home() / ".cache" / "sci" / "codex"


def session_file(root, session):
    if not isinstance(session, str) or not session:
        raise ValueError("Missing Codex thread ID. Start Codex at the project root and check /hooks.")
    key = jobs.sha(f"{root}\0{session}".encode())
    return state_dir() / (key + ".json")


def fingerprint(path):
    before = path.stat()
    digest = jobs.sha(path.read_bytes())
    after = path.stat()
    if (before.st_ino, before.st_mtime_ns) != (after.st_ino, after.st_mtime_ns):
        raise ValueError("Plan changed during review.")
    return [digest, after.st_ino, after.st_mtime_ns, after.st_ctime_ns]


def proposal(root, topic, code):
    """Prepare identical review bytes in the hook and CLI. Only the CLI edits the notebook."""
    path = notebooks.book_path(root, topic, "plan")
    mirror = notebooks.mirror_path(root, path)
    before = fingerprint(path)
    book = notebooks.load(path)
    notebooks.identity(root, path, book)
    text, payload = notebooks.verified_mirror(root, path, book)
    if "TODO:" in text.upper():
        raise ValueError("Complete the plan before review.")
    execution = book.metadata.sci.spec.execution
    line = (f"> **Plan review ({execution.target})** · Reply in Codex: "
            f"`Approve {code}` · Valid only for this review.")
    book.cells = [c for c in book.cells if c.get("id") != "sci-approval"]
    book.cells.insert(1, nbformat.v4.new_markdown_cell(line, id="sci-approval"))
    content = nbformat.writes(book).encode() + b"\n"
    yaml_version = fingerprint(mirror)
    if yaml_version[0] != jobs.sha(payload) or before != fingerprint(path):
        raise ValueError("Plan changed during review.")
    request = {"topic": topic, "code": code, "target": execution.target,
               "revision": jobs.pair_revision(text, payload), "original": before,
               "digest": jobs.sha(content), "mirror": yaml_version}
    return request, content, execution.scope


def review(root, topic):
    state = session_file(root, os.environ.get("CODEX_THREAD_ID"))
    if not state.is_file():
        raise ValueError("No live Codex review. Check /hooks and run sci review TOPIC from the project root.")
    pending = json.loads(state.read_bytes())
    if pending.get("approved") or pending.get("topic") != topic:
        raise ValueError("Request a new review from Codex.")
    request, content, scope = proposal(root, topic, pending["code"])
    if request != pending:
        raise ValueError("Review changed. Request a fresh review.")
    path = notebooks.book_path(root, topic, "plan")
    jobs.atomic_write(path, content)
    print(f"Review notebooks/{topic}_plan.ipynb and jobs/{topic}_plan.yaml ({request['revision'][:12]}).")
    print(f"{request['target']} work: {scope}\nOnly the human can reply: Approve {request['code']}")


def current(root, state):
    if not state.is_file():
        return None
    try:
        request = json.loads(state.read_bytes())
        path = notebooks.book_path(root, request["topic"], "plan")
        book = fingerprint(path)
        if (book[0] == request["digest"] and request.get("approved", book) == book
                and fingerprint(notebooks.mirror_path(root, path)) == request["mirror"]):
            return request
    except (OSError, ValueError, TypeError, KeyError):
        pass
    state.unlink(missing_ok=True)
    return None


def prompt(root, state, text):
    if re.fullmatch(r"(?:pause|stop|revoke) jobs[.!]?", text, re.I):
        state.unlink(missing_ok=True)
    request = current(root, state)
    message = LOCKED
    if request:
        topic = request["topic"]
        if not request.get("approved") and text.lower() == "approve " + request["code"]:
            request["approved"] = fingerprint(notebooks.book_path(root, topic, "plan"))
            jobs.atomic_write(state, json.dumps(request).encode())
            request = current(root, state)
        if request and request.get("approved"):
            message = (f"Human approved {topic} ({request['revision'][:12]}), {request['target']} only. "
                       "Use exactly the reviewed scope. Record it once with sci align before computation.")
    if notebooks.stale_status(root):
        message += " Review .research/status.md with sci-memory at the next milestone."
    return message


def pre_tool(root, state, event):
    """Return a reason to deny, or leave all normal Codex permissions in place."""
    tool = event["tool_name"]
    if tool in {"update_plan", "request_user_input", "web_search"}:
        return
    command = event["tool_input"].get("command", "") if tool in {"apply_patch", "Bash"} else ""
    if tool == "apply_patch":
        paths = re.findall(r"^\*\*\* (?:Add File|Update File|Delete File|Move to): (.+)$", command, re.M)
        if not paths:
            return "Use apply_patch with explicit project paths."
        for name in paths:
            path = (root / name.strip()).resolve()
            if (not path.is_relative_to(root) or path.is_relative_to(root / ".codex")
                    or path.is_relative_to(root / ".opencode/plugins")):
                return "Keep edits inside the project and leave agent hooks intact."
            if path.name.endswith(("_plan.ipynb", "_plan.yaml")):
                state.unlink(missing_ok=True)
        return
    if tool == "Bash":
        if re.search(r"\bsci\s+(?:upgrade|codex-hook)\b", command):
            return "Leave upgrades to the human and hook invocation to Codex."
        match = re.fullmatch(r"sci review ([a-z][a-z0-9_/]*)", command)
        if match:
            state.unlink(missing_ok=True)
            request, _, _ = proposal(root, match[1], secrets.token_hex(4))
            state.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            jobs.atomic_write(state, json.dumps(request).encode())
            return
        if command in {"ls", "Get-ChildItem"} or READ.fullmatch(command):
            return
        if PREPARATION.fullmatch(command):
            if command.startswith("sci plan ") or command.endswith("_plan.ipynb"):
                state.unlink(missing_ok=True)
            return
    request = current(root, state)
    if not request or not request.get("approved"):
        return LOCKED + " Use bare sci helpers, cat PATH, Get-Content PATH, ls or apply_patch to prepare."
    if command.startswith("sci align ") and not command.startswith(f"sci align {request['topic']} "):
        return "The approved plan has a different topic."
    if request["target"] == "local" and (tool != "Bash" or REMOTE.search(command)):
        return "Only local computation was approved."


def hook():
    # Codex continues after many hook failures. Explicitly deny on validation
    # errors, including when the project or either file has disappeared.
    name = "PreToolUse"
    output = {}
    try:
        event = json.load(sys.stdin.buffer)
        name = event["hook_event_name"]
        root = Path(event["cwd"]).resolve()
        state = session_file(root, event["session_id"])
        if name == "SessionEnd" or (name == "SessionStart" and event.get("source") != "compact"):
            state.unlink(missing_ok=True)
        elif name == "UserPromptSubmit":
            output["additionalContext"] = prompt(root, state, event["prompt"].strip())
        elif name == "PreToolUse":
            reason = pre_tool(root, state, event)
            if reason:
                output = {"permissionDecision": "deny", "permissionDecisionReason": reason}
    except Exception as error:
        if name == "PreToolUse":
            output = {"permissionDecision": "deny", "permissionDecisionReason": f"sci: {error}"}
        else:
            print(json.dumps({"systemMessage": f"sci: {error}. Keep jobs paused."}))
            return 0
    print(json.dumps({"hookSpecificOutput": {"hookEventName": name, **output}} if output else {}))
    return 0
