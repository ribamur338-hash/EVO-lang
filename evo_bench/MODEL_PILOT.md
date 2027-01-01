# First-attempt real-model pilot (0.20)

The adapter targets OpenAI Responses API, with an explicit one-request
invocation. It never executes model output; use a separately provisioned,
reviewed evaluator (isolation/README.md). No API key or real response was
available in development. Tests inject fixture responses; no model benchmark
has been performed. No automatic retries or multi-attempt orchestration yet.

On a separate API client account, install the official SDK:

    python -m pip install openai

Configure OPENAI_API_KEY securely in the environment (never source code,
plan, receipts, evaluator, or chat). Select a currently available model ID,
preferably a pinned snapshot. Use a provider project with a spending limit
appropriate for your experiment. The single call cap is not a monetary cap;
input/output prices and usage vary. The adapter limits output to at most
8192 tokens and uses provider defaults, no external tools, store=false.
This setting does not promise zero retention. No price estimate is invented.
See https://developers.openai.com/api/docs/guides/migrate-to-responses
and https://developers.openai.com/api/docs/guides/token-counting.

    python -m evo_bench.trials plan --provider openai --model MODEL_ID --kind model --task size --repeats 1 --max-attempts 1 --max-output-tokens 1024 --out plan.json
    python -m evo_bench.model request plan.json T0001

Preview is offline and non-billable. After explicit budget approval:

    python -m evo_bench.model generate plan.json T0001 --live --out T0001-receipt.json
    python -m evo_bench.model extract plan.json T0001-receipt.json --out T0001-candidate.json

The receipt contains frozen request, raw response, returned model, provider
usage and parsed candidate (or error status). Protect these files. The
output path is reserved before sending, then updated atomically; an uncertain
request must be reconciled with provider billing before trying again. Do not
repeat a trial with another receipt path. The unit test substitute is not
evidence of a real model call. A candidate is strict JSON with exact file
names, no fences or duplicate keys; invalid output is a failed attempt.
No source execution is performed during parsing.

Transfer only candidate JSON (not credentials or raw model receipts) to
the separate reviewed evaluator used for both languages. Read task/language
from the plan to build the corresponding isolated command; transfer grade
back to the API client. Then:

    python -m evo_bench.model record plan.json T0001-receipt.json --grade grade.json --out T0001-record.jsonl

For invalid candidates omit --grade. A completed valid candidate requires a
matching external grade. Repeat for T0002, combine the JSONL records, and
run the existing trials summarize command. Cost stays null; genuine provider
receipts and independent evaluator provenance should be preserved separately.
Hash checks detect accidental mismatch, not malicious fabrication. A provider
error with uncertain billing is not automatically converted to a scored
record; reconcile it manually. The public development corpus is not a
held-out evaluation. A wider trial, independent tasks, repair loop and
external security validation remain future work.
