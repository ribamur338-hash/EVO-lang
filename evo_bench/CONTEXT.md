# EVO 0.22 — generation context experiments

Four explicit guide arms: quick (the existing default), compact (source
generation reference, no CLI tutorial), adaptive (fixed public category
sections of compact), full (complete language guide). The adaptive selector
uses only the public category, never source references, tests, expected
values or task-specific solution hints. It intentionally omits some general
language topics; it is experimental, not a complete specification. Repair
tasks receive all compact sections. The compiler and full guide remain the
authority. No runtime syntax changed; the corpus remains dev-0.19.

    python evo.py guide --style compact
    python -m evo_bench.runner prompt size evo --guide-style adaptive
    python -m evo_bench.context --out evo_prompt_context_results.json

The offline benchmark counts complete rendered prompt text with tiktoken
o200k_base and cl100k_base, including task, starter and language guide,
but not provider chat framing, reasoning, caching, network costs or
repair turns. It is not provider usage. Counts are over the same 100
public tasks, and the reference-source counts are separate.

| o200k_base | Total prompt tokens |
|---|---:|
| Python (no guide) | 7252 |
| EVO (no guide, control only) | 7458 |
| EVO quick | 141258 |
| EVO compact | 95358 |
| EVO adaptive | 74283 |
| EVO full | 756458 |

Compact guide alone: 876 vs 1335 quick tokens (-34.4%). Across 100
complete EVO prompts, compact lowers context by 32.5%, adaptive by 47.4%.
Under cl100k_base, complete quick/compact/adaptive totals are
140356/94856/73991. No claim that these forms preserve model accuracy;
the tests demonstrate rendering, frozen plan identity, category selection
and selected executable examples, not model comprehension.
Even adaptive has far more text input tokens than Python without teaching
context. A language model unfamiliar with EVO may need this reference;
short source code alone does not demonstrate lower total generation cost.

## Guide-arm evaluation

Freeze both language controls with the same model/provider snapshot,
settings, task set, seed/repeats, evaluator image, attempt and output caps:

    python -m evo_bench.trials plan --provider openai --model MODEL_ID --kind model --task size --repeats 1 --max-attempts 2 --max-output-tokens 1024 --guide-style quick --out quick.json
    python -m evo_bench.trials plan --provider openai --model MODEL_ID --kind model --task size --repeats 1 --max-attempts 2 --max-output-tokens 1024 --guide-style adaptive --out adaptive.json

Then follow CAMPAIGNS.md on the separate reviewed evaluator for each arm.
Run the arms in a preregistered randomized/interleaved order if resources
allow; the existing controller executes one request at a time, and does
not randomize across arms. Report and compare:

    python -m evo_bench.guide_compare quick-report.json adaptive-report.json --out guide-comparison.json

This comparator requires the exact current declared guide prompts, the
same underlying task/condition set, and identical Python control prompts.
It rejects mismatched provider/model/settings, image, limits or observed
model identity. It pairs final verdicts per task/repeat/language and
preserves the prior usage/repair/pending counts. Compare accuracy and total
native provider usage first, then choose the shorter guide only if results
justify it. Synthetic and actual-model reports cannot mix. Current
guide selection is opt-in; quick remains the default. No actual provider
or isolation validation happened in this release.


## 0.25 selective guide arm

See [SELECTIVE.md](SELECTIVE.md) for the opt-in task-text cue selector, full
prompt comparisons on dev-0.24, fallback rules and limitations.
Legacy guide text is frozen; the older results above refer to 0.22, not
current guide sizes. Use `--guide-style selective` in runner/trials.

## 0.31 lean guide arm

Use --guide-style lean; see LEAN_031.md. The new guide is opt-in. The original selective style remains available.
