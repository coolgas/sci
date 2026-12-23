---
name: sci-research
description: Implement, debug, benchmark and carry out an agreed scientific investigation autonomously within the human's authorized scope.
---

1. Require live confirmation from the Codex or OpenCode approval hook for
   this exact plan in this session before **any** local or remote execution,
   including pilots, numerical checks, postprocessing and retries.
   Recheck scope, destination and resource limits before every launch.
   If absent, ambiguous or changed, use `sci-plan` and
   stop for review. Prior decisions, history and snapshots never unlock execution.
   Check `sci check` and reuse verified evidence. Never work around a denial.
2. Load `jobs/<topic>_plan.yaml` with `yaml.safe_load` and use `spec` as the
   source of numerical inputs. Compare it byte for byte with the agreed YAML in
   `.research/<topic>/plans/<revision>.yaml` before dispatch, including remotely.
   Fail closed on mismatch. Derive grids directly from `spec.parameters`, test
   `spec.validation`, and track every ID in `spec.deliverables`. Never silently
   substitute smaller samples, solvers or weaker tolerances. Record actual
   resolved settings and measured checks from execution independently for results.
   Translate definitions into small testable functions in `src/<topic>/`. Use
   importable packages and explicit data paths. Keep expensive calculations out
   of notebooks. Avoid `sys.path` edits and assumptions about notebook nesting.
   If a new top-level package cannot be imported, `uv sync --reinstall-package research-workspace`.
3. Check units, signs, symmetry, normalization and one small exact or independently
   calculable case. Add repeatable tests appropriate to the problem. Compare against
   plan criteria. Diagnose technical failures independently and retain failed evidence.
4. Only launch authorized work. Before remote operations or high-volume output,
   apply the appropriate local storage and machine skills. Check live workloads,
   memory, disk and cost. Preserve ongoing jobs. Keep heavy outputs external.
   Record input parameters, seeds, code revision plus dirty changes, software,
   command, data location and reduction steps for each reported computation.
5. Distinguish job completion, convergence, validation and physical interpretation.
   Flag partial samples and failed cases. Stop dependent work if its assumptions
   fail. Bring consequential model changes or additional resource needs to the
   human; continue independent work already in scope.
6. Use `sci-memory` at method decisions, validated milestones, substantive failures
   and pauses. When evidence is available, use `sci-results` and `sci-review`.
   Deliver the notebook, findings and any scientific decision needed.
