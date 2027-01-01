"""Opt-in repair context variants; stateless, no candidate execution."""
import hashlib
import json
from evo_bench.trials import canonical,digest

STYLES=("legacy","compact","focused","escalating","lean-escalating")

def freeze_escalating(task,language,*,compact_cards=False):
    """Freeze both self-contained contexts and an optional public starter hash."""
    from evo_bench.runner import render_prompt
    if compact_cards:from evo_bench.lean import render
    else:from evo_bench.selective import render
    def entry(text):
        return {"text":text,"sha256":hashlib.sha256(text.encode("utf-8")).hexdigest()}
    base=render_prompt(task,language)
    if language=="evo":
        # Unlike initial generation, one well-formed failed repair may use a
        # narrow guide based on the public repair objective, never the answer.
        category,mode=task["category"],task["mode"]
        if mode=="repair":category,mode="general","function"
        lean=base+"Language reference:\n"+render(task["prompt"],category,mode)+"\n"
        broad=render_prompt(task,language,guide="compact")
        starter=None
        if task["mode"]=="repair":
            original=task["starter"][language]
            try:
                if starter_from_text(lean)==original and starter_from_text(broad)==original:starter=digest(original)
            except ValueError:
                pass  # Ambiguous starter text: retain both copies rather than guess.
    else:
        # Keep the Python compact control exactly unchanged.
        lean=broad=base;starter=None
    return {"lean":entry(lean),"broad":entry(broad),"starter_sha256":starter}

def starter_from_text(text):
    """Read only the explicit one-line starter JSON in a frozen prompt."""
    marker="\nRepair this starter:\n"
    if text.count(marker)!=1:raise ValueError("Missing or ambiguous frozen starter")
    encoded=text.split(marker,1)[1].split("\n",1)[0]
    starter=json.loads(encoded)
    if type(starter) is not dict or not starter or any(type(v) is not str for v in starter.values()):
        raise ValueError("Invalid frozen starter file map")
    return starter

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
    if style in ("escalating","lean-escalating"):
        context=plan["retry_contexts"][trial["prompt_key"]]
        attempt=previous["record"].get("attempt")
        narrow=type(attempt) is int and attempt==1 and verdict=="fail" and candidate is not None
        text=context["lean" if narrow else "broad"]["text"]
        # The complete starter is already in both frozen prompts. Remove a
        # second copy only when the exact canonical file-map hash matches.
        if candidate is not None and context["starter_sha256"] is not None and digest(candidate)==context["starter_sha256"] and candidate==starter_from_text(text):
            return text+"\nFix ("+verdict+"); previous source is the starter above. Return full JSON."
    if candidate is None:return text+"\nRetry: invalid file map. Return complete JSON."
    return text+"\nFix ("+verdict+"); return full JSON:\n"+canonical(candidate).decode()
