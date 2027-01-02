# EVO 0.35 optimizer and text work reuse

No grammar, API, dependency or public reference-source changes.

## Optimizer

Successful lexical records are reused across candidate compilations using an
invocation-local cache of up to 1024 exact physical lines of at most 512
characters. Token lists are read-only to the parser; candidate-specific line
numbers are reconstructed. Invalid lexical input is never cached. Every
candidate admitted by the score still receives full parsing, generated Python
validation and AST/source map/import/export/test equivalence checks.

With the built-in deterministic tokenizer, an exact candidate previously
considered cannot later improve after strict score descent, so its repeated
work is skipped. Attempt counts and proposal order remain unchanged. The cache
stores at most 2 MiB of candidate string object sizes (set overhead additional).
Custom scorers retain every invocation in original order. Split lines are
reused until an accepted edit, then rebuilt. Neither cache is global, and
neither alters compilation of normal programs.

On a repeated 25-line source, fixed 256 attempts, output and entire optimizer
report identical to 0.34: 396 to 248 tokens in both encodings. This is the
existing optimizer's reduction, not an additional source-token improvement
from 0.35. Lexer calls 1034 to 389; tokenizer invocations 257 to 233. The
lexer count includes candidate construction and compilation. Local allocations
increased due to caches; benchmark output and bounded memory tradeoff recorded.

## Text

- No-capture-group regex scans use compiled findall to return whole matches.
  Capturing patterns still use finditer/group(0), including empty matches.
- Replacement doubles literal backslashes before passing to the native
  replacement-template engine; no interpretation of capture references or
  escape sequences supplied by the caller. Invalid patterns still reject.
- CSV file reading uses UTF-8-sig and newline="" streaming strict csv.reader.
  The same shared row/header validation applies, including BOM behavior,
  blank lines, quoted newlines and explicit dialect. Output still eagerly
  materializes maps. Mixed-error malformed files may now reject earlier
  (e.g. row error before a later UTF-8 decoding error); invalid delimiter
  is checked before opening. CSV writing still validates the entire result
  before overwriting. String-cell type checks take the string path first.

## Local measurements

Run `python benchmark_text_035.py --out evo_text_035_results.json`. Prior
optimizer implementation and equivalent prior text paths reproduced as
controls; same outputs are checked before timing. Python 3.12.16 on x86_64,
five alternating paired repeats, medians:

| Workload | 0.34 ms | 0.35 ms | Peak traced bytes before / after |
|---|---:|---:|---:|
| optimizer 25 lines | 191.968 | 168.702 | 377938 / 489708 |
| regex scan 40k matches | 23.905 | 15.364 | 2112913 / 2112222 |
| regex replace 40k matches | 37.485 | 24.722 | 3472282 / 3472122 |
| CSV read 40k rows | 55.719 | 58.058 | 23142035 / 16011507 |
| CSV format 40k rows | 94.682 | 85.721 | 3347353 / 3347353 |

CSV input trades a small time regression in this run for 30.8% lower traced
peak allocation. Optimizer temporary peak increases by about 29.6%. Numbers
vary with host workload. Tracemalloc peaks exclude preexisting input data
and are not whole-process RSS. No general speed guarantee.

## Source comparisons

Run `python benchmark_text.py --out evo_text_results.json`. All 54 executions
matched: nine regex tasks across EVO/Python/JavaScript/Perl, six CSV tasks
across EVO/Python/pandas. Complete programs, setup/imports and output included.
Shared ASCII regex patterns, literal replacement; well-formed string-cell CSV.

| Language | Regex o200k / cl100k | CSV o200k / cl100k |
|---|---:|---:|
| EVO | 199 / 199 | 157 / 162 |
| Python | 292 / 292 | 313 / 313 |
| JavaScript | 268 / 259 | — |
| Perl | 409 / 400 | — |
| pandas | — | 295 / 297 |

Source tokenizer counts, not actual model usage. Alternative spellings are
lexical-only; no new syntax. The public 100-task references remain unchanged.
No live model calls or independently reviewed external isolation.
