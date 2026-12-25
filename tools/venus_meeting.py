"""Step 2: a place's web of relationships meets a resident's, and what the place is for them comes out of it
(docs/world-building-build-plan.md, "Current design" 3). Multinatural mode only.

It runs the first time a resident is in a place they have no version of. Otherwise the version they have is kept. A version lives on their own map, under the place
(`venus_resident_map.VERSION_KEY`). Tonight's are carried in `episode.json` (`residents.<id>.place_versions`) and
put on the saved map by the Chronicler (`apply_versions`), by id, so doing it twice changes nothing.

GAP, on purpose: no wording exists for updating a version, which must start from what is already there. A place whose
relationships were named anew keeps its version, and the night's report says "changed, waiting on wording". A new event, a changed bond, a won roll and a
comparison that took hold belong to later stages.
"""
from __future__ import annotations

import copy
import json
import random
import tomllib
import uuid
from pathlib import Path
from typing import Any, Iterable

import config
import venus_context as vctx
import venus_currents as vc
import venus_links as vlinks
import venus_relationships as vrel
import venus_resident_map as resident_map

GROUPS = ("places", "residents", "other")
ANSWER = "what_this_place_is_to_me"
# Which Narrator calls read a resident's own world, and what of the places that open onto the one they are in.
# How much of the place itself they read is [place_meeting] narrator_reads; `how_you_know` is never in it.
NARRATOR_READS = {"exchange": {"neighbours": "what_it_has_become"}, "resolve": {"neighbours": "what_it_has_become"}}


# ---- The message ----

def template(groups: Iterable[str]) -> str:
    """two-webs-meet.md with every empty group's heading and its two fields left out; with no group at all, the
    heading and lead-in lines around them go too."""
    text, groups = vrel.prompt("two-webs-meet.md"), list(groups)

    def without(part: str) -> None:
        nonlocal text
        if text.count(part) != 1:
            raise ValueError(f"two-webs-meet.md no longer holds this part once: {part[:60]!r}")
        text = text.replace(part, "")

    def between(start: str, end: str) -> str:
        return text[text.index(start):text.index(end)]

    if not groups:
        without(between("## {Name}'s already-known world\n", "## What {name} has already done"))
        without(between("For {name}'s already-known world, write:\n", "Then, develop your above output"))
        without(between("Draw in the worldbuilding from your `known_connections` answers", "Keep your own wording"))
        return text
    headings = {"places": "### Places", "residents": "### Residents", "other": "### Other things"}
    for group in GROUPS:
        if group not in groups:
            without(f"{headings[group]}\n\n{{connected_{group}}}\n\n")
            for field in (f"- `how_you_know_{group}`", f"- `known_connections_{group}`"):
                without(next(line for line in text.splitlines(keepends=True) if line.startswith(field)))
    return text


def relationships_text(items: list[dict]) -> str:
    return "\n\n".join(f"{number}. {item['relationship']}\n"
                       f"   - What it makes possible, and where it creates friction: {item['affordances']}\n"
                       f"   - Why it matters: {item['mattering']}\n"
                       f"   - What remains true: {item['what_remains_true']}" for number, item in enumerate(items, 1))


def message(*, kind: str, items: list[dict], name: str, character: dict, connected: dict[str, list[str]], already: list[str],
            mood: str, doing: str, company: list[str], card: str | None = None) -> tuple[str, dict]:
    """(user message, reply schema). `items` come from `venus_relationships.for_step_two`; `name` is "the Cat"."""
    cues = tomllib.loads(vrel.prompt("cues.toml"))
    groups = [group for group in GROUPS if connected[group]]
    body = character.get("body") or {}
    lines = [*(body.get("physical_vocabulary") or body.get("form_vocabulary") or []),
             *((character.get("personality") or {}).get("temperament") or [])]
    text = vrel.fill(template(groups), {
        "what_is_added": f"{cues['added']['note_heading']}\n\n{cues['turning_cards'][card]}\n\n" if card else "",
        "turn_field": cues["added"]["turn_field"] if card else "", "comes_to": "comes to a place" if kind == "place" else f"meets a {kind}"})
    # The template's own words are filled first, so nothing in the records can be taken for a placeholder.
    text = vrel.fill(text, {"kind": kind, "name": name, "Name": name[0].upper() + name[1:]})
    text = vrel.fill(text, {
        "body_and_temperament": "\n".join(f"- {line}" for line in lines), "mood": mood,
        **{f"connected_{group}": "\n".join(connected[group]) for group in groups},
        "already_done_here": "\n".join(already), "company": f"{' and '.join(company) or 'nobody'}.",
        "what_i_do": doing.strip(), "relationships": relationships_text(items)})
    numbers = {"type": "integer", "enum": list(range(1, len(items) + 1))}
    props = {"the_turn": vrel.TEXT} if card else {}
    props["relationships"] = vrel.rows({"number": numbers, "how_you_know": vrel.TEXT, "how_they_entangle": vrel.TEXT,
                                        "how_it_manifests": vrel.TEXT}, minItems=len(items), maxItems=len(items))
    for group in groups:
        props |= {f"how_you_know_{group}": vrel.TEXT, f"known_connections_{group}": vrel.TEXT}
    return text, vrel.obj(props | {"what_it_has_become": vrel.TEXT})


def check_reply(reply: dict, count: int) -> list[str]:
    errors = [] if sorted(row["number"] for row in reply["relationships"]) == list(range(1, count + 1)) else ["each numbered relationship once"]
    return errors + ([] if reply["what_it_has_become"].strip() else ["`what_it_has_become` is empty"])


# ---- Cards ----

def last_card(character: dict) -> str | None:
    """The card in the newest version this resident holds, if it had one."""
    held = [entry[resident_map.VERSION_KEY] for entry in (character.get("world") or {}).get("known_places") or []
            if isinstance(entry, dict) and entry.get(resident_map.VERSION_KEY)]
    return max(held, key=lambda version: (version["episode"], version["round"]))["card"] or None if held else None


def deal_card(character: dict, *, absent_companion: bool, seed: str) -> str | None:
    """A turning card, by the [place_meeting] chance (0 = off). Never the last one again for this resident, and
    borrowed_presence only when somebody they know, who is not here, is in the input."""
    dice, chance = random.Random(seed), config.place_meeting_settings()["card_chance"]
    if dice.random() >= chance:
        return None
    cards = [card for card in tomllib.loads(vrel.prompt("cues.toml"))["turning_cards"]
             if card != last_card(character) and (absent_companion or card != "borrowed_presence")]
    return dice.choice(cards)


# ---- One meeting ----

def wants_meeting(character: dict, place: str, relationships: dict) -> str | None:
    """Why this place should be met now ("first", "changed"), or None to leave things as they are."""
    record = relationships["records"].get(vlinks.key("place", place))
    if record is None or resident_map.entry_at(character, place) is None:
        return None
    version = resident_map.version_at(character, place)
    if version is None:
        return "first"
    return "changed" if version["relationships_fingerprint"] != record["fingerprint"] else None


def meet(*, caller: vrel.Caller, label: str, system: str, resident: str, name: str, character: dict, place: str,
         relationships: dict, links: dict, memories: list[dict], entries: list[dict], details: dict, places_toml: dict,
         block_text: dict, residents: dict[str, str], company: list[str], mood: str, doing: str, episode: int,
         round_num: int, seed: Any, out_dir: Path | None = None) -> dict[str, Any]:
    """Write what this place is for this resident and put it on their map (in memory). Returns the version.
    Raises `CallFailed` when the call gives nothing usable; the map is then as it was."""
    text, schema, card, count = prepare(
        resident=resident, name=name, character=character, place=place, relationships=relationships, links=links, memories=memories,
        entries=entries, details=details, places_toml=places_toml, block_text=block_text, residents=residents, company=company,
        mood=mood, doing=doing, card_seed=f"{seed}/{episode}/{round_num}/{resident}/{place}/card")
    stem = label.replace(".", "-")
    if out_dir:
        (out_dir / f"{stem}-input.txt").write_text(
            vc.model_input_text([{"role": "system", "content": system}, {"role": "user", "content": text}]), encoding="utf-8")
    reply = vrel.ask(caller, label, system, text, schema, lambda reply: check_reply(reply, count))
    if out_dir:
        (out_dir / f"{stem}-reply.json").write_text(json.dumps(reply, ensure_ascii=False, indent=1), encoding="utf-8")
    version = {"id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"place-version:{resident}:{place}:{episode}:{round_num}")),
               "episode": episode, "round": round_num, "card": card or "",
               "relationships_fingerprint": relationships["records"][vlinks.key("place", place)]["fingerprint"], **reply}
    resident_map.entry_at(character, place)[resident_map.VERSION_KEY] = version
    return version


def prepare(*, resident: str, name: str, character: dict, place: str, relationships: dict, links: dict, memories: list[dict],
            entries: list[dict], details: dict, places_toml: dict, block_text: dict, residents: dict[str, str],
            company: list[str], mood: str, doing: str, card_seed: str) -> tuple[str, dict, str | None, int]:
    """Everything the call reads, looked up by code: (message, schema, card, number of relationships)."""
    def become(target: str) -> list[str]:
        kind, ident = vlinks.split(target)
        version = resident_map.version_at(character, ident) if kind == "place" else None
        return own_words(version) if version else []

    connected = vlinks.connected(
        vlinks.key("place", place), resident=resident, character=character, state=links, memories=memories, entries=entries,
        details=details, places_toml=places_toml, block_text=block_text, residents=residents, become=become,
        named=lambda target: vrel.named(relationships, target), present=company)
    words, entry = block_text["place_meeting"], resident_map.entry_at(character, place)
    already = [f"- {line}" for line in connected["here"]] or [
        words["first_time" if resident_map.is_newly_wandered(entry) else "known_place"].format(name=name)]
    known = [who for who in residents if (character.get("relationships") or {}).get(who) and who not in company]
    absent = any(line.startswith(f"- {residents[who]}: ") for who in known for line in connected["residents"])
    card = deal_card(character, absent_companion=absent, seed=card_seed)
    items = vrel.for_step_two(relationships["records"][vlinks.key("place", place)])
    text, schema = message(kind="place", items=items, name=name, character=character, connected=connected, already=already, mood=mood,
                           doing=doing, company=[vctx.display_name(residents[who]) for who in company], card=card)
    return text, schema, card, len(items)


# ---- Who reads a version ----

def own_words(version: dict) -> list[str]:
    """What the place is for its resident, as a line for their own map or a neighbour: with their own answer last."""
    return [text for text in (version["what_it_has_become"].strip(), (version.get(ANSWER) or "").strip()) if text]


def narrator_lines(call: str, character: dict, name: str, place: str, places_toml: dict, block_text: dict) -> list[str]:
    """What a Narrator call reads of this resident's own world while they are in `place` (NARRATOR_READS).
    Places go by the resident's own words for them, and `how_you_know` stays in code."""
    if call not in NARRATOR_READS:
        return []
    reads, words, lines = NARRATOR_READS[call], block_text["place_meeting"], []
    amount = config.place_meeting_settings()["narrator_reads"]
    version = resident_map.version_at(character, place)

    def answer(version: dict) -> list[str]:
        said = (version.get(ANSWER) or "").strip()
        return [words["narrator_answer"].format(name=name, answer=said)] if said else []

    if version:
        lines += ["", words["narrator_here_heading"].format(name=name, place=resident_map.label_for(character, place)), ""]
        if amount != "what_it_has_become":
            told = [version.get("the_turn"), *(version.get(f"known_connections_{group}") for group in GROUPS)]
            line = words["narrator_relationship" if amount == "whole" else "narrator_manifests"]
            lines += [line.format(**row) for row in version["relationships"]]
            lines += [words["narrator_line"].format(text=text) for text in told if text]
        lines += [words["narrator_line"].format(text=version["what_it_has_become"]), *answer(version)]
    if reads.get("neighbours"):
        near = []
        for other in (places_toml.get(place) or {}).get("neighbours") or []:
            held = resident_map.version_at(character, other)
            if held:
                near.append(words["narrator_neighbour"].format(place=resident_map.label_for(character, other), text=" ".join(own_words(held))))
        if near:
            lines += ["", words["narrator_neighbours_heading"].format(name=name), "", *near]
    return lines


def resident_lines(version: dict, name: str, block_text: dict) -> list[str]:
    """How the place turns toward the resident, for the round in which it was written."""
    words = block_text["place_meeting"]
    return [words["resident_heading"], "", words["resident_intro"].format(name=name), "", version["what_it_has_become"].strip()]


def contact_lines(character: dict, name: str, place: str, views: list[dict], block_text: dict, residents: dict[str, str],
                  notes: list[str]) -> list[str]:
    """What first contact is given of a resident besides their body: notes, relationships, continuing encounters."""
    words, label = block_text["place_meeting"], resident_map.label_for(character, place)
    bonds = [f"{residents[who]}: {' '.join(lines)}" for who, tie in (character.get("relationships") or {}).items()
             if (lines := [line for line in (tie.get("regard"), *(tie.get("ways") or [])) if line])]
    meeting = [" ".join(text for text in (view["experience"], view.get("what_remains_open")) if text) for view in views]
    out = []
    for key, items in (("contact_notes", notes if label else []), ("contact_relationships", bonds), ("contact_views", meeting)):
        if any(items):
            out.append(words[key].format(name=name, place=label, items="\n".join(f"- {item}" for item in items if item)))
    return out


# ---- Into the saved map ----

def memory_of(version: dict, resident: str, place: str, label: str, block_text: dict) -> dict[str, Any]:
    """An earlier version of a place, as a memory its resident can find. `label` is their own name for it."""
    text, *said = own_words(version)
    words = block_text["place_meeting"]
    return {"id": f"place-version-{version['id']}", "episode": version["episode"], "kind": "place_version", "perspective": resident,
            "visible_to": [resident], "places": [place], "characters": [resident], "tags": [vctx.slug(place)],
            "text": words["memory_answer"].format(text=text, answer=said[0], place=label) if said else words["memory"].format(text=text, place=label)}


def apply_versions(characters: dict[str, dict], episode: dict, block_text: dict) -> tuple[set[str], list[dict], list[dict]]:
    """Put tonight's versions on each resident's own map. Returns the residents whose map changed, the versions
    they replaced (as memories), and every version that could not be placed. Applying the same night again does nothing."""
    changed, memories, unplaced = set(), [], []
    for resident, info in (episode.get("residents") or {}).items():
        for row in (info or {}).get("place_versions") or []:
            entry = resident_map.entry_at(characters[resident], row["place"]) if resident in characters else None
            if entry is None:
                unplaced.append({"resident": resident, "place": row["place"], "reason": "the place is not on their map"})
                continue
            before = entry.get(resident_map.VERSION_KEY)
            if before == row["version"]:
                continue
            if before and before["id"] != row["version"]["id"]:
                memories.append(memory_of(before, resident, row["place"], entry["place"], block_text))
            entry[resident_map.VERSION_KEY] = copy.deepcopy(row["version"])
            changed.add(resident)
    return changed, memories, unplaced


def in_use(characters: dict[str, dict], visited: dict[str, list[str]]) -> dict[str, dict[str, dict]]:
    """{resident: {place: version}} for the places they were in tonight, for the night's archive."""
    found = {resident: {place: copy.deepcopy(version) for place in places
                        if (version := resident_map.version_at(characters[resident], place))}
             for resident, places in visited.items() if resident in characters}
    return {resident: held for resident, held in found.items() if held}
