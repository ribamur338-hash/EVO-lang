# EVO 0.24: cross-language algorithm primitives

Design precedents (documentation, not executed Ruby/Rust/Clojure comparisons):
- Ruby Array#rotate: https://docs.ruby-lang.org/en/master/Array.html#method-i-rotate
- Rust slice::chunk_by: https://doc.rust-lang.org/std/primitive.slice.html#method.chunk_by
- Clojure apply: https://clojuredocs.org/clojure.core/apply
- Python statistics.median: https://docs.python.org/3/library/statistics.html#statistics.median
- Python pow: https://docs.python.org/3/library/functions.html#pow
- Python str.count: https://docs.python.org/3/library/stdtypes.html#str.count

EVO implementations are Python-backed, with explicit domains in AI_GUIDE.md.
The new helpers are general-purpose rather than names encoding individual
benchmark tasks. They are tested for input errors, signed rotation, empty
sequences, nonmutation, callback order/count, exact integer arithmetic,
finite floating-point behavior, data profile and standalone compilation.
The tests compare against Python deque.rotate, itertools.groupby,
statistics.median and direct numeric operations on shared domains.

## Reproduce

    python -m unittest -v
    python -m evo_bench.compare --out evo_bench_compare_results.json
    python -m evo_bench.runner verify --tokens --out evo_bench_results.json

The comparator verifies the archived 0.18 and 0.19 corpus hashes,
unchanged tasks/cases/Python references and actual token counts in both
tokenizers. The public development corpus is not independent.

## Selected reference changes (o200k_base)

| Task | Prior EVO | Current EVO |
|---|---:|---:|
| Fibonacci | 36 | 26 |
| Rotate left | 40 | 8 |
| Maximum subarray | 40 | 18 |
| Longest increasing run | 61 | 20 |
| Adjacent deduplication | 34 | 18 |
| Squared distance | 33 | 8 |
| Median | 31 | 6 |
| Modular power | 16 | 7 |
| Substring count | 15 | 9 |
| Clamp | 17 | 8 |
| GCD | 13 | 8 |
| LCM | 13 | 8 |

## Tradeoffs

- Modular powers use Python's three-argument pow, avoiding the explicit
  construction of a full intermediate power; this is not constant-time crypto.
- Median sorts a copy, O(n log n) time and O(n) auxiliary space. dist2
  uses exact integer/rational intermediates; this may cost time on floats.
- Max-subarray's compact scan formulation uses O(n) auxiliary storage,
  unlike the previous constant-space loop. Prefer the loop for large inputs.
- Grouping consecutive runs allocates lists; a streaming length counter can
  be preferable. Fibonacci fold allocates a two-element list per iteration.
- Balanced-parentheses was deliberately kept as the early-exit constant-space
  loop instead of replacing it with a slightly shorter allocating scan.
- Source savings do not establish lower runtime, AI token usage, stronger
  security, or external validation. Guide length increased and should be
  remeasured before real model trials. Previous 0.22/0.23 context and retry
  measurements describe historical guides, not this new one.

## Prompt context measurement

`python -m evo_bench.context --out evo_prompt_context_results.json`
measures the current guides. On 100 tasks, o200k_base quick prompt text
totals 149858 vs 141258 in 0.22, compact 101958 vs 95358, adaptive 79953
vs 74283. The added explanation therefore costs more uncached input tokens
than the 205 source-token saving on these reference solutions. This is a
cold prompt-text comparison, not provider billing: amortized shared context,
selective guidance and actual generation/retry behavior remain to be tested.

## 0.27 follow-up

See [ALGORITHMS_027.md](ALGORITHMS_027.md) for streaming reductions, fast
number theory, and current reference/guide measurements. The original
0.24 time/space observations above describe the archived implementations.
