# Competitive evaluation protocol (planned)
Use a same-model paired comparison of EVO, Python, JavaScript, ilo, toke, AILANG.
The existing benchmark_agents.py is lexical only for the last three. Do not
combine it with runtime or model-correctness measurements.

1. Provision and pin each compiler/runtime and version; verify reference
   solutions using independent tests, not just parsing or a token count.
2. Select shared tasks (numeric, collections, data transforms, functions,
   multi-file where all participants support it). Separate language-specific
   capabilities, report unsupported tasks, and use small shared numeric domains.
3. Freeze and hash a public training example set and independently authored
   held-out tasks. Do not expose hidden tests/solutions in generation prompts.
4. Use the same model version, temperature, attempt/time/token budget and
   task instructions. Randomize trial order; repeat with multiple seeds/models.
   Include each language's versioned guide/context in the measured input.
   EVO quick vs full guide is a separate ablation, not assumed equivalent.
5. Record first-pass parse, test pass, eventual pass, attempts, provider input
   and output tokens including all repair and context overhead, tool use, elapsed
   time, and exact error feedback. Count failures in the denominator.
6. Run candidates in externally isolated, resource-limited processes. EVO's
   data profile is defense in depth, not isolation. Use equivalent restrictions.
7. Publish raw trial records, versions, tokenizers, complete source and
   confidence intervals; distinguish source counts, tokenizer counts, provider
   usage and actual costs. Do not rank general language efficiency from this pilot.

No independent model trials or external compiler execution are claimed yet.
