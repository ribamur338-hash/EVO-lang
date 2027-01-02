# Instructions for AI coding agents

EVO is an experimental AI-first programming language. Read AI_GUIDE.md
before generating EVO source. Do not invent executable features: proposed
syntax belongs in EXPERIMENTS.md until implemented and tested.

- Run `python evo.py check path/to/program.evo` to validate syntax; use `python evo.py lint path/to/program.evo` for optional conservative static diagnostics.
- Run `python evo.py run path/to/program.evo` only for trusted source.
- Run `python -m unittest -v` after changing the implementation.
- Run `python benchmark.py` to compare complete programs with Python.
- Optional: `python benchmark.py --tokens` uses installed tiktoken.
- Compare equivalent complete programs in any relevant languages, using actual
  tokenizers (not character counts alone). Prefer the lowest-token reliable
  syntax; invent new candidates if existing commands are less efficient.
- Run `python benchmark_candidates.py` for collection candidates (tiktoken and
  Node.js are optional research dependencies).
- Run `python benchmark_data.py` for stats/frequency candidates; include SQL
  as a reference where applicable and report numeric-domain limitations.
- Run `python benchmark_collections.py` for sorting, deduplication and search;
  include equal-key stability, empty inputs and short-circuit tests.
- Run `python benchmark_sets.py` for set algebra and collection composition;
  verify duplicate handling, operand order, precedence, equality and empty inputs.
- Run `python benchmark_matrix.py` for matrix operations; verify dimensions,
  empty vectors, numeric precision and shared-domain reference semantics.
- Run `python benchmark_text.py` for text and CSV; check malformed inputs,
  quoting, Unicode, literal replacement and file round trips.
- Run `python benchmark_reliability.py` for error recovery and named tests;
  verify lazy evaluation, failure verdicts and original source lines.
- Run `python benchmark_modules.py` for complete multi-file programs and indexed writes; count every source file and test dependency errors.
- Run `python benchmark_functions.py` for functions and standard utilities; compare complete programs and verify callback evaluation, default semantics and empty inputs.
- Run `python benchmark_types.py` for runtime contracts, static diagnostics and syntax-token candidates. Compare guards, not annotations alone.
- Run `python benchmark_agents.py` for same-tokenizer AI-oriented language snippets; distinguish executed references from lexical-only ones.
- Run test_evo_036, test_spans, benchmark_spans.py and benchmark_extensions_036.py for sequence kernels, mask round trips and typed-call dispatch. See evo_bench/EXTENSIONS_036.md.
- Run test_evo_035 and benchmark_text_035.py for bounded optimizer work reuse, whole-match and literal regex semantics, and CSV stream/read and write validation. Run benchmark_text.py and benchmark_optimize.py for executed reference and source-token checks. See evo_bench/TEXT_035.md.
- Run test_evo_034 and benchmark_matrix_034.py for exact dot/elementwise rounding, sparse rows, ordered union and list chunking; see evo_bench/MATRIX_034.md. Run benchmark_matrix.py for executed cross-language source comparisons.
- Run test_evo_033 and benchmark_numeric_033.py for exact products, integer stats, radix conversion, and private intake/prompt boundaries. Run benchmark_numeric_languages_033.py for shared-domain executed source comparisons. See evo_bench/HELDOUT_033.md; never put actual held-out cases or grades into generation prompts or this repository.
- Run test_evo_032 and benchmark_exact_032.py for strict evaluator request/output, readiness evidence and exact streaming arithmetic; see evo_bench/SAFETY_032.md. Do not run untrusted source on the host.
- Run test_evo_031 and benchmark_compiler_031.py for frozen lean generation/retry context, lexical stream reuse, and compiled-code reuse; see evo_bench/LEAN_031.md.
- Run test_evo_030 and benchmark_dynamic.py --tokens for combinatorics, cache semantics, subsequences, edit distance, subset sum and knapsack; see evo_bench/ALGORITHMS_030.md.
- Run test_evo_029 and benchmark_graphs.py --tokens for directed graph traversal, shortest paths, cycle detection and shared-domain source comparisons; see evo_bench/ALGORITHMS_029.md.
- Run test_evo_028 and benchmark_search_matrix.py --tokens for exact matrix arithmetic, binary search, stable partial selection and sorted merge; see evo_bench/ALGORITHMS_028.md.
- Run test_evo_027 and benchmark_algorithm_runtime.py for exact numeric and streaming algorithm regressions; see evo_bench/ALGORITHMS_027.md. Separate timing and traced allocation results from source token counts.
- Run test_evo_026 for frozen escalating retries, exact starter deduplication, and mocked campaign resume; see evo_bench/ESCALATING.md. Report fallback overhead separately.
- Run test_evo_025 for selective guidance, conservative fallback and frozen-plan regressions; see evo_bench/SELECTIVE.md. No guide accuracy claim from offline counts.
- Run test_evo_024 for numeric-domain, callback and standalone algorithm regressions; see evo_bench/ALGORITHMS.md.
- Run test_evo_023 and `python -m evo_bench.feedback_bench` for lossless packet and retry-context regression; see evo_bench/FEEDBACK.md.
- Run test_evo_022 and `python -m evo_bench.context` for context measurements; compare guide variants only with matched real model trials.
- Run test_evo_021 for mocked resumable model/repair campaigns and paired comparisons; see evo_bench/CAMPAIGNS.md. Never execute candidates outside reviewed isolation.
- Run test_evo_020 for mocked API/isolator contracts; never claim rootless isolation or real provider use has been verified from those tests. See evo_bench/isolation/README.md and MODEL_PILOT.md.
- Run `python -m evo_bench.compare` to compare archived 0.18, 0.19, 0.24, 0.27, 0.28, 0.29, 0.30, 0.31, 0.32, 0.33, 0.34 and 0.35 references on fixed tasks/cases. Offline trial ledgers are caller-supplied, not independently verified.
- Run `python -m evo_bench.runner verify --tokens --out evo_bench_results.json` and `verify-starters` for the public development corpus; never describe it as an independent model trial.
- Run `python benchmark_stream.py` for equivalent null-default snippets, line checkpoints and opt-in multi-colon repair; do not claim model consumption savings.
- Run `python benchmark_constrain.py` for finite trie paths and conservative syntax repair; do not claim unrestricted grammar decoding or model usage.
- Run `python benchmark_optimize.py` and `python benchmark_crosslang.py` for actual token counts and output regression; distinguish Julia/Rust lexical references from executed cases. Preview optimizer changes before applying.
- Run `python benchmark_limits.py` on Linux for feedback lengths and resource limits; the validation gate is not token-constrained decoding.
- Run `python benchmark_context.py` for guide-token and restricted-profile regression; never describe this as a secure sandbox.
- Run `python benchmark_repairs.py` for candidate repair and refusal cases. Preview `fix` before using explicit `--apply`.
- Run native tests in safe.evo, functions.evo and types.evo.
- See evaluation/README.md for the offline AI evaluation pilot; do not treat source token counts as provider usage.
- Measure correctness, total generated tokens, repair attempts and runtime
  separately. Do not make broad performance claims from small samples.
- Maintain documentation in English and prefer one canonical syntax per
  operation, removing ambiguity before adopting new instructions.

The runtime is Python-backed and is not a security sandbox.
