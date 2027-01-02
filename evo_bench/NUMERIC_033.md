# EVO 0.33 numeric optimization and source comparison

No grammar, dependencies or API changes. Integer-first stats validates each
value in a single pass, caches exact type identities and preserves first
min/max on ties. prod multiplies blocks of 64 factors, merges blocks by a
binary carry tree, cancels available powers of two at block boundaries, and
rounds the final exact dyadic value once. Zero skips further arithmetic but
not validation or iterator consumption. Large intermediate products still
require arbitrary-precision memory; the number of retained blocks is
logarithmic in input length, not their total byte size. Native binary,
octal and hexadecimal formatting avoids repeated division.

Run benchmark_numeric_033.py --out evo_numeric_033_results.json. Local x86_64,
Python 3.12.16, seven alternating paired timings, medians. Reference paths are
the prior arithmetic algorithms (with direct builtin names for stats/base).
For the final run:

| Workload | 0.32 control ms | 0.33 ms | 0.32/0.33 |
|---|---:|---:|---:|
| stats 30k ints | 8.233 | 7.686 | 1.07 |
| stats 30k floats | 57.243 | 49.646 | 1.15 |
| prod 20k ints | 161.082 | 19.892 | 8.10 |
| prod 3k floats | 475.992 | 68.604 | 6.94 |
| prod 3k mixed | 8.830 | 0.708 | 12.48 |
| base2 30k bits | 207.755 | 0.055 | ~3757 |
| base16 30k bits | 40.525 | 0.025 | ~1591 |

All equal, with exact result types checked. Statistics timings varied across
runs on this host; use the conservative final measurement, not a broad
performance claim. Tracemalloc peak for integer products grows from 63,368
to 152,736 bytes; floats from 103,372 to 144,464 bytes. Mixed product from
360 to 368 bytes. base2 declines from 516,689 to 30,169 bytes. These are
traced allocations during the function, not process RSS or total memory.

Run benchmark_numeric_languages_033.py --out evo_numeric_languages_033_results.json
with tiktoken, Node and g++ available. Three tasks, five cases each, small
integer shared domain (no fixed-width overflow or JS Number rounding).
Complete solve functions with imports/includes counted, harness excluded.
All 15/15 correct per language; not fastest or provably shortest solutions.

| Language | o200k_base | cl100k_base |
|---|---:|---:|
| EVO | 22 | 22 |
| Python | 42 | 42 |
| JavaScript | 53 | 50 |
| C++17 | 192 | 188 |

Rust and Julia were unavailable; no measurements claimed. Native library
internals are excluded consistently. Public 100-task source corpus unchanged.
No provider-token or model correctness claim; no model was called.
