# EVO 0.23 — compact diagnostics and repair context

No syntax or public task/case/reference changes. Quick generation guides
and legacy retry prompts remain defaults. All new modes are opt-in.

## Validation feedback

    python evo.py validate file.evo --profile data --brief
    python evo.py validate file.evo --profile data --packet
    python evo.py validate file.evo --profile data --plain

Brief mode retains line, code and diagnostic-specific information, shortening
only fixed diagnostic phrases. It does not interpret arbitrary error text.
Packet v1 is a machine-readable, lossless array of rows, [] means OK:
[line,code,payload]. Unknown line is null. Error messages for S101 and
unknown codes are carried as-is. The exact fixed messages for P101 and S102
are encoded with tags; P102/P103/P104 keep the dynamic payload, and a fourth
field 0 marks a verbatim fallback for unmatched templates. Use
evo_feedback.decode(json.loads(packet)) for the original validation object.
Use brief for model-readable text; packet assumes decoder/known codebook.
Neither mode executes source or resolves dependencies, and data policy is
not isolation. No change to exit codes; old JSON and plain remain supported.

## Retry styles

    python -m evo_bench.trials plan --provider openai --model MODEL_ID --kind model --task size --repeats 1 --max-attempts 2 --repair-style focused --out plan.json

Legacy retains the previous retry wording. Compact trims the repeated
instruction and includes the same exact candidate JSON and failure verdict.
Focused also replaces the EVO retry guide with the pre-frozen category-
adaptive guide from 0.22. Initial generation prompts are identical across
the three repair styles, and Python retries never add an EVO reference.
Focused can omit general topics; accuracy is unverified. On invalid model
output there is no candidate code to carry forward. Old plans without
repair_style are interpreted as legacy; receipts remain reproducible.
No expected outputs, private cases, actual outputs, raw stderr or arbitrary
evaluator diagnostics are added. Keep evaluators separate and reviewed.

Use campaign commands as in CAMPAIGNS.md, then compare reports with:

    python -m evo_bench.repair_compare legacy-report.json focused-report.json --out repair-comparison.json

Only matched model/provider/settings, initial prompts, task/repeat set,
image and limits are accepted. Pending trials and missing usage stay
explicit. The original guide/model comparators reject differing retry
conditions. No actual provider calls or container runs occurred here.

## Measured text lengths

    python -m evo_bench.feedback_bench --out evo_feedback_results.json

Tiktoken o200k_base, 15 validator fixtures (including valid input):
JSON 432, plain 258, brief 193, packet 198 tokens. Brief is 25.2% below the
previous plain format, 55.3% below JSON. Packet is 54.2% below JSON, and
round-trips the original validation objects. Packet decoder/codebook
context is not included in these lexical totals. cl100k_base: 430/256/191/196.

For the ten actual known-broken EVO starter files in the public corpus,
full retry prompt text: legacy 14591, compact 14501, focused 9911
(-32.1% vs legacy). Across 100 EVO retry-text examples: 145275,
144375, 77400 (-46.7%), with 90 correct reference sources used only
as synthetic length proxies, not failed model programs. Python retry
texts: 11614/10714/10714; no teaching context. Both encodings reported.

These results describe complete rendered text, not model usage,
latency, billable cost or repair success. Focused is not lossless
relative to the full guide; promote only after real matched trials.

## 0.26 escalating retry arm

See [ESCALATING.md](ESCALATING.md) for the frozen selective/compact retry
variants and repeated-failure measurements on dev-0.24. Historical figures
above refer to 0.23; 0.26 uses the newer guide text.
