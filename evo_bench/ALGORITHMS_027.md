# EVO 0.27: faster exact arithmetic and streaming reductions

The new utilities have the documented semantics in AI_GUIDE.md. No syntax
changes. Their names describe reusable computations, not corpus task IDs.
All seven are supported by the data profile and standalone compiler.

- `fib` uses iterative fast doubling, maintaining F(k), F(k+1).
  Identities F(2k)=F(k)*(2F(k+1)-F(k)) and F(2k+1)=F(k)^2+F(k+1)^2
  give logarithmically many arbitrary-precision arithmetic steps, not
  logarithmic bit-time or constant storage in bits.
- `digits` converts nonnegative integers to numeric digits in radix 2..36,
  and `prod` accumulates finite numeric products exactly before one rounding
  to float where needed. Large exact intermediate products can cost time
  and memory.
- `scanmax` replaces a prefix list followed by max for immutable values.
  It keeps a maximum reference and current accumulator rather than a list.
- `maxrun` and `runheads` consume consecutive pairs with the same predicate
  semantics as `runs`, retaining only the maximum length or the output heads.
- `guardfold` stops after the first rejected post-update accumulator and
  returns null. A successful null cannot be distinguished from rejection
  by the return value alone. The empty iterable returns init. This is
  suitable for compact guarded scans but callback overhead can exceed a
  direct loop's cost.

Existing isprime uses small-prime filtering and deterministic strong
Miller–Rabin tests at the first twelve prime bases below 2**64.
The bound is supported by Sorenson and Webster, *Strong Pseudoprimes to Twelve
Prime Bases* (https://arxiv.org/abs/1509.00864) and OEIS A014233
(https://oeis.org/A014233). Above the proven bound, a witness can reject
a composite but passing all witnesses does not certify primality; the prior
exact trial-division fallback is retained. Large prime inputs beyond this
range may be impractically slow. No cryptographic security/timing claim.
The sieve stores only the n//2 odd-candidate flags, instead of n flags; the
result list and marking-slice temporaries still occupy additional memory.

## Reproduce

    python -m unittest -v
    python -m evo_bench.compare --out evo_bench_compare_results.json
    python -m evo_bench.runner verify --tokens --out evo_bench_results.json
    python benchmark_algorithm_runtime.py --out evo_algorithm_runtime_results.json
    python -m evo_bench.context --out evo_prompt_context_results.json

## Source length (public authored corpus, not independent)

| Task | EVO 0.24/26 | EVO 0.27 (o200k_base) |
|---|---:|---:|
| Fibonacci | 26 | 6 |
| Digit sum | 11 | 7 |
| Digit product | 18 | 8 |
| Maximum subarray | 18 | 18 |
| Longest consecutive run | 20 | 13 |
| Adjacent deduplication | 18 | 14 |
| Balanced parentheses | 40 | 28 |
| Chunk groups | 12 | 8 |
| FizzBuzz | 41 | 40 |
| Off-by-one repair | 13 | 12 |

Same prompts, cases, Python reference hashes; archived 0.24 references
are now included alongside 0.18 and 0.19. 100 tasks/300 cases each
language passed. Total EVO 1331/1324 vs Python 2071/2068 tokens.
The prior 0.24/0.26 source total was 1394/1389. Algorithms alone now
250/245 vs Python 485/485.

## Runtime and allocation fixture

Direct local Python-backed algorithm microbenchmarks (not CLI startup or
model inference), five runs, median wall-clock time, separate tracemalloc
peak. Inputs are fixed and preallocated outside timing and allocation
measurements. The old algorithm forms are retained in the benchmark;
results are checked for exact equality before measurement. Timing varies
with hardware and workload. Traced bytes are additional Python allocations,
not whole-process memory. See the JSON report for raw measurements.

| Input | Old ms | New ms | Old traced bytes | New traced bytes |
|---|---:|---:|---:|---:|
| Prime test near 10^12 | 30.39 | 0.055 | 152 | 464 |
| Sieve below 10^6 | 50.69 | 29.86 | 4143305 | 3644897 |
| Fibonacci(5000) | 1.450 | 0.012 | 2528 | 2678 |
| Max subarray, 100k items | 18.48 | 17.26 | 801136 | 152 |
| Longest run, 100k items | 11.08 | 7.08 | 976480 | 48 |
| Run heads, 100k items | 11.13 | 5.80 | 976416 | 16232 |
| Balanced parentheses, 100k chars | 4.44 | 10.57 | 112 | 432 |

The guarded fold reference is shorter but slower than the previous direct
loop; use the direct loop if runtime dominates. Other measurements are
illustrative of these inputs, not broad speed claims.

## Context tradeoff

Adding language utilities makes the guide longer. The 100 current selective
prompts total 60915/60589 tokens vs 57740/57421 before, while the reference
sources save only 63/65 tokens. Quick: 161358/160456; adaptive: 89443/89151.
No guarantee of lower total model consumption. The earlier saved version
bundles retain the corresponding legacy guidance, and old results refer to
their original source/guide combination. Models, retries, actual provider
usage and independent validation remain untested.
