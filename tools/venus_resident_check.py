"""Has a resident been turned into the thing itself? Read from the grammar, no model call.
A resident may be mentioned ("the warmth the Cat leaves"). They may not be what the thing becomes, or what it is said to be."""
import spacy
NLP = spacy.load("en_core_web_trf")
TURNS = {"become", "be", "manifest", "transform", "turn", "take"}


def named(t, residents):
    """The resident themselves: "the Inkblob" with its capital, and nobody else's possession ("the Cat's warmth")."""
    return t.text[:1].isupper() and t.lower_ in residents and t.dep_ not in ("poss", "compound", "nmod", "amod")


def became(answer, residents):
    """`thing_transformation` turns it into a resident, or `what_this_is` describes a resident as the thing."""
    found = []
    for t in NLP(answer["thing_transformation"]):
        if not named(t, residents): continue
        v = t.head if t.dep_ in ("attr", "dobj", "oprd", "acomp") else t.head.head if t.dep_ == "pobj" and t.head.lower_ in ("into", "as") else None
        if v is not None and v.lemma_ in TURNS: found.append(("becomes", t.sent.text.strip()))
    for t in NLP(answer["what_this_is"]):
        first = t.sent
        if any(c.dep_ == "neg" for c in t.head.children): continue
        if named(t, residents) and t.dep_ in ("nsubj", "nsubjpass") and t.head.dep_ == "ROOT" and t.head.lemma_ == "be" and any(c.dep_ == "attr" for c in t.head.children): found.append(("is", first.text.strip()))
        if named(t, residents) and t.dep_ == "attr" and t.head.dep_ == "ROOT": found.append(("is", first.text.strip()))
    return found


def cut_off(answer):
    """Closing quotes and brackets are looked past: the last mark inside or outside them has to end a sentence."""
    return [f for f in ("relationship_transformation", "thing_transformation", "what_this_is") if not answer[f].strip().rstrip("”\"’')*_").endswith((".", "!", "?", "…")) and not answer[f].strip().endswith((".", "!", "?"))]


def wrong(answer, residents):
    """`residents`: the last word of each one's name, in small letters."""
    return [f"a resident {how} the thing: {s}" for how, s in became(answer, residents)] + [f"cut off: {f}" for f in cut_off(answer)]
