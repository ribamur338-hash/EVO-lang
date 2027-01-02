# EVO 0.36 — sequences, typed calls, adaptive mask transport

Astra supplied the spans patch, native and Python tests, executed
cross-language comparison, and the original local mask codec. EVO 0.36
integrates the patch and extends the family after testing equivalent
Python and JavaScript functions. No grammar change.

| Utility | Semantics | Work / output space |
|---|---|---|
| spans(xs,p=bool) | maximal zero-based half-open matching intervals; predicate once per item | O(n) item visits, O(k) runs |
| diff(xs) | adjacent current minus previous; finite ints/floats, bool rejected; exact integer or once-rounded binary64 result, exact zero positive, overflow raises | O(n) numeric operations, O(n) results |
| windows(xs,n) | all complete overlapping windows, positive integer n, independent shallow lists | O(n + k*n_window) work, O(k*n_window) output |
| rle(xs) | adjacent equality, [first value,count], unhashable values supported | O(n) equality checks, O(k) runs |

Each accepts a finite iterable; all results eager. Complexity excludes
user callbacks, equality and arbitrary-precision arithmetic costs.
Windows can be large; use a rolling aggregate rather than materializing
windows when possible. Alternating RLE can expand data. Spans reduces
intermediate storage, but not every input distribution is faster.
All four names can be shadowed by user declarations. Full guide and
selective/lean sequence guidance document the operations; compact and
quick references keep their earlier general alternatives to avoid
broadcasting the new guidance to every task.

## Executed source comparison

Run `python benchmark_spans.py` and `python benchmark_extensions_036.py`
with tiktoken and Node.js. Both execute fixed trusted functions and
assert equality to independent local oracles across exhaustive small
shared domains. These are local development comparisons, not model
generation or independent held-out evidence.

o200k_base source tokens (independent complete functions):

| Functions | Prior EVO | EVO 0.36 | Python | JS |
|---|---:|---:|---:|---:|
| Four spans tasks | 147 | 43 | 198 | 227 |
| diff | 18 | 6 | 19 | 20 |
| windows | 22 | 8 | 21 | 23 |
| rle | 22 | 7 | 26 | 47 |
| Total | 209 | 64 | 264 | 317 |

cl100k_base totals: 207, 64, 263, 316 respectively. Shared helper
comparison for spans alone: 72 -> 43 tokens, not 147 -> 43. The
full source guide / prompt budget, provider usage, and generation
reliability are separate measurements.

## Typed calls

For the common exact-arity positional case on ordinary positional-
or-keyword functions, precompute argument checks once at decoration.
Other calls still bind and apply defaults; argument and return
validation remain. The benchmark reconstructs the prior wrapper
and reports seven alternating 20,000-call samples. This is a local
microbenchmark, not a whole-program speedup. Measured median: 104.76 ms before, 40.39 ms after (20,000 calls).

## Mask transport (experimental Python module)

`evo_bench.masks` adapts Astra's prototype, selecting among index
lists, flat endpoint lists, and binary strings by minimizing the worse
of two actual tokenizer counts, then their sum, byte length, and lexical
order. It preserves exact length and values. The encoder consumes at
most 16,385 items before rejecting; the decoder caps ASCII input at
256 KiB and decoded mask length at 16,384, validates the envelope,
strict position order, endpoints, and binary content before expanding.
These conservative experiment limits replace Astra's million-bit
prototype cap. Optional tiktoken is needed only for encoding.
Do not use as a secure isolated untrusted-code runner. The encoding
selection is not a guarantee of savings on arbitrary data or provider
billing. No live model or network API is involved.

## Remaining validation

Original public corpus retained verbatim; new local exhaustive cases
supplement it. Independent tasks, isolation review, matched real model
trials and provider usage accounting are still needed.
