"""Where the story folders are. All machinery should get its paths from here.

    python tools/config.py      # show the folders in use

Reads config.toml, then config.local.toml on top of it. Needs Python 3.11+.
"""
import os
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
FOLDERS = ("worldbuilding", "story", "episodes")
FALLBACK_STORY_ROOTS = ("../venusian-currents",)
PERSPECTIVE_MODES = frozenset(("multinatural", "situated_knowledge"))


def validate_perspective_mode(mode: str) -> str:
    if not isinstance(mode, str) or mode not in PERSPECTIVE_MODES:
        raise ValueError(f"Invalid perspective_mode {mode!r}; expected multinatural or situated_knowledge")
    return mode


def perspective_mode() -> str:
    return validate_perspective_mode(_merged_section("story").get("perspective_mode", "multinatural"))


def _merged_section(section: str) -> dict:
    """Read a table from config.toml, overlaid with config.local.toml if present."""
    settings = {}
    for name in ("config.toml", "config.local.toml"):
        path = REPO / name
        if path.exists():
            with path.open("rb") as file:
                settings.update(tomllib.load(file).get(section, {}))
    return settings


def story_paths():
    """Return {"root": Path, "worldbuilding": Path, "story": Path, "episodes": Path}."""
    settings = _merged_section("story")
    root = (REPO / Path(settings["root"]).expanduser()).resolve()
    if not root.exists():
        local_story = {}
        local_path = REPO / "config.local.toml"
        if local_path.exists():
            with local_path.open("rb") as file:
                local_story = tomllib.load(file).get("story", {})
        if "root" not in local_story:
            for candidate in FALLBACK_STORY_ROOTS:
                alt = (REPO / candidate).resolve()
                if alt.is_dir():
                    root = alt
                    break
    paths = {"root": root}
    for folder in FOLDERS:
        paths[folder] = (root / Path(settings[folder]).expanduser()).resolve()
    return paths


def embedding_settings() -> dict:
    """Return merged [embeddings] config with resolved cache_dir Path."""
    defaults = {
        "model": "nomic-embed-text",
        "url": "http://localhost:11434/api/embed",
        "num_gpu": 0,
        "min_score": 0.35,
        "slots_start": 3,
        "slots_step": 20,
        "slots_cap": 8,
        "chars_per_slot": 800,
        "cache_dir": "private/memory-cache",
    }
    settings = {**defaults, **_merged_section("embeddings")}
    for key in ("slots_start", "slots_step", "slots_cap", "chars_per_slot", "max_items", "max_chars"):
        value = settings.get(key)
        if key in settings and (not isinstance(value, int) or isinstance(value, bool) or value < 1):
            raise ValueError(f"[embeddings].{key} must be a positive integer")
    if settings["slots_cap"] < settings["slots_start"]:
        raise ValueError("[embeddings].slots_cap must be at least slots_start")
    settings["cache_dir"] = (REPO / Path(settings["cache_dir"])).resolve()
    return settings


def memory_settings() -> dict:
    """Return merged [memory] config: how a turn recalls earlier nights."""
    return {"mode": "search", "recent_count": 3, **_merged_section("memory")}


def narrator_settings() -> dict:
    """Return merged [narrator] config."""
    settings = {"first_contact_sensing_only": False, **_merged_section("narrator")}
    if not isinstance(settings["first_contact_sensing_only"], bool):
        raise ValueError("[narrator].first_contact_sensing_only must be true or false")
    return settings


def turn_writing_settings() -> dict:
    """Whether openings and turns use director notes and a page of prose."""
    settings = {"on": False, **_merged_section("turn_writing")}
    if not isinstance(settings["on"], bool):
        raise ValueError("[turn_writing].on must be true or false")
    return settings


def wandering_settings() -> dict:
    """Merged [wandering] config: the rolled unnamed hint and how a place's body zone is read."""
    settings = {"hint_chance": 0.5, "underwater_reach": "deep_water", "open_water_reach": "lake_surface",
                **_merged_section("wandering")}
    chance = settings["hint_chance"]
    if isinstance(chance, bool) or not isinstance(chance, (int, float)) or not 0 <= chance <= 1:
        raise ValueError("[wandering].hint_chance must be a number from 0 to 1")
    for key in ("underwater_reach", "open_water_reach"):
        if not isinstance(settings[key], str) or not settings[key]:
            raise ValueError(f"[wandering].{key} must name a reach in places.toml [_reaches]")
    return settings


def elsewhere_settings() -> dict:
    """Merged [from_elsewhere] config: how often a resident who is alone catches something from elsewhere, and what."""
    settings = {"chance_by_round": [0.25, 0.45, 0.40], "place_weight": 0.5,
                "friend_weight_by_closeness": [0.15, 0.25, 0.5, 0.75], "distance_factor": 0.6,
                **_merged_section("from_elsewhere")}
    weights, chances = settings["friend_weight_by_closeness"], settings["chance_by_round"]
    if not isinstance(chances, list) or not chances:
        raise ValueError("[from_elsewhere].chance_by_round must list a number for each round")
    if not isinstance(weights, list) or len(weights) != 4:
        raise ValueError("[from_elsewhere].friend_weight_by_closeness must list four numbers, for closeness 0 to 3")
    numbers = {k: v for k, v in settings.items() if not isinstance(v, list)}
    numbers |= {f"{k} {i}": n for k, v in settings.items() if isinstance(v, list) for i, n in enumerate(v)}
    for key, value in numbers.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 1:
            raise ValueError(f"[from_elsewhere] {key} must be a number from 0 to 1")
    return settings


def continuity_settings() -> dict:
    """The shared recent-journal and Chronicler episode window, and the Chronicler's soft-guide escalation."""
    settings = {"recent_episodes": 3, "growth_verification_calls": 3, "max_inline_experiences": 3, "entry_age_long_ago_after": 10,
                "recent_kinds_episodes": 3, "consolidation_after_observations": 3, "place_knowledge_soft_cap": 15,
                "diviner_conflict_policy": "log_only", "narrator_conflict_policy": "log_only",
                **_merged_section("continuity")}
    for key, allowed in (("diviner_conflict_policy", ("log_only", "reconsider")), ("narrator_conflict_policy", ("log_only",))):
        if settings[key] not in allowed:
            raise ValueError(f"[continuity].{key} must be one of {', '.join(allowed)}")
    count = settings["recent_episodes"]
    if not isinstance(count, int) or isinstance(count, bool) or count < 1:
        raise ValueError("[continuity].recent_episodes must be a positive integer")
    inline = settings["max_inline_experiences"]
    if type(inline) is not int or inline < 0:
        raise ValueError("[continuity].max_inline_experiences must be a nonnegative integer")
    reviews = settings["growth_verification_calls"]
    if not isinstance(reviews, int) or isinstance(reviews, bool) or reviews < 1:
        raise ValueError("[continuity].growth_verification_calls must be a positive integer")
    long_ago = settings["entry_age_long_ago_after"]
    if not isinstance(long_ago, int) or isinstance(long_ago, bool) or long_ago < 1:
        raise ValueError("[continuity].entry_age_long_ago_after must be a positive integer")
    kinds = settings["recent_kinds_episodes"]
    if not isinstance(kinds, int) or isinstance(kinds, bool) or kinds < 1:
        raise ValueError("[continuity].recent_kinds_episodes must be a positive integer")
    escalate = settings["consolidation_after_observations"]
    if not isinstance(escalate, int) or isinstance(escalate, bool) or escalate < 1:
        raise ValueError("[continuity].consolidation_after_observations must be a positive integer")
    place_cap = settings["place_knowledge_soft_cap"]
    if type(place_cap) is not int or place_cap < 1:
        raise ValueError("[continuity].place_knowledge_soft_cap must be a positive integer")
    return settings


def diviner_settings() -> dict:
    """Merged [diviner] config (Pilot 7 A2, A5)."""
    settings = {"assign_currents_to_happenings": False, "novelty_recent_episodes": 5, **_merged_section("diviner")}
    if not isinstance(settings["assign_currents_to_happenings"], bool):
        raise ValueError("[diviner].assign_currents_to_happenings must be true or false")
    window = settings["novelty_recent_episodes"]
    if type(window) is not int or window < 0:
        raise ValueError("[diviner].novelty_recent_episodes must be a nonnegative integer")
    return settings


def place_details_settings() -> dict:
    """Merged [place_details] config: what play adds to a place."""
    settings = {"near_duplicate_check": False, **_merged_section("place_details")}
    if not isinstance(settings["near_duplicate_check"], bool):
        raise ValueError("[place_details].near_duplicate_check must be true or false")
    return settings


def links_settings() -> dict:
    """Merged [links] config: how saved records are linked and how much of a linked thing is shown."""
    settings = {"memories_shown": 4, "label_words": 12, "threads": {}, **_merged_section("links")}
    for name in ("memories_shown", "label_words"):
        if type(settings[name]) is not int or settings[name] < 1:
            raise ValueError(f"[links].{name} must be a whole number of 1 or more")
    return settings


def place_meeting_settings() -> dict:
    """Merged [place_meeting] config: how a place becomes what it is for one resident."""
    settings = {"from_episode": 1, "arrival_needs": 1, "event_needs": 1, "card_chance": 0.0, "narrator_reads": "manifests", "step_1_unnamed": False, "grammar_python": "", **_merged_section("place_meeting")}
    if settings["narrator_reads"] not in ("manifests", "whole", "what_it_has_become"):
        raise ValueError("[place_meeting].narrator_reads must be manifests, whole or what_it_has_become")
    if not isinstance(settings["step_1_unnamed"], bool):
        raise ValueError("[place_meeting].step_1_unnamed must be true or false")
    if type(settings["from_episode"]) is not int or settings["from_episode"] < 1:
        raise ValueError("[place_meeting].from_episode must be a whole number, 1 or more")
    for needs in ("arrival_needs", "event_needs"):
        if type(settings[needs]) is not int or not 1 <= settings[needs] <= 20:
            raise ValueError(f"[place_meeting].{needs} must be a whole number from 1 to 20")
    chance = settings["card_chance"]
    if type(chance) not in (int, float) or not 0 <= chance <= 1:
        raise ValueError("[place_meeting].card_chance must be between 0 and 1")
    return settings


PHENOMENON_FADE_ENV = "VENUS_PHENOMENON_FADE"


def world_entries_settings() -> dict:
    """Merged [world_entries] config (G6). ``VENUS_PHENOMENON_FADE`` overrides the
    phenomenon fade span for one run, so replays can compare spans from one commit."""
    settings = {
        "phenomenon_fade_after_unseen": 2,
        "near_duplicate_same_place_threshold": 0.80,
        "near_duplicate_different_place_threshold": 0.88,
        "near_duplicate_note_threshold": 0.75,
        "returning_thread_match_threshold": 0.75,
        **_merged_section("world_entries"),
    }
    override = os.environ.get(PHENOMENON_FADE_ENV)
    if override is not None and override.strip():
        try:
            settings["phenomenon_fade_after_unseen"] = int(override)
        except ValueError:
            raise ValueError(f"{PHENOMENON_FADE_ENV} must be a positive integer, not {override!r}") from None
    span = settings["phenomenon_fade_after_unseen"]
    if not isinstance(span, int) or isinstance(span, bool) or span < 1:
        raise ValueError("[world_entries].phenomenon_fade_after_unseen must be a positive integer")
    for key in ("near_duplicate_same_place_threshold", "near_duplicate_different_place_threshold",
                "near_duplicate_note_threshold", "returning_thread_match_threshold"):
        value = settings[key]
        if type(value) not in (int, float) or not 0 < value <= 1:
            raise ValueError(f"[world_entries].{key} must be greater than 0 and at most 1")
    note, same, different = (settings[f"near_duplicate_{key}_threshold"] for key in ("note", "same_place", "different_place"))
    if not note < same <= different:
        raise ValueError("[world_entries] needs near_duplicate_note_threshold below near_duplicate_same_place_threshold, "
                         "and that at most near_duplicate_different_place_threshold")
    return settings


def storyteller_settings() -> dict:
    """Merged [storyteller] config: who tells the story, when, and the limits of its passes."""
    settings = {"start_at_episode": 3, "min_untold": 2, "core_residents": [],
                "coda_enabled": True, "coda_residents": [], "coda_uses_up_night": True,
                "polish_pass": True, "echo_pass": True, "image_cuts": True, "paragraph_pass": True, "recent_ledger_installments": 4, "max_lookup_rounds": 2,
                "max_quote_edit_ratio": 0.20, **_merged_section("storyteller")}
    for key in ("coda_enabled", "coda_uses_up_night", "polish_pass", "echo_pass", "image_cuts", "paragraph_pass"):
        if not isinstance(settings[key], bool):
            raise ValueError(f"[storyteller].{key} must be true or false")
    for key, least in (("start_at_episode", 1), ("min_untold", 1), ("recent_ledger_installments", 0), ("max_lookup_rounds", 0)):
        if type(settings[key]) is not int or settings[key] < least:
            raise ValueError(f"[storyteller].{key} must be a whole number of at least {least}")
    for key in ("core_residents", "coda_residents"):
        names = settings[key]
        if not isinstance(names, list) or not all(isinstance(n, str) and n for n in names) or len(set(names)) != len(names):
            raise ValueError(f"[storyteller].{key} must list resident ids, each once")
    ratio = settings["max_quote_edit_ratio"]
    if type(ratio) not in (int, float) or not 0 <= ratio <= 1:
        raise ValueError("[storyteller].max_quote_edit_ratio must be a number from 0 to 1")
    return settings


if __name__ == "__main__":
    for key, path in story_paths().items():
        print(f"{key:14}{path}{'' if path.is_dir() else '  (missing)'}")
