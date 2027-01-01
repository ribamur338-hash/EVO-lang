# EVO 0.28: exact matrix products and search/order

No syntax change and no non-standard runtime dependency. Implemented equivalents of binary search/equal range, heap-based partial selection, stable merge and ordered hash deduplication. Python references use bisect and heapq; no other-language runtime benchmark is claimed.

## Exact matrix design

A finite binary float is an integer times a power of two. Scale each vector once to a shared denominator; reuse scaled columns across rows and scaled rows across columns. Sum integer products exactly, then convert the rational to float only once per dot product if either vector contains a float. Integer-only dots return arbitrary-precision integers. Empty dots remain integer zero; shape/domain/overflow behavior retained. Tests compare against Fraction per pair and check result types; cancellation, subnormal, mixed and very large integers, rectangularity and empty axes are covered. Wide exponent ranges can increase intermediate integer sizes and memory. Not BLAS, approximate arithmetic, GPU acceleration or a comparison with NumPy.

## Search/ordering

- indexof(x,v): first list item or string substring index, -1 if absent.
- bsearch(x,v): first equal index or -1; bounds(x,v): [lower,upper) equal range or identical insertion indices. Both require an ascending list with consistent equality/order, not checked; binary search is logarithmic on an already sorted list.
- top(x,k,key=null,largest=true): stable partial sort; descending default; ascending when false, positional arguments only. Nonnegative integer k; zero avoids consuming the iterable. Heap selection avoids sorting the full input when k is small.
- merge(*sequences): sorted merge with duplicates, no mutation. Two inputs use adaptive stable sorting over chained runs; three or more use heap merge. Zero returns []; inputs must already be ascending.
- unique preserves first occurrence and hashability; keyed variant unchanged.

## Measurements

Run python benchmark_search_matrix.py --tokens --out evo_search_matrix_results.json.
Five timing repetitions, median, separate tracemalloc run (preallocated inputs).
Fixed seed, Python 3.12.16, x86_64. Equal output checked before measurement.

| Case | Old ms | New ms | Old/new peak traced bytes |
|---|---:|---:|---:|
| Search sorted 100k | 1.546 | 0.000416 | 28 / 56 |
| Top 10 of 100k | 24.588 | 1.382 | 1199960 / 1516 |
| Merge 100k | 3.474 | 2.981 | 2000176 / 1201152 |
| Unique 100k | 6.387 | 5.582 | 2794720 / 1900768 |
| Integer matrix 80x80 | 94.882 | 33.801 | 321832 / 301756 |
| Float matrix 32x32 | 168.537 | 6.410 | 45808 / 87660 |

Search comparison excludes sorting cost. Float matrix new peak increases about 91%; speed is input and environment dependent. No universal acceleration claim.

Three separately executed source pairs, three inputs each, including Python imports:
binary search 8 vs 39 tokens, bounds 7 vs 30, top 7 vs 22/21.
Same tiktoken encodings o200k_base/cl100k_base. Three shorter public corpus
references (first_index, merge_sorted, sorted_keys); second_largest retained
because top would cost more source tokens in both encodings. Unchanged tasks,
cases and Python refs; all 300 pass per language. Historical 0.27 archived.

Source totals 1317/1311 vs Python 2071/2068. Selective prompt totals
62027/61701 vs 60915/60589 for 0.27; Python no-guide 7252/7250. A separate
search/order card avoids broadcast of guidance to all collection tasks.
Offline prompt/source counts are not provider token usage or independent model
accuracy. The Python-backed runtime remains local trusted code, not a sandbox.
