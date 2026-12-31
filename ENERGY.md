# EVO 0.6 · From code tokens to electricity

**Across six benchmark suites, the EVO source used 38.8% fewer tokens than the equivalent Python source.** A second tokenizer gave 38.7%. The electricity saving remains an open question. These benchmarks counted existing programs. They did not measure a model generating them or the power drawn at the wall.

[Measured results](#measured-results) · [Energy estimate](#energy-estimate) · [Measurement plan](#measurement-plan) · [Reproduction](#reproduction)

## Measured results

EVO borrows or invents instructions to express equivalent work in fewer tokens, regardless of the source language. The largest relative reduction here came from data processing. Set operations saved the most tokens in absolute terms.

| Suite | Python tokens | EVO tokens | Tokens saved | Reduction |
|---|---:|---:|---:|---:|
| [General programs](benchmark.py) | 663 | 485 | 178 | 26.8% |
| [Candidate operations](benchmark_candidates.py) | 262 | 172 | 90 | 34.4% |
| [Data processing](benchmark_data.py) | 339 | 141 | 198 | 58.4% |
| [Collections](benchmark_collections.py) | 342 | 229 | 113 | 33.0% |
| [Sets](benchmark_sets.py) | 677 | 350 | 327 | 48.3% |
| [Vectors and matrices](benchmark_matrix.py) | 344 | 230 | 114 | 33.1% |
| **Total · o200k_base** | **2,627** | **1,607** | **1,020** | **38.8%** |
| **Total · cl100k_base** | **2,613** | **1,603** | **1,010** | **38.7%** |

The reduction is the difference between the two totals divided by the Python total for each tokenizer. Longer programs therefore carry more weight. The suites compare selected programs under their own output checks. They can cover similar tasks, so this is a description of the benchmark mix, with no claim that it represents typical programming workloads. The counts exclude prompts, reasoning, explanations and repairs.

## Energy estimate

Suppose a computer draws **80 W** at the wall while generating **5 output tokens per second** in either language. Assume the model emits exactly the measured source code on its first attempt. These are illustrative assumptions. The HP running Qwen2.5-Coder has yet to be measured, and its own tokenizer may give different counts.

At that rate each output token takes 0.2 seconds and accounts for 16 joules during generation. Using the o200k_base counts gives the following estimates.

| Generation only | Python | EVO | Difference |
|---|---:|---:|---:|
| Time | 525.4 s | 321.4 s | 204.0 s |
| Energy | 11.68 Wh | 7.14 Wh | 4.53 Wh |

Differences use unrounded values. The calculation is **1,020 tokens × 16 J/token ÷ 3,600 J/Wh = 4.53 Wh**. For a workload equivalent to one million Python output tokens, the same assumptions imply about **1.73 kWh** saved, or **€0.35** at €0.20/kWh. This extrapolation assumes the same tasks, hardware and throughput.

### How much would the whole task save?

The 38.8% generation estimate follows directly from assuming constant energy per token. If code generation accounts for only half of total task energy and all other costs stay fixed, the estimated saving falls to **19.4%**. Extra instructions to teach the model EVO, failed attempts, or execution overhead could erase that gain.

The time horizon matters too. If the machine stays on at 30 W during the 204 seconds freed up, the saving over the same elapsed time becomes **(80 − 30) × 204 ÷ 3,600 = 2.83 Wh**. If it immediately takes another job, it may finish more work without reducing the electricity bill.

## Measurement plan

The primary metric is **total wall energy across all attempts divided by the number of correctly solved tasks**. Report success rate alongside it. If no task succeeds, report the energy spent and zero successes.

1. Choose held-out problems with identical acceptance tests. Fix the model, quantization, hardware, sampling settings and retry limit. Record any language-specific guidance.
2. Warm up the model. Alternate the language order across repeated trials and use a plug-in energy meter. Batch short runs so that differences exceed the meter resolution.
3. Log input and output tokens with the model's own tokenizer. Include all retries. Record elapsed time, idle power and wall energy from prompt submission through validation, including EVO translation and program execution.
4. Publish raw paired results, variability and failure counts. Report generation energy separately when measurable. Check whether the lower-token programs also reduce energy per correct solution.

## Reproduction

Use the [EVO 0.6 source snapshot](https://github.com/ribamur338-hash/EVO-lang/tree/f17b3ada98791167cf2759be0f29afdcb3d617d1). The token counts here used tiktoken 0.14.0. The comparison scripts also use NumPy, Node.js, Perl and Python's SQLite support.

```sh
python -m unittest -v
python benchmark.py --tokens
python benchmark_candidates.py
python benchmark_data.py
python benchmark_collections.py
python benchmark_sets.py
python benchmark_matrix.py
```

Read the Python and EVO entries under `token_totals` in `evo_full_program_results.json` and under `totals` in the other five result files. Sum each language separately for each tokenizer. Exclude alternative spellings listed under `lexical_candidates`. These commands reproduce the source comparison. The electricity figures above are calculated scenarios.
