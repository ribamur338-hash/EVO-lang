# Instruction research protocol

The project invents instructions deliberately. A proposed instruction may differ from every existing language. However, it cannot become a stable instruction until it has defined semantics, compatible syntax and passing execution tests.

## Current decisions

- Keep `==` for equality and `=` for assignment. BASIC's `=` comparison won a token microbenchmark but would create ambiguity.
- Keep `#` for comments. Choose `.len` instead of Lua-style `#xs`; no lexical collision.
- Use `fn name(args)=>expression` for expression functions and `fn name(args):` for suites.
- Use `for i in n:` for integer iteration; `a..b` for explicit half-open ranges.
- Use `it` for data aggregation, and allow fused `xs.sum(expr if pred)` instead of requiring a temporary list.
- Use `print expr`, `json.read(path)`, `read_text(path)`.
- Treat `++` and `--` as statements only.

## Adopted in 0.2

- `group(expr)` (grouping), `any(pred)` and `all(pred)` (short-circuit quantifiers). Compare full executable solutions from any relevant language, not just Python; invent alternatives when justified.
- Choose lower total tokens across pinned tokenizers, for equivalent semantics, including imports and output requirements. Break ties with clarity, consistency and reliability. Other spellings are lexical-only experiments, not executable syntax.
- The nine JSON-output programs in `benchmark_candidates.py` were validated in EVO, Python and JavaScript. Token totals with tiktoken 0.12.0: EVO 172/172, Python 262/262, JavaScript 213/211 (o200k_base/cl100k_base). Grouping comparison covers string keys; JSON object key order is normalized. These selected tasks are not a model generation benchmark.

## Adopted in 0.3

- `stats` and `freq`, with optional projected and guarded forms. Statistics use exact integer or rational accumulation; frequency maps preserve first-seen order.
- Compared lexical spellings with tiktoken 0.12.0: stats/stat/summary/describe all tie; freq/hist tie and beat tally/counts/countBy. Choose the most descriptive short canonical spellings.
- Eight complete JSON-output programs in `benchmark_data.py`, tested in EVO, Python, JavaScript and SQLite. Totals o200k_base/cl100k_base: EVO 141/141; Python 339/331; JavaScript 456/452; SQLite 408/405. SQL is executed by a driver excluded from SQL counts; numeric fixtures fit the shared exact domain. These are sample counts, not model-generation or runtime benchmarks.

## Adopted in 0.4

- Stable ordering `asc`/`desc`, stable keyed deduplication `unique`, and short-circuit search `find`.
- Measured aliases in `benchmark_collections.py`: asc/sort/sorted/order tie (55 tokens); desc beats rsort/reverseSort/sortDesc/descending (55 vs 58); unique beats uniq/distinct/dedup (57 vs 60/60/63); find/first/detect/search tie (62).
- 12 complete JSON-output programs validated in EVO, Python, JavaScript and Perl. Totals o200k_base/cl100k_base: EVO 229/229; Python 342/342; JavaScript 338/338; Perl 440/434. Shared domain is integer ordering keys and homogeneous scalar strings, with imports and literal setup included. No model-generation or universal efficiency claim.
- Added a composed task-priority workflow demonstrating stable deduplication, descending order, search and ascending order together.

## Adopted in 0.5

- Ordered set algebra (`|`, `&`, `\`, `^`), shortest pairing `zip`, and one-level flattening `flat`.
- Measured aliases in `benchmark_sets.py`: symbolic operations use 63/65/60/65 tokens for union/intersection/difference/symmetric difference (both tokenizers). Set difference ties arithmetic subtraction; select backslash to preserve numeric subtraction semantics and avoid an overloaded arithmetic operator. Zip and flat tie their best lexical alternatives; choose consistent method names.
- 18 complete JSON-output programs validated in EVO, Python, JavaScript and Perl. Totals o200k_base/cl100k_base: EVO 350/348; Python 677/675; JavaScript 556/555; Perl 979/975. The common set fixtures use homogeneous integer/text values; language equality rules differ outside that domain. No claim of universal superiority or faster model generation.
- Added a composed access-list workflow combining flatten, intersection, difference, union and zip.

## Adopted in 0.6

- Numeric vectors/matrices with `@`, `.*`, `.T` and `.shape`.
- Measured aliases in `benchmark_matrix.py`. Matrix-product and elementwise variants using overloaded `*` save one token per example but conflict with existing repetition and with one another; choose distinct `@` and `.*` (Python/NumPy and MATLAB/Julia inspired). A postfix apostrophe saves one token per transpose example but conflicts with string lexing; choose `.T`. Other leading spellings tie the selected syntax. Alternatives are lexical-only.
- 12 complete numeric-output programs validated in EVO, pure Python, NumPy and JavaScript. Token totals o200k_base/cl100k_base: EVO 230/230; Python 344/344; NumPy 354/354; JavaScript 470/470. Includes literal setup and imports. Finite small integer fixtures are JSON-compatible when printed; equality outside this domain is not assumed. No BLAS/runtime speed or AI-generation claim.
- Added a composed unit-cost matrix example and tested shape, exact integer arithmetic, floating-point cancellation and incompatible inputs.

## Adopted in 0.7

- Regex search `~`, extraction `rx.scan`, literal replacement `rx.replace`; CSV `csv.read/parse/write/stringify`, following the JSON namespace convention.
- Nine regex and six CSV JSON-output programs in `benchmark_text.py`. Regex search operator consumes 62/62 tokens across three programs compared with 65/65 for method variants; scan/replace spellings tie. CSV parse/stringify names tie measured alternatives, so retain naming consistency. File operations use the same namespace and are tested separately.
- Regex totals o200k_base/cl100k_base: EVO 199/199, Python 292/292, JavaScript 268/259, Perl 409/400. CSV: EVO 157/162, Python 313/313, pandas 295/297. All 54 executions matched expected results. Regex references share a common ASCII pattern subset; CSV references use well-formed string cells. These results do not measure model-generation speed or universal efficiency.
- Added real CSV code filtering example, CLI diagnostics and standalone compilation tests. Typed CSV schemas and regex resource limits remain future work.

## Adopted in 0.8

- `!?` lazy ordinary-error fallback; structured `try/catch/finally`, `assert`, `throws`, unique named top-level `test` blocks and a native CLI runner. Original source line mapping now covers uncaught runtime errors as well as structural syntax.
- Measured aliases in `benchmark_reliability.py`: `!?` and `??` tie, but select `!?` to distinguish errors from null coalescing; catch/except/recover tie, as do the compared assertion, throws and test spellings.
- Six recovery and five named test cases (including intentionally failing tests) validated in EVO, Python, JavaScript and Perl. Recovery totals o200k_base/cl100k_base: EVO 139/139, Python 201/201, JavaScript 184/184, Perl 249/249. Tests: EVO 61/61, Python 184/168, JavaScript 156/156, Perl 124/124. Tests compare expected verdict and named-case execution, not exact reporter formatting; standalone scripts include runner boilerplate. No model-generation or repair-token claim.
- `native_tests/safe.evo` demonstrates positive and negative checks. Tests share module state; typed catches and automatic test discovery remain future work.

## Candidate backlog (not implemented)

| Candidate | Intended semantics | Required validation |
|---|---|---|
| Typed CSV schema | Optional explicit field conversions | Missing values, locale, precision |
| `parallel xs.map(f(it))` | Ordered concurrent independent operations | Determinism, cancellation, errors |
| Typed catch and assertion diffs | More precise error and test diagnostics | Compatibility, exception categories, single evaluation |
| `ui window ...` | Declarative GUI description | Widget state, layout, event lifecycle |

## How to compare any new instruction

1. Fix the intended behavior, including error conditions and side effects.
2. Implement all candidates or mark them as lexical-only.
3. Test diverse identifiers, values, contexts, nested usage, and whole programs.
4. Measure source token counts on fixed tokenizer versions. Include required imports and boilerplate.
5. Measure correctness and total tokens generated by models against held-out tasks, including repair attempts.
6. Measure compile time and process execution time separately; use repeated runs and report hardware.
7. Adopt canonical syntax only after resolving conflicts, safety and runtime behavior.

The included benchmark is a first controlled test of six small complete programs, not a general-purpose AI programming leaderboard. Runtime measurements exclude Python compilation and EVO transpilation unless the latter is explicitly reported. In-context learning should be evaluated before attempting fine-tuning or new model training.


## Adopted in 0.9

- Local modules use familiar `import name [as alias]`. In lexical-only tests
  `import helper` and `use helper` both cost two tokens, with alias forms
  both four; familiarity wins ties.
- Indexed writes use existing assignment operators. `xs[i]++`,
  `xs[i]+=1`, and hypothetical `inc(xs,i)` all cost four tokens on both
  tokenizers in isolation. Keep existing operators; no new synonym.
- Eight complete cases (five mutation, three multi-file) validated on three
  runtimes. See benchmark_modules.py. Package resolution, typed module
  interfaces, and held-out AI evaluation remain future work.


## Adopted in 0.10

- Anonymous arrow expressions: `x=>x*2` and `(a,x)=>a+x` cost five tokens
  with both encodings, matching Python lambda and saving one token compared
  with hypothetical `fn(...)` syntax. Reuse the existing => token.
- Defaults: `fn f(x,n=1)=>x+n` ties the colon candidate at nine tokens;
  keep familiar equals and Python-style definition-time semantics.
- `fold(xs,0,(a,x)=>a+x)` ties method and reduce candidates (11 tokens);
  choose explicit initial-argument order and an ordinary function to avoid
  overloading implicit-item collection methods. `chunks(xs,3)` saves one
  token versus `xs.chunks(3)` and ties singular chunk. `partition` ties
  method and split candidates; choose the less ambiguous name. Clamp saves
  one cl100k token in the isolated expression and ties o200k. These are lexical
  candidates, not executable alternative syntaxes.
- Twelve complete programs across three runtimes passed. Results measure
  source tokens for these examples, not model generation or runtime speed.


## Adopted in 0.11

- Prefix annotations: `fn int add(int a,int b)=>a+b` costs 10 tokens compared
  with 11 for the colon/arrow and return-colon candidates on both encodings.
  Untyped code costs 7; typing is optional. The numeric scale/default example
  costs 12 rather than 13. Parameter-only annotations tie. No abbreviated
  aliases; names are readable and do not inflate these token examples.
- Contracts enforce argument and result types at runtime; comparisons use
  equivalent runtime guards in a limited common domain, not non-enforced
  annotations. JavaScript integer/float representation differs generally.
- Lint analyzes generated AST without executing code and reports concise
  source-line diagnostics. Six known faults cost 100 plain diagnostic tokens
  vs 178 compact JSON tokens on either encoding; no model repair trials yet.
- Literal short-circuit folding eliminates unselected code in the emitted
  expression but does not reduce source-token counts or establish speed gains.


## Adopted in 0.12

- Module-aware static diagnostics are derived from the dependency graph,
  preserving optional dynamic semantics. Do not assume complete type inference.
- Repair candidates are deliberately narrow: one unique one-edit-away
  exported dot member. Reparse and relint, refuse ambiguous edits and
  candidates that expose new errors; preview by default. A clean lint
  cannot establish user intent.
- Maintain the AI-oriented language comparison as a reproducible lexical
  corpus, not an external-runtime or model-generation benchmark. See
  benchmark_agents.py and its source references. Next expand shared executable
  tests under provisioned, version-pinned external runtimes.
- Feedback lengths are separate from actual provider generation and repair
  usage; no AI repair-cost claim from static repair tests.


## Adopted in 0.13

- Publish a contextual EBNF and machine-readable lexer/precedence facts;
  the hand-written parser remains executable authority.
- Tokenize both guides with the same encodings. The short guide is a
  context-size optimization, not proven equivalent model teachability.
- Opt-in data profile: generated AST allowlist and reduced namespace,
  not OS isolation. Regression checks cover approved output equivalence
  and selected denials. Resource limits and capability sandbox remain open.

## Adopted in 0.14

- Actual-parser candidate gate with compact JSON; no execution or dependency loading.
- Linux-only bounded data worker; resource caps are not filesystem or network isolation.
- Future: true constrained decoding, external isolation and controlled model comparisons.

## Adopted in 0.15

- Julia-inspired compact untyped expression functions, accepted after compiler fingerprint and runtime tests.
- Bounded AST/source-map-preserving token optimization with dual-tokenizer dominance.
- Controlled five-function cross-language snippet benchmark; Julia/Rust lexical only. Token-level constrained decoding and independent model trials remain future research.

## Adopted in 0.16

- Real-token finite-menu masks over compiler-validated continuations, with optional AST/source-metadata reference gate. General incremental grammar masking and model integration remain future research.
- Preview-only unique missing-colon syntax repair; no guessed expressions or multiple unresolved errors.

## Adopted in 0.17

- JavaScript-style lazy null fallback ??, right-associative and distinct from exception recovery.
- Real-compiler checkpoints at LF line boundaries; pending suite/handler is not acceptance. No incremental AST reuse or unrestricted grammar masking yet.
- Opt-in bounded unique-minimum multi-colon repair.

## Adopted in 0.18

- EVO-Bench frozen public development corpus, separated generation prompts, explicit expected JSON, EVO/Python references and deterministic hash manifest. Independent held-out tasks, externally isolated execution and real model-provider trials remain future milestones.

## 0.19 — algorithm utilities and trial records

The fixed public corpus (same task/case hashes and Python reference source)
now uses eight reusable utilities across nine EVO reference changes.
o200k_base: 1821 -> 1599 EVO tokens; algorithm category 646 -> 439
(Python 2071 total, 485 algorithms). cl100k_base: 1812 -> 1587 EVO
(Python 2068). All 600 reference executions matched expected results.
These are hand-authored sources, not observed model generation savings.
Offline ledger validates externally supplied evidence and marks synthetic plans;
actual model access, independent held-out evidence and isolation remain pending.
## Adopted utility: spans (0.36)

`spans(xs,p=bool)` returns maximal consecutive matching intervals as
[start,end) pairs with zero-based offsets. An empty input returns [].
The predicate is called once per item from left to right. Errors propagate.
Works on finite iterables. O(n) item visits, O(k) result space for k runs.
Use `runs` when the values themselves are needed and `maxrun` for a length.
Adopted in the data profile in 0.36; existing user definitions can shadow it.
No grammar change. See evo_bench/EXTENSIONS_036.md.
