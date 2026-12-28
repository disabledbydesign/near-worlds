"""Cuts a description into one line for each thing said, by the job every word does in its sentence (spaCy). No model call.

The rules are about grammar, never about one place. Needs spaCy with en_core_web_trf: run through venus_grammar.py."""
import re
import spacy
from spacy.tokens import Doc
NLP = spacy.load("en_core_web_trf")
SUBJ = ("nsubj", "nsubjpass", "csubj"); VERBAL = ("VERB", "AUX"); PRON = ("PRON", "DET"); STOP = ",;:—"
WHERE = set("in on at under beneath below above over beside behind between among along across near against around through into onto from off out toward towards inside outside down up past by within atop underneath".split())
WHEN = set("after before during until since".split()); TIME = set("night nights day evening morning dusk dawn hour hours winter summer".split())
INSIDE = set("clearing room hollow basin cavern cave shed pocket woods meadow garden valley house hall nook place".split())
BESIDE = {"beside", "alongside", "near"}  # says where one thing is by naming another; "against" is a touch, part of what is done
LOOKS_OUT = {"overlook", "border", "adjoin"}  # said of a place, never of a lantern in it


TOGETHER = {"meet", "touch", "join", "mingle", "merge", "cross", "overlap", "part", "differ", "match"}  # done by two things to each other, unless one is named as done to


def has(v, *deps): return any(c.dep_ in deps for c in v.children)
def mark(v): return next((c.lower_ for c in v.children if c.dep_ == "mark" or (c.dep_ == "advmod" and c.tag_ == "WRB")), "")
def words(tokens): return re.sub(r"\s*—\s*", "—", re.sub(r"\s+([,.;:!?'’])", r"\1", re.sub(r"\s*-\s*", "-", " ".join(t.text for t in sorted(set(tokens), key=lambda t: t.i))))).strip(" ,;:.—")
def within(t, top): return t == top or top.is_ancestor(t)


def read(text):
    """Each sentence is read by itself, so its labels do not shift with its neighbours."""
    return Doc.from_docs([NLP(s) for s in re.split(r"(?<=[.!?])\s+(?=[A-Z])", text.strip())])


def reread(text):
    """A thing joined on to an action, or a thing with a subject of its own, is an action spaCy misread. Give that stretch its own sentence and read again."""
    for _ in range(4):
        doc = read(text); odd = next((t for t in doc if (t.pos_ == "ADJ" and t.dep_ == "conj" and t.head.pos_ == "VERB" and t.i + 1 < len(doc) and doc[t.i + 1].text not in STOP + ".") or t.pos_ in ("NOUN", "PROPN") and ((t.dep_ == "conj" and t.head.pos_ == "VERB") or any(c.dep_ in SUBJ for c in t.children) and t.dep_ != "ROOT" and not any(c.pos_ == "AUX" for c in t.children))), None)
        if odd is None: return doc
        left = next((t for t in reversed(doc[odd.sent.start:odd.left_edge.i]) if t.text in STOP), None); right = next((t for t in doc[odd.i:odd.sent.end] if t.text in STOP), None); new = text
        for stop in (right, left):
            if stop is None: continue
            rest = re.sub(r"^\s*(and\s+)?", "", new[stop.idx + 1:]); new = new[:stop.idx] + ". " + rest[:1].upper() + rest[1:]
        if new == text: return doc
        text = new
    return read(text)


def finite(v, many):
    """The working form of a verb left hanging: opening -> opens, spanned -> is spanned, visible -> is visible."""
    if v.tag_ != "VBG": return ("are " if many else "is ") + v.text
    l = v.lemma_; return l if many else {"have": "has", "be": "is"}.get(l, re.sub(r"(?<=[^aeiou])y$", "ie", l) + ("es" if re.search(r"(s|x|z|ch|sh|o)$", l) else "s"))


def one_does(verb):
    """The same verb said of one thing: catch -> catches, are -> is, carry -> carries."""
    return {"are": "is", "have": "has", "do": "does", "were": "was"}.get(verb.lower()) or re.sub(r"(?<=[^aeiou])y$", "ie", verb) + ("es" if re.search(r"(s|x|z|ch|sh|o)$", verb) else "s")


class Reader:
    def __init__(self, name, para, kind="place"):
        self.name, self.doc = name, reread(para); first = list(self.doc.sents)[0]; r = first.root
        bare = (r.tag_ in ("VBN", "VBG") and not has(r, "aux", "auxpass")) or (r.pos_ == "ADJ" and not any(c.pos_ == "AUX" for c in r.children)); self.first = first
        self.opener = r if bare or not has(r, *SUBJ) else None  # a first sentence with no working verb only says where we are
        base = self.opener if self.opener is not None and self.opener.pos_ == "NOUN" else next((c for c in self.opener.children if c.dep_ in SUBJ), None) if self.opener is not None else None
        self.here = "the " + base.text.lower() if base is not None and base.tag_ == "NN" and not any(c.dep_ == "conj" and c.pos_ == "NOUN" for c in base.children) else "this " + kind
        if base is None and self.opener is not None: base = next((x for c in self.opener.subtree if c.lower_ == "in" for x in c.children if x.dep_ == "pobj" and x.tag_ == "NN"), None); self.here = "the " + base.text.lower() if base is not None else self.here
        self.left_open = set()  # an "it" that could be two things
        self.lent = {}  # subjects spaCy tied to something else: "canopy gaps opening to the sky"
        for v in self.doc:
            p = self.doc[v.i - 1] if v.i else None
            if v.tag_ == "VBG" and v.dep_ == "advcl" and not has(v, *SUBJ) and p is not None and p.pos_ == "NOUN" and p.dep_ == "conj" and not within(v, p): self.lent[v.i] = p
            if v.dep_ == "ROOT" and v != self.opener and v.pos_ in VERBAL and v.tag_ != "VBG" and not has(v, *SUBJ, "expl"):  # turned round: "Pressed into the clover ... lies a smooth, seamless thing"
                s = next((c for c in v.subtree if c.i > v.i and c.pos_ == "NOUN" and has(c, "det") and c.dep_ in ("dobj", "attr", "oprd", "dep", "npadvmod", "appos", "nsubj")), None)
                if s is not None: self.lent[v.i] = s
        self.heads = [v for v in self.doc if self.splits(v)]

    def subject(self, v): return next((c for c in v.children if c.dep_ in SUBJ), None) or self.lent.get(v.i)

    def in_turn(self, v):
        """One of two or more hanging actions listed after a dash: "it splits—glinting across ..., sinking into ..., answering back"."""
        top = v
        while top.dep_ == "conj" and top.head.tag_ == "VBG": top = top.head
        said = [top, *[c for c in top.conjuncts if c.tag_ == "VBG"]]; h = top.head
        return v in said and len(said) > 1 and top.tag_ == "VBG" and top.dep_ == "advcl" and h.dep_ == "ROOT" and top.i > h.i and self.subject(h) is not None and not any(has(x, *SUBJ) for x in said) and top.left_edge.i > 0 and self.doc[top.left_edge.i - 1].text == "—"

    def splits(self, v):
        if v.dep_ == "ROOT" or self.in_turn(v): return True
        s = self.subject(v); real = s is not None and s.pos_ not in PRON; m = mark(v); comma = any(t.text in STOP for t in self.doc[max(v.left_edge.i - 1, 0):min(v.left_edge.i + 1, v.i)])
        if v.i in self.lent: return True
        if v.dep_ == "relcl": return real
        if v.dep_ == "advcl" and real and m == "with": return True
        if v.pos_ not in VERBAL: return False
        if v.dep_ == "ccomp" and v.i > v.head.i: return False  # "governs how near signals feel" is one thought
        if v.dep_ in ("conj", "parataxis", "ccomp", "dep"):
            if v.sent.start == self.first.start and self.opener is not None and s is None and v.tag_ in ("VBN", "VBG") and comma: return True  # "..., lined with moss, and shaded by an old elm"
            if real: return not (v.head.dep_ != "ROOT" and mark(v.head) in ("when", "after", "though", "until", "as"))
            return v.dep_ == "conj" and has(v, "dobj") and has(v.head, "dobj", "prep") and v.head in [*[h for h in self.doc if h.dep_ == "ROOT"], *[x for x in self.doc if x.i < v.i and self.splits(x)]]
        if v.dep_ in ("advcl", "acl"):
            if real and m == "while": return v.lemma_ != "be" and self.splits(v.head)
            if real: return m in ("", "with", "where")
            if m or v.tag_ not in ("VBG", "VBN"): return False
            if v.sent.start == self.first.start and self.opener is not None: return comma or v.lemma_ in LOOKS_OUT
            return has(v, "agent") or (has(v, "dobj") and (comma or v.lemma_ in LOOKS_OUT))
        return False

    def tree(self, t, cut=()): return [x for x in t.subtree if not any(within(x, c) for c in cut)]

    def owner(self, v):
        """Whose doing is it, when the clause does not say?"""
        opening = v.sent.start == self.first.start and self.opener is not None
        if opening or v.lemma_ in LOOKS_OUT: return self.here  # in the opening, a phrase after a comma tells of the place
        h = v.head
        while h.pos_ in VERBAL and self.subject(h) is None and h.dep_ != "ROOT": h = h.head
        if h == v and v.dep_ == "ROOT":  # a stretch with nobody named carries on from the one before
            before = [x for x in self.heads if x.i < v.i]
            if not before or before[-1] == self.opener or before[-1].sent.start == self.first.start and self.opener is not None: return self.here
            return self.owner(before[-1]) if self.subject(before[-1]) is None else words(self.tree(self.subject(before[-1])))
        s = self.subject(h) if h.pos_ in VERBAL else h; s = self.meant(h, s) if s is not None and s.pos_ in PRON and s.lower_ in ("it", "they") else s
        return words(self.tree(s, [x for x in self.heads if s.is_ancestor(x)])) if s is not None else self.here

    def many(self, v):
        if self.owner(v) == self.here: return False
        h = v.head
        while h.pos_ in VERBAL and self.subject(h) is None and h.dep_ != "ROOT": h = h.head
        s = self.subject(h) if h.pos_ in VERBAL else h; return s is not None and (s.tag_ == "NNS" or has(s, "conj"))

    def borrowed(self, v):
        h = v.head
        while h.pos_ in VERBAL and self.subject(h) is None and h.dep_ != "ROOT": h = h.head
        s = self.subject(h) if h.pos_ in VERBAL else None; return {x for x in s.subtree} if s is not None else set()

    def name_it(self, line, v, mine, used):
        """An "it" or "their" whose noun is in another line gets that noun: the subject of the clause this one hangs from, or of the one before."""
        own = sorted({*mine, *used}, key=lambda t: t.i)
        for t in own:
            if t.lower_ not in ("it", "its", "they", "them", "their") or t.i in self.left_open: continue
            plural = t.lower_ in ("they", "them", "their")
            if any(x.pos_ == "NOUN" and x.i < t.i and (x.tag_ == "NNS") == plural and x not in (t.head, t.head.head) for x in own): continue
            back = [h for h in v.ancestors if h in self.heads and h.i < v.i] + [h for h in reversed(self.heads) if h.i < v.i]
            found = next((s for h in back if not (self.subject(h) is not None and within(t, self.subject(h))) for s in [self.subject(h)] if s is not None and s.pos_ == "NOUN" and (s.tag_ == "NNS" or has(s, "conj")) == plural), None)
            noun = "the " + words([x for x in [*found.children, found] if x == found or x.i < found.i and x.dep_ in ("amod", "compound", "nummod", "punct")]) if found is not None else self.here if not plural else None
            if noun: line = re.sub(rf"\b{t.text}\b", noun + ("'" if noun.endswith("s") else "'s") if t.lower_ in ("its", "their") else noun, line, count=1)
        return line

    def beside(self, v, mine, s):
        """"... beside a weathered wooden bench": a new thing ("a", not "the") met only by what it is next to gets a line of its own. It leaves the first line if that line can still stand."""
        found = []
        if s is None or s.pos_ not in ("NOUN", "PROPN"): return found
        for p in mine:
            o = next((c for c in p.children if c.dep_ == "pobj"), None)
            if p.dep_ != "prep" or p.lower_ not in BESIDE or o is None or not any(c.lower_ in ("a", "an") for c in o.children) or within(p, s): continue
            whole = [t for t in self.tree(p) if t in mine]; rest = [c for c in v.children if c.dep_ in ("prep", "dobj", "attr", "acomp", "prt", "advmod", "oprd") and c != p and c in mine]
            found.append((p, o, whole, bool(rest)))
        return found

    def meant(self, v, s):
        """"When the owls wake, they call": the "they" is the subject of the clause in front, if that clause names only one thing it could be.
        "When the hammer strikes the bell, it rings": either could ring, and grammar cannot say, so the "it" stays as written for Gemma to read."""
        c = next((c for c in v.children if c.dep_ == "advcl" and c.i < s.i and self.subject(c) is not None and self.subject(c).pos_ == "NOUN" and (self.subject(c).tag_ == "NNS") == (s.lower_ == "they")), None)
        if c is None: return s
        could = [t for t in c.subtree if t.pos_ == "NOUN" and t.dep_ in (*SUBJ, "dobj", "pobj") and (t.tag_ == "NNS") == (s.lower_ == "they")]
        if len(could) > 1: self.left_open.add(s.i); return s
        return self.subject(c)

    def subject_first(self, v, s, rest, used, name=None):
        """The thing first, then what it does, then the where or when that used to come before it."""
        used = sorted(used, key=lambda t: t.i); rest = sorted(rest, key=lambda t: t.i)
        low = lambda ts: "" if not ts else words(ts) if ts[0].pos_ == "PROPN" else words(ts)[:1].lower() + words(ts)[1:]
        if s.i > v.i:  # turned round: "Beneath the planks lies a drowned bell that rings ..."
            front = [t for t in rest if t.i < v.i or within(t, v) and t.i < min(u.i for u in used)]; verb = v
            if v.tag_ == "VBN":  # "Pressed into the clover ... lies a thing": the working verb is the last one before the subject
                verb = next((t for t in reversed(self.doc[v.i:min(u.i for u in used)]) if t.tag_ in ("VBZ", "VBP", "VBD")), v)
            front = [t for t in front if t != verb]; tail = [t for t in rest if t not in front and t != verb and t not in used]
            core = [t for t in used if t.i <= s.i or any(within(t, c) for c in s.children if c.dep_ == "prep" and c.lower_ == "of")]; more = [t for t in used if t not in core]; more = more[1:] if more and more[0].is_punct else more
            more_words = low(more + tail); that = more and more[0].lower_ in ("that", "which") and more[0].dep_ in SUBJ
            return words(core) + " " + verb.text.lower() + " " + low(front) + ((", and " + more_words.split(" ", 1)[1]) if that else ", " + more_words if more_words else "")
        noun = self.meant(v, s) if s.lower_ in ("it", "they") else s
        if noun != s:  # change places: the thing first, and "it" in the clause that now follows
            who = self.tree(noun); lead = words(who); front = [t for t in self.doc[v.left_edge.i:s.i] if t in rest and not t.is_punct]; clause = " ".join(x for x in (words([t for t in front if t.i < who[0].i]), s.lower_, words([t for t in front if t.i > who[-1].i])) if x)
            return f"{lead} {words([t for t in rest if t.i > s.i])} {clause[:1].lower() + clause[1:]}"
        start = min(u.i for u in used); front = [t for t in rest if t.i < start]; after = sorted((t for t in rest if t.i > start), key=lambda t: t.i); lead = name or words(used)
        while front and (front[-1].is_punct or front[-1].dep_ == "cc"): front = front[:-1]
        if not front or s.pos_ in PRON or ":" in self.doc[front[0].i:start].text or not any(t.pos_ in ("NOUN", "PROPN", "ADP", "VERB") for t in front): return None  # a lone "still" stays where it is
        cut = next((k for k, t in enumerate(after) if t.i > v.i and ((t.text in STOP and (t.head == v or any(t == c.left_edge for c in v.children))) or any(c.dep_ == "advcl" and t == c.left_edge for c in v.children))), len(after))
        apart = any(c.dep_ in ("advcl", "acl") and front[0] in c.subtree for c in v.children); tail = after[cut:]; stop = tail[0].text if tail and tail[0].text in STOP else ""
        one, two = words(after[:cut]), words(tail); last = max(u.i for u in used)
        if "—" in lead and last + 1 < len(self.doc) and "—" in (self.doc[last].text, self.doc[last + 1].text): lead = lead.rstrip("—") + "—"  # a phrase between two dashes keeps both
        return (lead + " " + one).replace("— ", "—") + (", " if apart else " ") + low(front) + (("—" if stop == "—" else stop + " " if stop else ", " if apart else " ") + two if two else "")

    def rows(self):
        out = []
        for v in self.heads:
            inner = [h for h in self.heads if h != v and v.is_ancestor(h)]; gone = [self.lent[h.i] for h in inner if h.i in self.lent]
            mine = [t for t in self.tree(v, inner) if not any(within(t, g) for g in gone)]; s = self.subject(v); said = s is not None
            if v == self.opener: out.insert(0, self.row(self.here, "is", words(mine), "", "", words(mine) + ".", mine)); continue
            top = v
            while top.dep_ == "conj" and top.head in self.heads and top.head.dep_ != "ROOT": top = top.head
            place = ""; drop = set()
            if top.dep_ in ("relcl", "advcl") and any(t.lower_ == "where" and t.head in (top, v) or t.lower_ == "where" and within(t, top) and t.i <= top.i for t in self.tree(top)):
                drop = {t for t in mine if t.lower_ == "where"}
                if top.sent.start == self.first.start and self.opener is not None: place = ("in " if self.here.split()[-1] in INSIDE else "at ") + self.here
                else:
                    host = next((h for h in top.ancestors if h in self.heads), None); place = "where " + words(self.tree(host, [h for h in self.heads if h != host and host.is_ancestor(h)])) if host is not None else ""
            mine = [t for t in mine if t not in drop]; used = set(); new = self.beside(v, mine, s) if v != self.opener else []
            for p, _, whole, tidy in new: mine = [t for t in mine if t not in whole] if tidy else mine
            if said:
                extra = [x for x in self.heads if s.is_ancestor(x)]; whole = [t for t in self.tree(s, extra) if t not in drop and t != v and not (v.i in self.lent and within(t, v))]; pair = [s, *[c for c in s.conjuncts if c.pos_ in ("NOUN", "PROPN") and within(c, s)]]
                both = v.lemma_ in TOGETHER and not has(v, "dobj") or any(c.dep_ == "attr" and c.tag_ == "NNS" for c in v.children)  # "are friends", "meet at the post"
                if len(pair) == 2 and not both and not any(t.text == "—" for t in whole): b = pair[1]; who = [([t for t in whole if not within(t, b) and t.dep_ not in ("cc", "preconj")]), [t for t in whole if within(t, b)]]
                else: who = [whole]
                used = set(whole); names = [words(w) for w in who]
                holder = v.head if v.dep_ == "relcl" else None
                names = [re.sub(r"\b[Ww]hose\b", words([holder, *[c for c in holder.children if c.i < holder.i]]) + "'s", n) if holder is not None else n for n in names]
                if not any(t.pos_ == "NOUN" and t.i < s.i and t.dep_ in SUBJ for t in v.sent): names = [re.sub(r"^[Ii]ts\b", self.here + "'s", n) for n in names]
            else: names = [self.owner(v)]
            obj, where, when, does = [], [place] if place else [], [], [(v.i, None)]
            for c in v.children:
                part = [t for t in self.tree(c, inner) if t not in used and t in mine]
                if not part or c.dep_ == "punct" or (c.dep_ == "mark" and c.lower_ in ("while", "with")): continue
                timed = (c.dep_ == "npadvmod" and any(t.lower_ in TIME for t in part)) or (c.dep_ == "prep" and any(x.dep_ == "pobj" and x.lower_ in TIME for x in c.children)); p = words(part)
                if c.dep_ == "cc": does += [(c.i, c.text)] if any(x.dep_ == "conj" and x not in self.heads for x in v.children) else []
                elif c.dep_ == "conj" and c.pos_ in VERBAL: does.append((c.i, p))
                elif timed or c.lower_ in WHEN or c.dep_ == "advcl": when.append(p)
                elif (c.dep_ == "prep" and c.lower_ in WHERE) or (c.dep_ == "advmod" and any(t.lower_ in WHERE and t.pos_ == "ADP" for t in part) and len(part) > 1): where.append(p)
                elif c.dep_ in ("aux", "auxpass", "neg", "prt", "advmod", "xcomp", "mark"): does.append((c.i, p))
                else: obj.append(p)
            for n, name in enumerate(names):
                one = len(names) > 1 and v.tag_ == "VBP" and not re.search(r"s$", name.split()[-1]); helper = next((c for c in v.children if c.dep_ in ("aux", "auxpass") and c.tag_ == "VBP"), None) if len(names) > 1 else None; verb = one_does(v.text) if one else v.text
                rest = [t for t in mine if t not in used and not (t.dep_ == "mark" and t.head == v and t.lower_ in ("while", "with"))]
                while rest and (rest[-1].dep_ == "cc" or rest[-1].is_punct): rest = rest[:-1]
                if rest and rest[0].dep_ == "cc" and rest[0].lower_ != "both": rest = rest[1:]
                before = [t for t in rest if t.i < min([v.i, *[u.i for u in used]])] if said else []; after = [t for t in rest if t not in before]
                body = " ".join(x for x in (words(before) + "," if words(before) else "", name, re.sub(rf"\b{re.escape(v.text)}\b", verb, words(after), count=1), place) if x)
                if v.pos_ not in VERBAL and not said: name, body = "", words(mine)  # no working verb found: keep the words as they are
                elif said and s.i > v.i and len(names) == 1: body = words([*rest, *used]) + (" " + place if place else "")  # turned-round sentences keep their order
                elif v.i not in {self.opener.i if self.opener is not None else -1} and not has(v, "aux", "auxpass") and (v.tag_ in ("VBG", "VBN") or v.pos_ == "ADJ"):
                    many = (s is not None and (s.tag_ == "NNS" or len(names) == 1 and has(s, "conj"))) or (s is None and self.many(v)); full = finite(v, many); verb = full
                    lead = words(before) + ", " if words(before) else ""; body = lead + name + " " + re.sub(rf"\b{re.escape(v.text)}\b", full, words(after), count=1) + (" " + place if place else "")
                elif said and len(names) == 1 and names[0] == words(whole): body = re.sub(r"\s*,(\s*,)+", ",", words([*rest, *used])) + (" " + place if place else "")  # nothing changed, so keep the sentence's own order and commas
                turned = said and s.lower_ in ("it", "they") and self.meant(v, s) != s
                if said and v.pos_ in VERBAL and (v.dep_ != "advcl" or s.i > v.i): body = self.subject_first(v, s, rest, used, name if len(names) > 1 or name != words(whole) else None) or body
                if helper is not None: body = re.sub(rf"\b{helper.text}\b", one_does(helper.text), body, count=1)
                body = body if turned else self.name_it(body, v, mine, used or self.borrowed(v)); out.append(self.row(name, " ".join(verb if x is None else x for _, x in sorted(does, key=lambda d: d[0])), "; ".join(obj), "; ".join(where), "; ".join(when), body[:1].upper() + body[1:] + ".", [*mine, *used, *drop]))
            for p, o, whole, _ in new: at = "the " + s.text.lower(); thing = words([t for t in whole if t != p and t.i >= o.left_edge.i]); out.append(self.row(thing, "are" if o.tag_ == "NNS" else "is", "", f"{p.text} {at}", "", f"{thing[:1].upper() + thing[1:]} {'are' if o.tag_ == 'NNS' else 'is'} {p.text} {at}.", whole))
        if self.opener is None: out.insert(0, self.row(self.name, "", "(the description never says)", "", "", "", []))
        kept = {t.i for r in out for t in r["tokens"]}
        return out, [t.text for t in self.doc if t.is_alpha and t.i not in kept and t.lower_ != "and"]

    def row(self, who, verb, obj, where, when, line, tokens): return {"subject": who, "verb": verb, "object": obj, "where": where, "when": when, "line": line, "tokens": tokens}


def table(name, para):
    out, lost = Reader(name, para).rows(); cell = lambda x: x.replace("|", "/")
    return [f"## {name}", "", f"> {para}", "", "| | Subject | Verb | Object | Where | When, or while | What Gemma would read |", "|---|---|---|---|---|---|---|", *(f"| {i} | " + " | ".join(cell(r[k]) for k in ("subject", "verb", "object", "where", "when", "line")) + " |" for i, r in enumerate(out, 1)), "", *([f"Words not in any row: {', '.join(lost)}", ""] if lost else [])], out, lost
