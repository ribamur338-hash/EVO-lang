# EVO 0.31 — lean context, retry and compiler work reuse

No language grammar or runtime API change. Existing quick/legacy defaults
remain. All original 100 public tasks/cases/Python/EVO references are
unchanged; historical 0.30 manifest/reference archive retained.

## Opt-in guide and repair variants

- `python evo.py guide --style lean --task "Compute the sum of a list."`
- `python -m evo_bench.runner prompt size evo --guide-style lean`
- The lean guide uses the **same** public text cue selection as selective,
  but shorter, manually authored syntax/feature cards. No task IDs, reference
  sources, hidden cases or solutions read. All cards represented; no grammar
  changes. Repair initialization receives all lean cards, while unknown,
  unsupported, no-cue and multifaceted requests retain compact fallback.
- `--repair-style lean-escalating` independently freezes lean text for the
  first ordinary failed, well-formed file-map attempt. Broader compact retry
  remains unchanged on repeated failure, timeout or missing candidate.
  Exact repeated starter file-map deduplication remains. Python controls
  match escalating byte-for-byte. The frozen texts and hashes are part of
  plan identity; no current guide rerender at retry.
- Shorter teaching text may omit detail that a particular model needs.
  No model comprehension, correctness, number of attempts or billing claim.

## Offline context measurements

Run `python -m evo_bench.context --out evo_prompt_context_results.json`
and `python -m evo_bench.feedback_bench --out evo_feedback_results.json`.
100 fixed public tasks, cold complete prompt text, same tiktoken tokenizer.
No assumed server prompt caching. Only reference code counts, not generated
output. No independent validation or provider calls.

| Full initial prompts (100) | o200k_base | cl100k_base |
|---|---:|---:|
| quick | 188458 | 187856 |
| selective | 64214 | 63930 |
| lean | 58657 | 58392 |
| Python (no teaching guide) | 7252 | 7250 |

Lean saves 8.7% vs selective and 68.9% vs quick in o200k_base. EVO
reference sources remain 1317/1311 vs Python 2071/2068, 36.4%/36.6% fewer
source tokens. The cold input teaching overhead is still substantial:
even the lean guide is far larger than Python's no-guide prompt total.

| First retry, 10 known-broken EVO starters | o200k_base | cl100k_base |
|---|---:|---:|
| focused | 14381 | 14370 |
| escalating | 4823 | 4800 |
| lean-escalating | 4442 | 4428 |

All 100 first-retry text examples: escalating 57460/57157,
lean-escalating 52442/52217 (8.7%/8.6% less). This includes 90 correct
reference-source proxies with synthetic failure labels; only the 10
known-broken public starters are authored faulty programs. Repeated retry,
timeout and absent-candidate fallback stay broad, so savings are not
guaranteed across all attempts. Python first retry unchanged 10714/10692.
Do not sum hypothetical retries and claim actual usage.

## Compiler changes

Stream lexes each committed LF/CRLF physical line once, retains private
line records bounded by existing limits (256 lines/64 KiB), and reruns
the full parser and generated-code syntax check at each checkpoint.
Pending suite/handler, invalid feedback and final data-profile validator
are preserved. Final validation still lexes the whole file. No incremental
AST, lexer changes, dependency resolution, grammar mask or security claim.
No cross-stream/global caching.

Ordinary trusted execution with no local imports reuses the already checked
Python code object compiled with the requested filename. Source mapping and
syntax diagnostics preserved. Local modules need the bootstrap, so their
final code is compiled normally; the data profile still audits and compiles
the stripped body. No cached data-policy authorization or execution result.

Benchmark: `python benchmark_compiler_031.py --out evo_compiler_031_results.json`.
Five paired alternating repetitions, separate traced allocation samples;
prior code paths recreated with the same current lexer/parser. For 120
committed source lines, prior checkpoint re-lexing plus final validator
makes 7380 lexer calls, new makes 240 (96.7% fewer), not 96.7% less total
time. Retained tokens use memory. Ordinary no-local-import execution avoids
one compile of generated source; performance depends on source mix and
environment. Local x86_64/Python 3.12.16 result: stream median 907.456 -> 765.336 ms
(15.7% less time), peak traced bytes 985578 -> 1043590. Ordinary 400-line
execution median 37.435 -> 36.794 ms (1.7% less); peak 2419169 -> 2418521.
These are small, local fixed-input measurements, not general speed claims.
229 unit tests, 11 native tests, 16 paired examples, 20/20 known-broken
starters detected and 300/300 reference cases per language pass.
No native compiler or
runtime sandbox claim.

## Prepare matched real-model validation

Freeze separate arms with a user-selected pinned model ID, seed, task IDs,
output cap, attempts, provider and reviewed evaluator image:

    python -m evo_bench.trials plan --provider openai --model MODEL_ID --kind model --task size --repeats 3 --max-attempts 2 --max-output-tokens 1024 --guide-style selective --repair-style escalating --out selective.json
    python -m evo_bench.trials plan --provider openai --model MODEL_ID --kind model --task size --repeats 3 --max-attempts 2 --max-output-tokens 1024 --guide-style lean --repair-style escalating --out lean.json

First compare only the guide change with guide_compare. Then fix lean
generation across both retry arms and compare escalating vs lean-escalating
with repair_compare. Use identical Python controls, pinned provider/model
identity, evaluator image and schedule; see CAMPAIGNS.md and MODEL_PILOT.md.
The public corpus is a development set, not independently authored. A
held-out task set must be specified and frozen by an independent person
before the model trial, with separate hidden test cases. Do not select
favorable tasks after seeing results. Compare first-pass and final-pass
rates, all-attempt input/output/provider usage, repair counts and wall time;
record exceptions/invalid maps and actual provider model IDs. Review external
isolation before any execution of generated untrusted code. No provider
credentials or paid model calls used in this milestone.
