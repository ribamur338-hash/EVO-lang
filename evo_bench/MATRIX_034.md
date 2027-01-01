# EVO 0.34 exact matrix and collection improvements

No grammar, dependency, API or public reference-source changes.

- Direct vector-vector dot product streams the exact integer numerator and
  common power-of-two denominator, avoiding scaled materialized vectors.
  Pure integer dots retain the native sum/map path. Mixed and float results
  round once; products may overflow individually but cancel exactly before
  final rounding. The previous positive exact-zero and negative underflow
  behavior is preserved.
- Reusable scaled rows/columns use parallel numerator/shift lists and scale
  numerators in place rather than allocating a tuple per element and another
  output vector.
- Sparse-row heuristic: only for at least 32 entries, at least 4 result
  columns and at least 7/8 zeros, collect indexed nonzero entries once per
  left row. Skip zero products; preserve floating result type even if
  zero-valued float inputs occur. Dense path and validation remain in place.
  This is not a sparse storage format: dense inputs are still fully validated
  and results are materialized.
- Elementwise multiplication uses native binary64 multiplication for
  exactly representable operands (integers up to 53 bits, or binary64 floats).
  Exact zero is positive, finite overflow raises, negative underflow is
  retained. Large mixed integer/float operands use exact dyadic products
  and final rounding. Integer-only multiplication stays arbitrary precision.
- Ordered union uses one insertion-ordered hash table; first representatives
  and input order retained, hashability still checked. Exact lists use slice
  chunking; generators, strings, and other iterables keep streaming behavior.

## Local measurements

Run `python benchmark_matrix_034.py --out evo_matrix_034_results.json`.
Previous 0.33 algorithms are reproduced as controls with direct builtin names;
same validated dimensions and numerical domain, exact results and types
verified first, including signed zeros. Python 3.12.16 on x86_64, seven
alternating paired measurements, median. Timings can vary with host load.

| Workload | 0.33 ms | 0.34 ms | Ratio | Peak traced bytes before / after |
|---|---:|---:|---:|---:|
| dense int 72x72 | 35.578 | 30.884 | 1.15x | 199088 / 199128 |
| dense float 48x48 | 42.228 | 41.417 | 1.02x | 191016 / 186976 |
| sparse int 96x256x96 (8 nonzeros per left row) | 276.851 | 49.894 | 5.55x | 423168 / 424152 |
| float dot 30k | 154.052 | 83.006 | 1.86x | 5419564 / 1408 |
| float elementwise 30k | 180.882 | 26.543 | 6.81x | 967696 / 967248 |
| mixed elementwise 30k | 142.229 | 61.948 | 2.30x | 967696 / 967616 |
| union two 200k lists, 100k overlap | 42.176 | 28.065 | 1.50x | 26214712 / 15729016 |
| chunk 200k, size 32 | 10.510 | 2.686 | 3.91x | 2003184 / 2003184 |

Tracemalloc peaks exclude preexisting input arrays and measure traced
allocations within each call, NOT total process RSS. Sparse path adds a
small amount of temporary allocation. Dense performance changes are modest,
and timings are input/host specific. No claim about every input or model cost.

## Complete program comparison

Run `python benchmark_matrix.py --out evo_matrix_results.json`. All 48
executions (12 programs in each of four languages) matched expected results
on the small exact-integer domain. NumPy 2.3.5, Node 24.24.0, tiktoken 0.12.0.

| Language | o200k_base | cl100k_base |
|---|---:|---:|
| EVO | 230 | 230 |
| Python | 344 | 344 |
| NumPy | 354 | 354 |
| JavaScript | 470 | 470 |

Complete setup, imports and output included; runtime/library internals
excluded consistently. Alternative spellings measured by the existing
script are lexical only and not new syntax. NumPy's fixed-width arithmetic
and float accumulation are not equivalent to EVO on all inputs. This is
source size, not actual model tokens or a runtime comparison with NumPy.
The 100-task public corpus remains unchanged. No model calls, no real
independent held-out corpus or verified external isolation.
