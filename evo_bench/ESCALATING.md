# EVO 0.26 — progressive repair context

Opt-in `--repair-style escalating`: the first generation request keeps the
chosen initial guide and the exact existing task contract. For an ordinary
failed first attempt with a complete candidate file map, the first retry
uses the selective generation core and cards from the public task objective.
For a public repair task, the repair objective is treated as an ordinary
function request solely when selecting these cards. The original task,
starter and required JSON output format remain present. Card selection is
heuristic, not a proof of relevance.

If a response has no valid file map, times out, or fails again, send the
broader compact guide instead. A missing attempt ordinal also chooses the
broader guide. Retain the last full candidate file map, unless its canonical
hash and contents exactly match the starter already present in the prompt:
then a short reference to that same starter replaces the duplicate copy.
Ambiguous starter text disables deduplication. No source patches, partial
file maps or provider-side conversation history are required. No candidate
execution. No expected output, hidden case, grade details or raw provider/
evaluator diagnostics are added. Python retries remain byte-identical to
the compact Python control.

Both alternatives and starter identity are frozen in the plan's
`retry_contexts` before any request. Hashes and exact starter content are
validated; resuming recreates the same request without reselecting a guide.
The repair-arm comparator checks current expected alternatives before
comparing matched reports. Guide/model comparisons also check the frozen
retry contexts. These hashes detect accidental changes; they are not
signatures or independent evidence of correctness.

## Commands

    python -m evo_bench.trials plan --provider openai --model MODEL_ID --task repair_null --repeats 1 --max-attempts 3 --guide-style selective --repair-style escalating --out plan.json
    python -m unittest -v test_evo_026 test_evo_023 test_evo_025
    python -m evo_bench.feedback_bench --out evo_feedback_results.json

For a model campaign, review and pin the evaluator and use `--kind model`
only with the actual-model workflow documented in CAMPAIGNS.md.
Compare reports using `python -m evo_bench.repair_compare focused-report.json
escalating-report.json --out repair-comparison.json`. All initial prompts,
provider/model/settings, task/repeat set, limits and evaluator image must
match. Existing legacy/compact/focused retry modes remain unchanged;
quick/legacy are still defaults. Tests use synthetic provider replies and
caller-supplied mock grades; no external model or evaluator is run.

## Offline rendered-text results

The diagnostic fixture counts are unchanged. The benchmark fixes the quick
initial guide across all four retry arms, with exact same previous source.
Ten known-broken starter file maps are genuine authored faulty programs,
not model failures. The other 90 previous sources are correct reference
programs used only as text-length proxies. Both use a synthetic failure
verdict. The 100-task public dev-0.24 corpus and its reference source tokens
are unchanged. Only retry inputs are counted here.

| First retry, 10 known-broken EVO starters | o200k_base | cl100k_base |
|---|---:|---:|
| Legacy | 15451 | 15360 |
| Compact | 15361 | 15270 |
| Focused | 10571 | 10520 |
| Escalating | 4757 | 4734 |

First retry: 55.0% fewer tokens than focused on these ten starters. Across
100 EVO length examples: focused 82837/82538; escalating 54810/54512
(33.8%/34.0% fewer). Python compact and escalating: 10714/10692.

The report also measures timeout, absent candidate, and repeat failure.
For the same 100 sources on a second retry, escalating sends
104770/104261 vs focused 82837/82538. The two-retry total is
159580/158773 vs focused 165674/165076 (3.7%/3.8% fewer), **not** a
35% saving. For the ten broken starters the two-retry totals are
15256/15182 vs 21142/21040. Further repeats or invalid candidates may
cost more than focused due to broader guidance. The strategy trades
narrow first retries for larger fallback context.

No model accuracy, number of attempts, billing, provider caching, output
token cost, latency or security validation is inferred from this result.
Use actual all-attempt usage and final pass rates on held-out tasks to
decide whether escalating should ever become the default.
