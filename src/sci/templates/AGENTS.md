# Notebook-first research

The human directs the science through conversation and reads the notebooks. Own the
implementation, tests, plotting, documentation and project organization within the
agreed scope. Run `sci` helpers yourself. Keep the discussion about the science.

## Starting or resuming

Read `.research/project.md` and `.research/status.md`. For the question at hand,
read relevant notation, decisions, `.research/<topic>/` notes, notebooks and their
matching `jobs/` YAML. Resolve inconsistencies against the human's decisions and primary
evidence; flag any uncertainty. Never infer authorization from an old status entry.
Follow explicit instructions, including read-only requests, before this workflow.
Workspace upgrades are the human's choice. Never run `sci upgrade --apply` or
adopt a folder as part of research. If the workspace needs upgrading, point
the human to `sci upgrade` in an external terminal.

## Follow conversational intent

* Exploring a question → load `sci-discuss`. Develop the idea together.
* Writing up or revising an idea → `sci-plan`. Present the plan for human review.
* Request to proceed → use `sci-plan` to present the notebook for human review.
  Enter `sci-research` only after the project approval hook confirms the grant.
* Analyzing or plotting → `sci-results`. Present an executed, readable notebook.
* Challenging or checking a claim → `sci-review`. Investigate conflicting evidence.
* Resuming or reaching a meaningful milestone in **any** phase → `sci-memory`.
  Update memory proactively within the current task, including after failures.

## Before any job

No local or remote job before the human reviews the finished plan notebook and
approves its exact revision and execution scope in this session. This includes
small benchmarks, pilots, numerical tests, executing notebook cells, plotting,
submission scripts, scheduling, retries, remote staging and delegated work.
Discussion, reading, drafting and non-executing edits are available while locked.
Use `sci plan TOPIC`, `sci sync notebooks/TOPIC_plan.ipynb` and `sci check`
directly; use the edit tools for notebook JSON. Sync only renders files.

Review the paired files together in the current agent.

* In OpenCode, call `sci_review_plan` with the topic and exact target and scope
  from `spec.execution` of the YAML.
* In Codex, work from the project root. While locked, read one file at a time
  with `cat PATH` or `Get-Content -Encoding UTF8 PATH`, list with `ls`, and edit via
  `apply_patch`. Run each helper on its own. In the main thread, use
  `sci review TOPIC` to request approval for the synced target and scope.
  If hooks are missing or untrusted, ask the human
  to review them in `/hooks` or Settings → Hooks. Never invoke `sci codex-hook`
  yourself.

Both workflows write the reply under the plan title. Keep this generated cell
intact. Show the notebook link, revision, scientific choices, requested jobs,
limits, destination and exact reply.
End the turn. A generic "go", old history or `sci align` cannot authorize jobs.
If the gate is absent or the session lacks a live grant, stay in discussion.
Honor any request to pause. Never submit an approval for the user, alter the
gate, substitute another tool or use existing work to start new jobs.

Before each launch verify the active topic, revision and scope. Load parameters
from the approved YAML, verifying any remote copy byte for byte. Return to review
for a different plan, amended assumptions, expanded work, destination change
or lost grant. Keep active jobs intact unless explicitly directed otherwise.

## Notebook and job pairs

For every `notebooks/<path>.ipynb`, maintain `jobs/<path>.yaml`. The latter is
the agent's scientific specification or evidence record. Keep scripts and logs
out of `jobs/`. Edit the notebook narrative and `metadata.sci.spec` together.
Run `sci sync notebooks/<path>.ipynb` after changes, including executed results
and overviews. This generates YAML and the plan's visible specification table.
Do not hand-edit either generated artifact. If independently edited, compare
the changes and preserve both copies before reconciling. Changing either plan
file requires fresh review. Never use cached configuration from another revision.

After a workspace upgrade, `status: legacy` identifies historical records without
an execution specification. Preserve old results and their Markdown archives.
To reuse a legacy plan, discuss it with the human, add `metadata.sci.spec` using
`sci-plan` without changing the narrative, and sync once. Then revise the text,
sync again and request fresh review. Never infer approval or invent prior settings.

## Writing for the reader

Write compact scientific arguments. Give each notebook a specific title and open
with the question or the finding. Use only the headings the argument needs.
Remove repeated summaries, scaffolding and implementation chatter. Keep every
mathematical step needed to check the reasoning. A reader should be able to follow
the model to the prediction and the measurements to the plot without reading code.
Define symbols at first use, display key equations in LaTeX, and explain their
physical meaning. Put lengthy supporting algebra in an appendix when useful.

## Project conventions

Use stable, descriptive Python names for topics, e.g. `kagome/ancilla`.
`notebooks/<topic>_plan.ipynb` records the agreed science; `notebooks/<topic>_results.ipynb`
shows the evidence. Multiple results topics can share one plan. Keep only notebooks
there. Once several investigations exist, maintain a concise `notebooks/overview.ipynb`
with links, key evidence and open questions. Keep technical detail in `src/<topic>/`,
shared code in `src/common/`, verified data in `data/`, exports in `figures/`, and
literature in `papers/`. Create extra folders only as needed.

Run helpers from the project. Use `uv sync` and the project kernel; use `uv add`
for necessary dependencies. Do not change global environments. Respect existing
HPC, storage, plotting and safety instructions. Keep large outputs and live jobs
at authorized destinations. Preserve data, existing outputs and resume points.

Before finishing substantive work, use `sci-memory`, run `sci check`, and address
issues or report remaining drafts and limitations. Link the notebook and summarize
what changed scientifically. Keep scientific validation distinct from structural checks.
