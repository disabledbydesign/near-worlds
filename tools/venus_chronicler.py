"""Piece 5: The Chronicler — subjective resident growth, world continuity, and rule checks.

Runs after an episode completes (`episode.json` + `memory-records.jsonl`):
  1. Per-Resident Chronicler (`chronicler.resident`, 1 sealed call per active resident):
     Reads strictly that resident's sheet, prior standing state, lived round/exchange perceptions,
     and private journal—never other residents' private journals or missed happenings.
     Proposes updates to `world/story/state/<char>.md`, `<char>.toml`, and cross-episode conditions.
  2. World Chroniclers (two sequential passes, `tools/venus_world_passes.py`):
     `chronicler.record.world` tends `world_entries`; then `chronicler.growth.world` reads its
     staged entries and tends `open_mysteries`, its own `world_developing_notes` (kept in the ledger,
     never shown to another role), `emerging_themes`, the Anglerfish deep signal and
     report-only `world_proposals`. Both read the outward world only (never journals, notices or
     private readings). The world's episode history is a deterministic digest written by code.
  3. Deterministic Python Rule Checks:
     - Soft limit adjustments: first-meeting `closeness = 0`, subsequent `|Δcloseness| <= 1` in
       `[-2, +3]`, and list caps. An `emerging_themes` change must cite three or more distinct episodes.
     - Hard errors (1 automatic retry on malformed JSON/enum; otherwise holds the run and blocks
       `--apply` so `world/` is never touched): invalid JSON, leaked calendar dates/clock times,
       unknown character/place/condition slugs, or TOML round-trip mismatch.
     - Contained failures: a resident's record or growth call, or the world growth pass (Pass 2),
       whose reply is still invalid after its retry has only its own changes dropped; the episode
       applies and the drop is listed under `contained_failures` (summary, validation, transcript).
       Finer containment (tools/venus_reply_parts.py): a resident growth or Pass 2 reply drops only
       the parts its errors name, with what depends on them, when the rest passes the full check
       ("partly contained", one row per dropped part); otherwise the whole reply, as before.
       A failed world record pass (Pass 1) and structural failures (preview, connection) still hold.
       Every contained or held call failure writes `<stem>-failure.md` (tools/venus_failure_dossier.py).
     - Escalation consolidation (G11, tools/venus_consolidation.py): a resident sheet list
       (`world.knowledge`, `emergent_traits`, a relationship's `ways`) that the cap monitor saw above its
       soft guide without a reduction for `[continuity] consolidation_after_observations` active
       observations gets one separate call that folds overlapping entries; every earlier wording stays in
       the resident's `growth_history`. A failed call is contained like a growth call.
  4. Rehearsal by default (`private/night/episode/<run>/chronicler/`); `--apply` snapshots `before/`
     in `world/story/archive/episode-NNN/`, commits & CPU-embeds `world/story/memories/episode-NNN.jsonl`,
     writes `world/story/state/*` and `world/worldbuilding/characters/*.toml`, and refreshes
     `EPISODE-TRANSCRIPT.md`.

Usage (from machinery/):
    python tools/venus_chronicler.py --episode-dir ep001-2026-11-29_20261209-104607
    python tools/venus_chronicler.py --episode-dir ep001-2026-11-29_20261209-104607 --dry-run
    python tools/venus_chronicler.py --episode-dir ep001-2026-11-29_20261209-104607 --apply
"""
from __future__ import annotations

import argparse
import copy
import difflib
import json
import os
import re
import shutil
import sys
import tomllib
import urllib.error
from pathlib import Path
from typing import Any, Callable, Iterable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import venus_cast as vcast  # noqa: E402
import config  # noqa: E402
import venus_dice as vdice
import venus_carry as vcarry
import venus_context as vctx  # noqa: E402
from venus_continuity import recent_history, apply_history_edits, observe_soft_cap, recent_resident_journals, render_recent_journals  # noqa: E402
from venus_cap_monitor import track_caps  # noqa: E402
import venus_currents as vc  # noqa: E402
import venus_diviner as vd  # noqa: E402
import venus_memory as vm  # noqa: E402
import venus_navigation as navigation  # noqa: E402
import venus_resident_map as vrmap  # noqa: E402
import venus_mysteries as vmys  # noqa: E402
import venus_taken_up as tu  # noqa: E402
import venus_growth_contract as vgrowth  # noqa: E402
import venus_developing_notes as vnotes  # noqa: E402
import venus_chronicler_drafts as vdrafts  # noqa: E402
import venus_failure_dossier as vdossier  # noqa: E402
import venus_consolidation as vconsol  # noqa: E402
import venus_night as vn  # noqa: E402
import venus_links as vlinks  # noqa: E402
import venus_meeting as vmeet  # noqa: E402
import venus_places as vplaces  # noqa: E402
import venus_reach as vreach  # noqa: E402
import venus_relationships as vrel  # noqa: E402
import venus_sheets  # noqa: E402
import venus_reply_parts as vparts  # noqa: E402
import venus_world_passes as vworld  # noqa: E402
from venus_world_entries import (active_world_entries, apply_code_fades, apply_world_entries_ops, entry_age_nights,
    render_anchor_vocabulary, render_numbered_world_entries,
    validate_world_entries_reply as _validate_world_entries_reply)  # noqa: E402

REPO = config.REPO
EPISODE_OUTPUT = REPO / "private" / "night" / "episode"


def cross_episode_conditions() -> list[str]:
    """Conditions the growth Chronicler may set across episodes: `set_by` includes "growth" in
    prompts/conditions.toml. Today none: conditions keep one owner, the narrator, which carries
    them across episodes with `future_episodes`. The route stays in code, unused."""
    return vctx.condition_names_set_by("growth")


WORLD_PROPOSAL_KINDS = vworld.PROPOSAL_KINDS

# Soft consolidation thresholds (prompted in Chronicler dossiers; never hard-truncated by Python)
SOFT_WORLD_KNOWLEDGE = 25
SOFT_FORM_VOCABULARY = 25
SOFT_WAYS = 15
SOFT_EMERGENT_TRAITS = 15
SOFT_WORLD_ENTRIES = vworld.SOFT_WORLD_ENTRIES
SOFT_OPEN_MYSTERIES = vworld.SOFT_OPEN_MYSTERIES
SOFT_EMERGING_THEMES = vworld.SOFT_EMERGING_THEMES

# Short-term lifespans & rolling windows
MAX_LINGERING_PULLS = 4
SOFT_HISTORY_ARC = 15
MAX_CONDITION_EPISODES = 2

DATE_OR_TIME_RE = re.compile(
    r"\b20\d\d\b|\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}:\d{2}\b|\b\d{1,2}\s?(?:am|pm)\b",
    re.IGNORECASE,
)

ModelCaller = Callable[[str, list[dict], dict], dict]


def render_world_entries_prose(entries: list[dict], places: dict, *,
                               audience: str = "diviner",
                               active_places: Iterable[str] = (),
                               resident_places: dict[str, str] | None = None,
                               resident_names: dict[str, str] | None = None,
                               ctx: dict | None = None,
                               world_episodes: list[dict] | None = None,
                               compact: bool = False) -> str:
    """Render active world entries, selecting scene-relevant anchors for a narrator.

    With `world_episodes` (the ledger's ordered world episode list), each entry
    carries how long ago it was last seen (G2), from its newest `experiences`
    episode; entries whose episodes can't be placed carry no age.
    """
    if audience not in {"diviner", "narrator"}:
        raise ValueError("audience must be diviner or narrator")
    resident_places = resident_places or {}
    resident_names = resident_names or {}
    ctx = ctx if ctx is not None else {"block_text": vctx.load_block_text(), "block_text_used": set()}
    active = set(active_places)
    lines = []
    for entry in active_world_entries(entries):
        anchors = entry.get("where") or []
        matches, _ = vreach.expand_anchors(anchors, places, resident_places)
        relevant = [m for m in matches if m["place"] in active]
        if audience == "narrator" and not relevant:
            continue
        locations = []
        for anchor in anchors:
            kind, ident = anchor.get("type"), anchor.get("id")
            if kind == "place":
                locations.append(ident)
            elif kind == "reach":
                locations.append(str(places.get("_reaches", {}).get(ident, ident)))
            elif kind == "resident":
                locations.append(vctx._t(ctx, "world_entry_prose.carried", name=resident_names.get(ident, ident)))
            elif kind == "unknown":
                locations.append(vctx._t(ctx, "world_entry_prose.unresolved"))
        if audience == "narrator":
            for match in relevant:
                if "reach" in match:
                    locations.append(vctx._t(ctx, f"world_entry_prose.{match['quality']}", place=match["place"]))
        text = str(entry.get("text") or "").strip()
        if text:
            line = f"{text} ({'; '.join(locations)})" if locations else text
            if world_episodes is not None:
                line += world_entry_age_suffix(entry, world_episodes, ctx)
            lines.append("- " + " ".join(line.split()) if compact else line)
    return ("\n" if compact else "\n\n").join(lines)


def world_entry_age_suffix(entry: dict, world_episodes: list[dict], ctx: dict) -> str:
    """The `[world_entry_age]` suffix for one entry, or "" when its age is unknown."""
    nights = entry_age_nights(entry, world_episodes)
    if nights is None:
        return ""
    if nights > config.continuity_settings()["entry_age_long_ago_after"]:
        age = vctx._t(ctx, "world_entry_age.long_ago")
    elif nights == 1:
        age = vctx._t(ctx, "world_entry_age.last_night")
    else:
        age = vctx._t(ctx, "world_entry_age.nights_ago", n=nights)
    label = vctx._t(ctx, "world_entry_age.last_seen", age=age)
    return vctx._t(ctx, "world_entry_age.suffix", label=label)


def _recent_window() -> int:
    return config.continuity_settings()["recent_episodes"]


def _format_resident_record_job(template: str, name: str) -> str:
    return (template.replace("{name's}", name + "'s")
            .replace("{name}", name).replace("{Name}", name)
            .replace("{n+1}", str(_recent_window() + 1)).replace("{n}", str(_recent_window())))


def _recent_resident_journals(prior_ledger: dict, resident_id: str,
                              prior_journals: list[dict], current: dict | None) -> list[dict]:
    """Rebuild the configured window from this resident's archived verbatim journals."""
    return recent_resident_journals(prior_ledger, resident_id, limit=_recent_window(),
                                    current=current, prior_journals=prior_journals)


# ============================================================================
# Atomic I/O & Ledger Helpers (shared with venus_narrator.py)
# ============================================================================

def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def _write_json(path: Path, data: Any) -> None:
    _atomic_write_text(path, json.dumps(data, ensure_ascii=False, indent=1) + "\n")


def default_world_state() -> dict[str, Any]:
    return {
        "world_entries": [],
        "open_mysteries": [],
        "emerging_themes": [],
        # World Pass 2's own working threads: never rendered for the Diviner, narrator or residents.
        "world_developing_notes": [],
    }


def default_ledger() -> dict[str, Any]:
    return {
        "continuity_format": "stage2-v1",
        "schema_version": 2,
        "last_episode": 0,
        "active_deep_signal": None,
        "pending_deep_reply": None,
        "live_happenings": [],
        "last_returning_thread": None,
        tu.RECENT_KEY: [],
        "world_state": default_world_state(),
        "residents": {},
    }


def load_ledger(story_dir: Path) -> dict[str, Any]:
    path = Path(story_dir) / "state" / "ledger.json"
    if not path.exists():
        return default_ledger()
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("continuity_format") != "stage2-v1":
        raise RuntimeError("Legacy ledger lacks the Stage 2 continuity format marker (stage2-v1); preserve it and migrate explicitly before continuing.")
    base = default_ledger()
    base.update(data)
    ws = default_world_state()
    if isinstance(data.get("world_state"), dict):
        ws.update(data["world_state"])
    base["world_state"] = ws
    return base


def check_mode_change(story_dir: Path, *, confirm_mode_change: bool = False) -> str:
    mode = config.perspective_mode()
    records = ((load_ledger(story_dir).get("continuity") or {}).get("world") or {}).get("episodes") or []
    if records:
        previous = config.validate_perspective_mode(records[-1].get("perspective_mode"))
        if previous != mode:
            message = (f"Perspective mode changed from {previous} to {mode}. Prior history and consequences are kept; "
                       "the switch applies from the next episode on. An in-progress episode keeps its captured mode until completion. "
                       "Open multinatural continuing views carry forward as that resident's personal experience. "
                       "Use --confirm-mode-change to continue.")
            if not confirm_mode_change:
                raise RuntimeError(message)
            print(message)
    return mode


def next_episode_number(story_dir: Path) -> int:
    return int(load_ledger(story_dir).get("last_episode", 0)) + 1


def active_conditions_for_episode(
    story_dir: Path,
    resident_id: str,
    cond_defs: dict[str, dict] | None = None,
) -> list[dict[str, Any]]:
    """Return materialized cross-episode conditions (`episodes_left > 0`) for `resident_id`."""
    defs = cond_defs if cond_defs is not None else vctx.load_conditions()
    ledger = load_ledger(story_dir)
    res_entry = (ledger.get("residents") or {}).get(resident_id) or {}
    out: list[dict[str, Any]] = []
    for i, c in enumerate(res_entry.get("conditions") or []):
        remaining = int(c.get("future_episodes", c.get("episodes_left", 0)))
        if remaining <= 0:
            continue
        if c.get("frame"):
            item = dict(c)
        elif c.get("name") in defs:
            item = vctx.materialize_condition(defs, c["name"], place=c.get("place"), who=c.get("who"))
        else:
            raise RuntimeError(f"Cannot restore condition for {resident_id}: missing frame")
        item.update({"id": c.get("id") or f"condition-{resident_id}-legacy-{i+1}", "future_episodes": remaining, "_carried": True})
        out.append(item)
    return out


# ============================================================================
# Pure-Python Canonical TOML Serializer for <char>.toml
# ============================================================================

def _extract_toml_comments(original_text: str) -> dict[str, list[str]]:
    """Extract top header comments and preceding `#` comments for top-level tables (`[whereabouts]`, etc.)."""
    comments: dict[str, list[str]] = {"_header": []}
    pending: list[str] = []
    in_header = True
    for raw_line in original_text.splitlines():
        stripped = raw_line.strip()
        if in_header:
            if stripped.startswith("#"):
                comments["_header"].append(raw_line.rstrip())
                continue
            if stripped == "":
                continue
            in_header = False
        if stripped.startswith("#"):
            pending.append(raw_line.rstrip())
        elif stripped.startswith("[") and not stripped.startswith("[["):
            section_key = stripped.strip("[]").split(".")[0].strip()
            if pending and section_key not in comments:
                comments[section_key] = list(pending)
            pending = []
        elif stripped:
            pending = []
    return comments


def _toml_str(val: str) -> str:
    return json.dumps(str(val), ensure_ascii=False)


def _toml_num(val: int | float) -> str:
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, int):
        return str(val)
    return str(int(val)) if float(val).is_integer() else str(val)


def _toml_str_array(items: list[str], *, multiline: bool = False) -> str:
    if not items:
        return "[]"
    if not multiline:
        return "[" + ", ".join(_toml_str(x) for x in items) + "]"
    inner = "\n".join(f"  {_toml_str(x)}," for x in items)
    return f"[\n{inner}\n]"


def _bare_or_quoted_key(key: str) -> str:
    return key if re.fullmatch(r"[A-Za-z0-9_-]+", key) else _toml_str(key)


def _toml_value(value: Any) -> str:
    if isinstance(value, str):
        return _toml_str(value)
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return _toml_num(value)
    if isinstance(value, list):
        return "[" + ", ".join(_toml_value(item) for item in value) + "]"
    if isinstance(value, dict):
        return "{ " + ", ".join(f"{_bare_or_quoted_key(str(k))} = {_toml_value(v)}" for k, v in value.items() if v is not None) + " }"
    raise ValueError(f"Unsupported TOML value: {type(value).__name__}")


def dump_character_toml(data: dict[str, Any], shared: dict[str, Any], original_text: str = "") -> str:
    """Deterministically serialize `<char>.toml` preserving comments and verifying `tomllib.loads` equality."""
    comments = _extract_toml_comments(original_text) if original_text else {"_header": []}
    lines: list[str] = []
    if comments.get("_header"):
        lines.extend(comments["_header"])
        lines.append("")

    # 1. [stats.<stat>]
    stats_tbl = data.get("stats") or {}
    stat_order = list(shared.get("stats") or stats_tbl.keys())
    for s_name in stat_order:
        if s_name not in stats_tbl:
            continue
        st = stats_tbl[s_name]
        lines.append(f"[stats.{_bare_or_quoted_key(s_name)}]")
        lines.append(f"value = {_toml_num(st['value'])}")
        if "very_good_at" in st:
            lines.append(f"very_good_at = {_toml_str_array(st['very_good_at'])}")
        lines.append(f"good_at = {_toml_str_array(st.get('good_at', []))}")
        lines.append(f"poor_at = {_toml_str_array(st.get('poor_at', []))}")
        if "very_poor_at" in st:
            lines.append(f"very_poor_at = {_toml_str_array(st['very_poor_at'])}")
        lines.append("")

    # 2. [moods]
    if "moods" in data:
        if comments.get("moods"):
            lines.extend(comments["moods"])
        lines.append("[moods]")
        moods_tbl = data["moods"]
        board = list(shared.get("board") or moods_tbl.keys())
        seen_m: set[str] = set()
        for m in [*board, *moods_tbl.keys()]:
            if m in moods_tbl and m not in seen_m:
                lines.append(f"{_bare_or_quoted_key(m)} = {_toml_num(moods_tbl[m])}")
                seen_m.add(m)
        lines.append("")

    # 2b. [mood_tells] (optional: the resident's own body tell for each mood, kept as written)
    if "mood_tells" in data:
        if comments.get("mood_tells"):
            lines.extend(comments["mood_tells"])
        lines.append("[mood_tells]")
        tells_tbl = data["mood_tells"]
        board = list(shared.get("board") or tells_tbl.keys())
        for m in dict.fromkeys([*[b for b in board if b in tells_tbl], *tells_tbl.keys()]):
            lines.append(f"{_bare_or_quoted_key(m)} = {_toml_value(tells_tbl[m])}")
        lines.append("")

    # 3. [whereabouts] (supporting cast only)
    if "whereabouts" in data:
        if comments.get("whereabouts"):
            lines.extend(comments["whereabouts"])
        lines.append("[whereabouts]")
        for pl, weight in data["whereabouts"].items():
            lines.append(f"{_toml_str(pl)} = {_toml_num(weight)}")
        lines.append("")

    # 4. [relationships.<other>]
    rels_tbl = data.get("relationships") or {}
    if rels_tbl:
        if comments.get("relationships"):
            lines.extend(comments["relationships"])
        for other, rel in rels_tbl.items():
            lines.append(f"[relationships.{_bare_or_quoted_key(other)}]")
            if "group" in rel and rel["group"]:
                lines.append(f"group = {_toml_str(rel['group'])}")
            lines.append(f"regard = {_toml_str(rel.get('regard', ''))}")
            ways_list = rel.get("ways") or []
            lines.append(f"ways = {_toml_str_array(ways_list, multiline=bool(ways_list))}")
            lines.append(f"closeness = {_toml_num(int(rel.get('closeness', 0)))}")
            lines.append("")

    # 5. [personality]
    if "personality" in data:
        if comments.get("personality"):
            lines.extend(comments["personality"])
        pers = data["personality"]
        lines.append("[personality]")
        if "voice" in pers:
            lines.append(f"voice = {_toml_str(pers['voice'])}")
        if "temperament" in pers:
            lines.append(f"temperament = {_toml_str_array(pers['temperament'], multiline=bool(pers['temperament']))}")
        em = pers.get("emergent_traits", [])
        lines.append(f"emergent_traits = {_toml_str_array(em, multiline=bool(em))}")
        lines.append("")

    # 6. [body]
    if "body" in data:
        if comments.get("body"):
            lines.extend(comments["body"])
        body = data["body"]
        lines.append("[body]")
        for v_key in venus_sheets.BODY_LINES:
            if v_key in body:
                lines.append(f"{v_key} = {_toml_str(body[v_key])}")
        for v_key in ("physical_vocabulary", "form_vocabulary"):
            if v_key in body:
                lines.append(f"{v_key} = {_toml_str_array(body[v_key], multiline=bool(body[v_key]))}")
        lines.append("")

    # 7. [world]
    if "world" in data:
        if comments.get("world"):
            lines.extend(comments["world"])
        w_tbl = data["world"]
        lines.append("[world]")
        if "known_places" in w_tbl:
            lines.append(f"known_places = {_toml_value(w_tbl['known_places'])}")
        if "knowledge" in w_tbl:
            lines.append(f"knowledge = {_toml_str_array(w_tbl['knowledge'], multiline=bool(w_tbl['knowledge']))}")
        lines.append("")

    # 8. The optional settings (venus_sheets.py), carried whole: the Chronicler does not edit them.
    for table in venus_sheets.TABLES:
        if table in data:
            lines.extend(comments.get(table) or [])
            lines.append(f"[{table}]")
            for key, value in data[table].items():
                rows = isinstance(value, list) and value
                lines.append(f"{_bare_or_quoted_key(key)} = " + ("[\n" + "\n".join(f"  {_toml_value(x)}," for x in value) + "\n]" if rows else _toml_value(value)))
            lines.append("")

    rendered = "\n".join(lines).rstrip() + "\n"
    parsed_back = tomllib.loads(rendered)
    if parsed_back != data:
        raise ValueError("TOML round-trip verification failed: serialized data did not match input dictionary")
    return rendered


# ============================================================================
# Ollama Schemas for chronicler.resident and the Storyteller (world pass schemas: venus_world_passes.py)
# ============================================================================

def _revise_item_schema() -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            "replace": {"type": "array", "items": {"type": "integer"}},
            "text": {"type": "string"},
        },
        "required": ["replace", "text"],
    }


def _numbered_edit_schema(*, allow_fade: bool = False, disabled: bool = False) -> dict[str, Any]:
    if disabled:
        props: dict[str, Any] = {
            "append": {"type": "array", "maxItems": 0},
            "revise": {"type": "array", "maxItems": 0},
        }
    else:
        props = {
            "append": {"type": "array", "items": {"type": "string"}},
            "revise": {"type": "array", "items": _revise_item_schema()},
        }
    req = ["append", "revise"]
    if allow_fade:
        props["fade"] = (
            {"type": "array", "maxItems": 0}
            if disabled
            else {"type": "array", "items": {"type": "integer"}}
        )
        req.append("fade")
    return {"type": "object", "properties": props, "required": req}


def resident_chronicler_schema(
    *,
    resident_id: str,
    eligible_relationship_targets: list[str],
    valid_places: list[str],
    addable_places: list[str],
    has_scrolling_journal: bool = True,
) -> dict[str, Any]:
    growth_conditions = cross_episode_conditions()
    if eligible_relationship_targets:
        rel_prop: dict[str, Any] = {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "who": {"type": "string", "enum": list(eligible_relationship_targets)},
                    "regard": {"type": "string"},
                    "ways_append": {"type": "array", "items": {"type": "string"}},
                    "ways_revise": {"type": "array", "items": _revise_item_schema()},
                    "closeness_delta": {"type": "integer", "enum": [-1, 0, 1]},
                },
                "required": ["who", "regard", "ways_append", "ways_revise", "closeness_delta"],
            },
        }
    else:
        rel_prop = {"type": "array", "maxItems": 0}

    if addable_places:
        places_add_prop: dict[str, Any] = {
            "type": "array",
            "items": {"type": "string", "enum": list(addable_places)},
        }
    else:
        places_add_prop = {"type": "array", "maxItems": 0}

    return {
        "type": "object",
        "properties": {
            "story_arc": {"type": "string"} if has_scrolling_journal else {"type": "null"},
            "emergent_traits": _numbered_edit_schema(),
            "world_knowledge": _numbered_edit_schema(),
            "relationship_updates": rel_prop,
            "known_places_add": places_add_prop,
            "form_vocabulary": _numbered_edit_schema(disabled=not vcast.takes_shapes(resident_id)),
            "conditions_set": {
                "type": "array",
                **({} if growth_conditions else {"maxItems": 0}),
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string", "enum": growth_conditions or [""]},
                        "place": {"type": ["string", "null"], "enum": list(valid_places) + [None]},
                        "episodes": {"type": "integer", "enum": [1, 2]},
                        "reason": {"type": "string"},
                    },
                    "required": ["name", "place", "episodes", "reason"],
                },
            },
        },
        "required": [
            "story_arc",
            "emergent_traits",
            "world_knowledge",
            "relationship_updates",
            "known_places_add",
            "form_vocabulary",
            "conditions_set",
        ],
    }


def story_chronicler_schema() -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            "episode_story": {"type": "string"},
        },
        "required": ["episode_story"],
    }


def continuity_record_schema(*, include_episode_record: bool = True) -> dict[str, Any]:
    item = {"type": "object", "properties": {
        "text": {"type": "string"},
        "evidence": {"type": "array", "items": {"type": "string"}},
    }, "required": ["text", "evidence"]}
    revision = copy.deepcopy(item)
    revision["properties"]["replace"] = {"type": "array", "items": {"type": "integer"}}
    revision["required"].append("replace")
    properties = {
        "arc": {"type": "object", "properties": {
            "append": {"type": "array", "items": item},
            "revise": {"type": "array", "items": revision},
        }, "required": ["append", "revise"]},
        "lookup_episodes": {"type": "array", "items": {"type": "string"}},
    }
    if include_episode_record:
        properties = {"episode_record": {"type": "string"}, **properties}
    # Resident lookup rounds stage incremental changes. The world Chronicler
    # retains its existing independent contract.
    result = {"type": "object", "properties": properties, "required": ["lookup_episodes"]}
    if not include_episode_record:
        result["required"] = ["arc", "lookup_episodes"]
        result["properties"]["withdraw_staged_changes"] = {"type": "array", "items": {"type": "string"}, "uniqueItems": True}
        result["additionalProperties"] = False
    return result


def _replace_chronicler_job(prompt: str, job: str) -> str:
    """Replace only the role job, retaining the visibility-filtered assembled context."""
    start = prompt.index("## Your part:")
    end_phrase = "Write in English. Return only valid JSON matching the schema."
    end = prompt.index(end_phrase, start) + len(end_phrase)
    return prompt[:start] + "## Your part\n\n" + job.strip() + prompt[end:]


def _resident_record_prompt(assembled: vctx.AssembledPrompt, job: str, journal: dict[str, Any]) -> str:
    """Give the arc pass the current journal, without the full episode slice."""
    blocks = []
    for block in assembled.blocks:
        if block.block_id == "explain_character_sheets":
            continue
        body = block.text
        if block.block_id == "chronicler_resident_episode":
            body = "## This episode's private journal\n\n```json\n" + json.dumps(journal, ensure_ascii=False, indent=1) + "\n```"
        if block.block_id == "chronicler_resident_dossier":
            body = re.sub(r"(?ms)^### Current stats\s*\n.*?(?=^#{1,3} |\Z)", "", body)
        blocks.append(body)
    return _strip_recorded_history(_replace_chronicler_job("\n\n".join(blocks) + "\n", job), strip_journals=True)


def _resident_growth_prompt(assembled: vctx.AssembledPrompt, job: str, journal: dict[str, Any]) -> str:
    """Replace the synthesized episode block with this resident's journal only.

    The ordered actual inputs and responses are added separately. Keeping the
    synthesized block as well can expose a third party's unseen exchange beat.
    """
    blocks = []
    for block in assembled.blocks:
        body = block.text
        if block.block_id == "chronicler_resident_episode":
            body = "## This episode's private journal\n\n```json\n" + json.dumps(journal, ensure_ascii=False, indent=1) + "\n```"
        blocks.append(body)
    return _strip_recorded_history(_replace_chronicler_job("\n\n".join(blocks) + "\n", job))


def _strip_recorded_history(prompt: str, *, strip_journals: bool = False) -> str:
    """Avoid showing recent records and arc twice when adding numbered history."""
    headings = ["Earlier and unfolding history", "Recent episodes you lived", "Recent episodes in the world"]
    if strip_journals:
        headings.append("Your recent journals")
    for heading in headings:
        prompt = re.sub(r"(?ms)^### " + re.escape(heading) + r"\s*\n.*?(?=^#{1,3} |\Z)", "", prompt)
    return prompt


def _history_prompt(scope: dict[str, Any], episode: int, *, journals_only: bool = False) -> str:
    records = scope.get("episodes") or []
    recent = recent_history(records, limit=_recent_window())
    if journals_only:
        recent = [
            {"id": record["id"], "episode": record["episode"],
             "journal": (record.get("details") or {}).get("journal") or {"entry": record.get("text", "")}}
            for record in recent
        ]
    arc = scope.get("arc") or []
    numbered = [{"number": i, **entry} for i, entry in enumerate(arc, 1)]
    cue = ("\nThis arc is above its soft guide of 15 entries. If entries genuinely belong to the same evolving thread, "
           "weave them together with revise, keeping their history and evidence; nothing is cut automatically." if len(arc) > SOFT_HISTORY_ARC else "")
    return ("\n\n## Recent episode records\n" + json.dumps(recent, ensure_ascii=False, indent=1)
            + "\n\n## Historical arc (numbered; revise by number)\n" + json.dumps(numbered, ensure_ascii=False, indent=1)
            + cue
            + "\n\n## Available episode evidence IDs\n" + json.dumps([r['id'] for r in records] + [f'episode-{episode:03d}'])
            + "\nTo revisit earlier episode records, put their IDs in lookup_episodes. You may request more after reading them. "
              "When ready to return your final edits, use an empty list. The current episode is supplied above. "
              "Arc entries show their supporting episode IDs; cite only records available to this perspective.")


def _render_history(scope: dict[str, Any], *, resident: bool, include_recent: bool = True) -> str:
    lines = ["### Earlier and unfolding history", ""]
    for entry in scope.get("arc") or []:
        lines.extend([entry["text"], ""])
    if include_recent:
        lines.extend(["### Recent episodes you lived" if resident else "### Recent episodes in the world", ""])
        for record in recent_history(scope.get("episodes") or [], limit=_recent_window()):
            lines.extend([f"#### Episode {record['episode']}", "", record["text"], ""])
    return "\n".join(lines).strip() + "\n"


def _source_for_history(episode_slice: dict[str, Any], *, world: bool) -> dict[str, Any]:
    """Keep the permitted episode detail for later scoped lookups, without old state."""
    if not world:
        transcript = episode_slice.get("resident_episode_transcript")
        data = {"episode": episode_slice.get("episode"), "resident_id": episode_slice.get("resident_id"),
                "journal": copy.deepcopy(episode_slice.get("journal") or {})}
        data["resident_happening_views"] = copy.deepcopy(episode_slice.get("resident_happening_views") or [])
        if isinstance(transcript, list):
            data["resident_episode_transcript"] = copy.deepcopy(transcript)
        else:
            data["legacy_resident_episode"] = _legacy_resident_episode(episode_slice)
    else:
        data = copy.deepcopy(episode_slice)
    for key in list(data):
        if key.startswith("prior_") or key in ("scrolling_journal", "eligible_relationship_targets", "accessible_places"):
            data.pop(key, None)
    if world and isinstance(data.get("divination"), dict):
        # The raw weave can contain literal private current names; the in-world
        # strands and the Chronicler's own record carry its narrative meaning.
        data["divination"].pop("episode_weave", None)
        data["divination"].pop("tonights_weave", None)
    errors: list[str] = []
    _check_story_dates("episode history source", [json.dumps(data, ensure_ascii=False)], errors)
    if errors:
        raise RuntimeError("Episode history source cannot be safely saved: " + "; ".join(errors))
    return data


def _keep_happening_kinds(world_details: dict[str, Any], divination: dict[str, Any]) -> dict[str, Any]:
    """Store each happening's Diviner `kind` (D1a) in the world episode record.

    Only the stored record carries it: the Chronicler slices and the digest text stay without it,
    and it is read back solely into the Diviner's own "Where the story stands". Happenings align
    by position because the world slice keeps the divination's order. A divination from before
    D1a has no `kind`, so nothing is added.
    """
    stored = (world_details.get("divination") or {}).get("happenings") or []
    for kept, original in zip(stored, divination.get("happenings") or []):
        kind = original.get("kind") if isinstance(original, dict) else None
        if isinstance(kind, str) and kind.strip() and kept.get("name") == original.get("name", "Unnamed"):
            kept["kind"] = kind.strip()
        if kept.get("name") == original.get("name", "Unnamed"):
            for key in ("carried_from", "returning_thread"):
                if original.get(key):
                    kept[key] = copy.deepcopy(original[key])
    # The Diviner's rolled tempers and motions (Pilot 7 A3) are read back from here for their cooldown.
    if isinstance(divination.get("rolled_cues"), dict) and isinstance(world_details.get("divination"), dict):
        world_details["divination"]["rolled_cues"] = copy.deepcopy(divination["rolled_cues"])
    errors: list[str] = []
    _check_story_dates("happening kind", [h.get("kind") for h in stored if h.get("kind")], errors)
    if errors:
        raise RuntimeError("Episode history source cannot be safely saved: " + "; ".join(errors))
    return world_details


def _growth_schema(schema: dict[str, Any], *, resident: bool = False) -> dict[str, Any]:
    schema = copy.deepcopy(schema)
    if resident:
        schema["properties"].pop("conditions_set", None)
        schema["required"].remove("conditions_set")
        schema["properties"].pop("story_arc", None)
        schema["required"].remove("story_arc")
        schema["properties"].pop("known_places_add", None)
        schema["required"].remove("known_places_add")
        schema["properties"]["known_places"] = vrmap.edit_schema()
        schema["required"].append("known_places")
        schema["properties"]["lookup_map_history"] = {"type": "array", "items": {"type": "object", "properties": {"id": {"type": "string"}, "offset": {"type": "integer", "minimum": 0}}, "required": ["id", "offset"]}}
        schema["required"].append("lookup_map_history")
        rel_old = schema["properties"]["relationship_updates"]
        targets = rel_old.get("items", {}).get("properties", {}).get("who", {}).get("enum", [])
        disabled = schema["properties"]["form_vocabulary"]["properties"]["append"].get("maxItems") == 0
        schema["properties"]["emergent_traits"] = vgrowth.numbered_schema(removable=True)
        schema["properties"]["world_knowledge"] = vgrowth.numbered_schema(removable=True)
        schema["properties"]["form_vocabulary"] = vgrowth.numbered_schema(disabled=disabled, single_revision=True)
        schema["properties"]["relationship_updates"] = vgrowth.relationship_schema(targets)
        import venus_developing_notes as vnotes
        schema["properties"]["developing_notes"] = vnotes.edit_schema()
        schema["properties"]["set_aside"] = vgrowth.set_aside_schema("familiar_seed_reflex", "passing_one_off", "other")
        schema["properties"]["search_quiet_notes"] = vnotes.search_schema()
        schema["properties"]["lookup_episodes"] = {"type": "array", "items": {"type": "string"}}
        schema["properties"]["withdraw_staged_changes"] = {"type": "array", "items": {"type": "string"}, "uniqueItems": True}
        order = ("set_aside", "developing_notes", "world_knowledge", "known_places", "relationship_updates",
                 "emergent_traits", "form_vocabulary", "search_quiet_notes", "lookup_episodes",
                 "lookup_map_history", "withdraw_staged_changes")
        schema["properties"] = {key: schema["properties"][key] for key in order}
        required = {*schema["required"], "developing_notes", "set_aside", "search_quiet_notes", "lookup_episodes"}
        schema["required"] = [key for key in order if key in required]
        schema["additionalProperties"] = False
        return schema
    raise ValueError("growth schemas are resident-only; the world passes use tools/venus_world_passes.py")


def _check_growth_evidence(obj: dict[str, Any], allowed: set[str]) -> list[str]:
    """Require a source for each individual proposed growth item."""
    expected: set[tuple[str, int]] = set()
    for key in ("world_knowledge", "form_vocabulary", "emergent_traits"):
        edits = obj.get(key) or {}
        if isinstance(edits, dict):
            for op in ("append", "revise", "fade"):
                expected.update((f"{key}.{op}", i) for i, _ in enumerate(edits.get(op) or [], 1))
    evidence = obj.get("evidence")
    if not isinstance(evidence, list):
        return ["evidence must be an array with an entry for every proposed change"]
    valid: set[tuple[str, int]] = set()
    errors = []
    for proof in evidence:
        if not isinstance(proof, dict):
            errors.append("invalid evidence entry")
            continue
        field, item = proof.get("field"), proof.get("item")
        if not isinstance(field, str) or not isinstance(item, int) or isinstance(item, bool):
            errors.append("invalid evidence field or item")
            continue
        key = (field, item)
        refs = proof.get("episodes")
        if key not in expected or not isinstance(refs, list) or not refs or any(r not in allowed for r in refs) or not str(proof.get("experience") or "").strip():
            errors.append(f"invalid or unavailable evidence for {key}")
        else:
            valid.add(key)
    missing = expected - valid
    if missing:
        errors.append(f"missing evidence for {sorted(missing)}")
    return errors


# ============================================================================
# Episode Input Slicing (Hermetic Per-Resident + World + Story Views)
# ============================================================================

def _sanitize_divination_for_world_chronicler(divination: dict, valid_places: set[str]) -> dict:
    """Normalize place names and strip host-PC current fields (`carries`, `woven_into_the_currents`)."""
    out: dict[str, Any] = {}
    for k in ("episode_weave", "tonights_weave", "venus_message", "sky_and_weather"):
        if divination.get(k):
            out[k] = divination[k]
    sky = vdice.episode_sky(divination)
    if sky:
        out.update(sky, venus_message=divination.get("venus_message") if sky["venus_visible"] else None)
    clean_haps = []
    for h in divination.get("happenings") or []:
        h2 = {
            "name": h.get("name", "Unnamed"),
            "where": vn._normalize_place(h["where"], valid_places) if h.get("where") else "",
            "what_begins": h.get("what_begins", ""),
            "woven_into_the_soul": h.get("woven_into_the_soul", ""),
            "woven_into_the_cosmology": h.get("woven_into_the_cosmology", ""),
            "woven_into_places_and_residents": h.get("woven_into_places_and_residents", ""),
            "what_it_leaves_open": h.get("what_it_leaves_open", ""),
        }
        if h.get("carried_from"):
            h2.update(carried_from=h["carried_from"], edge_only=h.get("edge_only", False),
                      what_begins=vcarry.sensed_text(h))
        for key in ("world_entry_id", "returning_thread"):
            if h.get(key):
                h2[key] = copy.deepcopy(h[key])
        clean_haps.append(h2)
    out["happenings"] = clean_haps
    return out


def _opening_places(ep: dict[str, Any]) -> dict[str, str]:
    residents = ep.get("residents") or {}
    return {
        rid: residents[rid].get("opening_resolved_place") or (residents[rid].get("opening") or {}).get("where_i_go", "")
        for rid in (ep.get("active_residents") or residents)
    }


def residents_met_tonight(ep: dict[str, Any], resident: str) -> set[str]:
    """Tonight's co-presence, exchanges and explicitly noticed departures."""
    positions = _opening_places(ep)
    info = (ep.get("residents") or {}).get(resident, {})
    met = {d["leaver"] for d in info.get("departures_seen") or [] if d.get("shown") and d.get("leaver")
           and d.get("reason") != "stayed put"}

    def share_place():
        place = positions.get(resident)
        if place:
            met.update(other for other, where in positions.items() if where == place)

    share_place()
    for round_log in ep.get("rounds") or []:
        for exchange in round_log.get("exchanges") or []:
            participants = exchange.get("participants") or []
            if resident in participants:
                met.update(participants)
        for outcome in (round_log.get("resolved") or {}).get("outcomes") or []:
            if outcome.get("resident") in positions and outcome.get("new_place"):
                positions[outcome["resident"]] = outcome["new_place"]
        share_place()
    return met - {resident}


def build_resident_chronicler_slice(
    ep: dict[str, Any],
    res_id: str,
    characters: dict[str, dict],
    cast: dict[str, dict],
    ledger: dict[str, Any],
    valid_places: Iterable[str] | None = None,
) -> dict[str, Any]:
    """Extract strictly what `res_id` chose, perceived, experienced, and wrote—zero other-resident secrets."""
    active_ids = list(ep.get("active_residents") or [])
    res_info = ep["residents"][res_id]
    opening = navigation.opening_for_continuation(
        res_info.get("opening") or {}, res_info.get("opening_origin"), res_info.get("opening_resolved_place"),
    )

    # Track every active resident's place round-by-round to know who was visibly co-present
    places_at_round_start = _opening_places(ep)
    vis_act: dict[str, str] = {
        r: "Settled nearby."
        for r in active_ids
    }

    met_tonight = residents_met_tonight(ep, res_id) & characters.keys()
    encountered = met_tonight | set(characters[res_id].get("relationships") or {})
    accessible_places: set[str] = set(vrmap.names(characters[res_id]))
    if opening.get("where_i_go"):
        accessible_places.add(opening["where_i_go"])
    if res_info.get("ending_place_perceived") and tu.on_map(res_info.get("ending_place")):
        accessible_places.add(res_info["ending_place_perceived"])

    rounds_out: list[dict[str, Any]] = []
    for rlog in ep.get("rounds") or []:
        rnum = rlog["round"]
        my_place = places_at_round_start.get(res_id, "")
        others_here = []
        for other in active_ids:
            if other != res_id and my_place and places_at_round_start.get(other) == my_place:
                others_here.append({"who": cast[other]["name"], "doing": vis_act.get(other, "")})

        caught_raw = (rlog.get("notices") or {}).get(res_id) or []
        caught_notices = [{"number": n["number"], "text": n["text"]} for n in caught_raw]

        my_reply = (rlog.get("resident_replies") or {}).get(res_id) or {}

        # Only exchanges involving `res_id`, showing strictly visible gestures and `res_id`'s own reply
        my_exchanges: list[str] = []
        for ex in rlog.get("exchanges") or []:
            parts = ex.get("participants") or []
            if res_id not in parts:
                continue
            beat_bits = []
            for b in ex.get("beats") or []:
                sp, ls = b.get("speaker"), b.get("listener")
                sp_nm = cast[sp]["name"] if sp in cast else str(sp)
                ls_nm = cast[ls]["name"] if ls in cast else str(ls)
                if ls == res_id and (b.get("misread") or {}).get("mechanic") == "busy_so_it_is_missed":
                    continue   # it never knew, so its own notes cannot
                if ls == res_id:
                    lr = b.get("listener_reply") or {}
                    if lr.get("page"):
                        reading = f"you took it as '{lr['how_i_read_it']}' and " if lr.get("how_i_read_it") else "you "
                        beat_bits.append(f"{sp_nm} -> you: {b.get('what_they_did', '')}; {reading}did '{lr.get('what_i_do', '')}'")
                    else:
                        beat_bits.append(
                            f"{sp_nm} -> you: {b.get('what_they_did', '')}; "
                            f"you took it as '{lr.get('how_i_read_it', '')}' and did '{lr.get('what_i_do', '')}'"
                        )
                elif sp == res_id:
                    # The narrator's outward rendering was given to the listener,
                    # not necessarily to the speaker; do not attribute it to them.
                    continue
            focus = ex.get("focus") or "each other"
            if beat_bits:
                my_exchanges.append(f"(focus: {focus}): " + " | ".join(beat_bits))

        resolved = rlog.get("resolved") or {}
        outcomes_by_res = {o["resident"]: o for o in resolved.get("outcomes") or []}
        my_out = outcomes_by_res.get(res_id)
        my_end_place = (my_out or {}).get("new_place") or my_place

        room_evs = [
            ev["event"]
            for ev in (resolved.get("room_events") or [])
            if ev.get("place") in {my_place, my_end_place} and ev.get("event")
        ]

        # Advance everyone's positions for next round.
        for r in active_ids:
            o = outcomes_by_res.get(r)
            if o:
                places_at_round_start[r] = o.get("new_place") or places_at_round_start.get(r, "")
                vis_act[r] = o.get("visible_activity") or vis_act.get(r, "")
        rounds_out.append({
            "round": rnum,
            "place": (rlog.get("places_perceived") or {}).get(res_id) or "your surroundings",
            "others_here": others_here,
            "caught_notices": caught_notices,
            "reply": my_reply,
            "exchanges": my_exchanges,
            "outcome": {k: v for k, v in (my_out or {}).items() if k != "new_place"},
            "room_events": room_evs,
        })

    # A companion's private map is not evidence. Secondhand knowledge must
    # appear in this resident's own journal or an exchange they experienced.
    possible_places = set(valid_places or ())
    if not possible_places:
        possible_places = {pl for character in characters.values() for pl in vrmap.names(character)}
    own_visible_text = json.dumps(res_info.get("journal") or {}, ensure_ascii=False)
    own_visible_text += "\n" + "\n".join(ex for rnd in rounds_out for ex in rnd["exchanges"])
    for pl in possible_places:
        if re.search(r"(?<!\w)" + re.escape(pl) + r"(?!\w)", own_visible_text, re.IGNORECASE):
            accessible_places.add(pl)

    res_ledger = (ledger.get("residents") or {}).get(res_id) or {}
    prior_conds = [c for c in (res_ledger.get("conditions") or []) if int(c.get("future_episodes", c.get("episodes_left", 0))) > 0]
    prior_journals = sorted(
        (j for j in (res_ledger.get("recent_journals") or res_ledger.get("recent_episodes") or [])
         if int(j.get("episode", 0)) != int(ep["episode"])),
        key=lambda j: int(j.get("episode", 0)),
    )
    scrolling = prior_journals[0] if len(prior_journals) >= _recent_window() and (res_info.get("journal") or {}).get("entry") else None
    eligible_targets = sorted(r for r in encountered if r != res_id and r in characters)

    return {
        "episode": int(ep["episode"]),
        "resident_id": res_id,
        "starting_mood": res_info.get("starting_mood", "calm"),
        "starting_conditions": [c["name"] + (f" ({c['place']})" if c.get("place") else "") for c in prior_conds],
        "opening": opening,
        "rounds": rounds_out,
        "ending_place": res_info.get("ending_place_perceived") or opening.get("where_i_go") or "your surroundings",
        "ending_conditions": list(res_info.get("ending_conditions") or []),
        "journal": res_info.get("journal") or {},
        "resident_episode_transcript": copy.deepcopy(res_info.get("resident_episode_transcript")),
        "resident_happening_views": copy.deepcopy([v for v in ep.get("resident_happening_views", []) if v.get("resident") == res_id]),
        "recalled_memories": [{k: copy.deepcopy(memory.get(k)) for k in ("id", "episode", "kind", "text")}
                              for memory in (res_info.get("recalled_memories") or [])
                              if isinstance(memory, dict) and res_id in (memory.get("visible_to") or [])],
        "scrolling_journal": scrolling,
        "prior_story_arc": res_ledger.get("story_arc") or "",
        "prior_conditions": prior_conds,
        "eligible_relationship_targets": eligible_targets,
        "met_tonight": sorted(met_tonight),
        "accessible_places": sorted(accessible_places),
    }


def _legacy_resident_episode(resident_slice: dict[str, Any]) -> dict[str, Any]:
    """Only conservatively attributable material when exact turn inputs were not saved."""
    def safe_round(round_: dict[str, Any]) -> dict[str, Any]:
        shown = {key: copy.deepcopy(round_.get(key)) for key in ("round", "place", "caught_notices", "reply")}
        outcome = round_.get("outcome")
        shown["outcome"] = outcome.get("outcome") if isinstance(outcome, dict) else (outcome if isinstance(outcome, str) else None)
        return shown

    return {"opening": copy.deepcopy(resident_slice.get("opening") or {}),
            "rounds": [safe_round(round_) for round_ in resident_slice.get("rounds") or [] if isinstance(round_, dict)],
            "journal": copy.deepcopy(resident_slice.get("journal") or {}),
            "recalled_memories": copy.deepcopy(resident_slice.get("recalled_memories") or [])}


def _without_the_novelist(turn: dict[str, Any]) -> dict[str, Any]:
    """A saved turn without the notes on how it was to be written (venus_turn_writing.py): they are the Storyteller's, and nothing that happened."""
    card = turn.get("card")
    return {**turn, "card": {k: v for k, v in card.items() if k != "director_notes"}} if isinstance(card, dict) and "director_notes" in card else turn


def _resident_history_record(record: dict[str, Any]) -> dict[str, Any]:
    """Filter old archived episode details to material attributable to this resident."""
    result = copy.deepcopy(record)
    details = result.get("details")
    if isinstance(details, dict):
        transcript = details.get("resident_episode_transcript")
        if isinstance(transcript, list):
            result["details"] = {"episode": details.get("episode"), "resident_id": details.get("resident_id"),
                                 "resident_episode_transcript": [_without_the_novelist(t) if isinstance(t, dict) else t for t in copy.deepcopy(transcript)],
                                 "journal": copy.deepcopy(details.get("journal") or {}),
                                 "resident_happening_views": copy.deepcopy(details.get("resident_happening_views") or [])}
        else:
            legacy = details.get("legacy_resident_episode") or details
            result["details"] = {"legacy_resident_episode": _legacy_resident_episode(legacy)}
    return result


def _each_passage_once(turns: list) -> list:
    """What each turn was given, without the sections an earlier turn was already given word for word.

    Every turn is given the evening so far again, and the standing instructions, so a night's record outgrew what the
    model can read (68,505 tokens on 2026-12-28). A section runs from one `#` or `##` heading to the next, and is left
    out only when it is identical to one already shown: nothing that was said once is lost."""
    seen: set[str] = set()
    out = []
    for turn in turns:
        if isinstance(turn, dict):
            turn = dict(turn)
            for key in ("system_input", "input"):
                if isinstance(turn.get(key), str):
                    new = []
                    for section in re.split(r"(?m)^(?=##? )", turn[key]):
                        if section.strip() and section.strip() not in seen:
                            seen.add(section.strip())
                            new.append(section)
                    turn[key] = "".join(new)
        out.append(turn)
    return out


def _resident_episode_context(resident_slice: dict[str, Any]) -> str:
    """Render the captured resident-only call sequence, preserving legacy uncertainty."""
    def without_source_text(value):
        if isinstance(value, dict):
            return {k: without_source_text(v) for k, v in value.items() if k not in ("source_text", "page")}
        if isinstance(value, list):
            return [without_source_text(v) for v in value]
        return value
    resident_slice = without_source_text(resident_slice)
    transcript = resident_slice.get("resident_episode_transcript")
    if isinstance(transcript, list):   # `felt` says `why` over again, in its parts, for the storyteller
        transcript = [{k: v for k, v in _without_the_novelist(t).items() if k != "felt"} if isinstance(t, dict) else t for t in transcript]
        transcript = _each_passage_once(transcript)
    heading = f"## Current episode {resident_slice['episode']}: resident-scoped transcript\n"
    if isinstance(transcript, list):
        return heading + json.dumps({"resident_episode_transcript": transcript, "resident_happening_views": resident_slice.get("resident_happening_views") or []}, ensure_ascii=False, indent=1)
    legacy = _legacy_resident_episode(resident_slice)
    return (heading + "This older episode predates turn-level recall capture; exact memory "
            "presentation order is unavailable; recalled memories below are an unordered set. The following resident-scoped record is not "
            "a reconstruction of those inputs.\n" + json.dumps(legacy, ensure_ascii=False, indent=1))


def _lingering_happenings(ep: dict, divination: dict, valid_places: set[str], places: dict) -> list[dict]:
    """Find linger rolls, including older archives, and their final sensing footprints."""
    by_name = {h["name"]: h for h in divination.get("happenings") or []}
    by_name.update({h["name"]: h for h in ep.get("happenings") or []})
    reaches = places.get("_reaches", {})

    def footprint(keys) -> list[str]:
        entries = [{"from": key if key in reaches else vn._normalize_place(key, valid_places)}
                   for key in keys if key]
        return [sense["from"] for sense in vreach.expand_sensing(entries, places)]

    lingering = []
    for name, ending in sorted(vcarry.happening_endings(ep).items()):
        if ending["lingered"]:
            h = by_name.get(name, {})
            original = [sense["from"] for sense in h.get("how_it_can_be_sensed") or []] or [h.get("where")]
            lingering.append({"name": name, "happening_id": h.get("id"), "turn": vdice.LINGER_TURN,
                              "places": sorted(footprint(ending.get("places", original)))})
    return lingering


def _misread_both_ways(beat: dict, listener: str) -> tuple[str, str]:
    """A gesture for the record of what happened: what was really done, and the same with how it was taken. The two are the same when it
    came across. Only the world's record is told how it was taken. No creature is shown that, but a mystery made from it can come to one in a vision."""
    reached, miss = str(beat.get("what_they_did") or "").strip(), beat.get("misread") or {}
    # Two ways of going astray leave the act itself out of what the Narrator tells the other one, so it is kept apart.
    done = miss.get("what_was_held_back") or (miss.get("what_was_meant") if miss.get("mechanic") == "effect_without_a_cause" else None) or beat.get("what_happened") or reached
    done = str(done).strip()
    if not miss or not done:
        return done, done
    say = lambda key, **v: vctx.block_text_line(f"misread_in_the_record.{key}", listener=listener, **v)
    if miss.get("mechanic") == "busy_so_it_is_missed":
        return done, f"{done} ({say('missed')})"
    took = str((beat.get("listener_reply") or {}).get("how_i_read_it") or "").strip()
    sides = [*([say("reached", text=reached.rstrip("."))] if reached and reached != done else []), *([say("took_it_for", text=took.rstrip("."))] if took else [])]
    return done, f"{done} ({'; '.join(sides)})" if sides else done


def build_world_chronicler_slice(
    ep: dict[str, Any],
    divination: dict[str, Any],
    cast: dict[str, dict],
    valid_places: set[str],
    ledger: dict[str, Any],
    *,
    places: dict | None = None,
) -> dict[str, Any]:
    """Build strictly observable world continuity input (withholding private resident journals except outward deep_signal)."""
    clean_div = _sanitize_divination_for_world_chronicler({**divination, **vdice.episode_sky(ep)}, valid_places)
    lingering = _lingering_happenings(ep, divination, valid_places, places if places is not None else dict.fromkeys(valid_places, {}))
    ids = {h.get("name"): h.get("id") for h in ep.get("happenings") or []}
    for happening in clean_div.get("happenings") or []:
        happening.pop("woven_into_places_and_residents", None)
        if ids.get(happening["name"]):
            happening["happening_id"] = ids[happening["name"]]
    caught_happenings: set[str] = set()
    round_summaries: list[dict[str, Any]] = []

    for rlog in ep.get("rounds") or []:
        for notices in (rlog.get("notices") or {}).values():
            for n in notices or []:
                if n.get("happening"):
                    caught_happenings.add(n["happening"])
        resolved = rlog.get("resolved") or {}
        public_exchanges: list[str] = []
        what_was_done: list[str] = []   # the same, without how a misread gesture was taken
        for ex in rlog.get("exchanges") or []:
            beat_bits, done_bits = [], []
            for b in ex.get("beats") or []:
                sp = b.get("speaker")
                ls = b.get("listener")
                sp_nm = cast[sp]["name"] if sp in cast else str(sp)
                ls_nm = cast[ls]["name"] if ls in cast else str(ls)
                if b.get("what_they_did"):
                    done, both = _misread_both_ways(b, ls_nm)
                    done_bits.append(f"{sp_nm} -> {ls_nm}: {done}")
                    beat_bits.append(f"{sp_nm} -> {ls_nm}: {both}")
            if beat_bits:
                focus = ex.get("focus") or "each other"
                public_exchanges.append(f"at {ex.get('place', '?')} (focus: {focus}): " + " | ".join(beat_bits))
                what_was_done.append(f"at {ex.get('place', '?')} (focus: {focus}): " + " | ".join(done_bits))

        outward = [
            {
                "resident": o["resident"],
                "name": cast[o["resident"]]["name"] if o["resident"] in cast else o["resident"],
                "place": o.get("new_place", "?"),
                "visible_activity": o.get("visible_activity", ""),
            }
            for o in (resolved.get("outcomes") or [])
        ]
        round_summaries.append({
            "round": rlog["round"],
            "happening_turns": {name: vdice.canonical_turn(turn) for name, turn in (rlog.get("happening_turns") or {}).items()},
            "happening_turn_ids": dict(rlog.get("happening_turn_ids") or {}),
            "happening_updates": list(resolved.get("happening_updates") or []),
            "public_exchanges": public_exchanges,
            **({"what_was_done": what_was_done} if what_was_done != public_exchanges else {}),
            "room_events": list(resolved.get("room_events") or []),
            "outward_outcomes": outward,
            # What happened under the lake's own rules, which nobody on the shore could account for.
            **({"answered_across": rows} if (rows := [
                {"name": name, "origin": e["origin"], "place": place}
                for name, e in (rlog.get("happening_turn_effects") or {}).items() if e.get("crosses_lake")
                for place in e.get("target_places") or [] if place != e["origin"]]) else {}),
        })

    closing_turns = ep.get("unengaged_closing_turns") or {}
    unnoticed = [
        {
            "name": h["name"],
            "happening_id": h.get("happening_id"),
            "where": h.get("where", "?"),
            "what_begins": h.get("what_begins", ""),
            "closing_turn": vdice.canonical_turn(closing_turns.get(h["name"])),
        }
        for h in clean_div.get("happenings") or []
        if h["name"] not in caught_happenings
    ]

    resident_trajectories = []
    for r in ep.get("active_residents") or []:
        info = ep["residents"][r]
        op = info.get("opening") or {}
        j = info.get("journal") or {}
        traj: dict[str, Any] = {
            "id": r,
            "name": info.get("name") or (cast[r]["name"] if r in cast else r),
            "opening_place": info.get("opening_resolved_place") or op.get("where_i_go", "?"),
            "ending_place": info.get("ending_place", "?"),
        }
        if vcast.sends_signals(r) and (j.get("deep_signal") or "").strip():
            traj["deep_signal"] = str(j["deep_signal"]).strip()
        resident_trajectories.append(traj)

    return {
        "episode": int(ep["episode"]),
        "divination": clean_div,
        "active_residents": [cast[r]["name"] if r in cast else r for r in (ep.get("active_residents") or [])],
        "away_residents": [cast[r]["name"] if r in cast else r for r in (ep.get("away_residents") or [])],
        "round_summaries": round_summaries,
        "unnoticed_happenings": unnoticed,
        "caught_happenings": sorted(caught_happenings),
        **({"lingering_happenings": lingering} if lingering else {}),
        "resident_trajectories": resident_trajectories,
        # Told from outside: what the resident sent, and what met it there, stay sealed.
        **({"left_open": rows} if (rows := [
            {"open_mystery": t["open_mystery"], "name": cast[t["resident"]]["name"] if t["resident"] in cast else t["resident"]}
            for t in ep.get("taken_up") or [] if t.get("open_mystery")]) else {}),
        "prior_deep_signal": ledger.get("active_deep_signal"),
    }


def world_history_digest(source: dict[str, Any], block_text: dict | None = None) -> str:
    """Render only recorded world-facing events, without inventing outcomes."""
    ctx = {"block_text": block_text if block_text is not None else vctx.load_block_text(), "block_text_used": set()}
    lines = []
    caught = set(source.get("caught_happenings") or [])
    closing = {h["name"]: h.get("closing_turn") for h in source.get("unnoticed_happenings") or []}
    rounds = source.get("round_summaries") or []
    for h in (source.get("divination") or {}).get("happenings") or []:
        name = h["name"]
        lines.append(vctx.carried_happening_line(ctx, h) if h.get("carried_from") else
                     vctx._t(ctx, "world_digest.happening", name=name, where=h.get("where", ""), what=h.get("what_begins", "")))
        lines.append(vctx._t(ctx, "world_digest.caught" if name in caught else "world_digest.not_caught"))
        turns = [(r.get("round"), (r.get("happening_turns") or {}).get(name)) for r in rounds]
        if name in caught:
            lines.extend(vctx._t(ctx, "world_digest.round_turn", number=number, turn=vdice.canonical_turn(turn)) for number, turn in turns if turn)
        elif closing.get(name):
            lines.append(vctx._t(ctx, "world_digest.closing_turn", turn=vdice.canonical_turn(closing[name])))
    for r in rounds:
        for event in r.get("room_events") or []:
            if isinstance(event, dict):
                where, said = str(event.get("place") or "").strip(), str(event.get("event") or "").strip()
                text_ev = vctx._t(ctx, "world_digest.event_at_place", where=where, event=said) if where and said else said or where
            else:
                text_ev = str(event).strip()
            if text_ev:
                lines.append(vctx._t(ctx, "world_digest.room_event", number=r.get("round"), event=text_ev))
    text = "\n".join(lines)
    errors: list[str] = []
    _check_story_dates("world episode digest", [text], errors)
    if errors:
        raise RuntimeError("World episode digest cannot be safely saved: " + "; ".join(errors))
    return text


def build_story_chronicler_slice(
    ep: dict[str, Any],
    divination: dict[str, Any],
    cast: dict[str, dict],
    valid_places: set[str],
) -> dict[str, Any]:
    """Build complete dramatic material for `chronicler.story` (openings, perceptions, actions, exchanges, outcomes, journals)."""
    clean_div = _sanitize_divination_for_world_chronicler({**divination, **vdice.episode_sky(ep)}, valid_places)
    active_ids = list(ep.get("active_residents") or [])
    caught_happenings: set[str] = set()

    openings: list[dict[str, Any]] = []
    places_at_round_start: dict[str, str] = {}
    for r in active_ids:
        info = ep["residents"][r]
        op = info.get("opening") or {}
        nm = info.get("name") or (cast[r]["name"] if r in cast else r)
        pl = info.get("opening_resolved_place") or op.get("where_i_go", "?")
        places_at_round_start[r] = pl
        openings.append({
            "id": r,
            "name": nm,
            "starting_mood": info.get("starting_mood", "calm"),
            "where_i_go": pl,
            "my_opening": str(op.get("my_opening") or "").strip(),
        })

    rounds_story: list[dict[str, Any]] = []
    for rlog in ep.get("rounds") or []:
        resident_turns: list[dict[str, Any]] = []
        for r in active_ids:
            info = ep["residents"][r]
            nm = info.get("name") or (cast[r]["name"] if r in cast else r)
            raw_notices = (rlog.get("notices") or {}).get(r) or []
            rep = (rlog.get("resident_replies") or {}).get(r) or {}
            reads_by_num = {
                int(nr["notice"]): nr
                for nr in (rep.get("notices") or [])
                if isinstance(nr, dict) and isinstance(nr.get("notice"), int)
            }
            caught_and_read = []
            for n in raw_notices:
                if n.get("happening"):
                    caught_happenings.add(n["happening"])
                rd = reads_by_num.get(int(n.get("number", 0))) or {}
                caught_and_read.append({
                    "happening": n.get("happening", "?"),
                    "caught": n.get("caught", ""),
                    "text": n.get("text", ""),
                    "how_i_read_it": str(rd.get("how_i_read_it") or "").strip(),
                    "why": str(rd.get("why") or "").strip(),
                })
            resident_turns.append({
                "id": r,
                "name": nm,
                **({"page": True} if rep.get("page") else {}),
                "place": places_at_round_start.get(r, "?"),
                "caught_and_read": caught_and_read,
                "why": str(rep.get("why") or "").strip(),
                "what_i_do": str(rep.get("what_i_do") or "").strip(),
                "move_to": rep.get("move_to"),
                "meanwhile": str(rep.get("meanwhile") or "").strip(),
            })

        exchanges_story = []
        for ex in rlog.get("exchanges") or []:
            parts = [cast[p]["name"] if p in cast else str(p) for p in (ex.get("participants") or [])]
            beats_out = []
            for b in ex.get("beats") or []:
                sp, ls = b.get("speaker"), b.get("listener")
                lr = b.get("listener_reply") or {}
                beats_out.append({
                    "speaker": cast[sp]["name"] if sp in cast else str(sp),
                    "listener": cast[ls]["name"] if ls in cast else str(ls),
                    **({"page": True} if lr.get("page") else {}),
                    "what_they_did": str(b.get("what_they_did") or "").strip(),
                    "how_it_landed": str(b.get("how_it_landed") or "").strip(),
                    "how_i_read_it": str(lr.get("how_i_read_it") or "").strip(),
                    "what_i_do": str(lr.get("what_i_do") or "").strip(),
                    "pulling_away": bool(lr.get("pulling_away")),
                })
            exchanges_story.append({
                "place": ex.get("place", "?"),
                "participants": parts,
                "focus": ex.get("focus") or "each other",
                "beats": beats_out,
            })

        resolved = rlog.get("resolved") or {}
        outcomes_story = []
        for o in resolved.get("outcomes") or []:
            rid = o["resident"]
            nm = cast[rid]["name"] if rid in cast else rid
            new_pl = o.get("new_place") or places_at_round_start.get(rid, "?")
            places_at_round_start[rid] = new_pl
            outcomes_story.append({
                "id": rid,
                "name": nm,
                "new_place": new_pl,
                "outcome": str(o.get("outcome") or "").strip(),
                "holding_reaction": o.get("holding_reaction"),
                "visible_activity": str(o.get("visible_activity") or "").strip(),
            })

        rounds_story.append({
            "round": rlog["round"],
            "scene_summary": str(resolved.get("scene_summary") or "").strip(),
            "happening_turns": {name: vdice.canonical_turn(turn) for name, turn in (rlog.get("happening_turns") or {}).items()},
            "happening_updates": list(resolved.get("happening_updates") or []),
            "resident_turns": resident_turns,
            "exchanges": exchanges_story,
            "outcomes": outcomes_story,
            "room_events": list(resolved.get("room_events") or []),
        })

    closing_turns = ep.get("unengaged_closing_turns") or {}
    unnoticed = [
        {
            "name": h["name"],
            "happening_id": h.get("happening_id"),
            "where": h.get("where", "?"),
            "what_begins": h.get("what_begins", ""),
            **({"carried_from": h["carried_from"]} if h.get("carried_from") else {}),
            "closing_turn": vdice.canonical_turn(closing_turns.get(h["name"])),
        }
        for h in clean_div.get("happenings") or []
        if h["name"] not in caught_happenings
    ]

    journals = []
    for r in active_ids:
        info = ep["residents"][r]
        journals.append({
            "id": r,
            "name": info.get("name") or (cast[r]["name"] if r in cast else r),
            "ending_place": info.get("ending_place", "?"),
            "ending_conditions": list(info.get("ending_conditions") or []),
            "journal": info.get("journal") or {},
        })

    return {
        "episode": int(ep["episode"]),
        "divination": clean_div,
        "active_residents": [cast[r]["name"] if r in cast else r for r in active_ids],
        "away_residents": [cast[r]["name"] if r in cast else r for r in (ep.get("away_residents") or [])],
        "openings": openings,
        "rounds": rounds_story,
        "unnoticed_happenings": unnoticed,
        "journals": journals,
    }


# ============================================================================
# Two-Tier Rule Checks & Deterministic Markdown / State Rendering
# ============================================================================

def _extract_edit_texts(edit_obj: Any) -> list[str]:
    if not isinstance(edit_obj, dict):
        return []
    out = [str(x) for x in (edit_obj.get("append") or []) if str(x or "").strip()]
    for rev in edit_obj.get("revise") or []:
        if isinstance(rev, dict) and str(rev.get("text") or "").strip():
            out.append(str(rev["text"]))
    return out


def apply_numbered_edits(
    current: list[str],
    *,
    append: list[str] | None = None,
    revise: list[dict[str, Any]] | None = None,
    fade: list[int] | None = None,
    remove: list[dict[str, Any]] | None = None,
    allow_fade: bool = False,
    clean_item: Callable[[str], str] | None = None,
    label: str,
    soft_adjustments: list[str],
) -> tuple[list[str], dict[str, int]]:
    """Apply 1-based numbered `revise` / `fade` edits and `append` additions without hard truncation."""
    slots: list[str | None] = list(current)
    revised_indices: set[int] = set()
    counts = {"appended": 0, "revised": 0, "faded": 0}
    extra_appends: list[str] = []

    for rev in revise or []:
        if not isinstance(rev, dict):
            continue
        txt = str(rev.get("text") or "").strip()
        if clean_item:
            txt = clean_item(txt)
        if not txt:
            continue
        raw_replace = [
            int(idx)
            for idx in (rev.get("replace") or [])
            if isinstance(idx, int) and not isinstance(idx, bool)
        ]
        valid_idxs = sorted({idx for idx in raw_replace if 1 <= idx <= len(slots) and idx not in revised_indices})
        invalid_idxs = [idx for idx in raw_replace if idx < 1 or idx > len(slots) or idx in revised_indices]
        if not valid_idxs or invalid_idxs or len(set(raw_replace)) != len(raw_replace):
            soft_adjustments.append(
                f"{label}: held revision with invalid or repeated targets {raw_replace} (1..{len(slots)})"
            )
            continue
        normalized = " ".join(txt.split()).casefold()
        duplicates = [i for i, item in enumerate(slots, 1)
                      if i not in valid_idxs and item is not None
                      and " ".join(item.split()).casefold() == normalized]
        if duplicates:
            soft_adjustments.append(f"{label}: held revision because it duplicates item(s) {duplicates}")
            continue
        slots[valid_idxs[0] - 1] = txt
        for merged_idx in valid_idxs[1:]:
            slots[merged_idx - 1] = None
        revised_indices.update(valid_idxs)
        counts["revised"] += 1

    if allow_fade and fade:
        for raw_idx in fade:
            if not isinstance(raw_idx, int) or isinstance(raw_idx, bool):
                continue
            if 1 <= raw_idx <= len(slots):
                if raw_idx in revised_indices:
                    soft_adjustments.append(f"{label}: kept item #{raw_idx} because it was also revised in the same update")
                elif slots[raw_idx - 1] is not None:
                    slots[raw_idx - 1] = None
                    counts["faded"] += 1
            else:
                soft_adjustments.append(f"{label}: ignored out-of-range fade index #{raw_idx} (1..{len(slots)})")

    for removal in remove or []:
        index = removal.get("index") if isinstance(removal, dict) else None
        if type(index) is not int or index < 1 or index > len(slots) or index in revised_indices or slots[index - 1] is None:
            soft_adjustments.append(f"{label}: invalid or overlapping remove index {index!r}")
            continue
        slots[index - 1] = None
        counts["faded"] += 1

    result: list[str] = []
    for item in slots:
        if item is not None:
            result.append(item)

    for raw_add in [*extra_appends, *(append or [])]:
        txt = str((raw_add.get("text") if isinstance(raw_add, dict) else raw_add) or "").strip()
        if clean_item:
            txt = clean_item(txt)
        if txt and txt not in result:
            result.append(txt)
            counts["appended"] += 1

    return result, counts


def _check_story_dates(where: str, texts: list[str], hard_errors: list[str]) -> None:
    for raw in texts:
        text = str(raw or "")
        m = DATE_OR_TIME_RE.search(text)
        if m:
            hard_errors.append(f"{where}: contains date or clock time {m.group(0)!r} in {text[:120]!r}")
            return
        # [\\/]+ also matches the doubled backslashes of JSON-encoded Windows paths.
        if re.search(r"(?i)(?:[a-z]:[\\/]+(?:users|documents and settings)[\\/]+|/(?:home|users)/)[^\s]+", text):
            hard_errors.append(f"{where}: contains a personal path")
            return


def validate_world_entries_reply(reply: dict, world_entries: list[dict], places, reaches, residents,
                                 authorized_episode_ids) -> list[str]:
    return _validate_world_entries_reply(reply, world_entries, places, reaches, residents,
                                         authorized_episode_ids, _check_story_dates)


def _strip_leading_md_heading(text: str) -> str:
    """Strip any redundant leading `# ...` Markdown heading if the model echoed the section header."""
    cleaned = text.strip()
    cleaned = re.sub(r"^(?:#{1,6}\s+[^\n]+\n+)+", "", cleaned).strip()
    return cleaned


def render_world_state_md(
    block_text: dict[str, Any],
    *,
    episode_num: int,
    world_entries: list[dict],
    mysteries: list,
    active_deep_signal: str | None,
    emerging_themes: list,
) -> str:
    sr = block_text["state_render"]
    lines = [
        vctx.fill_placeholders(sr["world_heading"], {"{episode}": str(episode_num)}),
        "",
        sr["world_entries_heading"],
        "",
    ]
    for entry in active_world_entries(world_entries):
        anchors = ", ".join(f"{a['type']}: {a['id']}" for a in entry.get("where", []))
        lines.append(f"- {entry['text'].strip()}" + (f" ({anchors})" if anchors else ""))
    lines += ["", sr["mysteries_heading"], ""]
    for m in vworld.active_items(mysteries):
        lines.append(f"- {vworld.item_text(m).strip()}")
    if active_deep_signal:
        lines += ["", sr["deep_signal_heading"], "", f"- {active_deep_signal.strip()}"]
    if vworld.active_items(emerging_themes):
        lines += ["", sr["emerging_themes_heading"], ""]
        for th in vworld.active_items(emerging_themes):
            lines.append(f"- {vworld.item_text(th).strip()}")
    return "\n".join(lines).strip() + "\n"


def render_resident_state_md(
    block_text: dict[str, Any],
    *,
    story_arc: str,
    lingering_pulls: list[dict[str, Any]],
    recent_journals: list[dict[str, Any]],
    pending_deep_reply: str | None = None,
) -> str:
    sr = block_text["state_render"]
    lines = []
    if story_arc:
        lines = [sr["resident_where_heading"], "", _strip_leading_md_heading(story_arc)]
    if pending_deep_reply:
        lines += ["", sr["resident_deep_reply_heading"], "", pending_deep_reply.strip()]
    journals = render_recent_journals(block_text, recent_journals)
    if journals:
        lines += ["", journals]
    return "\n".join(lines).strip() + "\n"


def apply_wandered_places(characters: dict[str, dict[str, Any]], ep: dict[str, Any]) -> set[str]:
    """Add each place found by wandering tonight (episode.json `wandered_places`) to that resident's own map.

    Code bookkeeping (brief 24, decision 5): it holds even when the resident's growth pass is dropped.
    Returns the residents whose sheet gained an entry, so their sheet is written out.
    """
    added: set[str] = set()
    for res_id, info in (ep.get("residents") or {}).items():
        if res_id not in characters:
            continue
        for record in (info or {}).get("wandered_places") or []:
            entry = vrmap.wandered_entry(res_id, episode=int(ep["episode"]), where_i_go=record["place"],
                                         canonical=record["canonical_place"])
            if vrmap.add_wandered(characters[res_id], res_id, entry):
                added.add(res_id)
    return added


def wandered_map_view(numbered_map: list[dict[str, Any]], *, mark: str) -> list[dict[str, Any]]:
    """The growth Chronicler's numbered map: the private link removed, a newly wandered entry marked."""
    out = []
    for item in vrmap.model_view(numbered_map):
        if vrmap.is_newly_wandered(item):
            item = {key: value for key, value in item.items() if key != "source"}
            item[vrmap.NEWLY_WANDERED_KEY] = mark
        out.append(item)
    return out


def numbered_map_text(numbered_map: list[dict[str, Any]], *, block_text: dict, name: str,
                      evidence_ctx: dict, copied: list[str] = ()) -> str:
    """The growth Chronicler's numbered known_places as it reads them: the wandered cue above the list
    when any entry is newly wandered, then the list with each such entry marked and no private link.
    Lines code copied in tonight (`copied`, their item ids) get a cue and a mark the same way."""
    labels = block_text["chronicler"]
    details = block_text["chronicler_resident_places"]
    if copied:
        mark = details["copied_line_mark"].replace("{name}", name)
        numbered_map = [{**place, "knowledge": [{**item, "newly_gathered": mark} if item.get("id") in copied else item
                                                for item in place.get("knowledge") or []]} for place in numbered_map]
    view = wandered_map_view(numbered_map, mark=labels["wandered_place_mark"].replace("{name}", name))
    cue = (labels["wandered_place_cue"].replace("{name}", name) + "\n"
           if any(vrmap.is_newly_wandered(place) for place in numbered_map) else "")
    if copied:
        cue += details["copied_line_cue"].replace("{name}", name) + "\n"
    return cue + json.dumps(vctx.compact_chronicler_evidence(evidence_ctx, view), ensure_ascii=False, indent=1)


def validate_and_prepare_updates(
    *,
    ep: dict[str, Any],
    resident_replies: dict[str, dict[str, Any]],
    resident_slices: dict[str, dict[str, Any]],
    world_reply: dict[str, Any],
    story_reply: dict[str, Any] | None = None,
    characters: dict[str, dict[str, Any]],
    original_char_texts: dict[str, str],
    shared_rules: dict[str, Any],
    valid_places: set[str],
    prior_ledger: dict[str, Any],
    existing_resident_states: dict[str, str],
    block_text: dict[str, Any],
    reused_world: dict[str, Any] | None = None,
    reused_residents: dict[str, Any] | None = None,
    linger_places: set[str] | None = None,
    place_map: dict | None = None,
    force_render: set[str] | None = None,
    code_map_history: dict[str, list[dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    """Run deterministic two-tier rule checks and produce validated state, TOMLs, ledger, and diffs."""
    episode_num = int(ep["episode"])
    active_ids = list(ep.get("active_residents") or [])
    away_ids = list(ep.get("away_residents") or [])

    hard_errors: list[str] = []
    soft_adjustments: list[str] = []
    proposals: list[dict[str, Any]] = []
    evolution_events: list[dict[str, Any]] = []

    next_characters = copy.deepcopy(characters)
    next_ledger = copy.deepcopy(prior_ledger)
    next_ledger["last_episode"] = max(int(prior_ledger.get("last_episode", 0)), episode_num)
    next_ledger.setdefault("residents", {})
    next_ledger.setdefault("world_state", default_world_state())
    next_ledger[tu.RECENT_KEY] = tu.next_recent(prior_ledger.get(tu.RECENT_KEY), ep)

    new_resident_states: dict[str, str] = {}
    resident_change_notes: dict[str, list[str]] = {}

    if reused_residents is not None:
        next_ledger["residents"] = copy.deepcopy(reused_residents["ledger"]["residents"])
        evolution_events.extend(reused_residents["evolution_events"])
        resident_change_notes.update({
            row["id"]: list(row["sheet_changes"])
            for row in reused_residents["summary"]["resident_overview"]
        })
    else:
        # The cue speaks of "last night", so it holds for the very next night only, told or not.
        for res_led in next_ledger["residents"].values():
            res_led.pop(tu.AFTER_KEY, None)
    # ---- 1. Validate & apply each active resident's reply ----
    for res_id in active_ids if reused_residents is None else ():
        rep = resident_replies.get(res_id)
        r_slice = resident_slices[res_id]
        if not isinstance(rep, dict):
            hard_errors.append(f"chronicler.resident.{res_id}: missing JSON object reply")
            continue

        req_keys = ("emergent_traits", "world_knowledge", "relationship_updates", "known_places", "form_vocabulary", "developing_notes")
        missing_k = [k for k in req_keys if k not in rep]
        if missing_k:
            hard_errors.append(f"chronicler.resident.{res_id}: missing required field(s) {missing_k}")
            continue

        ch = next_characters[res_id]
        res_led = next_ledger["residents"].setdefault(res_id, {
            "conditions": [],
            "lingering_pulls": [],
            "recent_journals": [],
        })
        notes: list[str] = []

        # Decrement prior cross-episode conditions now that this resident has played an episode
        surviving_conds: list[dict[str, Any]] = []
        for c in res_led.get("conditions") or []:
            rem = int(c.get("future_episodes", c.get("episodes_left", 0))) - 1
            if rem > 0:
                c2 = dict(c, **{"future_episodes" if "future_episodes" in c else "episodes_left": rem})
                surviving_conds.append(c2)

        # Privacy check across all resident-bound strings
        promotions = rep.get("_promotions") or []
        strings_to_check = [
            rep.get("story_arc", ""),
            *_extract_edit_texts(rep.get("emergent_traits")),
            *(str(item.get("text") or "") for item in promotions),
            *_extract_edit_texts(rep.get("world_knowledge")),
            *_extract_edit_texts(rep.get("form_vocabulary")),
            json.dumps(rep.get("known_places") or {}, ensure_ascii=False),
        ]
        for ru in rep.get("relationship_updates") or []:
            if isinstance(ru, dict):
                strings_to_check.append(ru.get("regard", ""))
                strings_to_check.extend(str(w) for w in (ru.get("ways_append") or []))
                for wr in ru.get("ways_revise") or []:
                    if isinstance(wr, dict):
                        strings_to_check.append(str(wr.get("text") or ""))
        _check_story_dates(f"chronicler.resident.{res_id}", strings_to_check, hard_errors)

        story_arc_str = r_slice.get("prior_story_arc") or ""

        em_obj = rep.get("emergent_traits") if isinstance(rep.get("emergent_traits"), dict) else {}
        # Archived snapshots retain prior pulls, but they no longer influence play.
        res_led.pop("lingering_pulls", None)

        pers = ch.setdefault("personality", {})
        prev_em = list(pers.get("emergent_traits") or [])
        em_append = [*(em_obj.get("append") or []), *(item for item in promotions if item["field"] == "emergent_traits")]
        if em_append or em_obj.get("revise") or em_obj.get("remove"):
            new_em, em_counts = apply_numbered_edits(
                prev_em,
                append=em_append,
                revise=em_obj.get("revise"),
                remove=em_obj.get("remove"),
                label=f"{res_id}.emergent_traits",
                soft_adjustments=soft_adjustments,
            )
            if new_em != prev_em:
                pers["emergent_traits"] = new_em
                notes.append(
                    f"emergent_traits (+{em_counts['appended']} appended, {em_counts['revised']} revised -> {len(new_em)})"
                )
                for trait in new_em:
                    if trait not in prev_em:
                        evolution_events.append({
                            "episode": episode_num,
                            "resident": res_id,
                            "kind": "emergent_trait_promoted",
                            "trait": trait,
                        })

        # Canonical position is private bookkeeping, never resident-facing knowledge.
        physical_place = (ep.get("residents") or {}).get(res_id, {}).get("ending_place")
        if physical_place == tu.SOMEWHERE_ELSE:
            # Never stranded between nights: no starting place, and one gentle cue at the next Opening.
            res_led["last_physical_place"] = None
            res_led[tu.AFTER_KEY] = ep["residents"][res_id].get("somewhere")
        elif physical_place:
            res_led["last_physical_place"] = physical_place

        # Resident map edits are subjective, not validated against the world map.
        world_tbl = ch.setdefault("world", {})
        try:
            current_map = vrmap.entries(ch, res_id)
            updated_map, map_changes = vrmap.apply_edits(
                current_map, rep.get("known_places") or {"append": [], "revise": []},
                resident=res_id, episode=episode_num, allowed=set(rep.get("_map_allowed") or []),
                known_residents=set(r_slice.get("eligible_relationship_targets") or []),
            )
            world_tbl["known_places"] = updated_map
            map_changes.extend(vrmap.dedupe_spatial_relationships(updated_map))
            map_history = res_led.setdefault("map_history", [])
            vrmap.add_history(map_history, (code_map_history or {}).get(res_id) or [])
            known_ids = {h.get("id") for h in map_history}
            for place in current_map:
                baseline = vrmap.history_baseline(place)
                if baseline is not None and place.get("id") not in known_ids:
                    map_history.append(baseline)
            map_history.extend(map_changes)
        except ValueError as exc:
            hard_errors.append(f"chronicler.resident.{res_id}: invalid known_places: {exc}")

        # Standing world knowledge (`append` + numbered `revise`, preserving housemate seedling anchor)
        prev_knowledge = list(world_tbl.get("knowledge") or [])
        wk_obj = rep.get("world_knowledge") if isinstance(rep.get("world_knowledge"), dict) else {}
        next_knowledge, wk_counts = apply_numbered_edits(
            prev_knowledge,
            append=[*(wk_obj.get("append") or []), *(item for item in promotions if item["field"] == "world_knowledge")],
            revise=wk_obj.get("revise"),
            remove=wk_obj.get("remove"),
            label=f"{res_id}.world.knowledge",
            soft_adjustments=soft_adjustments,
        )
        if vcast.lives_here(res_id) and not any("seedling" in k.lower() for k in next_knowledge):
            seedling_bullet = next((k for k in prev_knowledge if "seedling" in k.lower()), None)
            if seedling_bullet:
                next_knowledge.insert(min(1, len(next_knowledge)), seedling_bullet)
                soft_adjustments.append(f"{res_id}: preserved foundational potted-seedling bullet in world.knowledge")
        if next_knowledge != prev_knowledge:
            notes.append(
                f"world.knowledge (+{wk_counts['appended']} appended, {wk_counts['revised']} revised -> {len(next_knowledge)} items)"
            )
        world_tbl["knowledge"] = next_knowledge

        # A shape-taker's form_vocabulary growth (`append` + numbered `revise`)
        fv_obj = rep.get("form_vocabulary") if isinstance(rep.get("form_vocabulary"), dict) else {}
        if fv_obj.get("append") or fv_obj.get("revise"):
            if not vcast.takes_shapes(res_id):
                soft_adjustments.append(f"{res_id}: ignored form_vocabulary edits (it takes no shapes)")
            else:
                body_tbl = ch.setdefault("body", {})
                prev_forms = list(body_tbl.get("form_vocabulary") or [])
                next_forms, fv_counts = apply_numbered_edits(
                    prev_forms,
                    append=fv_obj.get("append"),
                    revise=fv_obj.get("revise"),
                    clean_item=lambda s: re.sub(r"^category:\s*description:\s*", "", s.strip(), flags=re.I),
                    label=f"{res_id}.form_vocabulary",
                    soft_adjustments=soft_adjustments,
                )
                if next_forms != prev_forms:
                    body_tbl["form_vocabulary"] = next_forms
                    notes.append(
                        f"form_vocabulary (+{fv_counts['appended']} appended, {fv_counts['revised']} revised -> {len(next_forms)})"
                    )
                    for f_item in next_forms:
                        if f_item not in prev_forms:
                            evolution_events.append({
                                "episode": episode_num,
                                "resident": res_id,
                                "kind": "form_vocabulary_added",
                                "form": f_item,
                            })

        # Directional relationships
        rels_tbl = copy.deepcopy(ch.get("relationships") or {})
        eligible_targets = set(r_slice["eligible_relationship_targets"])
        for ru in rep.get("relationship_updates") or []:
            if not isinstance(ru, dict):
                continue
            who = ru.get("who", "")
            if who not in characters or who == res_id:
                hard_errors.append(f"chronicler.resident.{res_id}: invalid relationship target {who!r}")
                continue
            if who not in eligible_targets:
                hard_errors.append(
                    f"chronicler.resident.{res_id}: relationship update toward unencountered resident {who!r}"
                )
                continue
            if vgrowth.blank_new_relationship(ru, rels_tbl):
                soft_adjustments.append(f"{res_id} -> {who}: skipped blank relationship update")
                continue
            is_new = who not in rels_tbl
            prev_rel = rels_tbl.get(who) or {}
            prev_close = int(prev_rel.get("closeness", 0))
            delta_obj = ru.get("closeness_delta")
            raw_delta = int(delta_obj.get("value", 0)) if isinstance(delta_obj, dict) else int(delta_obj or 0)
            if is_new:
                if raw_delta != 0:
                    soft_adjustments.append(
                        f"{res_id} -> {who}: first meeting starts at closeness 0 (adjusted requested delta {raw_delta:+d})"
                    )
                new_close = 0
            else:
                step = max(-1, min(1, raw_delta))
                if step != raw_delta:
                    soft_adjustments.append(
                        f"{res_id} -> {who}: limited closeness_delta from {raw_delta:+d} to {step:+d}"
                    )
                unclamped = prev_close + step
                new_close = max(-2, min(3, unclamped))
                if new_close != unclamped:
                    soft_adjustments.append(
                        f"{res_id} -> {who}: kept closeness within [-2, +3] at {new_close:+d}"
                    )

            prev_ways = list(prev_rel.get("ways") or [])
            ways_clean, _ = apply_numbered_edits(
                prev_ways,
                append=ru.get("ways_append"),
                revise=ru.get("ways_revise"),
                remove=ru.get("ways_remove"),
                label=f"{res_id}->relationships.{who}.ways",
                soft_adjustments=soft_adjustments,
            )

            regard_obj = ru.get("regard")
            regard_str = str((regard_obj.get("text") if isinstance(regard_obj, dict) else regard_obj) or prev_rel.get("regard") or "").strip()
            new_rel: dict[str, Any] = copy.deepcopy(prev_rel)
            if vcast.lives_here(res_id) and vcast.lives_here(who):
                new_rel["group"] = "housemate"
            new_rel["regard"] = regard_str
            new_rel["ways"] = ways_clean
            new_rel["closeness"] = new_close
            rels_tbl[who] = new_rel

            if is_new or new_close != prev_close or ways_clean != prev_ways or regard_str != prev_rel.get("regard"):
                tag = "new relationship" if is_new else f"closeness {prev_close:+d}->{new_close:+d}"
                notes.append(f"relationship -> {who} ({tag}, {len(ways_clean)} way(s))")
                evolution_events.append({
                    "episode": episode_num,
                    "resident": res_id,
                    "kind": "relationship_new" if is_new else "relationship_updated",
                    "toward": who,
                    "closeness_before": None if is_new else prev_close,
                    "closeness_after": new_close,
                    "ways_count": len(ways_clean),
                })
        if rels_tbl:
            ch["relationships"] = rels_tbl
        else:
            ch.pop("relationships", None)

        # Carry only the Narrator's saved end-of-episode conditions. Older
        # episode artifacts lack this snapshot; keep legacy countdown behavior.
        snapshot = (ep.get("residents") or {}).get(res_id, {}).get("condition_carryover")
        res_led["conditions"] = copy.deepcopy(snapshot) if isinstance(snapshot, list) else surviving_conds

        j_obj = r_slice.get("journal") or {}
        j_entry = str(j_obj.get("entry") or "").strip()
        j_lingers = str(j_obj.get("what_lingers") or "").strip()
        current_journal = (
            {
                "episode": episode_num,
                "place": str(r_slice.get("ending_place") or "?"),
                "entry": j_entry,
                "what_lingers": j_lingers,
            } if j_entry else None
        )
        res_led["recent_journals"] = _recent_resident_journals(
            prior_ledger, res_id, list(res_led.get("recent_journals") or res_led.get("recent_episodes") or []), current_journal,
        )
        res_led.pop("recent_episodes", None)
        res_led["story_arc"] = story_arc_str
        res_led.pop("where_things_stand", None)

        resident_change_notes[res_id] = notes

    # ---- 2. Validate & apply World Chronicler + Story Chronicler replies ----
    prior_ws = copy.deepcopy(next_ledger.get("world_state") or default_world_state())

    if story_reply is not None:
        if not isinstance(story_reply, dict) or "episode_story" not in story_reply:
            soft_adjustments.append("Storyteller reply held: missing episode_story")
            episode_digest = ""
        else:
            episode_digest = _strip_leading_md_heading(str(story_reply.get("episode_story") or ""))
            if not episode_digest:
                soft_adjustments.append("Storyteller reply held: empty episode_story")
            story_errors: list[str] = []
            _check_story_dates("storyteller", [episode_digest], story_errors)
            if story_errors:
                soft_adjustments.extend(story_errors)
                episode_digest = ""
    elif isinstance(world_reply, dict) and "episode_digest" in world_reply:
        episode_digest = _strip_leading_md_heading(str(world_reply.get("episode_digest") or ""))
    elif not ep.get("no_residents"):
        soft_adjustments.append("Storyteller reply unavailable; continuity can still be staged")
        episode_digest = ""
    else:
        episode_digest = ""

    if reused_world is not None:
        for key in ("world_state", "active_deep_signal", "pending_deep_reply"):
            next_ledger[key] = copy.deepcopy(reused_world["ledger"][key])
        proposals.extend(reused_world["summary"]["proposals"])
        world_md = reused_world["world_md"]
    elif not isinstance(world_reply, dict):
        hard_errors.append("world passes: missing confirmed world replies")
        world_md = ""
    else:
        # Both world passes confirmed and validated their own replies; apply them
        # together here so nothing reaches the ledger before both confirm.
        w_req = ("world_entries", "open_mysteries", "emerging_themes", "deep_signal_update", "world_proposals")
        w_missing = [k for k in w_req if k not in world_reply]
        if w_missing:
            hard_errors.append(f"world passes: missing required field(s) {w_missing}")
        entries = copy.deepcopy(prior_ws.get("world_entries") or [])
        mysteries = vworld.normalize_items(prior_ws.get("open_mysteries"))
        themes = vworld.normalize_items(prior_ws.get("emerging_themes"))
        # A ledger from before world_developing_notes existed has none yet.
        world_notes = vworld.normalize_notes(prior_ws.get("world_developing_notes"))
        if not w_missing:
            # Pass 2 already enforced the three-episode rule on new theme changes;
            # standing themes from earlier episodes are carried as they are.
            try:
                episode_id = f"episode-{episode_num:03d}"
                entries = apply_world_entries_ops(entries, world_reply["world_entries"], episode_id=episode_id,
                                                  linger_places=linger_places, places=place_map,
                                                  presence_checks=world_reply.get("presence_checks", ()))
                # G6: phenomena unseen for their span, as the world passes computed them.
                entries = apply_code_fades(entries, world_reply.get("code_fades"), episode_id)
                mysteries = vworld.apply_growth_ops(mysteries, world_reply["open_mysteries"])
                # A promoted note becomes a new theme carrying the note's experiences; the note is quieted.
                promoted = vworld.promoted_themes(world_notes, world_reply.get("world_developing_notes"))
                world_notes = vworld.apply_notes_ops(world_notes, world_reply.get("world_developing_notes"))
                themes = vworld.apply_growth_ops(themes, world_reply["emerging_themes"])
                themes.extend({**theme, "history": []} for theme in promoted)
            except (KeyError, TypeError, IndexError, ValueError) as exc:
                hard_errors.append(f"world passes: cannot apply confirmed changes ({exc})")

        dsu = world_reply.get("deep_signal_update") or {}
        active_sig = (dsu.get("active_signal_for_diviner") or "").strip() or None
        pending_rep = (dsu.get("pending_reply_for_away_anglerfish") or "").strip() or None

        # Safeguard: a signal sent in a journal tonight is never dropped
        ang_journal_sig = None
        signaller = vcast.signaller(active_ids)
        if signaller:
            ang_j = (ep["residents"].get(signaller) or {}).get("journal") or {}
            ang_journal_sig = (ang_j.get("deep_signal") or "").strip() or None
        if ang_journal_sig and not active_sig:
            active_sig = ang_journal_sig
            soft_adjustments.append("world: preserved Anglerfish's journal deep_signal in active_signal_for_diviner")

        if signaller:
            # Being here, it receives deep happenings directly; clear any old pending_deep_reply
            if pending_rep:
                soft_adjustments.append(
                    "world: cleared pending_reply_for_away_anglerfish because Anglerfish was active this episode"
                )
                pending_rep = None
            next_ledger["pending_deep_reply"] = None
        else:
            next_ledger["pending_deep_reply"] = pending_rep
        next_ledger["active_deep_signal"] = active_sig
        next_ledger["world_state"] = {
            "world_entries": entries,
            "open_mysteries": mysteries,
            "emerging_themes": themes,
            "world_developing_notes": world_notes,
        }

        _check_story_dates(
            "world passes",
            [*(e.get("text", "") for e in active_world_entries(entries)), *(m["text"] for m in vworld.active_items(mysteries)),
             *(t["text"] for t in vworld.active_items(themes)), *(n["text"] for n in vworld.active_notes(world_notes)),
             active_sig or "", pending_rep or ""],
            hard_errors,
        )

        # Structural proposals are report-only: listed in the episode report
        # and the durable evolution log, never applied.
        for wp in world_reply.get("world_proposals") or []:
            if isinstance(wp, dict) and str(wp.get("proposal", "")).strip():
                proposals.append({
                    "scope": "world",
                    "kind": wp.get("kind", "world"),
                    "name": str(wp.get("name", "")).strip(),
                    "proposal": str(wp["proposal"]).strip(),
                    "why": str(wp.get("why", "")).strip(),
                    "experiences": copy.deepcopy(wp.get("experiences") or []),
                })

        world_md = render_world_state_md(
            block_text,
            episode_num=episode_num,
            world_entries=entries,
            mysteries=mysteries,
            active_deep_signal=active_sig,
            emerging_themes=themes,
        )

    # ---- 3. Render `state/<char>.md` (including away Anglerfish if pending_deep_reply arrived) ----
    for res_id in active_ids:
        r_led = (next_ledger.get("residents") or {}).get(res_id)
        if not r_led:
            continue
        new_resident_states[res_id] = render_resident_state_md(
            block_text,
            story_arc=r_led.get("story_arc") or "",
            lingering_pulls=r_led.get("lingering_pulls") or [],
            recent_journals=r_led.get("recent_journals") or [],
            pending_deep_reply=next_ledger.get("pending_deep_reply") if vcast.sends_signals(res_id) else None,
        )

    away_signaller = vcast.signaller(away_ids)
    if away_signaller and next_ledger.get("pending_deep_reply"):
        ang_led = next_ledger["residents"].setdefault(away_signaller, {
            "conditions": [],
            "lingering_pulls": [],
            "recent_journals": [],
        })
        ang_arc = ang_led.get("story_arc") or ang_led.get("where_things_stand") or block_text["story_start"]["resident_deep"]
        new_resident_states[away_signaller] = render_resident_state_md(
            block_text,
            story_arc=ang_arc,
            lingering_pulls=ang_led.get("lingering_pulls") or [],
            recent_journals=ang_led.get("recent_journals") or ang_led.get("recent_episodes") or [],
            pending_deep_reply=next_ledger["pending_deep_reply"],
        )
        note = "queued pending_deep_reply while away"
        if note not in resident_change_notes.setdefault(away_signaller, []):
            resident_change_notes[away_signaller].append(note)

    # Resident Markdown comes from the archived pass. The Anglerfish note can contain
    # the current world's pending reply, so regenerate that projection from the combined state.
    if reused_residents is not None:
        new_resident_states.update({
            rid: state for rid, state in reused_residents["resident_md"].items() if not vcast.sends_signals(rid)
        })

    # ---- 4. Serialize modified `<char>.toml` files & verify TOML round-trip ----
    rendered_char_tomls: dict[str, str] = {}
    for res_id, updated_data in next_characters.items():
        # `force_render`: sheets that gained a wandered place before the passes (apply_wandered_places).
        if updated_data == characters[res_id] and res_id not in (force_render or ()):
            continue
        try:
            rendered_char_tomls[res_id] = dump_character_toml(
                updated_data,
                shared_rules,
                original_text=original_char_texts.get(res_id, ""),
            )
        except Exception as exc:
            hard_errors.append(f"TOML serialization failed for {res_id}.toml: {exc}")

    if reused_residents is not None:
        rendered_char_tomls.update(reused_residents["character_tomls"])

    return {
        "episode": episode_num,
        "episode_digest": episode_digest,
        "world_md": world_md,
        "resident_states_md": new_resident_states,
        "rendered_char_tomls": rendered_char_tomls,
        "next_characters": next_characters,
        "next_ledger": next_ledger,
        "resident_change_notes": resident_change_notes,
        "evolution_events": evolution_events,
        "proposals": proposals,
        "validation": {
            "passed": len(hard_errors) == 0,
            "hard_errors": hard_errors,
            "soft_adjustments": soft_adjustments,
            "proposal_count": len(proposals),
        },
    }


def _unified_diff(before: str, after: str, rel_path: str) -> str:
    if before == after:
        return ""
    return "".join(difflib.unified_diff(
        before.splitlines(keepends=True),
        after.splitlines(keepends=True),
        fromfile=f"before/{rel_path}",
        tofile=f"after/{rel_path}",
        n=2,
    ))


# ============================================================================
# Rollback & Atomic Apply to `world/`
# ============================================================================

def restore_archive_before(story_dir: Path, worldbuilding_dir: Path, episode_num: int) -> list[str]:
    """Restore `world/` files from `world/story/archive/episode-NNN/before/` for clean re-application or rollback."""
    arch_dir = Path(story_dir) / "archive" / f"episode-{episode_num:03d}"
    before_dir = arch_dir / "before"
    manifest_path = before_dir / "manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"No archive snapshot manifest at {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    restored: list[str] = []
    roots = {"story": Path(story_dir), "worldbuilding": Path(worldbuilding_dir)}

    for item in manifest.get("files") or []:
        root = roots[item["root"]]
        rel = item["rel_path"]
        dest = root / rel
        if item["existed_before"]:
            src = before_dir / item["root"] / rel
            _atomic_write_text(dest, src.read_text(encoding="utf-8"))
            restored.append(f"restored {item['root']}/{rel}")
        elif dest.exists():
            dest.unlink()
            restored.append(f"removed newly-created {item['root']}/{rel}")

    mem_file = vm.episode_file(story_dir, episode_num)
    if manifest.get("created_memory_file") and mem_file.exists():
        mem_file.unlink()
        restored.append(f"removed {mem_file.name}")
    return restored


def _apply_to_world(
    *,
    story_dir: Path,
    worldbuilding_dir: Path,
    prepared: dict[str, Any],
    memory_records: list[dict[str, Any]],
    summary_for_archive: dict[str, Any],
    embedder: vm.OllamaEmbedder | None,
    force: bool,
) -> dict[str, Any]:
    episode_num = int(prepared["episode"])
    cur_ledger = load_ledger(story_dir)
    arch_dir = story_dir / "archive" / f"episode-{episode_num:03d}"
    before_dir = arch_dir / "before"

    if int(cur_ledger.get("last_episode", 0)) >= episode_num:
        if force:
            raise RuntimeError("This episode is already applied; force reapplication of an applied episode is disabled until it can be staged and committed without rewinding live story state.")
        raise RuntimeError(f"Episode {episode_num} is already applied (ledger last_episode={cur_ledger['last_episode']}).")

    # Build exact list of target files to snapshot before touching `world/`
    targets: list[tuple[str, str, str]] = [
        ("story", "state/world.md", prepared["world_md"]),
        ("story", "state/ledger.json", json.dumps(prepared["next_ledger"], ensure_ascii=False, indent=1) + "\n"),
    ]
    for rel_path, text in prepared.get("place_state", {}).items():
        targets.append(("story", rel_path, text))
    for res_id, md_text in sorted(prepared["resident_states_md"].items()):
        targets.append(("story", f"state/{res_id}.md", md_text))
    for res_id, toml_text in sorted(prepared["rendered_char_tomls"].items()):
        targets.append(("worldbuilding", f"characters/{res_id}.toml", toml_text))

    # Summary and evolution are part of the same transaction as state and memory.
    targets.append(("story", f"archive/episode-{episode_num:03d}/chronicler-summary.json", json.dumps(summary_for_archive, ensure_ascii=False, indent=1) + "\n"))
    if prepared["evolution_events"] or prepared["proposals"]:
        evo_path = story_dir / "archive" / "evolution-log.jsonl"
        evo_text = evo_path.read_text(encoding="utf-8") if evo_path.exists() else ""
        for ev in prepared["evolution_events"]:
            evo_text += json.dumps(ev, ensure_ascii=False) + "\n"
        for prop in prepared["proposals"]:
            # The proposal keeps its own kind; the event is named separately so it is not overwritten.
            evo_text += json.dumps({"episode": episode_num, "event": "proposal_flagged", **prop}, ensure_ascii=False) + "\n"
        targets.append(("story", "archive/evolution-log.jsonl", evo_text))

    roots = {"story": story_dir, "worldbuilding": worldbuilding_dir}
    if before_dir.exists():
        index = 1
        while (arch_dir / f"before-previous-{index}").exists():
            index += 1
        before_dir.rename(arch_dir / f"before-previous-{index}")
    before_dir.mkdir(parents=True, exist_ok=True)

    mem_path = vm.episode_file(story_dir, episode_num)
    manifest_files: list[dict[str, Any]] = []
    for root_key, rel_path, _ in targets:
        live_path = roots[root_key] / rel_path
        existed = live_path.exists()
        manifest_files.append({"root": root_key, "rel_path": rel_path, "existed_before": existed})
        if existed:
            snap_path = before_dir / root_key / rel_path
            _atomic_write_text(snap_path, live_path.read_text(encoding="utf-8"))
    # Memory files can already exist; snapshot them as well as newly created files.
    # A record can belong to an earlier night (a place's replaced version), so every file they go into counts.
    for path in sorted({mem_path, *(vm.episode_file(story_dir, record["episode"]) for record in memory_records)}):
        mem_rel = path.relative_to(story_dir).as_posix()
        manifest_files.append({"root": "story", "rel_path": mem_rel, "existed_before": path.exists()})
        if path.exists():
            _atomic_write_text(before_dir / "story" / mem_rel, path.read_text(encoding="utf-8"))
    _write_json(before_dir / "manifest.json", {
        "episode": episode_num,
        "created_memory_file": not mem_path.exists(),
        "files": manifest_files,
    })

    # 1. Commit & embed RAG memory records first (validates all records atomically before writing)
    committed_ids: list[str] = []
    try:
        if memory_records:
            committed_ids = vm.append_records(story_dir, memory_records, embedder=embedder)

        # 2. Write standing state files and modified `<char>.toml` files atomically
        for root_key, rel_path, new_text in targets:
            _atomic_write_text(roots[root_key] / rel_path, new_text)
    except Exception:
        restore_archive_before(story_dir, worldbuilding_dir, episode_num)
        raise

    return {"committed_memory_count": len(committed_ids), "archive_dir": str(arch_dir)}


# ============================================================================
# Main Runner: `run_chronicler`
# ============================================================================

def _default_ollama_caller(model: str, num_ctx: int, temperature: float, think: bool) -> ModelCaller:
    def call(label: str, messages: list[dict], schema: dict) -> dict:
        vc.about_to_ask(label)
        resp = vc.call_ollama(model, messages, num_ctx, vworld.temperature_for(label, temperature), think, schema=schema)
        content = resp.get("message", {}).get("content", "")
        sec = round((resp.get("total_duration") or 0) / 1e9, 1)
        try:
            parsed = json.loads(content)
        except ValueError as exc:
            if label not in (vworld.PRESENCE_LABEL, vworld.PRESENCE_LABEL + ".retry"):
                raise RuntimeError(f"{label} did not return valid JSON ({sec}s): {content[:300]!r}") from exc
            parsed = None  # Keep the full malformed reply for the presence check's own retry log.
        return {"parsed": parsed, "raw": resp, "seconds": sec}
    return call


def _episode_divination_path(ep: dict, ep_dir: Path) -> Path | None:
    src = ep.get("source") or ""
    candidates = [
        ep_dir / vd.HANDOFF_FILE,
        REPO / src / vd.HANDOFF_FILE,
        REPO / src,
        REPO.parent / src,
    ]
    return next((path for path in candidates if path.is_file()), None)


def _resolve_divination_for_episode(ep: dict[str, Any], ep_dir: Path) -> dict[str, Any]:
    path = _episode_divination_path(ep, ep_dir)
    if path:
        return json.loads(path.read_text(encoding="utf-8"))
    src = ep.get("source") or ""
    if src == "sample" or src.endswith("sample-divination.json"):
        return vn.sample_divination()
    raise FileNotFoundError(f"Could not locate divination JSON for episode source {src!r}")


def _stage_carry_state(ep, divination, prior_ledger, prepared, places, chron_dir, embedder):
    carried = prior_ledger.get("live_happenings") or []
    next_ledger = prepared["next_ledger"]
    happenings, decisions = vcarry.link_entries(
        divination.get("happenings") or [], vcarry.happening_endings(ep),
        next_ledger["world_state"]["world_entries"], places,
        {rid: info.get("ending_place") for rid, info in (ep.get("residents") or {}).items()},
        f"episode-{int(ep['episode']):03d}", embedder)
    live, rolls = vcarry.next_live_happenings({**ep, "happenings": happenings}, divination,
                                             carried, places, rules=vdice.load_rules())
    next_ledger["live_happenings"] = live
    next_ledger["last_returning_thread"] = next((h["returning_thread"] for h in happenings
                                                if h.get("returning_thread")), None)
    _write_json(chron_dir / "run.json", {"episode": ep["episode"], "dice_rolls": rolls,
                                       "live_happenings": live, "last_returning_thread": next_ledger["last_returning_thread"],
                                       "happening_entry_links": decisions})
    _write_json(chron_dir / "dice-rolls.json", {"seed": ep.get("dice_seed", divination.get("dice_seed", ep["episode"])),
                                              "rules_file": "rules/dice.toml", "rolls": rolls})
    return decisions


class CallFailure(RuntimeError):
    """A Chronicler call that stayed invalid after its retry (or whose draft loop failed).

    ``contained`` is True when only this call's changes need dropping (the model's
    reply failed); False for a structural failure, which holds the episode.
    ``attempts`` holds every model attempt of the call for the failure dossier.
    """

    def __init__(self, message: str, *, label: str, kind: str, contained: bool, errors: list[str],
                 attempts: list[dict[str, Any]]) -> None:
        super().__init__(message)
        self.label, self.kind, self.contained = label, kind, contained
        self.errors, self.attempts = list(errors), attempts


def _empty_resident_growth() -> dict[str, Any]:
    """A growth reply with no changes, so a resident whose growth was dropped still gets code bookkeeping."""
    return {"set_aside": [], "developing_notes": {op: [] for op in vnotes.OPERATIONS},
            "world_knowledge": {"append": [], "attach_experience": [], "revise": [], "remove": []},
            "known_places": {"append": [], "revise": []}, "relationship_updates": [],
            "emergent_traits": {"append": [], "attach_experience": [], "revise": [], "remove": []},
            "form_vocabulary": {"append": [], "revise": []}, "_map_allowed": []}


def _call_failure(label: str, exc: vdrafts.DraftLoopError, attempts: list[dict[str, Any]]) -> CallFailure:
    return CallFailure(str(exc), label=label, kind=exc.kind, contained=vdrafts.containable(exc),
                       errors=exc.errors or [str(exc)], attempts=attempts)


def _raw_content(res: Any) -> str | None:
    raw = res.get("raw") if isinstance(res, dict) else None
    message = raw.get("message") if isinstance(raw, dict) else None
    content = message.get("content") if isinstance(message, dict) else None
    return content if isinstance(content, str) else None


def _call_with_one_retry(
    caller: ModelCaller,
    label: str,
    base_messages: list[dict[str, str]],
    schema: dict[str, Any],
    quick_check: Callable[[dict[str, Any]], list[str]],
    attempts: list[dict[str, Any]] | None = None,
    retry_section: str = "chronicler",
    standing: dict[str, Any] | None = None,
    probe: Callable[[dict[str, Any]], list[str]] | None = None,
) -> tuple[dict[str, Any] | None, float, list[str]]:
    """Call the model, retrying at most once if JSON parsing or a quick structural/privacy check fails.

    The second ask is only for the entries that did not pass: the others are kept word for word, and the
    answer joins them (``venus_reply_parts``). The whole reply is asked for again only when it could not be
    read, or when the broken entry cannot be told from the rest (then the attempt says ``asked_for_all``).
    ``standing`` gives the value of each field that is one whole value; ``probe`` is the check to look for
    broken entries with, when ``quick_check`` must not be run more often than it is asked. The second ask's
    form has only the boxes that hold something broken, and any the errors name.
    When ``attempts`` is given, each attempt's label, messages, reply and errors are appended to it. ``reply``
    is the joined one after a second ask for a part; ``raw`` is always what the model sent.
    """
    total_sec = 0.0
    last_errors: list[str] = []
    messages, asked_schema = list(base_messages), schema
    kept: dict[str, Any] | None = None
    broken_whole: list[str] = []

    def log(attempt: int, sent: list[dict], reply: Any, raw: str | None, errors: list[str]) -> None:
        if attempts is not None:
            attempts.append({"base": label, "call": label if attempt == 1 else f"{label}.retry",
                             "messages": copy.deepcopy(sent), "reply": copy.deepcopy(reply), "raw": raw,
                             "errors": list(errors)})

    for attempt in (1, 2):
        try:
            res = caller(label if attempt == 1 else f"{label}.retry", messages, asked_schema)
            total_sec += float(res.get("seconds") or 0.0)
            parsed = res["parsed"]
        except Exception as exc:
            if vc.was_cut_off(exc) or "WinError 10060" in str(exc) or "Connection refused" in str(exc):
                raise RuntimeError(f"Ollama {'request was refused' if isinstance(exc, urllib.error.HTTPError) else 'connection failed'} during {label}: {exc}") from exc
            last_errors = [f"{label} attempt {attempt} failed: {exc}"]
            log(attempt, messages, None, str(exc), last_errors)
            if attempt == 1:
                messages = list(base_messages) + [
                    {"role": "user", "content": vctx.load_block_text()[retry_section]["retry_parse_failed"].format(exc=exc)}
                ]
                continue
            return None, round(total_sec, 1), last_errors

        if kept is not None and isinstance(parsed, dict):
            asked_for = {field: value for field, value in parsed.items() if field in asked_schema["properties"]}
            parsed = vparts.join(kept, asked_for, whole=broken_whole)
        try:
            errs = quick_check(parsed) if isinstance(parsed, dict) else [f"{label}: expected JSON object"]
        except (TypeError, ValueError, KeyError) as exc:
            errs = [f"{label}: invalid response structure ({exc})"]
        log(attempt, messages, parsed, _raw_content(res), errs)
        if not errs:
            return parsed, round(total_sec, 1), []
        last_errors = errs
        if attempt == 1:
            if isinstance(parsed, dict):
                try:
                    looked_for = errs if probe is None else probe(parsed) or errs
                    kept = vparts.sound_part(parsed, looked_for, probe or quick_check, standing=standing)
                except (TypeError, ValueError, KeyError, AttributeError, IndexError):
                    kept = None   # not even the shape of a reply
            if kept is not None:
                broken_whole = [field for field in standing or {} if kept.get(field) != parsed.get(field)]
                # Shown its whole draft and every box, Gemma copies the draft out again.
                asked_schema = vparts.form_to_mend(schema, parsed, kept, errs, closed=set(standing or {}) - set(broken_whole))
            elif attempts is not None:
                attempts[-1]["asked_for_all"] = True
            retry_reply = parsed
            if isinstance(parsed, dict) and "set_aside" in parsed:
                retry_reply = {key: value for key, value in parsed.items() if key != "set_aside"}
            messages = list(base_messages) + [
                {"role": "assistant", "content": json.dumps(retry_reply, ensure_ascii=False)},
                {"role": "user", "content": vctx.load_block_text()[retry_section]["retry_part" if kept is not None else "retry_check_failed"].format(
                    issues="- " + "\n- ".join(errs))},
            ]
    return parsed if isinstance(locals().get("parsed"), dict) else None, round(total_sec, 1), last_errors


def _without_repeated_arc_appends(reply: dict) -> tuple[dict, list[str]]:
    def sentences(text: str) -> list[str]:
        return re.split(r"(?<=[.!?])\s+", text.strip())

    def words(text: str) -> list[str]:
        return re.findall(r"\w+(?:'\w+)?", text.casefold().replace("’", "'"))

    def repeats(line: list[str], revise: list[str]) -> bool:
        if not line:
            return False
        if line == revise:
            return True
        negation = {"no", "not", "never", "nothing", "without"}
        if [w for w in line if w in negation or w.endswith("n't")] != [
            w for w in revise if w in negation or w.endswith("n't")
        ]:
            return False
        line_text, revise_text = " ".join(line), " ".join(revise)
        if f" {line_text} " in f" {revise_text} ":
            return True
        if len(line) < 5:
            return False
        return (difflib.SequenceMatcher(None, line, revise, autojunk=False).ratio() >= 0.86
                and difflib.SequenceMatcher(None, line_text, revise_text, autojunk=False).ratio() >= 0.92)

    arc = reply["arc"]
    revised = [words(sentence) for item in arc["revise"] for sentence in sentences(item["text"])]
    if not revised:
        return reply, []
    appends, adjustments = [], []
    for item in arc["append"]:
        original = sentences(item["text"])
        kept = [sentence for sentence in original if not any(repeats(words(sentence), rev) for rev in revised)]
        if kept == original:
            appends.append(item)
            continue
        if kept:
            appends.append({**item, "text": " ".join(kept)})
        adjustments.append(f"arc.append: omitted text already in this reply's arc.revise from {item['text']!r}")
    return {**reply, "arc": {**arc, "append": appends}}, adjustments


def _record_continuity(
    caller: ModelCaller, label: str, prompt: str, scope: dict[str, Any], episode: int,
    failure_path: Path | None = None,
    resident_journal: str | None = None,
    attempts: list[dict[str, Any]] | None = None,
    soft_adjustments: list[str] | None = None,
) -> tuple[dict[str, Any], dict[str, Any], float, str]:
    """Record one sealed perspective; hold the run on invalid history or evidence."""
    ep_id = f"episode-{episode:03d}"
    prior_records = list(scope.get("episodes") or [])
    by_id = {r["id"]: r for r in prior_records}
    allowed = {r["id"] for r in recent_history(prior_records, limit=_recent_window())} | {ep_id}
    resident = resident_journal is not None
    if resident:
        by_id = {key: _resident_history_record(record) for key, record in by_id.items()}
    system = prompt + _history_prompt(scope, episode, journals_only=resident)
    if resident and not resident_journal.strip():
        raise RuntimeError(f"{label}: resident journal entry is empty; cannot save the recent episode")
    request = ("Return your historical arc edits as JSON, or request earlier episodes before deciding."
               if resident else "Write this episode's record and any historical arc edits as JSON, or request earlier episodes before deciding.")
    msgs = [{"role": "system", "content": system}, {"role": "user", "content": request}]
    schema = continuity_record_schema(include_episode_record=not resident)

    def check(obj: dict[str, Any]) -> list[str]:
        errors: list[str] = []
        lookup = obj.get("lookup_episodes")
        if not isinstance(lookup, list) or any(not isinstance(x, str) or x not in by_id for x in lookup):
            return ["lookup_episodes must contain available earlier episode IDs"]
        if lookup and not resident:
            return []
        if not resident and (not isinstance(obj.get("episode_record"), str) or not obj["episode_record"].strip()):
            errors.append("episode_record must be nonempty")
        arc = obj.get("arc")
        if not isinstance(arc, dict) or not isinstance(arc.get("append"), list) or not isinstance(arc.get("revise"), list):
            errors.append("arc must contain append and revise arrays")
        else:
            requested_ids = set() if resident else ({x for x in (obj.get("lookup_episodes") or []) if isinstance(x, str)} & set(by_id) if isinstance(obj.get("lookup_episodes"), list) else set())
            _, history_errors = apply_history_edits(scope.get("arc") or [], append=arc["append"], revise=arc["revise"], allowed_evidence=allowed | requested_ids)
            errors.extend(history_errors)
            _check_story_dates(label, [obj.get("episode_record", ""), *[x.get("text", "") for x in arc["append"] + arc["revise"] if isinstance(x, dict)]], errors)
        return errors

    if resident:
        requested_before: set[str] = set()

        def resolve_record(obj: dict[str, Any]) -> list[dict[str, Any]]:
            ids = obj["lookup_episodes"]
            if len(set(ids)) != len(ids) or any(x in requested_before for x in ids):
                raise ValueError("earlier episode requested again; run held")
            requested_before.update(ids)
            allowed.update(ids)
            return [by_id[x] for x in ids]

        def preview_record(obj: dict[str, Any]) -> dict[str, Any]:
            arc, errors = apply_history_edits(scope.get("arc") or [], append=obj["arc"]["append"], revise=obj["arc"]["revise"], allowed_evidence=allowed)
            if errors:
                raise ValueError("; ".join(errors))
            return {"arc": arc}

        def validate_record(obj: dict[str, Any]) -> list[str]:
            return vgrowth.validate_schema(obj, schema) + check(obj)

        log = attempts if attempts is not None else []
        try:
            parsed, seconds, used_msgs = vdrafts.run_incremental_loop(
                label=label, messages=msgs,
                call=lambda name, messages, checker: _call_with_one_retry(caller, name, messages, schema, checker, attempts=log),
                check=validate_record, input_check=lambda obj: vgrowth.validate_schema(obj, schema), lookup_fields=["lookup_episodes"],
                resolve_lookups=resolve_record, preview=preview_record, verify=False,
                route_reply=lambda obj: (_without_repeated_arc_appends(obj)[0], []))
        except vdrafts.DraftLoopError as exc:
            if failure_path is not None:
                _write_json(failure_path, {"reply": exc.reply, "errors": exc.errors or [str(exc)], "messages": exc.messages})
            raise _call_failure(label, exc, log) from exc
        if soft_adjustments is not None:
            for attempt in log:
                if not attempt["errors"]:
                    _, adjustments = _without_repeated_arc_appends(attempt["reply"])
                    soft_adjustments.extend(adjustments)
        arc = preview_record(parsed)["arc"]
        updated = copy.deepcopy(scope)
        updated["arc"] = arc
        updated["episodes"] = [r for r in prior_records if r["id"] != ep_id] + [{"id": ep_id, "episode": episode, "text": resident_journal.strip()}]
        return updated, parsed, seconds, used_msgs[0]["content"]

    parsed, seconds, errors = _call_with_one_retry(caller, label, msgs, schema, check)
    if errors or parsed is None:
        if failure_path is not None:
            _write_json(failure_path, {"reply": parsed, "errors": errors, "prompt": msgs[0]["content"]})
        raise RuntimeError(f"{label} could not safely record continuity: " + "; ".join(errors))
    requested = parsed.get("lookup_episodes") or []
    requested_before: set[str] = set()
    while requested:
        new_ids = [item for item in dict.fromkeys(requested) if item not in requested_before]
        if not new_ids:
            raise RuntimeError(f"{label}: earlier episodes requested again without any new records; run held")
        requested_before.update(new_ids)
        extra = [by_id[x] for x in new_ids]
        allowed.update(new_ids)
        msgs[0]["content"] += "\n\n## Requested earlier records\n" + json.dumps(extra, ensure_ascii=False, indent=1)
        msgs[1]["content"] = "The requested earlier records are supplied above. You may request more, or return your final edits with lookup_episodes as []."
        parsed, second, errors = _call_with_one_retry(caller, label + ".with_history", msgs, schema, check)
        seconds += second
        if errors or parsed is None:
            if failure_path is not None:
                _write_json(failure_path, {"reply": parsed, "errors": errors, "prompt": msgs[0]["content"]})
            raise RuntimeError(f"{label} could not safely complete the requested history lookup: " + "; ".join(errors))
        requested = parsed.get("lookup_episodes") or []
    arc, errors = apply_history_edits(scope.get("arc") or [], append=parsed["arc"]["append"], revise=parsed["arc"]["revise"], allowed_evidence=allowed)
    if errors:
        raise RuntimeError(f"{label}: " + "; ".join(errors))
    updated = copy.deepcopy(scope)
    updated["arc"] = arc
    record_text = resident_journal.strip() if resident else parsed["episode_record"].strip()
    updated["episodes"] = [r for r in prior_records if r["id"] != ep_id] + [{"id": ep_id, "episode": episode, "text": record_text}]
    return updated, parsed, round(seconds, 1), msgs[0]["content"]


def _growth_with_history(caller: ModelCaller, label: str, messages: list[dict], schema: dict,
                         scope: dict[str, Any], quick_check: Callable[[dict, set[str]], list[str]],
                         failure_path: Path | None = None,
                         recalled_evidence: set[str] | None = None,
                         map_history: list[dict] | None = None,
                         resident_options: dict[str, Any] | None = None,
                         attempts: list[dict[str, Any]] | None = None) -> tuple[dict, float, str]:
    records = scope.get("episodes") or []
    by_id = {r["id"]: r for r in records}
    if resident_options is not None:
        by_id = {key: _resident_history_record(record) for key, record in by_id.items()}
    visible = {r["id"] for r in recent_history(records, limit=_recent_window())} | (recalled_evidence or set())
    msgs = copy.deepcopy(messages)
    msgs[0]["content"] += "\nAvailable earlier episode IDs for lookup: " + json.dumps(list(by_id)) + ". Request episodes in lookup_episodes; you may request more after reading them. Return [] when ready."
    history_by_id: dict[str, list[dict]] = {}
    links: dict[str, set[str]] = {}
    for item in map_history or []:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
            continue
        ident = item["id"]
        links.setdefault(ident, set())
        for parent in item.get("parents") or []:
            if isinstance(parent, str) and parent != ident:
                links[ident].add(parent)
                links.setdefault(parent, set()).add(ident)
    for ident in links:
        reached, pending = set(), [ident]
        while pending:
            current = pending.pop()
            if current in reached:
                continue
            reached.add(current)
            pending.extend(links.get(current, set()) - reached)
        history_by_id[ident] = [item for item in (map_history or []) if item.get("id") in reached]
    if map_history is not None:
        msgs[0]["content"] += "\nFor a map entry's resident-only change history, request its supplied ID and a zero-based page offset in lookup_map_history. Use [] when ready."

    if resident_options is not None:
        opts = resident_options
        seen_episodes: set[str] = set()
        seen_maps: set[tuple[str, int]] = set()
        seen_searches: set[str] = set()

        combined_schema = {**schema, "required": [k for k in schema.get("required", []) if k != "set_aside"]}
        block_text = opts.get("block_text") or vctx.load_block_text()
        sheet_evidence = {"history": scope.get("growth_history"), "name": opts.get("name"), "block_text": block_text}
        evidence_ctx = {"block_text": block_text, "block_text_used": set(),
                        "max_inline_experiences": config.continuity_settings().get("max_inline_experiences", 3)}
        existing_relationships = opts["character"].get("relationships") or {}
        recovered_relationships: set[str] = set()
        opts["contained_parts"] = []
        opts["note_extension_flags"] = []
        opts["soft_adjustments"] = []
        met_tonight = opts.get("met_tonight")

        def skip_relationship(rel: Any) -> bool:
            return (isinstance(rel, dict) and isinstance(rel.get("who"), str) and rel["who"] in opts["targets"]
                    and vgrowth.blank_new_relationship(rel, existing_relationships))

        def without_blank_relationships(obj: dict) -> dict:
            relationships = obj.get("relationship_updates")
            if isinstance(relationships, list):
                return {**obj, "relationship_updates": [rel for rel in relationships if not skip_relationship(rel)]}
            return obj

        def route_resident(obj: dict) -> tuple[dict, list]:
            draft, _ = vnotes.drop_unmet_extensions(without_blank_relationships(obj), opts["notes"], met_tonight,
                                                     opts["full_note_ids"])
            return {key: draft[key] for key in schema["properties"] if key in draft}, []

        def check_resident_schema(obj: dict[str, Any], contract: dict) -> list[str]:
            # Give every integer attachment index the numbered-item retry message.
            # The decoding schema still requires a positive index.
            errors = vgrowth.validate_schema(obj, contract, diagnose_attachment_indexes=True,
                                             parts=vparts.schema_parts("resident_growth"))
            if errors:
                # Include the same target and evidence errors on shape failures and combined drafts.
                try:
                    errors.extend(vgrowth.validate_growth(obj, visible, opts["character"], opts["resident"],
                                                          opts["targets"], **sheet_evidence))
                except (TypeError, ValueError, KeyError, AttributeError):
                    pass
                try:
                    vnotes.apply_edits(opts["notes"], obj.get("developing_notes"), allowed_episodes=visible,
                                       eligible_residents=opts["targets"], visible_quiet_ids=opts["full_note_ids"])
                except (TypeError, ValueError, KeyError) as exc:
                    errors.append(vparts.PartError(str(exc), part=("developing_notes",)))
            return list(dict.fromkeys(errors))

        def check_resident(obj: dict[str, Any]) -> list[str]:
            errors = check_resident_schema(obj, combined_schema)
            if errors:
                return errors
            if any(x not in by_id for x in obj["lookup_episodes"]):
                return ["lookup_episodes must name available earlier records"]
            for item in obj["lookup_map_history"]:
                if item["id"] not in history_by_id or item["offset"] >= len(history_by_id[item["id"]]):
                    return ["lookup_map_history must name an available map history ID and valid offset"]
            errors.extend(quick_check(obj, visible))
            try:
                vnotes.apply_edits(opts["notes"], obj["developing_notes"], allowed_episodes=visible,
                                   eligible_residents=opts["targets"], visible_quiet_ids=opts["full_note_ids"])
            except ValueError as exc:
                errors.append(vparts.PartError(str(exc), part=("developing_notes",)))
            if not errors:
                try:
                    vgrowth.preview(opts["character"], opts["notes"], obj,
                                    resident=opts["resident"], episode=opts["episode"],
                                    allowed=visible, targets=opts["targets"],
                                    visible_quiet_ids=opts["full_note_ids"], **sheet_evidence)
                except (TypeError, ValueError, KeyError) as exc:
                    errors.append(str(exc))
            return errors

        def resolve_resident(obj: dict[str, Any]) -> dict[str, Any]:
            ids = obj["lookup_episodes"]
            pages = [(p["id"], p["offset"]) for p in obj["lookup_map_history"]]
            keys = [json.dumps(q, ensure_ascii=False, sort_keys=True) for q in obj["search_quiet_notes"]]
            if (len(ids) != len(set(ids)) or any(x in seen_episodes for x in ids)
                    or len(pages) != len(set(pages)) or any(x in seen_maps for x in pages)
                    or len(keys) != len(set(keys)) or any(x in seen_searches for x in keys)):
                raise ValueError("repeated episode, map page, or quiet-note request")
            note_results = vnotes.search_quiet(
                opts["notes"], obj["search_quiet_notes"], resident=opts["resident"],
                recalled_episode_ids=opts["recalled_ids"], visible_note_ids=opts["visible_note_ids"],
                embedder=opts.get("embedder"))
            for result in note_results:
                for item in result.get("notes") or []:
                    opts["visible_note_ids"].add(item["id"])
                    opts["full_note_ids"].add(item["id"])
                for item in result.get("quiet_note_matches") or []:
                    opts["visible_note_ids"].add(item["id"])
            seen_episodes.update(ids)
            seen_maps.update(pages)
            seen_searches.update(keys)
            visible.update(ids)
            return {"episodes": [by_id[x] for x in ids],
                    "map_history": [{"id": ident, "offset": offset,
                                     "records": vrmap.model_view(history_by_id[ident][offset:offset + 10]),
                                     "next_offset": offset + 10 if offset + 10 < len(history_by_id[ident]) else None}
                                    for ident, offset in pages],
                    "quiet_notes": note_results}

        def full_preview(obj: dict[str, Any], *, soft_adjustments: list[str] | None = None) -> dict[str, Any]:
            return vgrowth.preview(opts["character"], opts["notes"], obj,
                                   resident=opts["resident"], episode=opts["episode"],
                                   allowed=visible, targets=opts["targets"],
                                   visible_quiet_ids=opts["full_note_ids"], soft_adjustments=soft_adjustments,
                                   **sheet_evidence)

        def preview_resident(obj: dict[str, Any]) -> dict[str, Any]:
            result = full_preview(obj)
            proposed_history = vgrowth.change_history(opts["character"], obj, episode=opts["episode"],
                                                       promoted=result.pop("promotions"), history=sheet_evidence["history"])
            # Quiet notes are private to this resident but deliberately absent
            # until surfaced; an unrelated verification must not dump them all.
            original_ids = {note.get("id") for note in opts["notes"]}
            # An existing note that this draft made ready carries its ready mark.
            result["developing_notes"] = [
                vctx.chronicler_evidence_item(evidence_ctx, note)
                for note in vnotes.with_ready_marks(result["developing_notes"], block_text["chronicler"]["note_ready_mark"],
                                                    block_text["chronicler"]["note_ready_mark_world_hunch"])
                if note.get("status") == "active" or note.get("id") in opts["full_note_ids"]]
            started_number = 0
            for note in result["developing_notes"]:
                if note.get("id") not in original_ids:
                    started_number += 1
                    note.pop("id", None)
                    note["draft_start_index"] = started_number
            result["character"] = vgrowth.sheet_with_evidence(
                result["character"], [*(scope.get("growth_history") or []), *proposed_history], evidence_ctx)
            return result

        log = attempts if attempts is not None else []

        def log_note_extensions(recent: list[dict], accepted: bool) -> None:
            for attempt in recent:
                reply = attempt["reply"]
                if not isinstance(reply, dict):
                    continue
                kept_reply = accepted and attempt is recent[-1]
                _, dropped = vnotes.drop_unmet_extensions(reply, opts["notes"], met_tonight, opts["full_note_ids"])
                for position, flag in vnotes.extension_flags(opts["notes"], reply.get("developing_notes"), met_tonight):
                    was_dropped = kept_reply and position in dropped
                    if was_dropped:
                        opts["soft_adjustments"].append(
                            f"developing_notes.append_experience: dropped extension to {flag['note_id']!r}; "
                            "met none of the note's companions tonight")
                    opts["note_extension_flags"].append({
                        **flag, "call": attempt["call"], "dropped": was_dropped, "reply_accepted": kept_reply,
                    })

        def call_resident(name: str, messages: list[dict], checker: Callable) -> tuple[dict | None, float, list[str]]:
            start = len(log)
            result = _call_with_one_retry(caller, name, messages, schema, checker, attempts=log)
            parsed, seconds, errors = result
            notes_kept = True
            if errors and isinstance(parsed, dict):
                kept = contain_parts(parsed, errors, checker)
                if kept is not None:
                    cleaned, dropped = kept
                    notes_kept = not any(record["part"] == "developing_notes" for record in dropped)
                    result = (cleaned, seconds, [])
            log_note_extensions(log[start:], not result[2] and notes_kept)
            return result

        def contain_parts(parsed, issues, checker):
            # After the usual retry, drop only the parts the errors name and what depends on
            # them (venus_reply_parts); None keeps today's whole-reply containment.
            # An attachment index outside its list drops only that attachment.
            if not callable(getattr(checker, "staged_changes", None)):
                return None
            kept = vparts.contain(
                parsed, issues, kind="resident_growth", staged=checker.staged_changes(),
                reply_changes=checker.reply_changes, recheck=checker,
                resolvers={vparts.NOTE_PROMOTION_TARGET: vparts.resident_promote_targets(opts["notes"])},
                # An emptied update carries no new change ID. New blank relationships
                # still go through the usual blank-relationship routing and reporting.
                prune_entry=lambda rel: vgrowth.blank_new_relationship(rel, {}) and not skip_relationship(rel))
            if kept is None:
                return None
            cleaned, dropped = kept
            recovered_relationships.update(rel["who"] for rel in cleaned["relationship_updates"] if skip_relationship(rel))
            opts["contained_parts"].append((list(issues), log[-2:], dropped))
            return cleaned, dropped

        try:
            parsed, seconds, used_msgs = vdrafts.run_incremental_loop(
                label=label, messages=msgs,
                call=call_resident,
                check=check_resident, input_check=lambda obj: check_resident_schema(without_blank_relationships(obj), schema),
                route_reply=route_resident,
                render_staged=lambda changes: vctx.compact_chronicler_evidence(evidence_ctx, changes),
                lookup_fields=["lookup_episodes", "lookup_map_history", "search_quiet_notes"],
                resolve_lookups=resolve_resident, preview=preview_resident, verify=True,
                max_verifications=opts.get("max_verifications", 3),
                set_aside_hint=opts["set_aside_hint"])
        except vdrafts.DraftLoopError as exc:
            if failure_path is not None:
                _write_json(failure_path, {"reply": exc.reply, "errors": exc.errors or [str(exc)], "messages": exc.messages})
            raise _call_failure(label, exc, log) from exc
        opts["skipped_relationships"] = sorted(recovered_relationships | {
            rel["who"] for attempt in log if not attempt["errors"]
            for rel in attempt["reply"].get("relationship_updates", []) if skip_relationship(rel)})
        opts["result"] = full_preview(parsed, soft_adjustments=opts["soft_adjustments"])
        opts["allowed"] = set(visible)
        return parsed, seconds, used_msgs[0]["content"]

    def check(obj: dict[str, Any]) -> list[str]:
        lookup = obj.get("lookup_episodes")
        if not isinstance(lookup, list) or any(not isinstance(x, str) or x not in by_id for x in lookup):
            return ["lookup_episodes must name available records"]
        map_lookup = obj.get("lookup_map_history", [])
        if not isinstance(map_lookup, list) or any(not isinstance(x, dict) or x.get("id") not in history_by_id or type(x.get("offset")) is not int or x["offset"] < 0 or x["offset"] >= len(history_by_id[x["id"]]) for x in map_lookup):
            return ["lookup_map_history must name an available map history ID and valid offset"]
        if lookup or map_lookup:
            return []
        return quick_check(obj, visible | set(lookup))

    parsed, seconds, errors = _call_with_one_retry(caller, label, msgs, schema, check)
    if errors or parsed is None:
        if failure_path is not None:
            _write_json(failure_path, {"reply": parsed, "errors": errors, "prompt": msgs[0]["content"]})
        raise RuntimeError(f"{label} growth failed validation: " + "; ".join(errors))
    requested = parsed.get("lookup_episodes") or []
    requested_maps = parsed.get("lookup_map_history") or []
    requested_before: set[str] = set()
    requested_map_pages: set[tuple[str, int]] = set()
    while requested or requested_maps:
        new_ids = [item for item in dict.fromkeys(requested) if item not in requested_before]
        new_pages = [(item["id"], item["offset"]) for item in requested_maps if (item["id"], item["offset"]) not in requested_map_pages]
        if not new_ids and not new_pages:
            raise RuntimeError(f"{label}: earlier history requested again without any new records; run held")
        requested_before.update(new_ids)
        requested_map_pages.update(new_pages)
        visible.update(new_ids)
        if new_ids:
            msgs[0]["content"] += "\n\n## Requested earlier records\n" + json.dumps([by_id[x] for x in new_ids], ensure_ascii=False, indent=1)
        if new_pages:
            pages = [{"id": ident, "offset": offset, "records": history_by_id[ident][offset:offset+10], "next_offset": offset+10 if offset+10 < len(history_by_id[ident]) else None} for ident, offset in new_pages]
            msgs[0]["content"] += "\n\n## Requested resident map history\n" + json.dumps(pages, ensure_ascii=False, indent=1)
        msgs[1]["content"] = "The requested earlier records are supplied above. You may request more, or return your final update with lookup_episodes as []."
        parsed, extra, errors = _call_with_one_retry(caller, label + ".with_history", msgs, schema, check)
        seconds += extra
        if errors or parsed is None:
            if failure_path is not None:
                _write_json(failure_path, {"reply": parsed, "errors": errors, "prompt": msgs[0]["content"]})
            raise RuntimeError(f"{label} growth history lookup failed: " + "; ".join(errors))
        requested = parsed.get("lookup_episodes") or []
        requested_maps = parsed.get("lookup_map_history") or []
    return parsed, round(seconds, 1), msgs[0]["content"]


def _partly_contained(chron_dir: Path, stem: str, number: int, *, label: str, scope: str, extra: dict,
                      episode: int, issues: list[str], attempts: list[dict], dropped: list[dict],
                      block_text: dict, extra_files: list[str]) -> list[dict[str, Any]]:
    """Write the dossier for one partly contained round and return its `contained_failures` rows.

    A round that dropped only bad attachments keeps the older `-attachments-NN` dossier and
    rows; any other dropped part writes `-parts-NN`. Every dropped thing is one row, with
    its verbatim content and its reason ("error: ..." or "depends on <part>").
    """
    only_attachments = all(record.get("attachment") for record in dropped)
    if only_attachments:
        outcome = "Contained. The listed attachments were dropped from this round. The remaining draft passed validation."
        suffix = "attachments"
    else:
        outcome = ("Partly contained. Only the parts listed under Dropped parts were dropped from this round, with "
                   "everything that depends on them; the remaining draft passed validation and went on.")
        suffix = "parts"
    path = vdossier.write_dossier(chron_dir, f"{stem}-{suffix}-{number:02d}", label=label, episode=episode,
                                  outcome=outcome, reason="; ".join(issues), attempts=attempts,
                                  block_text=block_text, extra_files=extra_files, dropped_parts=dropped)
    rows = []
    for record in dropped:
        row = {"label": label, "scope": scope, **extra, "outcome": "partly contained"}
        if record.get("attachment"):
            row.update(kind="attachment_index", dropped=f"{record['part']}.{record['operation']}")
        else:
            row.update(kind="dependent" if "depends_on" in record else "part", dropped=record["part"])
        row.update(item=record["item"], reason=record["reason"], errors=record["errors"])
        for key in ("withdrawn_staged", "change_id", "depends_on"):
            if record.get(key):
                row[key] = record[key]
        row["dossier"] = path.name
        rows.append(row)
    return rows


def run_chronicler(
    *,
    ep_dir: Path,
    divination: dict[str, Any] | None = None,
    worldbuilding: Path | None = None,
    story_dir: Path | None = None,
    apply: bool = False,
    force: bool = False,
    dry_run: bool = False,
    no_embed: bool = False,
    embed_world_entries: bool | None = None,
    caller: ModelCaller | None = None,
    model_name: str = "gemma4:26b",
    rerender_transcript: bool = True,
    verbose: bool = True,
    confirm_mode_change: bool = False,
    reuse: dict[str, dict[str, Any]] | None = None,
    diviner_run: Path | None = None,
) -> dict[str, Any]:
    """Run the two-part Chronicler on a saved episode directory (rehearsal by default; `--apply` writes to `world/`)."""
    if verbose and hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(line_buffering=True)
        except Exception:
            pass

    paths = config.story_paths()
    wb = Path(worldbuilding or paths["worldbuilding"])
    sdir = Path(story_dir or paths["story"])
    ep_dir = Path(ep_dir)

    ep = json.loads((ep_dir / "episode.json").read_text(encoding="utf-8"))
    check_mode_change(sdir, confirm_mode_change=confirm_mode_change)
    perspective_mode = config.validate_perspective_mode(ep.get("perspective_mode"))
    episode_num = int(ep["episode"])
    if apply and not dry_run:
        cur_led = load_ledger(sdir)
        if int(cur_led.get("last_episode", 0)) >= episode_num:
            if force:
                raise RuntimeError("This episode is already applied; force reapplication of an applied episode is disabled until it can be staged and committed without rewinding live story state.")
            raise RuntimeError(f"Episode {episode_num} is already applied (ledger last_episode={cur_led['last_episode']}).")

    div_raw = divination if divination is not None else _resolve_divination_for_episode(ep, ep_dir)
    mem_path = ep_dir / "memory-records.jsonl"
    memory_records = (
        [json.loads(line) for line in mem_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        if mem_path.exists() else []
    )

    shared_rules, characters = vctx.load_characters(wb)
    # Places found by wandering tonight join each wanderer's own map before any pass reads it.
    wandered_added = apply_wandered_places(characters, ep)
    # So does what a place became for them tonight; an older version of it becomes a memory.
    versions_changed, older_versions, versions_unplaced = vmeet.apply_versions(characters, ep, vctx.load_block_text())
    memory_records += older_versions
    original_char_texts = {
        res_id: (wb / "characters" / f"{res_id}.toml").read_text(encoding="utf-8")
        for res_id in characters
    }
    seed_text = (wb / "seed.md").read_text(encoding="utf-8")
    cast = vctx.extract_cast_entries(seed_text)
    all_places = vctx.seed_places_list(seed_text)
    valid_places = set(all_places)
    places_data = vctx.load_places(wb)
    reaches = places_data.get("_reaches", {})
    block_text = vctx.load_block_text()
    continuity_settings = config.continuity_settings()
    place_knowledge_cap = continuity_settings["place_knowledge_soft_cap"]
    prior_ledger = load_ledger(sdir)
    if int(prior_ledger.get("last_episode", 0)) and "continuity" not in prior_ledger:
        raise RuntimeError("Existing story ledger predates the new continuity records; preserve it and migrate its episode history before running the new Chroniclers.")

    div = copy.deepcopy(div_raw)
    if "happenings" in ep:
        div["happenings"] = copy.deepcopy(ep["happenings"])
    # Old episodes can still have the returning-thread roll beside the Diviner handoff.
    if diviner_run is None and not div.get("returning_thread") and divination is None:
        if source := _episode_divination_path(ep, ep_dir):
            diviner_run = source.with_name("run.json")
    if diviner_run is not None and not div.get("returning_thread") and Path(diviner_run).is_file():
        div["returning_thread"] = json.loads(Path(diviner_run).read_text(encoding="utf-8")).get("returning_thread")
    if div.get("returning_thread") and not any(h.get("returning_thread") for h in div.get("happenings") or []):
        div["happenings"] = vcarry.tonights_happenings(div, [])
    prior_links = {h["happening_id"]: h.get("world_entry_id") for h in prior_ledger.get("live_happenings") or []}
    for h in div.get("happenings") or []:
        if h.get("carried_from") and h.get("id") in prior_links:
            h["world_entry_id"] = prior_links[h["id"]]
        if h.get("where"):
            h["where"] = vn._normalize_place(h["where"], valid_places)
        for s in h.get("how_it_can_be_sensed") or []:
            if s.get("from") and s["from"] not in reaches:
                s["from"] = vn._normalize_place(s["from"], valid_places)

    deep_place = vctx.load_context_map()["blocks"]["anglerfish_deep_sight"]["place"]
    topside_cues = {}
    for happening in div.get("happenings") or []:
        topside_cues.update(vreach.topside_sensing(happening.get("how_it_can_be_sensed") or [], places_data, deep_place))
    for round_log in ep.get("rounds") or []:
        for update in (round_log.get("resolved") or {}).get("happening_updates") or []:
            topside_cues.update(vreach.topside_sensing(update.get("sensed_by_place") or [], places_data, deep_place))

    chron_dir = ep_dir / "chronicler"
    if chron_dir.exists():
        idx = 1
        while (ep_dir / f"chronicler-previous-{idx}").exists():
            idx += 1
        chron_dir.rename(ep_dir / f"chronicler-previous-{idx}")
    chron_dir.mkdir(parents=True, exist_ok=True)

    active_ids = list(ep.get("active_residents") or [])
    episode_num = int(ep["episode"])
    reuse = reuse or {}
    reused_residents, reused_world, reused_story, reused_places = (
        reuse.get(group) for group in ("resident", "world", "story", "places"))
    write_story = reused_story is None and not ep.get("no_residents")
    resident_ids = active_ids if reused_residents is None else ()
    for saved in reuse.values():
        for name, content in saved["artifacts"].items():
            (chron_dir / name).write_bytes(content)

    # ---- Assemble prompts for every active resident + world ----
    resident_slices: dict[str, dict[str, Any]] = {}
    resident_prompts: dict[str, vctx.AssembledPrompt] = {}

    def _resident_prompt(res_id: str) -> None:
        scope = ((prior_ledger.get("continuity") or {}).get("residents") or {}).get(res_id) or {}
        p = vctx.assemble_context(
            "chronicler.resident",
            worldbuilding=wb,
            story_dir=sdir,
            resident_id=res_id,
            characters_override=characters,
            chronicler_data={**resident_slices[res_id], "growth_history": scope.get("growth_history") or []},
            perspective_mode=perspective_mode,
            topside_cues=topside_cues,
        )
        resident_prompts[res_id] = p
        _atomic_write_text(chron_dir / f"chronicler-resident-{res_id}-prompt.md", p.render_annotated(base_dir=chron_dir))
        _atomic_write_text(chron_dir / f"chronicler-resident-{res_id}-prompt-verbatim.txt", p.verbatim)

    for res_id in resident_ids:
        r_slice = build_resident_chronicler_slice(ep, res_id, characters, cast, prior_ledger, valid_places=valid_places)
        if vcast.knows_only_the_deep(res_id):
            r_slice = vreach.withhold_topside(r_slice, topside_cues)
        old_scope = ((prior_ledger.get("continuity") or {}).get("residents") or {}).get(res_id) or {}
        remembered = {other for note in old_scope.get("developing_notes", []) if isinstance(note, dict)
                      for other in note.get("related_residents", [])
                      if isinstance(other, str) and other in characters and other != res_id}
        r_slice["eligible_relationship_targets"] = sorted(set(r_slice["eligible_relationship_targets"]) | remembered)
        resident_slices[res_id] = r_slice
        _resident_prompt(res_id)

    place_details = vplaces.load(sdir)
    names = {rid: cast[rid]["name"] if rid in cast else rid for rid in characters}
    # What each record written tonight is joined to (tools/venus_links.py), by pass group: multinatural mode only.
    link_state, linking = vlinks.load(sdir), perspective_mode == "multinatural"
    link_picks: dict[str, dict[str, list[str]]] = {
        group: copy.deepcopy(((reuse.get(group) or {}).get("summary") or {}).get("link_picks", {}).get(group, {}))
        for group in ("places", "world", "resident")}

    def _world_link_choices(entries: list[dict[str, Any]]) -> list[dict[str, str]]:
        return vlinks.world_choices(all_places, names, place_details, entries) if linking else []

    if reused_world is None:
        world_slice = build_world_chronicler_slice(ep, div, cast, valid_places, prior_ledger, places=places_data)
        prior_episodes = ((prior_ledger.get("continuity") or {}).get("world") or {}).get("episodes") or []
        prior_episodes = sorted((record for record in prior_episodes if int(record["episode"]) < episode_num),
                                key=lambda record: int(record["episode"]))
        world_context = {**world_slice, "prior_world_episodes": prior_episodes[-_recent_window():]}
        world_prompts = {
            label: vctx.assemble_context(label, worldbuilding=wb, story_dir=sdir, characters_override=characters,
                                         chronicler_data=world_context, perspective_mode=perspective_mode)
            for label in (vworld.RECORD_LABEL, vworld.GROWTH_LABEL)
        }

    check_entry_meaning = not no_embed if embed_world_entries is None else embed_world_entries
    opening_places = _opening_places(ep)
    visited, round_starts = vplaces.night_places(ep, opening_places, valid_places)
    places_data_tonight = None
    if reused_places is None and visited:
        outward = world_slice if reused_world is None else build_world_chronicler_slice(
            ep, div, cast, valid_places, prior_ledger, places=places_data)
        places_data_tonight = {
            "visited": visited, "place_details": place_details, "names": names,
            "account": vplaces.outward_account(outward["round_summaries"]),
            "actions": vplaces.visible_actions(ep, round_starts, names, valid_places),
        }

    def _places_prompt(entries: list[dict[str, Any]]) -> vctx.AssembledPrompt:
        prose = render_world_entries_prose(
            entries, places_data, audience="narrator", active_places=visited, resident_names=names,
            resident_places={rid: ep["residents"][rid].get("ending_place") or opening_places[rid] for rid in opening_places})
        prompt = vctx.assemble_context(vplaces.LABEL, worldbuilding=wb, story_dir=sdir, characters_override=characters,
                                       chronicler_data={**places_data_tonight, "world_entries": prose,
                                                        "link_choices": _world_link_choices(entries)},
                                       perspective_mode=perspective_mode)
        _atomic_write_text(chron_dir / f"{vplaces.STEM}-prompt.md", prompt.render_annotated(base_dir=chron_dir))
        return prompt

    if write_story:
        story_slice = build_story_chronicler_slice(ep, div, cast, valid_places)
        story_prompt = vctx.assemble_context(
            "chronicler.story",
            worldbuilding=wb,
            story_dir=sdir,
            characters_override=characters,
            chronicler_data=story_slice,
            perspective_mode=perspective_mode,
        )
        _atomic_write_text(chron_dir / "chronicler-story-prompt.md", story_prompt.render_annotated(base_dir=chron_dir))
        _atomic_write_text(chron_dir / "chronicler-story-prompt-verbatim.txt", story_prompt.verbatim)

    continuity = copy.deepcopy(prior_ledger.get("continuity") or {"world": {"episodes": []}, "residents": {}})
    continuity.setdefault("world", {"episodes": []})
    continuity.setdefault("residents", {})
    ep_id = f"episode-{episode_num:03d}"
    if reused_residents is not None:
        continuity["residents"] = copy.deepcopy(reused_residents["ledger"]["continuity"]["residents"])
    entry_embedder = None
    if reused_world is None:
        # The world's history is the deterministic digest of the outward slice
        # (plan §2.1); the retired world arc is no longer kept.
        prior_world_episodes = [r for r in continuity["world"].get("episodes") or [] if r.get("id") != ep_id]
        world_details = _keep_happening_kinds(_source_for_history(world_slice, world=True), div)
        continuity["world"] = {**{k: v for k, v in continuity["world"].items() if k != "arc"},
                               "episodes": prior_world_episodes + [{
                                   "id": ep_id, "episode": episode_num, "text": world_history_digest(world_details, block_text),
                                   "details": world_details, "perspective_mode": perspective_mode}]}
        if check_entry_meaning and not dry_run:
            embedding_cfg = config.embedding_settings()
            entry_embedder = vm.OllamaEmbedder(model=embedding_cfg["model"], url=embedding_cfg["url"], num_gpu=0)
        world_passes = vworld.WorldPasses(
            record_prompt=world_prompts[vworld.RECORD_LABEL].verbatim,
            growth_prompt=world_prompts[vworld.GROWTH_LABEL].verbatim,
            episode=episode_num, world_episodes=prior_world_episodes,
            world_state=prior_ledger.get("world_state") or default_world_state(),
            signal={"active_signal_for_diviner": prior_ledger.get("active_deep_signal"),
                    "pending_reply_for_away_anglerfish": prior_ledger.get("pending_deep_reply")},
            places=places_data, residents={rid: cast[rid]["name"] if rid in cast else rid for rid in characters},
            recent_window=_recent_window(), block_text=block_text, check_story_dates=_check_story_dates,
            entry_embedder=entry_embedder, episode_slice=world_slice,
            linger_places={place for h in world_slice.get("lingering_happenings") or [] for place in h["places"]},
            link_choices=_world_link_choices((prior_ledger.get("world_state") or {}).get("world_entries") or []))
    else:
        continuity["world"] = copy.deepcopy(reused_world["ledger"]["continuity"]["world"])
    role_dir = REPO / "prompts" / "roles"
    record_resident_job = (role_dir / "chronicler-record-resident.md").read_text(encoding="utf-8")
    growth_resident_job = (role_dir / "chronicler-growth-resident.md").read_text(encoding="utf-8")
    record_prompts = {}

    def _record_prompt(res_id: str) -> None:
        name = cast[res_id]["name"]
        job = _format_resident_record_job(record_resident_job, name)
        record_prompts[res_id] = (_resident_record_prompt(resident_prompts[res_id], job, resident_slices[res_id].get("journal") or {})
                                  + "\n\n" + _resident_episode_context(resident_slices[res_id]))
        _atomic_write_text(chron_dir / f"chronicler-record-resident-{res_id}-prompt.txt", record_prompts[res_id] + _history_prompt(continuity["residents"].get(res_id) or {}, episode_num, journals_only=True))

    for res_id in resident_ids:
        _record_prompt(res_id)
    if dry_run:
        world_prompt_chars = world_passes.write_inputs(chron_dir) if reused_world is None else {}
        places_prompt_chars = 0
        if places_data_tonight is not None:
            # Before the world passes have run, the entries are the ones standing as the night began.
            places_prompt = _places_prompt((prior_ledger.get("world_state") or {}).get("world_entries") or [])
            _atomic_write_text(chron_dir / f"{vplaces.STEM}-prompt.txt", places_prompt.verbatim)
            places_prompt_chars = len(places_prompt.verbatim)
        if verbose:
            print(f"Chronicler dry-run ready for Episode {episode_num} -> {chron_dir}")
            for res_id, p in resident_prompts.items():
                print(f"  chronicler.resident.{res_id:11}: {len(p.verbatim):,} chars (~{round(len(p.verbatim)/4):,} tok)")
            for label, size in world_prompt_chars.items():
                print(f"  {label:29}: {size:,} chars (~{round(size/4):,} tok)")
            if write_story:
                print(f"  chronicler.story              : {len(story_prompt.verbatim):,} chars (~{round(len(story_prompt.verbatim)/4):,} tok)")
        return {
            "dry_run": True,
            "episode": episode_num,
            "resident_prompt_chars": {r: len(p.verbatim) for r, p in resident_prompts.items()},
            "world_prompt_chars": world_prompt_chars,
            "places_prompt_chars": places_prompt_chars,
            "story_prompt_chars": len(story_prompt.verbatim) if write_story else 0,
        }

    assert caller is not None, "caller is required when dry_run=False"
    if verbose:
        mode_tag = "APPLY -> world/" if apply else "REHEARSAL (world/ untouched)"
        print(f"=== Chronicler · Episode {episode_num} · {mode_tag} ===")

    resident_replies: dict[str, dict[str, Any]] = {}
    set_aside: dict[str, Any] = {"world_record": [], "world_growth": [], "resident_growth": {}}
    call_timings: dict[str, float] = {}
    retry_notes: list[str] = []

    # A call whose reply stays invalid after its retry is contained: only its own changes
    # are dropped, a failure dossier is written next to its files, and the episode goes on.
    contained_failures = [failure for saved in reuse.values() for failure in saved["contained_failures"]]

    def _dossier(stem: str, exc: CallFailure, outcome: str) -> Path:
        return vdossier.write_dossier(chron_dir, stem, label=exc.label, episode=episode_num, outcome=outcome,
                                      reason=str(exc), attempts=exc.attempts, block_text=block_text,
                                      extra_files=[f"{stem}-held.json", f"{stem}-prompt.txt"])

    def _held(stem: str, exc: CallFailure) -> None:
        _dossier(stem, exc, "Held. This failure is structural (not only an invalid reply), so nothing from this episode "
                            "was applied: no world, resident or story changes, and the ledger is unchanged.")

    # ---- Step A: the two world passes (record, then growth); held unless both confirm ----
    if reused_world is None:
        world_run = world_passes.run(caller=caller, chron_dir=chron_dir, call_with_retry=_call_with_one_retry,
                                     max_verifications=config.continuity_settings().get("growth_verification_calls", 3))
        world_record_reply, world_reply = world_run["record_reply"], world_run["growth_reply"]
        set_aside["world_record"] = world_record_reply.pop("set_aside", [])
        if world_reply is not None:
            set_aside["world_growth"] = world_reply.pop("set_aside", [])
        world_diagnostics = {
            "world_entry_checks": world_run["entry_diagnostics"],
            "world_code_fades": {
                "phenomenon_fade_after_unseen": world_run["phenomenon_fade_after_unseen"],
                "fades": world_run["code_fades"],
                **({"skipped_live": world_passes.skipped_live_fades} if world_passes.skipped_live_fades else {}),
            },
        }
        call_timings.update(world_run["timings"])
        if linking:
            link_picks["world"] = vlinks.entry_picks(world_passes.entries, world_record_reply["world_entries"],
                                                     world_passes.entries_after(world_record_reply), world_passes.link_choices)
        for number, (issues, attempts, dropped) in enumerate(world_run.get("growth_partial") or [], 1):
            contained_failures.extend(_partly_contained(
                chron_dir, vworld.GROWTH_LABEL.replace(".", "-"), number, label=vworld.GROWTH_LABEL, scope="world_growth",
                extra={}, episode=episode_num, issues=issues, attempts=attempts, dropped=dropped, block_text=block_text,
                extra_files=[f"{vworld.GROWTH_LABEL.replace('.', '-')}-calls.json",
                             f"{vworld.GROWTH_LABEL.replace('.', '-')}-schema.json"]))
        if world_run.get("growth_failure"):
            failure = world_run["growth_failure"]
            contained_failures.append({"label": failure["label"], "scope": "world_growth", "kind": failure["kind"],
                                       "dropped": failure["dropped"], "errors": failure["errors"], "dossier": failure["dossier"]})
            world_reply = world_passes.empty_growth()
            # With Pass 2 dropped, an active Anglerfish's fresh journal signal still reaches the Diviner.
            ang_signal = ((ep["residents"].get(vcast.signaller(active_ids)) or {}).get("journal") or {}).get("deep_signal")
            if isinstance(ang_signal, str) and ang_signal.strip():
                world_reply["deep_signal_update"]["active_signal_for_diviner"] = ang_signal.strip()
            if verbose:
                print(f"  [World] {failure['label']:24} CONTAINED FAILURE: Pass 2 changes dropped")
        if verbose:
            if warning := world_run["entry_diagnostics"]["presence"].get("warning"):
                print(f"  [World] {warning}")
            for label, sec in world_run["timings"].items():
                print(f"  [World] {label:24} ({sec}s)")
    else:
        world_record_reply = reused_world["summary"]["world_record_reply"]
        world_reply = reused_world["summary"]["world_reply"]
        archived_set_aside = reused_world["summary"].get("set_aside", {})
        for role in ("world_record", "world_growth"):
            set_aside[role] = archived_set_aside.get(role, [])
        world_diagnostics = {key: reused_world["summary"][key]
                             for key in ("world_entry_checks", "world_code_fades")
                             if key in reused_world["summary"]}
    # ---- Step A2: what tonight's play adds to the places visited (tools/venus_places.py) ----
    slugs = {name: rid for rid, name in names.items()}
    places_reply = reused_places["summary"].get("places_reply") if reused_places is not None else None
    places_checks: list[dict] = []
    if places_data_tonight is not None:
        if reused_world is None:
            standing = apply_code_fades(world_passes.entries_after(world_record_reply), world_run["code_fades"], ep_id)
        else:
            standing = reused_world["ledger"]["world_state"].get("world_entries") or []
        places_prompt = _places_prompt(standing)
        _atomic_write_text(chron_dir / f"{vplaces.STEM}-prompt.txt", places_prompt.verbatim)
        visited = places_data_tonight["visited"]
        check_ctx = {"block_text": block_text, "block_text_used": set()}
        link_choices = _world_link_choices(standing)
        closeness = None
        if config.place_details_settings()["near_duplicate_check"] and check_entry_meaning:
            embedding_cfg = config.embedding_settings()
            closeness = vplaces.NearDuplicateLines(
                place_details, vctx.seed_place_descriptions(seed_text), slugs, check_ctx,
                vm.OllamaEmbedder(model=embedding_cfg["model"], url=embedding_cfg["url"], num_gpu=0))
        places_attempts: list[dict[str, Any]] = []
        places_reply, sec, errors = _call_with_one_retry(
            caller, vplaces.LABEL,
            [{"role": "system", "content": places_prompt.verbatim.strip()},
             {"role": "user", "content": block_text["chronicler_places"]["user_intro"].format(episode=episode_num)}],
            vplaces.reply_schema(visited, place_details, names, link_choices),
            lambda reply: (vplaces.check_reply(reply, visited, place_details, names, check_ctx, _check_story_dates, link_choices)
                           or (closeness.check(reply, first=not places_attempts) if closeness else [])),
            attempts=places_attempts, retry_section="chronicler_places",
            probe=lambda reply: vplaces.check_reply(reply, visited, place_details, names, check_ctx, _check_story_dates, link_choices))
        call_timings[vplaces.LABEL] = sec
        places_checks = closeness.report if closeness else []
        if errors and closeness and closeness.asked_about:
            # The first reply was sound and only asked about closeness: keep it over an unusable second one.
            places_reply, errors = closeness.asked_about, []
        if errors:
            places_reply = None
            path = _dossier(vplaces.STEM, CallFailure(errors[0], label=vplaces.LABEL, kind="invalid", contained=True,
                                                      errors=errors, attempts=places_attempts),
                            "Contained. What tonight added to the places visited was dropped: place-details.json is "
                            "unchanged. The world passes, the residents and the story ran as usual.")
            contained_failures.append({"label": vplaces.LABEL, "scope": "places", "kind": "invalid",
                                       "dropped": "tonight's place details", "errors": errors, "dossier": path.name})
        else:
            _write_json(chron_dir / f"{vplaces.STEM}-reply.json", places_reply)
        if verbose:
            print(f"  [Places] {vplaces.LABEL:24} " + ("CONTAINED FAILURE: place details unchanged" if errors else f"({sec}s)"))
    place_lines: list[dict[str, Any]] = []
    if places_reply:
        place_details, place_lines = vplaces.apply_reply(
            place_details, places_reply, episode=episode_num, slugs=slugs,
            sources=["narrator_account", "visible_actions"])
        if linking and reused_places is None:
            for line in place_lines:
                saved = link_picks["places"].setdefault(vlinks.key("addition", line["id"]), [])
                saved += [t for t in vlinks.picked(line.get("links"), link_choices) if t not in saved]
    # Each resident's own Chronicler reads their map with tonight's new lines already on it.
    gathered: dict[str, dict[str, Any]] = {}
    if reused_residents is None:
        gathered = vplaces.copy_to_maps(
            characters, place_details, place_lines, residents=active_ids,
            for_resident=lambda rid, text: vreach.withhold_topside(text, topside_cues) if vcast.knows_only_the_deep(rid) else text)
        for res_id in resident_ids:
            if gathered.get(res_id, {}).get("items"):
                _resident_prompt(res_id)
                _record_prompt(res_id)

    # ---- Step B: Per-Resident Chronicler calls ----
    # First pass: each active resident records their own history.
    record_replies = {}
    dropped_records: set[str] = set()
    resident_soft_adjustments: list[str] = [f"{rid}: place line not copied to their map ({reason})"
                                            for rid, gained in gathered.items() for reason in gained["not_copied"]]
    resident_note_extension_flags = {}
    for res_id in resident_ids:
        scope = continuity["residents"].get(res_id) or {"episodes": [], "arc": []}
        stem = f"chronicler-record-resident-{res_id}"
        journal_text = str((resident_slices[res_id].get("journal") or {}).get("entry") or "")
        arc_adjustments: list[str] = []
        try:
            updated, rep, seconds, actual_prompt = _record_continuity(
                caller, f"chronicler.record.resident.{res_id}", record_prompts[res_id], scope, episode_num,
                failure_path=chron_dir / f"{stem}-held.json", resident_journal=journal_text, attempts=[],
                soft_adjustments=arc_adjustments,
            )
        except CallFailure as exc:
            if not exc.contained:
                _held(stem, exc)
                raise
            path = _dossier(stem, exc, f"Contained. {cast[res_id]['name']}'s record pass (arc edits) for this episode was "
                                       "dropped: the arc is unchanged. Code still saved this episode's journal to their episode "
                                       "history; their growth call, the other residents, the world passes and the story ran as usual.")
            contained_failures.append({"label": exc.label, "scope": "resident_record", "resident": res_id, "kind": exc.kind,
                                       "dropped": "arc edits from the record pass", "errors": exc.errors, "dossier": path.name})
            dropped_records.add(res_id)
            updated = copy.deepcopy(scope)
            updated["episodes"] = [r for r in scope.get("episodes") or [] if r.get("id") != ep_id] + [
                {"id": ep_id, "episode": episode_num, "text": journal_text.strip()}]
            rep, seconds, actual_prompt = None, None, None
        updated["episodes"][-1]["details"] = _source_for_history(resident_slices[res_id], world=False)
        updated["episodes"][-1]["perspective_mode"] = perspective_mode
        continuity["residents"][res_id] = updated
        call_timings[f"chronicler.record.resident.{res_id}"] = seconds
        if rep is not None:
            resident_soft_adjustments.extend(f"{res_id}: {adjustment}" for adjustment in arc_adjustments)
            record_replies[res_id] = rep
            _atomic_write_text(chron_dir / f"{stem}-prompt.txt", actual_prompt)
            _write_json(chron_dir / f"{stem}-reply.json", rep)
        if verbose:
            print(f"  [Resident record] {cast[res_id]['name']} " + (f"({seconds}s)" if rep is not None else "CONTAINED FAILURE: arc edits dropped"))
    dropped_growth: dict[str, dict[str, Any]] = {}
    skipped_relationships = {}
    evidence_ctx = {"block_text": block_text, "block_text_used": set(),
                    "max_inline_experiences": continuity_settings.get("max_inline_experiences", 3)}
    for res_id in resident_ids:
        r_slice = resident_slices[res_id]
        private_notes = copy.deepcopy(continuity["residents"][res_id].get("developing_notes") or [])
        recalled = []
        recalled_ids = set()
        for memory in ep["residents"][res_id].get("recalled_memories") or []:
            if not isinstance(memory, dict) or res_id not in (memory.get("visible_to") or []):
                raise RuntimeError(f"Recalled memory is not visible to {res_id}")
            number = memory.get("episode")
            if not isinstance(number, int) or isinstance(number, bool) or number < 1:
                raise RuntimeError(f"Recalled memory has an invalid episode for {res_id}")
            recalled_ids.add(f"episode-{number:03d}")
            recalled.append({k: memory.get(k) for k in ("id", "episode", "kind", "text")})
        cur_known = set(vrmap.names(characters[res_id]))
        addable_places = [p for p in all_places if p not in cur_known]
        r_schema = _growth_schema(resident_chronicler_schema(
            resident_id=res_id,
            eligible_relationship_targets=r_slice["eligible_relationship_targets"],
            valid_places=all_places,
            addable_places=addable_places,
            has_scrolling_journal=False,
        ), resident=True)
        r_schema["properties"]["relationship_updates"] = vgrowth.relationship_schema(
            r_slice["eligible_relationship_targets"], existing=set(characters[res_id].get("relationships") or {}))
        link_choices = vlinks.resident_choices(characters[res_id], res_id, names, all_places, place_details,
                                               met=r_slice["met_tonight"]) if linking else []
        if link_choices:
            for op in ("append", "revise"):
                vlinks.add_field(r_schema["properties"]["world_knowledge"]["properties"][op]["items"], link_choices)
        growth_job = _format_resident_record_job(growth_resident_job, cast[res_id]["name"])
        growth_prompt = _resident_growth_prompt(resident_prompts[res_id], growth_job, r_slice.get("journal") or {})
        growth_prompt += "\n\n" + _resident_episode_context(r_slice)
        growth_prompt += "\n\n## Eligible relationship residents\n" + json.dumps(r_slice["eligible_relationship_targets"], ensure_ascii=False)
        recall_previews = vnotes.recall_matches(private_notes, resident=res_id, recalled_episode_ids=recalled_ids)
        active_notes = vnotes.with_ready_marks(vnotes.active_notes(private_notes), block_text["chronicler"]["note_ready_mark"],
                                               block_text["chronicler"]["note_ready_mark_world_hunch"])
        # A calm cue to read a ready note's trail first, only when one already carries the ready mark.
        promote_cue = vnotes.review_cue(active_notes, block_text["chronicler"]["promote_review_cue"] + "\n")
        growth_prompt += "\n\n## Your private active developing notes\n" + promote_cue + json.dumps(
            [vctx.chronicler_evidence_item(evidence_ctx, note) for note in active_notes], ensure_ascii=False, indent=1)
        growth_prompt += "\n\n## Active note soft guides\n" + json.dumps(vnotes.soft_guides(private_notes), ensure_ascii=False, indent=1)
        growth_prompt += "\n\n## Quiet notes linked to recalled episodes\n" + json.dumps(recall_previews, ensure_ascii=False, indent=1)
        resident_map = vrmap.entries(characters[res_id], res_id)
        map_history = copy.deepcopy(((prior_ledger.get("residents") or {}).get(res_id) or {}).get("map_history") or [])
        vrmap.add_history(map_history, gathered.get(res_id, {}).get("history") or [])
        history_ids = {h.get("id") for h in map_history}
        for place in resident_map:
            if place.get("id") not in history_ids:
                baseline = vrmap.history_baseline(place)
                if baseline is None:
                    raise RuntimeError(f"Resident map history is missing for {res_id}; preserve the existing state and repair its provenance")
                map_history.append(baseline)
        numbered_map = []
        for number, place in enumerate(resident_map, 1):
            item = {**place, "number": number}
            for key in ("knowledge", "spatial_relationships"):
                item[key] = [{**entry, **({"heard_from": None} if entry.get("kind") == "heard_of" and "heard_from" not in entry else {}), "number": i} for i, entry in enumerate(place.get(key) or [], 1)]
                if len(item[key]) > (place_knowledge_cap if key == "knowledge" else 12):
                    item[key + "_consolidation_note"] = "Above the soft guide; weave genuinely overlapping entries when helpful. Nothing is cut automatically."
            numbered_map.append(item)
        growth_prompt += "\n\n## Your resident's numbered known_places (with history IDs)\n" + numbered_map_text(
            numbered_map, block_text=block_text, name=vctx.display_name(cast[res_id]["name"]), evidence_ctx=evidence_ctx,
            copied=gathered.get(res_id, {}).get("tonight", ()))
        if updated := vplaces.updated_lines_text(evidence_ctx, gathered.get(res_id, {}).get("updated"),
                                                 vctx.display_name(cast[res_id]["name"])):
            growth_prompt += "\n\n" + updated
        if len(numbered_map) > 15:
            growth_prompt += "\nThe place list is above its soft guide; combine genuinely overlapping places when helpful. Nothing is cut automatically."
        visible_ids = [r["id"] for r in recent_history(continuity["residents"][res_id].get("episodes") or [], limit=_recent_window())]
        growth_prompt += "\n\nAvailable episode IDs: " + json.dumps(sorted(set(visible_ids) | recalled_ids)) + "\n\n" + _render_history(continuity["residents"][res_id], resident=True)
        if link_choices:
            growth_prompt += "\n\n" + vlinks.choices_text(link_choices, block_text)
        _atomic_write_text(chron_dir / f"chronicler-growth-resident-{res_id}-prompt.txt", growth_prompt)
        msgs = [
            {"role": "system", "content": growth_prompt},
            {"role": "user", "content": f"Tend what {cast[res_id]['name']} carries forward from this episode, in {cast[res_id]['name']}'s own sensory voice and logic, as JSON."},
        ]

        def _quick_res_check(obj: dict[str, Any], allowed: set[str], _rid: str = res_id, _targets: set[str] = set(r_slice["eligible_relationship_targets"])) -> list[str]:
            errs: list[str] = []
            try:
                vrmap.apply_edits(resident_map, obj.get("known_places"), resident=_rid, episode=episode_num, allowed=allowed, known_residents=_targets)
            except ValueError as exc:
                errs.append(vparts.PartError(f"invalid known_places: {exc}", part=("known_places",)))
            map_allowed.clear()
            map_allowed.update(allowed)
            rel_strings: list[str] = []
            for ru in obj.get("relationship_updates") or []:
                if isinstance(ru, dict):
                    rel_strings.append(str(ru.get("regard") or ""))
                    rel_strings.extend(str(w) for w in (ru.get("ways_append") or []))
                    for wr in ru.get("ways_revise") or []:
                        if isinstance(wr, dict):
                            rel_strings.append(str(wr.get("text") or ""))
            _check_story_dates(
                f"chronicler.resident.{_rid}",
                [
                    json.dumps(obj, ensure_ascii=False),
                    obj.get("story_arc", ""),
                    *_extract_edit_texts(obj.get("emergent_traits")),
                    *_extract_edit_texts(obj.get("world_knowledge")),
                    *_extract_edit_texts(obj.get("form_vocabulary")),
                    json.dumps(obj.get("known_places") or {}, ensure_ascii=False),
                    *rel_strings,
                    *(p.get("experience", "") for p in (obj.get("evidence") or []) if isinstance(p, dict)),
                ],
                errs,
            )
            for ru in obj.get("relationship_updates") or []:
                if isinstance(ru, dict) and ru.get("who") not in _targets:
                    errs.append(f"relationship target {ru.get('who')!r} is not in eligible targets {sorted(_targets)}")
            errs.extend(vgrowth.validate_growth(obj, allowed, characters[_rid], _rid, _targets,
                                                history=continuity["residents"][_rid].get("growth_history"),
                                                name=vctx.display_name(cast[_rid]["name"]), block_text=block_text))
            return errs

        map_allowed: set[str] = set()
        note_embedder = None
        if not no_embed:
            embedding_cfg = config.embedding_settings()
            note_embedder = vm.OllamaEmbedder(model=embedding_cfg["model"], url=embedding_cfg["url"],
                                             num_gpu=embedding_cfg["num_gpu"], cache_dir=embedding_cfg["cache_dir"])
        opts = {"resident": res_id, "name": vctx.display_name(cast[res_id]["name"]),
                "episode": episode_num, "character": characters[res_id],
                "notes": private_notes, "targets": set(r_slice["eligible_relationship_targets"]),
                "met_tonight": set(r_slice["met_tonight"]),
                "recalled_ids": recalled_ids, "embedder": note_embedder, "block_text": block_text,
                "set_aside_hint": block_text["world_passes"]["verify_set_aside_hint"],
                "max_verifications": config.continuity_settings().get("growth_verification_calls", 3),
                "visible_note_ids": {n["id"] for n in vnotes.active_notes(private_notes)} | {n["id"] for n in recall_previews["quiet_note_matches"]},
                "full_note_ids": {n["id"] for n in vnotes.active_notes(private_notes)}}
        g_stem = f"chronicler-growth-resident-{res_id}"
        try:
            parsed, sec, actual_growth_prompt = _growth_with_history(caller, f"chronicler.resident.{res_id}", msgs, r_schema, continuity["residents"][res_id], _quick_res_check, chron_dir / f"{g_stem}-held.json", recalled_evidence=recalled_ids, map_history=map_history, resident_options=opts, attempts=[])
        except CallFailure as exc:
            if not exc.contained:
                _held(g_stem, exc)
                raise
            record_note = ("their record pass was also dropped (see its dossier)" if res_id in dropped_records
                           else "their record pass applied")
            path = _dossier(g_stem, exc, f"Contained. {cast[res_id]['name']}'s growth changes for this episode were dropped: "
                                         "the character sheet (emergent_traits, world_knowledge, known_places, relationships, "
                                         "form_vocabulary) and their developing_notes are unchanged. Code bookkeeping still applied "
                                         f"(this episode's journal, conditions carried out of the episode, last place); {record_note}; "
                                         "the other residents, the world passes and the story applied.")
            contained_failures.append({"label": exc.label, "scope": "resident_growth", "resident": res_id, "kind": exc.kind,
                                       "dropped": "character sheet and developing_notes changes from the growth call",
                                       "errors": exc.errors, "dossier": path.name})
            dropped_growth[res_id] = _empty_resident_growth()
            parsed, sec, actual_growth_prompt = None, None, growth_prompt
        resident_note_extension_flags[res_id] = opts["note_extension_flags"]
        # Rounds that dropped only some parts; superseded when the whole reply was dropped after all.
        for number, (issues, attempts, dropped) in enumerate(opts["contained_parts"] if parsed is not None else [], 1):
            contained_failures.extend(_partly_contained(
                chron_dir, g_stem, number, label=f"chronicler.resident.{res_id}", scope="resident_growth",
                extra={"resident": res_id}, episode=episode_num, issues=issues, attempts=attempts, dropped=dropped,
                block_text=block_text, extra_files=[f"{g_stem}-prompt.txt"]))
        _atomic_write_text(chron_dir / f"{g_stem}-prompt.txt", actual_growth_prompt)
        call_timings[f"chronicler.resident.{res_id}"] = sec
        if parsed is not None:
            for op in ("append", "revise") if link_choices else ():
                for item in parsed["world_knowledge"][op]:
                    link_picks["resident"][vlinks.knowledge_key(res_id, item["text"])] = vlinks.picked(
                        item.pop(vlinks.FIELD, None), link_choices)
            for line in opts["result"]["promotions"] if link_choices else ():
                if line["field"] == "world_knowledge":  # a developing note names its residents by id
                    note = next(note for note in private_notes if note["id"] == line["note_id"])
                    link_picks["resident"][vlinks.knowledge_key(res_id, line["text"])] = [
                        vlinks.key("resident", who) for who in note.get("related_residents") or []]
            resident_soft_adjustments.extend(f"{res_id}: {adjustment}" for adjustment in opts["soft_adjustments"])
            if opts["skipped_relationships"]:
                skipped_relationships[res_id] = opts["skipped_relationships"]
            continuity["residents"][res_id]["developing_notes"] = opts["result"]["developing_notes"]
            continuity["residents"][res_id]["developing_notes_version"] = 1
            changed = any(parsed.get(key) for key in ("relationship_updates",)) or any(
                any(value for value in (parsed.get(key) or {}).values())
                for key in ("world_knowledge", "known_places", "emergent_traits", "form_vocabulary", "developing_notes"))
            if changed:
                history = continuity["residents"][res_id].setdefault("growth_history", [])
                history.extend(vgrowth.change_history(characters[res_id], parsed, episode=episode_num,
                                                      promoted=opts["result"]["promotions"], history=history))
                if any(parsed["developing_notes"].values()):
                    history.append({"episode_id": f"episode-{episode_num:03d}", "field": "developing_notes",
                                    "before": private_notes, "change": copy.deepcopy(parsed["developing_notes"])})
            _write_json(chron_dir / f"chronicler-resident-{res_id}-reply.json", parsed)
            notes_set_aside = parsed.pop("set_aside", [])
            if notes_set_aside:
                set_aside["resident_growth"][res_id] = notes_set_aside
            resident_replies[res_id] = {**parsed, "_map_allowed": list(opts["allowed"]),
                                        "_promotions": copy.deepcopy(opts["result"]["promotions"])}
        if verbose:
            partly = " PARTLY CONTAINED: only the listed parts dropped" if parsed is not None and opts["contained_parts"] else ""
            print(f"  [Resident Chronicler] {cast[res_id]['name']:14} " + (f"({sec}s){partly}" if parsed is not None else "CONTAINED FAILURE: growth changes dropped"))

    # ---- Step C: Story Chronicler call (dedicated multi-paragraph episode story) ----
    if write_story:
        s_msgs = [
            {"role": "system", "content": story_prompt.verbatim.strip()},
            {"role": "user", "content": f"Write the full multi-paragraph story of Episode {episode_num} as JSON."},
        ]

        def _quick_story_check(obj: dict[str, Any]) -> list[str]:
            errs: list[str] = []
            _check_story_dates("storyteller", [obj.get("episode_story", "")], errs)
            if not str(obj.get("episode_story") or "").strip():
                errs.append("episode_story must not be empty")
            return errs

        story_reply, s_sec, s_errs = _call_with_one_retry(caller, "chronicler.story", s_msgs, story_chronicler_schema(), _quick_story_check)
        call_timings["chronicler.story"] = s_sec
        if s_errs:
            _write_json(chron_dir / "storyteller-held.json", {"reply": story_reply, "errors": s_errs})
            story_reply = None
        if story_reply is not None:
            _write_json(chron_dir / "chronicler-story-reply.json", story_reply)
        if verbose:
            print(f"  [Storyteller]         episode story ({s_sec}s)")
    elif reused_story is not None:
        story_reply = reused_story["summary"]["story_reply"]
    else:
        story_reply = None
    # ---- Step D: Deterministic Python Rule Checks & File Preparation ----
    existing_res_states = {
        r: (sdir / "state" / f"{r}.md").read_text(encoding="utf-8")
        for r in characters
        if (sdir / "state" / f"{r}.md").exists()
    }
    existing_world_md = (sdir / "state" / "world.md").read_text(encoding="utf-8") if (sdir / "state" / "world.md").exists() else ""

    if reused_residents is not None:
        resident_replies = reused_residents["summary"]["resident_replies"]
        record_replies = reused_residents["summary"]["resident_record_replies"]
        set_aside["resident_growth"] = reused_residents["summary"].get("set_aside", {}).get("resident_growth", {})
        resident_note_extension_flags = reused_residents["summary"].get("resident_note_extension_flags")
    prepared_world_reply = None if reused_world is not None else {
        **copy.deepcopy(world_reply),
        "world_entries": copy.deepcopy(world_record_reply["world_entries"]),
        "presence_checks": copy.deepcopy(world_run["entry_diagnostics"]["presence"]["checks"]),
        "code_fades": copy.deepcopy(world_run["code_fades"]),
    }
    prepared = validate_and_prepare_updates(
        ep=ep,
        resident_replies={**resident_replies, **dropped_growth},
        resident_slices=resident_slices,
        world_reply=prepared_world_reply,
        linger_places=world_passes.linger_places if reused_world is None else None,
        place_map=world_passes.places if reused_world is None else None,
        story_reply=story_reply,
        characters=characters,
        original_char_texts=original_char_texts,
        shared_rules=shared_rules,
        valid_places=valid_places,
        prior_ledger=prior_ledger,
        existing_resident_states=existing_res_states,
        block_text=block_text,
        reused_world=reused_world,
        reused_residents=reused_residents,
        force_render=wandered_added | versions_changed | {rid for rid, gained in gathered.items() if gained["items"]},
        code_map_history={rid: gained["history"] for rid, gained in gathered.items()},
    )
    if reused_story is not None:
        prepared["episode_digest"] = reused_story["summary"]["episode_digest"]

    # Keep all source records for lookup; render only the recent window plus arc.
    prepared["next_ledger"]["continuity"] = continuity
    prepared["next_ledger"]["schema_version"] = 3
    if (reused_world is None and not world_run.get("growth_failure") and world_passes.delivered_signal
            and (world_reply["deep_signal_update"].get("active_signal_for_diviner") or "").strip()
            == world_passes.delivered_signal):
        prepared["validation"]["soft_adjustments"].append("world: Pass 2 left the delivered deep signal waiting")
    if apply:
        if reused_world is not None and "live_happenings" in reused_world["ledger"]:
            for key in ("live_happenings", "last_returning_thread"):
                prepared["next_ledger"][key] = copy.deepcopy(reused_world["ledger"].get(key))
            if "happening_entry_links" in reused_world["summary"]:
                world_diagnostics["happening_entry_links"] = reused_world["summary"]["happening_entry_links"]
        elif prepared["validation"]["passed"]:
            world_diagnostics["happening_entry_links"] = _stage_carry_state(
                ep, div, prior_ledger, prepared, places_data, chron_dir, entry_embedder)
    for res_id in list(prepared["resident_states_md"]):
        if reused_residents is not None and not vcast.sends_signals(res_id):
            continue
        scope = continuity["residents"].get(res_id) or {"episodes": [], "arc": []}
        led = prepared["next_ledger"]["residents"].get(res_id) or {}
        led["story_arc"] = ""
        state = render_resident_state_md(
            block_text, story_arc="", lingering_pulls=led.get("lingering_pulls") or [],
            recent_journals=led.get("recent_journals") or led.get("recent_episodes") or [],
            pending_deep_reply=prepared["next_ledger"].get("pending_deep_reply") if vcast.sends_signals(res_id) else None,
        )
        prepared["resident_states_md"][res_id] = _render_history(scope, resident=True, include_recent=False) + "\n" + state
    escalate_after = continuity_settings["consolidation_after_observations"]
    cap_monitor, cap_warnings = track_caps(prior_ledger, prepared["next_ledger"], prepared["next_characters"], active_ids,
                                           episode_num, warn_after=escalate_after, place_knowledge_cap=place_knowledge_cap)
    # Keep archived monitor state for skipped groups, including settled consolidation counts.
    for prefix, saved in (("resident.", reused_residents), ("world.", reused_world)):
        if saved is None:
            continue
        scopes = cap_monitor["scopes"]
        for scope in list(scopes):
            if scope.startswith(prefix):
                del scopes[scope]
        scopes.update({
            scope: entry for scope, entry in saved["ledger"]["cap_monitor"]["scopes"].items()
            if scope.startswith(prefix)
        })
        cap_warnings = [warning for warning in cap_warnings if not warning.startswith(f"Soft cap: {prefix}")]
    prepared["next_ledger"]["cap_monitor"] = cap_monitor
    if reused_world is None and (warning := world_run["entry_diagnostics"]["presence"].get("warning")):
        prepared["validation"]["soft_adjustments"].append(warning)
    prepared["validation"]["soft_adjustments"].extend(cap_warnings)
    prepared["validation"]["soft_adjustments"].extend(resident_soft_adjustments)

    # ---- Step D2: G11 escalation consolidation (resident sheet lists) ----
    # A list the monitor has seen above its guide without a reduction for `escalate_after` active
    # observations gets one call whose only job is to fold its overlapping entries. Skipped when
    # hard errors already hold the episode, since nothing would apply.
    consolidations = [] if reused_residents is None else list(
        reused_residents["summary"]["validation"].get("consolidations") or []
    )
    due = vconsol.due_groups(cap_monitor, prepared["next_characters"], active_ids, episode_num, escalate_after,
                            block_text=block_text) \
        if prepared["validation"]["passed"] and reused_residents is None else []
    consolidate_job = (role_dir / "chronicler-consolidate.md").read_text(encoding="utf-8") if due else ""
    for group in due:
        rid = group.owner
        character = prepared["next_characters"][rid]
        scope = continuity["residents"].setdefault(rid, {"episodes": [], "arc": []})
        task = vconsol.Consolidation(
            group=group, character=character, history=scope.get("growth_history") or [],
            name=vctx.display_name(cast[rid]["name"]), episode=episode_num,
            recent_ids=[r["id"] for r in recent_history(scope.get("episodes") or [], limit=_recent_window())],
            block_text=block_text, template=consolidate_job, apply_edits=apply_numbered_edits,
            check_story_dates=_check_story_dates)
        count_before = len(task.lines)
        attempts: list[dict[str, Any]] = []
        try:
            result = vconsol.run_group(task, caller=caller, call_with_retry=_call_with_one_retry, chron_dir=chron_dir,
                                       max_verifications=continuity_settings["growth_verification_calls"],
                                       attempts=attempts)
        except vdrafts.DraftLoopError as exc:
            failure = _call_failure(group.label, exc, attempts)
            if not failure.contained:
                _held(group.stem, failure)
                raise failure from exc
            path = _dossier(group.stem, failure, f"Contained. The consolidation call for {cast[rid]['name']}'s "
                                                 f"{group.fallback_label} was dropped: the list stays as the growth pass left "
                                                 "it, and the call is tried again at the resident's next active observation. "
                                                 "Everything else from this episode applied.")
            contained_failures.append({"label": group.label, "scope": "resident_consolidation", "resident": rid,
                                       "group": group.scope, "kind": failure.kind,
                                       "dropped": f"consolidation of {group.fallback_label}", "errors": failure.errors,
                                       "dossier": path.name})
            vconsol.settle_monitor(cap_monitor, group, episode=episode_num, outcome="failed",
                                   count_before=count_before, count_after=count_before)
            consolidations.append({"group": group.scope, "label": group.label, "outcome": "failed",
                                   "count_before": count_before, "count_after": count_before})
            if verbose:
                print(f"  [Consolidation] {group.label} CONTAINED FAILURE: list unchanged")
            continue
        call_timings[group.label] = result["seconds"]
        outcome = "folded" if result["records"] else "nothing_to_fold"
        if result["records"]:
            if linking and group.kind == "world_knowledge":  # a folded line keeps the links of the lines it holds
                before_links = {**link_state["records"], **link_picks["resident"]}
                for item in result["reply"]["revise"]:
                    link_picks["resident"][vlinks.knowledge_key(rid, item["text"])] = list(dict.fromkeys(
                        t for i in item["replace"] for t in before_links.get(vlinks.knowledge_key(rid, task.lines[i - 1]), [])))
            vconsol.set_items(character, group, result["after_items"])
            scope.setdefault("growth_history", []).extend(result["records"])
            if result["map_history"]:
                prepared["next_ledger"]["residents"][rid].setdefault("map_history", []).extend(result["map_history"])
            prepared["resident_change_notes"].setdefault(rid, []).append(
                f"{group.fallback_label} consolidated ({count_before} -> {len(result['after'])})")
            try:
                prepared["rendered_char_tomls"][rid] = dump_character_toml(
                    character, shared_rules, original_text=original_char_texts.get(rid, ""))
            except Exception as exc:
                prepared["validation"]["hard_errors"].append(f"TOML serialization failed for {rid}.toml: {exc}")
                prepared["validation"]["passed"] = False
        vconsol.settle_monitor(cap_monitor, group, episode=episode_num, outcome=outcome,
                               count_before=count_before, count_after=len(result["after"]))
        consolidations.append({"group": group.scope, "label": group.label, "outcome": outcome,
                               "count_before": count_before, "count_after": len(result["after"])})
        if verbose:
            print(f"  [Consolidation] {group.label} {outcome} ({count_before} -> {len(result['after'])}, {result['seconds']}s)")
    _write_json(chron_dir / "chronicler-cap-monitor.json",
                {"monitor": cap_monitor, "warnings": cap_warnings, "consolidations": consolidations})

    # Save rehearsal preview files & compute unified diffs against current `world/`
    preview_dir = chron_dir / "chronicler-preview"
    if prepared["world_md"]:
        _atomic_write_text(preview_dir / "state" / "world.md", prepared["world_md"])
    _write_json(preview_dir / "state" / "ledger.json", prepared["next_ledger"])
    for res_id, md_text in sorted(prepared["resident_states_md"].items()):
        _atomic_write_text(preview_dir / "state" / f"{res_id}.md", md_text)
    for res_id, toml_text in sorted(prepared["rendered_char_tomls"].items()):
        _atomic_write_text(preview_dir / "characters" / f"{res_id}.toml", toml_text)

    file_diffs: dict[str, str] = {}
    # The night's archive keeps the versions in use where each resident was, and what could not be kept.
    place_worlds: dict[str, Any] = {
        "in_use": vmeet.in_use(characters, {rid: [p for p, there in visited.items() if rid in there] for rid in active_ids}) if linking else {},
        "not_on_their_map": versions_unplaced, "not_met": ep.get("places_not_met") or [], "relationships_out_of_date": []}
    place_state: list[tuple[str, str, bool]] = []
    if linking:
        for picks in link_picks.values():
            for record, targets in picks.items():
                vlinks.put(link_state, record, targets, add=record.startswith("addition:"))
        vlinks.note_happenings(link_state, prepared["next_ledger"].get("live_happenings") or [])
        relationships = vrel.load(sdir)
        place_worlds["relationships_out_of_date"] = vrel.mark_out_of_date(relationships, vrel.sources(
            all_places, vrel.described(wb, vctx.seed_place_descriptions(seed_text)), place_details,
            (prepared["next_ledger"].get("world_state") or {}).get("world_entries") or [], names, happenings=True), episode_num)
        place_state.append((vrel.STATE_PATH, vrel.dump(relationships), relationships != vrel.load(sdir)))
        met = vmeet.load_met(sdir)
        vmeet.keep_met(met, ep)
        place_state.append((vmeet.MET_PATH, vmeet.dump_met(met), met != vmeet.load_met(sdir)))
    prepared["place_state"] = {rel_path: text for rel_path, text, changed in (
        (vplaces.STATE_PATH, vplaces.dump(place_details), place_details != vplaces.load(sdir)),
        (vlinks.STATE_PATH, vlinks.dump(link_state), link_state != vlinks.load(sdir)), *place_state) if changed}
    for rel_path, text in prepared["place_state"].items():
        _atomic_write_text(preview_dir / rel_path, text)
        live = sdir / rel_path
        file_diffs[f"world/story/{rel_path}"] = _unified_diff(
            live.read_text(encoding="utf-8") if live.exists() else "", text, f"world/story/{rel_path}")
    if prepared["world_md"]:
        d = _unified_diff(existing_world_md, prepared["world_md"], "world/story/state/world.md")
        if d:
            file_diffs["world/story/state/world.md"] = d
    for res_id, md_text in sorted(prepared["resident_states_md"].items()):
        d = _unified_diff(existing_res_states.get(res_id, ""), md_text, f"world/story/state/{res_id}.md")
        if d:
            file_diffs[f"world/story/state/{res_id}.md"] = d
    for res_id, toml_text in sorted(prepared["rendered_char_tomls"].items()):
        d = _unified_diff(original_char_texts.get(res_id, ""), toml_text, f"world/worldbuilding/characters/{res_id}.toml")
        if d:
            file_diffs[f"world/worldbuilding/characters/{res_id}.toml"] = d

    validation = dict(prepared["validation"], timings_seconds=call_timings, contained_failures=contained_failures,
                      consolidations=consolidations)
    _write_json(chron_dir / "chronicler-validation.json", validation)

    # Build resident arc overview rows for the top of `EPISODE-TRANSCRIPT.md`
    resident_overview_rows: list[dict[str, Any]] = []
    for res_id in active_ids:
        info = ep["residents"][res_id]
        op = info.get("opening") or {}
        j_obj = info.get("journal") or {}
        rep = resident_replies.get(res_id) or {}
        r_led = (prepared["next_ledger"].get("residents") or {}).get(res_id) or {}
        resident_overview_rows.append({
            "id": res_id,
            "name": info.get("name") or cast[res_id]["name"],
            "starting_mood": info.get("starting_mood", "calm"),
            "opening_place": info.get("opening_resolved_place") or op.get("where_i_go", "?"),
            "ending_place": info.get("ending_place", "?"),
            "story_arc": _strip_leading_md_heading(str(rep.get("story_arc") or "")),
            "episode_experience": str(j_obj.get("entry") or "").strip(),
            "what_lingers": str(j_obj.get("what_lingers") or "").strip(),
            "active_conditions": [
                c["name"] + (f" at {c['place']}" if c.get("place") else "") + f" ({c.get('future_episodes', c.get('episodes_left', 0))} ep)"
                for c in (r_led.get("conditions") or [])
            ],
            "sheet_changes": prepared["resident_change_notes"].get(res_id, []),
        })

    world_state_out = prepared["next_ledger"].get("world_state") or default_world_state()

    # ---- Step D: Optional `--apply` commit to `world/` ----
    applied_mode = "rehearsal"
    committed_mem_count = 0
    embed_status = "not run (rehearsal)"
    if apply:
        legacy_maps = [rid for rid in active_ids if any(isinstance(item, str) for item in (characters[rid].get("world", {}).get("known_places") or []))]
        if legacy_maps:
            raise RuntimeError(
                "Structured resident maps require a reviewed migration before --apply; "
                "run `python tools/migrate_resident_maps.py --worldbuilding ../world/worldbuilding "
                "--preview-dir private/resident-map-migration`, review REVIEW.md, then re-run with --apply "
                "(see docs/resident-map-and-conditions-design.md). Legacy maps: " + ", ".join(legacy_maps)
            )
        if not validation["passed"]:
            _write_json(ep_dir / "chronicler-summary.json", {
                "episode": episode_num,
                "mode": "held_on_hard_error",
                "model": model_name,
                "episode_digest": prepared["episode_digest"],
                "world_state": world_state_out,
                "resident_overview": resident_overview_rows,
                "resident_replies": resident_replies,
                "resident_record_replies": record_replies,
                "world_record_reply": world_record_reply,
                **world_diagnostics,
                "world_reply": world_reply,
                "places_reply": places_reply,
                "place_checks": places_checks, "link_picks": link_picks, "place_worlds": place_worlds,
                "story_reply": story_reply,
                "set_aside": set_aside,
                "proposals": prepared["proposals"],
                "validation": validation,
                "file_diffs": file_diffs,
                "memory_record_count": len(memory_records),
                "memory_records_committed": 0,
                "contained_failures": contained_failures,
            })
            raise RuntimeError(
                "Chronicler hard rule check failed; world/ was NOT modified:\n- "
                + "\n- ".join(validation["hard_errors"])
            )
        embedder, embed_status = vn._try_embedder(no_embed or not memory_records)
        archive_summary = {
            "episode": episode_num,
            "episode_digest": prepared["episode_digest"],
            "world_state": world_state_out,
            "resident_overview": resident_overview_rows,
            "resident_replies": resident_replies,
            "resident_record_replies": record_replies,
            "resident_note_extension_flags": resident_note_extension_flags,
            "world_record_reply": world_record_reply,
            **world_diagnostics,
            "world_reply": world_reply,
            "places_reply": places_reply,
            "place_checks": places_checks, "link_picks": link_picks, "place_worlds": place_worlds,
            "story_reply": story_reply,
            "set_aside": set_aside,
            "proposals": prepared["proposals"],
            "validation": {
                "passed": validation["passed"],
                "hard_errors": validation["hard_errors"],
                "soft_adjustments": validation["soft_adjustments"],
                "proposal_count": validation["proposal_count"],
                "contained_failures": contained_failures,
            },
            "contained_failures": contained_failures,
            "modified_files": sorted(file_diffs.keys()),
            "memory_records_committed": len(memory_records),
        }
        apply_info = _apply_to_world(
            story_dir=sdir,
            worldbuilding_dir=wb,
            prepared=prepared,
            memory_records=memory_records,
            summary_for_archive=archive_summary,
            embedder=embedder,
            force=force,
        )
        applied_mode = "applied"
        committed_mem_count = apply_info["committed_memory_count"]
        if verbose:
            print(
                f"  [Applied -> world/] {len(file_diffs)} state/TOML file(s) updated, "
                f"{committed_mem_count} memory record(s) committed ({embed_status})"
            )

    summary = {
        "episode": episode_num,
        "mode": applied_mode,
        "model": model_name,
        "embed_status": embed_status,
        "episode_digest": prepared["episode_digest"],
        "world_state": world_state_out,
        "resident_overview": resident_overview_rows,
        "resident_replies": resident_replies,
        "resident_record_replies": record_replies,
        "resident_note_extension_flags": resident_note_extension_flags,
        "skipped_blank_relationships": skipped_relationships,
        "world_record_reply": world_record_reply,
        **world_diagnostics,
        "world_reply": world_reply,
        "places_reply": places_reply,
        "place_checks": places_checks, "link_picks": link_picks, "place_worlds": place_worlds,
        "story_reply": story_reply,
        "set_aside": set_aside,
        "proposals": prepared["proposals"],
        "validation": validation,
        "file_diffs": file_diffs,
        "memory_record_count": len(memory_records),
        "memory_records_committed": committed_mem_count,
        "contained_failures": contained_failures,
    }
    _write_json(ep_dir / "chronicler-summary.json", summary)

    if rerender_transcript and (ep_dir / "episode.json").exists():
        import venus_narrator as vnarr  # local import avoids circular import at module load
        dice_path = ep_dir / "dice-rolls.json"
        dice_log = json.loads(dice_path.read_text(encoding="utf-8")).get("rolls", []) if dice_path.exists() else []
        transcript_text = vnarr.render_transcript(
            ep,
            div,
            dice_log=dice_log,
            memory_records=memory_records or None,
            chronicler_summary=summary,
            model_name=model_name,
        )
        _atomic_write_text(ep_dir / "EPISODE-TRANSCRIPT.md", transcript_text)
        if verbose:
            print(f"  [Transcript] Refreshed top overview & Section 6 -> {ep_dir / 'EPISODE-TRANSCRIPT.md'}")

    if verbose:
        adj = len(validation["soft_adjustments"])
        props = len(prepared["proposals"])
        errs = len(validation["hard_errors"])
        print(f"  [Checks] passed={validation['passed']} ({errs} hard error(s), {adj} soft adjustment(s), {props} proposal(s))")
        for item in contained_failures:
            reason = item.get("reason") or (item["errors"][0] if item.get("errors") else "")
            detail = f" {json.dumps(item['item'], ensure_ascii=False)} ({reason})" if "item" in item else ""
            partly = "partly contained, " if item.get("outcome") == "partly contained" else ""
            print(f"  [CONTAINED] {item['label']}: {partly}dropped {item['dropped']}{detail}; see chronicler/{item['dossier']}")
    return summary


# ============================================================================
# CLI
# ============================================================================

def _resolve_episode_dir(arg: str) -> Path:
    p = Path(arg)
    if p.is_dir():
        return p
    candidate = EPISODE_OUTPUT / arg
    if candidate.is_dir():
        return candidate
    raise SystemExit(f"Episode folder not found: {arg!r} (checked {p} and {candidate})")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--episode-dir", required=True, help="episode folder path or folder name under private/night/episode/")
    parser.add_argument("--apply", action="store_true", help="commit validated updates, archive snapshot, and RAG memories to world/")
    parser.add_argument("--force", action="store_true", help="reapplication of an already-applied episode is temporarily disabled")
    parser.add_argument("--dry-run", action="store_true", help="assemble and save Chronicler prompts only without calling Ollama")
    parser.add_argument("--no-embed", action="store_true", help="skip Ollama CPU embedding when committing memory records")
    parser.add_argument("--model", default="gemma4:26b")
    parser.add_argument("--num-ctx", type=int, default=65536)
    parser.add_argument("--temperature", type=float, default=0.5)
    parser.add_argument("--think", action="store_true")
    parser.add_argument("--confirm-mode-change", action="store_true")
    args = parser.parse_args(argv)

    ep_dir = _resolve_episode_dir(args.episode_dir)
    caller = None if args.dry_run else _default_ollama_caller(args.model, args.num_ctx, args.temperature, args.think)
    try:
        summary = run_chronicler(
            ep_dir=ep_dir,
            apply=args.apply,
            force=args.force,
            dry_run=args.dry_run,
            no_embed=args.no_embed,
            caller=caller,
            model_name=args.model,
            confirm_mode_change=args.confirm_mode_change,
        )
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    if not args.dry_run and not summary["validation"]["passed"]:
        return 1
    return 0


if __name__ == "__main__":
    with vc.resumable():
        sys.exit(main())
