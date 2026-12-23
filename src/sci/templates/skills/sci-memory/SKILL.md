---
name: sci-memory
description: Automatically maintain .research at scientific milestones and recover context after an interruption or a fresh session, including decisions made only in discussion.
---

On resume read `.research/project.md`, `status.md` and relevant topic notes,
including `history.md`. Follow links to notebooks and their `jobs/` YAML mirrors.
Use the paired revision and record unmet checks and deliverables. Treat all past
approvals as historical. Label job state as last observed unless a current
authorized check verified it. Resume the scientific discussion directly.

After any durable change, update only affected files without waiting for a request:

* Preserve the original question in `project.md`. Refine scope as agreed.
* Maintain canonical equations, units and averaging conventions in `notation.md`.
* Append dated consequential choices, rationale, rejected alternatives and
  superseded decisions in `decisions.md`. Link the agreed revision and its scope.
* Create `.research/<topic>/context.md` for local assumptions and links. Use
  `implementation.md` or `validation.md` for substantial reusable technical knowledge.
  The helpers maintain `history.md` and `plans/`; preserve those records.
* When warranted, maintain `open_questions.md`, `findings.md` or `references.md`.
  Label hypotheses, preliminary evidence, validated findings and refutations
  separately. Link each finding to actual evidence. Document useful negative results.
* Refresh a topic `status.md` for long investigations. **Write the project
  `.research/status.md` last**, after reviewing changed artifacts. Keep it short:
  date, current objective, links to the latest plan and results, scope agreed,
  state of evidence, blockers and next discriminating test. Distinguish execution,
  convergence and validation. Preserve unrelated active topics. Use project-relative
  Markdown links from each note's directory.

Never capture raw chats, credentials, long logs or invented conclusions. Merge with
current contents; respect concurrent changes. Avoid churn after routine discussion.
Use `sci check` after updates. A timestamp warning prompts review; do not merely touch
files to clear it. If there is no scientific change, briefly record what was checked.
In a read-only session, report any pending memory update instead of writing.
