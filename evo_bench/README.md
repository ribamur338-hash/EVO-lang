# EVO-Bench — public development corpus v0.36

100 task prompts, 300 explicitly authored input/expected-output cases,
100 EVO references and 100 Python references. Categories:

| Category | Tasks |
|---|---:|
| Data | 25 |
| Algorithms | 20 |
| Mathematics | 15 |
| Text and JSON | 15 |
| Two-file module projects | 15 |
| Bug repairs (starter source) | 10 |

This is a **public development set, not a held-out or independent model
benchmark**. Prompts, cases and references were authored together with EVO.
All parts are visible. A language model could have seen these tasks; do not
use this set alone to claim competitive performance.

## Layout

- catalog.py: authoring source; each expected value is explicit.
- tasks.json: public prompts and repair starters (no hidden cases).
- cases.json: public inputs/expected results.
- references.json: separate EVO/Python source file maps.
- manifest.json: version, counts, SHA-256 hashes of the above.
- build.py: deterministic generator. Run from repository root.
- runner.py: prompt export, seeded schedule, trusted-source verification.

## Commands

    python -m evo_bench.runner manifest
    python -m evo_bench.runner prompt positive_sum evo --guide
    python -m evo_bench.runner prompt repair_null python
    python -m evo_bench.runner schedule --seed 17 --repeats 3
    python -m evo_bench.runner verify --task module_invoice
    python -m evo_bench.runner verify --tokens --out evo_bench_results.json
    python -m evo_bench.runner verify-starters --out evo_bench_starters_results.json

Optional tiktoken measures both encodings and every reference source file
(including helper files). Not provider usage. Local verification executes the
bundled references (review the repository before running). Every individual
case starts a new subprocess with a fresh temporary directory and a time limit.
Exact JSON structure, ordered arrays, booleans distinct from numbers; integer
and floating JSON numbers compare by numeric value in the small shared domain.
No additional stdout is permitted. Timing includes process startup.

A reviewed local candidate may be evaluated with:

    python -m evo_bench.runner run TASK evo DIRECTORY --trusted-local --tokens

The directory must contain main.evo (and helper.evo for project tasks);
equivalent Python and JS filename conventions apply. Do **not** use
--trusted-local for untrusted model candidates. This is not a security sandbox:
temporary directories and timeouts do not prevent arbitrary access or
resource abuse. No external API or model is called. The JavaScript runner is
optional; full reference and repair-starter corpus is EVO/Python only.
Actual model trials require external isolation and separately approved API budget.

## Reproduce

    python -m evo_bench.build
    python -m unittest -v test_evo_bench

The generator overwrites only the four generated dataset files in this suite.
Manifest hashes detect accidental changes; they are not cryptographic proof
of third-party authorship or secrecy. See PROTOCOL.md for a future independent
evaluation and contribution procedure.

## Historical 0.18 reference results (local, hand-authored)

Both languages pass 100/100 tasks and 300/300 cases. All 20 known-broken
starters (10 tasks x 2 languages) fail at least one case.

| Category | EVO tokens (o200k_base) | Python tokens (o200k_base) |
|---|---:|---:|
| Data | 227 | 436 |
| Algorithms | 646 | 485 |
| Mathematics | 310 | 343 |
| Text and JSON | 154 | 185 |
| Two-file projects | 395 | 507 |
| Repairs | 89 | 115 |
| Total | 1821 | 2071 |

cl100k_base totals: EVO 1812, Python 2068. Across paired task references,
EVO is shorter on 79, tied on 2 and longer on 19 (o200k_base).
The reference implementations are not guaranteed token-optimal, and this
corpus was designed by the EVO authors. These figures are descriptive of
the supplied sources only, not a general language ranking or model savings.
## 0.36 sequence extensions

See [EXTENSIONS_036.md](EXTENSIONS_036.md) for Astra's spans and mask
experiment, three additional sequence operations, and typed-call measurements.
The 100 public tasks and expected outputs remain unchanged.

## 0.35 source optimizer and text improvements

See TEXT_035.md. Public corpus sources and cases are unchanged; local
measurements do not measure actual model usage.

## 0.34 matrix and collection improvements

See MATRIX_034.md. Public corpus sources and cases are unchanged; local
measurements do not measure actual model usage.

## 0.33 numeric optimization and held-out intake

See NUMERIC_033.md and HELDOUT_033.md. Public corpus sources and cases are
unchanged. Private evaluation remains gated on independently reviewed isolation.

## 0.32 evaluator readiness and exact arithmetic

Fixed 100-task references/prompts/cases unchanged. The external CLI requires
matching isolation evidence before candidate execution. See SAFETY_032.md;
no independently reviewed evaluator or actual provider use established.

## 0.31 lean generation and retry context

The original 100-task public corpus references/cases/prompts remain unchanged.
Use `--guide-style lean` and independently `--repair-style lean-escalating`
in trial plans. See LEAN_031.md for offline context measurements and
matched-arm protocol. No independent or real-model accuracy/billing claim.

## 0.30 dynamic programming extension

The fixed 100-task public corpus references/cases/prompts remain unchanged.
A separate eight-task, 40-case development extension is executable with
`python benchmark_dynamic.py --tokens --out evo_dynamic_results.json`.
It compares full solve(x) source with Python and JavaScript on valid shared
inputs. See ALGORITHMS_030.md. Not a held-out evaluation or model usage.

## 0.29 graph extension

The fixed 100-task public corpus references/cases/prompts are unchanged from 0.28.
A separate six-task, 30-case graph extension is executable with
`python benchmark_graphs.py --tokens --out evo_graph_results.json`.
It compares full solve(x) source with Python and JavaScript on valid shared
inputs. See ALGORITHMS_029.md. This is not a held-out evaluation or model usage.

## 0.28 reference results

Same 100 tasks, 300 cases and Python sources. All 300 cases pass in both languages.
EVO source totals 1317/1311 tokens vs 1331/1324 in 0.27 and Python 2071/2068;
99 wins and one tie / 100 wins in o200k_base/cl100k_base, respectively.
All four archived reference manifests remain comparable. See ALGORITHMS_028.md.
These are trusted authored development references, not independent model results.

## 0.27 reference results

Tasks, cases and all Python references unchanged. Archived 0.18/0.19/0.24
reference manifests are checked by the comparator. All 300 cases pass
per language; EVO 1331/1324 source tokens vs Python 2071/2068
(o200k_base/cl100k_base). 99 wins and 1 tie in o200k_base, 100 wins in
cl100k_base. No held-out or model performance claim. See
[ALGORITHMS_027.md](ALGORITHMS_027.md) for runtime and allocation measurements.

## 0.24 reference results

Same tasks, cases and Python references as 0.18/0.19; both historical
reference hashes are checked by the comparator. All 300 cases pass per
language. See [ALGORITHMS.md](ALGORITHMS.md) for design and limitations.

| Category | EVO 0.19 | EVO 0.24 | Python (o200k_base) |
|---|---:|---:|---:|
| Data | 227 | 227 | 436 |
| Algorithms | 439 | 308 | 485 |
| Mathematics | 310 | 242 | 343 |
| Text and JSON | 139 | 133 | 185 |
| Two-file projects | 395 | 395 | 507 |
| Repairs | 89 | 89 | 115 |
| Total | 1599 | 1394 | 2071 |

cl100k_base: EVO 1389, Python 2068. o200k_base: 95 wins, 3 ties, 2 losses
on source length; cl100k_base: 96/2/2. Current guide size differs from prior
versions; these figures do not represent total AI consumption.

## 0.19 reference results

Tasks, cases and all Python source references are unchanged; archived 0.18
references and manifest permit a reproducible comparison.

    python -m evo_bench.compare --out evo_bench_compare_results.json

| Category | EVO 0.18 | EVO 0.19 | Python (o200k_base) |
|---|---:|---:|---:|
| Data | 227 | 227 | 436 |
| Algorithms | 646 | 439 | 485 |
| Mathematics | 310 | 310 | 343 |
| Text and JSON | 154 | 139 | 185 |
| Two-file projects | 395 | 395 | 507 |
| Repairs | 89 | 89 | 115 |
| Total | 1821 | 1599 | 2071 |

cl100k_base totals: EVO 1587, Python 2068. o200k_base: 87 shorter,
3 tied, 10 longer. cl100k_base: 88 shorter, 2 tied, 10 longer.
Both languages pass 300/300 cases. These are source-token comparisons
of hand-authored public references, not measured AI usage.

## Offline trial ledger

    python -m evo_bench.trials plan --provider fixture --model dummy --task size --repeats 1 --out plan.json
    python -m evo_bench.trials prompt plan.json T0001
    python -m evo_bench.trials summarize plan.json attempts.jsonl --out summary.json

Plans freeze exact generation prompts, corpus hashes, model label/settings,
seeded pair order, max attempts and declared output cap. Default kind is
synthetic; use --kind model only when importing actual model trials. The
ledger does not call models, grade code, enforce execution or API limits,
verify provider receipts or attest the caller's claims.

One JSON object per attempted generation in attempts.jsonl; for example,
replace PLAN_SHA256 with the plan_id printed by the plan command:

    {"plan_id":"PLAN_SHA256","trial_id":"T0001","attempt":1,"verdict":"fail","final":false,"usage":{"input_tokens":10,"output_tokens":5,"cost_microusd":4}}
    {"plan_id":"PLAN_SHA256","trial_id":"T0001","attempt":2,"verdict":"pass","final":true,"usage":null}

Verdicts: pass, fail, error, timeout. Attempts consecutive from 1, no
attempts after final, pass always final. Optional elapsed_ms, source_sha256,
feedback_sha256. Usage fields are nonnegative integers or null:
input_tokens, output_tokens, cached_input_tokens (subset of input),
cost_microusd (millionths of USD, caller-supplied). Unknown is not zero.
The report counts all assigned trials, distinguishes pending from final
failure, and returns complete usage totals only when every trial is terminal
and all recorded attempts have the requested metric. Over-budget output
is flagged but not prevented. Synthetic results are not model evidence.

## 0.20 integration pilot

In 0.20 the corpus remained dev-0.19. See MODEL_PILOT.md for the one-request model
adapter and isolation/README.md for the experimental external evaluator.
No actual model or container runtime was available in development.

## 0.21 campaigns

See CAMPAIGNS.md for local Ollama/remote OpenAI paired trials, resumable
repair and matched reports. Synthetic tests only; actual provider runs and
external isolation validation remain pending.

## 0.22 generation context

See CONTEXT.md for opt-in compact/adaptive/full guide styles, token
measurements and matched same-model guide comparison. The quick guide
remains default. No model accuracy claim.

## 0.23 repair context

See FEEDBACK.md for brief/packet validation feedback, opt-in focused retry
context and paired repair-arm comparisons. No observed model savings.
