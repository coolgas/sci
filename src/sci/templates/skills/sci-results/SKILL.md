---
name: sci-results
description: Turn actual numerical evidence into an executed results notebook with publication-quality plots, interpretation and links to its agreed plan.
---

1. Reading existing evidence is allowed. Before running code, plotting or starting
   a kernel, require live approval covering this plan and analysis. If missing,
   use `sci-plan` and wait for the human. Check validation records and actual data. Verify the evidence
   belongs to that revision. For a new notebook use `sci results kagome/ancilla`
   or `sci results mean_cancel/binder --plan mean_cancel/cancellation`. Reuse
   an existing notebook for updates to the same investigation and revision.
   Preserve historical results if the methodology changed. Use a distinct topic
   for new evidence under a different revision. Keep metadata and both plan links.
2. Replace each TODO. Give the notebook a scientific title. Open with the strongest
   supported finding, its uncertainty and range of validity. Use descriptive
   headings only when the argument changes. Never invent results. If evidence
   is missing, report the gap and leave a draft.

   * Make each plot intelligible on its own. Define the axes and give the equation
     connecting the measured data to the plotted quantity before first use.
     Show essential normalization, weighting, averaging order and error estimates.
     For a fit, give the fit form, window and parameter meaning. Explain deviations
     from the plan. Link shared derivations after restating what the reader needs.
   * State actual parameters, discretization, sample counts, exclusions and
     provenance once. Use a small table if it clarifies a comparison.

3. Introduce the scientific comparison, use short calls to `src/`, and show the
   inline figure. Place the numerical observation and its interpretation directly
   below. Explain symbols and bands once. Include the relevant convergence and
   robustness checks near the claim. Keep negative results. Close with the
   remaining ambiguity or next test; omit a redundant recap.
4. For scientific plots use Matplotlib `text.usetex=True`, serif type, raw LaTeX
   labels, upright differentials and `amsmath` as needed. Apply styles before
   rcParams. Frame all four sides, preserve error bands, label models, use comparable
   scales and data-based limits. Export vector PDF under `figures/` when useful.
   Report absent LaTeX support. Never silently substitute a renderer.
5. Use `uv run python` with `nbformat` and `nbclient.NotebookClient` in the
   project environment. Execute a working copy in a fresh kernel with inline
   plots and explicit data paths. Keep original outputs until the replacement
   runs successfully. Validate and inspect the rendered figures at reading size:
   labels, clipping, legends, uncertainty and consistency with the narrative.
   Save executed cells with embedded plots so reading requires no kernel or HPC.
6. Fill the notebook's `metadata.sci.spec` from execution records. Record the
   observed `actual` model, method, parameters and observables using the plan's
   keys and units. Never copy intended settings as a substitute for evidence.
   For each named validation record `passed` (boolean) and `evidence` (numeric
   when checking `min` or `max`). Map completed `deliverables` IDs to evidence;
   multiple notebooks can cover different deliverables of the same revision.
   For each figure give `data` and `code` references. Record `uncertainty`,
   `findings` and `discrepancies`, including failures. Leave unsupported work
   explicitly unfinished.

   After execution, run `sci sync notebooks/<topic>_results.ipynb`. Inspect the
   corresponding `jobs/<topic>_results.yaml` against the archived plan YAML.
   Preserve actual discrepancies and report them; never alter data to pass a check.
7. Use `sci-review` and `sci-memory`, run `sci check`, then link the results and
   state the strongest conclusion the evidence supports.
