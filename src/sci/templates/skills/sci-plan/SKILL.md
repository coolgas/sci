---
name: sci-plan
description: Formulate a conversation into a mathematical plan notebook, revise an existing plan, or record explicit human agreement and its scope.
---

1. Find the closest existing topic. For a new one, run `sci plan kagome/ancilla`
   with the chosen topic. The helper creates a Markdown-only notebook, its matching
   `jobs/kagome/ancilla_plan.yaml`, Python package and a linked history entry.
   For revisions, read both files, decisions and previously approved pair first.
2. Use the project edit tools to replace every TODO in the notebook JSON.
   While locked, do not run Python or a notebook kernel. Preserve `metadata.sci`,
   existing evidence and links. Use Markdown cells only; place
   illustrations under `figures/` and link relatively. Keep the narrative self-contained.
3. Give the plan a title specific to the question. Open with the physical puzzle.
   Rename or merge template headings to fit the argument. Cite verified sources
   at the point of use. Distinguish predictions from data and preserve open choices.

   * Write the governing equations with units, conventions and boundary or initial
     conditions where relevant. Define symbols where they enter.
   * Derive the prediction from the model. Include intermediate steps wherever a
     sign, factor, average, limit or assumption affects the answer. Mark the first
     approximate step and justify its regime. Check a simple limit if available.
   * Use `$...$` for short expressions and `$$...$$` for central equations. Break
     long derivations with `\begin{aligned}...\end{aligned}` inside a display.
     Explain in one sentence what the result predicts physically.
   * End with a discriminating test: controls, uncertainty, convergence criteria
     and outcomes that would challenge the hypothesis. Cut repetition first.
     Check that a reader could reconstruct the prediction from the notebook alone.

4. Fill `metadata.sci.spec` in the notebook. Keep the template's top-level keys.
   Use `objective` for the question, `model` and `method` for equations, assumptions
   and algorithms, `parameters` for typed values and grids, `observables` for
   definitions, and `constraints` for protected choices. Give `validation` named
   criteria, using `{"max": 1e-10}` or `{"min": 100}` for numeric limits. Map
   stable `deliverables` IDs to expected evidence. Include the machine(s), jobs,
   resource limits and exclusions in `execution.scope` and specify `execution.target`.
   Use meaningful field names and brief values. No secrets or shell code.

   Run `sci sync notebooks/kagome/ancilla_plan.ipynb` with the chosen path. Read
   back the generated table and `jobs/kagome/ancilla_plan.yaml`. Compare every
   scientific choice to the narrative, including signs, averaging order and units.
   Resolve inconsistencies in the notebook; sync again. Keep the table concise
   and avoid repeating its values in prose. Never manually edit the table or YAML.
   Run `sci check` and resolve placeholders. If the human only wants a discussion
   or draft, link it and stop. Record open questions with `sci-memory`.
5. Before any computation, request review in the current agent. In Codex,
   run `sci review TOPIC` alone from the project root. In OpenCode, call
   `sci_review_plan` with the plan topic, `local` or `local+remote`, and the
   exact scope from the synced YAML. The selected review tool writes
   the exact reply in a Markdown cell below the title. Never insert or change it
   manually. If saving fails, stop and resolve the issue before review. Show the human
   a clickable notebook link, revision, key scientific choices, changes since
   prior review, exact scope and the generated `Approve XXXXXXXX` reply. End
   the turn. Accept corrections, update the notebook and request a fresh review.
   Only the user's separate matching reply can authorize the session. If the notebook
   was open, remind the reader to refresh it after saving their own edits. If the tool
   is missing or the live approval is absent, stay locked.
6. Once the approval hook confirms agreement, record the reviewed scope once
   with `sci align kagome/ancilla --scope "..."` and note the revision and
   rationale in `.research/decisions.md`. This archives Markdown and YAML for
   provenance. Keep the original snapshot. Continue with `sci-research` only
   within the approved scope. Repeat review for any new or revised plan or
   expanded scope, even if the old snapshot still exists.
