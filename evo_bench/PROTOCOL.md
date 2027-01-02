# Planned independent evaluation

1. Freeze a tagged EVO version, public development prompts, references,
   runtime versions and all language instructions. Record hashes.
2. Invite independent contributors to write additional tasks and expected
   results in a private, evaluator-controlled repository **not accessible to
   the model or language designers**. Keep the public development corpus
   separate. Collect contributor consent/license; review ambiguity, coverage
   and cross-language feasibility without exposing answers to generation.
3. For each task, require three or more independently reviewed explicit cases,
   including edge cases and negative controls. Validate reference solutions
   in each participating language. Exclude unsupported tasks only by a
   preregistered rule; publish eligibility and exclusions before the experiment.
4. Freeze the held-out corpus before evaluating. Provide the generation process
   only the task statement, starter (for repair tasks), interface and the
   selected versioned guide, no private cases, solutions or hashes leaking
   low-entropy expected outputs. Hold results accessible only to evaluator.
5. Predeclare model/provider/version, temperature and seed if supported,
   attempt limits, feedback format, input/output token budgets and execution
   timeout. Randomize paired task/language order using recorded seed; repeat
   each trial with identical budgets. Compare EVO quick/full as separate arms.
6. Run every generated candidate (all languages) in equivalent external
   isolation with CPU, memory, output, disk and wall-time caps, no network by
   default, no credentials or host file access. The local development runner
   does not provide this isolation. Do not execute real model outputs until
   isolation is provisioned and reviewed. Keep model API access outside runner.
7. Record first-attempt task success (all cases), eventual success, per-case
   outcomes, repair attempts, model/provider usage including context and
   repair tokens, elapsed time, cost and failures. Missing usage remains null.
   Count all assigned trials in the denominator, including failures and
   timeouts. Source token counts are separate from provider usage/cost.
8. Analyze paired differences, stratify by category and language, give sample
   sizes and uncertainty intervals. Publish method and negative results.
   A public corpus can be released after evaluation only under contributor
   agreement; use fresh held-out tasks before the next competitive trial.

The initial 100-task public set is preparation, not evidence that EVO saves
end-to-end AI cost or achieves higher first-attempt success.

0.19 adds an offline ledger for the public-corpus pilot: see README.md for
plan creation and record schema. It validates plan identity and attempt
sequence, but does not independently verify scores, provider usage, API
budgets or execution isolation. Private evaluator integration remains future
work. Preserve raw provider receipts and evaluator evidence separately with
appropriate privacy controls.

0.20 supplies an experimental rootless-Podman external evaluator and a first-attempt
OpenAI Responses adapter. Both still require real infrastructure validation.
Do not execute untrusted model candidates before the external security review;
see isolation/README.md and MODEL_PILOT.md.

0.21 implements resumable public-corpus campaigns and paired model reports.
See CAMPAIGNS.md. No real model trials or independent isolation certification
have occurred; held-out evaluator work remains pending.

0.22 provides optional guide arms and a matched same-model comparator.
Freeze the exact guide prompt text before generation; do not promote the
shorter guide until real model accuracy/repair/usage evidence supports it.
See CONTEXT.md.

0.23 supports frozen opt-in repair styles. Match initial prompts and all
other trial conditions; compare repair accuracy and actual usage before
changing defaults. See FEEDBACK.md.

0.33 adds evaluator-side private intake, hash freeze and single-task prompt
export plus a gate-protected isolated held-out CLI. See HELDOUT_033.md.
No actual independently authored tasks have been obtained; the workflow is
manual and tested with synthetic fixtures only. Do not mix the public campaign
with private held-out grades.
