# EVO — experimental AI-first programming language

**Milestone 0.36 (sequence kernels and typed-call fast path).**

EVO is designed to minimize end-to-end software development time for language models, not merely source length. The language changes in response to token counts, executable correctness, generation reliability and runtime measurements.

[Token counts and potential electricity savings](ENERGY.md) compares EVO and Python across six suites and explains how to measure energy per correct solution.

## Run on Windows, Linux or macOS

Requirements: Python 3.10+; no dependency for the language itself.

Extract this archive, then open a terminal in its root:

    python evo.py run examples/statistics.evo
    python evo.py check examples/invoice.evo
    python evo.py compile examples/invoice.evo -o invoice.py
    python invoice.py
    python -m unittest -v
    python evo.py test native_tests/safe.evo
    python benchmark.py --tokens

The last command needs `tiktoken` (install using `python -m pip install tiktoken`). It creates `evo_full_program_results.json`. Without it, `python benchmark.py` measures characters, output equality and local runtime instead.

**Trust boundary:** EVO executes transpiled Python in the current process or as a standalone Python file. It is not a secure sandbox. Run only trusted source code. Generated programs have ordinary user-level filesystem privileges.

## Changes in 0.36

- Astra's single-pass `spans(xs,predicate)` finds maximal matching half-open
  intervals without retaining intermediate indices. Default predicate: truth.
- `diff(xs)`, `windows(xs,n)`, and `rle(xs)` implement adjacent differences,
  complete overlapping windows, and consecutive equality counts.
- Typed functions with fully supplied positional arguments avoid repeated
  signature binding; the ordinary path retains binding/default/error behavior.
- Optional bounded mask transport experiment selects index, endpoint or bit
  representations by two actual local tokenizers. It is not language syntax.
- See `evo_bench/EXTENSIONS_036.md` for correctness, token comparisons,
  limitations and Astra's contribution. No production model trials.

## Changes in 0.35

- Source optimizer reuses bounded, per-invocation successful lexical records
  across candidates, keeps physical source locations, and skips duplicate
  candidate work for the deterministic default tokenizer. Existing attempt
  budgets, strict two-tokenizer descent, full compilation and AST/metadata
  equality checks are retained. Custom scorer call order stays unchanged.
- Regex scans without capture groups use native whole-match findall; grouped
  patterns retain finditer. Literal replacements use escaped native templates.
- CSV file reading streams decoded lines into the strict parser instead of
  materializing the full input text. The result remains an eager list of maps;
  invalid mixed-error files may be rejected in a different order. CSV writes
  still validate before overwriting.
- See `evo_bench/TEXT_035.md` for local runtime/allocations, optimizer
  work counts and cross-language measurements. No syntax changes or model calls.

## Changes in 0.34

- Direct dot products stream exact dyadic factors, avoiding materialized
  scaled vectors. Matrix products reuse scaled columns; sparse left rows
  skip zero terms when their density and dimensions justify it.
- Reusable scaled vectors avoid per-element tuples and scale in-place.
  Elementwise floating products use native correctly rounded arithmetic
  when operands are exactly representable in binary64, with exact dyadic
  fallback for wide integers; preserve prior overflow and zero behavior.
- Ordered union uses one hash table, and list chunking uses native slices.
  Other iterables retain the streaming chunk path.
- No grammar or reference-source changes. See `evo_bench/MATRIX_034.md`
  for local runtime/allocation and executed source-token comparisons.
  No model evaluation or independently verified isolation.

## Changes in 0.33

- Integer-first statistics validation eliminates redundant type checks without
  changing exact results, iteration order or public syntax. Exact products
  multiply small blocks and merge them in a binary carry tree, using dyadic
  factors for floats and rounding only once. Products may trade memory for
  speed. Binary, octal and hexadecimal conversion use native formatting.
- Separate executable shared-domain comparison of three numeric operations in
  EVO, Python, JavaScript and C++17: see `evo_bench/NUMERIC_033.md`. The public
  100-task corpus and reference source tokens remain unchanged.
- Evaluator-side intake of caller-supplied private function tasks and cases,
  hash freeze, prompt-only export, and optional held-out grading through the
  existing fail-closed external CLI. No automatic held-out campaign, no real
  model calls, no independent attestation or verified external isolation.
  See `evo_bench/HELDOUT_033.md`.

## Changes in 0.32

- External evaluator CLI now requires matching passed smoke report and a complete
  independently supplied review report, bound to pinned local image and source
  fingerprint. Refuses execution when evidence is missing or malformed. Reports
  are caller-supplied, not authenticated or a security audit. Rootless Podman
  remains unavailable in this development environment; actual isolation unverified.
- Bounded metadata and candidate request reads, strict JSON (duplicates and nonfinite
  output rejected), combined output cap and dedicated host process-group cleanup
  on timeout/limit; worker validates envelope, file names/types and byte limits.
- Stats and dist2 use a streaming scaled-integer accumulator for exact binary
  rational arithmetic, preserving integer results and one final float rounding.
  Local resource-limited worker checks source byte bounds independently.
- Fixed public corpus unchanged. See `evo_bench/SAFETY_032.md` and isolation/README.md
  for evidence schema and local measurements. No real model/provider call.

## Changes in 0.31

- Opt-in `lean` guide: compact feature cards selected by the same public cues as selective; repair gets all lean cards, other conservative fallbacks retain compact. No change to grammar, runtime APIs, default quick guide selection or public reference programs.
- Opt-in `lean-escalating` retry style: frozen lean first ordinary retry; existing full compact fallback on subsequent failure, timeout or missing file map, exact repeated-starter deduplication and unchanged Python controls.
- Streaming checkpoints reuse already-lexed LF/CRLF lines while rerunning the complete parser and generated-code validation. Ordinary no-local-import execution reuses the already checked Python code object; data profile and local imports retain their existing audit/compile paths.
- Measured offline prompt/retry text and local compiler microbenchmarks, not model usage. See `evo_bench/LEAN_031.md` for results, limits and matched-arm validation protocol.

## Changes in 0.30

- Eight utilities: comb, perm, memo, lis, lcs, editdist, subsetsum and knapsack. Exact combinatorics, bounded typed LRU memoization, binary-search subsequence length, bit-parallel strings, bitset/dense/sparse dynamic programming. No new grammar or runtime dependency.
- New separate eight-task, 40-case public benchmark compares executable EVO, Python and JavaScript sources, including necessary imports. The original 100-task benchmark remains unchanged (1317/1311 vs Python 2071/2068); all 300 cases pass per language. Source tokens are not model usage.
- Two paired examples (dynamic programming and the previously unpaired graph example). Dedicated task-cue selective guidance; compact fallback also grows. See `evo_bench/ALGORITHMS_030.md` for measurements, domains and resource trade-offs.

## Changes in 0.29

- Six graph utilities: bfs, dfs, hops, shortpath, dijkstra, toposort. Directed adjacency maps, iterative traversals, exact nonnegative integer weighted costs, heap-based Dijkstra and deterministic topological ordering. No grammar or runtime dependency change. Full input validation and no mutation.
- New separate public graph benchmark: six tasks, 30 valid cases each in EVO, Python and JavaScript. Source totals 48/48 vs Python 422/419 and JavaScript 440/440 tokens (o200k_base/cl100k_base). Standard-library/runtime internals excluded in all languages; valid shared domain, no independent model claim.
- The frozen 100-task benchmark remains unchanged (1317/1311 vs Python 2071/2068); all 300 cases pass per language. The selective guide graph card is task-cue based; compact fallback also gains graph guidance, raising offline context. See `evo_bench/ALGORITHMS_029.md`.

## Changes in 0.28

- Exact matrix products now scale finite binary floats to integers once per row/column and round only the final dot product; pure integer results stay exact. Added indexof, bsearch, bounds, top, merge; unkeyed unique uses ordered hash keys. No grammar change.
- Three shorter EVO source references on unchanged public tasks/cases/Python references. All 300 cases pass in both languages: 1317/1311 vs Python 2071/2068 tokens (o200k_base/cl100k_base), 36.4%/36.6% fewer. Selective search guidance adds 1112 tokens in each encoding across all 100 prompts vs 0.27. No model-usage claim.
- Local benchmark: exact float 32x32 matrix product 168.5 -> 6.4 ms; top 10 of 100k 24.6 -> 1.4 ms. Timings are machine/input specific; float scaling increases traced memory in this example. Binary search requires pre-sorted inputs. See `evo_bench/ALGORITHMS_028.md`.

## Changes in 0.27

- Exact fast-doubling `fib`; `digits`, `prod`, `scanmax`, `guardfold`, `maxrun`, `runheads`. No grammar changes. Deterministic 64-bit Miller–Rabin in existing `isprime`; exact fallback beyond 64 bits. `primes` marks only odd candidates. New reductions avoid materializing prefix lists and groups.
- Ten reference changes on unchanged 100 public tasks/cases/Python references. All 300 cases pass in both languages. EVO 1331/1324 tokens vs Python 2071/2068 (o200k_base/cl100k_base), 35.7%/36.0% fewer. Algorithms 250/245 vs Python 485/485. All 100 source pairs are shorter or equal in both encodings.
- Local benchmark compares equivalent old/new implementations and traced allocation peaks with fixed inputs; some callbacks trade runtime for compactness. New guide text increases cold context (selective 60915/60589 vs prior 57740/57421); no claim of total model-token savings. See `evo_bench/ALGORITHMS_027.md`. Prior corpus reference hashes are archived.

## Changes in 0.26

- Opt-in `escalating` retry style: frozen selective guide for the first ordinary failed, well-formed file-map attempt; frozen compact guide on timeout, invalid map, or subsequent failure. No assumption of server-side conversation memory. Exact repeated EVO starter file maps are deduplicated; Python compact control remains identical.
- On ten known-broken public EVO starters, first-retry text 4757/4734 tokens vs focused 10571/10520 and legacy 15451/15360 (o200k_base/cl100k_base). Across all 100 length examples (90 correct-source proxies), 54810/54512 vs focused 82837/82538. Repeated failure broadens context, so savings are not guaranteed across attempts.
- Frozen retry variants and starter identity checks, deterministic mocked resume, matched-arm comparison. First-attempt guide remains independently selectable and quick/legacy remain defaults. Runtime grammar/corpus unchanged. See `evo_bench/ESCALATING.md`. No provider usage or independent model accuracy claims.

## Changes in 0.25

- Opt-in `selective` generation guide: always-on syntax core plus feature cards selected by generic public task-text cues. Repair, unknown, cue-free, highly multifaceted and certain complex tasks fall back to compact. No model calls, task-ID-based solution lookup, reference inspection or new grammar.
- Same 100 public tasks, cases and references as 0.24. Complete EVO prompt text: 57740/57421 tokens vs adaptive 79953/79661 and quick 149858/148956 (o200k_base/cl100k_base). Source references remain 1394/1389 tokens. Not measured model usage or accuracy.
- CLI: `python evo.py guide --style selective --task "Compute the dot product of two vectors."` and matching benchmark/trial guide arm. Existing quick/compact/adaptive/full guide content is unchanged (legacy headings retained for reproducibility); quick is still the default. See `evo_bench/SELECTIVE.md`.

## Changes in 0.24

- New reusable `apply`, `rotate`, `runs`, `median`, `dist2`, `occurs` and data-profile `pow` support. No grammar changes. See AI_GUIDE.md and evo_bench/ALGORITHMS.md for semantics and cross-language design references.
- Twelve compact EVO references on unchanged tasks, cases and Python sources. All 300 cases pass in both languages. EVO 1394/1389 tokens vs Python 2071/2068 (o200k_base/cl100k_base); 32.7%/32.8% fewer. Previously 1599/1587. Algorithms 308/305 vs Python 485/485.
- Both historical manifests and reference sets are retained; compare with `python -m evo_bench.compare`. Source comparisons only. Eager scans/groups may use more memory than loops; no claims of runtime speed, independent validation or model token savings.

## Changes in 0.23

- Optional brief validation diagnostics and lossless packet v1; compatible existing plain/JSON and exit codes. On 15 authored validator fixtures, o200k_base JSON 432, plain 258, brief 193, packet 198 tokens.
- Frozen retry context styles legacy/compact/focused. Initial prompts unchanged, focused uses pre-frozen adaptive EVO guide for retries only. Ten known-broken EVO starters: 14591 -> 9911 full retry-prompt tokens (-32.1%). Matched repair comparator and no untrusted execution.
- See `evo_bench/FEEDBACK.md` for tests, measurements and caveats. No model performance or provider billing claims; default remains legacy.

## Changes in 0.22

- New compact source-generation reference and deterministic category-adaptive guide, both opt-in; quick remains default. Same task/case/reference hashes and no syntax changes.
- Actual o200k_base prompt-text counts across 100 tasks: quick 141258, compact 95358, adaptive 74283 (-47.4% vs quick). Python without a teaching guide is 7252; source length alone is not total AI cost.
- Frozen guide styles in trial plans, separate matched same-model guide comparison, tests of prompt/plan identity and selected executable examples. No actual model accuracy or provider token measurements yet. See `evo_bench/CONTEXT.md`.

## Changes in 0.21

- Loopback-only Ollama adapter with installed-model digest checking and native usage capture; no downloads or cloud endpoint. Requires a reviewed, offline local server.
- Resumable paired model campaigns for Ollama or OpenAI, with bounded attempts, explicit one-call approval, immutable receipts, externally graded candidates and verdict-only repair context. Task/case/source/image identity checks guard grade mismatches.
- Matched cross-model report comparison with pending trials and missing usage preserved. See `evo_bench/CAMPAIGNS.md`. No local model, real API call or container execution occurred in development; tests use synthetic fixtures. Public corpus and language semantics unchanged.

## Changes in 0.20

- Experimental rootless Podman evaluator, immutable locally built image ID, per-case process/output caps, no local fallback. Requires a reviewed, dedicated Linux evaluator with cgroup v2, seccomp and no host secrets. No container runtime was available in development: actual isolation has not been validated. See `evo_bench/isolation/README.md`.
- OpenAI Responses first-attempt adapter, offline request preview, explicitly authorized single live request, receipt, strict candidate extraction, external-grade identity checks and ledger import. No real API call occurred; no credentials were present. See `evo_bench/MODEL_PILOT.md`.
- No language syntax, runtime algorithms or public corpus changes. The 0.19 source-token benchmark remains the baseline. This is infrastructure work, not new measured model savings.

## Changes in 0.19

- Eight general-purpose utilities without new grammar: `gcd`, `lcm`, `factorial`, `isprime`, `primes`, `base`, `reverse`, `scan`. Available in the data profile and standalone compilation; see AI_GUIDE.md.
- Nine EVO reference solutions shortened against the unchanged 100-task/300-case public corpus. Both languages passed 300/300 cases. EVO source tokens: 1599/1587 vs Python 2071/2068 (o200k_base/cl100k_base), 22.8%/23.3% lower. Algorithms: 439/434 vs Python 485/485. Run `python -m evo_bench.compare` to reproduce against archived 0.18 reference hashes.
- New offline `python -m evo_bench.trials` plan/prompt/summarize commands freeze prompts and paired schedules, validate imported attempt records, and count first/final success, retries and caller-supplied usage/cost. Missing data stays unknown. No model calls, no AI-generated candidate execution, no security sandbox or independent results.

## Changes in 0.18

- New `evo_bench/` public development corpus, 100 distinct authored task prompts and 300 explicit JSON cases (25 data, 20 algorithms, 15 math, 15 text/JSON, 15 two-file projects, 10 repairs). Each task has EVO and Python references, separated from generation prompts and hashed in a deterministic manifest.
- `python -m evo_bench.runner verify --tokens --out evo_bench_results.json` verifies trusted authored references in fresh processes. `verify-starters` checks that the 20 known-broken repair starters are detected. `prompt` returns the task and selected starter only; `schedule` creates a seeded trial order. No model calls or external sandbox. `run` requires explicit --trusted-local; never use that local runner for untrusted AI output.
- Initial authored references pass 300/300 cases in each language; 20/20 broken starters detected. Source-token totals 1821/1812 EVO, 2071/2068 Python (o200k_base/cl100k_base). Algorithms alone are longer in EVO on these sources; see category results in EVO-Bench README.
- All public fixtures and references are available for inspection; they are not independent or hidden. An external held-out collection and actual model trials remain pending. See `evo_bench/PROTOCOL.md`. This milestone changes no runtime syntax.

## Changes in 0.17

- New JavaScript-inspired `x??fallback`: evaluates x once, returns it unless exactly null; evaluates fallback only if null. Preserves false, zero, empty strings/collections, and propagates errors. Right-associative, below or and above !? (which still handles exceptions, not null). Works with data profile and standalone compilation.
- `python evo.py stream file.evo --profile data` reports compiler checkpoints at LF/CRLF-terminated line boundaries, then final validation. Python API `evo_stream.Stream.feed(chunk)` returns events; `finish()` checks the remaining tail and optional policy. `pending` recognizes an open suite or missing try handler; it is not acceptance. Early syntax failure ends the stream. 64 KiB / 256-line cap. Recompiles committed prefixes; no execution, dependency reads, unrestricted grammar masking or incremental AST reuse.
- `syntax-fix file.evo --max-edits 2|3` opt-in searches for a unique minimum set of missing colon insertions (at most 512 candidate checks); refuses ambiguous, budget-exhausted or invalid proposals. Default still one edit, preview only unless --apply.
- `benchmark_stream.py`: three equivalent null-default function snippets on a shared JSON domain, 27/27 tokens EVO 0.17, 45/45 previous EVO syntax, 58/58 Python and 29/29 JavaScript. All four passed 17 cases each locally (Node needed for JS). Previous syntax uses current compatible runtime; repeated lookup only for plain maps in the test. Eight streaming cases and six multi-repair cases verified. No provider-token or model correctness claim.

## Changes in 0.16

- `python evo.py constrain request.json --profile data` accepts a JSON request with a fixed source prefix, 1–128 candidate suffix strings and optional reference source. Validates complete candidates with the real compiler, optional data policy and optional exact AST/source-metadata match. Emits a trie of real tokenizer IDs and sorted accepted candidates, with diagnostic codes for rejected choices. `--encoding o200k_base|cl100k_base`; `--emitted ID ...` returns the next permitted IDs and terminal candidate index. This is finite-menu constrained decoding infrastructure, not an unrestricted grammar mask or a live model integration.
- `python evo.py syntax-fix file.evo` previews a unique missing block-colon insertion only when an indented suite already exists and the complete revised candidate passes the parser. Optional `--profile data`, `--json`, `--apply`. Invalid or ambiguous candidates are left unchanged; no execution or dependency reads.
- `benchmark_constrain.py` enumerates all finite valid trie paths, verifies exact suffix round trips and expected outputs on trusted fixtures. For each of both tokenizers: 10 of 23 continuations accepted, 13 rejected, 34 trie nodes. Six colon repairs verified; six cases deliberately not edited.
- No unrestricted grammar-constrained generation or model-provider token savings are claimed.

## Changes in 0.15

- Compact untyped expression functions: `add(a,b)=a+b` is equivalent to `fn add(a,b)=>a+b`; optional defaults, named scope and exports are preserved. The old syntax remains valid. Typed and block declarations use `fn`. Previously invalid call-shaped assignment is now declaration syntax.
- `python evo.py optimize file.evo` (optional tiktoken) previews a bounded local search. Candidate edits preserve the generated Python AST, source-line mapping, import/export metadata and native tests; neither tokenizer count may increase, at least one must decrease. `--json` returns the proposed source and measured counts; `--apply` explicitly writes the entry file after checking it is unchanged. No source execution or dependency loading. Not a global minimum or equivalence proof for source-introspecting programs.
- `benchmark_optimize.py`: 14 existing examples and 8 deliberately verbose examples retained identical generated AST and output. Canonical code went from 779/777 to 775/774 tokens; verbose code 149/149 to 103/103 (o200k_base/cl100k_base). These corpora are small and hand-selected.
- `benchmark_crosslang.py`: five small-integer function snippets, EVO 45/44, Python 64/64, JavaScript 76/76, Julia 47/46, Rust 104/101. EVO/Python/JavaScript each pass 20 cases locally (Node needed for JS); Julia/Rust lexical reference only. Shared input domain, differing type guarantees, no invocation harness or model trials. No full-language ranking.
- Actual token-level constrained decoding and external model trials remain pending; optimization uses the real parser after generation.

## Changes in 0.14

- `python evo.py validate file.evo` or `validate - --profile data` accepts a candidate and emits compact machine-readable compiler/policy diagnostics (or low-token text with `--plain`). No execution or dependency reads. This is a parser-backed post-generation gate, not token-level grammar-constrained decoding.
- `python evo.py limit file.evo --json` runs the data profile in a fresh Linux process, with configurable wall-clock, CPU, address space and per-stream output limits. Optional `--test`. Defaults 3 seconds, 2 CPU seconds, 128 MiB and 64 KiB respectively, and 256 KiB source cap. Non-Linux fails closed. **Not a secure sandbox:** no filesystem/network isolation; trusted code only.
- `python benchmark_limits.py` measures compact JSON, pretty JSON and plain feedback tokens on identical diagnostics and verifies resource limits and example output. These are local measurements, not model usage.
- Offline evaluator supports `--profile data --bounded` on Linux. Independent AI trials and token-constrained generation remain future work.

## Changes in 0.13

- Added `grammar.ebnf` and `python evo.py spec` with machine-readable lexer, operator precedence, type and policy facts. EBNF documents the hand-written parser with contextual constraints; it is not a generated parser or an exhaustive proof of grammar equivalence.
- Added compact `AI_QUICK.md` (`python evo.py guide`) for agent context; use the full guide for detailed semantics.
- New `python evo.py audit file.evo` (optional `--json`) and `run/test file.evo --profile data`. The opt-in data profile rejects imports, file/host names, unapproved attributes and unknown generated AST constructs before execution. It runs the emitted body with a reduced builtins/helper namespace, including in-memory JSON/CSV/regex. **Not a security sandbox**; no resource limits or isolation. Run only trusted source.
- `python benchmark_context.py` measures guide/grammar token lengths; 12 trusted examples match between normal/data execution, 2 file-access examples and 12 adversarial policy cases are rejected. This is a regression suite, not a security certification or model-generation benchmark.
- Added a competitive evaluation protocol and optional guide/profile metadata to the offline evaluator. External compiler and independent model trials remain pending.

## Changes in 0.12

- Static analysis follows the local dependency graph without execution. It resolves known exported signatures and values through module aliases and literal bracket access. Stable imported aliases can also be analyzed inside named functions; uncertain rebinding and branches remain conservative.
- New diagnostic E106 identifies unknown public module members. Diagnostic JSON includes hints and, for eligible misspellings, a candidate token edit. Plain lint remains compact; `--hints` adds guidance.
- New `python evo.py fix file.evo` previews a repair diff; `--apply` explicitly writes the entry file. Only uniquely one-edit-away dot member names are candidates, and the planner reparses and relints each edit, accepting only a strict reduction in diagnostics with no new ones. It refuses ambiguous edits, repeated targets on one line, bracket access and special collection method names. It does not repair dependencies implicitly or execute code. Candidate repairs still require human/agent review and tests.
- `python benchmark_repairs.py`: 6 hand-authored typo cases repaired and verified by execution, 5 deliberately refused. Across 11 primary diagnostics: plain 202, with hints 280, compact JSON 549 tokens on either tokenizer. These are feedback lengths, not model repair-token savings.
- `python benchmark_agents.py`: permanent three-function lexical reference against ilo, toke, AILANG and Python. Identical tokenizers; EVO 26/26, ilo 28/26, Python 31/31, AILANG 49/49, toke 78/77 (o200k_base/cl100k_base). 18 EVO/Python runtime cases passed. External-language snippets are not execution-verified and differ in type guarantees; do not claim a full-language ranking.

## Changes in 0.11

- Optional prefix types on named function parameters and returns: `fn int add(int a,int b=2)=>a+b`. Runtime checks enforce these contracts on direct, indirect, imported and standalone calls. Untyped functions keep their existing behavior. Types are shallow; no typed variables or generics.
- New nonexecuting `python evo.py lint file.evo` (or `--json`) uses conservative inference on straight-line code and reports original file/line with codes E101–E105. The syntax-only `check` command remains compatible. Lint is deliberately opt-in and not a full static type checker.
- The compiler directly folds literal-boolean ternaries and left-hand literal-boolean logical operations, preserving short-circuit semantics and parsing the skipped branch. Python already optimizes some such cases; no runtime speedup is claimed.
- Run `python evo.py test native_tests/types.evo` and `python benchmark_types.py`. All 30 runtime comparisons (including deliberate contract failures) and 10 lint cases matched. Source tokens o200k_base/cl100k_base: EVO 179/179, Python 332/336, JavaScript 321/309. Comparisons use explicit runtime guards and a common small-integer/string/list domain, not Python/TypeScript annotations alone. Six diagnostics use 100 tokens in plain format vs 178 in compact JSON with either encoding. Diagnostic length is not model repair-token usage.

## Changes in 0.10

- Added expression-only anonymous functions `x=>x*2`, `(a,b)=>a+b`, and `()=>42`, with lexical closures, first-class callbacks and immediate invocation when parenthesized.
- Named functions support trailing positional defaults, e.g. `fn scale(n=2)=>x=>x*n`. Defaults evaluate once at definition time; mutable defaults are shared between calls, as in Python.
- Added four dependency-free standard utilities: `fold(values,initial,fn)`, `chunks(values,size)`, `partition(values,fn)`, and `clamp(value,low,high)`. Existing implicit-item collection expressions still use `it`.
- Run `python evo.py run examples/functions.evo` and `python evo.py test native_tests/functions.evo`. Use `python benchmark_functions.py` with tiktoken and Node.js for the verified source-token comparison. All 36 executions matched. Function totals o200k_base/cl100k_base: EVO 70/70, Python 75/75, JavaScript 77/77. Utility totals: EVO 129/129, Python 214/215, JavaScript 220/220. Complete source includes imports and output code; the small shared-domain research corpus is not a general language or AI-generation benchmark.
- Added two offline evaluation pilot tasks for the new collection primitives. No independent model-generation experiment has been run.

## Changes in 0.9

- Added local modules: `import pricing` and `import pricing as p` load sibling `pricing.evo`. Repeated imports share one module instance per execution; the compiler checks the dependency graph before running and rejects circular imports. Standalone compilation embeds dependencies.
- Added indexed writes such as `xs[0]++`, `stock["tea"]-=2`, and `m["items"][1]=5`. Index expressions in augmented assignments are evaluated once.
- Run `python evo.py run projects/inventory/main.evo` for a multi-file example and `python benchmark_modules.py` for actual token counts and executable comparisons. All 24 executions matched. Both encodings (o200k_base and cl100k_base) gave the same totals: indexed writes EVO 88, Python 106, JavaScript 99; modules EVO 69, Python 73, JavaScript 91. All source files and output formatting code are counted; this is a small selected corpus, not a general model-performance claim.
- Added `evaluation/` with four pilot tasks and an offline candidate evaluator. It separates source tokens, optional actual provider generation/repair counters, correctness and runtime. No AI model has been evaluated yet.
- Local modules have a flat directory layout, no package manager, no wildcard imports or automatic test discovery. Exported names are top-level direct assignments and functions not starting with underscore. Imports are not automatically re-exported. Read-only module bindings may reference mutable lists/maps. Import math remains supported. See AI_GUIDE.md.

## Changes in 0.8

- Added `!?` (lazy error fallback), `try/catch/finally`, `assert`, `throws`, and named native test blocks. `python evo.py test path.evo` runs tests with pass/fail reports and a nonzero failure exit status.
- Uncaught runtime errors now map generated Python frames to original EVO source lines. Assertions remain active in optimized Python and test bodies are not run during normal execution.
- Run `python benchmark_reliability.py` with tiktoken, Node.js and Perl. All 44 executions had the expected output or test verdict, including intentionally failed cases. Recovery totals o200k_base/cl100k_base: EVO 139/139; Python 201/201; JavaScript 184/184; Perl 249/249. Tests: EVO 61/61; Python 184/168; JavaScript 156/156; Perl 124/124. Test-runner setup is included; no AI repair-token measurement yet.
- Added `examples/recovery.evo` with paired Python reference and `native_tests/safe.evo`. Native tests share global state; typed catches remain future work.

## Changes in 0.7

- Added `text~pattern`, `rx.scan` and `rx.replace`, with full matches and literal replacements.
- Added UTF-8 `csv.read`, `csv.parse`, `csv.stringify`, `csv.write`: header validation, quoting, embedded newlines, explicit separators and row-width checks. Parsed cells are strings; convert numeric values explicitly.
- Run `python benchmark_text.py` with tiktoken, Node.js, Perl and pandas. All 54 executions matched expected results across nine regex and six CSV cases. Regex totals o200k_base/cl100k_base: EVO 199/199; Python 292/292; JavaScript 268/259; Perl 409/400. CSV: EVO 157/162; Python 313/313; pandas 295/297.
- Added `examples/codes.evo` with CSV fixture and Python reference. Standalone compilation does not need pandas or third-party regex libraries. No universal efficiency or model-generation claim.

## Changes in 0.6

- Added `@` (dot and matrix product), `.*` (elementwise/scalar multiplication), `.T` (transpose), and `.shape` (dimensions). Native numeric lists, no NumPy dependency.
- Validates numeric values, rectangular shape and matching dimensions. Exact integer arithmetic; floating-point products and dot sums use exact rational accumulation followed by one rounding step.
- Run `python benchmark_matrix.py` with tiktoken, NumPy and Node.js. All 48 executions across EVO, pure Python, NumPy and JavaScript matched expected outputs. Totals o200k_base/cl100k_base: EVO 230/230; Python 344/344; NumPy 354/354; JavaScript 470/470.
- Added `examples/linear.evo` with paired Python reference. Selected small integer cases measure source tokens; these are neither BLAS speed nor model-generation benchmarks.

## Changes in 0.5

- Added `|`, `&`, `\` and `^` for ordered, duplicate-free union, intersection, difference and symmetric difference. Numeric subtraction is unchanged.
- Added `xs.zip(ys)` for pairs up to the shorter input and `xs.flat` for one-level list flattening.
- Run `python benchmark_sets.py` with tiktoken, Node.js 24+ and Perl (JSON::PP/List::Util with zip_shortest). All 72 executions matched expected results. Totals o200k_base/cl100k_base: EVO 350/348; Python 677/675; JavaScript 556/555; Perl 979/975.
- Added `examples/access.evo` with paired Python reference. The selected JSON-output cases cover common scalar types and stable collection order; no general efficiency or model-generation claim.

## Changes in 0.4

- Added `asc` and `desc` for stable nonmutating sorting (with optional key expressions), `unique` for first-occurrence deduplication, and `find` for short-circuit predicate search.
- Measured spelling candidates: `unique` consumes fewer tokens than `uniq` in the selected programs.
- Run `python benchmark_collections.py` with tiktoken, Node.js 24+ and Perl with JSON::PP/List::Util. All 48 executions across EVO, Python, JavaScript and Perl matched expected results. Totals o200k_base/cl100k_base: EVO 229/229; Python 342/342; JavaScript 338/338; Perl 440/434. These selected JSON-output cases cover a shared numeric/string domain.
- Added `examples/priority.evo` and the paired Python reference. This composes stable deduplication, sorting and search in one complete program.

## Changes in 0.3

- Added `xs.stats`, `xs.freq`, and their projected/guarded forms.
- Stats computes count, sum, min, max and mean in one traversal; integer/rational accumulation avoids cancellation errors and supports empty inputs.
- `python benchmark_data.py` compares eight complete JSON-output programs using EVO, Python, JavaScript and SQLite (requires tiktoken; uses Python sqlite3 and optionally Node.js). In the selected cases, all 32 executions matched the specified output and EVO used 141 tokens with both encodings, vs Python 339/331, JavaScript 456/452, SQLite 408/405.
- These source counts do not measure generation speed or universal efficiency. SQL driver excluded from SQL counts; numeric cases share a safe comparison domain.

## Changes in 0.2

- Added stable grouping and short-circuit quantifiers: `xs.group(expr)`, `xs.any(pred)`, `xs.all(pred)`.
- The canonical syntax is selected from measured alternatives inspired by multiple languages.
- Run `python benchmark_candidates.py` after installing `tiktoken==0.12.0` and Node.js 24+ for the JavaScript references. Nine complete JSON-output programs measure 172/172 EVO tokens, 262/262 Python tokens and 213/211 JavaScript tokens with o200k_base/cl100k_base. All 27 executions matched the specified output. The sample does not establish general superiority or AI generation performance.

## Changes in 0.1.1

- Logical negation aliases now have identical precedence.
- Ambiguous chained comparisons and overflowing float literals produce explicit syntax errors.
- Structural syntax diagnostics report original EVO line numbers; common runtime errors use the CLI error format.
- Regression tests cover these cases and standalone compilation.

## Workstreams

| Workstream | Implemented now | Still experimental |
|---|---|---|
| 0.1 Grammar and execution | Dedicated lexer, Pratt expression compiler, indentation-based statements, diagnostics, run/check/lint CLI and optional function contracts | Full formal grammar, comprehensive static type checker, independent AST interpreter |
| 0.2 Standard library | Lists/maps, aggregation, text/JSON files, standard numeric functions, math | Networking, GUI, databases, concurrency, package system |
| 0.3 Transpiler and optimization | Standalone Python output, half-open ranges, guarded fused aggregation, literal-boolean folding | Native compiler, broader optimizer passes, standalone source maps, performance guarantees |
| 0.4 Comparisons | Fourteen complete executable programs, paired Python references, sixty-nine test methods, optional token counts | Blind model evaluations, larger programs, hidden tests, other runtimes |

## First program

```evo
fn double(x)=>x*2
values=[-2,1,3,4]
print values.filter(it>0).map(double(it))
print values.sum(it*it if it>0)
```

Output:

```
[2, 6, 8]
26
```

## Files

- `evo.py`: compiler front end and command line.
- `evo_runtime.py`: runtime helpers, function contracts and UTF-8/JSON I/O.
- `evo_lint.py`: optional nonexecuting, module-aware static analysis.
- `evo_policy.py`: restrictive data-profile audit and namespace.
- `grammar.ebnf`, `evo_spec.py`, `AI_QUICK.md`: grammar, manifest and compact agent context.
- `evo_repair.py`: review-first candidate typo repairs.
- `AI_GUIDE.md`: English language specification intended for coding agents.
- `EXPERIMENTS.md`: candidate-instruction design and validation protocol.
- `examples/`: EVO and corresponding Python code plus fixture files.
- `test_evo.py`: executable tests.
- `benchmark.py`: source metrics, output checks and local timing.
- `benchmark_candidates.py`: actual token counts and cross-language JSON-output checks for collection candidates.
- `benchmark_data.py`: four-language data-operation comparison and lexical candidates.
- `benchmark_collections.py`: sorting, deduplication and search comparisons including Perl.
- `benchmark_sets.py`: ordered set algebra, pairing and flattening comparisons.
- `benchmark_matrix.py`: numeric array comparisons including NumPy.
- `benchmark_text.py`: regular expression and CSV token comparisons.
- `benchmark_reliability.py`: recovery and named-test token comparisons.
- `benchmark_modules.py`, `benchmark_functions.py`, `benchmark_types.py`: modules, higher-order utilities and runtime contracts/static diagnostics.
- `benchmark_agents.py`: same-tokenizer snippets for AI-oriented languages (external references lexical only).
- `benchmark_repairs.py`: verified and deliberately refused repair scenarios.
- `benchmark_context.py`: guide token counts and data-profile regression.
- `native_tests/`: example native EVO tests.
- `AGENTS.md`: lightweight instructions for coding agents.
- `LICENSE`: MIT license.

## Initial measured results

Six selected complete EVO programs matched their paired Python outputs. On the first local tokenization run, EVO used 324 tokens versus Python’s 384 (15.63% fewer) with o200k_base, and 324 versus 382 (15.18% fewer) with cl100k_base. These are source token counts on a small, selected sample—not AI generation speed or correctness rates.

## Authors

EVO is a human–AI collaborative project, created by **ribamur338-hash** with **ChatGPT (OpenAI)** as AI co-author and development collaborator. See [AUTHORS.md](AUTHORS.md) for contribution credits.

## License

MIT; see LICENSE.

## Scientific status

The previous experiments used selected fragment syntax and demonstrated up to approximately 29% fewer tokens for a best-per-family mixture, not a fully integrated program or model-generation benchmark. This release converts a conservative subset of that design into executable software.

EVO is not production-ready. It is an experiment; it does not yet claim to beat Python in runtime, generated correctness, or development time.
