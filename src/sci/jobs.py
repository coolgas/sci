"""Build and verify the machine-readable counterpart of a research notebook."""

import hashlib
import html
import json
import math
import os
import tempfile
from pathlib import Path

import nbformat
import yaml

PLAN = {
    "objective": "TODO: scientific question",
    "model": {"definition": "TODO: equations and conventions"},
    "method": {"solver": "TODO: method and approximations"},
    "parameters": {"TODO": "explicit numeric values or grids"},
    "observables": {"TODO": "definition and averaging order"},
    "constraints": ["TODO: assumptions and prohibited changes"],
    "validation": {"TODO": "acceptance criterion"},
    "deliverables": {"TODO": "required evidence"},
    "execution": {"target": "TODO: local or local+remote", "scope": "TODO: jobs, hosts, limits and exclusions"},
}
RESULTS = {
    "actual": {key: {"TODO": "observed settings"} for key in ("model", "method", "parameters", "observables")},
    "validation": {"TODO": {"passed": False, "evidence": "measured value or diagnostic"}},
    "deliverables": {"TODO": "evidence location"},
    "figures": {"TODO": {"data": "source", "code": "plotting function"}},
    "uncertainty": "TODO: errors and limitations",
    "findings": ["TODO: evidence-backed conclusion"],
    "discrepancies": [],
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pair_revision(text, mirror):
    return sha(f"{sha(text.encode())}:{sha(mirror)}".encode())


def check_value(value, field):
    if isinstance(value, dict):
        for key, item in value.items():
            check_value(key, field)
            check_value(item, f"{field}.{key}")
    elif isinstance(value, list):
        for item in value:
            check_value(item, field)
    elif isinstance(value, str) and ("TODO" in value.upper() or not value.strip()):
        raise ValueError(f"Incomplete metadata.sci.spec: {field}")
    elif value is None or (isinstance(value, float) and not math.isfinite(value)):
        raise ValueError(f"Invalid value for {field}")


def validate(spec, kind):
    fields = PLAN if kind == "plan" else RESULTS
    if not isinstance(spec, dict) or set(spec) != set(fields):
        raise ValueError(f"Expected metadata.sci.spec fields: {', '.join(fields)}")
    for key, template in fields.items():
        value = spec[key]
        if not isinstance(value, type(template)) or (not value and key != "discrepancies"):
            raise ValueError(f"Invalid or missing {kind} field: {key}")
        check_value(value, key)
    if kind == "plan":
        execution = spec["execution"]
        if execution.get("target") not in ("local", "local+remote") or not isinstance(execution.get("scope"), str):
            raise ValueError("Provide execution.target and execution.scope.")
        for name, criterion in spec["validation"].items():
            if isinstance(criterion, dict):
                for key in ("min", "max"):
                    if key in criterion and type(criterion[key]) not in (int, float):
                        raise ValueError(f"Use a numeric {key} for {name}.")
                if criterion.get("min", -math.inf) > criterion.get("max", math.inf):
                    raise ValueError(f"Reversed validation limits for {name}.")
    else:
        if set(spec["actual"]) != set(RESULTS["actual"]):
            raise ValueError("Record actual model, method, parameters and observables.")
        for name, test in spec["validation"].items():
            if not isinstance(test, dict) or type(test.get("passed")) is not bool or "evidence" not in test:
                raise ValueError(f"Record passed (boolean) and evidence for {name}.")
        for name, figure in spec["figures"].items():
            if not isinstance(figure, dict) or not figure.get("data") or not figure.get("code"):
                raise ValueError(f"Record data and code for {name}.")


def compact(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True)


def flow(value):
    # Preserve numeric types for readers using YAML 1.1 (e.g. PyYAML reads
    # 1e-12 as a string). JSON flow collections remain readable by the plugin.
    if isinstance(value, dict):
        return "{" + ", ".join(f"{compact(k)}: {flow(v)}" for k, v in sorted(value.items())) + "}"
    if isinstance(value, list):
        return "[" + ", ".join(flow(v) for v in value) + "]"
    if isinstance(value, float):
        base, separator, exponent = compact(value).partition("e")
        if separator and "." not in base:
            return f"{base}.0e{exponent}"
    return compact(value)


def table(spec):
    """All protected fields are visible even with notebook code hidden."""
    def display(value):
        if isinstance(value, dict):
            return "; ".join(f"{display(k)}: {display(v)}" for k, v in sorted(value.items()))
        if isinstance(value, list):
            return ", ".join(display(v) for v in value)
        text = value if isinstance(value, str) else compact(value)
        return html.escape(text, quote=False).replace("|", "&#124;").replace("\n", "<br>")

    rows = ["## Execution specification", "", "| Field | Specification |", "|:---|:---|"]
    for key in PLAN:
        value = spec[key]
        if isinstance(value, dict):
            entries = [f"{display(k)}: {display(v)}" for k, v in sorted(value.items())]
        elif isinstance(value, list):
            entries = [display(v) for v in value]
        else:
            entries = [display(value)]
        rows.append(f"| {key.capitalize()} | {'<br>'.join(entries)} |")
    return "\n".join(rows)


def render(book, relative, text, *, legacy=False):
    info = book.metadata.sci
    header = {"schema": 1, "notebook": str(relative), "kind": info.kind, "topic": info.topic,
              "text_sha256": sha(text.encode())}
    if info.kind == "results":
        header.update(plan=info.plan, revision=info.revision)
    if legacy:
        header["status"] = "legacy"
    if info.kind != "plan":
        # Capture outputs and code without copying large embedded images into YAML.
        header["cells_sha256"] = sha(compact(book.cells).encode())
    # One YAML flow value per field lets the OpenCode plugin verify the spec
    # with native JSON parsing, without another package or shell invocation.
    body = yaml.safe_dump(header, sort_keys=False, allow_unicode=True)
    if info.kind != "overview" and not legacy:
        body += "spec:\n"
        for key in (PLAN if info.kind == "plan" else RESULTS):
            value = info.spec[key]
            body += f"  {key}: {flow(value)}\n"
    body += "markdown: |2-\n" + "".join(f"  {line}\n" for line in text.rstrip().split("\n"))
    return body.encode()


def atomic_write(path, contents):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        handle.write(contents)
    try:
        if path.exists():
            temporary.chmod(path.stat().st_mode & 0o777)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def refresh_table(book):
    info = book.metadata.sci
    existing = [cell for cell in book.cells if cell.get("id") == "sci-spec"]
    if existing and (len(existing) != 1 or sha(existing[0].source.encode()) != info.get("table_sha256")):
        raise ValueError("Generated table was edited. Preserve edits in metadata.sci.spec before replacing it.")
    source = table(info.spec)
    if existing and existing[0].source == source:
        return
    book.cells = [cell for cell in book.cells if cell.get("id") != "sci-spec"]
    book.cells.append(nbformat.v4.new_markdown_cell(source, id="sci-spec"))
    info.table_sha256 = sha(source.encode())


def compare(spec, approved):
    issues = []
    for field, actual in spec["actual"].items():
        if compact(actual) != compact(approved[field]):
            issues.append(f"mismatch in {field}: planned {compact(approved[field])}, recorded {compact(actual)}")
    for name, criterion in approved["validation"].items():
        test = spec["validation"].get(name)
        if not test or not test["passed"]:
            issues.append(f"missing or failed validation: {name}")
        elif isinstance(criterion, dict):
            observed = test["evidence"]
            for key, limit in criterion.items():
                if key not in ("min", "max"):
                    continue
                if type(limit) not in (int, float) or type(observed) not in (int, float):
                    issues.append(f"{name} requires a numeric {key} and measured evidence")
                elif (key == "min" and observed < limit) or (key == "max" and observed > limit):
                    issues.append(f"{name}: measured {observed} outside approved {key} {limit}")
    unknown = set(spec["deliverables"]) - set(approved["deliverables"])
    if unknown:
        issues.append(f"unplanned deliverables: {', '.join(sorted(unknown))}")
    if spec["discrepancies"]:
        issues.append("reported discrepancies: " + compact(spec["discrepancies"]))
    return issues
