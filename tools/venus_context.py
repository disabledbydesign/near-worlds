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
import json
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

BLOCK_TEXT_FILE = "block-text.toml"      # wording code places around generated content
CONDITIONS_FILE = "conditions.toml"      # conditions a resident can carry through a night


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


def load_block_text(prompts_dir: Path | None = None) -> dict:
    return tomllib.loads(((prompts_dir or PROMPTS) / BLOCK_TEXT_FILE).read_text(encoding="utf-8"))


def load_conditions(prompts_dir: Path | None = None) -> dict[str, dict]:
    """Conditions by name, each with its frame and any good_at / poor_at (prompts/conditions.toml)."""
    data = tomllib.loads(((prompts_dir or PROMPTS) / CONDITIONS_FILE).read_text(encoding="utf-8"))
    return {name: {"name": name, **spec} for name, spec in data.items()}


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


def _find_numbered_heading(seed_text: str, prefix: str) -> str:
    """Find the single level-2 heading beginning with `prefix` (e.g. '## 5.')."""
    matches = [line.strip() for line in seed_text.splitlines() if line.strip().startswith(prefix)]
    if len(matches) != 1:
        raise ValueError(f"Seed heading starting with {prefix!r} expected 1 match, found {len(matches)}")
    return matches[0]


def seed_places_list(seed_text: str) -> list[str]:
    heading = _find_numbered_heading(seed_text, "## 5.")
    _, _, sec = extract_seed_section(seed_text, heading)
    return re.findall(r"^\d+\.\s+\*\*(.+?):\*\*", sec, re.M)


def seed_place_entries(seed_text: str) -> dict[str, tuple[int, str]]:
    """Each place in seed section 5 with its 1-based line number and its description."""
    heading = _find_numbered_heading(seed_text, "## 5.")
    start, end, _ = extract_seed_section(seed_text, heading)
    lines = seed_text.splitlines()
    out: dict[str, tuple[int, str]] = {}
    for idx in range(start - 1, end):
        m = re.match(r"^\d+\.\s+\*\*(.+?):\*\*\s*(.+)$", lines[idx])
        if m:
            out[m.group(1).strip()] = (idx + 1, m.group(2).strip())
    return out


def seed_place_descriptions(seed_text: str) -> dict[str, str]:
    return {place: desc for place, (_, desc) in seed_place_entries(seed_text).items()}


def extract_cast_entries(seed_text: str) -> dict[str, dict[str, Any]]:
    """Parse section 6 of seed.md into per-character entries with full and observable-only slices.

    Observable slice = first sub-bullet (brief observable identity for acquaintances).
    Full slice = header bullet + all sub-bullets (used for `Who you are` and Diviner/Narrator).

    Subsections whose heading says "(Meta)" (the rare visitors and open slots) are not residents
    and are skipped: their entries speak about the project, not the world.
    """
    lines = seed_text.splitlines()
    heading = _find_numbered_heading(seed_text, "## 6.")
    start_line, end_line, _ = extract_seed_section(seed_text, heading)
    cast: dict[str, dict[str, Any]] = {}
    current_slug: str | None = None
    in_meta = False
    for idx in range(start_line - 1, end_line):
        line = lines[idx]
        if line.startswith("#"):
            in_meta = "(Meta)" in line
            current_slug = None
            continue
        if in_meta:
            continue
        m = re.match(r"^\* \*\*(The [^*]+)\*\*(?:\s*\*\((.+?)\)\*)?(?:\s*—\s*(.+))?$", line)
        if m:
            full_name = m.group(1).strip()
            s = slug(full_name)
            current_slug = s
            zones_raw = m.group(2)
            cast[s] = {
                "slug": s,
                "name": full_name,
                "zones": [z.strip() for z in zones_raw.split(",")] if zones_raw else [],
                "inline_desc": (m.group(3) or "").strip(),
                "lines": [line],
                "sub_bullets": [],
                "sub_bullet_lines": [],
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
                entry["sub_bullet_lines"].append(idx + 1)

    for entry in cast.values():
        entry["full_text"] = "\n".join(entry["lines"]).rstrip()
        if entry["sub_bullets"]:
            entry["observable_text"] = entry["sub_bullets"][0]
            entry["observable_line"] = entry["sub_bullet_lines"][0]
        elif entry["inline_desc"]:
            entry["observable_text"] = entry["inline_desc"]
            entry["observable_line"] = entry["start_line"]
        else:
            entry["observable_text"] = entry["full_text"]
            entry["observable_line"] = entry["start_line"]
    return cast


ZONE_FILLER = {"the", "and", "damp", "edge", "of"}


def resolve_home_places(zones: list[str], all_places: list[str]) -> list[str]:
    """Map a character's zone phrases from seed.md §6 onto exact place names from §5.

    When a character lists no explicit zone restrictions, all places on the map are available and
    the resident model develops its own spatial habits from its character description.
    """
    if not zones:
        return list(all_places)
    found: list[str] = []
    for zone in zones:
        for part in zone.split("/"):
            words = [w for w in re.findall(r"[a-z]+", part.lower()) if w not in ZONE_FILLER]
            if not words:
                continue
            if words[0] == "all":
                return list(all_places)
            key = words[0].rstrip("s")
            matches = [p for p in all_places if key in p.lower()]
            if not matches:
                raise ValueError(f"Zone {part.strip()!r} matches no place in seed section 5 ({', '.join(all_places)})")
            for place in matches:
                if place not in found:
                    found.append(place)
    return found


def seed_coverage(seed_text: str, used: list[list[int]]) -> list[dict[str, str]]:
    """For each seed subsection, whether a prompt included all, part or none of its text.

    `used` holds 1-based inclusive line ranges that the prompt's blocks took from seed.md.
    Subsections are the ### headings, the ## headings without any, and any text before the
    first ## heading. Only lines with words count (not blank lines, rules or headings).
    """
    lines = seed_text.splitlines()
    used_lines = {n for a, b in used for n in range(a, b + 1)}
    headings = [(i + 1, len(l) - len(l.lstrip("#")), l.lstrip("#").strip())
                for i, l in enumerate(lines) if re.match(r"^#{1,3}\s", l)]
    out = []
    bounds = headings + [(len(lines) + 1, 0, "")]
    first_h2 = next((n for n, lvl, _ in headings if lvl == 2), len(lines) + 1)
    sections = [("(seed preamble)", 1, first_h2 - 1)]
    for k, (n, lvl, title) in enumerate(headings):
        nxt = bounds[k + 1][0]
        if lvl == 3:
            sections.append((title, n + 1, nxt - 1))
        elif lvl == 2:
            # text between a ## heading and its first ### (or the next ##) is its own subsection
            sections.append((title, n + 1, nxt - 1))
    for title, a, b in sections:
        content = [n for n in range(a, b + 1)
                   if lines[n - 1].strip() and lines[n - 1].strip() != "---" and not lines[n - 1].startswith("#")]
        if not content:
            continue
        hit = sum(1 for n in content if n in used_lines)
        status = "included" if hit == len(content) else "withheld" if hit == 0 else "partly included"
        out.append({"section": title, "status": status, "lines": f"L{content[0]}-L{content[-1]}"})
    return out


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
#
# Every word a generator adds around its data comes from prompts/block-text.toml (via _t), so the
# wording can be edited there without touching code. Each generator also reports which seed lines
# it used (meta["seed_lines"]) so the withheld audit can be computed rather than asserted.

def _t(ctx: dict, key: str, **values: Any) -> str:
    """Fill one template from prompts/block-text.toml. Fails loudly on a missing or unfilled key."""
    section, name = key.split(".", 1)
    try:
        template = ctx["block_text"][section][name]
    except KeyError as exc:
        raise KeyError(f"prompts/block-text.toml has no [{section}] {name}") from exc
    ctx["block_text_used"].add(section)
    needed = set(re.findall(r"\{(\w+)\}", template))
    missing = needed - set(values)
    if missing:
        raise ValueError(f"block-text.toml [{section}] {name} needs {sorted(missing)}, which code does not supply")
    return fill_placeholders(template, {"{" + k + "}": str(v) for k, v in values.items()})


def _gen_seed_full_diviner(ctx: dict) -> tuple[str, str, dict]:
    if ctx.get("seed_override") is not None:
        return ctx["seed_override"].strip(), "injected seed override", {}
    start, end, text = seed_sections_one_to_seven(ctx["seed_text"])
    return text, f"world/worldbuilding/seed.md (L{start}-L{end})", {
        "lines": [start, end],
        "seed_lines": [[start, end]],
        "links": [_link_spec(f"seed.md (L{start}-L{end})", ctx["worldbuilding"] / "seed.md")],
    }


def _gen_places_reach_diviner(ctx: dict) -> tuple[str, str, dict]:
    places_toml = {k: v for k, v in ctx["places_toml"].items() if not k.startswith("_")}
    lines = [_t(ctx, "places_reach.intro")]
    for place, info in places_toml.items():
        lines.append(_t(
            ctx, "places_reach.place",
            place=place,
            open_to=", ".join(info.get("open_to", [])),
            neighbours=", ".join(info.get("neighbours", [])),
        ))
    return "\n".join(lines), "world/worldbuilding/places.toml", {
        "places": list(places_toml),
        "links": [_link_spec("places.toml", ctx["worldbuilding"] / "places.toml")],
    }


def _gen_diviner_story_so_far(ctx: dict) -> tuple[str, str, dict]:
    if ctx.get("story_so_far"):
        return ctx["story_so_far"].strip(), ctx.get("story_so_far_source") or "given story state", {}
    return _t(ctx, "story_start.diviner"), "default starting state", {}


def _subset_layout_prose(known: list[str], places_toml: dict[str, dict]) -> str:
    """Build concise natural-language layout prose strictly among the resident's known places."""
    known_set = set(known)
    seen_edges: set[tuple[str, str]] = set()
    clauses: list[str] = []
    for place in known:
        nbrs = [n for n in places_toml.get(place, {}).get("neighbours", []) if n in known_set]
        fresh = [n for n in nbrs if tuple(sorted((place, n))) not in seen_edges]
        for n in fresh:
            seen_edges.add(tuple(sorted((place, n))))
        if len(fresh) == 1:
            clauses.append(f"{place} connects to {fresh[0]}")
        elif len(fresh) == 2:
            clauses.append(f"{place} connects to {fresh[0]} and {fresh[1]}")
        elif len(fresh) > 2:
            clauses.append(f"{place} connects to {', '.join(fresh[:-1])}, and {fresh[-1]}")
    if not clauses:
        return ""
    return "; ".join(clauses) + "."


def _gen_places_for_resident(ctx: dict) -> tuple[str, str, dict]:
    entries = seed_place_entries(ctx["seed_text"])
    places_toml = ctx["places_toml"]
    resident_id = ctx["resident_id"]
    character = ctx["characters"][resident_id]
    known_raw = character.get("world", {}).get("known_places")
    known_set = set(known_raw) if known_raw else set(entries)
    visible_places = [p for p in entries if p in known_set]
    omitted_places = [p for p in entries if p not in known_set]

    if not omitted_places:
        layout = places_toml.get("_meta", {}).get("layout_prose", "").strip()
    else:
        layout = _subset_layout_prose(visible_places, places_toml)
        ctx["withheld"].append(f"Unknown places omitted (not in known_places): {', '.join(omitted_places)}")

    map_heading = _find_numbered_heading(ctx["seed_text"], "## 5.").lstrip("#").strip()
    lines = [_t(ctx, "places_for_resident.intro", layout=layout), ""] if layout else []
    for place in visible_places:
        _, desc = entries[place]
        lines.append(_t(ctx, "places_for_resident.place", place=place, description=desc))
    char_dir = ctx["worldbuilding"] / "characters"
    return (
        "\n".join(lines),
        f"world/worldbuilding/seed.md (§5) + places.toml + {resident_id}.toml [world.known_places]",
        {
            "places": visible_places,
            "omitted_places": omitted_places,
            "seed_lines": [[entries[p][0], entries[p][0]] for p in visible_places],
            "links": [
                _link_spec(f"seed.md § {map_heading}", ctx["worldbuilding"] / "seed.md", map_heading),
                _link_spec("places.toml", ctx["worldbuilding"] / "places.toml"),
                _link_spec(f"{resident_id}.toml", char_dir / f"{resident_id}.toml"),
            ],
        },
    )


def _gen_places_for_anglerfish(ctx: dict) -> tuple[str, str, dict]:
    entries = seed_place_entries(ctx["seed_text"])
    map_heading = _find_numbered_heading(ctx["seed_text"], "## 5.").lstrip("#").strip()
    deep_line, deep_desc = entries["The Deep"]
    lines = [
        _t(ctx, "places_for_anglerfish.intro"),
        "",
        _t(ctx, "places_for_anglerfish.deep", description=deep_desc),
        _t(ctx, "places_for_anglerfish.surface"),
    ]
    ctx["withheld"].append("Topside environment and map places withheld (The Study, The Porch, The Forest, The Dock)")
    return (
        "\n".join(lines),
        "world/worldbuilding/seed.md (§5 The Deep only)",
        {
            "places": ["The Deep", "The Water's Surface"],
            "seed_lines": [[deep_line, deep_line]],
            "links": [_link_spec(f"seed.md § {map_heading}", ctx["worldbuilding"] / "seed.md", map_heading)],
        },
    )


def _gen_character_personality(ctx: dict) -> tuple[str, str, dict]:
    resident_id = ctx["resident_id"]
    character = ctx["characters"][resident_id]
    pers = character.get("personality") or {}
    voice = (pers.get("voice") or "").strip()
    temperament = pers.get("temperament") or []
    emergent = pers.get("emergent_traits") or []
    if not voice and not temperament and not emergent:
        return "", f"world/worldbuilding/characters/{resident_id}.toml (empty [personality])", {}
    lines = [_t(ctx, "personality.heading"), "", _t(ctx, "personality.intro"), ""]
    if voice:
        lines.append(_t(ctx, "personality.voice", voice=voice))
        lines.append("")
    for text in temperament:
        lines.append(_t(ctx, "personality.item", text=text))
    if emergent:
        lines.append("")
        lines.append(_t(ctx, "personality.emergent_heading"))
        for text in emergent:
            lines.append(_t(ctx, "personality.item", text=text))
    char_dir = ctx["worldbuilding"] / "characters"
    return "\n".join(lines), f"world/worldbuilding/characters/{resident_id}.toml [personality]", {
        "has_voice": bool(voice),
        "temperament_count": len(temperament),
        "emergent_count": len(emergent),
        "links": [_link_spec(f"{resident_id}.toml", char_dir / f"{resident_id}.toml")],
    }


def _gen_character_world_knowledge(ctx: dict) -> tuple[str, str, dict]:
    resident_id = ctx["resident_id"]
    character = ctx["characters"][resident_id]
    items = character.get("world", {}).get("knowledge") or character.get("world_knowledge") or []
    if not items:
        return "", f"world/worldbuilding/characters/{resident_id}.toml (empty world.knowledge)", {}
    lines = [_t(ctx, "world_knowledge.intro"), ""]
    for text in items:
        lines.append(_t(ctx, "world_knowledge.item", text=text))
    char_dir = ctx["worldbuilding"] / "characters"
    return "\n".join(lines), f"world/worldbuilding/characters/{resident_id}.toml [world]", {
        "count": len(items),
        "links": [_link_spec(f"{resident_id}.toml", char_dir / f"{resident_id}.toml")],
    }


def _gen_character_body_vocab(ctx: dict) -> tuple[str, str, dict]:
    resident_id = ctx["resident_id"]
    character = ctx["characters"][resident_id]
    body_tbl = character.get("body") or {}
    char_dir = ctx["worldbuilding"] / "characters"
    form_vocab = body_tbl.get("form_vocabulary") or character.get("form_vocabulary")
    phys_vocab = body_tbl.get("physical_vocabulary") or character.get("physical_vocabulary")
    if form_vocab:
        items = form_vocab
        lines = [_t(ctx, "body_vocab.form_heading"), "", _t(ctx, "body_vocab.form_intro"), ""]
        kind = "body.form_vocabulary"
    elif phys_vocab:
        items = phys_vocab
        lines = [_t(ctx, "body_vocab.physical_heading"), "", _t(ctx, "body_vocab.physical_intro"), ""]
        kind = "body.physical_vocabulary"
    else:
        return "", f"world/worldbuilding/characters/{resident_id}.toml (no vocabulary)", {}
    for text in items:
        lines.append(_t(ctx, "body_vocab.item", text=text))
    return "\n".join(lines), f"world/worldbuilding/characters/{resident_id}.toml [{kind}]", {
        "vocab_kind": kind,
        "count": len(items),
        "links": [_link_spec(f"{resident_id}.toml", char_dir / f"{resident_id}.toml")],
    }


def _gen_character_self(ctx: dict) -> tuple[str, str, dict]:
    entry = ctx["cast"][ctx["resident_id"]]
    cast_heading = _find_numbered_heading(ctx["seed_text"], "## 6.").lstrip("#").strip()
    return (
        entry["full_text"],
        f"world/worldbuilding/seed.md (L{entry['start_line']}-L{entry['end_line']})",
        {
            "lines": [entry["start_line"], entry["end_line"]],
            "seed_lines": [[entry["start_line"], entry["end_line"]]],
            "links": [
                _link_spec(
                    f"seed.md § {cast_heading} (L{entry['start_line']}-L{entry['end_line']})",
                    ctx["worldbuilding"] / "seed.md",
                    cast_heading,
                )
            ],
        },
    )


def _stats_lines(ctx: dict, stats: dict, order: list[str]) -> str:
    lines = []
    for stat in order:
        s = stats.get(stat, {})
        line = _t(ctx, "character_sheet.stat", stat=stat.capitalize(), value=f"{s.get('value', 0):+d}")
        for key in ("very_good_at", "good_at", "poor_at", "very_poor_at"):
            if s.get(key):
                line += _t(ctx, f"character_sheet.{key}", items="; ".join(s[key]))
        lines.append(line)
    return "\n".join(lines)


def _gen_character_stats(ctx: dict) -> tuple[str, str, dict]:
    resident_id = ctx["resident_id"]
    character = ctx["characters"][resident_id]
    shared = ctx["shared_rules"]
    stats_md = _t(ctx, "character_sheet.stats_heading") + "\n\n" + _stats_lines(ctx, character.get("stats", {}), shared["stats"])
    char_dir = ctx["worldbuilding"] / "characters"
    return stats_md, f"world/worldbuilding/characters/{resident_id}.toml + _shared.toml", {
        "links": [
            _link_spec(f"{resident_id}.toml", char_dir / f"{resident_id}.toml"),
            _link_spec("_shared.toml", char_dir / "_shared.toml"),
        ],
    }


def _gen_character_known_others(ctx: dict) -> tuple[str, str, dict]:
    resident_id = ctx["resident_id"]
    character = ctx["characters"][resident_id]
    cast = ctx["cast"]
    rels = character.get("relationships", {})
    cast_heading = _find_numbered_heading(ctx["seed_text"], "## 6.").lstrip("#").strip()

    housemate_parts: list[str] = []
    other_parts: list[str] = []
    known_slugs = list(rels.keys())
    seed_lines: list[list[int]] = []
    for other_slug, rel in rels.items():
        other_entry = cast.get(other_slug)
        if other_entry is None:
            raise ValueError(
                f"{resident_id}.toml has a relationship with {other_slug!r}, who has no entry in the "
                f"resident subsections of seed.md section 6"
            )
        block_lines = [_t(ctx, "character_sheet.other", name=other_entry["name"])]
        if other_entry["observable_text"]:
            block_lines.append(_t(ctx, "character_sheet.observe", text=other_entry["observable_text"]))
            seed_lines.append([other_entry["observable_line"], other_entry["observable_line"]])
        regard = rel.get("regard", "").strip()
        if regard:
            block_lines.append(_t(ctx, "character_sheet.regard", text=regard))
        ways = rel.get("ways") or []
        if ways:
            block_lines.append(_t(ctx, "character_sheet.ways", items="; ".join(ways)))
        rendered = "\n".join(block_lines)
        if rel.get("group") == "housemate":
            housemate_parts.append(rendered)
        else:
            other_parts.append(rendered)

    sections: list[str] = []
    if housemate_parts:
        sections.append(
            _t(ctx, "character_sheet.housemates_heading")
            + "\n\n"
            + _t(ctx, "character_sheet.housemates_intro")
            + "\n\n"
            + "\n".join(housemate_parts)
        )
    if other_parts:
        sections.append(_t(ctx, "character_sheet.others_heading") + "\n\n" + "\n".join(other_parts))
    if not sections:
        sections.append(_t(ctx, "character_sheet.others_heading") + "\n\n" + _t(ctx, "character_sheet.nobody_known"))
    others_md = "\n\n".join(sections)

    omitted_cast = [entry["name"] for s, entry in cast.items() if s != resident_id and s not in rels]
    if omitted_cast:
        ctx["withheld"].append(f"Unknown characters omitted (not in relationships): {', '.join(omitted_cast)}")
    ctx["withheld"].append("Closeness scores and other characters' private interiority/stats/sides of relationships withheld")

    char_dir = ctx["worldbuilding"] / "characters"
    return others_md, f"world/worldbuilding/characters/{resident_id}.toml + seed.md (§6 observable)", {
        "known_others": known_slugs,
        "housemates": [s for s, r in rels.items() if r.get("group") == "housemate"],
        "omitted_cast": omitted_cast,
        "seed_lines": seed_lines,
        "links": [
            _link_spec(f"{resident_id}.toml", char_dir / f"{resident_id}.toml"),
            _link_spec(f"seed.md § {cast_heading}", ctx["worldbuilding"] / "seed.md", cast_heading),
        ],
    }


def _gen_character_tonight(ctx: dict) -> tuple[str, str, dict]:
    resident_id = ctx["resident_id"]
    mood = ctx["mood"]
    conditions = ctx.get("conditions") or []
    tonight_lines = [
        _t(ctx, "character_sheet.tonight_intro"),
        "",
        _t(ctx, "character_sheet.mood", mood=mood),
    ]
    for cond in conditions:
        frame = cond.get("frame") or _t(ctx, "character_sheet.condition_default_frame")
        line = _t(ctx, "character_sheet.condition", name=cond["name"], frame=frame)
        mods = [
            _t(ctx, f"character_sheet.condition_{key}", what=cond[key])
            for key in ("good_at", "poor_at") if cond.get(key)
        ]
        if mods:
            line += _t(ctx, "character_sheet.condition_mods", mods="; ".join(mods))
        tonight_lines.append(line)
    tonight_md = _t(ctx, "character_sheet.tonight_heading") + "\n\n" + "\n".join(tonight_lines)

    ctx["withheld"].append("Mood probability weights withheld")
    char_dir = ctx["worldbuilding"] / "characters"
    links = [
        _link_spec(f"{resident_id}.toml [moods]", char_dir / f"{resident_id}.toml"),
        _link_spec("conditions.toml", ctx["prompts_dir"] / CONDITIONS_FILE),
    ]
    return tonight_md, f"rolled mood from {resident_id}.toml [moods] + prompts/conditions.toml", {
        "mood": mood,
        "conditions": conditions,
        "links": links,
    }


def _gen_character_sheet(ctx: dict) -> tuple[str, str, dict]:
    s_text, _, s_meta = _gen_character_stats(ctx)
    o_text, _, o_meta = _gen_character_known_others(ctx)
    t_text, _, t_meta = _gen_character_tonight(ctx)
    text = "\n\n".join([s_text, o_text, t_text])
    return text, f"world/worldbuilding/characters/{ctx['resident_id']}.toml + _shared.toml + seed.md (§6)", {
        "known_others": o_meta["known_others"],
        "omitted_cast": o_meta["omitted_cast"],
        "mood": t_meta["mood"],
        "conditions": t_meta["conditions"],
        "seed_lines": o_meta["seed_lines"],
        "links": s_meta["links"] + [l for l in o_meta["links"] + t_meta["links"] if l not in s_meta["links"]],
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
    if ctx["resident_id"] == "anglerfish":
        key = "story_start.resident_deep"
    else:
        rels = ctx["characters"][ctx["resident_id"]].get("relationships") or {}
        key = "story_start.resident" if rels else "story_start.resident_solo"
    return _t(ctx, key), "default Episode-1 baseline (no chronicler state file yet)", {}


def _gen_evening_situation(ctx: dict) -> tuple[str, str, dict]:
    divination = ctx["divination"]
    prior_leavers = ctx.get("prior_leavers") or []
    eligible = ctx.get("eligible_places") or ctx["home_places"]
    conditions = ctx.get("conditions") or []

    if ctx["resident_id"] == "anglerfish":
        lines = [
            _t(ctx, "evening.venus_deep", venus_message=divination.get("venus_message", "").strip()),
        ]
        ctx["withheld"].append("Topside sky_and_weather withheld from deep-only Anglerfish")
    else:
        lines = [
            _t(ctx, "evening.venus", venus_message=divination.get("venus_message", "").strip()),
            "",
            _t(ctx, "evening.sky", sky_and_weather=divination.get("sky_and_weather", "").strip()),
            "",
        ]
    if prior_leavers:
        lines.append(_t(ctx, "evening.leavers_heading"))
        for who, where in prior_leavers:
            lines.append(_t(ctx, "evening.leaver", who=who, where=where))
    elif ctx["characters"][ctx["resident_id"]].get("relationships"):
        lines.append(_t(ctx, "evening.no_leavers"))

    if conditions:
        lines.append("")
        lines.append(_t(ctx, "evening.conditions", names=", ".join(c["name"] for c in conditions)))

    lines.append("")
    lines.append(_t(ctx, "evening.places", places="; ".join(eligible)))

    if ctx["resident_id"] == "anglerfish":
        ctx["withheld"].append(
            "Diviner hidden fields withheld: episode_weave, non-deep happenings, and for deep happenings: "
            "name, carries, woven_into_the_currents/soul/places_and_residents, what_begins, where, what_it_leaves_open"
        )
    else:
        ctx["withheld"].append(
            "Diviner hidden fields withheld: episode_weave, all happenings (name, carries, woven_into_*, "
            "what_begins, where, how_it_can_be_sensed, what_it_leaves_open)"
        )
    return "\n".join(lines), "divination.json (venus_message, sky_and_weather only) + opening turn order", {
        "eligible_places": eligible,
        "prior_leavers": prior_leavers,
    }


def _gen_anglerfish_deep_sight(ctx: dict) -> tuple[str, str, dict]:
    divination = ctx["divination"]
    deep_place = ctx["block_def"].get("place")
    if not deep_place:
        raise KeyError("context-map.toml [blocks.anglerfish_deep_sight] needs `place`")
    deep_items = []
    for h in divination.get("happenings", []):
        deep_senses = [s for s in h.get("how_it_can_be_sensed", []) if s.get("from") == deep_place]
        if deep_senses:
            deep_items.append(_t(
                ctx, "deep_sight.item",
                cosmology=h.get("woven_into_the_cosmology", "").strip(),
                what=deep_senses[0].get("what", "").strip(),
            ))
    if not deep_items:
        return "", f"divination.json (no happenings reach {deep_place})", {"count": 0}
    return (
        "\n".join(deep_items),
        f"divination.json (deep sight: woven_into_the_cosmology + `what` at {deep_place})",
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
    if retrieval.over_budget:
        ctx["withheld"].append(
            f"Memory RAG left out {len(retrieval.over_budget)} relevant record(s) for space "
            f"(IDs: {', '.join(retrieval.over_budget)})"
        )
    if not retrieval.memories:
        return "", f"venus_memory ({retrieval.mode}; 0 matches of {retrieval.total_considered} visible)", {
            "mode": retrieval.mode,
            "recalled": [],
            "blocked_by_visibility": retrieval.blocked_by_visibility,
        }
    lines = [_t(ctx, "memories.intro")]
    for m in retrieval.memories:
        rec = m.record
        label = _t(ctx, "memories.label", episode=rec["episode"], kind=_t(ctx, f"memories.kind_{rec['kind']}"))
        lines.append(_t(ctx, "memories.item", label=label, text=rec["text"].strip()))
    trace = [
        {
            "id": m.record["id"],
            "episode": m.record["episode"],
            "score": m.score,
            "semantic": m.semantic_score,
            "tags": m.matched_tags,
            "terms": m.matched_terms,
            "why": m.why,
        }
        for m in retrieval.memories
    ]
    ids_str = ", ".join(f"{t['id']} ({t['score']:.2f})" for t in trace)
    return "\n".join(lines), f"venus_memory ({retrieval.mode}: {ids_str})", {
        "mode": retrieval.mode,
        "recalled": trace,
        "blocked_by_visibility": retrieval.blocked_by_visibility,
    }


def _holding_line(ctx: dict, holding: dict) -> str:
    return _t(ctx, "holding.reaction", reaction=holding["reaction"], touched=holding["touched"])


def _gen_round_situation(ctx: dict) -> tuple[str, str, dict]:
    rd = ctx["round_data"]
    place = rd["place"]
    neighbours = ctx["places_toml"].get(place, {}).get("neighbours", [])
    others = rd.get("others_here") or []
    prev_outcome = rd.get("previous_outcome", "").strip()
    holding = rd.get("holding_reaction")
    conditions = rd.get("conditions") or ctx.get("conditions") or []
    notices = rd.get("notices") or []

    lines = [_t(ctx, "round.where", place=place)]
    if neighbours:
        lines.append(_t(ctx, "round.neighbours", neighbours=", ".join(neighbours)))

    lines.append("")
    if others:
        lines.append(_t(ctx, "round.others_heading"))
        for o in others:
            lines.append(_t(ctx, "round.other", who=o["who"], doing=o["doing"]))
    else:
        lines.append(_t(ctx, "round.nobody"))

    if conditions:
        cond_parts = []
        for c in conditions:
            mods = [_t(ctx, f"round.condition_{key}", what=c[key]) for key in ("good_at", "poor_at") if c.get(key)]
            cond_parts.append(_t(ctx, "round.condition_mods", name=c["name"], mods="; ".join(mods)) if mods else c["name"])
        lines.append("")
        lines.append(_t(ctx, "round.conditions", conditions="; ".join(cond_parts)))

    if prev_outcome:
        lines.append("")
        lines.append(_t(ctx, "round.last_action", outcome=prev_outcome))

    for ev in rd.get("room_events") or []:
        if isinstance(ev, str) and ev.strip():
            lines.append("")
            lines.append(_t(ctx, "round.room_event", event=ev.strip()))

    if holding:
        lines.append("")
        lines.append(_holding_line(ctx, holding))

    lines.append("")
    if notices:
        lines.append(_t(ctx, "round.caught_heading"))
        for item in notices:
            lines.append(_t(ctx, "round.caught_item", number=item["number"], text=item["text"]))
    else:
        lines.append(_t(ctx, "round.caught_nothing"))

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
        _t(ctx, "exchange.where", place=ex["place"]),
        _t(ctx, "exchange.who", who=ex["with_who"]),
    ]
    if ex.get("also_present"):
        lines.append(_t(ctx, "exchange.also_present", others=", ".join(ex["also_present"])))
    focus = (ex.get("focus") or "").strip()
    if focus and focus.lower() != "each other":
        lines.append(_t(ctx, "exchange.focus", focus=focus))
    lines += [
        "",
        _t(ctx, "exchange.what", what=ex["what_they_did"]),
    ]
    if ex.get("how_it_landed"):
        lines.append(_t(ctx, "exchange.landed", landed=ex["how_it_landed"]))
    if ex.get("holding_reaction"):
        lines.append("")
        lines.append(_holding_line(ctx, ex["holding_reaction"]))
    ctx["withheld"].append("Other resident's private intention, mood, and rapport roll number withheld")
    return "\n".join(lines), f"narrator exchange state (with={ex['with_who']})", {
        "place": ex["place"],
        "with_who": ex["with_who"],
    }


def _gen_journal_situation(ctx: dict) -> tuple[str, str, dict]:
    jd = ctx.get("journal_data") or {}
    place = jd.get("ending_place") or _t(ctx, "journal.place_default")
    conditions = jd.get("conditions") or ctx.get("conditions") or []
    lines = [_t(ctx, "journal.place", place=place)]
    if conditions:
        lines.append(_t(ctx, "journal.conditions", names=", ".join(c["name"] for c in conditions)))
    if jd.get("last_outcome"):
        lines.append("")
        lines.append(_t(ctx, "journal.last_action", outcome=jd["last_outcome"]))
    if jd.get("holding_reaction"):
        lines.append("")
        lines.append(_holding_line(ctx, jd["holding_reaction"]))
    for ev in jd.get("room_events") or []:
        if isinstance(ev, str) and ev.strip():
            lines.append("")
            lines.append(_t(ctx, "journal.room_event", event=ev.strip()))
    others = jd.get("others_here") or []
    if others:
        lines.append("")
        lines.append(_t(ctx, "journal.others_heading"))
        for o in others:
            lines.append(_t(ctx, "journal.other", who=o["who"], doing=o["doing"]))
    return "\n".join(lines), "end-of-episode journal state", {"ending_place": place}


def _gen_turn_recap(ctx: dict) -> tuple[str, str, dict]:
    """Compact right-now status strip + 4-bullet synthesis checklist placed right above JSON instructions."""
    name = ctx["cast"][ctx["resident_id"]]["name"]
    parts = [f"Mood: {ctx['mood']}"]
    conditions = ctx.get("conditions") or []
    if conditions:
        parts.append("Conditions: " + ", ".join(c["name"] for c in conditions))
    else:
        parts.append("Conditions: none")

    rd = ctx.get("round_data")
    ex = ctx.get("exchange_data")
    jd = ctx.get("journal_data")
    if rd:
        parts.append(f"Place: {rd['place']}")
        others = [o["who"] for o in rd.get("others_here") or []]
        parts.append("Also here: " + (", ".join(others) if others else "nobody visibly here"))
    elif ex:
        parts.append(f"Place: {ex['place']}")
        parts.append(f"With: {ex['with_who']}")
    elif jd and jd.get("ending_place"):
        parts.append(f"Ending place: {jd['ending_place']}")

    voice = ((ctx["characters"][ctx["resident_id"]].get("personality") or {}).get("voice") or "").strip()
    lines = [
        _t(ctx, "turn_recap.status_line", name=name, parts=" | ".join(parts)),
    ]
    if voice:
        lines.append(_t(ctx, "turn_recap.voice_line", voice=voice))
    lines += [
        "",
        _t(ctx, "turn_recap.checklist_heading"),
        _t(ctx, "turn_recap.checklist", name=name),
    ]
    return "\n".join(lines), "turn status recap + voice cue + synthesis checklist", {"status_parts": parts}


def _gen_narrator_cast_dossier(ctx: dict) -> tuple[str, str, dict]:
    """Single-source dossier of every active resident for the Narrator: seed §6 entry, temperament,
    physical/form vocabulary, stats & exact exceptions, known places, and pairwise relationships."""
    active = ctx.get("active_residents") or sorted(ctx["characters"])
    cast = ctx["cast"]
    chars = ctx["characters"]
    shared = ctx["shared_rules"]
    char_dir = ctx["worldbuilding"] / "characters"

    blocks: list[str] = []
    links: list[dict[str, str]] = []
    seed_lines: list[list[int]] = []
    for res_id in active:
        entry = cast[res_id]
        ch = chars[res_id]
        seed_lines.append([entry["start_line"], entry["end_line"]])
        links.append(_link_spec(f"{res_id}.toml", char_dir / f"{res_id}.toml"))

        lines = [f"### {entry['name']} (`{res_id}`)", "", entry["full_text"]]
        pers = ch.get("personality") or {}
        if pers.get("temperament"):
            lines.append("- **Temperament:** " + "; ".join(pers["temperament"]))
        if pers.get("emergent_traits"):
            lines.append("- **Emergent traits:** " + "; ".join(pers["emergent_traits"]))
        body = ch.get("body") or {}
        vocab = body.get("form_vocabulary") or body.get("physical_vocabulary") or []
        if vocab:
            label = "Form vocabulary" if body.get("form_vocabulary") else "Body & signals"
            lines.append(f"- **{label}:** " + "; ".join(vocab))
        known_places = ch.get("world", {}).get("known_places") or []
        if known_places:
            lines.append("- **Known places (spatial horizon):** " + ", ".join(known_places))
        lines.append("- **Stats:**")
        for s_line in _stats_lines(ctx, ch.get("stats", {}), shared["stats"]).splitlines():
            lines.append("  " + s_line)
        rels = ch.get("relationships") or {}
        if rels:
            rel_parts = []
            for other, r in sorted(rels.items()):
                grp = f" [{r['group']}]" if r.get("group") else ""
                ways = f" (ways: {'; '.join(r['ways'])})" if r.get("ways") else ""
                rel_parts.append(f"{other}{grp} closeness={r.get('closeness', 0):+d}{ways}")
            lines.append("- **Relationships:** " + "; ".join(rel_parts))
        else:
            lines.append("- **Relationships:** none yet (stranger to all other residents)")
        blocks.append("\n".join(lines))

    return (
        "\n\n".join(blocks),
        f"seed.md (§6) + characters/*.toml ({', '.join(active)})",
        {"active_residents": active, "seed_lines": seed_lines, "links": links},
    )


def _gen_narrator_divination(ctx: dict) -> tuple[str, str, dict]:
    """Episode's divination for the Narrator (stripped of host-PC current names)."""
    div = ctx.get("divination") or {}
    weave = (div.get("episode_weave") or div.get("tonights_weave") or "").strip()
    lines = []
    if weave:
        lines.append(f"**Episode weave:** {weave}")
    if div.get("venus_message"):
        lines.append(f"**Venus:** {div['venus_message'].strip()}")
    if div.get("sky_and_weather"):
        lines.append(f"**Sky and weather:** {div['sky_and_weather'].strip()}")
    happenings = div.get("happenings") or []
    if happenings:
        lines.append("")
        lines.append("### Happenings stirring")
        for h in happenings:
            lines.append(f"- **{h.get('name', 'Unnamed')}** (starts at: {h.get('where', '?')})")
            if h.get("what_begins"):
                lines.append(f"  - *What begins:* {h['what_begins'].strip()}")
            if h.get("woven_into_the_cosmology"):
                lines.append(f"  - *Cosmology:* {h['woven_into_the_cosmology'].strip()}")
            if h.get("what_it_leaves_open"):
                lines.append(f"  - *Leaves open:* {h['what_it_leaves_open'].strip()}")
            for s in h.get("how_it_can_be_sensed") or []:
                lines.append(f"  - *From {s['from']}:* full: {s['what'].strip()} | edge: {s['edge'].strip()}")
    ctx["withheld"].append("Host-PC readings, day_summary, work, and current names (`carries`) withheld from Narrator")
    return "\n".join(lines), "episode divination.json (in-world fields only)", {"happening_count": len(happenings)}


def _gen_narrator_round_input(ctx: dict) -> tuple[str, str, dict]:
    nd = ctx.get("narrator_data") or {}
    lines = [f"**Round {nd.get('round_num', 1)} of {nd.get('max_rounds', 4)}**"]
    lines.append("")
    lines.append("### Active happenings")
    for h in nd.get("active_happenings") or []:
        places = ", ".join(s["from"] for s in h.get("how_it_can_be_sensed") or [])
        lines.append(f"- **{h['name']}** (reaches: {places})")
    lines.append("")
    lines.append("### Residents' intentions this round")
    for res_id, state in (nd.get("residents") or {}).items():
        conds = ", ".join(c["name"] for c in state.get("conditions") or []) or "none"
        lines.append(
            f"- **`{res_id}`** at **{state['place']}** (mood: {state['mood']}; conditions: {conds})"
        )
        lines.append("  ```json\n  " + json.dumps(state["reply"], ensure_ascii=False) + "\n  ```")
    return "\n".join(lines), f"narrator round {nd.get('round_num', 1)} state", {}


def _gen_narrator_resolve_input(ctx: dict) -> tuple[str, str, dict]:
    nd = ctx.get("narrator_data") or {}
    lines = [f"**Resolving Round {nd.get('round_num', 1)} of {nd.get('max_rounds', 4)}**", ""]
    lines.append("### Residents' current places and intentions")
    for res_id, state in (nd.get("residents") or {}).items():
        conds = ", ".join(c["name"] for c in state.get("conditions") or []) or "none"
        lines.append(f"- **`{res_id}`** at **{state['place']}** (conditions: {conds}): {json.dumps(state['reply'], ensure_ascii=False)}")
    lines.append("")
    lines.append("### Exact dice outcomes rolled by code")
    for line in nd.get("roll_lines") or ["(No uncertain rolls were needed this round.)"]:
        lines.append(f"- {line}")
    if nd.get("exchange_summaries"):
        lines.append("")
        lines.append("### Exchanges that took place this round")
        for line in nd["exchange_summaries"]:
            lines.append(f"- {line}")
    lines.append("")
    lines.append("### Rolled happening turns")
    for h_name, turn_outcome in (nd.get("happening_turns") or {}).items():
        lines.append(f"- **{h_name}:** `{turn_outcome}`")
    return "\n".join(lines), f"narrator resolve inputs (round {nd.get('round_num', 1)})", {}


def _gen_narrator_exchange_input(ctx: dict) -> tuple[str, str, dict]:
    nd = ctx.get("narrator_data") or {}
    lines = [
        f"**Place:** {nd.get('place', '?')}",
        f"**Speaker:** `{nd.get('speaker', '?')}` ({nd.get('speaker_name', '?')})",
        f"**Listener:** `{nd.get('listener', '?')}` ({nd.get('listener_name', '?')})",
    ]
    if nd.get("also_present"):
        lines.append(f"**Also present in this exchange:** {', '.join(nd['also_present'])}")
    if nd.get("focus") and str(nd["focus"]).strip().lower() != "each other":
        lines.append(f"**Shared focus (happening / object):** {nd['focus']}")
    lines += [
        f"**Relationship:** {nd.get('relationship_summary', 'strangers')}",
        f"**Communication roll:** {nd.get('roll_summary', 'clear housemate cue (no roll)')}",
        "",
        f"**Speaker's outward intention (`what_i_do`):** {nd.get('speaker_action', '')}",
    ]
    return "\n".join(lines), f"exchange beat ({nd.get('speaker')} -> {nd.get('listener')})", {}


GENERATORS = {
    "seed_full_diviner": _gen_seed_full_diviner,
    "places_reach_diviner": _gen_places_reach_diviner,
    "diviner_story_so_far": _gen_diviner_story_so_far,
    "places_for_resident": _gen_places_for_resident,
    "places_for_anglerfish": _gen_places_for_anglerfish,
    "character_world_knowledge": _gen_character_world_knowledge,
    "character_self": _gen_character_self,
    "character_personality": _gen_character_personality,
    "character_body_vocab": _gen_character_body_vocab,
    "character_stats": _gen_character_stats,
    "character_known_others": _gen_character_known_others,
    "character_tonight": _gen_character_tonight,
    "character_sheet": _gen_character_sheet,
    "resident_story_so_far": _gen_resident_story_so_far,
    "evening_situation": _gen_evening_situation,
    "anglerfish_deep_sight": _gen_anglerfish_deep_sight,
    "recalled_memories": _gen_recalled_memories,
    "round_situation": _gen_round_situation,
    "exchange_situation": _gen_exchange_situation,
    "journal_situation": _gen_journal_situation,
    "turn_recap": _gen_turn_recap,
    "narrator_cast_dossier": _gen_narrator_cast_dossier,
    "narrator_divination": _gen_narrator_divination,
    "narrator_round_input": _gen_narrator_round_input,
    "narrator_resolve_input": _gen_narrator_resolve_input,
    "narrator_exchange_input": _gen_narrator_exchange_input,
}


# ============================================================================
# Core Assembler
# ============================================================================

def compute_effective_audience(
    role: str,
    resident_id: str | None = None,
    home_places: list[str] | None = None,
    audiences: dict[str, dict] | None = None,
) -> set[str]:
    """Visibility tags for one context: every role gets all_roles and its own role; a resident also
    gets each tag in context-map.toml [audiences] whose rule it meets."""
    tags = {"all_roles", role}
    if role == "resident":
        for tag, rule in (audiences or {}).items():
            if "home_place" in rule and rule["home_place"] in (home_places or []):
                tags.add(tag)
            if "resident" in rule and rule["resident"] == resident_id:
                tags.add(tag)
            if "residents" in rule and resident_id in rule["residents"]:
                tags.add(tag)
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
    active_residents: list[str] | None = None,
    narrator_data: dict | None = None,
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

    audience = compute_effective_audience(role, resident_id, home_places, cmap.get("audiences"))
    withheld: list[str] = []

    gen_ctx: dict[str, Any] = {
        "worldbuilding": wb,
        "prompts_dir": pdir,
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
        "active_residents": active_residents,
        "narrator_data": narrator_data or {},
        "withheld": withheld,
        "block_text": load_block_text(pdir),
        "block_text_used": set(),
        "block_def": {},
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
            meta["seed_lines"] = [[start_l, end_l]]
        elif kind == "generator":
            gen_fn = GENERATORS.get(bdef["source"])
            if gen_fn is None:
                raise KeyError(f"Unknown generator {bdef['source']!r} for block {block_id!r}")
            gen_ctx["block_text_used"] = set()
            gen_ctx["block_def"] = bdef
            body, source_detail, meta = gen_fn(gen_ctx)
            source_links = meta.pop("links", [])
            if gen_ctx["block_text_used"]:
                sections = sorted(gen_ctx["block_text_used"])
                meta["block_text"] = sections
                source_links.append(_link_spec(
                    "block-text.toml [" + ", ".join(sections) + "]", pdir / BLOCK_TEXT_FILE))
                source_detail += " + machinery/prompts/block-text.toml [" + ", ".join(sections) + "]"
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

    # What of the seed this prompt carries, computed from the lines its blocks actually used.
    used_seed = [r for b in rendered_blocks for r in b.meta.get("seed_lines", [])]
    coverage = seed_coverage(seed_text, used_seed) if used_seed else []
    not_included = [c["section"] for c in coverage if c["status"] == "withheld"]
    partly = [c["section"] for c in coverage if c["status"] == "partly included"]
    if not_included:
        withheld.append("Seed sections not included: " + "; ".join(not_included))
    if partly:
        withheld.append("Seed sections only partly included: " + "; ".join(partly))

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
        "seed_coverage": coverage,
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
