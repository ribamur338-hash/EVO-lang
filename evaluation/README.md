# AI evaluation pilot

This is an offline evaluator, not an actual model benchmark. The six public
tasks in tasks.json are a smoke-test corpus, not held-out test data. Never
execute untrusted generated code: subprocess timeouts do not provide isolation.

For a real experiment, freeze the task set and language guides, use identical
model/version/settings and compute budgets, randomize task/language order,
repeat each trial, and reserve independently authored held-out tasks. Record
first-attempt success, final success, repair attempts and total input/output
tokens separately. Include guide and prompt tokens; report cached tokens
separately where the provider supplies them. Measure wall time and runtime
independently. Do not mix tokenizer counts with billed API usage.

Prompt each model to write only a function called solve, no output, in a single
file. Supply the selected task's prompt, not its cases, and the language guide
for EVO. Use equivalent compact Python guidance for the baseline.

    python evaluation/evaluate.py positive_sum evo path/to/solution.evo
    python evaluation/evaluate.py positive_sum python path/to/solution.py

Requires tiktoken for source token counts. Each independent case gets a fresh
process and a 5-second timeout. The program must emit one JSON result from the
harness; correctness is based on strict JSON values, not formatting. The
reported elapsed seconds include process startup and harness overhead.

Optional `--lint` for EVO performs a nonexecuting lint preflight before
the runtime cases and records exit status, plain feedback, feedback-token
counts and elapsed time separately. Runtime cases still run so static
diagnostics and actual correctness can be compared. A missing preflight is
null, and feedback length never substitutes for provider repair counters.

Optional --usage usage.json accepts actual model-provider counters in this shape:

    {"generation_input_tokens":100,"generation_output_tokens":30,
     "repair_input_tokens":0,"repair_output_tokens":0,"repair_attempts":0}

The numbers above are illustrative, not measured. Missing usage is stored as
null, never as zero. The evaluator does not call an AI or collect provider
metadata automatically. It does not measure model reasoning or hidden tokens
unless included in the caller's counters. Use an external isolated environment
for actual untrusted model candidates.

For EVO, optional --guide quick or --guide full records the selected reference's
token length (not actual prompt/provider usage). Optional --profile data runs
trusted candidates under the restricted data profile, not a sandbox.
See COMPETITIVE.md for the planned version-pinned cross-language trial protocol.

Optional `--profile data --bounded` selects the Linux resource-limited worker for
trusted EVO candidates, not an external security sandbox. The same strict JSON
case comparisons apply; the Python baseline is unchanged.
