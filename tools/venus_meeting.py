"""A place meets a resident for the first time, and what it is in their own world comes out of it. Multinatural mode only.

The writing is six steps (venus_worlding). Here code gathers what those steps read, asks the model, and keeps the result.
It runs the first time a resident is in a place they have no version of. Otherwise the version they have is kept. A version
lives on their own map, under the place (`venus_resident_map.VERSION_KEY`). Tonight's are carried in `episode.json`
(`residents.<id>.place_versions`) and put on the saved map by the Chronicler (`apply_versions`), by id, so doing it twice
changes nothing.

GAPS, on purpose: no wording exists for updating a version, which must start from what is already there, so a place whose
relationships were named anew keeps its version and the night's report says "changed, waiting on wording". The six steps
have no place for a turning card yet; the dealing code is kept and never called. A thing left behind by
play has no record of its own yet (build plan, "one record for things"), so only those in `things.toml` are written.

A happening is written the first time a resident catches it in full, before their turn (`meet_happening`). A faint edge of it
is not yet a meeting. A thing is written the first time a resident is where it is, after the place itself, so that it can grow
from what the place already is for them (`meet_thing`). Neither is on a map, so both live in `state/met-versions.json`, by resident and id.
"""
from __future__ import annotations

import copy
import json
import random
import re
import tomllib
import uuid
from pathlib import Path
from typing import Any, Iterable

import config
import venus_carry as vcarry
import venus_context as vctx
import venus_currents as vc
import venus_grammar
import venus_links as vlinks
import venus_relationships as vrel
import venus_resident_map as resident_map
import venus_worlding as vworld

GROUPS = ("places", "residents", "other")
ANSWER = "what_this_place_is_to_me"
MET_PATH = "state/met-versions.json"
THINGS_FILE = "things.toml"
# Which Narrator calls read a resident's own world, and what of the places that open onto the one they are in.
# How much of the place itself they read is [place_meeting] narrator_reads; `how_you_know` is never in it.
NARRATOR_READS = {"exchange": {"neighbours": "what_it_has_become"}, "resolve": {"neighbours": "what_it_has_become"}}


# ---- What the steps read ----

def _empty(value: Any) -> bool:
    if isinstance(value, dict):
        value = value.values()
    elif isinstance(value, str):
        return not value.strip()
    return any(map(_empty, value)) if not isinstance(value, (int, float)) else False


def map_lines(place: str, character: dict, places_toml: dict) -> list[str]:
    """Where a place is, from the map's own facts. Only places this resident knows are named, by their own names for them."""
    def known(places: Iterable[str]) -> list[tuple[str, str]]:
        return [(other, label) for other in places if other != place and (label := resident_map.label_for(character, other))]

    def reaches(other: str) -> str:
        return "; ".join((places_toml.get(other) or {}).get("open_to") or [])

    here = places_toml.get(place) or {}
    near = known(here.get("neighbours") or [])
    lines = [f"- It opens onto {', '.join(label for _, label in near)}."] if near else []
    lines += [f"- It is open to {reaches(place)}."] if reaches(place) else []
    for other, label in near:
        beyond = ", ".join(name for _, name in known(places_toml[other].get("neighbours") or [])) or "nowhere else"
        lines.append(f"- {label} is open to {reaches(other)}. It opens onto {beyond}." if reaches(other) else f"- {label} opens onto {beyond}.")
    return lines


def already_known(character: dict, connected: dict[str, list[str]], residents: dict[str, str]) -> dict[str, list[str]]:
    """The links code found, then everyone and everything else on the resident's own sheet, each once."""
    met = " ".join(line for lines in connected.values() for line in lines)
    people = list(connected["residents"])
    for who, tie in (character.get("relationships") or {}).items():
        said = [line for line in (tie.get("regard"), *(tie.get("ways") or [])) if line]
        if who in residents and said and not any(line.startswith(f"- {residents[who]}: ") for line in people):
            people.append(f"- {residents[who]}: {' '.join(said)}")
    knows = [line for line in (character.get("world") or {}).get("knowledge") or [] if line not in met]
    return {"places": connected["places"], "residents": people, "other": [*connected["other"], *(f"- {line}" for line in knows)]}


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
         block_text: dict, residents: dict[str, str], company: list[str], mood: str, episode: int,
         round_num: int, out_dir: Path | None = None) -> dict[str, Any]:
    """Write what this place is for this resident and put it on their map (in memory). Returns the version.
    Raises `CallFailed` when a step gives nothing usable; the map is then as it was."""
    worlding = prepare(resident=resident, name=name, character=character, place=place, relationships=relationships, links=links,
                       memories=memories, entries=entries, details=details, places_toml=places_toml, block_text=block_text,
                       residents=residents, company=company, mood=mood)
    written, checked = _write(worlding, caller=caller, label=label, system=system, residents=residents, places_toml=places_toml, out_dir=out_dir)
    version = {"id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"place-version:{resident}:{place}:{episode}:{round_num}")),
               "episode": episode, "round": round_num, "card": "", "checked_for_residents": checked,
               "relationships_fingerprint": relationships["records"][vlinks.key("place", place)]["fingerprint"], "how_it_was": list(worlding.lines), **written}
    resident_map.entry_at(character, place)[resident_map.VERSION_KEY] = version
    return version


def _write(worlding: vworld.Worlding, *, caller: vrel.Caller, label: str, system: str, residents: dict[str, str],
           places_toml: dict, out_dir: Path | None) -> tuple[dict[str, Any], bool]:
    """Run the six steps. Returns what they wrote, and whether every line was checked for residents turned into things."""
    called, grammar = vworld.called(places_toml), venus_grammar.open()
    checked = grammar is not None

    def wrong(answer: dict) -> list[str]:
        """Without the helper, or once it has failed, an answer is taken as it is and the version says it was not checked."""
        nonlocal checked
        if not checked:
            return []
        try:
            return grammar.wrong({field: answer[field] for field in vworld.TURN}, list(residents.values()))
        except venus_grammar.GrammarFailed:
            checked = False
            return []

    def ask(step: str, with_opening: bool, made: vworld.Made) -> dict:
        text, schema, check = made
        opening, text, stem = vworld.plain(system, called) if with_opening else "", vworld.plain(text, called), f"{label}.{step}".replace(".", "-")
        if out_dir:
            (out_dir / f"{stem}-input.txt").write_text(
                vc.model_input_text([{"role": "system", "content": opening}, {"role": "user", "content": text}]), encoding="utf-8")
        reply = vrel.ask(caller, f"{label}.{step}", opening, text, schema,
                         lambda reply: check(reply) + (["every field needs words in it"] if _empty(reply) else []))
        if out_dir:
            (out_dir / f"{stem}-reply.json").write_text(json.dumps(reply, ensure_ascii=False, indent=1), encoding="utf-8")
        return reply

    written = worlding.write(ask, wrong)
    return written, checked


def prepare(*, resident: str, name: str, character: dict, place: str, relationships: dict, links: dict, memories: list[dict],
            entries: list[dict], details: dict, places_toml: dict, block_text: dict, residents: dict[str, str],
            company: list[str], mood: str) -> vworld.Worlding:
    """Everything the steps read, looked up by code."""
    def become(target: str) -> list[str]:
        kind, ident = vlinks.split(target)
        version = resident_map.version_at(character, ident) if kind == "place" else None
        return own_words(version) if version else []

    connected = vlinks.connected(
        vlinks.key("place", place), resident=resident, character=character, state=links, memories=memories, entries=entries,
        details=details, places_toml=places_toml, block_text=block_text, residents=residents, become=become,
        named=lambda target: vrel.named(relationships, target), present=company)
    words, entry, body = block_text["place_meeting"], resident_map.entry_at(character, place), character.get("body") or {}
    already = [f"- {line}" for line in connected["here"]] or [
        words["first_time" if resident_map.is_newly_wandered(entry) else "known_place"].format(name=name)]
    # A place come upon by wandering has no name for them yet, so the steps are not told one.
    wandered, lines = resident_map.is_newly_wandered(entry), relationships["records"][vlinks.key("place", place)]["lines"]
    entity = "this place" if wandered or config.place_meeting_settings()["step_1_unnamed"] else place
    if wandered:
        said = re.compile(rf"\b(t)he {re.escape(place.removeprefix('The '))}\b", re.IGNORECASE)
        lines = [said.sub(lambda m: f"{m.group(1)}his place", line) for line in lines]
    near = {resident_map.label_for(character, other): version["what_it_has_become"].strip()
            for other in (places_toml.get(place) or {}).get("neighbours") or [] if (version := resident_map.version_at(character, other))}
    return vworld.Worlding(
        kind="place", entity=entity, lines=lines, name=name,
        map_lines=map_lines(place, character, places_toml), connected=already_known(character, connected, residents), already=already,
        body_and_temperament=[*(body.get("physical_vocabulary") or body.get("form_vocabulary") or []), *((character.get("personality") or {}).get("temperament") or [])],
        mood=mood, company=f"{' and '.join(vctx.display_name(residents[who]) for who in company) or 'nobody'}.", become=near,
        farther=farther_off(character, [*near, resident_map.label_for(character, place)]),
        within_reach=reachable(places_toml.get(place) or {}) if (character.get("self") or {}).get("parts") else [])


def reachable(held: dict) -> list[str]:
    """Every small thing in a place that a part of a body might be touching. A thing written twice, once shorter, is asked about once."""
    things = list(held.get("within_reach") or [])
    return things + [x for key in ("small_things", "holds_fast") for x in held.get(key) or [] if not any(t.startswith(x) for t in things)]


def in_reach(character: dict, place: str | None, places_toml: dict) -> dict[str, list[str]]:
    """What is within reach in a place for this resident: the things as they now are for them, once the place has become something."""
    held = places_toml.get(place) or {}
    version = resident_map.version_at(character, place) if place and config.perspective_mode() == "multinatural" else None
    if not version:
        return {key: list(held.get(key) or []) for key in ("within_reach", "small_things", "holds_fast")}
    now = version.get("within_reach") or {}
    became = lambda x: next((new for was, new in now.items() if was.startswith(x)), None)  # noqa: E731
    return {key: list(dict.fromkeys(new for x in held.get(key) or [] if (new := became(x)))) for key in ("within_reach", "small_things", "holds_fast")}


# ---- What is past ----

def _night(item: dict) -> int:
    """The last night an item on a map was added to. 0 for what they began with."""
    return max((int(n) for held in item.get("experiences") or [] for n in re.findall(r"\d+", str(held.get("episode_id") or ""))), default=0)


def remembered(entry: dict) -> tuple[list[str], list[str]]:
    """(notes made since the place became what it is, notes from before) for one place on a map. Without a version, nothing is past."""
    version, since, before = entry.get(resident_map.VERSION_KEY), [], []
    for item in [*(entry.get("knowledge") or []), *(entry.get("spatial_relationships") or [])]:
        if item.get("description"):
            (before if version and _night(item) < version["episode"] else since).append(item["description"])
    return since, before


def changed_since(record: dict, character: dict) -> tuple[str, dict] | None:
    """(the resident's name for the place, its version) when a memory is from before that place became what it now is for them."""
    for place in record.get("places") or []:
        version = resident_map.version_at(character, place)
        if version and record["episode"] < version["episode"]:
            return resident_map.label_for(character, place), version
    return None


# ---- A happening or a thing ----

def happening_lines(happening: dict, unknown: Iterable[str]) -> list[str]:
    """What a happening is, one thing said a line. A place in `unknown` is not named. Raises CallFailed when it cannot be cut."""
    text = (happening.get("what_begins") or "").strip() or vcarry.sensed_text(happening)
    for place in sorted(unknown, key=len, reverse=True):
        text = re.sub(rf"\b(t)he {re.escape(place.removeprefix('The '))}\b", lambda m: f"{m.group(1)}his place", text, flags=re.IGNORECASE)
    grammar = venus_grammar.open()
    if grammar is None:
        raise vrel.CallFailed("the helper that cuts a happening into lines is not set up here")
    try:
        lines = grammar.lines("this happening", text, "happening")
    except (venus_grammar.GrammarFailed, ValueError) as exc:
        raise vrel.CallFailed(f"it could not be cut into lines: {exc}") from exc
    if not lines:
        raise vrel.CallFailed("nothing is written about it")
    return lines


def prepare_happening(*, character: dict, happening: dict, places_toml: dict, **known: Any) -> vworld.Worlding:
    """Everything the steps read about a happening. Only places this resident knows are named."""
    where = happening.get("where") if happening.get("where") in places_toml else None
    unknown = [place for place in places_toml if not place.startswith("_") and not resident_map.label_for(character, place)]
    return _found(kind="happening", entity="this happening", target=vlinks.key("happening", happening["id"]), where=where,
                  near=[where, *((places_toml.get(where) or {}).get("neighbours") or [])], lines=lambda: happening_lines(happening, unknown),
                  character=character, places_toml=places_toml, **known)


def prepare_thing(*, resident: str, thing: dict, **known: Any) -> vworld.Worlding:
    """Everything the steps read about a thing in `things.toml`. What a resident already does with it is told as that."""
    return _found(kind="thing", entity=thing["name"], target=vlinks.key("thing", thing["id"]), where=thing["where"], near=thing["near"],
                  lines=lambda: thing["lines"], said_where=thing["where_it_is"], met=(thing.get("met") or {}).get(resident), resident=resident, **known)


def _found(*, kind: str, entity: str, target: str, where: str | None, near: Iterable[str | None], lines: Any, resident: str, name: str,
           character: dict, relationships: dict, links: dict, memories: list[dict], entries: list[dict], details: dict, places_toml: dict,
           block_text: dict, residents: dict[str, str], company: list[str], mood: str, said_where: str | None = None,
           met: str | None = None) -> vworld.Worlding:
    words, body = block_text["found_meeting"], character.get("body") or {}
    label = lambda place: resident_map.label_for(character, place)  # noqa: E731
    near = [place for place in dict.fromkeys(near) if place and label(place)]

    def become(target: str) -> list[str]:
        kind, ident = vlinks.split(target)
        version = resident_map.version_at(character, ident) if kind == "place" else None
        return own_words(version) if version else []

    connected = vlinks.connected(
        target, resident=resident, character=character, state=links, memories=memories, entries=entries, details=details,
        places_toml=places_toml, block_text=block_text, residents=residents, become=become,
        named=lambda linked: vrel.named(relationships, linked), present=company)
    for place in near:
        about = become(vlinks.key("place", place)) or vrel.named(relationships, vlinks.key("place", place))
        line = block_text["links"]["place_line"].format(place=label(place), text=" ".join(about))
        if about and not any(held.startswith(f"- {label(place)}: ") for held in connected["places"]):
            connected["places"].append(line)
    around = [f"- {said_where}" if said_where and label(where) else words["where"].format(place=label(where)) if where and label(where)
              else words["where_unknown"].format(name=name)]
    if near:
        around.append(words["nearest"].format(places=", ".join(label(place) for place in near)))
    for place in near:
        opens = "; ".join((places_toml[place].get("open_to") or []))
        onto = ", ".join(label(other) for other in places_toml[place].get("neighbours") or [] if label(other)) or "nowhere else"
        around.append(f"- {label(place)} is open to {opens}. It opens onto {onto}." if opens else f"- {label(place)} opens onto {onto}.")
    knows = already_known(character, connected, residents)
    here = [line for line in knows["other"] if met and line.startswith(f"- {met}")]
    knows["other"] = [line for line in knows["other"] if line not in here]
    return vworld.Worlding(
        kind=kind, entity=entity, lines=lines(), name=name, map_lines=around, connected=knows,
        already=[*here, *(f"- {line}" for line in connected["here"])] or [words["first_time"].format(name=name, kind=kind)],
        body_and_temperament=[*(body.get("physical_vocabulary") or body.get("form_vocabulary") or []), *((character.get("personality") or {}).get("temperament") or [])],
        mood=mood, company=f"{' and '.join(vctx.display_name(residents[who]) for who in company) or 'nobody'}.",
        become={label(place): version["what_it_has_become"].strip() for place in near if (version := resident_map.version_at(character, place))},
        farther=farther_off(character, [label(place) for place in near]))


def farther_off(character: dict, besides: Iterable[str | None]) -> dict[str, str]:
    """What every other place on their map has become for them, by their own names for it."""
    beside = set(besides)
    return {entry["place"]: entry[resident_map.VERSION_KEY]["what_it_has_become"].strip()
            for entry in (character.get("world") or {}).get("known_places") or []
            if isinstance(entry, dict) and entry.get(resident_map.VERSION_KEY) and entry["place"] not in beside}


def load_things(worldbuilding: Path) -> list[dict[str, Any]]:
    path = Path(worldbuilding) / THINGS_FILE
    return [{"id": ident, **held} for ident, held in tomllib.loads(path.read_text(encoding="utf-8")).items()] if path.exists() else []


def meet_found(kind: str, found: dict, *, caller: vrel.Caller, label: str, system: str, resident: str, residents: dict[str, str],
               places_toml: dict, episode: int, round_num: int, out_dir: Path | None = None, **known: Any) -> dict[str, Any]:
    """Write what this happening or thing is for this resident. Raises `CallFailed` when nothing usable came."""
    prepare_it = prepare_happening if kind == "happening" else prepare_thing
    worlding = prepare_it(**{kind: found}, resident=resident, residents=residents, places_toml=places_toml, **known)
    written, checked = _write(worlding, caller=caller, label=label, system=system, residents=residents, places_toml=places_toml, out_dir=out_dir)
    return {"id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"{kind}-version:{resident}:{found['id']}:{episode}:{round_num}")),
            "episode": episode, "round": round_num, "checked_for_residents": checked, "kind": kind, "name": found["name"],
            **({"met": met} if kind == "thing" and (met := (found.get("met") or {}).get(resident)) else {}), **written}


def found_narrator_lines(met: list[dict], name: str, block_text: dict) -> list[str]:
    """What the Narrator reads of the happenings and things one resident has met. `met`: {"name", "text"}."""
    words = block_text["found_meeting"]
    return [line for row in met for line in ("", words["narrator_heading"].format(name=name, found=row["name"]), "",
                                             block_text["place_meeting"]["narrator_line"].format(text=row["text"]))]


def load_met(story_dir: Path) -> dict[str, Any]:
    path = Path(story_dir) / MET_PATH
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"version": 1, "residents": {}}


def dump_met(state: dict) -> str:
    return json.dumps(state, ensure_ascii=False, indent=1) + "\n"


def keep_met(state: dict, episode: dict) -> None:
    """Put tonight's versions of happenings and things with the saved ones. Doing the same night twice changes nothing."""
    for resident, info in (episode.get("residents") or {}).items():
        for row in (info or {}).get("met_versions") or []:
            state["residents"].setdefault(resident, {})[row["id"]] = copy.deepcopy(row["version"])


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
        lines += ["", words["narrator_here_heading"].format(name=name, place=resident_map.label_for(character, place)), "", words["narrator_changed"].format(name=name), ""]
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


def resident_lines(version: dict, name: str, place: str, block_text: dict) -> list[str]:
    """How the place turns toward the resident, for the round in which it was written."""
    words = block_text["place_meeting"]
    return [words["event_heading" if version.get("event") else "resident_heading"], "", words["resident_intro"].format(name=name), "", words["earlier_tonight"].format(place=place), "", version["what_it_has_become"].strip()]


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
