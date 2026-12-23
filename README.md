# sci · Notebook-first scientific research

**English** · [简体中文](README.zh-CN.md)

`sci` turns a research question into a Jupyter workspace for
[OpenCode](https://opencode.ai/docs/) or [Codex](https://developers.openai.com/codex/).
You discuss the science with the agent, review a **plan notebook**,
and authorize the calculations. The agent implements the methods, checks the
results and prepares a **results notebook** with equations, figures and interpretation.

## Install

You need Git, [uv](https://docs.astral.sh/uv/getting-started/installation/),
Python 3.11 or later, and either OpenCode V2 or local Codex with a model configured.
To generate the default plots, install a working LaTeX distribution. To read saved
notebooks, use a Jupyter-compatible viewer such as JupyterLab or VS Code.

```sh
uv tool install --python 3.11 'git+https://github.com/coolgas/sci.git'
sci init --help
```

If your shell cannot find `sci`, run `uv tool update-shell` and open a new terminal.
Access to the GitHub repository is required.

## Start a project

From the directory where you want to keep the project, run:

```sh
sci init -n spin-glasses -d "How does positional disorder affect ordering in a Rydberg array?"
```

This creates **`./spin-glasses/`** under the current directory, records your
question in `.research/project.md`, initializes Git and a local Python environment,
and opens OpenCode by default. Existing directories are never overwritten. Setup
may download packages. Your agent uses your existing model, billing and permission
settings. Initialization submits no research jobs.

| Option | Meaning |
| --- | --- |
| `-n`, `--name` | New folder name. If omitted, `sci` derives it from the description. |
| `-d`, `--description` | Research question. You can also provide it as a positional argument or wait for the prompt. |
| `--agent` | Choose `opencode` (default) or `codex`. |
| `--no-open` | Create the workspace without launching the agent. |
| `--no-sync` | Defer Python package installation. Run `uv sync` in the project before analysis. |

**For everyday work, `sci init` is the only CLI command you need.** The notebook
folder starts empty. Continue in conversation, for example:

| Stage | What you might say |
| --- | --- |
| Discuss | “Which observable could distinguish a finite-size effect from a phase transition?” |
| Plan | “Write up the derivation and propose a small local benchmark. Include the convergence criteria.” |
| Review | “Keep the boundary conditions fixed. Update the plan and show me the revised scope.” |
| Interpret | “Could the apparent crossing be a sampling artifact? Show the uncertainties.” |

To resume later, reopen the project folder in your agent. The agent reads the
notebooks and `.research/` notes, so you can continue with a different model
or session. Only information saved to the project carries over.

### Start with Codex

```sh
sci init --agent codex -n spin-chain -d "How does chain length affect the excitation gap?"
```

This opens the interactive Codex CLI in the new folder. For the desktop app,
add `--no-open` and open the new folder as the project root. Codex reads
`AGENTS.md` and discovers the six [project skills](https://developers.openai.com/codex/skills/)
under `.agents/skills/`.

Use a trusted project and make sure Codex can find `sci` on its `PATH`.
Review and trust the [hooks](https://developers.openai.com/codex/hooks/) in
`.codex/hooks.json` using `/hooks` in the CLI or **Settings → Hooks** in the app.
Restart the session after enabling them and try `$sci-discuss` to begin.
Keep calculations paused if any hook is missing, disabled or failing.

## Upgrade an existing folder (optional)

Installing a newer `sci` leaves your project folders unchanged. To get the
upgrade command from GitHub, run `uv tool install --reinstall --python 3.11
'git+https://github.com/coolgas/sci.git'`. Choose each project separately.
In a terminal at the **project root**, preview the changes:

```sh
sci upgrade
sci upgrade --diff
```

Both commands are read-only. Stop here to keep your current setup. To proceed,
save open files and pause editing and agent activity. Then run:

```sh
sci upgrade --apply
```

Upgrades detect the agents configured in the workspace. To add Codex to an
OpenCode project, preview `sci upgrade --agent codex --diff` from the project
root. After review, run `sci upgrade --agent codex --apply`.
You can also use `--agent codex` with `--adopt`.

For an existing folder created **outside `sci`**, opt in separately:

```sh
sci upgrade ./existing-study --adopt -d "How does disorder affect ordering?"
```

After reviewing, repeat that command with `--apply`. Omit `-d` if the folder
already has `.research/project.md`. Adoption adds the workspace structure
in place. It does not move files, initialize Git, install packages or run jobs.
Use a trusted folder: project plugins load automatically in OpenCode.

- `CREATE` and `MKDIR` add missing files and directories. `UPDATE` replaces
  only byte-identical copies of known earlier `sci` templates. `--diff` shows
  the proposed templates, including differences from customized files.
- `REVIEW` means a manual decision is needed (exit code `2`). With `--apply`,
  safe changes still go ahead. Customized files and existing YAML are preserved.
  Review any local plugin changes and merge needed dependencies before computing.
- The upgrade leaves notebooks, source, data and existing research notes intact.
  It rebuilds reproducible missing YAML and marks older records without a
  specification as `legacy`. Ask the agent to complete and sync a legacy plan
  before fresh review. Historical results keep their original revision.
  Unrecognized notebooks are reported for manual review.
- Before writing, `sci` saves replaced files under the printed
  `.sci-backups/upgrade-…/before/` path and lists changes in `changes.json`.
  On error it attempts rollback. For manual recovery, compare current files
  with the recorded hashes before restoring originals or removing additions.
  This backup covers the upgrade only. Keep your usual research backups.

Run `sci check` after upgrading and review any outstanding items. Use `/reload`
in OpenCode or [review the hooks and restart Codex](#start-with-codex).
Obtain fresh approval before any jobs.

## Review before execution

1. Discuss the plan notebook and review its **Execution specification** table.
   The agent generates this table and the matching `jobs/` YAML from the same
   structured fields. Even a small pilot, diagnostic or results notebook
   execution needs review before it starts.
2. OpenCode calls `sci_review_plan`. Codex runs `sci review TOPIC` from the project
   root without starting a kernel. The same `Approve XXXXXXXX` line appears
   **below the plan title** and in the chat alongside the proposed work, limits
   and destination (`local` or `local+remote`). If the notebook is already open,
   refresh it from disk, taking care to preserve any unsaved edits. Read the
   notebook and request revisions as needed.
3. To approve both files and authorize the proposed work, send the exact reply
   shown for this review as a separate message in that session, for example
   `Approve 8a2f603e`. Use your own code. General assent and `sci align` cannot
   unlock a session.
4. Reply `Pause jobs` to lock new launches. Already running jobs are unaffected.
   A new review, change to either plan file, new session, Codex resume or
   OpenCode plugin reload requires fresh approval.
   The notebook shows the last issued code. Only a pending request in the issuing
   session accepts it. Each new review replaces the previous line.

> **Sharing a project:** A colleague can read a results notebook with its saved
> figures without rerunning the calculation. A new session needs its own approval.
> Before sharing, review notebook outputs, `.research/`, `jobs/` and data files
> for confidential material. Each YAML mirror also contains the notebook's Markdown.

<details>
<summary>What the approval checks cover and where their limits are</summary>

The `sci-approval` OpenCode V2 plugin keeps one grant per session in memory. It
checks both files' full SHA-256 digests and file versions at approval and before
guarded permission decisions. While locked, it denies general shell commands,
Code Mode, subagents and other unrecognized actions. Discussion, research edits,
reference lookup, `sci plan TOPIC`, `sci sync notebooks/PATH.ipynb` and `sci check` remain available. Use the edit
tools to write plan Markdown cells before approval. The hook never relaxes stricter
permissions. If the plugin is unavailable the workflow instructs the agent to stop.

Codex runs `sci codex-hook` on `SessionStart`, `UserPromptSubmit`, `PreToolUse`
and `SessionEnd`. It stores session state locally outside the repository.
The prompt hook handles approval and pause replies. Before supported tool calls,
the hook checks the reviewed files and restricts commands to preparation while locked.
Codex supplies `CODEX_THREAD_ID` to associate `sci review` with the active session.

Neither workflow provides a security sandbox. These checks cannot verify that
the human read the notebook, authenticate API clients, govern external terminals or
inspect work started indirectly by approved code. The local-only check blocks
common remote commands. Exact scope, destination and resource limits still require
agent compliance. Keep the execution specification in the notebook itself.
Linked files are outside the digest.

</details>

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
.opencode/                               OpenCode skills and plugins
.agents/skills/                          Codex skills
.codex/hooks.json                        Codex approval and memory hooks
AGENTS.md                                instructions for the research workflow
```

The templates open with a question or finding and offer three adaptable sections.
Plans derive a testable prediction from the governing equations. Results explain
how the measurements produce the plotted quantities and their uncertainties.
The review skill asks whether the argument still works with the code hidden.
Keep necessary derivations; shorten repetition and move routine details to `src/`.

At each milestone the agent updates `.research/` with decisions, evidence, open
questions and the next step. A local hook checks timestamps and reminds the
agent when the notes may be stale. The reminder does not read chat transcripts,
start jobs or call another model. Decisions made only in conversation can be missed.

## How the notebook and YAML stay aligned

Each notebook has a machine-readable counterpart under `jobs/` with the same
relative path and filename stem. One plan can support several results notebooks.
The agent runs the following commands on your behalf.

<details>
<summary>Agent commands, example specification and consistency checks</summary>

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

The review request uses `target` and `scope` exactly as specified. After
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

`sci check` flags stale status, malformed notebooks, missing revisions, draft text,
unexecuted results cells, errors and missing inline images. These checks cannot
establish scientific correctness or detect all deletions.

</details>

## Troubleshooting and development

- **Environment setup failed:** The workspace and discussion remain available.
  Retry `uv sync` in the project before executing analysis.
- If **review is unavailable**, check the OpenCode V2 project plugins or
  [Codex hook setup](#start-with-codex). Let Codex run `sci review` in its own
  session. Keep computation paused until the approval gate is available.
- **Existing projects:** Run `sci upgrade` from the project root to preview
  missing components or local differences. The command never searches parent folders.

To develop `sci` from source, use a local checkout. The plugin tests use Node.js
22 or later. The commands below assume a POSIX shell and a fresh tool installation.

```sh
git clone https://github.com/coolgas/sci.git
cd sci
uv tool install --python 3.11 .
uv run python -m unittest discover -s tests
node tests/test_hook.mjs
node tests/test_approval.mjs
python3 tests/smoke.py "$(mktemp -d)"
```

The last test uses the installed `sci`, runs a Jupyter kernel in a test project,
and leaves its notebook and figure available for inspection.
