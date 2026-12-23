# sci

Start a scientific project with a question. Read the plan, agree on the work in
conversation, and return to a results notebook with the figures already rendered.

```sh
sci init --name spin-glasses --description "Investigate how positional disorder changes ordering in a Rydberg array"
```

Use `-n` and `-d` for short. This creates `./spin-glasses/` **under your current
directory**, saves the description in `.research/project.md` inside that folder,
initializes Git and a local Python environment,
and opens OpenCode with a prompt to discuss the question. It leaves `notebooks/`
empty until you ask to formulate a plan. No remote jobs, model changes or global
OpenCode settings are configured. The first conversation uses the configured
OpenCode model and its normal billing and permission settings.

For example:

> Let's work through which observable would distinguish the two mechanisms.  
> Write the proposal up as a plan notebook.  
> Propose a local run of just the small-system checks and plot the results.  
> Approve 8a2f603e  
> Could finite-size effects explain that crossing?

Reopen the folder in OpenCode to continue in any session. The project instructions
direct the agent to read `.research/` and the relevant notebooks. This also works
when changing models. A new session only knows what was saved.

## Review before execution

1. Discuss the plan notebook and review its **Execution specification** table.
   The agent generates this table and the matching `jobs/` YAML from the same
   structured fields. Even a small pilot, diagnostic or results notebook
   execution needs review before it starts.
2. The agent calls `sci_review_plan`. The same `Approve XXXXXXXX` line appears
   **below the plan title** and in the chat alongside the proposed work, limits
   and destination (`local` or `local+remote`). If the notebook is already open,
   refresh it from disk, taking care to preserve any unsaved edits. Read the
   notebook and request revisions as needed.
3. To agree with the notebook and its YAML mirror and authorize that scope, reply in OpenCode with
   the exact `Approve XXXXXXXX` line shown for this review. The example above is
   illustrative. General assent and `sci align` cannot unlock a session.
4. Reply `Pause jobs` to lock new launches. Already running jobs are unaffected.
   A new review, plan change, new session or plugin reload requires fresh approval.
   The notebook shows the last issued code. Only a pending request in the issuing
   session accepts it. Each new review replaces the previous line.

The `sci-approval` OpenCode V2 plugin keeps one grant per session in memory. It
checks both files' full SHA-256 digests and file versions at approval and before
guarded permission decisions. While locked, it denies general shell commands,
Code Mode, subagents and other unrecognized actions. Discussion, research edits,
reference lookup, `sci plan TOPIC`, `sci sync notebooks/PATH.ipynb` and `sci check` remain available. Use the edit
tools to write plan Markdown cells before approval. The hook never relaxes stricter
permissions. If the plugin is unavailable the workflow instructs the agent to stop.

This is a workflow guard inside OpenCode. It cannot verify that the human read
the notebook, authenticate arbitrary API clients, govern external terminals or
inspect work started indirectly by approved code. The local-only check blocks
common remote commands; exact scope, destination and resource limits still require
agent compliance. Keep the execution specification in the notebook itself.
Linked files are outside the digest. Keep project plugins enabled and trusted.

## Layout and memory

The notebook is the human-facing scientific record. Source, evidence and agent notes
share a topic path, e.g. `kagome/ancilla`:

```text
notebooks/kagome/ancilla_plan.ipynb      mathematical proposal
notebooks/kagome/ancilla_results.ipynb   findings and executed plots
jobs/kagome/ancilla_plan.yaml            scientific specification and execution scope
jobs/kagome/ancilla_results.yaml         recorded settings, checks, evidence and findings
src/kagome/ancilla/                      importable Python code
data/         figures/         papers/   evidence, exports and literature
.research/                               question, notation, decisions, current status
.research/kagome/ancilla/                topic notes, linked history and plan revisions
.opencode/                               six skills, approval gate and memory reminder
AGENTS.md                                instructions for the research workflow
```

The templates open with a question or finding and offer three adaptable sections.
Plans derive a testable prediction from the governing equations. Results explain
how the measurements produce the plotted quantities and their uncertainties.
The review skill asks whether the argument still works with the code hidden.
Keep necessary derivations; shorten repetition and move routine details to `src/`.

### Machine-readable notebook mirrors

`sci plan TOPIC` and `sci results TOPIC [--plan PARENT]` create the notebook
and its YAML draft together. The agent edits the notebook narrative and
`metadata.sci.spec`, then runs `sci sync notebooks/<topic>_plan.ipynb` or the
corresponding results path. Sync renders the YAML and the plan table without a
kernel. Use the same command for `notebooks/overview.ipynb` to mirror its narrative.
Unrelated changes to existing YAML block sync; preserve the edited file, reconcile
changes in the notebook, then move the independent copy aside. Never edit the
generated table, digests or review code by hand.

The YAML includes the notebook's Markdown and structured fields. For example:

```yaml
spec:
  objective: "Test the exact small-system limit"
  model: {"lattice": "square", "boundary": "periodic"}
  method: {"solver": "exact diagonalization"}
  parameters: {"L": [2, 4], "samples": 100}
  observables: {"energy": "ground state energy per site"}
  constraints: ["No truncation"]
  validation: {"residual": {"max": 1.0e-10}}
  deliverables: {"scan": "energy per site versus field"}
  execution: {"target": "local", "scope": "Small-system benchmark only"}
```

The agent copies `target` and `scope` exactly into the review request. After
approval `sci align TOPIC --scope "..."` archives both scientific Markdown and
YAML under `.research/<topic>/plans/` with a shared revision. The review code
is excluded from that revision. The live grant covers the complete saved files.
The agent must verify human agreement and authorization. A saved revision by itself
cannot establish consent.

The research skill directs implementations to load the reviewed `spec` using
`yaml.safe_load` and verify the staged YAML against the archive. Results record
`actual` model, method, parameters and observables, named validation outcomes
(`passed`, `evidence`), completed deliverables, figures with code and data sources,
uncertainty, findings and discrepancies. `sci check` compares recorded values
against that exact revision, including numeric `min` and `max` limits. Each
result records the full settings and validation criteria; multiple results
may split the deliverables. Coverage is checked once results exist. These
checks rely on the recorded evidence. They cannot prove that arbitrary code
used those inputs or that the prose and implementation are mathematically equivalent.

The agent maintains scientific memory at milestones, including decisions from
conversation. The local OpenCode V2 hook checks timestamps in `src/`, `notebooks/`, `jobs/`
and topic histories before model calls. It reminds the agent to review stale notes
without reading conversation transcripts, spawning jobs or calling another model.
`sci check` flags stale status, malformed notebooks, missing revisions, draft text,
unexecuted results cells, errors and missing inline images. These checks cannot
establish scientific correctness, detect all deletions or guarantee the agent
captured a conversation-only decision. There is no background writer.

## Installation and development

Requires Git, uv, Python 3.11+ and OpenCode V2. The first environment sync may
download Python packages. If it fails, the project and discussion remain available;
the agent should retry `uv sync` before executing analysis. Scientific plots assume
a working LaTeX installation.

```sh
uv tool install --python 3.11 .
```

Choose a local working directory before starting. `--name` accepts a single folder
name. Without it, the name is derived from the description. `sci init` also accepts
a positional description or prompts for one. Existing directories are never reused.
`--no-open` skips the interactive
session; `--no-sync` defers installation of the scientific environment.
Skills and plugins are copied at initialization. Existing workspaces keep their
old copies. The new CLI requires paired files; pre-mirror workspaces need an
explicit migration and fresh review before using this workflow.

```sh
uv run python -m unittest discover -s tests
node tests/test_hook.mjs
node tests/test_approval.mjs
python3 tests/smoke.py "$(mktemp -d)"
```

The last test uses the installed `sci`, runs a Jupyter kernel in a test project,
and leaves its notebook and figure available for inspection.
