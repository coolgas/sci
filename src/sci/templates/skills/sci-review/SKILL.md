---
name: sci-review
description: Audit a scientific claim, challenge interpretation, check convergence, or review a results notebook against the agreed plan and source evidence.
---

Start with a read-only review. Require live approval of this plan and scope before
running any independent calculation, diagnostic or remote check. If missing,
present the proposed checks through `sci-plan` and wait for the human.

Read the `jobs/` counterpart of each notebook. Use the archived plan YAML matching
the results revision. Check actual settings against independent logs, coverage of
the agreed deliverables across results, validation evidence and deviations.
`sci check` detects structural mismatches; reconcile scientific meaning separately.

Trace each main claim to a rendered figure or table, the reduction code, original
data and agreed definition. Verify units, signs, sample selection, error estimates,
data completeness and convergence separately. Test a limiting case or independent
reduction when useful and authorized. Check for correlated errors, tuning on the
evaluation data, finite-size effects, and inconsistent conventions across figures.

Read the notebook once with code hidden. Can you derive the plan's prediction
and reconstruct each plotted quantity and error bar from the stated equations?
Flag undefined symbols, implicit approximations and jumps in the algebra. Check
equations against the implementation and verify that displayed math fits at
reading width. When editing, restore missing reasoning before trimming repeated
prose, redundant headings and duplicated captions. Preserve scientific caveats.

Identify the strongest competing explanation and which test can distinguish it.
State whether each conclusion is supported, preliminary, contradicted or unresolved.
Explain missing evidence. Report discrepancies with notebook sections and concrete
examples. Never claim checks you did not perform.

If edits are allowed, use `sci-memory` to record changed confidence, failures and
open questions. Preserve earlier reasoning and explicitly supersede affected claims.
If asked for a read-only review, deliver findings without changing files.
