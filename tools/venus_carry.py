"""Prepare the Diviner's night and keep happenings live across applied episodes."""
from __future__ import annotations

import re
from copy import deepcopy
from dataclasses import dataclass
from random import Random

import config
import venus_dice as vdice
import venus_reach as vreach
from venus_memory import cosine_similarity
from venus_world_entries import active_world_entries, entry_age_nights


def world_episodes(ledger: dict) -> list[dict]:
    return ((ledger.get("continuity") or {}).get("world") or {}).get("episodes") or []


def recent_starting_places(episodes: list[dict], window: int) -> list[str]:
    recent = episodes[-window:] if window > 0 else []
    centers = {}
    for record in recent:
        happenings = ((record.get("details") or {}).get("divination") or {}).get("happenings") or []
        for happening in happenings:
            if not isinstance(happening, dict) or happening.get("carried_from"):
                continue
            where = happening.get("where")
            if isinstance(where, str) and where.strip():
                centers[where.strip()] = None
    return list(centers)


def weather_memory_nights() -> int:
    try:
        return int(vdice.rule(vdice.load_rules(), "sky_weather_memory.nights"))
    except vdice.DiceRuleMissing:
        return 2


def roll_sky(episodes: list[dict], *, seed=None, late_night=False, previous_sky=None):
    """Roll tonight's sky, skipping last night's weather and, when the history is read here,
    the weathers of the last few nights too (rules/dice.toml [sky_weather_memory])."""
    recent = []
    if previous_sky is None:
        previous_sky = ((episodes[-1].get("details") or {}).get("divination") or {}) if episodes else {}
        nights = weather_memory_nights()
        for record in (episodes[-nights:] if nights > 0 else []):
            weather = ((record.get("details") or {}).get("divination") or {}).get("sky_weather")
            if weather:
                recent.append(weather)
    dice = vdice.Dice(seed=seed)
    return dice, dice.roll_episode_sky(late_night=late_night, previous_weather=previous_sky.get("sky_weather"),
                                       recent_weathers=recent)


@dataclass
class NightSetup:
    """Code-rolled context and reply constraints for one Diviner call."""

    sky: dict
    dice: vdice.Dice
    carried: list[dict]
    live_places: list[str]
    rolled_places: list[str]
    returning_thread: dict | None
    deep_signal: str | None
    allowed_places: list[str]
    cues: dict | None = None  # temper, motion and theme per happening (venus_diviner.roll_cues)

    @property
    def expected_count(self) -> int:
        return 3 if self.returning_thread else 2

    def audit(self) -> dict:
        return {**self.sky, "dice_seed": self.dice.seed, "carried": self.carried,
                "live_places": self.live_places, "rolled_places": self.rolled_places,
                "returning_thread": self.returning_thread, "deep_signal": self.deep_signal,
                "allowed_places": self.allowed_places, "expected_count": self.expected_count,
                **({"cues": self.cues} if self.cues is not None else {})}


def _entry_places(entry: dict, places: dict) -> list[str]:
    anchors = entry.get("where") or []
    direct = [a["id"] for a in anchors if a.get("type") == "place" and a.get("id") in places]
    if direct:
        return list(dict.fromkeys(direct))
    reaches = {a.get("id") for a in anchors if a.get("type") == "reach"}
    return [place for place, info in places.items()
            if not place.startswith("_") and any(r["id"] in reaches for r in info.get("reaches", []))]


def _named_places(text: str, places: list[str]) -> list[str]:
    # Match whole place names, with or without "The". Consume longer matches first.
    names = {place: re.sub(r"^the\s+", "", place, flags=re.IGNORECASE) for place in places}
    remaining = text
    found = []
    for place, name in sorted(names.items(), key=lambda item: -len(item[1])):
        remaining, count = re.subn(rf"(?<!\w)(?:the\s+)?{re.escape(name)}(?!\w)", " ",
                                   remaining, flags=re.IGNORECASE)
        if count:
            found.append(place)
    return found


def _mystery_place(question: str, experience: str, places: list[str]) -> tuple[str | None, bool]:
    named = _named_places(question, places) or _named_places(experience, places)
    return (named[0] if len(named) == 1 else None), len(named) > 1


def _match_entries(questions: dict[str, str], entries: list[dict], embedder) -> dict[str, str]:
    if embedder is None or not entries or not questions:
        return {}
    try:
        vectors = embedder.embed([*(entry["text"] for entry in entries), *questions.values()], use_cache=False)
    except (RuntimeError, OSError, ValueError):
        return {}
    entry_vectors = list(zip(entries, vectors[:len(entries)]))
    threshold = config.world_entries_settings()["returning_thread_match_threshold"]
    matches = {}
    for key, query in zip(questions, vectors[len(entries):]):
        scores = sorted(((cosine_similarity(query, vector), entry["id"])
                         for entry, vector in entry_vectors), reverse=True)
        if scores[0][0] >= threshold and (len(scores) == 1 or scores[0][0] - scores[1][0] >= 0.03):
            matches[key] = scores[0][1]
    return matches


def _thread_candidates(ledger: dict, episodes: list[dict], places: dict, embedder) -> dict:
    state = ledger.get("world_state") or {}
    entries = [entry for entry in active_world_entries(state.get("world_entries") or [])
               if entry.get("id") and entry.get("text")]
    threads = {}
    for entry in entries:
        entry_id = entry["id"]
        threads[entry_id] = {"kind": "world_entry", "id": entry_id, "text": entry["text"],
                             "entry_id": entry_id, "places": _entry_places(entry, places),
                             "aliases": [entry_id], "weight": entry_age_nights(entry, episodes)}
    map_names = [place for place in places if not place.startswith("_")]
    mysteries, questions = {}, {}
    for item in state.get("open_mysteries") or []:
        mystery = item if isinstance(item, dict) else {"text": item}
        question = mystery.get("question") or mystery.get("text")
        if not question or mystery.get("active") is False:
            continue
        history = [old["text"] for old in mystery.get("history") or [] if old.get("text")]
        key = mystery.get("id") or "mystery:" + " ".join((history[0] if history else question).casefold().split())
        experience = "\n".join(e.get("experience") or "" for e in mystery.get("experiences") or [])
        place, ambiguous = _mystery_place(question, experience, map_names)
        if ambiguous:
            continue
        linked = mystery.get("world_entry_id")
        mysteries[key] = (question, place, entry_age_nights(mystery, episodes), linked)
        if linked not in threads:
            questions[key] = "\n".join(filter(None, (question, experience)))
    matched = _match_entries(questions, entries, embedder)
    for key, (question, place, weight, linked) in mysteries.items():
        entry_id = linked if linked in threads else matched.get(key)
        if entry_id:
            thread = threads[entry_id]
            thread["aliases"].append(key)
            if weight is not None:
                thread["weight"] = min(thread["weight"] or weight, weight)
            if not thread["places"] and place:
                thread["places"] = [place]
        elif place:
            threads[key] = {"kind": "open_mystery", "id": key, "text": question,
                            "entry_id": None, "places": [place], "aliases": [key], "weight": weight}
    return threads


def _returning_thread(dice: vdice.Dice, ledger: dict, places: dict, carried: list[dict],
                      blocked_places: set[str], episode: int, embedder) -> dict | None:
    last = ledger.get("last_returning_thread") or {}
    excluded = {last.get("id"), last.get("entry_id"), *(last.get("aliases") or []),
                *(item.get("world_entry_id") for item in carried)}
    inputs = {"episode": episode, "carried_count": len(carried)}
    if episode < 2 or len(carried) + 3 > vdice.MAX_HAPPENINGS:
        return None
    chance = vdice.rule(dice.rules, "returning_threads.chance")
    if dice._pick("returning_thread", "episode", {"stirs": chance, "quiet": 1 - chance}, inputs=inputs) == "quiet":
        return None
    threads = _thread_candidates(ledger, world_episodes(ledger), places, embedder)
    options = {key: [p for p in thread["places"] if p not in blocked_places]
               for key, thread in threads.items() if excluded.isdisjoint(thread["aliases"])}
    options = {key: centers for key, centers in options.items() if centers}
    inputs = {"blocked_places": sorted(blocked_places), "excluded_ids": sorted(excluded - {None}),
              "candidate_places": options, "thread_places": {key: thread["places"] for key, thread in threads.items()}}
    if not options:
        dice._record(vdice.Roll("returning_thread_pick", "episode", None, None, outcome="none",
                               inputs={**inputs, "reason": "no_eligible_thread"}))
        return None
    key = dice._pick("returning_thread_pick", "episode", {key: threads[key]["weight"] or 1 for key in options}, inputs=inputs)
    centers = options[key]
    place = centers[0] if len(centers) == 1 else dice._pick(
        "returning_thread_place", key, dict.fromkeys(centers, 1))
    return {k: v for k, v in threads[key].items() if k not in ("places", "weight")} | {"place": place}


def prepare_night(ledger: dict, places: dict, *, seed=None, late_night=False, previous_sky=None,
                  rolled_place_count=None, episode=None, embedder=None) -> NightSetup:
    episodes = world_episodes(ledger)
    dice, sky = roll_sky(episodes, seed=seed, late_night=late_night, previous_sky=previous_sky)
    carried = deepcopy(ledger.get("live_happenings") or [])
    live_places = list(dict.fromkeys(item["resumed"]["where"] for item in carried))
    allowed = [place for place in places if not place.startswith("_") and place not in live_places]
    window = vdice.rule(dice.rules, "starting_places.cooldown_episodes")
    rolled = dice.starting_places(allowed, recent_places=recent_starting_places(episodes, window),
                                  count=rolled_place_count)
    episode = episode if episode is not None else int(ledger.get("last_episode", 0)) + 1
    thread = _returning_thread(dice, ledger, places, carried, set(live_places + rolled), episode, embedder)
    signal = (ledger.get("active_deep_signal") or "").strip() if sky["venus_visible"] else ""
    return NightSetup(sky, dice, carried, live_places, rolled, thread, signal or None, allowed)


def returning_indices(happenings: list[dict], returning_thread: dict | None) -> list[int]:
    if not returning_thread:
        return []
    return [i for i, item in enumerate(happenings) if item.get("where") == returning_thread["place"]]


def tonights_happenings(divination: dict, carried: list[dict], *, returning_thread=None,
                        diagnostics: list[dict] | None = None) -> list[dict]:
    """Combine for play, leaving the saved Diviner reply untouched."""
    diagnostics = diagnostics if diagnostics is not None else []
    returning_thread = returning_thread or divination.get("returning_thread")
    happenings = deepcopy(divination.get("happenings") or [])
    matches = returning_indices(happenings, returning_thread)
    if matches:
        happenings[matches[0]]["returning_thread"] = deepcopy(returning_thread)
    if returning_thread and len(matches) != 1:
        diagnostics.append({"issue": "returning_thread_multiple" if matches else "returning_thread_missing",
                            "place": returning_thread["place"], "indices": matches})

    carried_names = {item["name"].casefold() for item in carried}
    names = carried_names | {str(h.get("name") or "").casefold() for h in happenings}
    for h in happenings:
        old = h.get("name")
        if not isinstance(old, str) or old.casefold() not in carried_names:
            continue
        base = f'{old} ({h["where"]})'
        name, suffix = base, 2
        while name.casefold() in names:
            name = f"{base} {suffix}"
            suffix += 1
        names.add(name.casefold())
        h["name"] = name
        diagnostics.append({"issue": "carried_name_clash", "name": old, "renamed_to": name})
    return happenings + [
        {**deepcopy(item["happening"]), **deepcopy(item["resumed"]), "id": item["happening_id"],
         "name": item["name"], "carried_from": item["from_episode"],
         "extra_night": item["extra_nights"] + 1, "world_entry_id": item.get("world_entry_id")}
        for item in carried
    ]


def play_happenings(divination: dict, carried: list[dict], episode: int, *, diagnostics=None) -> list[dict]:
    happenings = tonights_happenings(divination, carried, diagnostics=diagnostics)
    names, ids = set(), set()
    for index, happening in enumerate(happenings, 1):
        name = happening.get("name")
        if not isinstance(name, str) or not name.strip() or name.casefold() in names:
            raise ValueError(f"Happening names must be nonempty and unique: {name!r}")
        if not happening.get("carried_from"):
            happening["id"] = f"episode-{episode:03d}/happening-{index}"
        if happening["id"] in ids:
            raise ValueError(f"Happening IDs must be unique: {happening['id']!r}")
        names.add(name.casefold())
        ids.add(happening["id"])
    return happenings


def sensed_text(happening: dict) -> str:
    """What it is like where it sits; every cue only when none belongs to that place."""
    key = "edge" if happening.get("edge_only") else "what"
    senses = happening.get("how_it_can_be_sensed") or []
    here = [cue for cue in senses if cue.get("from") == happening.get("where") and (cue.get(key) or "").strip()]
    cues = (cue.get(key) for cue in here or senses)
    return " ".join(dict.fromkeys(text.strip() for text in cues if text and text.strip())) or (
        happening.get("what_begins") or "").strip()


def active_entry_link(entry_id, entries: dict) -> tuple[str | None, str]:
    seen = set()
    while entry_id and entry_id not in seen and (entry := entries.get(entry_id)):
        if entry.get("active", True):
            return entry_id, "followed_merge" if seen else "kept"
        seen.add(entry_id)
        entry_id = entry.get("merged_into")
    return None, "entry_ended"


def _created_this_episode(entry: dict, episode_id: str) -> bool:
    """Whether every experience the entry has carried, including revised-away ones, is from this episode."""
    experiences = [*(entry.get("experiences") or []),
                   *(exp for old in entry.get("history") or [] for exp in (old.get("experiences") or old.get("fade") or []))]
    cited = {exp.get("episode_id") for exp in experiences if isinstance(exp, dict) and exp.get("episode_id")}
    return cited == {episode_id}


def _embedding_text(happening: dict) -> str:
    """The happening's opening line and how it is sensed, for an embedding tie-break."""
    parts = [(happening.get("what_begins") or "").strip(), sensed_text(happening)]
    return " ".join(dict.fromkeys(part for part in parts if part))


def link_entries(happenings: list[dict], endings: dict, entries: list[dict], places: dict,
                 resident_places: dict, episode_id: str, embedder=None) -> tuple[list[dict], list[dict]]:
    """Link played happenings against the final, applied-world entries.

    Happenings that continue an entry (carried or returning, through ``previous``) are
    resolved first, and the entries they keep are no candidate for any other happening.
    Among a new happening's candidates, entries created this episode come before older
    ones. The output keeps the input order.
    """
    entries_by_id = {entry["id"]: entry for entry in entries}
    anchors = {}
    for entry in active_world_entries(entries):
        if any(exp.get("episode_id") == episode_id for exp in entry.get("experiences") or []):
            matches, _ = vreach.expand_anchors(entry.get("where") or [], places, resident_places)
            anchors[entry["id"]] = {match["place"] for match in matches}
    threshold = config.world_entries_settings()["returning_thread_match_threshold"]

    def previous_of(happening: dict):
        thread = happening.get("returning_thread") or {}
        return happening.get("world_entry_id") or thread.get("entry_id")

    results: dict[int, tuple[dict, dict]] = {}
    claimed: set[str] = set()
    for index, happening in enumerate(happenings):
        previous = previous_of(happening)
        if not previous:
            continue
        entry_id, reason = active_entry_link(previous, entries_by_id)
        if entry_id:
            claimed.add(entry_id)
        results[index] = ({**happening, "world_entry_id": entry_id},
                          {"happening_id": happening.get("id"), "name": happening["name"], "previous": previous,
                           "world_entry_id": entry_id, "reason": reason, "candidates": [], "scores": {}})
    open_anchors = {key: reached for key, reached in anchors.items() if key not in claimed}
    for index, happening in enumerate(happenings):
        if index in results:
            continue
        scores = {}
        ending = endings.get(happening["name"], {})
        resumed = _resumed(happening, ending, places)
        cues = [*(happening.get("how_it_can_be_sensed") or []), *resumed["how_it_can_be_sensed"]]
        footprint = {happening["where"], resumed["where"], *(
            cue["from"] for cue in vreach.expand_sensing(cues, places))}
        # An entry at the happening's own place outranks one its wider reach merely touches.
        centers = {happening["where"], resumed["where"]}
        candidates = ([key for key, reached in open_anchors.items() if reached & centers]
                      or [key for key, reached in open_anchors.items() if reached & footprint])
        # An entry written this episode outranks an older one the episode only touched.
        fresh = [key for key in candidates if _created_this_episode(entries_by_id[key], episode_id)]
        contenders = fresh or candidates
        entry_id, reason = None, "no_candidate"
        if len(candidates) == 1:
            entry_id, reason = candidates[0], "only_candidate"
        elif len(fresh) == 1:
            entry_id, reason = fresh[0], "only_new_candidate"
        elif contenders:
            reason = "ambiguous_without_embeddings"
            if embedder is not None:
                reason = "embedding_unavailable"
                try:
                    vectors = embedder.embed([_embedding_text(happening),
                                              *(entries_by_id[key]["text"] for key in contenders)],
                                             use_cache=False)
                    if len(vectors) == len(contenders) + 1:
                        scores = {key: cosine_similarity(vectors[0], vector)
                                  for key, vector in zip(contenders, vectors[1:])}
                        best, runner_up, *_ = sorted(scores, key=scores.get, reverse=True)
                        reason = "embedding_match_uncertain"
                        if scores[best] >= threshold and scores[best] - scores[runner_up] >= 0.03:
                            entry_id, reason = best, "embedding_match"
                except (RuntimeError, OSError, ValueError):
                    pass
        results[index] = ({**happening, "world_entry_id": entry_id},
                          {"happening_id": happening.get("id"), "name": happening["name"], "previous": None,
                           "world_entry_id": entry_id, "reason": reason, "candidates": candidates, "scores": scores})
    ordered = [results[index] for index in range(len(happenings))]
    return [item for item, _ in ordered], [decision for _, decision in ordered]


def happening_endings(episode: dict) -> dict:
    """Read accepted sensing changes and turn footprints, including legacy closing turns."""
    endings = {}
    for part in [*(episode.get("rounds") or []), {
        "happening_turns": episode.get("unengaged_closing_turns"),
        "happening_turn_effects": episode.get("closing_turn_effects"),
    }]:
        for update in (part.get("resolved") or {}).get("happening_updates") or []:
            name = update.get("name")
            if not name:
                continue
            ending = endings.setdefault(name, {"lingered": False, "targets": []})
            if "sensed_by_place" in update:
                ending["sensing"] = update["sensed_by_place"]
                if ending["sensing"]:
                    ending["places"] = [cue["from"] for cue in ending["sensing"]]
            if "edge_only" in update:
                ending["edge_only"] = update["edge_only"]
        turns = part.get("happening_turns") or {}
        effects = part.get("happening_turn_effects") or {}
        for name in turns.keys() | effects.keys():
            ending = endings.setdefault(name, {"lingered": False, "targets": []})
            effect = effects.get(name) or {}
            turn = vdice.canonical_turn(turns.get(name) or effect.get("turn"))
            if turn:
                ending["turn"] = turn
                ending["lingered"] |= turn == vdice.LINGER_TURN
            if "places" in effect:
                ending["places"] = effect["places"]
            if "edge_only" in effect:
                ending["edge_only"] = effect["edge_only"]
            ending["targets"].extend(effect.get("target_places") or [])
    return endings


def _resumed(happening: dict, ending: dict, places: dict, *, original_where=None) -> dict:
    from venus_night import _normalize_place

    valid = {place for place in places if not place.startswith("_")}
    current = _normalize_place(happening.get("where"), valid)
    original = _normalize_place(original_where, valid) if original_where else current
    sensing = ending.get("sensing", happening.get("how_it_can_be_sensed") or [])
    if "sensing" not in ending:
        # An unattended turn has no narrated sensing to move to its proposed destination.
        where = current
    else:
        keys = ending.get("places", [cue["from"] for cue in sensing])
        final = [cue["from"] for cue in vreach.expand_sensing(
            [{"from": _normalize_place(key, valid)} for key in keys], places)]
        targets = [_normalize_place(place, valid) for place in reversed(ending["targets"])]
        where = original if original in final else next(
            (place for place in targets if place in final), final[0] if final else current)
    return {"where": where, "how_it_can_be_sensed": deepcopy(sensing),
            "edge_only": ending.get("turn") == "fades" or bool(ending.get("edge_only", happening.get("edge_only")))}


def next_live_happenings(episode: dict, divination: dict, carried: list[dict], places: dict, *,
                         rules: dict, returning_thread=None) -> tuple[list[dict], list[dict]]:
    """Return the next ledger's live items and independent carry rolls without mutating inputs."""
    episode_num = int(episode["episode"])
    seed = episode.get("dice_seed", divination.get("dice_seed", episode_num))
    endings = happening_endings(episode)
    playing = episode.get("happenings")
    if playing is None:
        playing = tonights_happenings(divination, [], returning_thread=returning_thread)
    played = {h["id"]: h for h in playing if h.get("carried_from")}
    live, rolls = [], []
    for index, happening in enumerate(playing, 1):
        if happening.get("carried_from") or happening.get("returning_thread"):
            continue
        name = happening["name"]
        ident = happening.get("id") or f"episode-{episode_num:03d}/happening-{index}"
        ending = endings.get(name, {})
        due = bool(ending.get("lingered"))
        reason = "lingered" if due else "rolled"
        if not due:
            chance = vdice.rule(rules, "carry_over.second_night_chance")
            carry_seed = f"{seed}/{ident}"
            roll = Random(carry_seed).random()
            due = roll < chance
            rolls.append(vdice.Roll("carry_second_night", ident, None, None, outcome="due" if due else "one_night",
                                   inputs={"episode_seed": seed, "carry_seed": carry_seed, "chance": chance,
                                           "roll": roll, "happening_id": ident}).as_dict() | {"seq": len(rolls) + 1})
        live.append({"happening_id": ident, "name": name, "from_episode": episode_num,
                     "happening": deepcopy(happening), "resumed": _resumed(happening, ending, places),
                     "extra_nights": 0, "second_night_due": due, "second_night_reason": reason,
                     "world_entry_id": happening.get("world_entry_id")})

    for item in carried:
        if item["extra_nights"] >= 1:
            continue
        name = item["name"]
        played_happening = played.get(item["happening_id"], {})
        if "happenings" in episode and not played_happening:
            continue
        ending = endings.get(name, {})
        if ending.get("turn") in ("fades", "becomes ordinary"):
            continue
        if not (item["second_night_due"] or ending.get("lingered")):
            continue
        continued = deepcopy(item)
        continued.update(extra_nights=1, second_night_due=True, resumed=_resumed(
            item["resumed"], ending, places, original_where=item["happening"].get("where")))
        if ending.get("lingered"):
            continued["second_night_reason"] = "lingered"
        if "world_entry_id" in played_happening:
            continued["world_entry_id"] = played_happening["world_entry_id"]
        live.append(continued)
    return live, rolls
