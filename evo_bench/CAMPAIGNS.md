# EVO 0.21 — resumable paired model campaigns

The campaign controller supports OpenAI Responses and an installed Ollama
model on the local loopback API. No model was installed/accessible during
development, no real model calls were made, and Podman isolation is still
unverified. Tests use synthetic provider responses and imported fake grades,
not performance evidence. The public corpus remains dev-0.19.

## Local Ollama preparation

On the separate API-client machine, install Ollama and a local model of your
choice, verify the model license, and configure its server in local-only
mode with cloud features disabled and outbound network blocked. Never expose
the generation API to untrusted clients. Loopback-only transport and model
digest checks are useful but do not prove the server performs local
inference. Use the official server; don't forward the port to cloud services.
No model download is performed by this adapter.

    curl http://127.0.0.1:11434/api/tags

Choose an installed explicit model:tag and its full digest. Save JSON settings
in ollama-settings.json:

    {"model_digest":"REPLACE_WITH_FULL_SHA256","num_ctx":8192}

The context window must fit the frozen prompt, repair source and output.
Ollama uses model defaults except the requested context and output cap.
Provider defaults and context truncation may differ; audit these for
scientific comparisons. Docs: https://docs.ollama.com/api/generate and
https://docs.ollama.com/faq.

## Plan and initialize

    python -m evo_bench.trials plan --provider ollama --model MODEL:TAG --kind model --task size --repeats 1 --max-attempts 3 --max-output-tokens 1024 --settings ollama-settings.json --out plan.json
    python -m evo_bench.campaign init run-a plan.json --image sha256:REVIEWED_EVALUATOR_IMAGE_ID

Use the exact reviewed local evaluator image ID (see isolation/README.md).
For OpenAI, choose provider openai, a pinned model ID and omit --settings;
configure OPENAI_API_KEY securely as described in MODEL_PILOT.md. Keep the
model client and external evaluator on separate accounts/machines.

## Resume the next step

    python -m evo_bench.campaign next run-a

The next action is generate, grade, uncertain or complete. Generation
preview is offline, including the exact repair prompt. Each live invocation
authorizes exactly one request, never bulk or automatic retries:

    python -m evo_bench.campaign generate run-a --live
    python -m evo_bench.campaign extract run-a --out candidate.json

Only if a candidate awaits grading, transfer candidate.json to the reviewed,
dedicated evaluator. Follow the task/language shown by next (example size):

    python -m evo_bench.isolated size python candidate.json --image sha256:REVIEWED_EVALUATOR_IMAGE_ID --reviewed-isolation --smoke-report isolation-smoke.json --review-report isolation-review.json --out grade.json

Return the grade, not credentials, raw receipts or evaluator answers:

    python -m evo_bench.campaign grade run-a grade.json
    python -m evo_bench.campaign next run-a

The controller reconstructs progress from exclusive per-attempt receipts and
grades. A pass or terminal provider error stops that trial; failed/invalid
or timed-out candidates receive a repair attempt if the plan allows it.
Repair feedback is a verdict and, if valid, the previous complete file map;
no hidden inputs, expected/actual outputs or raw runtime diagnostics. Up to
five attempts and 8192 output tokens per request; the repair prompt is capped
at 64 KiB. Larger prompts stop rather than silently truncate. A reserved but
uncertain request blocks continuation: reconcile manually, do not delete the
receipt or repeat blindly. No automatic financial cap; each remote call
requires explicit budget approval. A controller never launches untrusted code.

The grader hashes task, cases, source, image and language. This detects
accidental mismatch, not fabricated evidence. The evaluator still requires
independent validation. Do not mix 0.20 grades lacking case/task hashes with
0.21 campaigns.

## Report and compare

    python -m evo_bench.campaign report run-a --out run-a-report.json
    python -m evo_bench.model_compare run-a-report.json run-b-report.json --out comparison.json

Run B must have identical publicly authored task/case hashes, exact
prompts, pair set, seed/repeats, evaluator image and attempt/output limits.
Provider settings are retained and may differ. Do not mix synthetic with
actual-model reports. Pending runs remain visible, not removed from
denominators. The report counts first/final success, repairs, matched
pairs, and provider-supplied usage, including retries. Missing usage
and monetary costs remain null. Native token counts are meaningful for
EVO-vs-Python comparisons within the same model, not normalized across
different tokenizers. Do not infer universal savings or cost reduction.
