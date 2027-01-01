# EVO 0.25 — selective generation context

The new opt-in guide sends one general-purpose syntax core plus reusable
feature cards chosen by broad English-language term matching. Cards cover
collections, statistics, sequences, ordered sets, numeric utilities, vectors,
text, serialization, modules, contracts and file operations. Multiple matching
families are combined in stable order; collection dependencies are included
for sequences, statistics, sets and vectors. Projects always receive module
and collection guidance.

Selection uses only public task text, category and mode. It never uses the
task ID, expected outputs, tests, solution source, model calls, or an external
retrieval service. Generic arithmetic/boolean cues can select just the core.
The compact guide is used for repairs, unknown task shapes, blank/oversized
prompts, no cues, at least six matched families, and terms indicating certain
complex or unsupported features. No detected cue guarantees a complete or
appropriate selection. Use the full guide for authoritative semantics.

## Commands

    python evo.py guide --style selective --task "Compute the dot product of two vectors."
    python evo.py guide --style selective --task "Fix a parser" --mode repair
    python -m evo_bench.runner prompt median evo --guide-style selective
    python -m evo_bench.context --out evo_prompt_context_results.json
    python -m unittest -v test_evo_025 test_evo_022

The context report records the selected card names and fallback reason per
public task. Actual tiktoken encodings of complete rendered prompt text
include the original task, starter and guide; selector trace is in the report
only, not sent to the model. Legacy guide contents and the dev-0.24 corpus
are unchanged across 0.24 and 0.25.

## Results: 100 public tasks (not independent)

| Prompt style | o200k_base | cl100k_base |
|---|---:|---:|
| Python (no teaching guide) | 7252 | 7250 |
| EVO quick | 149858 | 148956 |
| EVO compact | 101958 | 101456 |
| EVO adaptive | 79953 | 79661 |
| EVO selective | 57740 | 57421 |

Selective is 27.8%/27.9% smaller than adaptive and 61.5%/61.5% smaller
than quick. It is shorter than adaptive on 88 tasks, tied on 10 repairs
(fallback to compact), longer on 2 in each encoding. All 90 nonrepair tasks
use selection. The underlying source-reference counts remain 1394/1389 EVO
and 2071/2068 Python, and local authored reference correctness remains
300/300 cases each.

Cold static proxy (prompt text plus reference source only, not provider usage):
EVO selective 59134/58810; Python 9323/9318. EVO still needs more text input
because it is unfamiliar. These are not generated usage measurements; actual
responses include formatting, reasoning, retries and provider framing.
No claim of all-in EVO savings from these measurements. Model accuracy and
cost must be tested separately.

## Model trial integration

Freeze and compare arms with the same model/provider snapshot, evaluator
image, task set, seed, settings, repair style and caps. The selective arm
participates in the existing guide comparator, without changing Python
control prompts or the frozen focused retry prompt (still adaptive).

    python -m evo_bench.trials plan --provider openai --model MODEL_ID --kind model --task median --repeats 1 --max-attempts 2 --max-output-tokens 1024 --guide-style selective --out selective.json

The existing workflow in CAMPAIGNS.md and CONTEXT.md applies. Quick remains
the default. No provider, external isolation or independent evaluation
was run here. A heuristic may miss relevant operations or select unnecessary
cards, especially with ambiguous, unfamiliar or non-English prompts.
A small prompt can produce more failed attempts. Measure actual accuracy,
tokens across all attempts, runtime and safety before making it the default.
