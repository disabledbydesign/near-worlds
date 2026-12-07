"""Single-source prompt assembler and visibility enforcer.

Reads machinery/prompts/context-map.toml directly so documentation and running code cannot drift.
Assembles prompts from exact verbatim slices of world/worldbuilding/seed.md, shared prompt blocks,
worldbuilding TOML files, chronicler state, and visibility-gated RAG memories (venus_memory.py).

Every assembly returns an AssembledPrompt containing:
  - verbatim:  the exact text sent to the local model
  - annotated: the exact same text wrapped with block provenance banners, source table, and withheld audit
  - manifest:  machine-readable provenance dict (paths, line numbers, SHA-256 hashes, withheld items, RAG trace)
"""
from __future__ import annotations

import hashlib
import os
import re
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config  # noqa: E402
import venus_memory as vm  # noqa: E402

REPO = config.REPO
PROMPTS = REPO / "prompts"
CONTEXT_MAP_PATH = PROMPTS / "context-map.toml"
SEED_STOP = "## 8."

DEFAULT_DIVINER_STORY_START = (
    "There are no episodes yet. The story starts in the Study with the Cat, Octopus, and Inkblob. "
    "More of the cast and settings can enter the story gradually."
)
DEFAULT_RESIDENT_STORY_START = (
    "Tonight is the first night recorded in your story. You live your ordinary life across your usual "
    "places, sharing the lakeside home with those you know."
)


class VisibilityError(PermissionError):
    """Raised when a context attempts to include a block outside its permitted visibility."""


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def fill_placeholders(template: str, fills: dict[str, str]) -> str:
    """Replace {placeholders} in one pass so braces inside injected world prose are never touched."""
    return re.sub(r"\{\w+\}", lambda m: fills.get(m.group(0), m.group(0)), template)


def display_name(name: str) -> str:
    return name[0].lower() + name[1:] if name.startswith("The ") else name


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower().removeprefix("the ")).strip("-")


# ============================================================================
# Seed & Worldbuilding Loaders (Single Source of Truth)
# ============================================================================

def load_context_map(path: Path | None = None) -> dict:
    p = path or CONTEXT_MAP_PATH
    data = tomllib.loads(p.read_text(encoding="utf-8"))
    if data.get("schema_version") != 1:
        raise ValueError(f"Unsupported context-map schema_version in {p}")
    return data


def load_places(worldbuilding: Path) -> dict[str, dict]:
    return tomllib.loads((worldbuilding / "places.toml").read_text(encoding="utf-8"))


def load_characters(worldbuilding: Path) -> tuple[dict, dict[str, dict]]:
    folder = worldbuilding / "characters"
    shared = tomllib.loads((folder / "_shared.toml").read_text(encoding="utf-8"))
    characters = {
        f.stem: tomllib.loads(f.read_text(encoding="utf-8"))
        for f in sorted(folder.glob("*.toml"))
        if not f.name.startswith("_")
    }
    return shared, characters


def extract_seed_section(seed_text: str, heading: str, *, strip_heading: bool = False) -> tuple[int, int, str]:
    """Extract a Markdown section starting at `heading` verbatim.

    Returns (start_line_1based, end_line_1based, extracted_text).
    Raises ValueError if the heading is missing or ambiguous.
    """
    lines = seed_text.splitlines()
    matches = [i for i, line in enumerate(lines) if line.strip() == heading.strip()]
    if len(matches) != 1:
        raise ValueError(f"Seed heading {heading!r} expected 1 match, found {len(matches)}")
    start = matches[0]
    level = len(heading) - len(heading.lstrip("#"))
    end = len(lines)
    for i in range(start + 1, len(lines)):
        stripped = lines[i].strip()
        if stripped.startswith("#"):
            h_level = len(stripped) - len(stripped.lstrip("#"))
            if h_level <= level:
                end = i
                break
        if level <= 2 and stripped == "---":
            end = i
            break
    # Trim trailing blank lines and trailing horizontal rules inside the slice
    while end > start + 1 and lines[end - 1].strip() in ("", "---"):
        end -= 1
    body_start = start + 1 if strip_heading else start
    while body_start < end and lines[body_start].strip() == "":
        body_start += 1
    body = "\n".join(lines[body_start:end]).strip()
    return body_start + 1, end, body


def seed_sections_one_to_seven(seed_text: str) -> tuple[int, int, str]:
    """Sections 1-7 of seed.md verbatim (stops before SEED_STOP)."""
    lines = seed_text.splitlines()
    cut = next((i for i, line in enumerate(lines) if line.startswith(SEED_STOP)), -1)
    if cut < 0:
        raise ValueError(f"Seed has no {SEED_STOP!r} heading; check where the visual spec starts.")
    end = cut
    while end > 0 and lines[end - 1].strip() in ("", "---"):
        end -= 1
    return 1, end, "\n".join(lines[:end]).rstrip()


def seed_places_list(seed_text: str) -> list[str]:
    _, _, sec = extract_seed_section(seed_text, "## 5. Places & Thresholds")
    return re.findall(r"^\d+\.\s+\*\*(.+?):\*\*", sec, re.M)


def seed_place_descriptions(seed_text: str) -> dict[str, str]:
    _, _, sec = extract_seed_section(seed_text, "## 5. Places & Thresholds")
    out: dict[str, str] = {}
    for m in re.finditer(r"^\d+\.\s+\*\*(.+?):\*\*\s*(.+)$", sec, re.M):
        out[m.group(1).strip()] = m.group(2).strip()
    return out


def extract_cast_entries(seed_text: str) -> dict[str, dict[str, Any]]:
    """Parse section 6 of seed.md into per-character entries with full and observable-only slices.

    Observable slice = header bullet + first sub-bullet (what anyone living alongside them sees).
    Full slice = header bullet + all sub-bullets (used for `Who you are` and Diviner/Narrator).
    """
    lines = seed_text.splitlines()
    start_line, end_line, _ = extract_seed_section(seed_text, "## 6. Cast, Roles & Character-Specific Behaviour")
    cast: dict[str, dict[str, Any]] = {}
    current_slug: str | None = None
    for idx in range(start_line - 1, end_line):
        line = lines[idx]
        m = re.match(r"^\* \*\*(The [^*]+)\*\*\s*\*\((.+?)\)\*(?:\s*—\s*(.+))?$", line)
        if m:
            full_name = m.group(1).strip()
            s = slug(full_name)
            current_slug = s
            cast[s] = {
                "slug": s,
                "name": full_name,
                "zones": [z.strip() for z in m.group(2).split(",")],
                "inline_desc": (m.group(3) or "").strip(),
                "lines": [line],
                "sub_bullets": [],
                "start_line": idx + 1,
                "end_line": idx + 1,
            }
        elif line.startswith("* ") or line.startswith("#") or line.strip() == "---":
            current_slug = None
        elif current_slug is not None and line.strip():
            entry = cast[current_slug]
            entry["lines"].append(line)
            entry["end_line"] = idx + 1
            if re.match(r"^\s{2,}\*\s+", line):
                entry["sub_bullets"].append(line.strip().lstrip("* ").strip())

    for entry in cast.values():
        entry["full_text"] = "\n".join(entry["lines"]).rstrip()
        if entry["sub_bullets"]:
            entry["observable_text"] = entry["sub_bullets"][0]
        elif entry["inline_desc"]:
            entry["observable_text"] = entry["inline_desc"]
        else:
            entry["observable_text"] = entry["full_text"]
    return cast


def resolve_home_places(zones: list[str], all_places: list[str]) -> list[str]:
    """Map a character's zone phrases from seed.md §6 onto exact place names from §5."""
    found: list[str] = []
    for zone in zones:
        words = [w for w in re.findall(r"[a-z]+", zone.lower()) if w not in ("the", "and", "damp", "edge")]
        if words and words[0] == "all":
            return list(all_places)
        for place in all_places:
            if words and words[0].rstrip("s") in place.lower() and place not in found:
                found.append(place)
    return found


# ============================================================================
# Provenance Structures
# ============================================================================

@dataclass
class RenderedBlock:
    block_id: str
    kind: str
    source: str
    source_detail: str
    visibility: list[str]
    text: str
    sha256: str
    chars: int
    source_links: list[dict[str, str]] = field(default_factory=list)
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass
class AssembledPrompt:
    context_name: str
    role: str
    resident_id: str | None
    effective_audience: list[str]
    blocks: list[RenderedBlock]
    skipped_conditional: list[dict[str, str]]
    skipped_optional: list[str]
    withheld: list[str]
    verbatim: str
    annotated: str
    manifest: dict[str, Any]
    context_map_path: Path = field(default_factory=lambda: CONTEXT_MAP_PATH)

    def render_annotated(self, base_dir: Path | None = None) -> str:
        """Render the annotated provenance Markdown with relative links resolved from `base_dir`."""
        return _render_annotated(
            context_name=self.context_name,
            role=self.role,
            resident_id=self.resident_id,
            audience=self.effective_audience,
            blocks=self.blocks,
            skipped_conditional=self.skipped_conditional,
            skipped_optional=self.skipped_optional,
            withheld=self.withheld,
            total_chars=len(self.verbatim),
            context_map_path=self.context_map_path,
            base_dir=base_dir,
        )


def _link_spec(label: str, path: Path, heading: str | None = None) -> dict[str, str]:
    spec = {"label": label, "path": str(path)}
    if heading:
        spec["heading"] = heading.lstrip("#").strip()
    return spec


def _format_md_link(spec: dict[str, str], base_dir: Path | None) -> str:
    target = Path(spec["path"])
    if base_dir is not None:
        rel = os.path.relpath(target, base_dir).replace("\\", "/")
    else:
        rel = os.path.relpath(target, REPO.parent).replace("\\", "/")
    url = quote(rel, safe="/:._-~")
    if spec.get("heading"):
        url += "#" + quote(spec["heading"], safe="")
    return f"[{spec['label']}]({url})"


def _format_source_links(block: RenderedBlock, base_dir: Path | None) -> str:
    if not block.source_links:
        return block.source_detail
    links = " + ".join(_format_md_link(s, base_dir) for s in block.source_links)
    extra = block.meta.get("link_suffix", "")
    return f"{links}{extra}"


# ============================================================================
# Dynamic Block Generators
# ============================================================================

def _gen_seed_full_diviner(ctx: dict) -> tuple[str, str, dict]:
    if ctx.get("seed_override") is not None:
        return ctx["seed_override"].strip(), "injected seed override", {}
    start, end, text = seed_sections_one_to_seven(ctx["seed_text"])
    return text, f"world/worldbuilding/seed.md (L{start}-L{end})", {
        "lines": [start, end],
        "links": [_link_spec(f"seed.md (L{start}-L{end})", ctx["worldbuilding"] / "seed.md")],
    }


def _gen_places_reach_diviner(ctx: dict) -> tuple[str, str, dict]:
    places_toml = ctx["places_toml"]
    lines = ["Use this map when deciding which places a happening reaches:"]
    for place, info in places_toml.items():
        open_to = ", ".join(info.get("open_to", []))
        neighbours = ", ".join(info.get("neighbours", []))
        lines.append(f"- **{place}** — Open to: {open_to}. Neighbours: {neighbours}.")
    return "\n".join(lines), "world/worldbuilding/places.toml", {
        "places": list(places_toml),
        "links": [_link_spec("places.toml", ctx["worldbuilding"] / "places.toml")],
    }


def _gen_diviner_story_so_far(ctx: dict) -> tuple[str, str, dict]:
    text = ctx.get("story_so_far") or DEFAULT_DIVINER_STORY_START
    src = ctx.get("story_so_far_source") or "default starting state"
    return text.strip(), src, {}


def _gen_places_for_resident(ctx: dict) -> tuple[str, str, dict]:
    descs = seed_place_descriptions(ctx["seed_text"])
    places_toml = ctx["places_toml"]
    homes = set(ctx["home_places"])
    lines = []
    for place, desc in descs.items():
        info = places_toml.get(place, {})
        neighbours = info.get("neighbours", [])
        open_to = info.get("open_to", [])
        marker = " *(one of your usual places)*" if place in homes else ""
        parts = [f"- **{place}**{marker}: {desc}"]
        if neighbours:
            parts.append(f"  - Connects to: {', '.join(neighbours)}.")
        if open_to:
            parts.append(f"  - Open to: {', '.join(open_to)}.")
        lines.append("\n".join(parts))
    return (
        "\n".join(lines),
        "world/worldbuilding/seed.md (§5) + world/worldbuilding/places.toml",
        {
            "home_places": sorted(homes),
            "links": [
                _link_spec("seed.md § Places & Thresholds", ctx["worldbuilding"] / "seed.md", "5. Places & Thresholds"),
                _link_spec("places.toml", ctx["worldbuilding"] / "places.toml"),
            ],
        },
    )


def _gen_character_self(ctx: dict) -> tuple[str, str, dict]:
    entry = ctx["cast"][ctx["resident_id"]]
    return (
        entry["full_text"],
        f"world/worldbuilding/seed.md (L{entry['start_line']}-L{entry['end_line']})",
        {
            "lines": [entry["start_line"], entry["end_line"]],
            "links": [
                _link_spec(
                    f"seed.md § Cast (L{entry['start_line']}-L{entry['end_line']})",
                    ctx["worldbuilding"] / "seed.md",
                    "6. Cast, Roles & Character-Specific Behaviour",
                )
            ],
        },
    )


def _stats_lines(stats: dict, order: list[str]) -> str:
    lines = []
    for stat in order:
        s = stats.get(stat, {})
        line = f"- **{stat.capitalize()} {s.get('value', 0):+d}.**"
        for key, label in (
            ("very_good_at", "Very good at"),
            ("good_at", "Good at"),
            ("poor_at", "Poor at"),
            ("very_poor_at", "Very poor at"),
        ):
            if s.get(key):
                line += f" {label}: {'; '.join(s[key])}."
        lines.append(line)
    return "\n".join(lines)


def _gen_character_sheet(ctx: dict) -> tuple[str, str, dict]:
    resident_id = ctx["resident_id"]
    character = ctx["characters"][resident_id]
    shared = ctx["shared_rules"]
    cast = ctx["cast"]
    rels = character.get("relationships", {})

    # 1. Stats
    stats_md = "### Stats\n\n" + _stats_lines(character.get("stats", {}), shared["stats"])

    # 2. Known others (Layer 1: observable base from seed.md + Layer 2: holder's regard & ways from <char>.toml)
    known_parts: list[str] = []
    known_slugs = list(rels.keys())
    for other_slug, rel in rels.items():
        other_entry = cast.get(other_slug)
        other_name = other_entry["name"] if other_entry else other_slug.capitalize()
        base_obs = other_entry["observable_text"] if other_entry else ""
        block_lines = [f"- **{other_name}.**"]
        if base_obs:
            block_lines.append(f"  - *What you observe of them:* {base_obs}")
        regard = rel.get("regard", "").strip()
        if regard:
            block_lines.append(f"  - *How you see them:* {regard}")
        ways = rel.get("ways") or []
        if ways:
            block_lines.append(f"  - *Ways you tend to be together:* {'; '.join(ways)}.")
        known_parts.append("\n".join(block_lines))
    others_body = "\n".join(known_parts) if known_parts else "You do not know anyone here yet."
    others_md = "### The others you know\n\n" + others_body

    # Record withheld unknown characters & private fields explicitly
    omitted_cast = [
        entry["name"] for s, entry in cast.items()
        if s != resident_id and s not in rels
    ]
    if omitted_cast:
        ctx["withheld"].append(f"Unknown characters omitted (not in relationships): {', '.join(omitted_cast)}")
    ctx["withheld"].append("Closeness scores, mood probability weights, and other characters' private interiority/stats/sides of relationships withheld")

    # 3. Tonight (starting mood + active conditions)
    mood = ctx["mood"]
    conditions = ctx.get("conditions") or []
    tonight_lines = [f"- **Starting mood:** {mood}."]
    for cond in conditions:
        line = f"- **Condition — {cond['name']}:** {cond.get('frame', 'Carry this through the night.')}"
        extras = []
        for key, label in (("good_at", "Good at"), ("poor_at", "Poor at")):
            if cond.get(key):
                extras.append(f"{label}: {cond[key]}")
        if extras:
            line += " (" + "; ".join(extras) + ".)"
        tonight_lines.append(line)
    tonight_md = "### Tonight\n\n" + "\n".join(tonight_lines)

    text = "\n\n".join([stats_md, others_md, tonight_md])
    src = f"world/worldbuilding/characters/{resident_id}.toml + _shared.toml + seed.md (§6 observable)"
    char_dir = ctx["worldbuilding"] / "characters"
    return text, src, {
        "known_others": known_slugs,
        "omitted_cast": omitted_cast,
        "mood": mood,
        "conditions": conditions,
        "links": [
            _link_spec(f"{resident_id}.toml", char_dir / f"{resident_id}.toml"),
            _link_spec("_shared.toml", char_dir / "_shared.toml"),
            _link_spec("seed.md § Cast", ctx["worldbuilding"] / "seed.md", "6. Cast, Roles & Character-Specific Behaviour"),
        ],
    }


def _gen_resident_story_so_far(ctx: dict) -> tuple[str, str, dict]:
    if ctx.get("resident_story_override") is not None:
        return (
            ctx["resident_story_override"].strip(),
            ctx.get("resident_story_source", "injected fixture state"),
            {},
        )
    state_file = ctx["story_dir"] / "state" / f"{ctx['resident_id']}.md"
    if state_file.exists():
        return state_file.read_text(encoding="utf-8").strip(), f"world/story/state/{ctx['resident_id']}.md", {
            "links": [_link_spec(f"state/{ctx['resident_id']}.md", state_file)],
        }
    return DEFAULT_RESIDENT_STORY_START, "default Night-1 baseline (no chronicler state file yet)", {}


def _gen_evening_situation(ctx: dict) -> tuple[str, str, dict]:
    divination = ctx["divination"]
    prior_leavers = ctx.get("prior_leavers") or []
    eligible = ctx.get("eligible_places") or ctx["home_places"]
    conditions = ctx.get("conditions") or []

    lines = [
        f"**The evening star (Venus):** {divination.get('venus_message', '').strip()}",
        "",
        f"**The sky and the weather:** {divination.get('sky_and_weather', '').strip()}",
    ]
    if prior_leavers:
        lines.append("")
        lines.append("**Before you chose, you noticed:**")
        for who, where in prior_leavers:
            lines.append(f"- {who} headed toward {where}.")
    else:
        lines.append("")
        lines.append("**Before you chose:** No one else has left yet.")

    if conditions:
        cond_names = ", ".join(c["name"] for c in conditions)
        lines.append("")
        lines.append(f"**How you feel tonight:** You are carrying these conditions: {cond_names}.")

    lines.append("")
    lines.append("**Your eligible places tonight:** " + "; ".join(eligible) + ".")

    ctx["withheld"].append(
        "Diviner hidden fields withheld: tonights_weave, all happenings (name, carries, woven_into_*, "
        "what_begins, where, how_it_can_be_sensed, what_it_leaves_open)"
    )
    return "\n".join(lines), "divination.json (venus_message, sky_and_weather only) + tonight's evening order", {
        "eligible_places": eligible,
        "prior_leavers": prior_leavers,
    }


def _gen_anglerfish_deep_sight(ctx: dict) -> tuple[str, str, dict]:
    divination = ctx["divination"]
    deep_items = []
    for h in divination.get("happenings", []):
        deep_senses = [
            s for s in h.get("how_it_can_be_sensed", [])
            if s.get("from") == "Underwater (The Deep)"
        ]
        if deep_senses:
            cosmo = h.get("woven_into_the_cosmology", "").strip()
            what = deep_senses[0].get("what", "").strip()
            deep_items.append(f"- **Deep current:** {cosmo}\n  - **What reaches the deep:** {what}")
    if not deep_items:
        return "", "divination.json (no happenings reach Underwater (The Deep))", {"count": 0}
    return (
        "\n".join(deep_items),
        "divination.json (Anglerfish deep-sight: woven_into_the_cosmology + deep `what`)",
        {"count": len(deep_items)},
    )


def _gen_recalled_memories(ctx: dict) -> tuple[str, str, dict]:
    retrieval: vm.RetrievalResult | None = ctx.get("memory_result")
    if retrieval is None:
        return "", "no memory query run", {"mode": "none", "recalled": []}
    if retrieval.blocked_by_visibility:
        ctx["withheld"].append(
            f"Memory RAG blocked {len(retrieval.blocked_by_visibility)} record(s) by visibility gate "
            f"(IDs: {', '.join(retrieval.blocked_by_visibility)})"
        )
    if retrieval.below_threshold:
        ctx["withheld"].append(
            f"Memory RAG filtered {retrieval.below_threshold} visible record(s) below relevance threshold"
        )
    if not retrieval.memories:
        return "", f"venus_memory ({retrieval.mode}; 0 matches of {retrieval.total_considered} visible)", {
            "mode": retrieval.mode,
            "recalled": [],
            "blocked_by_visibility": retrieval.blocked_by_visibility,
        }
    text = vm.format_recalled_memories(retrieval)
    trace = [
        {
            "id": m.record["id"],
            "episode": m.record["episode"],
            "score": m.score,
            "semantic": m.semantic_score,
            "tags": m.matched_tags,
            "terms": m.matched_terms,
        }
        for m in retrieval.memories
    ]
    ids_str = ", ".join(f"{t['id']} ({t['score']:.2f})" for t in trace)
    return text, f"venus_memory ({retrieval.mode}: {ids_str})", {
        "mode": retrieval.mode,
        "recalled": trace,
        "blocked_by_visibility": retrieval.blocked_by_visibility,
    }


def _gen_round_situation(ctx: dict) -> tuple[str, str, dict]:
    rd = ctx["round_data"]
    place = rd["place"]
    neighbours = ctx["places_toml"].get(place, {}).get("neighbours", [])
    others = rd.get("others_here") or []
    prev_outcome = rd.get("previous_outcome", "").strip()
    holding = rd.get("holding_reaction")
    conditions = rd.get("conditions") or ctx.get("conditions") or []
    notices = rd.get("notices") or []

    lines = [f"**Where you are:** {place}."]
    if neighbours:
        lines.append(f"**Neighbouring places you could move toward:** {', '.join(neighbours)}.")

    if others:
        lines.append("")
        lines.append("**Also visibly here:**")
        for o in others:
            lines.append(f"- **{o['who']}:** {o['doing']}")
    else:
        lines.append("")
        lines.append("**Also here:** Nobody else is visibly here.")

    if conditions:
        lines.append("")
        cond_parts = []
        for c in conditions:
            mods = []
            if c.get("good_at"):
                mods.append(f"good at: {c['good_at']}")
            if c.get("poor_at"):
                mods.append(f"poor at: {c['poor_at']}")
            cond_parts.append(f"{c['name']}" + (f" ({'; '.join(mods)})" if mods else ""))
        lines.append("**Active conditions on you:** " + "; ".join(cond_parts) + ".")

    if prev_outcome:
        lines.append("")
        lines.append(f"**What came of your last action:** {prev_outcome}")

    if holding:
        lines.append("")
        lines.append(
            f"**Your body reacted before you could choose:** {holding['reaction']} "
            f"(This moment touched: {holding['touched']}.)"
        )

    lines.append("")
    if notices:
        lines.append("**What your senses catch this round:**")
        for item in notices:
            lines.append(f"{item['number']}. {item['text']}")
    else:
        lines.append("**What your senses catch this round:** Nothing out of the ordinary reaches you right now (`notices` should be `[]`).")

    ctx["withheld"].append(
        "Missed perception rolls withheld (resident never told what it missed); other residents' inner thoughts & intentions withheld"
    )
    return "\n".join(lines), f"narrator round state (place={place}, {len(notices)} caught)", {
        "place": place,
        "neighbours": neighbours,
        "notice_count": len(notices),
        "has_holding_reaction": bool(holding),
    }


def _gen_exchange_situation(ctx: dict) -> tuple[str, str, dict]:
    ex = ctx["exchange_data"]
    lines = [
        f"**Where you are:** {ex['place']}.",
        f"**Who turned to you:** {ex['with_who']}.",
        "",
        f"**What you visibly saw and caught from them:** {ex['what_they_did']}",
    ]
    if ex.get("how_it_landed"):
        lines.append(f"**How the gesture landed for you:** {ex['how_it_landed']}")
    if ex.get("holding_reaction"):
        h = ex["holding_reaction"]
        lines.append("")
        lines.append(f"**Your body reacted before you could choose:** {h['reaction']} (This moment touched: {h['touched']}.)")
    ctx["withheld"].append("Other resident's private intention, mood, and rapport roll number withheld")
    return "\n".join(lines), f"narrator exchange state (with={ex['with_who']})", {
        "place": ex["place"],
        "with_who": ex["with_who"],
    }


def _gen_journal_situation(ctx: dict) -> tuple[str, str, dict]:
    jd = ctx.get("journal_data") or {}
    place = jd.get("ending_place", "where you ended the night")
    conditions = jd.get("conditions") or ctx.get("conditions") or []
    lines = [f"You are ending the night at **{place}**."]
    if conditions:
        lines.append("Conditions still with you: " + ", ".join(c["name"] for c in conditions) + ".")
    return "\n".join(lines), "end-of-night journal state", {"ending_place": place}


GENERATORS = {
    "seed_full_diviner": _gen_seed_full_diviner,
    "places_reach_diviner": _gen_places_reach_diviner,
    "diviner_story_so_far": _gen_diviner_story_so_far,
    "places_for_resident": _gen_places_for_resident,
    "character_self": _gen_character_self,
    "character_sheet": _gen_character_sheet,
    "resident_story_so_far": _gen_resident_story_so_far,
    "evening_situation": _gen_evening_situation,
    "anglerfish_deep_sight": _gen_anglerfish_deep_sight,
    "recalled_memories": _gen_recalled_memories,
    "round_situation": _gen_round_situation,
    "exchange_situation": _gen_exchange_situation,
    "journal_situation": _gen_journal_situation,
}


# ============================================================================
# Core Assembler
# ============================================================================

def compute_effective_audience(role: str, resident_id: str | None = None, home_places: list[str] | None = None) -> set[str]:
    tags = {"all_roles", role}
    if role == "resident":
        if home_places and "Indoors (The Study)" in home_places:
            tags.add("study_resident")
        if resident_id == "anglerfish":
            tags.add("anglerfish")
    return tags


def assemble_context(
    context_name: str,
    *,
    worldbuilding: Path | None = None,
    story_dir: Path | None = None,
    context_map: dict | None = None,
    prompts_dir: Path | None = None,
    resident_id: str | None = None,
    handle: str = "the person at the keyboard",
    mood: str = "calm",
    conditions: list[dict] | None = None,
    story_so_far: str | None = None,
    story_so_far_source: str | None = None,
    resident_story_override: str | None = None,
    resident_story_source: str | None = None,
    seed_override: str | None = None,
    characters_override: dict[str, dict] | None = None,
    divination: dict | None = None,
    prior_leavers: list[tuple[str, str]] | None = None,
    eligible_places: list[str] | None = None,
    round_data: dict | None = None,
    exchange_data: dict | None = None,
    journal_data: dict | None = None,
    memory_result: vm.RetrievalResult | None = None,
) -> AssembledPrompt:
    """Assemble any context declared in context-map.toml with strict visibility enforcement."""
    paths = config.story_paths()
    wb = worldbuilding or paths["worldbuilding"]
    sdir = story_dir or paths["story"]
    pdir = prompts_dir or PROMPTS
    cmap = context_map or load_context_map(pdir / "context-map.toml")

    if context_name not in cmap["contexts"]:
        raise KeyError(f"Unknown context {context_name!r} in context-map.toml")
    ctx_spec = cmap["contexts"][context_name]
    role = ctx_spec["role"]
    if role == "resident" and not resident_id:
        raise ValueError(f"Context {context_name!r} requires resident_id")

    seed_text = (wb / "seed.md").read_text(encoding="utf-8")
    places_toml = load_places(wb)
    shared_rules, characters = load_characters(wb)
    if characters_override is not None:
        characters = characters_override
    cast = extract_cast_entries(seed_text)
    all_places = seed_places_list(seed_text)

    home_places: list[str] = []
    fills: dict[str, str] = {"{handle}": handle}
    if resident_id:
        if resident_id not in cast:
            raise ValueError(f"Unknown resident {resident_id!r}; available in seed.md: {sorted(cast)}")
        if resident_id not in characters:
            raise ValueError(f"No character TOML file for {resident_id!r} in {wb / 'characters'}")
        full_name = cast[resident_id]["name"]
        home_places = resolve_home_places(cast[resident_id]["zones"], all_places)
        fills["{Name}"] = full_name
        fills["{name}"] = display_name(full_name)

    audience = compute_effective_audience(role, resident_id, home_places)
    withheld: list[str] = []
    if role == "resident" and context_name == "resident.system":
        withheld.append(
            "Seed meta subsections withheld: Project Process (Meta), Host-PC Echo & Pipeline Roles (Meta), "
            "Cross-Threshold Correspondences (Meta), Rare Visitors & Open Slots (Meta), "
            "Two-Speed Delivery/Signals/Showrunner Rules (Meta), Visual & Mockup Spec (§8)"
        )

    gen_ctx: dict[str, Any] = {
        "worldbuilding": wb,
        "seed_text": seed_text,
        "places_toml": places_toml,
        "shared_rules": shared_rules,
        "characters": characters,
        "cast": cast,
        "all_places": all_places,
        "home_places": home_places,
        "resident_id": resident_id,
        "story_dir": sdir,
        "mood": mood,
        "conditions": conditions or [],
        "story_so_far": story_so_far,
        "story_so_far_source": story_so_far_source,
        "resident_story_override": resident_story_override,
        "resident_story_source": resident_story_source,
        "seed_override": seed_override,
        "divination": divination or {},
        "prior_leavers": prior_leavers or [],
        "eligible_places": eligible_places,
        "round_data": round_data or {},
        "exchange_data": exchange_data or {},
        "journal_data": journal_data or {},
        "memory_result": memory_result,
        "withheld": withheld,
    }

    rendered_blocks: list[RenderedBlock] = []
    skipped_conditional: list[dict[str, str]] = []
    skipped_optional: list[str] = []

    for ref in ctx_spec["blocks"]:
        block_id = ref["id"]
        if block_id not in cmap["blocks"]:
            raise KeyError(f"Context {context_name!r} references undefined block {block_id!r}")
        bdef = cmap["blocks"][block_id]

        # Conditional inclusion (e.g. when = "study_resident" or "anglerfish")
        when_tag = ref.get("when")
        if when_tag and when_tag not in audience:
            skipped_conditional.append({"id": block_id, "requires": when_tag})
            withheld.append(f"Conditional block {block_id!r} skipped (requires {when_tag!r})")
            continue

        # Hard visibility check: NEVER allow a disallowed block into this context
        allowed = set(bdef.get("visibility", []))
        if not (allowed & audience):
            raise VisibilityError(
                f"Block {block_id!r} (visibility={sorted(allowed)}) is not permitted in "
                f"context {context_name!r} (audience={sorted(audience)})"
            )

        kind = bdef["kind"]
        heading = fill_placeholders(bdef["heading"], fills) if bdef.get("heading") else None
        meta: dict[str, Any] = {}
        source_links: list[dict[str, str]] = []

        if kind == "file":
            fpath = pdir / bdef["source"]
            raw = fpath.read_text(encoding="utf-8").strip()
            line_count = len(raw.splitlines())
            body = fill_placeholders(raw, fills)
            source_detail = f"machinery/prompts/{bdef['source']} (L1-L{line_count})"
            source_links = [_link_spec(f"{bdef['source']} (L1-L{line_count})", fpath)]
            meta["lines"] = [1, line_count]
        elif kind == "seed_section":
            strip_h = bool(heading)
            start_l, end_l, body = extract_seed_section(seed_text, bdef["source"], strip_heading=strip_h)
            clean_h = bdef["source"].lstrip("#").strip()
            source_detail = f"world/worldbuilding/seed.md ({bdef['source']}, L{start_l}-L{end_l})"
            source_links = [_link_spec(f"seed.md § {clean_h} (L{start_l}-L{end_l})", wb / "seed.md", clean_h)]
            meta["lines"] = [start_l, end_l]
        elif kind == "generator":
            gen_fn = GENERATORS.get(bdef["source"])
            if gen_fn is None:
                raise KeyError(f"Unknown generator {bdef['source']!r} for block {block_id!r}")
            body, source_detail, meta = gen_fn(gen_ctx)
            source_links = meta.pop("links", [])
        else:
            raise ValueError(f"Unknown block kind {kind!r} for block {block_id!r}")

        if not body.strip():
            if bdef.get("optional"):
                skipped_optional.append(block_id)
                continue
            raise ValueError(f"Required block {block_id!r} rendered empty in {context_name!r}")

        full_block_text = f"{heading}\n\n{body.strip()}" if heading else body.strip()
        rendered_blocks.append(RenderedBlock(
            block_id=block_id,
            kind=kind,
            source=bdef["source"],
            source_detail=source_detail,
            visibility=list(bdef["visibility"]),
            text=full_block_text,
            sha256=_sha256(full_block_text),
            chars=len(full_block_text),
            source_links=source_links,
            meta=meta,
        ))

    verbatim = "\n\n".join(b.text for b in rendered_blocks) + "\n"
    map_path = pdir / "context-map.toml"
    annotated = _render_annotated(
        context_name=context_name,
        role=role,
        resident_id=resident_id,
        audience=sorted(audience),
        blocks=rendered_blocks,
        skipped_conditional=skipped_conditional,
        skipped_optional=skipped_optional,
        withheld=withheld,
        total_chars=len(verbatim),
        context_map_path=map_path,
        base_dir=None,
    )
    manifest = {
        "context": context_name,
        "role": role,
        "resident": resident_id,
        "effective_audience": sorted(audience),
        "total_chars": len(verbatim),
        "est_tokens": round(len(verbatim) / 4),
        "blocks": [
            {
                "index": i + 1,
                "id": b.block_id,
                "kind": b.kind,
                "source": b.source_detail,
                "visibility": b.visibility,
                "chars": b.chars,
                "sha256": b.sha256,
                "meta": b.meta,
            }
            for i, b in enumerate(rendered_blocks)
        ],
        "skipped_conditional": skipped_conditional,
        "skipped_optional": skipped_optional,
        "withheld": withheld,
    }
    return AssembledPrompt(
        context_name=context_name,
        role=role,
        resident_id=resident_id,
        effective_audience=sorted(audience),
        blocks=rendered_blocks,
        skipped_conditional=skipped_conditional,
        skipped_optional=skipped_optional,
        withheld=withheld,
        verbatim=verbatim,
        annotated=annotated,
        manifest=manifest,
        context_map_path=map_path,
    )


def _render_annotated(
    *,
    context_name: str,
    role: str,
    resident_id: str | None,
    audience: list[str],
    blocks: list[RenderedBlock],
    skipped_conditional: list[dict[str, str]],
    skipped_optional: list[str],
    withheld: list[str],
    total_chars: int,
    context_map_path: Path = CONTEXT_MAP_PATH,
    base_dir: Path | None = None,
) -> str:
    est_tokens = round(total_chars / 4)
    who = f" · `{resident_id}`" if resident_id else ""
    map_link = _format_md_link(_link_spec("context-map.toml", context_map_path), base_dir)
    header = [
        f"# Prompt Provenance — `{context_name}`{who}",
        "",
        f"**Context map:** {map_link}  ",
        f"**Role:** `{role}` · **Effective audience:** `{', '.join(audience)}`  ",
        f"**Blocks:** {len(blocks)} included, {len(skipped_conditional)} conditional skipped, {len(skipped_optional)} optional empty  ",
        f"**Size:** {total_chars:,} chars (~{est_tokens:,} est. tokens)",
        "",
        "| # | Block ID | Kind | Source (click to edit) | Chars |",
        "|---|---|---|---|---|",
    ]
    for i, b in enumerate(blocks, 1):
        src_cell = _format_source_links(b, base_dir)
        header.append(f"| {i} | `{b.block_id}` | {b.kind} | {src_cell} | {b.chars:,} |")

    if skipped_optional:
        header += ["", "**Optional blocks omitted (empty):** " + ", ".join(f"`{s}`" for s in skipped_optional)]

    header += ["", "> [!warning]- Explicitly withheld from this context"]
    for w in withheld:
        header.append(f"> - {w}")
    header += ["", "---", ""]

    body_parts = []
    for i, b in enumerate(blocks, 1):
        vis = ", ".join(b.visibility)
        src_links = _format_source_links(b, base_dir)
        body_parts.append(
            f"> [!info] Block {i} · `{b.block_id}` · {src_links} · visibility: `{vis}`\n\n"
            f"{b.text}"
        )
    return "\n".join(header) + "\n\n---\n\n".join(body_parts) + "\n"
