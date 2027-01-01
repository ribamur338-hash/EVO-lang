# Private held-out intake (experimental)

The independent reviewer owns a private directory OUTSIDE this repository, on
a dedicated reviewed host. Do not put that directory, private manifests, cases,
candidate grades or reviewer metadata into the generator's workspace or the
published release. No independently authored corpus is supplied by EVO.

1. Prepare tasks.json: a list of objects with exactly id, category, mode and
   prompt. Use new IDs (lowercase letters/digits/underscore), mode "function",
   and category data, algorithms, math or text_json. This first manual pilot
   supports solve(x) only, no repair or multi-file tasks.
2. Prepare cases.json: map from task ID to 3–30 distinct inputs, each object
   exactly input and expected. Reviewer must independently check the expected
   results, ambiguity, edge cases, novelty, language support and licensing.
   The tool cannot prove those properties, authorship, or lack of contamination.
3. Restrict directory and source-file permissions to the evaluator; freeze:

       python -m evo_bench.heldout freeze /private/suite --reviewer "reviewer name"

   The manifest is written exclusively with owner-only permissions. The tool
   checks strict UTF-8 JSON, duplicate keys, finite values, schema, bounds,
   case counts, distinct JSON-encoded inputs and exact task/case file hashes.
   This is a local integrity check, not a signature, commitment to an outside
   party or evidence of independent origin. Keep an independently controlled,
   immutable copy of the exact manifest and files. Do not export their hashes.
4. Export ONLY the requested task prompt to the generator:

       python -m evo_bench.heldout prompt /private/suite TASK evo --guide lean
       python -m evo_bench.heldout prompt /private/suite TASK python

   The prompt exporter checks the freeze and emits task statement, interface
   and language guide; it does not include case objects, hashes, reviewer
   metadata or expected values. Review task statements manually for leakage;
   the tool cannot detect secret values deliberately embedded in prompt text.
5. On the reviewed host, after meeting 0.32 readiness requirements, use:

       python -m evo_bench.isolated TASK evo candidate.json --heldout /private/suite \
          --image sha256:EXACT_ID --reviewed-isolation --smoke-report smoke.json \
          --review-report review.json --out /private/grade.json

   Repeat for Python. The CLI will refuse without matching evidence. Private
   grade file is created exclusively with owner-only permissions and contains
   private hashes and per-case verdicts. Do not give the file to the generator;
   share only preregistered aggregate feedback (e.g. pass/fail) if needed.
   CLI output contains only counts, not private inputs/expected results.
6. Manually preregister model IDs, repeat schedule, budget and feedback rules.
   The public-corpus campaign/ledger does NOT accept private grades yet.
   Keep the private dataset and model access on separate trust boundaries.
   Review the full process independently before executing untrusted candidates.

Tests use synthetic fixtures and mocked evaluator calls; this is NOT a
security audit, independently authored corpus, real model trial or validation
of Podman. New runtime and evaluator files change the smoke/review fingerprint;
old reports do not unlock this version.
