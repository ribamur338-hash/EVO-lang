# Instructions for AI coding agents

EVO is an experimental AI-first programming language. Read AI_GUIDE.md
before generating EVO source. Do not invent executable features: proposed
syntax belongs in EXPERIMENTS.md until implemented and tested.

- Run `python evo.py check path/to/program.evo` to validate syntax.
- Run `python evo.py run path/to/program.evo` only for trusted source.
- Run `python -m unittest -v` after changing the implementation.
- Run `python benchmark.py` to compare complete programs with Python.
- Optional: `python benchmark.py --tokens` uses installed tiktoken.
- Measure correctness, total generated tokens, repair attempts and runtime
  separately. Do not make broad performance claims from small samples.
- Maintain documentation in English and prefer one canonical syntax per
  operation, removing ambiguity before adopting new instructions.

The runtime is Python-backed and is not a security sandbox.
