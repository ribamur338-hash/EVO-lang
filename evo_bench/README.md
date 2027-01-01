# EVO-Bench — public development corpus v0.18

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
The next version will automate trial recording; actual model trials require
external isolation and separately approved API budget.

## Reproduce

    python -m evo_bench.build
    python -m unittest -v test_evo_bench

The generator overwrites only the four generated dataset files in this suite.
Manifest hashes detect accidental changes; they are not cryptographic proof
of third-party authorship or secrecy. See PROTOCOL.md for a future independent
evaluation and contribution procedure.

## Initial reference results (local, hand-authored)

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
Algorithms are a clear area for further work.
