"""Machine-readable facts taken from the implementation, not a second parser."""
import evo
import evo_policy

def manifest():
    return {
        "version":"0.32",
        "grammar":"grammar.ebnf",
        "guide":{"default":"quick","selective":"opt-in public task-text cue selector; compact fallback","executes":False},
        "trial_ledger":{"module":"evo_bench.trials","executes":False,"model_called":False,"retry_styles":["legacy","compact","focused","escalating"]},
        "benchmark":{"module":"evo_bench.runner","split":"public_development","tasks":100,"independent":False},
        "stream":{"command":"stream","checkpoints":"committed LF-terminated lines","whole_grammar_token_mask":False,"executes":False},
        "constrained_menu":{"command":"constrain","scope":"finite validated suffixes","tokenizers":["o200k_base","cl100k_base"],"model_called":False},
        "syntax_repair":{"command":"syntax-fix","scope":"unique minimum missing block-colon insertions (1..3)","executes":False},
        "compact_function":"name(params)=expr (untyped expression function)",
        "optimizer":{"command":"optimize","encodings":["o200k_base","cl100k_base"],"executes":False,"criterion":"equal generated AST and source maps; neither token count increases"},
        "validation":{"command":"validate - --profile data","format":"{ok,errors:[[line,code,message]]}","alternate_flags":["--plain","--brief","--packet"],"packet_version":1,"executes":False},
        "limited_execution":{"command":"limit","platform":"Linux","sandbox":False},
        "grammar_authority":"hand-written compiler; EBNF is a contextual approximation",
        "lexer":{"pattern":evo.TOKEN.pattern,"identifier":evo.NAME.pattern,
                 "reserved":sorted(evo.RESERVED),"forbidden_prefixes":["__","_evo_"],
                 "indentation":"spaces","statement_separator":"newline"},
        "expressions":{"binary_binding_power":evo.OPS,
                       "right_associative":["**","!?","??"],
                       "comparison_nonchaining":sorted(evo.COMPARISONS),
                       "prefix_binding_power":{"not":25,"!":25,"+":55,"-":55},
                       "ternary_binding_power":5,"arrow_min_binding_power":0},
        "types":sorted(evo.TYPES),
        "assignment_operators":sorted(evo.ASSIGNMENTS),
        "data_profile":{"builtins":sorted(evo_policy.BUILTINS),"utilities":sorted(evo_policy.UTILITIES),
                        "namespaces":evo_policy.NAMESPACES,"methods":sorted(evo_policy.METHODS),
                        "imports":False,"sandbox":False}
    }
