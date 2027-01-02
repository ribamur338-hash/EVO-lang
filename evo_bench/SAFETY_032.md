# EVO 0.32 — evaluator readiness, bounded I/O and exact reductions

## Scope and trust boundary

EVO remains a Python-backed experimental language for trusted local programs.
The restricted data profile and Linux limit worker are not security sandboxes.
The external rootless Podman backend is experimental, not audited. Never use
it for generated untrusted code on a personal workstation; use a separately
reviewed, dedicated disposable evaluator VM/account with no credentials.
No container launch or real provider call was made in this milestone.

### Bounded evaluator protocol

- Preflight refuses non-Linux/root, missing local Podman, incorrect image ID,
  missing/nonempty/oversized mounts override, missing cgroup controllers or
  seccomp. Its metadata commands now use the same bounded pipe runner, with
  1 MiB combined capture and 10-second deadline. Strict UTF-8/JSON rejects
  duplicate keys, nonfinite numbers and invalid encoding.
- Candidate CLI reads at most 1 MiB JSON before shape/source-size validation.
  Worker independently reads at most 1 MiB+1, refuses oversize or duplicate
  fields, requires exact envelope and allowed regular source names/types,
  caps source bytes to 256 KiB (prepared source plus harness) and creates
  files exclusively in the fresh work directory.
- Capture cap is conservative: reaching the combined byte limit is failure;
  no more than the cap is retained, no candidate output is returned in a grade.
  A timeout/limit/error kills the dedicated host subprocess group before
  reaping the leader. This is not a guarantee against deliberately detached
  processes; mandatory separate Podman removal remains and failure aborts.
- Candidate output duplicate keys, invalid UTF-8 or nonfinite numeric values
  are invalid JSON, not silently coerced/deduplicated. Campaign grade counts
  require exact ints and expected per-case verdicts. Local limit worker
  independently checks capped UTF-8 source and rejects boolean wall budgets.
  Existing local CPU/address-space/output/time limits are unchanged.

### Readiness evidence gate (breaking CLI requirement)

`python -m evo_bench.readiness` prints a report, exits 2 when blocked. It
does not launch containers, authenticate reviewers, or certify an environment.
This workspace has **no Podman**, no pinned reviewed image or passed smoke
report, and no independent review: the saved report is correctly BLOCKED.
Do not replace missing evidence with invented or mocked checks.

On a dedicated evaluator with an externally reviewed configuration:

1. Build the image using the pinned-base process in isolation/README.md.
2. Run the existing **trusted** isolation probe with the exact local image
   ID and explicit review flag. The report now includes SHA-256 over an
   ordered manifest of evaluator/worker/runtime/build input source files.
   Probe verifies that fingerprint remains unchanged during the run.
3. Generate a blank review template:

       python -m evo_bench.readiness --image sha256:LOCAL_IMAGE_ID --template --out isolation-review.json

   A real independent reviewer fills all ten checks and records concrete
   evidence (dedicated VM, image provenance, runtime config, host mounts,
   network egress, memory, disk, PIDs, teardown, no credentials). Blank
   template is nonpassing. Smoke results and independent review must have
   matching image and source-policy fingerprint. Reports are caller-supplied;
   the gate checks schema/completeness/identity, not authenticity.
4. Check readiness without launching candidates:

       python -m evo_bench.readiness --image sha256:LOCAL_IMAGE_ID --smoke-report isolation-smoke.json --review-report isolation-review.json

5. Only after independent review and normal runtime preflight, the external
   candidate CLI requires both reports in addition to --reviewed-isolation:

       python -m evo_bench.isolated size python candidate.json --image sha256:LOCAL_IMAGE_ID --reviewed-isolation --smoke-report isolation-smoke.json --review-report isolation-review.json --out grade.json

   Normal preflight still runs for every candidate. Grades from this CLI
   include policy/smoke/review hashes. Evidence does not establish that the
   image was built from these exact sources, bind the report to a machine
   cryptographically, or prove isolation beyond the observed review. Do not
   bypass the CLI via low-level evaluate; that helper exists for trusted
   smoke and mocked unit tests. Campaign ledgers remain caller-supplied.

## Exact streaming arithmetic

Stats and dist2 align finite binary floats as integers divided by powers of
two. Each item contributes to a single streaming scaled integer sum. Only
one Fraction is needed at final rounding, rather than normalizing per item.
Stats preserves count/sum/min/max/mean, first-value type on min/max ties,
exact integer-only sums, null empty mean and one final float rounding.
Dist2 preserves shape checks, exact integer-only squared distance, float
result iff a float participates, and overflow behavior. Arbitrary-precision
integers remain exact; wide exponents can increase temporary integer width.
No approximation or global memory guarantee.

Run `python benchmark_exact_032.py --out evo_exact_032_results.json`.
Fixed inputs, Python 3.12.16 x86_64, five alternating paired timings, separate
peak traced allocations, preallocated inputs, equal outputs/types checked.

| Local case, compared with prior implementation | Old ms | New ms | Peak traced bytes old / new |
|---|---:|---:|---:|
| Stats 30k floats | 75.774 | 19.082 | 732 / 640 |
| Stats 30k integers | 3.837 | 4.205 | 328 / 328 |
| Stats 30k mixed wide exponents | 92.178 | 16.441 | 1808 / 1764 |
| Squared distance 30k floats | 218.136 | 49.640 | 1176 / 656 |

Float stats/squared-distance speed increases on these inputs; integer-only
stats is modestly slower (extra branch). Allocation numbers measure temporary
traced Python allocations, NOT total process memory or input arrays. Timings
and memory depend on data; no claim of general dominance over numeric
libraries. Random exact Fraction oracle tests include subnormal values, large
integers, cancellation, overflow, and invalid types.

## Validation status

The unchanged public 100-task/300-case reference corpus still passes in both
languages. Source totals 1317/1311 vs Python 2071/2068, unchanged since 0.28.
16 paired programs, 11 native tests, 20/20 known-broken starters identified.
Local limit benchmark: 12 matched examples, two denied policy cases, four
resource cases stopped. Trusted local process tests and mocked evaluator
contracts check strict output, byte bounds, metadata and evidence refusal.
No container/VM security audit, no real model trial, no held-out evaluator
results. Independent validation remains pending.
