# EVO 0.30 — dynamic programming and combinatorics

Eight standard-library utilities, no grammar change or external runtime
dependency. Available in ordinary run, data profile and standalone compiler.
The Python-backed runtime remains local trusted code, not a sandbox.

## Semantics and algorithm choices

- comb(n,k), perm(n,k): exact integer unordered/ordered selection counts
  without replacement; nonnegative integer arguments, k>n returns 0,
  k=0 returns 1. Python math.comb/math.perm backend.
- memo(f,limit=128): typed LRU cache for pure callables. limit=0 disables
  caching, null unbounded, otherwise nonnegative integer fitting an index-sized
  integer. Cache keys are hashable positional arguments, distinguishing
  top-level types. No caching of exceptions. Results are shared references;
  recursive calls must use cached name, and recursion limits still apply.
  May retain objects and is not a resource limiter.
- lis(xs): strictly increasing noncontiguous subsequence length, finite
  int/float list (not bool), empty 0. Patience-sorting tails with binary search:
  O(n log n) comparisons, O(n) state, not the subsequence itself.
- lcs(a,b), editdist(a,b): both operands lists or both strings. Return common
  subsequence length and unit-cost Levenshtein distance (no transposition
  shortcut). Equality for list elements; strings use Unicode code points.
  Small-alphabet strings use integer bitsets; LCS updates a bitset of DP
  differences, editdist uses bit-parallel positive/negative differences
  (Myers-style). Up to 256 distinct characters in shorter operand. Otherwise
  one DP row with diagonal carry, O(n*m) scalar work and O(min(n,m)) cells.
  Bit-parallel updates scale with the shorter operand's word length;
  precomputing character masks also costs time and memory.
- subsetsum(xs,target): exact subset membership for list of nonnegative ints;
  each item once, zero target true. Reject invalid input before shortcuts.
  Complement and GCD reductions, bounded bitset up to 8,000,000 scaled target,
  sparse reachable set above that. Large sparse states can be exponential.
- knapsack(items,capacity): maximum value, each [weight,value] item used once.
  All nonnegative ints; zero-weight value included once; skip overweight/zero
  value, all-fit shortcut, divide weights and capacity by GCD. Reverse
  rolling-row DP for scaled capacities up to 200,000, otherwise sparse
  nondominated frontier (worst-case exponential). No chosen-item list.
  Input lists are not mutated by these algorithms. Python big integers are
  exact; large problems can still exhaust memory/time.

## Public source comparison (separate extension)

    python benchmark_dynamic.py --tokens --out evo_dynamic_results.json

Eight new authored tasks, five explicit expected results each: 40/40 EVO,
40/40 Python, 40/40 JavaScript (Node). Full solve(x) source with imports;
shared valid domain. Python/JS reference may assume validity rather than
repeat validation, JS uses safe-sized integer fixture values. No external
graph/sequence libraries; runtime/library bodies excluded for every
language. Python math and bisect/cache references already use optimized
standard libraries. These are authored tasks, not held-out model trials.

| Tokenizer | EVO | Python | JavaScript |
|---|---:|---:|---:|
| o200k_base | 91 | 372 | 518 |
| cl100k_base | 92 | 372 | 506 |

Original 100-task references/prompts/cases unchanged: 1317/1311 vs Python
2071/2068, 300/300 cases each. Paired examples now 16 (added dynamic example
and missing Python counterpart for existing graph example). Regressions:
Floyd-Warshall etc. from earlier versions, random LIS quadratic oracle,
full-table LCS/edit-distance, including Unicode, wide-alphabet fallback,
nested list equality; exhaustive subset/knapsack oracle for small random
inputs and sparse large-weight cases, recursion memo hit/eviction/exception
semantics, enormous integers; data/standalone execution.

## Local runtime measurements

x86_64, Python 3.12.16; five repetitions, median, separate peak traced
allocation, fixed inputs and equal results checked. Inputs allocated outside
timing. EVO validates input; baselines are equivalent on valid inputs.
These are algorithm microbenchmarks, not optimized native-library comparisons.

| Case and baseline | Baseline ms | EVO ms | Peak traced bytes baseline / EVO |
|---|---:|---:|---:|
| LCS 700x700 rolling row | 183.315 | 0.482 | 13636 / 1372 |
| Edit distance 700x700 rolling row | 226.418 | 1.039 | 28792 / 2168 |
| Subset 120 values, boolean row | 28.028 | 0.064 | 96352 / 6924 |
| Subset 120 values, already bitset | 0.149 | 0.078 | 6700 / 6924 |
| Knapsack 90 items, cap 4000, unscaled row | 76.678 | 0.603 | 155392 / 10088 |
| Cold memo recurrence n=25, naive recursion | 2.892 | 0.0105 | 160 / 6104 |

LCS/edit distance benefit from small alphabet and bitwise arithmetic.
Knapsack fixture has weights divisible by 40 and benefits from scaling.
Memo trades memory for time. Already-bitset subset comparison shows a much
smaller improvement and slight allocation increase. Do not extrapolate to
other inputs or claim general superiority to native optimized algorithms.

## Context and limitations

A dedicated selective dynamic card triggers from generic public task words.
Compact fallback gains instructions. Across original 100 prompts selective
totals 64214/63930 vs 63024/62720 in 0.29; Python without guide 7252/7250.
Neither source-token savings nor offline prompts establish model accuracy,
billed usage or end-to-end generation efficiency. Independent validation,
reviewed isolation, and matched real-model trials remain pending.
