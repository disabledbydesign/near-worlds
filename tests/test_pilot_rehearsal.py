"""Three real pilot nights with synthetic activity and offline model replies."""

import importlib.util
import json
import re
import shutil
import warnings
import sys
from collections import defaultdict
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from zlib import crc32


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import venus_measures as measures
import venus_memory as memory
import venus_pilot as pilot
import venus_replay as replay
from venus_growth_contract import validate_schema
from test_growth_integration import empty_reply
from test_venus_narrator import first_contact_stub
from test_venus_chronicler import fill_links
from test_world_passes import empty_growth, empty_record, source


# First night: full cast and the signal. Second: a visible answer, an old thread,
# and a witnessed departure. Third: an ordinary expiry, an early fade, and a vision of the night before.
SEEDS = (13, 27, 8)
# What these nights need the dice to say. Every other roll is left to the seeds, so a roll added to the engine
# later can't quietly turn them into different nights. Of two turns, the second is for the round after: none comes twice running.
NIGHTS = {
    1: {("whereabouts", "anglerfish"): "The Deep", ("whereabouts", "axolotl"): "The Dock", ("whereabouts", "jellyfish"): "The Deep",
        ("turn", "The warm sill"): ("warms", "fades"), ("turn", "The rattling spoon"): ("deepens", "warms"),
        ("second night", "happening-1"): True, ("second night", "happening-2"): True},
    2: {"evening order": ["cat", "octopus", "inkblob"],   # the Octopus goes once the Cat has chosen and before the Inkblob has
        ("whereabouts", "anglerfish"): "away", ("returning_thread", "episode"): "stirs",
        ("turn", "The rattling spoon"): ("deepens", "warms"), ("turn", "The warm sill"): ("deepens", "warms"),
        ("turn", "The hanging droplet"): ("deepens", "warms"), ("turn", "The curled leaf"): ("deepens", "warms"),
        ("second night", "happening-1"): True, ("second night", "happening-2"): False},
    3: {("whereabouts", "anglerfish"): "The Deep", ("returning_thread", "episode"): "quiet",
        ("turn", "The hanging droplet"): ("warms", "fades"), ("turn", "The curled leaf"): ("deepens", "warms"),
        # Only the Cat catches anything before Venus reaches the Anglerfish, so what it is shown is from the night before.
        ("catching", "octopus"): "nothing", ("catching", "inkblob"): "nothing",
        ("a vision from Venus", "anglerfish"): "reached"},
}
HOUSEMATES = {"cat", "octopus", "inkblob"}
SUPPORTING = {"anglerfish", "axolotl", "jellyfish"}
SIGNAL = "Three amber pulses rose through the cold water."
ANSWER = "Rose light bent into three small crescents."
MYSTERY = "Where did the loose thread go?"
BOND = "You and the Octopus left room for the quiet between taps."
RETURN_PLACE = "The Dock"
RETURN_ENTRY = "A copper pin sat under the rail."
RETURN_REVISED = "A copper pin sat upright under the rail."
RETURN_NAME = "The copper pin stood up"
SILL_AT_DAWN = "The cedar let go of its last breath of warmth."
CAT_SENSATION = "Warm cedar curled into my whiskers."
SCENES = ("A cold spoon rattled in the dusk.", "A droplet hung from a twig.", "The sill cooled under a paw.")
FRESH = (
    (("The rattling spoon", "A spoon shook against a stone."),
     ("The warm sill", "Warm cedar breathed over the sill.")),
    (("The hanging droplet", "A heavy droplet clung to a twig."),
     ("The curled leaf", "A curled leaf rocked against the dirt.")),
    (("The bent grass", "A grass blade bent under a seed."),
     ("The wet pebble", "A wet pebble spun in its little hollow.")),
)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def resident_from(system):
    if found := re.search(r"^## Who you are\n\n\* \*\*The (\w+)\*\*", system, re.M):
        return found[1].lower()
    # A creature that gathers is spoken of, never to, and has no "Who you are".
    return min((system.index(f"The {who.capitalize()}"), who) for who in HOUSEMATES | SUPPORTING if f"The {who.capitalize()}" in system)[1]


def collect_day(day, out, strict):
    start, _ = pilot.currents.day_window(day)
    record = {"status": "complete", "window": {"basis": "pilot day"}, "items": [
        {"time": start.isoformat(), "source": "git", "kind": "commit", "thread": "rehearsal",
         "text": SCENES[day.day - 1], "ref": f"day-{day.day}"},
    ]}
    pilot._write(out / "record.json", record)
    (out / "report.md").write_text(SCENES[day.day - 1], encoding="utf-8")
    return record


def embed(self, texts):
    """Stable word vectors leave cache, hybrid recall and entry matching in play."""
    assert self.num_gpu == 0
    vectors = []
    for text in texts:
        vector = [0] * 128
        for word in re.findall(r"\w+", text.lower()):
            vector[crc32(word.encode()) % len(vector)] += 1
        vectors.append(vector)
    return vectors


def happening(name, cue, place):
    return {"name": name, "kind": name.removeprefix("The "), "where": place, "how_it_moves": "drifting slowly", "carries": [],
            "what_begins": cue, "how_it_can_be_sensed": [{"from": place, "what": cue, "edge": cue}],
            "what_it_leaves_open": "Something small has shifted.",
            **dict.fromkeys(pilot.diviner.WOVEN, "Dusk gathered on the wet ground.")}


def sensing_updates(user, updates_schema):
    fields = updates_schema["items"]["properties"]
    places = fields["sensed_by_place"]["items"]["properties"]["from"]["enum"]
    turns = user.split("### Rolled happening turns\n", 1)[1].split("\n## ", 1)[0]
    updates = []
    for name, turn, effect in re.findall(r"^- \*\*(.+?)\*\* rolled `([^`]+)`[^\n]*? — (.+)$", turns, re.M):
        cue = next((cue for pair in FRESH for title, cue in pair if title == name), RETURN_REVISED)
        if name == FRESH[0][1][0] and turn == "fades":
            cue = SILL_AT_DAWN
        updates.append({"name": name, "still_active": turn != "fades", "sensed_by_place": [
            {"from": place, "what": cue, "edge": cue} for place in places if place in effect]})
    assert {item["name"] for item in updates} == set(fields["name"].get("enum", []))
    return updates


MET = "A loose nail head catches the pads of a paw."


def settle_the_dice(monkeypatch, model):
    """Has the dice say what NIGHTS asks for. The roll is still made and logged, so nothing after it moves."""
    pick, catch, order, reaches, rng = replay.vdice.Dice._pick, replay.vdice.Dice.catch, replay.vdice.Dice.evening_order, replay.vdice.Dice.venus_reaches, replay.carry.Random

    def settled_pick(self, kind, who, weights, note="", inputs=None):
        out = pick(self, kind, who, weights, note, inputs)
        said = "dusk" if kind == "time_of_day" else NIGHTS[model.night].get((kind, who))
        if said is None:
            return out
        said = next(x for x in ([said] if isinstance(said, str) else said) if weights.get(x))
        self.log[-1]["outcome"] = said
        return said

    def settled_catch(self, who, **about):
        out = catch(self, who, **about)
        if said := NIGHTS[model.night].get((out.kind, who)):
            out.outcome = self.log[-1]["outcome"] = said
        return out

    def settled_order(self, residents):
        out = NIGHTS[model.night].get("evening order") or order(self, residents)
        assert sorted(out) == sorted(residents)
        return list(out)

    def settled_reach(self, who, **about):
        out = reaches(self, who, **about)
        out.outcome = self.log[-1]["outcome"] = NIGHTS[model.night].get((out.kind, who), "not this time")
        return out

    def second_night(seed):
        said = NIGHTS[model.night].get(("second night", str(seed).rsplit("/", 1)[-1]))
        return rng(seed) if said is None else SimpleNamespace(random=lambda: 0.0 if said else 0.999)

    monkeypatch.setattr(replay.vdice.Dice, "_pick", settled_pick)
    monkeypatch.setattr(replay.vdice.Dice, "catch", settled_catch)
    monkeypatch.setattr(replay.vdice.Dice, "evening_order", settled_order)
    monkeypatch.setattr(replay.vdice.Dice, "venus_reaches", settled_reach)
    monkeypatch.setattr(replay.carry, "Random", second_night)


def newer(shape, key=""):
    """The plainest reply that fits a call's shape: nothing found, nothing changed, few words."""
    kind = shape.get("type")
    if isinstance(kind, list):
        if "null" in kind:
            return None
        kind = kind[0]
    if "enum" in shape:
        return None if None in shape["enum"] else shape["enum"][0]
    if kind == "object":
        return {k: newer(v, k) for k, v in (shape.get("properties") or {}).items()}
    if kind == "array":
        return [newer(shape["items"], key) for _ in range(shape.get("minItems", 0))]
    if kind in ("integer", "number"):
        return shape.get("minimum", 1)
    return False if kind == "boolean" else "A soft tap."


def completed(reply, shape):
    """A reply written for an earlier shape of the call, with the plainest answer in every box added since."""
    if isinstance(reply, dict) and shape.get("properties"):
        return {k: completed(reply[k], v) if k in reply else newer(v, k) for k, v in shape["properties"].items()} | {
            k: v for k, v in reply.items() if k not in shape["properties"]}
    if isinstance(reply, list) and shape.get("items"):
        return [completed(x, shape["items"]) for x in reply]
    return reply


class RehearsalModel:
    def __init__(self):
        self.calls = defaultdict(lambda: defaultdict(list))

    def start_night(self, number, run):
        self.night = number
        self.run = run
        self.positions = {}
        self.exchanged = False

    def call(self, model, messages, num_ctx, temperature, think, *, schema=None):
        assert model == "gemma4:26b" and num_ctx == pilot.NUM_CTX and not think
        label, reply = self.reply(messages, schema)
        reply = completed(reply, schema or {})
        fill_links(reply, schema)
        errors = validate_schema(reply, schema)
        assert not errors, (label, errors)
        size = pilot.diviner.prompt_size(messages)["prompt_tokens_approx"]
        self.calls[self.night][label].append((deepcopy(messages), deepcopy(schema), size))
        return {"message": {"content": json.dumps(reply)}, "done_reason": "stop", "prompt_eval_count": size}

    def reply(self, messages, schema):
        props = (schema or {}).get("properties", {})
        system, user = messages[0]["content"], messages[-1]["content"]
        n = self.night
        if "stretches" in props:  # step 2, the shape
            return "currents.shape", {"stretches": [
                {"item_ids": ["i01"], "movement_family": "handing_on_or_clearing",
                 "the_pattern": ["gather", "pass along", "settle"], "how_it_ended": "settled", "scale": "passing"}]}
        if "vehicles" in props:  # step 2, the vehicle
            places = json.loads(user.split("\n\n", 1)[1])[0]["places_the_dice_turned_up"]
            return "currents.vehicle", {"vehicles": [
                {"pattern": 1, "candidates": [{"place": p, "where_it_happens": "It happens here."} for p in places],
                 "chosen": places[0], "sensory_palette": ["damp boards", "a soft tap", "cool air"],
                 "beats": ["a tap", "a pause", "it settles"], "the_scene": SCENES[n - 1],
                 "leftover_trace": None if n == 1 else "damp air"}]}
        if "venus_currents" in props:  # step 2, the telling
            scene = json.loads(user.split("\n\n", 1)[1])[0]
            return "currents", {"venus_currents": [
                {"told_as": scene["chosen"], "name": "Quiet taps", "what_happens": SCENES[n - 1],
                 "small_details": ["a light touch", "it settled under the sill"],
                 "left_behind": None if n == 1 else "The air still felt damp."}]}
        if "episode_weave" in props:
            setup = read_json(self.run / "diviner/run.json")
            first = setup["rolled_places"][0]
            self.thread = setup["returning_thread"]
            available = props["happenings"]["items"]["properties"]["where"]["enum"]
            excluded = {first, RETURN_PLACE, (self.thread or {}).get("place")}
            second = next(place for place in available if place not in excluded)
            self.fresh = [happening(*spec, place) for spec, place in zip(FRESH[n - 1], (first, second))]
            if n == 1:
                assert second == "The Study"
            returned = [happening(RETURN_NAME, RETURN_REVISED, self.thread["place"])] if self.thread else []
            return "diviner", {"first_noticed": "Wet boards underfoot.", "episode_weave": SCENES[n - 1], "sky_and_weather": "Low clouds broke over the water.",
                               "venus_message": (ANSWER if n == 2 else "Pale light touched the boards.")
                               if props["venus_message"]["type"] == "string" else None,
                               "happenings": self.fresh + returned}
        if "candidates" in props:
            kind = "narrator" if "round" in props["candidates"]["items"]["properties"] else "diviner"
            return f"continuity.{kind}", {"candidates": []}
        if "where_i_go" in props:
            who = resident_from(system)
            place = "The Porch" if n == 2 and who == "octopus" else "The Study"
            intention = place if who in HOUSEMATES else "I settle close by."
            return f"opening.{who}", {"where_i_go": intention, "my_opening": "I listen to the damp boards.",
                                     "parting_gesture": None}
        if "would_be_recognised" in props:
            return "shows_through", {"what_happens": "The boards creak.", "would_be_recognised": False,
                                     "nearest_item": None, "what_shows": None}
        if "fitting_places" in props:
            data = json.loads(user.split("\n\n", 1)[1])
            who = data["resident"]
            listed = props["fitting_places"]["items"]["enum"]
            place = data["where_i_go"] if data["where_i_go"] in listed else data["current_place"]
            assert place in listed
            self.positions[who] = place
            return f"navigation.{who}", {"pull": "A quiet corner close by.", "on_the_lakeside": True, "left_behind": None, "fitting_places": [place],
                                         "reason": "Staying near."}
        if "translations" in props:
            parsed = first_contact_stub(messages)["parsed"]
            for row in parsed["translations"]:
                # A distinct earlier sensation lets the test identify the actual recalled text.
                if row["happening"] == FRESH[0][1][0] and row["resident"] == "cat":
                    row["text"] = CAT_SENSATION if n == 1 else "The sill breathed softly."
                else:
                    row["text"] = "A soft sound brushed past."
            return "narrator.first_contact", parsed
        if "what_venus_showed_me" in props:
            self.shown = (n, user)
        if "notices" in props:
            notices = [{"notice": i + 1, "how_i_read_it": f"It feels close to the {resident_from(system)}, on night {n}.", "why": "I heard it catch."}
                       for i in range(props["notices"].get("minItems", 0))]
            return f"round.{resident_from(system)}", {
                "notices": notices, "what_i_do": "I tap twice." if n == 1 else "I listen.",
                "move_to": None, "meanwhile": "I let my breath go.",
                **({"from_elsewhere": "It barely tugs at me.", "do_i_follow": "stay"} if "do_i_follow" in props else {})}
        if "action_judgments" in props:
            cast = props["action_judgments"]["items"]["properties"]["resident"]["enum"]
            exchanges = []
            if n == 1 and not self.exchanged:
                exchanges.append({"participants": ["cat", "octopus"], "place": "The Study",
                                  "focus": "two taps on the sill", "why": "They turned toward the sound together."})
                self.exchanged = True
            return "narrator.judge", {"action_judgments": [
                {"resident": who, "needs_roll": False, "stat": None, "difficulty": None, "applies": [],
                 "toward": None, "what": "Waiting quietly."} for who in cast],
                "holding_checks": [], "exchanges": exchanges, "contests": [], "keen_on": []}
        if "what_they_did" in props:
            return "narrator.exchange", {"what_they_did": "Two taps answered.", "how_it_landed": "Soft as rain.",
                                         "triggers_holding": False, "holding_touched": None}
        if "pulling_away" in props:
            return f"exchange.{resident_from(system)}", {
                "how_i_read_it": "There is room to be quiet.", "what_i_do": "I let the taps die away.", "pulling_away": True}
        if "outcomes" in props:
            cast = props["outcomes"]["items"]["properties"]["resident"]["enum"]
            for to in re.findall(r"The Jellyfish was carried by the water from .+? to (.+?); they did not", user):
                self.positions["jellyfish"] = to   # a roll carried it; the stand-in Narrator goes along
            return "narrator.resolve", {"outcomes": [
                {"resident": who, "new_place": self.positions[who], "outcome": "You settled down again.",
                 "holding_reaction": None, "visible_activity": "Listening.", "conditions_add": [],
                 "conditions_clear": []} for who in cast],
                "happening_updates": sensing_updates(user, props["happening_updates"]) if "happening_updates" in props else [], "resident_happening_views": [],
                "room_events": [{"place": RETURN_PLACE, "event": RETURN_ENTRY}] if n == 1 else [],
                "scene_summary": SCENES[n - 1], "episode_settled": True, "settled_reason": "The night grew still."}
        if "entry" in props:
            who = resident_from(system)
            journal = {"entry": ("The Octopus answered my taps." if n == 1 and who == "cat" else SCENES[n - 1]),
                       "thoughts_on_others": [], "what_lingers": "The air went still."}
            if "deep_signal" in props:
                journal["deep_signal"] = SIGNAL if n == 1 else None
            return f"journal.{who}", journal
        if "episode_story" in props:
            return "storyteller", {"episode_story": f"{SCENES[n - 1]}\n\nThe water held its breath."}
        if "arc" in props:
            return "resident.record", {"arc": {"append": [], "revise": []}, "lookup_episodes": []}
        if "checks" in props:
            listing = system.split("## Active phenomena to check (1-based numbers)\n", 1)[1]
            indices = [int(x) for x in re.findall(r"^(\d+)\. ", listing, re.M)]
            return "world.presence", {"checks": [{"index": i, "matched_source": "none", "tonight_evidence": None,
                                                   "outcome": "not_present"} for i in indices]}
        verify = "## Staged changes and resulting preview" in system
        evidence = lambda cue: source(f"episode-{n:03d}", cue)
        if "world_entries" in props:
            reply = empty_record()
            if not verify:
                rows = [(h["where"], h["what_begins"], "a_few_nights") for h in self.fresh]
                if n == 1:
                    rows.append((RETURN_PLACE, RETURN_ENTRY, "until_changed"))
                reply["world_entries"]["append"] = [
                    {"text": cue, "where": [{"type": "place", "id": place}],
                     "gone_in": duration, "experiences": evidence(cue)} for place, cue, duration in rows]
                if self.thread:
                    reply["world_entries"]["revise"] = [{"replace": [3], "gone_in": "until_changed",
                        "where": [{"type": "place", "id": RETURN_PLACE}], "text": RETURN_REVISED,
                        "experiences": evidence(RETURN_REVISED)}]
            return "world.record.verify" if verify else "world.record", reply
        if "deep_signal_update" in props:
            signal = {"active_signal_for_diviner": SIGNAL if n == 1 else None,
                      "pending_reply_for_away_anglerfish": ANSWER if n >= 2 and "anglerfish" not in self.positions else None}
            reply = empty_growth(signal)
            if n == 1 and not verify:
                reply["open_mysteries"]["append"] = [{"ordinarily": "A thread stays where it was tied.", "instead": "It slid away by itself.", "question": MYSTERY, "experiences": evidence("A loose thread slid away.")}]
            return "world.growth.verify" if verify else "world.growth", reply
        if "developing_notes" in props:
            reply = empty_reply()
            cat = messages[1]["content"].startswith("Tend what The Cat ")
            if cat and not verify:
                reply["developing_notes"]["start" if n == 1 else "append_experience"] = [
                    ({"text": BOND, "related_fields": ["relationship_updates"], "related_residents": ["octopus"],
                      "experiences_append": evidence("The Octopus answered your taps.")} if n == 1 else
                     {"id": "note-001", "experiences_append": evidence(
                         "You waited by the sill." if n == 2 else "The Octopus waited by the sill beside you.")})]
            return ("growth.cat" if cat else "growth.resident") + (".verify" if verify else ""), reply
        if user.startswith("Tend what play brought to light in the places visited"):
            return "places", {"append": [{"place": self.positions["cat"], "resident": "The Cat", "as_met": MET}] if n == 1 else [],
                              "revise": []}
        # A step added since: the plainest answer that fits. Its own tests look closer; this one is about the nights.
        assert props, f"A call with no shape to answer in: {user[:160]!r}"
        return "newer." + ".".join(props), newer(schema)


def contents(messages):
    return "\n".join(message["content"] for message in messages)


def prompt(calls, label, index=0):
    return contents(calls[label][index][0])


def text_section(text, heading):
    return text.split(f"\n{heading}\n", 1)[1].split("\n##", 1)[0]


def assert_prompt_handoffs(calls_by_night, ledgers):
    labels = pilot.vctx.load_block_text()
    for n, calls in calls_by_night.items():
        diviner, schema, _ = calls["diviner"][0]
        reading = json.loads(diviner[-1]["content"].split("\n\n", 1)[1])
        # Gemini brief 21: the Diviner sees only the movement, never the far setting or its leftover trace.
        assert set(reading["venus_currents"][0]) <= {"name", "what_happens", "small_details"}
        assert "left_behind" not in diviner[-1]["content"] and "told_as" not in diviner[-1]["content"]
        system = diviner[0]["content"]
        story = labels["diviner_story"]
        for omitted in (story["recent"], story["open_mysteries"], MYSTERY, *SCENES[:n - 1]):
            assert omitted not in system
        assert (SIGNAL in system) == (n == 2)
        assert ("### A pulse from The Deep reaching Venus tonight" in system) == (n == 2)
        assert (labels["diviner_returning_thread"]["heading"] in system) == (n == 2)
        if n > 1:
            full_record = prompt(calls, "continuity.diviner")
            assert MYSTERY in full_record and story["recent"] in full_record
            assert "The rattling spoon — The Old Orchard:" in full_record
            assert story["recent_kinds"] in system
        if n == 2:
            assert "**The Dock**" in text_section(system, labels["diviner_returning_thread"]["heading"])
            assert RETURN_ENTRY in text_section(system, story["world_entries"])
        if n == 3:
            assert RETURN_REVISED in text_section(system, story["world_entries"])

        happenings = schema["properties"]["happenings"]
        assert happenings["minItems"] == happenings["maxItems"] == (3 if n == 2 else 2)
        fields = happenings["items"]["properties"]
        sensing_places = fields["how_it_can_be_sensed"]["items"]["properties"]["from"]["enum"]
        live = ledgers[n - 1]["live_happenings"]
        carried_heading = labels["narrator_carried"]["heading"]
        carried_diviner = labels["diviner_carried"]["heading"]
        assert (carried_diviner in system) == bool(live)
        for item in live:
            where = item["resumed"]["where"]
            assert where in sensing_places and where not in fields["where"]["enum"]
            assert f"- **{item['name']}** ({where}):" in text_section(system, carried_diviner)
            for check in ("narrator.judge", "narrator.resolve"):
                for messages, _, _ in calls[check]:
                    base = messages[0]["content"]
                    assert base.count(carried_heading) == 1
                    assert base.count(f"- **{item['name']}** (") == 1
                    assert f"- **{item['name']}** (" in text_section(base, carried_heading)
        if n == 2:
            assert f"- **The warm sill** (The Study): {SILL_AT_DAWN}" in text_section(system, carried_diviner)

        record = prompt(calls, "world.record")
        entries = [entry for entry in ledgers[n - 1]["world_state"]["world_entries"] if entry["active"]]
        numbers = {entry["id"]: index for index, entry in enumerate(entries, 1)}
        for item in live:
            index = numbers[item["world_entry_id"]]
            line = f"- **{item['name']}** ({item['resumed']['where']}, lingering from Episode {item['from_episode']})"
            assert f"{line} -> numbered line #{index}" in record.splitlines()
        if n == 2:
            assert f"- **{RETURN_NAME}** ({RETURN_PLACE}) -> numbered line #3" in record.splitlines()
        growth = prompt(calls, "world.growth")
        assert ("The waiting pulse from The Deep reached Venus tonight:" in growth) == (n == 2)
        if n == 2:
            assert SIGNAL in growth and ANSWER in growth and "The Anglerfish was away from The Deep tonight" in growth

        private_machinery = (SIGNAL, MYSTERY, RETURN_NAME, SILL_AT_DAWN, carried_heading, carried_diviner,
                             "Exact dice outcomes rolled by code", "carried_from", "carry_second_night", "dice_seed",
                             "edge_only", "returning_thread", "numbered line #", "world_entry_id", "episode_count",
                             "eligible to review for promotion", *(title for pair in FRESH for title, _ in pair))
        for label, requests in calls.items():
            if label.startswith(("opening.", "round.", "exchange.", "journal.")):
                for messages, _, _ in requests:
                    visible = contents(messages)
                    assert all(marker not in visible for marker in private_machinery), (n, label)
                    assert not re.search(r"\b(?:episode-\d+/happening-\d+|we-\d{3})\b", visible), (n, label)
                    if not label.endswith(".cat"):
                        assert CAT_SENSATION not in visible

        for label, requests in calls.items():
            if label.startswith("growth."):
                for messages, schema, _ in requests:
                    order = list(schema["properties"])
                    assert order[:2] == ["set_aside", "developing_notes"]
                    job = messages[0]["content"]
                    assert job.index("- **`developing_notes`**") < job.index("- **`world_knowledge`**")
        if n > 1:
            assert BOND in prompt(calls, "growth.cat")

    second = calls_by_night[2]
    assert "No one else has left yet." in prompt(second, "opening.octopus")
    watcher = prompt(second, "opening.inkblob")
    assert "The Octopus headed toward The Porch." in watcher
    assert "The Cat headed" not in watcher and "The Cat headed" not in prompt(second, "opening.octopus")
    cat_rounds = [messages[-1]["content"] for messages, _, _ in second["round.cat"]]
    assert any(CAT_SENSATION in text.split("## What comes to mind", 1)[-1] for text in cat_rounds
               if "## What comes to mind" in text)
    assert ANSWER in prompt(calls_by_night[3], "opening.anglerfish")


def assert_the_vision(model, episodes):
    """On night 3 only one other creature has met anything yet, so Venus shows the Anglerfish a happening from night 2,
    as the others met it that night. This is the only thing that reads one night's readings on another."""
    night, asked = model.shown
    assert night == 3
    tonight = {who for who, caught in episodes[2]["rounds"][0]["notices"].items() if caught and who in HOUSEMATES}
    assert tonight == {"cat"}
    lines = re.findall(r"^- \*In (?:one|another):\* (.+)$", asked.split("**Venus has reached you.**", 1)[1], re.M)
    assert len(lines) in (2, 3) and set(lines) <= {f"It feels close to the {who}, on night 2." for who in HOUSEMATES}
    assert len(set(lines)) == len(lines)


def assert_ledger_handoffs(ledgers, episodes, summaries):
    spoon, sill = (name for name, _ in FRESH[0])
    droplet, leaf = (name for name, _ in FRESH[1])
    live = [{item["name"]: item for item in ledger["live_happenings"]} for ledger in ledgers]
    assert set(live[1]) == {spoon, sill}
    assert set(live[2]) == {spoon, sill, droplet, leaf}
    assert set(live[3]) == {name for name, _ in FRESH[2]}
    assert live[1][sill]["extra_nights"] == 0 and live[1][sill]["resumed"]["edge_only"]
    assert live[2][sill]["extra_nights"] == 1
    assert live[1][sill]["happening_id"] == live[2][sill]["happening_id"]
    assert live[2][droplet]["second_night_due"] and not live[2][leaf]["second_night_due"]
    last_turns = replay.carry.happening_endings(episodes[2])
    assert last_turns[droplet]["turn"] == "fades"
    assert last_turns[leaf]["turn"] not in ("fades", "becomes ordinary") and not last_turns[leaf]["lingered"]
    assert not ledgers[1]["last_returning_thread"] and not ledgers[3]["last_returning_thread"]
    thread = ledgers[2]["last_returning_thread"]
    assert (thread["id"], thread["text"], thread["place"]) == ("we-003", RETURN_ENTRY, RETURN_PLACE)
    assert [ledger["active_deep_signal"] for ledger in ledgers[1:]] == [SIGNAL, None, None]
    assert [ledger["pending_deep_reply"] for ledger in ledgers[1:]] == [None, ANSWER, None]
    assert episodes[1]["venus_visible"] and episodes[2]["venus_visible"]
    assert episodes[0]["residents"]["anglerfish"]["journal"]["deep_signal"] == SIGNAL
    assert "anglerfish" not in episodes[1]["active_residents"]
    assert episodes[0]["rounds"][0]["exchanges"][0]["participants"] == ["cat", "octopus"]

    world_texts = [cue for _, cue in FRESH[0]] + [RETURN_ENTRY]
    for n, ledger in enumerate(ledgers[1:], 1):
        assert ledger["last_episode"] == n
        if n > 1:
            world_texts[2] = RETURN_REVISED
            world_texts.extend(cue for _, cue in FRESH[n - 1])
        entries = ledger["world_state"]["world_entries"]
        assert [entry["text"] for entry in entries] == world_texts
        assert [entry["id"] for entry in entries] == [f"we-{i:03d}" for i in range(1, 2 * n + 2)]
        by_id = {entry["id"]: entry for entry in entries}
        for item in live[n].values():
            assert by_id[item["world_entry_id"]]["active"]
        for h in episodes[n - 1]["happenings"]:
            if h.get("carried_from"):
                before = live[n - 1][h["name"]]
                assert h["id"] == before["happening_id"] and h["world_entry_id"] == before["world_entry_id"]
        [note] = ledger["continuity"]["residents"]["cat"]["developing_notes"]
        assert note["text"] == BOND and note["related_residents"] == ["octopus"]
        assert [e["episode_id"] for e in note["experiences"]] == (
            ["episode-001", "episode-003"] if n == 3 else ["episode-001"])
    [flag] = summaries[1]["resident_note_extension_flags"]["cat"]
    assert flag["residents_not_met"] == ["octopus"] and flag["dropped"]


def test_three_night_pilot_rehearsal(tmp_path, monkeypatch, capsys):
    standin = pilot.config.story_paths()["root"]   # wherever this machine keeps it, under whatever name
    source_world = tmp_path / "world"
    shutil.copytree(standin / "worldbuilding", source_world / "worldbuilding")
    (source_world / "story").mkdir()
    checkout = tmp_path / "machinery"
    checkout.mkdir()
    shutil.copyfile(pilot.config.REPO / "config.toml", checkout / "config.toml")
    monkeypatch.setattr(pilot.config, "REPO", checkout)
    monkeypatch.setattr(pilot, "PILOTS", checkout / "private/pilot")
    monkeypatch.setattr(pilot, "collect_day", collect_day)
    monkeypatch.setattr(memory.OllamaEmbedder, "_call_ollama", embed)
    seeds = iter(SEEDS)
    # Supply only the initial entropy. Every roll still uses the engine's seeded generator.
    monkeypatch.setattr(replay.vdice, "random", SimpleNamespace(Random=replay.vdice.random.Random,
                                                              randrange=lambda stop: next(seeds)))
    # The seeds were chosen when one starting place was rolled; keep that count so the returning
    # thread and later rolls land as the assertions expect (two places are covered in test_venus_diviner).
    rules = replay.vdice.load_rules()
    rules["starting_places"]["count"] = 1
    monkeypatch.setattr(replay.vdice, "load_rules", lambda: rules)
    model = RehearsalModel()
    monkeypatch.setattr(pilot.currents, "call_ollama", model.call)
    settle_the_dice(monkeypatch, model)

    pilot.new("rehearsal")
    root = pilot.PILOTS / "rehearsal"
    story = root / "world/story"
    ledgers = [pilot.chronicler.load_ledger(story)]
    episodes, summaries, inputs, raw_ledgers, days = [], [], {}, [], []
    ledger_file = story / "state/ledger.json"
    diagnostics = tmp_path / "diagnostics"
    for n in range(1, 4):
        day = f"2000-01-0{n}"
        days.append(day)
        run = root / "runs" / f"episode-{n:03d}-{day}"
        model.start_night(n, run)
        raw_ledgers.append(ledger_file.read_bytes() if ledger_file.exists() else None)
        pilot.run("rehearsal", day, diagnostics_root=diagnostics)
        episodes.append(read_json(run / "episode/episode.json"))
        summaries.append(read_json(run / "episode/chronicler-summary.json"))
        ledgers.append(pilot.chronicler.load_ledger(story))
        capture = run / "rehearsal-model-inputs.json"
        pilot._write(capture, model.calls[n])
        inputs[n] = read_json(capture)
        assert episodes[-1]["dice_seed"] == SEEDS[n - 1]
        assert HOUSEMATES <= set(episodes[-1]["active_residents"])
        assert summaries[-1]["validation"]["passed"] and not summaries[-1]["contained_failures"]
        assert (run / "episode/EPISODE-TRANSCRIPT.md").is_file()
        assert len(inputs[n]["storyteller"]) == 1

    assert read_json(root / "pilot.json") == {"episodes": [1, 2, 3], "days": days}
    assert set().union(*(set(ep["active_residents"]) for ep in episodes)) == HOUSEMATES | SUPPORTING
    assert len(inputs[2]["world.presence"]) == len(inputs[3]["world.presence"]) == 1
    assert "Totals: Diviner 0, Narrator 0 candidates (3 episodes)" in capsys.readouterr().out
    # What night 1 added to a place reaches night 2's Diviner, and the Cat's own prompts but nobody else's.
    assert MET not in json.dumps(inputs[1]["diviner"]) and MET in json.dumps(inputs[2]["diviner"])
    for resident in HOUSEMATES:
        assert (MET in json.dumps(inputs[2][f"journal.{resident}"])) == (resident == "cat")
    assert_prompt_handoffs(inputs, ledgers)
    assert_ledger_handoffs(ledgers, episodes, summaries)
    assert_the_vision(model, episodes)

    for n, before in enumerate(raw_ledgers, 1):
        rebuilt = tmp_path / f"before-night-{n}"
        replay.rebuild_world(root, rebuilt, before_episode=n)
        file = rebuilt / "story/state/ledger.json"
        assert (file.read_bytes() if file.exists() else None) == before
        assert pilot.chronicler.load_ledger(rebuilt / "story") == ledgers[n - 1]

    if importlib.util.find_spec("spacy") is None:
        warnings.warn("The three nights passed. Their report wasn't tried: it needs spaCy, which isn't installed here.")
        return
    report = measures.build_report(root)
    assert list(report["world"]["episode_counts"]) == ["1", "2", "3"]
    assert set(report["voice"]["residents"]) == HOUSEMATES | SUPPORTING
    assert any(flag["episode"] == 2 and flag["resident"] == "cat" and flag["dropped"]
               for flag in report["resident_review"]["note_extensions"])
    assert max(size for requests in inputs[3].values() for _, _, size in requests) < pilot.NUM_CTX

