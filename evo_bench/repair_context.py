"""Opt-in repair context variants; stateless, no candidate execution."""
from evo_bench.trials import canonical

STYLES=("legacy","compact","focused")

def repair_text(plan,trial,previous=None):
    text=plan["prompts"][trial["prompt_key"]]["text"]
    if previous is None:return text
    style=plan.get("repair_style","legacy")
    if style not in STYLES:raise ValueError("Unknown repair style")
    candidate=previous["result"]["candidate"]
    verdict=previous["record"]["verdict"]
    if verdict not in ("fail","timeout"):raise ValueError("Only failed attempts can be repaired")
    if style=="legacy":
        text+="\nPrevious attempt verdict: "+verdict+". Return a corrected complete JSON file map."
        if candidate is not None:text+="\nPrevious source:\n"+canonical(candidate).decode()
        else:text+="\nPrevious response did not contain a valid complete file map."
        return text
    if style=="focused":
        # Exact pre-frozen alternate prompt, not loaded from a mutable guide.
        text=plan["repair_prompts"][trial["prompt_key"]]["text"]
    if candidate is None:return text+"\nRetry: invalid file map. Return complete JSON."
    return text+"\nFix ("+verdict+"); return full JSON:\n"+canonical(candidate).decode()
