# EVO — experimental AI-first programming language

**Milestone 0.1 (prototype covering the initial 0.1–0.4 workstreams).**

EVO is designed to minimize end-to-end software development time for language models, not merely source length. The language changes in response to token counts, executable correctness, generation reliability and runtime measurements.

## Run on Windows, Linux or macOS

Requirements: Python 3.10+; no dependency for the language itself.

Extract this archive, then open a terminal in its root:

    python evo.py run examples/statistics.evo
    python evo.py check examples/invoice.evo
    python evo.py compile examples/invoice.evo -o invoice.py
    python invoice.py
    python -m unittest -v
    python benchmark.py --tokens

The last command needs `tiktoken` (install using `python -m pip install tiktoken`). It creates `evo_full_program_results.json`. Without it, `python benchmark.py` measures characters, output equality and local runtime instead.

**Trust boundary:** EVO executes transpiled Python in the current process or as a standalone Python file. It is not a secure sandbox. Run only trusted source code. Generated programs have ordinary user-level filesystem privileges.

## Workstreams

| Workstream | Implemented now | Still experimental |
|---|---|---|
| 0.1 Grammar and execution | Dedicated lexer, Pratt expression compiler, indentation-based statements, diagnostics, run/check CLI | Full formal grammar, static type checker, independent AST interpreter |
| 0.2 Standard library | Lists/maps, aggregation, text/JSON files, standard numeric functions, math | Networking, GUI, databases, concurrency, package system |
| 0.3 Transpiler and optimization | Standalone Python output, half-open ranges, guarded fused aggregation | Native compiler, optimizer passes, source maps, performance guarantees |
| 0.4 Comparisons | Six complete executable programs, paired Python references, seven test methods, optional token counts | Blind model evaluations, larger programs, hidden tests, other runtimes |

## First program

```evo
fn double(x)=>x*2
values=[-2,1,3,4]
print values.filter(it>0).map(double(it))
print values.sum(it*it if it>0)
```

Output:

```
[2, 6, 8]
26
```

## Files

- `evo.py`: compiler front end and command line.
- `evo_runtime.py`: runtime helpers and UTF-8/JSON I/O.
- `AI_GUIDE.md`: English language specification intended for coding agents.
- `EXPERIMENTS.md`: candidate-instruction design and validation protocol.
- `examples/`: EVO and corresponding Python code plus fixture files.
- `test_evo.py`: executable tests.
- `benchmark.py`: source metrics, output checks and local timing.
- `AGENTS.md`: lightweight instructions for coding agents.
- `LICENSE`: MIT license.

## Initial measured results

Six selected complete EVO programs matched their paired Python outputs. On the first local tokenization run, EVO used 324 tokens versus Python’s 384 (15.63% fewer) with o200k_base, and 324 versus 382 (15.18% fewer) with cl100k_base. These are source token counts on a small, selected sample—not AI generation speed or correctness rates.

## Authors

EVO is a human–AI collaborative project, created by **ribamur338-hash** with **ChatGPT (OpenAI)** as AI co-author and development collaborator. See [AUTHORS.md](AUTHORS.md) for contribution credits.

## License

MIT; see LICENSE.

## Scientific status

The previous experiments used selected fragment syntax and demonstrated up to approximately 29% fewer tokens for a best-per-family mixture, not a fully integrated program or model-generation benchmark. This release converts a conservative subset of that design into executable software.

EVO is not production-ready. It is an experiment; it does not yet claim to beat Python in runtime, generated correctness, or development time.
