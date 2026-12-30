"""What play adds to a place (storyteller-design-plan §9.10): the layout, the state, and `chronicler.places`.

A place is a general line and one bullet per particular thing, both cut from the seed's description, then
numbered additions. An addition holds one line per resident who met it. The state is
`story/state/place-details.json`; an addition's `id` never changes, and its number is its position in the list.
Models see residents by name; the state keeps their slugs.
"""
from __future__ import annotations

import copy
import json
import re
import uuid
from pathlib import Path
from typing import Any, Callable

import config
import venus_context as vctx
import venus_growth_contract as vgrowth
from venus_reply_parts import PartError
import venus_resident_map as resident_map

LABEL = "chronicler.places"
STEM = LABEL.replace(".", "-")
STATE_PATH = "state/place-details.json"


# ---- Layout ----

def place_clauses(description: str) -> tuple[str, list[str]]:
    """The general line (first sentence), then each later sentence cut at its semicolons, as the seed words it."""
    general, *rest = re.split(r"(?<=[.!?])\s+", description)
    clauses = [clause.strip().rstrip(".!?") for sentence in rest for clause in sentence.split("; ")]
    return general, [clause for clause in clauses if clause]


def place_layout(description: str) -> tuple[str, list[str]]:
    """The general line and one tidy bullet per particular thing."""
    general, clauses = place_clauses(description)
    clauses = [clause.removeprefix("and ") for clause in clauses]
    return general, [clause[0].upper() + clause[1:] + "." for clause in clauses]


def seed_lines(place: str, description: str) -> list[str]:
    general, features = place_layout(description)
    return [f"{place}: {general}", *(f"  - {feature}" for feature in features)]


def addition_lines(ctx: dict, additions: list[dict], names: dict[str, str]) -> list[str]:
    """Numbered additions, each line under the name of the resident who met it so."""
    out = []
    for number, addition in enumerate(additions, 1):
        lines = [{"resident": names.get(line["resident"], line["resident"]), "as_met": line["as_met"]}
                 for line in addition["lines"]]
        if len(lines) == 1:
            out.append(vctx._t(ctx, "chronicler_places.gathered_single", number=number, **lines[0]))
        else:
            out.append(vctx._t(ctx, "chronicler_places.gathered_entry", number=number))
            out += [vctx._t(ctx, "chronicler_places.gathered_resident_line", **line) for line in lines]
    return out


# ---- State ----

def load(story_dir: Path) -> dict[str, Any]:
    path = Path(story_dir) / STATE_PATH
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"version": 1, "places": {}}


def dump(details: dict) -> str:
    return json.dumps(details, ensure_ascii=False, indent=1) + "\n"


def additions_at(details: dict, place: str) -> list[dict]:
    return (details["places"].get(place) or {}).get("additions") or []


def apply_reply(details: dict, reply: dict, *, episode: int, slugs: dict[str, str],
                sources: list[str]) -> tuple[dict, list[dict]]:
    """The state with a checked reply applied, and each line it wrote. `new` lines are a resident's first there."""
    details = copy.deepcopy(details)
    episode_id = f"episode-{episode:03d}"
    night = {"episode_id": episode_id, "sources": list(sources)}
    written = []

    def note(place: str, number: int, addition: dict, line: dict, new: bool) -> None:
        written.append({"place": place, "number": number, "id": addition["id"], "resident": line["resident"],
                        "as_met": line["as_met"], "new": new, **({"links": item["links"]} if "links" in item else {})})

    for item in reply["revise"]:
        addition = additions_at(details, item["place"])[item["number"] - 1]
        slug, as_met = slugs[item["resident"]], item["as_met"].strip()
        line = next((line for line in addition["lines"] if line["resident"] == slug), None)
        if line is None:
            line = {"resident": slug, "as_met": as_met, "nights": [copy.deepcopy(night)]}
            addition["lines"].append(line)
            note(item["place"], item["number"], addition, line, True)
        elif line["as_met"] != as_met:
            line.setdefault("earlier", []).append({"as_met": line["as_met"], "until": episode_id})
            line["as_met"] = as_met
            line["nights"].append(copy.deepcopy(night))
            note(item["place"], item["number"], addition, line, False)
    for item in reply["append"]:
        additions = details["places"].setdefault(item["place"], {"additions": []})["additions"]
        number = len(additions) + 1
        ident = str(uuid.uuid5(uuid.NAMESPACE_URL, f"place-detail:{item['place']}:{episode_id}:{number}"))
        line = {"resident": slugs[item["resident"]], "as_met": item["as_met"].strip(), "nights": [copy.deepcopy(night)]}
        additions.append({"id": ident, "lines": [line]})
        note(item["place"], number, additions[-1], line, True)
    return details, written


# ---- The night's material ----

def night_places(ep: dict, opening_places: dict[str, str], valid_places: set[str]
                 ) -> tuple[dict[str, list[str]], dict[int, dict[str, str]]]:
    """({place: residents who were there tonight}, {round: where each resident was as it began}).
    Somewhere off the map is not a place that can hold anything."""
    visited: dict[str, list[str]] = {}
    starts: dict[int, dict[str, str]] = {}

    def at(resident: str, place: str | None) -> str | None:
        place = resident_map.normalize_place(place or "", valid_places)
        if place not in valid_places:
            return None
        if resident not in visited.setdefault(place, []):
            visited[place].append(resident)
        return place

    where = {resident: at(resident, place) for resident, place in opening_places.items()}
    for log in ep.get("rounds") or []:
        starts[log["round"]] = {resident: place for resident, place in where.items() if place}
        for exchange in log.get("exchanges") or []:
            for resident in exchange.get("participants") or []:
                at(resident, exchange.get("place"))
        for outcome in (log.get("resolved") or {}).get("outcomes") or []:
            if outcome.get("resident") in where:
                where[outcome["resident"]] = at(outcome["resident"], outcome.get("new_place"))
    return visited, starts


def visible_actions(ep: dict, starts: dict[int, dict[str, str]], names: dict[str, str],
                    valid_places: set[str]) -> list[str]:
    """Actions shared by the Narrator, or the outward form answer on older turns."""
    lines = []
    for log in ep.get("rounds") or []:
        done = []
        outcomes = {o.get("resident"): o for o in (log.get("resolved") or {}).get("outcomes") or []}
        for resident, reply in (log.get("resident_replies") or {}).items():
            if not isinstance(reply, dict):
                continue
            if reply.get("page"):
                outcome = outcomes.get(resident) or {}
                text = outcome.get("visible_activity")
                place = resident_map.normalize_place(outcome.get("new_place") or "", valid_places)
                place = place if place in valid_places else None
            else:
                text = reply.get("what_i_do")
                place = starts[log["round"]].get(resident)
            done.append((resident, place, text))
        for exchange in log.get("exchanges") or []:
            page_writer = {resident: bool((reply or {}).get("page"))
                           for resident, reply in (log.get("resident_replies") or {}).items()}
            for beat in exchange.get("beats") or []:
                reply = beat.get("listener_reply") or {}
                if page_writer.get(beat.get("speaker")):
                    # What the other one took it for is not what happened there.
                    done.append((beat.get("speaker"), exchange.get("place"), beat.get("what_happened", beat.get("what_they_did"))))
                if not reply.get("page"):
                    done.append((beat.get("listener"), exchange.get("place"), reply.get("what_i_do")))
                page_writer[beat.get("listener")] = bool(reply.get("page"))
        acts = [f"  - {names.get(resident, resident)} ({place}): {text.strip()}"
                for resident, place, text in done if place and isinstance(text, str) and text.strip()]
        if acts:
            lines += [f"- **Round {log['round']}:**", *acts]
    return lines

def outward_account(round_summaries: list[dict]) -> list[str]:
    """The Narrator's outward account, as the world Chronicler reads it (`build_world_chronicler_slice`), but for how a misread gesture
    was taken: a place's own record is only told what happened there."""
    lines = []
    for summary in round_summaries:
        plain = {**summary, "public_exchanges": summary.get("what_was_done", summary.get("public_exchanges"))}
        if events := vctx._world_round_events(plain, include_turns=False):
            lines += [f"- **Round {summary['round']}:**", *events]
    return lines


def input_text(ctx: dict) -> tuple[str, str, dict]:
    """The assembler's `chronicler_places_input` block."""
    data = ctx["chronicler_data"]
    names, details = data["names"], data["place_details"]
    descriptions = vctx.seed_place_descriptions(ctx["seed_text"])
    guide = config.continuity_settings()["place_knowledge_soft_cap"]
    lines = [_t(ctx, "places_heading"), "", _t(ctx, "places_intro")]
    for place in data["visited"]:
        additions = additions_at(details, place)
        lines += ["", *seed_lines(place, descriptions[place])]
        if additions:
            lines += [_t(ctx, "gathered_heading"), *addition_lines(ctx, additions, names)]
        if len(additions) > guide:
            lines.append(_t(ctx, "soft_consolidate_note", place=place, count=len(additions), threshold=guide))
    none = vctx._t(ctx, "world_passes.none_yet")
    for key, body in (("world_entries", data["world_entries"]), ("narrator_account", "\n".join(data["account"])),
                      ("visible_actions", "\n".join(data["actions"]))):
        lines += ["", _t(ctx, f"{key}_heading"), "", _t(ctx, f"{key}_intro"), "", body or none]
    # Empty until the Storyteller exists.
    if data.get("storyteller_lines"):
        lines += ["", _t(ctx, "storyteller_lines_heading"), "", _t(ctx, "storyteller_lines_intro"), "",
                  *(f"- {line}" for line in data["storyteller_lines"])]
    if data.get("link_choices"):
        import venus_links
        lines += ["", venus_links.choices_text(data["link_choices"], ctx["block_text"])]
    return "\n".join(lines), "tonight's visited places, outward account and visible actions", {"places": list(data["visited"])}


def _t(ctx: dict, key: str, **values: Any) -> str:
    return vctx._t(ctx, f"chronicler_places.{key}", **values)


# ---- Who receives it: the Diviner and the Narrator ----

def diviner_text(ctx: dict) -> tuple[str, str, dict]:
    """Every addition, for the Diviner beside the seed's descriptions. Empty until play has added something."""
    lines = []
    for place, entry in load(ctx["story_dir"])["places"].items():
        lines.append(vctx._t(ctx, "diviner_places.place_item", place=place))
        lines += [vctx._t(ctx, "diviner_places.resident_line", resident=ctx["cast"][line["resident"]]["name"],
                          as_met=line["as_met"]) for addition in entry["additions"] for line in addition["lines"]]
    if lines:
        lines = [vctx._t(ctx, "diviner_places.heading"), "", vctx._t(ctx, "diviner_places.intro"), "", *lines]
    return "\n".join(lines), f"story/{STATE_PATH}", {}


def resident_view(character: dict, place: str) -> list[list[str]]:
    """What one resident's own map holds of a place, one list of lines per part. What the place has become for them
    is read apart from this (venus_meeting.narrator_lines)."""
    label = resident_map.label_for(character, place)
    entry = next((entry for entry in (character.get("world") or {}).get("known_places") or []
                  if isinstance(entry, dict) and entry.get("place") == label), {})
    parts = [[item["description"] for item in entry.get(key) or [] if item.get("description")]
             for key in ("knowledge", "spatial_relationships")]
    return [part for part in parts if part]


def _resident_block(ctx: dict, resident: str, place: str, call: str, words: str | None) -> list[str]:
    """`{place} as {name} knows it`. A place the resident wandered into, or is reaching for the first time, goes by
    their own `words`. One that is not on their map and has no words of theirs is left out: its real name is not theirs."""
    character = ctx["characters"][resident]
    full = ctx["cast"][resident]["name"]
    name = vctx.display_name(full)
    label = resident_map.label_for(character, place)
    version = ctx.get("perspective_mode") == "multinatural" and resident_map.version_at(character, place)
    if version:   # what they knew before it changed is told apart, after what it is now
        import venus_meeting
        items = [f"- {line}" for line in venus_meeting.remembered(resident_map.entry_at(character, place))[0]]
    else:
        items = [f"- {line}" for part in resident_view(character, place) for line in part]
    if label is not None:
        words = resident_map.newly_wandered_words(character, place)
    elif not words:
        return []
    if words is not None:
        return ["", _n(ctx, "resident_map_wandered_heading", name=name, words=words.strip().rstrip(".")), "",
                _n(ctx, "resident_map_wandered_intro", name=full), *([""] if items else []), *items]
    if version and not items:
        return ["", _n(ctx, "resident_map_heading", place=label, name=name)]
    body = ([_n(ctx, f"{call}_resident_map_intro", place=label, name=name), "", *items] if items
            else [_n(ctx, "resident_map_empty", place=label, name=full)])
    return ["", _n(ctx, "resident_map_heading", place=label, name=name), "", *body]


def narrator_text(ctx: dict) -> tuple[str, str, dict]:
    """Two blocks for the Narrator (§9.10): by place, then by resident from each one's own map.

    `narrator_data["place_view"]` holds the `call`, where each resident is (`here`) and where each is stepping
    (`toward`), and their own words for a place they do not know (`here_words`, `toward_words`). The Judge gets
    the additions alone. Somewhere off the map holds nothing.
    """
    view = (ctx.get("narrator_data") or {}).get("place_view") or {}
    descriptions = vctx.seed_place_descriptions(ctx["seed_text"])
    call = view.get("call")
    here = {resident: place for resident, place in (view.get("here") or {}).items() if place in descriptions}
    toward = {resident: place for resident, place in (view.get("toward") or {}).items() if place in descriptions}
    details = load(ctx["story_dir"])
    names = {resident: entry["name"] for resident, entry in ctx["cast"].items()}
    meta = {"places": list(dict.fromkeys([*here.values(), *toward.values()]))}

    def layout(place: str) -> list[str]:
        additions = additions_at(details, place)
        gathered = addition_lines(ctx, additions, names)
        if call == "judge":
            return ["", f"{place}:", *gathered] if gathered else []
        if gathered:
            gathered.insert(0, _n(ctx, "place_gathered_label"))
        changed = [vctx.display_name(names[r]) for r in dict.fromkeys([*here, *toward]) if place in (here.get(r), toward.get(r))
                   and ctx.get("perspective_mode") == "multinatural" and resident_map.version_at(ctx["characters"][r], place)]
        told = [_n(ctx, "place_changed_for", place=place, names=" and ".join(changed))] if changed else []
        return ["", *told, *seed_lines(place, descriptions[place]), *gathered]

    standing = list(dict.fromkeys(here.values()))
    lines = [line for place in standing for line in layout(place)]
    for place in dict.fromkeys(toward.values()):
        if place not in standing:
            lines += ["", _n(ctx, "resolve_destination_heading", place=place), "",
                      _n(ctx, "resolve_destination_intro", place=place), *layout(place)]
    if lines:
        # An exchange happens in one place, so its heading names it.
        named = {"place": standing[0]} if call == "exchange" else {}
        key = "exchange_place" if call == "exchange" else f"{call}_places"
        lines = [_n(ctx, f"{key}_heading", **named), "", _n(ctx, f"{key}_intro"), *lines]
    if call != "judge":
        own = []
        for resident in dict.fromkeys([*here, *toward]):
            words = {toward.get(resident): (view.get("toward_words") or {}).get(resident),
                     here.get(resident): (view.get("here_words") or {}).get(resident)}
            for place in dict.fromkeys(p for p in (here.get(resident), toward.get(resident)) if p):
                own += _resident_block(ctx, resident, place, call, words[place])
                if place == here.get(resident) and ctx.get("perspective_mode") == "multinatural":
                    import venus_meeting
                    own += venus_meeting.narrator_lines(call, ctx["characters"][resident], vctx.display_name(names[resident]), place,
                                                        ctx["places_toml"], ctx["block_text"])
                    own += venus_meeting.found_narrator_lines((view.get("found") or {}).get(resident) or [],
                                                                  vctx.display_name(names[resident]), ctx["block_text"])
                if ctx.get("perspective_mode") == "multinatural" and resident_map.version_at(ctx["characters"][resident], place):
                    import venus_meeting
                    label, before = resident_map.label_for(ctx["characters"][resident], place), venus_meeting.remembered(resident_map.entry_at(ctx["characters"][resident], place))[1]
                    if before:
                        own += ["", _n(ctx, "resident_map_before", name=vctx.display_name(names[resident]), place=label), "", *(f"- {line}" for line in before)]
        if own:
            lines += ["", _n(ctx, "resident_maps_heading"), *own]
    return "\n".join(lines), f"seed.md places + story/{STATE_PATH} + residents' own maps", meta


def _n(ctx: dict, key: str, **values: Any) -> str:
    return vctx._t(ctx, f"narrator_places.{key}", **values)


# ---- Into each resident's own map ----

def copy_to_maps(characters: dict[str, dict], details: dict, written: list[dict], *, residents: list[str],
                 for_resident: Callable[[str, str], str]) -> dict[str, dict]:
    """Copy each resident's new lines into their own map, linked to the addition. A later change to a line never
    overwrites the map: it is only shown to their Chronicler.

    A line waits (`held_back` in the state) while their map does not hold the place under its real name: a place
    found by wandering goes by their own words, and the line comes from a call that knows the real name. It is
    copied on the first night their map has that name. Returns, by resident: `items` (new map item ids), `tonight`
    (those from tonight's lines), `updated` (lines to show), `history` (map-history rows), `not_copied` (why).
    """
    tonight = {(line["id"], line["resident"]): line for line in written}
    out: dict[str, dict] = {}
    for place, held in details["places"].items():
        for number, addition in enumerate(held["additions"], 1):
            for line in addition["lines"]:
                resident = line["resident"]
                now = tonight.get((addition["id"], resident))
                if resident not in residents or not (now or line.get("held_back")):
                    continue
                gained = out.setdefault(resident, {"items": [], "tonight": [], "updated": [], "history": [], "not_copied": []})
                entry = resident_map.entry_named(characters[resident], place)
                if entry is None:
                    if now:
                        line["held_back"] = True
                        gained["not_copied"].append(f"{place}, line {number}: waits until their map holds the place by name")
                    continue
                text = for_resident(resident, line["as_met"])
                if line.pop("held_back", False) or now["new"]:
                    ident = resident_map.add_place_detail(
                        entry, resident, episode_id=line["nights"][-1]["episode_id"], detail_id=addition["id"],
                        description=text, history=gained["history"])
                    gained["items"].append(ident)
                    if now:
                        gained["tonight"].append(ident)
                else:
                    gained["updated"].append({"place": entry["place"], "as_met": text})
    return out


def updated_lines_text(ctx: dict, updated: list[dict], name: str) -> str:
    """For a resident's own Chronicler: their lines that changed outwardly tonight, which their map did not take."""
    if not updated:
        return ""
    def line(key: str, **values: Any) -> str:
        return vctx._t(ctx, f"chronicler_resident_places.{key}", **values)
    return "\n".join([line("updated_line_heading"), "", line("updated_line_intro", name=name), "",
                      *(line("updated_line_item", **item) for item in updated)])


# ---- The call ----

def reply_schema(visited: dict[str, list[str]], details: dict, names: dict[str, str], link_choices: list[dict] = ()) -> dict:
    """Flat lists. Places are those visited, residents those who were at any of them (`check_reply` pairs them).
    With `link_choices` (multinatural mode), each line also picks what it is joined to (venus_links)."""
    text = {"type": "string"}
    place = {"type": "string", "enum": list(visited)}
    resident = {"type": "string", "enum": list(dict.fromkeys(names[r] for there in visited.values() for r in there))}
    most = max(len(additions_at(details, p)) for p in visited)

    def items(**props: dict) -> dict:
        return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}

    revise = ({"type": "array", "items": items(place=place, number={"type": "integer", "enum": list(range(1, most + 1))},
                                               resident=resident, as_met=text)}
              if most else {"type": "array", "maxItems": 0})
    schema = items(append={"type": "array", "items": items(place=place, resident=resident, as_met=text)}, revise=revise)
    if link_choices:
        import venus_links
        for op in schema["properties"].values():
            if "items" in op:
                venus_links.add_field(op["items"], link_choices)
    return schema


def check_reply(reply: dict, visited: dict[str, list[str]], details: dict, names: dict[str, str], ctx: dict,
                check_story_dates: Callable[[str, list[str], list[str]], None], link_choices: list[dict] = ()) -> list[str]:
    errors: list[str] = []
    for op in ("append", "revise"):
        for item in reply[op]:
            place, resident, as_met = item["place"], item["resident"], item["as_met"]
            if not isinstance(as_met, str) or not as_met.strip():
                errors.append(f"{op}: `as_met` must be a line of text")
            elif place not in visited:
                errors.append(_t(ctx, "retry_unknown_place", as_met=as_met, place=place, valid_places=", ".join(visited)))
            elif resident not in (there := [names[r] for r in visited[place]]):
                errors.append(_t(ctx, "retry_unknown_resident", place=place, as_met=as_met, resident=resident,
                                 valid_residents=", ".join(there)))
            elif op == "revise":
                count = len(additions_at(details, place))
                if not count:
                    errors.append(_t(ctx, "retry_no_additions_to_revise", place=place, as_met=as_met))
                elif item["number"] not in range(1, count + 1):
                    errors.append(_t(ctx, "retry_invalid_number", place=place, as_met=as_met, number=item["number"], count=count))
    check_story_dates(LABEL, [item["as_met"] for op in ("append", "revise") for item in reply[op]], errors)
    return errors or vgrowth.validate_schema(reply, reply_schema(visited, details, names, link_choices))


class NearDuplicateLines:
    """Optional (`[place_details] near_duplicate_check`): asks once about a resident's new line that sits close in
    meaning to one of their own lines in that place or to a seed bullet. Never compared with another resident's
    lines. It asks only about a first reply, and that reply is kept (`asked_about`) in case the next one is
    unusable, so this check cannot cost the call its changes."""

    def __init__(self, details: dict, descriptions: dict[str, str], slugs: dict[str, str], ctx: dict, embedder: Any) -> None:
        self.details, self.descriptions, self.slugs, self.ctx, self.embedder = details, descriptions, slugs, ctx, embedder
        self.report: list[dict] = []
        self.asked_about: dict | None = None

    def check(self, reply: dict, *, first: bool) -> list[str]:
        from venus_world_entries import NearDuplicateEntries
        settings = config.world_entries_settings()
        errors = []
        for op, item in [(op, item) for op in ("append", "revise") for item in reply[op]]:
            place, slug = item["place"], self.slugs[item["resident"]]
            own = [line["as_met"] for addition in additions_at(self.details, place) for line in addition["lines"]
                   if line["resident"] == slug]
            if "number" in item and any(line["resident"] == slug for line in
                                        additions_at(self.details, place)[item["number"] - 1]["lines"]):
                continue  # their own line, updated: not a new one
            where = [{"type": "place", "id": place}]
            entries = NearDuplicateEntries(
                [{"text": text, "where": where} for text in place_layout(self.descriptions[place])[1] + own], self.embedder,
                same_place_threshold=settings["near_duplicate_same_place_threshold"],
                different_place_threshold=settings["near_duplicate_different_place_threshold"],
                note_threshold=settings["near_duplicate_note_threshold"], retry_text="", faded_retry_text="")
            entries.check([{"text": item["as_met"], "where": where}])
            close = entries.report["retries"][0] if entries.report["retries"] else None
            self.report.append({"place": place, "resident": slug, "new": item["as_met"], "status": entries.report["status"],
                                **({"reason": entries.report["reason"]} if "reason" in entries.report else {}),
                                **({"close": close["close"], "cosine": close["cosine"],
                                    "outcome": "asked" if first else "kept"} if close else {})})
            if close and first:
                errors.append(PartError(_t(self.ctx, "retry_near_duplicate", resident=item["resident"], place=place,
                                           new=item["as_met"], close=close["close"]), part=(op,), piece=(op, item)))
        if errors:
            self.asked_about = copy.deepcopy(reply)
        return errors
