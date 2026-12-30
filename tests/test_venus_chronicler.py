"""Automated tests for Piece 5: tools/venus_chronicler.py and Episode N+1 state pickup."""
from __future__ import annotations

import copy
import json
import re
import shutil
import sys
import tomllib
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_chronicler as vchron  # noqa: E402
import venus_context as vctx  # noqa: E402
import venus_diviner as vd  # noqa: E402
import venus_memory as vm  # noqa: E402
import venus_narrator as vnarr  # noqa: E402
import venus_night as vn  # noqa: E402


def fill_links(reply, schema):
    """A stub reply that picks no links wherever the schema asks for some (tools/venus_links.py)."""
    if isinstance(reply, dict) and isinstance(schema, dict):
        if "links" in (schema.get("required") or []):
            reply.setdefault("links", [])
        for name, part in (schema.get("properties") or {}).items():
            fill_links(reply.get(name), part)
    elif isinstance(reply, list) and isinstance(schema, dict):
        for item in reply:
            fill_links(item, schema.get("items"))
    return reply


def _with_continuity(caller):
    """Adapt legacy scenario content to the resident growth contract."""
    def answer(label, messages, schema):
        if label == "chronicler.places":
            return {"parsed": {"append": [], "revise": []}, "raw": {}, "seconds": 0.1}
        if label.startswith("chronicler.record.world"):
            return {"parsed": {"world_entries": {"append": [], "revise": [], "revive": [], "fade": []},
                               "set_aside": [], "lookup_episodes": [], "withdraw_staged_changes": []}, "raw": {}, "seconds": 0.1}
        if label.startswith("chronicler.growth.world"):
            # Scenarios still describe the world in the old single-call shape;
            # carry their mysteries, themes, signal and proposals into Pass 2.
            legacy = caller("chronicler.world", messages, schema)["parsed"]
            src = [{"episode_id": "episode-001", "experience": "This followed from the episode's events."}]
            verify = label.endswith(".verify")
            growth = {key: {"append": [] if verify else [{"text": x, "experiences": copy.deepcopy(src)}
                                                         for x in (legacy.get(key) or {}).get("append", [])],
                            "revise": []} for key in ("open_mysteries", "emerging_themes")}
            growth["open_mysteries"]["fade"] = []
            growth["world_developing_notes"] = {"start": [], "append_experience": [], "promote": [], "set_status": []}
            growth.update({"deep_signal_update": copy.deepcopy(legacy["deep_signal_update"]),
                           "world_proposals": [] if verify else [{**p, "experiences": copy.deepcopy(src)} for p in legacy.get("world_proposals") or []],
                           "set_aside": [], "lookup_episodes": [], "withdraw_staged_changes": []})
            return {"parsed": growth, "raw": {}, "seconds": 0.1}
        if label.startswith("chronicler.record."):
            return {"parsed": {"arc": {"append": [], "revise": []}, "lookup_episodes": []},
                    "raw": {}, "seconds": 0.1}
        if label.startswith("chronicler.resident.") and label.endswith(".verify"):
            return {"parsed": {"world_knowledge": {"append": [], "attach_experience": [], "revise": [], "remove": []},
                               "emergent_traits": {"append": [], "attach_experience": [], "revise": [], "remove": []},
                               "form_vocabulary": {"append": [], "revise": []},
                               "relationship_updates": [], "known_places": {"append": [], "revise": []},
                               "developing_notes": {"start": [], "append_experience": [], "promote": [], "set_status": []},
                               "set_aside": [], "search_quiet_notes": [], "lookup_episodes": [], "lookup_map_history": [],
                               "withdraw_staged_changes": []}, "raw": {}, "seconds": 0.1}
        # Scenario responders are keyed by their base role. Retry labels are
        # kept for retry assertions.
        scenario_label = label.removesuffix(".verify")
        result = caller(scenario_label, messages, schema)
        if label.startswith("chronicler.resident."):
            obj = result["parsed"]
            source = [{"episode_id": "episode-001", "experience": "This followed from the episode's events."}]
            nested = {}
            for key in ("world_knowledge", "emergent_traits", "form_vocabulary"):
                old = obj.get(key) or {"append": [], "revise": []}
                nested[key] = {
                    "append": [{"text": x, "experiences": copy.deepcopy(source)} if isinstance(x, str) else {**x, "experiences": copy.deepcopy(source)} for x in old.get("append", [])],
                    "revise": [{**x, "experiences": copy.deepcopy(source)} for x in old.get("revise", [])],
                }
                if key != "form_vocabulary":
                    nested[key]["attach_experience"] = []
                    nested[key]["remove"] = []
            rels = []
            for old in obj.get("relationship_updates") or []:
                rels.append({"who": old["who"],
                             "regard": {"text": old["regard"], "experiences": copy.deepcopy(source)} if old.get("regard") else None,
                             "ways_append": [{"text": x, "experiences": copy.deepcopy(source)} for x in old.get("ways_append", [])],
                             "ways_revise": [{**x, "experiences": copy.deepcopy(source)} for x in old.get("ways_revise", [])],
                             "ways_attach_experience": [], "ways_remove": [], "closeness_delta": None})
            result["parsed"] = {**nested, "relationship_updates": rels,
                                "known_places": {"append": [], "revise": []},
                                "developing_notes": {"start": [], "append_experience": [], "promote": [], "set_status": []},
                                "set_aside": [], "search_quiet_notes": [], "lookup_episodes": [], "lookup_map_history": []}
            return result
        return result
    def wrapped(label, messages, schema):
        reply = answer(label, messages, schema)
        return {**reply, "parsed": fill_links(copy.deepcopy(reply["parsed"]), schema)}
    return wrapped


def _copy_world_sandbox(tmp_path: Path) -> tuple[Path, Path]:
    """Create an isolated copy of worldbuilding/ and an empty story/ folder in `tmp_path`."""
    real_wb = vctx.config.story_paths()["worldbuilding"]
    wb = tmp_path / "worldbuilding"
    shutil.copytree(real_wb, wb)
    story = tmp_path / "story"
    story.mkdir(parents=True, exist_ok=True)
    return wb, story


def _stage_structured_maps(wb: Path) -> None:
    """Convert only disposable fixture copies, never the real creative state."""
    import venus_resident_map as maps
    shared, characters = vctx.load_characters(wb)
    for rid, character in characters.items():
        path = wb / "characters" / f"{rid}.toml"
        original = path.read_text(encoding="utf-8")
        character["world"]["known_places"] = maps.entries(character, rid)
        path.write_text(vchron.dump_character_toml(character, shared, original), encoding="utf-8")


def _synthetic_episode_dir(tmp_path: Path, wb: Path) -> tuple[Path, dict]:
    """Build a realistic multi-resident Episode 1 folder with private secrets and an unnoticed happening."""
    ep_dir = tmp_path / "ep001-synth"
    ep_dir.mkdir(parents=True, exist_ok=True)

    div = {
        "episode_weave": "DIVINER_SECRET_WEAVE: tension between lantern glass and deep silt.",
        "venus_message": "Rose-pink starlight hangs low and steady above the dark lake.",
        "sky_and_weather": "Soft violet mist pools over the dock planks.",
        "happenings": [
            {
                "name": "The Lantern Hum",
                "carries": ["HOST_PC_SECRET_CURRENT_ALPHA"],
                "woven_into_the_currents": "HOST_PC_SECRET_WORK_NOTE",
                "woven_into_the_soul": "Threshold quiet.",
                "woven_into_the_cosmology": "Starlight meets mist.",
                "woven_into_places_and_residents": "Reaches dock and porch.",
                "what_begins": "A low resonant hum vibrates inside the dock lantern glass.",
                "where": "The Dock",
                "how_it_can_be_sensed": [
                    {"from": "The Dock", "what": "The dock lantern hums softly.", "edge": "A faint chime near the water."},
                ],
                "what_it_leaves_open": "Why did the glass answer the mist?",
            },
            {
                "name": "The Unseen Forest Spore",
                "carries": ["HOST_PC_SECRET_CURRENT_BETA"],
                "woven_into_the_currents": "HOST_PC_SECRET_SECOND_NOTE",
                "woven_into_the_soul": "Small strangeness.",
                "woven_into_the_cosmology": "Fungi answering starlight.",
                "woven_into_places_and_residents": "Nobody went to the forest.",
                "what_begins": "UNCAUGHT_FOREST_HAPPENING: pale teal spores drift onto a mossy stump.",
                "where": "The Forest",
                "how_it_can_be_sensed": [
                    {"from": "The Forest", "what": "Pale teal spores settle on a damp stump.", "edge": "A faint mossy gleam."},
                ],
                "what_it_leaves_open": "Will anyone find the dusted stump?",
            },
        ],
    }

    ep = {
        "perspective_mode": "multinatural",
        "episode": 1,
        "source": "sample",
        "dice_seed": 7,
        "active_residents": ["cat", "octopus", "inkblob", "axolotl", "anglerfish"],
        "away_residents": ["jellyfish"],
        "opening_order": ["cat", "octopus", "inkblob"],
        "residents": {
            "cat": {
                "name": "The Cat",
                "starting_mood": "curious",
                "ending_place": "The Dock",
                "ending_conditions": [],
                "opening": {"where_i_go": "The Dock", "my_opening": "I pad quietly onto the damp dock planks."},
                "journal": {
                    "entry": "CAT_PRIVATE_JOURNAL_SECRET: I met a pale gilled creature by the dock post and watched a humming lantern.",
                    "thoughts_on_others": [{"who": "The Axolotl", "impression": "Gentle and still in the shallows."}],
                    "what_lingers": "The faint chime inside the dock lantern.",
                },
            },
            "octopus": {
                "name": "The Octopus",
                "starting_mood": "contemplative",
                "ending_place": "The Study",
                "ending_conditions": [],
                "opening": {"where_i_go": "The Study", "my_opening": "I coil beside the windowsill telescope."},
                "journal": {
                    "entry": "OCTOPUS_PRIVATE_JOURNAL_SECRET: I counted eleven rose intervals in total solitude.",
                    "thoughts_on_others": [],
                    "what_lingers": "Whether the eleven intervals repeat.",
                },
            },
            "inkblob": {
                "name": "The Inkblob",
                "starting_mood": "shy",
                "ending_place": "The Study",
                "ending_conditions": [],
                "opening": {"where_i_go": "The Study", "my_opening": "I pool softly beside the seedling pot."},
                "journal": {
                    "entry": "INKBLOB_PRIVATE_JOURNAL_SECRET: I tried curving into a small lantern-bell silhouette.",
                    "thoughts_on_others": [{"who": "The Octopus", "impression": "Absorbed at the telescope."}],
                    "what_lingers": "Holding a steady rounded bell shape.",
                },
            },
            "axolotl": {
                "name": "The Axolotl",
                "starting_mood": "wary",
                "ending_place": "The Dock",
                "ending_conditions": ["shaken"],
                "opening": {"where_i_go": "The Dock", "my_opening": "I hover beneath the dock pilings."},
                "journal": {
                    "entry": "AXOLOTL_PRIVATE_JOURNAL_SECRET: A dark-furred shadow above startled my gills flat, though they blinked slowly.",
                    "thoughts_on_others": [{"who": "The Cat", "impression": "Startling silhouette at first, then slow-blinking."}],
                    "what_lingers": "The sudden thump on the dock planks still makes my tail twitch.",
                },
            },
            "anglerfish": {
                "name": "The Anglerfish",
                "starting_mood": "contemplative",
                "ending_place": "The Deep",
                "ending_conditions": [],
                "opening": {"where_i_go": "The Deep", "my_opening": "I hang motionless in the black reeds."},
                "journal": {
                    "entry": "ANGLERFISH_PRIVATE_JOURNAL_SECRET: Far above, rose light pressed against the dark water.",
                    "thoughts_on_others": [],
                    "what_lingers": "Waiting for an answer from above.",
                    "deep_signal": "Three slow cyan-teal lure pulses blooming rose-pink toward the ceiling.",
                },
            },
        },
        "rounds": [
            {
                "round": 1,
                "catching": {},
                "notices": {
                    "cat": [{"number": 1, "happening": "The Lantern Hum", "caught": "full", "text": "The dock lantern hums softly.", "place": "The Dock"}],
                    "octopus": [],
                    "inkblob": [],
                    "axolotl": [{"number": 1, "happening": "The Lantern Hum", "caught": "edge", "text": "A faint chime near the water.", "place": "The Dock"}],
                    "anglerfish": [],
                },
                "resident_replies": {
                    "cat": {
                        "notices": [{"notice": 1, "how_i_read_it": "Something warm hums in the lantern.", "why": "Ears pricked."}],
                        "what_i_do": "I crouch at the dock edge and slow-blink down toward the pale gilled shape.",
                        "move_to": None,
                        "meanwhile": "Tail tip twitching.",
                    },
                    "octopus": {"notices": [], "what_i_do": "Turn the telescope focus wheel.", "move_to": None, "meanwhile": "Counting."},
                    "inkblob": {"notices": [], "what_i_do": "Mirror the tilt of the seedling stem.", "move_to": None, "meanwhile": "Rippling."},
                    "axolotl": {
                        "notices": [{"notice": 1, "how_i_read_it": "The wood above is singing.", "why": "Gills flicked."}],
                        "what_i_do": "I blow two small bubbles up toward the shadow on the planks.",
                        "move_to": None,
                        "meanwhile": "Hovering still.",
                    },
                    "anglerfish": {"notices": [], "what_i_do": "Pulse my esca three times in the dark.", "move_to": None, "meanwhile": "Sculling."},
                },
                "judgments": {},
                "roll_lines": [],
                "exchanges": [
                    {
                        "id": "ex1",
                        "place": "The Dock",
                        "participants": ["cat", "axolotl"],
                        "focus": "each other",
                        "beats": [
                            {
                                "beat": 1,
                                "speaker": "cat",
                                "listener": "axolotl",
                                "also_present": [],
                                "comm": "strangers",
                                "what_they_did": "A dark shadow crouched on the planks and narrowed pale eyes in a slow blink.",
                                "how_it_landed": "Sudden overhead movement, then unhurried stillness.",
                                "listener_reply": {
                                    "how_i_read_it": "AXOLOTL_EXCHANGE_PRIVATE_READ: Maybe not a predator.",
                                    "what_i_do": "I release two small rising bubbles from the shallows.",
                                    "pulling_away": True,
                                },
                            }
                        ],
                    }
                ],
                "happening_turns": {"The Lantern Hum": "lingers past dawn", "The Unseen Forest Spore": "lingers past dawn"},
                "resolved": {
                    "outcomes": [
                        {"resident": "cat", "new_place": "The Dock", "outcome": "You watched two small bubbles break by the post.", "holding_reaction": None, "visible_activity": "Crouched by the dock post.", "conditions_add": [], "conditions_clear": []},
                        {"resident": "octopus", "new_place": "The Study", "outcome": "You tracked the star through glass.", "holding_reaction": None, "visible_activity": "At the telescope.", "conditions_add": [], "conditions_clear": []},
                        {"resident": "inkblob", "new_place": "The Study", "outcome": "You curved beside the pot.", "holding_reaction": None, "visible_activity": "Pooled by the sill.", "conditions_add": [], "conditions_clear": []},
                        {
                            "resident": "axolotl",
                            "new_place": "The Dock",
                            "outcome": "You tucked beneath the piling.",
                            "holding_reaction": {"reaction": "Your gills flattened and your tail whipped silt.", "touched": "sudden shadow overhead"},
                            "visible_activity": "Tucked under a dock piling.",
                            "conditions_add": ["shaken"],
                            "conditions_clear": [],
                        },
                        {"resident": "anglerfish", "new_place": "The Deep", "outcome": "Your lure faded back to cyan-teal.", "holding_reaction": None, "visible_activity": "Hovering in deep reeds.", "conditions_add": [], "conditions_clear": []},
                    ],
                    "happening_updates": [],
                    "room_events": [{"place": "The Dock", "event": "A swirl of silt clouded the water under the dock post."}],
                    "scene_summary": "Mist settled across the dock while the Study remained quiet.",
                    "episode_settled": True,
                    "settled_reason": "Quiet evening settled.",
                },
            }
        ],
        "unengaged_closing_turns": {"The Unseen Forest Spore": "lingers past dawn"},
        "memory_record_count": 2,
    }

    mem_records = [
        vm.journal_record(1, "cat", ep["residents"]["cat"]["journal"], place="The Dock", characters=["axolotl"]),
        vm.journal_record(1, "axolotl", ep["residents"]["axolotl"]["journal"], place="The Dock", characters=["cat"]),
    ]

    (ep_dir / "divination.json").write_text(json.dumps(div, ensure_ascii=False, indent=1), encoding="utf-8")
    (ep_dir / "episode.json").write_text(json.dumps(ep, ensure_ascii=False, indent=1), encoding="utf-8")
    (ep_dir / "memory-records.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in mem_records) + "\n",
        encoding="utf-8",
    )
    return ep_dir, div


def test_canonical_toml_serializer_round_trips_all_six_characters_and_preserves_comments():
    wb = vctx.config.story_paths()["worldbuilding"]
    shared, characters = vctx.load_characters(wb)
    for res_id, data in characters.items():
        raw = (wb / "characters" / f"{res_id}.toml").read_text(encoding="utf-8")
        dumped = vchron.dump_character_toml(data, shared, original_text=raw)
        assert tomllib.loads(dumped) == data
        first_comment = raw.splitlines()[0]
        assert first_comment.startswith("#") and first_comment in dumped
        assert "# Starting temperament" in dumped


def test_scrolling_uses_played_journals_not_episode_number(tmp_path):
    wb, story = _copy_world_sandbox(tmp_path)
    ep_dir, _ = _synthetic_episode_dir(tmp_path, wb)
    ep = json.loads((ep_dir / "episode.json").read_text(encoding="utf-8"))
    _, chars = vctx.load_characters(wb)
    cast = vctx.extract_cast_entries((wb / "seed.md").read_text(encoding="utf-8"))
    ep["episode"] = 10
    journals = [{"episode": n, "place": "The Dock", "entry": f"private journal {n}", "what_lingers": f"pull {n}"} for n in (1, 4, 7)]
    ledger = {"residents": {"cat": {"recent_journals": journals[:2]}}}
    early = vchron.build_resident_chronicler_slice(ep, "cat", chars, cast, ledger)
    assert early["scrolling_journal"] is None
    ledger["residents"]["cat"]["recent_journals"] = journals
    ledger["residents"]["cat"]["story_arc"] = "Earlier memory."
    fourth = vchron.build_resident_chronicler_slice(ep, "cat", chars, cast, ledger)
    assert fourth["scrolling_journal"] == journals[0]
    prompt = vctx.assemble_context("chronicler.resident", worldbuilding=wb, story_dir=story, resident_id="cat", characters_override=chars, chronicler_data=fourth)
    episode_block = next(block.text for block in prompt.blocks if block.block_id == "chronicler_resident_episode")
    assert "Journal scrolling into earlier history" not in episode_block
    assert "return null for story_arc" not in episode_block
    schema = vchron.resident_chronicler_schema(resident_id="cat", eligible_relationship_targets=[], valid_places=[], addable_places=[], has_scrolling_journal=False)
    assert schema["properties"]["story_arc"]["type"] == "null"
    import venus_world_passes as vworld
    assert vworld.record_schema(["The Dock"], ["sky"], ["cat"], has_entries=False)["properties"]["world_entries"]["properties"]["fade"]["maxItems"] == 0


def test_hermetic_visibility_isolation_in_chronicler_resident_and_world_prompts(tmp_path):
    wb, story = _copy_world_sandbox(tmp_path)
    ep_dir, div = _synthetic_episode_dir(tmp_path, wb)

    vchron.run_chronicler(
        ep_dir=ep_dir,
        divination=div,
        worldbuilding=wb,
        story_dir=story,
        dry_run=True,
        verbose=False,
    )
    chron_dir = ep_dir / "chronicler"

    cat_prompt = (chron_dir / "chronicler-resident-cat-prompt-verbatim.txt").read_text(encoding="utf-8")
    octo_prompt = (chron_dir / "chronicler-resident-octopus-prompt-verbatim.txt").read_text(encoding="utf-8")
    ang_prompt = (chron_dir / "chronicler-resident-anglerfish-prompt-verbatim.txt").read_text(encoding="utf-8")
    world_prompts = [(chron_dir / f"chronicler-{name}-world-prompt.txt").read_text(encoding="utf-8") for name in ("record", "growth")]
    story_prompt = (chron_dir / "chronicler-story-prompt-verbatim.txt").read_text(encoding="utf-8")

    # 1. Cat's chronicler sees Cat's journal & caught dock notice, NEVER other residents' private journals or uncaught forest happening
    assert "CAT_PRIVATE_JOURNAL_SECRET" in cat_prompt
    assert "The dock lantern hums softly." in cat_prompt
    assert "OCTOPUS_PRIVATE_JOURNAL_SECRET" not in cat_prompt
    assert "INKBLOB_PRIVATE_JOURNAL_SECRET" not in cat_prompt
    assert "AXOLOTL_PRIVATE_JOURNAL_SECRET" not in cat_prompt
    assert "AXOLOTL_EXCHANGE_PRIVATE_READ" not in cat_prompt
    assert "ANGLERFISH_PRIVATE_JOURNAL_SECRET" not in cat_prompt
    assert "UNCAUGHT_FOREST_HAPPENING" not in cat_prompt
    assert "DIVINER_SECRET_WEAVE" not in cat_prompt
    assert "HOST_PC_SECRET" not in cat_prompt
    # Cat's spatial & cosmological restrictions hold in chronicler.resident too
    assert "Sky and Deep Conversation" not in cat_prompt
    assert "reeds sway peacefully" not in cat_prompt

    # 2. Anglerfish's chronicler receives zero topside Study/seedling/dock leaks
    assert "ANGLERFISH_PRIVATE_JOURNAL_SECRET" in ang_prompt
    # The shared Growth role contains approved fictional topside examples.
    # The assembled world and resident material must still stay within the Deep.
    growth_role = (vctx.PROMPTS / "roles" / "chronicler-growth-resident.md").read_text(encoding="utf-8")
    name = "The Anglerfish"
    role = vctx.fill_placeholders(growth_role.strip(), {"{Name}": name, "{name}": vctx.display_name(name),
                                                        "{n}": str(vctx.config.continuity_settings()["recent_episodes"])})
    assert role in ang_prompt
    in_world = ang_prompt.replace(role, "").replace("sitting beside a dim monitor at dusk", "").replace("across the porch", "")
    for topside in ("The Study", "The Porch", "The Forest", "The Dock", "seedling", "telescope", "monitor"):
        assert topside.lower() not in in_world.lower(), f"Topside {topside!r} leaked into anglerfish chronicler"

    # 3. Octopus (who stayed alone in The Study) never sees Cat/Axolotl dock exchange
    assert "OCTOPUS_PRIVATE_JOURNAL_SECRET" in octo_prompt
    assert "The Axolotl" not in octo_prompt

    # 4. World chronicler sees unnoticed forest happening + Diviner soul strands + outward Anglerfish deep_signal,
    #    NEVER private resident journals or host-PC current labels!
    for world_prompt in world_prompts:
        assert "UNCAUGHT_FOREST_HAPPENING" in world_prompt
        assert world_prompt.count("UNCAUGHT_FOREST_HAPPENING") == 1
        assert world_prompt.index("### Diviner opening before play") < world_prompt.index(
            "UNCAUGHT_FOREST_HAPPENING") < world_prompt.index("### How the rounds unfolded")
        assert "## Narrative Themes" in world_prompt
        assert "Threshold quiet." in world_prompt  # woven_into_the_soul preserved!
        assert "Reaches dock and porch." not in world_prompt
        assert "Three slow cyan-teal lure pulses" in world_prompt
        assert "CAT_PRIVATE_JOURNAL_SECRET" not in world_prompt
        assert "OCTOPUS_PRIVATE_JOURNAL_SECRET" not in world_prompt
        assert "AXOLOTL_PRIVATE_JOURNAL_SECRET" not in world_prompt
        assert "AXOLOTL_EXCHANGE_PRIVATE_READ" not in world_prompt
        assert "HOST_PC_SECRET_CURRENT_ALPHA" not in world_prompt
        assert "HOST_PC_SECRET_WORK_NOTE" not in world_prompt

    # 5. Story chronicler sees full dramatic play-by-play (openings, catches + inner reads, exchanges, outcomes, journals),
    #    NEVER host-PC current labels!
    assert "I pad quietly onto the damp dock planks." in story_prompt
    assert "### Scene Thread: The Dock" in story_prompt
    assert "### Scene Thread: The Study" in story_prompt
    assert "Round overview:" not in story_prompt
    assert "Something warm hums in the lantern." in story_prompt
    assert "AXOLOTL_EXCHANGE_PRIVATE_READ" in story_prompt
    assert "Your gills flattened and your tail whipped silt." in story_prompt
    assert "CAT_PRIVATE_JOURNAL_SECRET" in story_prompt
    assert "UNCAUGHT_FOREST_HAPPENING" in story_prompt
    assert "Reaches dock and porch." in story_prompt
    assert "HOST_PC_SECRET_CURRENT_ALPHA" not in story_prompt
    assert "HOST_PC_SECRET_WORK_NOTE" not in story_prompt

    # No unfilled {placeholders} in any prompt
    for txt in (cat_prompt, octo_prompt, ang_prompt, *world_prompts, story_prompt):
        assert not re.search(r"\{[A-Za-z_]+\}", txt)


def test_invalid_resident_growth_retries_once_then_is_contained(tmp_path):
    wb, story = _copy_world_sandbox(tmp_path)
    ep_dir, div = _synthetic_episode_dir(tmp_path, wb)
    calls: list[str] = []

    def bad_date_caller(label: str, messages: list[dict], schema: dict) -> dict:
        calls.append(label)
        if label.startswith("chronicler.resident."):
            return {
                "parsed": {
                    "story_arc": "On 2026-11-29 at 14:30 you watched the mist.",  # privacy violation!
                    "lingering_pulls": [],
                    "emergent_traits": {"append": [], "revise": []},
                    "world_knowledge": {"append": ["On 2026-11-29 at 14:30 you watched the mist."], "revise": []},
                    "relationship_updates": [],
                    "known_places_add": [],
                    "form_vocabulary": {"append": [], "revise": []},
                    "conditions_set": [],
                    "arc_proposals": [],
                },
                "raw": {},
                "seconds": 0.1,
            }
        if label == "chronicler.story":
            return {"parsed": {"episode_story": "Quiet evening by the dark lake."}, "raw": {}, "seconds": 0.1}
        return {
            "parsed": {
                "world_arc": "The lake rests quietly.",
                "threads_and_traces": {"append": ["A faint hum lingers."], "revise": [], "fade": []},
                "open_mysteries": {"append": [], "revise": []},
                "emerging_themes": {"append": [], "revise": []},
                "deep_signal_update": {"active_signal_for_diviner": None, "pending_reply_for_away_anglerfish": None},
                "world_proposals": [],
            },
            "raw": {},
            "seconds": 0.1,
        }

    _stage_structured_maps(wb)
    cat_before = (wb / "characters" / "cat.toml").read_text(encoding="utf-8")
    summary = vchron.run_chronicler(
        ep_dir=ep_dir,
        divination=div,
        worldbuilding=wb,
        story_dir=story,
        apply=True,
        no_embed=True,
        caller=_with_continuity(bad_date_caller),
        verbose=False,
    )

    # Retried once on the privacy failure, then contained: each resident's growth is dropped,
    # nothing with a date reaches world/, and the rest of the episode applies.
    assert "chronicler.resident.cat.retry" in calls
    assert summary["mode"] == "applied"
    contained = {f["resident"]: f for f in summary["contained_failures"]}
    assert set(contained) == {"cat", "octopus", "inkblob", "axolotl", "anglerfish"}
    assert any("contains date or clock time" in e for e in contained["cat"]["errors"])
    assert (ep_dir / "chronicler" / "chronicler-growth-resident-cat-failure.md").exists()
    assert (story / "state" / "world.md").exists()
    assert (story / "memories" / "episode-001.jsonl").exists()
    assert (wb / "characters" / "cat.toml").read_text(encoding="utf-8") == cat_before
    for path in [*(wb / "characters").glob("*.toml"), *(story / "state").glob("*")]:
        assert "2026-11-29" not in path.read_text(encoding="utf-8"), path


def test_end_to_end_episode1_apply_rollback_and_episode2_pickup(tmp_path):
    wb, story = _copy_world_sandbox(tmp_path)
    ep_dir, div = _synthetic_episode_dir(tmp_path, wb)
    episode_path = ep_dir / "episode.json"
    episode = json.loads(episode_path.read_text(encoding="utf-8"))
    episode["residents"]["cat"]["condition_carryover"] = [{"id": "cat-bold", "name": "emboldened", "frame": "You feel emboldened.", "good_at": "meeting others", "poor_at": None, "future_episodes": 2}]
    episode["residents"]["axolotl"]["condition_carryover"] = [{"id": "ax-uneasy", "name": "uneasy", "frame": "Something about The Dock still sits wrong with you", "good_at": None, "poor_at": "keeping your composure at The Dock", "future_episodes": 2}]
    episode_path.write_text(json.dumps(episode), encoding="utf-8")

    # Identify Cat's seedling bullet index so we can test seedling-anchor safeguard if a revise drops "seedling"
    _, initial_chars = vctx.load_characters(wb)
    cat_init_k = initial_chars["cat"]["world"]["knowledge"]
    seedling_idx = next(i for i, k in enumerate(cat_init_k, 1) if "seedling" in k.lower())

    def chronicler_mock(label: str, messages: list[dict], schema: dict) -> dict:
        if label == "chronicler.resident.cat":
            return {
                "parsed": {
                    # Include echoed heading to verify Python strips duplicate leading Markdown headings cleanly
                    "story_arc": "### Your story so far\n\nYou have begun venturing out onto The Dock at dusk, where you met a quiet amphibious stranger beneath the planks.",
                    "lingering_pulls": [
                        {
                            "text": "The dock lantern glass hummed with a faint chime when mist pooled over the planks, and you took it as an answer to the starlight. Next time dusk falls, you want to press your whiskers near the post and listen for that vibration again.",
                            "status": "new",
                        }
                    ],
                    # An emergent trait needs two distinct episodes (plan §4.7), so episode 1 adds none.
                    "emergent_traits": {"append": [], "revise": []},
                    "world_knowledge": {
                        "append": [
                            "Beneath the weathered pilings of The Dock lives a pale, gilled creature who answered your slow blink with two rising bubbles."
                        ],
                        # Revision retains the protected seedling while developing the detail.
                        "revise": [{"replace": [seedling_idx], "text": "The seedling rests on the warm Study windowsill beside the brass telescope."}],
                    },
                    "relationship_updates": [
                        {
                            "who": "axolotl",
                            "regard": "You first met them as a pale, feathery-gilled shape hovering in the dark water beneath The Dock pilings. Though your sudden crouch startled a cloud of silt from their tail, they stayed long enough to answer your slow blink with two rising bubbles.",
                            "ways_append": [
                                "When you crouch quietly at the edge of The Dock planks and offer an unhurried slow blink, they answer from the pilings below with two small rising bubbles."
                            ],
                            "ways_revise": [],
                            # Test soft adjustment: first meeting starts at closeness 0 even if +1 requested
                            "closeness_delta": 1,
                        }
                    ],
                    "known_places_add": [],
                    "form_vocabulary": {"append": [], "revise": []},
                    "conditions_set": [{"name": "emboldened", "place": None, "episodes": 2, "reason": "Peaceful first dock meeting."}],
                    "arc_proposals": [{"kind": "mood_weights", "proposal": "Nudge curious +2 after 5 episodes.", "why": "Dock exploration."}],
                },
                "raw": {},
                "seconds": 0.1,
            }
        if label == "chronicler.resident.axolotl":
            return {
                "parsed": {
                    "story_arc": "You ventured from the reeds to the shallow pilings of The Dock, where a first meeting with a dark-furred land creature left you curious yet jumpy.",
                    "lingering_pulls": [
                        {
                            "text": "A near-black land creature crouched above your dock piling and narrowed pale eyes in a slow, unhurried blink instead of striking. You wonder whether they return to the planks when the lantern hums.",
                            "status": "new",
                        }
                    ],
                    "emergent_traits": {"append": [], "revise": []},
                    "world_knowledge": {
                        "append": [
                            "A near-black land creature with bright eyes visits the planks of The Dock and narrows its gaze in a slow, peaceful blink."
                        ],
                        "revise": [],
                    },
                    "relationship_updates": [
                        {
                            "who": "cat",
                            "regard": "You know them as a near-black silhouette on The Dock planks whose sudden overhead crouch flattened your gills in alarm before their unhurried slow blink steadied the water between you.",
                            "ways_append": [
                                "Sending two small bubbles up from the safety of the dock pilings lets you answer their slow blink without leaving deep shadow."
                            ],
                            "ways_revise": [],
                            "closeness_delta": 0,
                        }
                    ],
                    "known_places_add": [],
                    "form_vocabulary": {"append": [], "revise": []},
                    "conditions_set": [{"name": "uneasy", "place": "The Dock", "episodes": 2, "reason": "Startled by sudden shadow overhead."}],
                    "arc_proposals": [],
                },
                "raw": {},
                "seconds": 0.1,
            }
        if label == "chronicler.resident.inkblob":
            return {
                "parsed": {
                    "story_arc": "You have been practicing steady, self-contained silhouettes indoors beside the windowsill pot while your housemates watch the sky and shore.",
                    "lingering_pulls": [],
                    "emergent_traits": {"append": [], "revise": []},
                    "world_knowledge": {"append": [], "revise": []},
                    "relationship_updates": [],
                    "known_places_add": [],
                    "form_vocabulary": {
                        "append": ["attentive listening: curving into a small, quiet lantern-bell silhouette whose rim barely trembles"],
                        "revise": [],
                    },
                    "conditions_set": [],
                    "arc_proposals": [],
                },
                "raw": {},
                "seconds": 0.1,
            }
        if label.startswith("chronicler.resident."):
            return {
                "parsed": {
                    "story_arc": "You have kept a patient, solitary watch from your familiar haunt as light and mist shift across the water.",
                    "lingering_pulls": [],
                    "emergent_traits": {"append": [], "revise": []},
                    "world_knowledge": {"append": [], "revise": []},
                    "relationship_updates": [],
                    "known_places_add": [],
                    "form_vocabulary": {"append": [], "revise": []},
                    "conditions_set": [],
                    "arc_proposals": [],
                },
                "raw": {},
                "seconds": 0.1,
            }
        if label == "chronicler.world":
            return {
                "parsed": {
                    "world_arc": (
                        "Across the lakeside, the first threshold crossing between house and shallows has opened at The Dock beneath a humming lantern, "
                        "while the woods hold an undiscovered dusting of teal spores and the deep reeds send three slow pulses toward the starlit ceiling."
                    ),
                    "threads_and_traces": {
                        "append": [
                            "Inside the hanging lantern on The Dock, a faint metallic chime lingered after violet mist pooled around the post, witnessed by both the Cat on the planks and the Axolotl among the pilings.",
                            "Deep in The Forest where no resident wandered, pale teal spores drifted through the damp twilight and settled undisturbed across a mossy stump.",
                        ],
                        "revise": [],
                        "fade": [],
                    },
                    # Leave open_mysteries empty to verify world.md does NOT repeat static seed.md worldbuilding!
                    "open_mysteries": {"append": [], "revise": []},
                    # New themes must cite three distinct episodes (tests/test_world_passes.py).
                    "emerging_themes": {"append": [], "revise": []},
                    "deep_signal_update": {
                        "active_signal_for_diviner": None,  # Python safeguard preserves Anglerfish journal deep_signal!
                        "pending_reply_for_away_anglerfish": None,
                    },
                    "world_proposals": [
                        {
                            "kind": "new_place",
                            "name": "The Creek Mouth",
                            "proposal": "Consider adding a shallow creek threshold neighbouring The Forest and The Dock.",
                            "why": "Spore drift toward the shore.",
                        }
                    ],
                },
                "raw": {},
                "seconds": 0.1,
            }
        if label == "chronicler.story":
            return {
                "parsed": {
                    "episode_story": (
                        "Rose-pink starlight hung low over the dark lake as soft violet mist pooled across the weathered planks of The Dock, "
                        "setting a quiet metallic hum trembling inside the hanging lantern glass while pale teal spores drifted unseen onto a mossy stump in The Forest.\n\n"
                        "Drawn out onto the damp planks, the Cat crouched above the water and startled the Axolotl into whipping up a cloud of silt beneath the piling, "
                        "until an unhurried slow blink from above and two rising bubbles from below steadied the threshold between them."
                    ),
                },
                "raw": {},
                "seconds": 0.1,
            }
        raise AssertionError(f"Unexpected Chronicler label: {label}")

    # Run Chronicler with --apply on our isolated sandbox world
    _stage_structured_maps(wb)
    summary = vchron.run_chronicler(
        ep_dir=ep_dir,
        divination=div,
        worldbuilding=wb,
        story_dir=story,
        apply=True,
        no_embed=True,
        caller=_with_continuity(chronicler_mock),
        verbose=False,
    )

    assert summary["mode"] == "applied"
    assert summary["validation"]["passed"] is True
    assert summary["memory_records_committed"] == 2

    # Check soft limit adjustments worked as designed
    adj_joined = "\n".join(summary["validation"]["soft_adjustments"])
    assert "Episode-1 emergent_traits" not in adj_joined
    assert "preserved Anglerfish's journal deep_signal" in adj_joined

    # Check verbatim recent journal copy-paste into state/cat.md (and zero duplicated heading)
    cat_state_md = (story / "state" / "cat.md").read_text(encoding="utf-8")
    assert "### Earlier in your story" not in cat_state_md
    assert "### Your recent journals" in cat_state_md
    assert "CAT_PRIVATE_JOURNAL_SECRET: I met a pale gilled creature by the dock post and watched a humming lantern." in cat_state_md
    assert "*What lingered with you:* The faint chime inside the dock lantern." in cat_state_md

    # Check TOML updates & archive snapshot (no hard truncation of Cat's existing knowledge bullets!)
    _, updated_chars = vctx.load_characters(wb)
    assert updated_chars["cat"]["relationships"]["axolotl"]["closeness"] == 0
    assert "group" not in updated_chars["cat"]["relationships"]["axolotl"]
    assert updated_chars["cat"]["relationships"]["octopus"]["group"] == "housemate"
    assert updated_chars["cat"]["personality"].get("emergent_traits", []) == initial_chars["cat"]["personality"].get("emergent_traits", [])
    assert len(updated_chars["cat"]["world"]["knowledge"]) >= len(cat_init_k) + 1
    assert any("seedling" in k.lower() for k in updated_chars["cat"]["world"]["knowledge"])
    assert any("pale, gilled creature" in k for k in updated_chars["cat"]["world"]["knowledge"])
    assert any("lantern-bell silhouette" in f for f in updated_chars["inkblob"]["body"]["form_vocabulary"])
    assert (story / "archive" / "episode-001" / "before" / "manifest.json").exists()
    assert (story / "archive" / "evolution-log.jsonl").exists()

    # Check double-apply and force guards preserve already-applied history.
    with pytest.raises(RuntimeError, match="already applied"):
        vchron.run_chronicler(
            ep_dir=ep_dir, divination=div, worldbuilding=wb, story_dir=story,
            apply=True, no_embed=True, caller=_with_continuity(chronicler_mock), verbose=False,
        )
    with pytest.raises(RuntimeError, match="applied"):
        vchron.run_chronicler(
            ep_dir=ep_dir, divination=div, worldbuilding=wb, story_dir=story,
            apply=True, force=True, no_embed=True, caller=_with_continuity(chronicler_mock), verbose=False,
        )

    # Check EPISODE-TRANSCRIPT.md top overview + jump link + Section 6 details
    transcript = (ep_dir / "EPISODE-TRANSCRIPT.md").read_text(encoding="utf-8")
    top_idx = transcript.index("## Chronicler and Episode Overview")
    rolls_idx = transcript.index("## Roll Summary") if "## Roll Summary" in transcript else transcript.index("## 1. Divination")
    journals_idx = transcript.index("## 5. Private Journals")
    sec6_idx = transcript.index("## 6. Chronicler Verbatim Replies and File Diffs")
    assert top_idx < rolls_idx < journals_idx < sec6_idx
    assert "#6-chronicler-verbatim-replies-and-file-diffs" in transcript
    assert "Flagged Showrunner Proposals" in transcript
    assert "The Creek Mouth" in transcript

    # ---- Verify Episode 2 picks up EVERY piece of Chronicler-updated state ----
    # 1. Next episode number auto-increments to 2
    assert vchron.next_episode_number(story) == 2

    # 2. Diviner picks up ledger state; Narrator still reads world.md without themes.
    world_md = (story / "state" / "world.md").read_text(encoding="utf-8")
    assert "small potted seedling that washed onto The Dock" not in world_md
    assert "Three slow cyan-teal lure pulses" in world_md
    assert "### Emerging themes" not in world_md  # deferred on Ep 1
    # Inject an Emerging themes section to verify Diviner sees it while Narrator strips it!
    (story / "state" / "world.md").write_text(
        world_md + "\n### Emerging themes\n\n- Listening through glass barriers.\n",
        encoding="utf-8",
    )
    ledger_path = story / "state" / "ledger.json"
    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    ledger["world_state"]["emerging_themes"] = [{"text": "Listening through glass barriers."}]
    ledger_path.write_text(json.dumps(ledger), encoding="utf-8")

    div_ep2 = vd.assemble_diviner_system(worldbuilding=wb, story_dir=story, handle="Tester")
    assert "pale teal spores drifted through the damp twilight" not in div_ep2.verbatim
    # The waiting signal reaches the Diviner only on a night Venus is visible.
    assert "Three slow cyan-teal lure pulses" not in div_ep2.verbatim
    visible = vd.assemble_diviner_system(worldbuilding=wb, story_dir=story,
                                         sky={"time_of_day": "dusk", "sky_weather": "clear_crisp", "venus_visible": True})
    assert "Three slow cyan-teal lure pulses" in visible.verbatim
    assert "Listening through glass barriers." in div_ep2.verbatim

    narr_ep2 = vctx.assemble_context(
        "narrator.system",
        worldbuilding=wb,
        story_dir=story,
        active_residents=["cat", "axolotl"],
        divination=div,
    )
    assert "pale teal spores drifted through the damp twilight" not in narr_ep2.verbatim
    assert "Listening through glass barriers." not in narr_ep2.verbatim
    assert any("emerging_themes withheld from Narrator" in w for w in narr_ep2.withheld)

    # 3. Run Episode 2 through `venus_narrator.run_episode` (with episode_num=None auto-detecting Episode 2!)
    # Bump Cat <-> Axolotl closeness to +1 so we also test drawn-in choice + learned-ways Easy communication!
    cat_toml_path = wb / "characters" / "cat.toml"
    ax_toml_path = wb / "characters" / "axolotl.toml"
    shared_rules, chars_ep2 = vctx.load_characters(wb)
    chars_ep2["cat"]["relationships"]["axolotl"]["closeness"] = 1
    chars_ep2["axolotl"]["relationships"]["cat"]["closeness"] = 1
    cat_toml_path.write_text(vchron.dump_character_toml(chars_ep2["cat"], shared_rules, cat_toml_path.read_text(encoding="utf-8")), encoding="utf-8")
    ax_toml_path.write_text(vchron.dump_character_toml(chars_ep2["axolotl"], shared_rules, ax_toml_path.read_text(encoding="utf-8")), encoding="utf-8")

    ep2_prompts: dict[str, str] = {}
    ep2_system_prompts: dict[str, str] = {}

    def ep2_caller(label: str, messages: list[dict], schema: dict) -> dict:
        if label.startswith("narrator.first_contact"):
            from test_venus_narrator import first_contact_stub
            return first_contact_stub(messages)
        ep2_system_prompts[label] = messages[0]["content"]
        ep2_prompts[label] = messages[-1]["content"]
        if label.startswith("narrator.navigation.opening."):
            listed = schema["properties"]["fitting_places"]["items"]["enum"]
            return {"parsed": {"pull": "The dock.", "fitting_places": ["The Dock" if "The Dock" in listed else listed[0]],
                               "reason": "They head for the dock."}, "raw": {}, "seconds": 0.1}
        if label.endswith(".opening"):
            assert "enum" not in schema["properties"]["where_i_go"]
            chosen = "The Dock"
            return {"parsed": {"where_i_go": chosen, "my_opening": f"Heading to {chosen}."}, "raw": {}, "seconds": 0.1}
        if ".round" in label:
            min_n = schema["properties"]["notices"].get("minItems", 0)
            notices = [{"notice": i + 1, "how_i_read_it": "Heard it.", "why": "Curious."} for i in range(min_n)]
            return {"parsed": {"notices": notices, "what_i_do": "Greet the other by the post.", "move_to": None, "meanwhile": "Still."}, "raw": {}, "seconds": 0.1}
        if label.startswith("narrator.judge"):
            res_list = schema["properties"]["action_judgments"]["items"]["properties"]["resident"]["enum"]
            ex = [{"participants": ["cat", "axolotl"], "place": "The Dock", "focus": "each other", "why": "Greeting"}] if {"cat", "axolotl"} <= set(res_list) else []
            return {
                "parsed": {
                    "action_judgments": [{"resident": r, "needs_roll": False, "stat": None, "difficulty": None, "applies": [], "toward": None, "what": "watching"} for r in res_list],
                    "holding_checks": [],
                    "exchanges": ex,
                    "contests": [],
                    "keen_on": [],
                },
                "raw": {},
                "seconds": 0.1,
            }
        if label.startswith("narrator.exchange"):
            return {"parsed": {"what_they_did": "Slow blink across the planks.", "how_it_landed": "Clear.", "triggers_holding": False, "holding_touched": None}, "raw": {}, "seconds": 0.1}
        if ".exchange." in label:
            return {"parsed": {"how_i_read_it": "Friendly greeting.", "what_i_do": "Send two bubbles.", "pulling_away": True}, "raw": {}, "seconds": 0.1}
        if label.startswith("narrator.resolve"):
            res_list = schema["properties"]["outcomes"]["items"]["properties"]["resident"]["enum"]
            return {
                "parsed": {
                    "outcomes": [{"resident": r, "new_place": "The Dock", "outcome": "Calm moment.", "holding_reaction": None, "visible_activity": "Resting.", "conditions_add": [], "conditions_clear": []} for r in res_list],
                    "happening_updates": [],
                    "room_events": [],
                    "scene_summary": "Quiet dock reunion.",
                    "episode_settled": True,
                    "settled_reason": "Done.",
                },
                "raw": {},
                "seconds": 0.1,
            }
        if label.endswith(".journal"):
            reply = {"entry": "Episode 2 dock visit.", "thoughts_on_others": [], "what_lingers": "Calm water."}
            if "deep_signal" in schema["properties"]:
                reply["deep_signal"] = None
            return {"parsed": reply, "raw": {}, "seconds": 0.1}
        raise AssertionError(f"Unexpected Episode 2 label: {label}")

    ep2_data = vnarr.run_episode(
        divination=div,
        source_label="sample",
        episode_num=None,  # auto-detected from ledger.json!
        seed=12,
        residents_override=["cat", "axolotl"],
        min_rounds=1,
        max_rounds=1,
        no_embed=True,
        caller=ep2_caller,
        worldbuilding=wb,
        story_dir=story,
        out_dir=tmp_path / "ep002",
        verbose=False,
    )

    assert ep2_data["episode"] == 2
    # Cat's Episode-2 system prompt picked up state/cat.md (story_arc, verbatim journal, lingering pulls), emboldened condition, and new Axolotl relationship!
    cat_sys2 = ep2_system_prompts["cat.opening"]
    assert "### Earlier in your story" not in cat_sys2
    assert "CAT_PRIVATE_JOURNAL_SECRET: I met a pale gilled creature" in cat_sys2
    assert "seek quiet moments to meet unfamiliar lake creatures" not in cat_sys2  # a one-episode trait is not added (plan §4.7)
    assert "**Carrying with you:**" in cat_sys2 and "emboldened:" not in cat_sys2   # what it does, never its bare name
    assert "**The Axolotl.**" in cat_sys2

    # Axolotl's Episode-2 system prompt picked up place-specific `uneasy` at The Dock!
    ax_sys2 = ep2_system_prompts["axolotl.opening"]
    assert "Something about The Dock still sits wrong with you" in ax_sys2
    assert "keeping your composure at The Dock" in ax_sys2

    # Narrator Exchange mediation picked up learned `ways` and the easier target of two who know each other
    ex_med_prompt = ep2_prompts["narrator.exchange.ex1.b1"]
    assert "offer an unhurried slow blink" in ex_med_prompt
    assert "**How it reaches them:**" in ex_med_prompt and "d20(" not in ex_med_prompt   # told how, never how the dice fell

    # RAG memory recall also picked up Cat's Episode 1 dock journal during Episode 2!
    assert "CAT_PRIVATE_JOURNAL_SECRET" in ep2_prompts["cat.round1"]


def test_numbered_revision_rejects_duplicate_survivor():
    initial = ["First entry", "Shyness or vulnerability", "A familiar shape"]
    adjustments = []
    result, counts = vchron.apply_numbered_edits(
        initial, revise=[{"replace": [2], "text": "  a   FAMILIAR shape  "}],
        label="traits", soft_adjustments=adjustments,
    )
    assert result == initial
    assert counts["revised"] == 0
    assert "duplicates item(s) [3]" in adjustments[0]
    # A merge may reproduce a targeted entry; only surviving entries conflict.
    result, counts = vchron.apply_numbered_edits(
        initial, revise=[{"replace": [2, 3], "text": "A familiar shape"}],
        label="traits", soft_adjustments=[],
    )
    assert result == ["First entry", "A familiar shape"]
    assert counts["revised"] == 1


def test_numbered_revise_merge_fade_and_soft_consolidation_without_truncation(tmp_path):
    wb, story = _copy_world_sandbox(tmp_path)
    soft_adj: list[str] = []

    # 1. Test single-item revise (`[2]`), multi-item merge (`[1, 4]`), fade (`[3]`), and append
    initial = [
        "First thread at The Porch.",
        "Second belief that will be updated in place.",
        "Third temporary mist trace that has faded.",
        "Fourth thread at The Porch overlapping with the first.",
    ]
    merged, counts = vchron.apply_numbered_edits(
        initial,
        append=["Fifth brand-new trace on The Dock."],
        revise=[
            {"replace": [2], "text": "Second belief deepened after a direct encounter."},
            {"replace": [1, 4], "text": "Combined Porch thread weaving first and fourth together."},
        ],
        fade=[3],
        allow_fade=True,
        label="test.list",
        soft_adjustments=soft_adj,
    )
    assert soft_adj == []
    assert counts == {"appended": 1, "revised": 2, "faded": 1}
    assert merged == [
        "Combined Porch thread weaving first and fourth together.",
        "Second belief deepened after a direct encounter.",
        "Fifth brand-new trace on The Dock.",
    ]

    # 2. Test soft consolidation cue above SOFT_WORLD_KNOWLEDGE (25) with ZERO hard Python truncation
    shared, chars = vctx.load_characters(wb)
    chars["axolotl"]["world"]["knowledge"] = [f"Knowledge item #{i} from lived experience." for i in range(1, 28)]
    p = vctx.assemble_context(
        "chronicler.resident",
        worldbuilding=wb,
        story_dir=story,
        resident_id="axolotl",
        characters_override=chars,
        chronicler_data={"episode": 4, "rounds": [], "journal": {}},
    )
    assert "27. Knowledge item #27 from lived experience." in p.verbatim
    assert "Consolidation cue: this list now holds 27 items, above its soft threshold of 25." in p.verbatim

    after_append, _ = vchron.apply_numbered_edits(
        chars["axolotl"]["world"]["knowledge"],
        append=["Knowledge item #28 added without cutting prior items."],
        revise=[],
        label="axolotl.world.knowledge",
        soft_adjustments=soft_adj,
    )
    assert len(after_append) == 28


def test_anglerfish_away_pending_deep_reply_and_map_growth(tmp_path):
    wb, story = _copy_world_sandbox(tmp_path)
    # Test 1: Adding "The Dock" to anglerfish.toml [world].known_places expands `places_for_anglerfish`
    shared, chars = vctx.load_characters(wb)
    chars["anglerfish"]["world"]["known_places"] = ["The Deep", "The Dock"]
    ang_p = vctx.assemble_context(
        "resident.system",
        worldbuilding=wb,
        story_dir=story,
        resident_id="anglerfish",
        characters_override=chars,
        mood="contemplative",
    )
    assert "The Dock" in ang_p.verbatim
    assert "**The Dock:**" not in ang_p.verbatim

    # Test 2: When Anglerfish is away and World Chronicler records `pending_reply_for_away_anglerfish`,
    # it writes `state/anglerfish.md` so Anglerfish receives it next time they play!
    ep_dir, div = _synthetic_episode_dir(tmp_path, wb)
    ep = json.loads((ep_dir / "episode.json").read_text(encoding="utf-8"))
    ep["active_residents"] = ["cat"]
    ep["away_residents"] = ["anglerfish", "axolotl", "jellyfish"]
    ep["opening_order"] = ["cat"]
    ep["residents"] = {"cat": ep["residents"]["cat"]}
    ep["rounds"][0]["exchanges"] = []
    (ep_dir / "episode.json").write_text(json.dumps(ep, ensure_ascii=False, indent=1), encoding="utf-8")

    def away_ang_caller(label: str, messages: list[dict], schema: dict) -> dict:
        if label.startswith("chronicler.resident."):
            return {
                "parsed": {
                    "story_arc": "You have begun keeping a quiet watch on The Dock.",
                    "lingering_pulls": [],
                    "emergent_traits": {"append": [], "revise": []},
                    "world_knowledge": {"append": [], "revise": []},
                    "relationship_updates": [],
                    "known_places_add": [],
                    "form_vocabulary": {"append": [], "revise": []},
                    "conditions_set": [],
                    "arc_proposals": [],
                },
                "raw": {},
                "seconds": 0.1,
            }
        if label == "chronicler.story":
            return {
                "parsed": {"episode_story": "Starlight answered the deep while the Anglerfish rested away in the lower dark."},
                "raw": {},
                "seconds": 0.1,
            }
        return {
            "parsed": {
                "world_arc": "Refracted rose bands sank slowly into the deep reeds.",
                "threads_and_traces": {
                    "append": ["Three rose-pink light rings sank slowly into the deep reeds and lingered there."],
                    "revise": [],
                    "fade": [],
                },
                "open_mysteries": {"append": [], "revise": []},
                "emerging_themes": {"append": [], "revise": []},
                "deep_signal_update": {
                    "active_signal_for_diviner": None,
                    "pending_reply_for_away_anglerfish": "While you were away in the lower dark, three slow rose-pink rings of starlight sank into the reeds where you pulsed before.",
                },
                "world_proposals": [],
            },
            "raw": {},
            "seconds": 0.1,
        }

    _stage_structured_maps(wb)
    vchron.run_chronicler(
        ep_dir=ep_dir,
        divination=div,
        worldbuilding=wb,
        story_dir=story,
        apply=True,
        no_embed=True,
        caller=_with_continuity(away_ang_caller),
        verbose=False,
    )

    ang_state = (story / "state" / "anglerfish.md").read_text(encoding="utf-8")
    assert "### Waiting for you in The Deep" in ang_state
    assert "three slow rose-pink rings of starlight" in ang_state
    ang_next_sys = vctx.assemble_context("resident.system", worldbuilding=wb, story_dir=story, resident_id="anglerfish")
    assert "three slow rose-pink rings of starlight" in ang_next_sys.verbatim


def test_personal_path_check_catches_json_escaped_windows_paths():
    import json as _json
    errors: list[str] = []
    vchron._check_story_dates("details", [_json.dumps({"note": "C:\\Users\\someone\\notes.txt"})], errors)
    assert errors and "personal path" in errors[0]


def test_resident_chronicler_context_omits_original_notices():
    item = {"episode": 1, "resident_episode_transcript": [{"notices": [{"source_text": "SECRET_ORIGINAL", "text": "TRANSLATED_NOTICE"}]}], "resident_happening_views": []}
    for pass_name in ("record", "growth"):
        prompt = vchron._resident_episode_context(item)
        assert "SECRET_ORIGINAL" not in prompt, pass_name
        assert "TRANSLATED_NOTICE" in prompt
    assert item['resident_episode_transcript'][0]['notices'][0]['source_text'] == 'SECRET_ORIGINAL'


def test_ledger_without_world_developing_notes_migrates_and_keeps_older_themes(tmp_path):
    """An older ledger has no world_developing_notes and may hold a theme citing fewer
    than three episodes; neither holds the episode, and a note can start."""
    from test_world_passes import empty_growth, scripted, source

    wb, story = _copy_world_sandbox(tmp_path)
    _stage_structured_maps(wb)
    ep_dir, div = _synthetic_episode_dir(tmp_path, wb)
    old_theme = {"text": "OLD_THEME glass and water.", "experiences": source(), "history": []}
    old = vchron.default_ledger()
    old["world_state"] = {"world_entries": [], "open_mysteries": [], "emerging_themes": [old_theme]}
    (story / "state").mkdir(parents=True, exist_ok=True)
    (story / "state" / "ledger.json").write_text(json.dumps(old), encoding="utf-8")
    loaded = vchron.load_ledger(story)
    assert loaded["world_state"]["world_developing_notes"] == []

    growth = empty_growth()
    growth["world_developing_notes"]["start"] = [{"text": "Reeds leaned shoreward.", "experiences_append": source()}]
    seen = {}
    summary = vchron.run_chronicler(ep_dir=ep_dir, divination=div, worldbuilding=wb, story_dir=story, apply=True,
                                    no_embed=True, caller=scripted(growth=growth, seen=seen), verbose=False)
    assert summary["mode"] == "applied" and summary["validation"]["passed"]
    assert "1. OLD_THEME glass and water." in seen["chronicler.growth.world"][0]["content"]
    ws = json.loads((story / "state" / "ledger.json").read_text(encoding="utf-8"))["world_state"]
    assert ws["emerging_themes"] == [old_theme]
    assert ws["world_developing_notes"] == [{"id": "wnote-001", "status": "active", "text": "Reeds leaned shoreward.",
                                             "experiences": source()}]


def test_happening_kinds_are_stored_in_the_world_record_and_reach_only_the_diviner(tmp_path):
    """D1a: the Diviner's `kind` for each happening is kept in the world episode record, stays out
    of every Chronicler prompt and the digest text, and comes back in the next Diviner's input."""
    wb, story = _copy_world_sandbox(tmp_path)
    ep_dir, div = _synthetic_episode_dir(tmp_path, wb)
    kinds = ["KIND_ONE_D1A", "KIND_TWO_D1A"]
    for happening, kind in zip(div["happenings"], kinds):
        happening["kind"] = f"  {kind} "
    (ep_dir / "divination.json").write_text(json.dumps(div), encoding="utf-8")

    def quiet_caller(label: str, messages: list[dict], schema: dict) -> dict:
        assert "_D1A" not in "\n".join(m["content"] for m in messages), label
        if label == "chronicler.story":
            return {"parsed": {"episode_story": "Quiet evening by the dark lake."}, "raw": {}, "seconds": 0.1}
        if label.startswith("chronicler.resident."):
            return {"parsed": {"story_arc": "A quiet evening.", "lingering_pulls": [], "emergent_traits": {"append": [], "revise": []},
                               "world_knowledge": {"append": [], "revise": []}, "relationship_updates": [], "known_places_add": [],
                               "form_vocabulary": {"append": [], "revise": []}, "conditions_set": [], "arc_proposals": []},
                    "raw": {}, "seconds": 0.1}
        return {"parsed": {"world_arc": "The lake rests quietly.", "threads_and_traces": {"append": [], "revise": [], "fade": []},
                           "open_mysteries": {"append": [], "revise": []}, "emerging_themes": {"append": [], "revise": []},
                           "deep_signal_update": {"active_signal_for_diviner": None, "pending_reply_for_away_anglerfish": None},
                           "world_proposals": []}, "raw": {}, "seconds": 0.1}

    _stage_structured_maps(wb)
    summary = vchron.run_chronicler(ep_dir=ep_dir, divination=div, worldbuilding=wb, story_dir=story, apply=True,
                                    no_embed=True, caller=_with_continuity(quiet_caller), verbose=False)
    assert summary["mode"] == "applied"
    record = vchron.load_ledger(story)["continuity"]["world"]["episodes"][-1]
    stored = record["details"]["divination"]["happenings"]
    assert [(h["name"], h.get("kind")) for h in stored] == [(h["name"], k) for h, k in zip(div["happenings"], kinds)]
    assert "_D1A" not in record["text"]
    for path in (ep_dir / "chronicler").glob("*prompt*"):
        assert "_D1A" not in path.read_text(encoding="utf-8"), path.name

    diviner = vd.assemble_diviner_system(story_dir=story, worldbuilding=wb, handle="the Human").verbatim
    labels = vctx.load_block_text()["diviner_story"]
    assert labels["recent_kinds_intro"] + "\n- Episode 1: KIND_ONE_D1A; KIND_TWO_D1A" in diviner
    for name in ("resident.opening", "narrator.system"):
        kwargs = {"resident_id": "cat", "eligible_places": ["The Study"]} if name == "resident.opening" else {"active_residents": ["cat"]}
        assert "_D1A" not in vctx.assemble_context(name, worldbuilding=wb, story_dir=story, divination=div, **kwargs).verbatim


def test_keep_happening_kinds_skips_older_divinations_and_mismatched_names():
    details = {"divination": {"happenings": [{"name": "A"}, {"name": "B"}]}}
    assert vchron._keep_happening_kinds(details, {"happenings": [{"name": "A"}, {"name": "B", "kind": ""}]}) == {
        "divination": {"happenings": [{"name": "A"}, {"name": "B"}]}}
    kept = vchron._keep_happening_kinds(details, {"happenings": [{"name": "A", "kind": "tender"}, {"name": "Z", "kind": "eerie"}]})
    assert kept["divination"]["happenings"] == [{"name": "A", "kind": "tender"}, {"name": "B"}]
    with pytest.raises(RuntimeError, match="date or clock time"):
        vchron._keep_happening_kinds({"divination": {"happenings": [{"name": "A"}]}},
                                     {"happenings": [{"name": "A", "kind": "at 14:30"}]})


def test_a_record_keeper_is_given_each_passage_once():
    recap = "# This episode so far\n\n## Your opening\nThe sill is cool.\n\n"
    turns = [{"turn_id": "opening", "input": "## Your opening\nThe sill is cool.\n\n"},
             {"turn_id": "round-1", "input": recap + "# Happening now\nA murmur.\n\n# Write the moment\nWrite it.\n"},
             {"turn_id": "round-2", "input": recap + "## Turn 1\nA murmur came.\n\n# Happening now\nA pulse.\n\n# Write the moment\nWrite it.\n"},
             {"turn_id": "round-2-outcome"}]
    out = vchron._each_passage_once(turns)
    given = "".join(t.get("input", "") for t in out)
    for passage in ("The sill is cool.", "A murmur.\n", "A murmur came.", "A pulse.", "Write it."):
        assert given.count(passage) == 1, passage
    assert out[3] == {"turn_id": "round-2-outcome"} and turns[1]["input"].startswith(recap)
