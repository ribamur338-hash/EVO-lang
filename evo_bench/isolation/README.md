# Experimental rootless evaluator (0.20)

**NOT a certified or independently audited sandbox.** This implementation
requires a dedicated, disposable Linux VM/evaluator user with no credentials,
sensitive files, host sockets, or network access for candidate containers.
The caller must review Podman, OCI runtime, kernel, seccomp, hooks and
containers.conf/mounts.conf settings, and use a patched installation. Never
run untrusted models on a normal workstation merely because this exists.
Containers share a kernel; for adversarial workloads use an additional VM
boundary. Do not mix the API client and evaluator accounts.

The current development environment has no Podman and denies namespace setup.
Actual container launch, resource enforcement and attack-resistance probes
have NOT been validated here. Unit tests check flags, host-side output/time
caps, no-fallback behavior and grade logic with mocked container output.

## Build and review on a dedicated evaluator

Install rootless Podman (cgroup v2 with cpu/memory/pids controllers and
seccomp). Configure an explicit empty rootless mounts.conf in the evaluator
account's XDG_CONFIG_HOME (default ~/.config)/containers/mounts.conf after
reviewing the local configuration. Do not blanket-change a workstation's
existing config. Inspect OCI hooks, devices, mount defaults and network
settings. Never mount host paths or sockets. Build from the repository root
with a reviewed official Python 3.10+ image pinned to a verified SHA-256
registry digest:

    podman build --build-arg BASE_IMAGE=docker.io/library/python:3.12-slim@sha256:REPLACE_WITH_VERIFIED_DIGEST -f evo_bench/isolation/Containerfile -t evo-evaluator:0.20 .
    podman image inspect --format '{{.Id}}' evo-evaluator:0.20

Use the full local sha256 image ID below. The evaluator will not pull images,
use a remote Podman connection or fall back to local execution. The image
copies explicit runtime files only, not the corpus, Git history, or API keys.
Inspect the image and ensure it contains no secrets or expected cases. Use a
fresh VM or equivalent external boundary and review all automatic mounts.

For a reviewed candidate JSON mapping filenames to source:

    python -m evo_bench.isolated size python candidate.json --image sha256:REPLACE_WITH_LOCAL_ID --reviewed-isolation --smoke-report isolation-smoke.json --review-report isolation-review.json --out grade.json

A new container is used for each case. The host compares JSON output against
expected values; the container gets only the candidate and the current input
(via a generated harness). This is not tamper-proof against candidate code
that prints output directly; the score is observed output correctness, not
proof of algorithm semantics. The command requests no network, read-only
root, 8 MiB tmpfs, no added capabilities, non-root UID, no privilege escalation,
128 MiB memory/swap total, half CPU, 32 PIDs, 64 KiB combined stdout/stderr,
15-second host deadline and a 20-second runtime backstop. Output diagnostics
and expected values are not returned. Runtime failures stop grading or count
as case failures; cleanup failure aborts. No assurance of protection against
kernel/OCI vulnerabilities, configuration errors or malicious images.

Before any actual model candidates: independently verify every configured
limit, absence of secret/host mounts, no network, clean container teardown,
correct EVO and Python cases, wrong-answer detection, timeout and output-flood
handling. Save configuration, image digest, probe results and independent
review separately. For documentation consult
https://docs.podman.io/en/latest/markdown/podman-run.1.html

A trusted smoke probe is provided for the reviewed evaluator:

    python -m evo_bench.isolation_probe --image sha256:REPLACE_WITH_LOCAL_ID --reviewed-isolation --out isolation-smoke.json

It checks a subset of runtime isolation signals, controlled correct/wrong
outputs, wall and output limits; it does not prove complete resource or
security isolation. Run it before executing generated candidates, in the
dedicated VM only. Independently validate memory, disk, PIDs, network
egress, host mounts, OCI hooks and cleanup too.


## 0.32 evidence gate

The external candidate CLI now requires both reports above. Run the trusted
smoke probe first (only on the dedicated reviewed Linux evaluator); the
result records the exact local image and source-policy SHA-256. Generate
a blank independent reviewer checklist and have the reviewer fill it with
actual documented evidence, not assumed values:

    python -m evo_bench.readiness --image sha256:REPLACE_WITH_LOCAL_ID --template --out isolation-review.json
    python -m evo_bench.readiness --image sha256:REPLACE_WITH_LOCAL_ID --smoke-report isolation-smoke.json --review-report isolation-review.json

The template is intentionally **not passing**. Every check requires a passing
boolean and nonempty evidence. Mismatched source/image, missing or malformed
reports, missing Podman, or root/non-Linux account block the CLI. Metadata
checks still run before launching each candidate. The grade records policy,
smoke and review hashes. This is a completeness and identity gate only, **not
authentication of the reviewer, proof of image build provenance, certification
or actual enforcement**. API-level evaluate is a low-level helper for trusted
smoke and mocked tests; never call it to bypass the evidence gate for candidates.
See ../SAFETY_032.md.
