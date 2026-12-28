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
import random
import re
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
import venus_cast as vcast  # noqa: E402
import config  # noqa: E402
import venus_dice as vdice
import venus_memory as vm  # noqa: E402
import venus_resident_map as resident_map  # noqa: E402
import venus_continuity as vcontinuity  # noqa: E402
import venus_reach  # noqa: E402
import venus_sheets  # noqa: E402
import venus_voice  # noqa: E402
import venus_wandering  # noqa: E402

REPO = config.REPO
PROMPTS = REPO / "prompts"
CONTEXT_MAP_PATH = PROMPTS / "context-map.toml"
SEED_STOP = "## 8."

BLOCK_TEXT_FILE = "block-text.toml"      # wording code places around generated content
CONDITIONS_FILE = "conditions.toml"      # conditions a resident can carry through a night
MOODS_FILE = "moods.toml"                # optional: a frame and good-at / poor-at per board mood
# Who may set a standing condition (`set_by` in conditions.toml): code (tired, from the late-night
# flag), the narrator during an episode, or the resident's growth chronicler across episodes.
CONDITION_ROLES = ("code", "narrator", "growth")
# Roles that always work inside one resident's view, and get exactly that resident's visibility tags.
RESIDENT_ROLES = ("resident", "resident_chronicler", "storyteller")
MOOD_KEYS = ("frame", "good_at", "poor_at")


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
    _validate_context_modes(data)
    return data


def _validate_context_modes(data: dict) -> None:
    for context in data.get("contexts", {}).values():
        for ref in context.get("blocks", []):
            if "mode" in ref:
                config.validate_perspective_mode(ref["mode"])


def require_ready_prompts(prompts_dir: Path | None = None) -> None:
    """Block live model runs while any prompt contains unfinished wording."""
    root = prompts_dir if prompts_dir is not None else PROMPTS
    pending = [path.relative_to(root).as_posix() for path in sorted(root.rglob("*"))
               if path.is_file() and b"PENDING-GEMINI" in path.read_bytes()]
    if pending:
        raise RuntimeError("Live model run blocked by PENDING-GEMINI in prompts/: " + ", ".join(pending))


def load_block_text(prompts_dir: Path | None = None, steps: bool = False) -> dict:
    """The wording code places around things. Words marked for one way of answering a turn (venus_voice.only_where) are
    settled here, so that nobody ever meets a mark: the whole form's, unless `steps` asks for a turn written in steps."""
    def settled(value: Any) -> Any:
        if isinstance(value, dict):
            return {k: settled(v) for k, v in value.items()}
        if isinstance(value, list):
            return [settled(v) for v in value]
        return venus_voice.in_this_way(value, steps) if isinstance(value, str) and "[[" in value else value
    return settled(tomllib.loads(((prompts_dir or PROMPTS) / BLOCK_TEXT_FILE).read_text(encoding="utf-8")))


def _read_conditions_file(prompts_dir: Path | None = None) -> dict[str, dict]:
    """prompts/conditions.toml as written, with each table's `set_by` checked."""
    path = (prompts_dir or PROMPTS) / CONDITIONS_FILE
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    for name, spec in data.items():
        roles = spec.get("set_by") if isinstance(spec, dict) else None
        if (not isinstance(roles, list) or not roles
                or any(r not in CONDITION_ROLES for r in roles)):
            raise ValueError(f"{path}: [{name}] set_by must be a nonempty list drawn from {list(CONDITION_ROLES)}; "
                             f"found {roles!r}")
    return data


def load_conditions(prompts_dir: Path | None = None) -> dict[str, dict]:
    """Conditions by name, each with its frame and any good_at / poor_at (prompts/conditions.toml).
    `set_by` stays in the file; read it with condition_names_set_by()."""
    return {name: {"name": name, **{k: v for k, v in spec.items() if k != "set_by"}}
            for name, spec in _read_conditions_file(prompts_dir).items()}


def condition_names_set_by(role: str, prompts_dir: Path | None = None) -> list[str]:
    """The standing conditions in prompts/conditions.toml that `role` may set, in file order."""
    if role not in CONDITION_ROLES:
        raise ValueError(f"Unknown condition role {role!r}; known: {list(CONDITION_ROLES)}")
    return [name for name, spec in _read_conditions_file(prompts_dir).items() if role in spec["set_by"]]


def load_moods(prompts_dir: Path | None = None, board: list[str] | None = None) -> dict[str, dict]:
    """Optional mood frames by board mood (prompts/moods.toml): {} when the file is absent.

    Each table is a `frame` with an optional `good_at` and `poor_at`, used the way a condition's
    are. With `board` given, every table must name a mood on it.
    """
    path = (prompts_dir or PROMPTS) / MOODS_FILE
    if not path.is_file():
        return {}
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    out: dict[str, dict] = {}
    for name, spec in data.items():
        if board is not None and name not in board:
            raise ValueError(f"{path}: [{name}] is not a mood on the board in _shared.toml ({', '.join(board)})")
        if not isinstance(spec, dict) or not isinstance(spec.get("frame"), str) or not spec["frame"].strip():
            raise ValueError(f"{path}: [{name}] needs a nonempty frame")
        unknown = set(spec) - set(MOOD_KEYS)
        if unknown:
            raise ValueError(f"{path}: [{name}] has keys code does not use: {sorted(unknown)} (known: {list(MOOD_KEYS)})")
        for key in ("good_at", "poor_at"):
            if key in spec and not (isinstance(spec[key], str) and spec[key].strip()):
                raise ValueError(f"{path}: [{name}] {key} must be a nonempty string")
        out[name] = {"name": name, **spec}
    return out


def mood_as_condition(mood_defs: dict[str, dict], mood: str | None) -> dict[str, Any] | None:
    """The rolled mood's good_at / poor_at in the shape a roll reads a condition, or None when the
    mood has no table or no modifier. Marked `_mood`, so a roll's log names it as a mood."""
    spec = (mood_defs or {}).get(mood or "")
    if not spec or not any(spec.get(k) for k in ("good_at", "poor_at")):
        return None
    return {"name": mood, **{k: spec[k] for k in ("frame", "good_at", "poor_at") if spec.get(k)}, "_mood": True}


def materialize_condition(cond_defs: dict[str, dict], name: str, place: str | None = None,
                          who: str | None = None) -> dict[str, Any]:
    """Build a runtime condition dict from prompts/conditions.toml. A named place fills a
    place-scoped condition's `place_frame` / `place_<modifier>` ({place}, e.g. uneasy); a
    named companion fills `who_frame` / `who_<modifier>` ({who}; no table uses it today). Without one, or where
    the table has no such key, the plain `frame` and modifiers stand."""
    if name not in cond_defs:
        raise KeyError(f"Unknown condition {name!r}; available in conditions.toml: {sorted(cond_defs)}")
    raw = cond_defs[name]
    out: dict[str, Any] = {"name": name}
    if raw.get("frame"):
        out["frame"] = raw["frame"]
    for key in ("good_at", "poor_at", "very_good_at", "very_poor_at"):
        if raw.get(key):
            out[key] = raw[key]
    for slot, value in (("place", place), ("who", who)):
        if not value:
            continue
        out[slot] = value
        fills = {"{" + slot + "}": value}
        if raw.get(f"{slot}_frame"):
            out["frame"] = fill_placeholders(raw[f"{slot}_frame"], fills)
        for key in ("good_at", "poor_at", "very_good_at", "very_poor_at"):
            if raw.get(f"{slot}_{key}"):
                out[key] = fill_placeholders(raw[f"{slot}_{key}"], fills)
    return out


def load_places(worldbuilding: Path) -> dict[str, dict]:
    return venus_reach.load_reaches(worldbuilding)


def load_characters(worldbuilding: Path) -> tuple[dict, dict[str, dict]]:
    folder = worldbuilding / "characters"
    shared = tomllib.loads((folder / "_shared.toml").read_text(encoding="utf-8"))
    characters = {
        f.stem: tomllib.loads(f.read_text(encoding="utf-8"))
        for f in sorted(folder.glob("*.toml"))
        if not f.name.startswith("_")
    }
    for res_id, character in characters.items():
        _check_mood_tells(res_id, character, shared.get("board"))
        venus_sheets.check(res_id, character)
    vcast.learn(characters)
    return shared, characters


def _check_mood_tells(resident_id: str, character: dict, board: list[str] | None) -> None:
    """A sheet's optional [mood_tells]: board moods only, each a line or a list of lines."""
    table = character.get("mood_tells")
    if table is None:
        return
    if not isinstance(table, dict):
        raise ValueError(f"{resident_id}.toml: [mood_tells] must be a table keyed by mood")
    for mood, tell in table.items():
        if board is not None and mood not in board:
            raise ValueError(f"{resident_id}.toml: [mood_tells] {mood!r} is not a mood on the board in _shared.toml")
        lines = tell if isinstance(tell, list) else [tell]
        if not lines or not all(isinstance(t, str) and t.strip() for t in lines):
            raise ValueError(f"{resident_id}.toml: [mood_tells] {mood!r} must be a nonempty line or list of lines")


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
    # Its text without the heading (`body`), and any lines a generator or a question list gives a name of their own, for a
    # turn writing (tools/venus_turn_writing.py).
    parts: dict[str, Any] = field(default_factory=dict)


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

def _gathers(character: dict | None) -> bool:
    """Whether this body notices in parts that only sometimes come together. Nothing addresses it as "you"."""
    return ((character or {}).get("self") or {}).get("where_the_i_lives") == venus_sheets.GATHERS


def _t(ctx: dict, key: str, **values: Any) -> str:
    """Fill one template from prompts/block-text.toml. Fails loudly on a missing or unfilled key."""
    section, name = key.split(".", 1)
    try:
        template = (ctx.get("own_wording") or {}).get(section, {}).get(name) or ctx["block_text"][section][name]
    except KeyError as exc:
        raise KeyError(f"prompts/block-text.toml has no [{section}] {name}") from exc
    ctx["block_text_used"].add(section)
    needed = set(re.findall(r"\{(\w+)\}", template))
    missing = needed - set(values)
    if missing:
        raise ValueError(f"block-text.toml [{section}] {name} needs {sorted(missing)}, which code does not supply")
    return fill_placeholders(template, {"{" + k + "}": str(v) for k, v in values.items()})


def _piece(ctx: dict, key: str, **values: Any) -> str:
    """Fill the body of an engine template, with turn-writing wording where supplied."""
    section, name = key.split(".", 1)
    labels = tomllib.loads((PROMPTS / "turn-writing" / "labels.toml").read_text(encoding="utf-8"))
    own = ctx.get("own_wording") or {}   # a body in parts has its own lines first: the shared plainer ones say "you"
    template = (own and (labels["gathers"]["words"].get(key) or own.get(section, {}).get(name))) or labels["words"].get(key) or ctx["block_text"][section][name]
    if template.startswith("**"):
        label, _, body = template[2:].partition("**")
        template = body.removeprefix(":").lstrip() or label.rstrip(":")
    return fill_placeholders(template, {"{" + k + "}": str(v) for k, v in values.items()}).strip()


def _whole_line(ctx: dict, key: str, **values: Any) -> str:
    """A line of a body in parts with its own label left on, in the turn-writing wording where there is one."""
    section, name = key.split(".", 1)
    labels = tomllib.loads((PROMPTS / "turn-writing" / "labels.toml").read_text(encoding="utf-8"))
    template = labels["gathers"]["words"].get(key) or ctx["block_text"][section][name]
    return fill_placeholders(template, {"{" + k + "}": str(v) for k, v in values.items()}).strip()


def _t_dropping(ctx: dict, key: str, slot: str, **values: Any) -> str:
    """Fill a template from prompts/block-text.toml with an empty {slot} taken out cleanly: a
    "; " or ", " before it goes with it, and so does a label colon ("…:** {slot}" keeps the "**")."""
    section, name = key.split(".", 1)
    try:
        template = (ctx.get("own_wording") or {}).get(section, {}).get(name) or ctx["block_text"][section][name]
    except KeyError as exc:
        raise KeyError(f"prompts/block-text.toml has no [{section}] {name}") from exc
    token = re.escape("{" + slot + "}")
    dropped = re.sub(r":(\**)[ \t]*" + token, r"\1", template)
    dropped = re.sub(r"[ \t]*[;,][ \t]*" + token, "", dropped)
    dropped = re.sub(r"[ \t]*" + token, "", dropped)
    return _t({**ctx, "own_wording": {}, "block_text": {**ctx["block_text"], section: {**ctx["block_text"][section], name: dropped}}},
              key, **values)


def chronicler_evidence(ctx: dict, experiences: list[dict], *,
                        earlier: list[dict] = (), history: list[dict] = ()) -> tuple[list[dict], list[dict], str]:
    """Select recent evidence and one earlier episode for an optional revision highlight."""
    def episode_number(exp: dict) -> int:
        match = re.fullmatch(r"episode-(\d+)", str(exp.get("episode_id")))
        return int(match[1]) if match else 0

    limit = ctx["max_inline_experiences"]
    recent = sorted(experiences, key=episode_number)[-limit:] if limit else []
    highlight = sorted(earlier, key=episode_number)[-1:]
    shown = {e["episode_id"] for e in recent + highlight}
    omitted = len({e["episode_id"] for e in (*experiences, *earlier, *history)} - shown)
    return recent, highlight, _t(ctx, "chronicler.experiences_omitted_note", omitted=omitted) if omitted else ""


def chronicler_revision_highlight(ctx: dict, revision: dict) -> str:
    """Render the earlier wording with the episode of its replacement when recorded."""
    episode = revision.get("episode_id")
    if episode:
        return _t(ctx, "world_passes.revision_highlight", episode=episode, text=revision["text"])
    return _t(ctx, "world_passes.revision_highlight_no_episode", text=revision["text"])


def chronicler_evidence_item(ctx: dict, item: dict, *, revision: dict | None = None,
                             history: list[dict] = (), key: str = "experiences") -> dict:
    """Project an evidence-bearing item for a prompt, leaving its store intact."""
    # Older developing notes can carry earlier wording alongside their current text.
    revisions = [old for old in item.get("history") or [] if isinstance(old, dict) and old.get("text")]
    if revisions and revision is None:
        revision = revisions[-1]
        history = [*history, *(exp for old in revisions[:-1] for exp in old.get("experiences") or [])]
        item = {field: value for field, value in item.items() if field != "history"}
    recent, highlight, omitted = chronicler_evidence(
        ctx, item.get(key) or [], earlier=(revision or {}).get("experiences") or [], history=history)
    shown = {**item, key: [*recent, *([omitted] if omitted else [])]}
    if revision:
        shown[chronicler_revision_highlight(ctx, revision)] = {"experiences": highlight}
    return shown


def compact_chronicler_evidence(ctx: dict, value: Any) -> Any:
    """Limit nested evidence in staged operations and standing map entries."""
    if isinstance(value, list):
        return [compact_chronicler_evidence(ctx, item) for item in value]
    if not isinstance(value, dict):
        return value
    return {key: (chronicler_evidence_item(ctx, {key: item}, key=key)[key]
                  if key in ("experiences", "experiences_append") and isinstance(item, list)
                  else compact_chronicler_evidence(ctx, item))
            for key, item in value.items()}


def chronicler_citations(experiences: list[dict]) -> str:
    return "; ".join(f"{exp['episode_id']}: {exp['experience']}" for exp in experiences)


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
    reaches = ctx["places_toml"].get("_reaches", {})
    if reaches:
        lines.append(_t(ctx, "places_reach.reaches_intro"))
        lines.extend(_t(ctx, "places_reach.reach", id=ident, description=description)
                     for ident, description in reaches.items())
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


def _strip_markdown_subsection(text: str, heading: str) -> tuple[str, bool]:
    """Remove a single Markdown subsection (e.g. '### Emerging themes') while keeping surrounding sections."""
    lines = text.splitlines()
    target = heading.strip()
    level = len(target) - len(target.lstrip("#"))
    out: list[str] = []
    skipping = False
    removed = False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("#"):
            h_lvl = len(stripped) - len(stripped.lstrip("#"))
            if stripped == target:
                skipping = True
                removed = True
                continue
            if skipping and h_lvl <= level:
                skipping = False
        if not skipping:
            out.append(line)
    cleaned = re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()
    return cleaned, removed


def _recent_happening_kinds(ctx: dict, episodes: list[dict]) -> str:
    """D1a: the kinds the Diviner gave its own happenings over the last
    `[continuity].recent_kinds_episodes` world episodes, read from each stored world record.
    Episodes saved before D1a carry no `kind` and contribute nothing; with none at all, no section.
    Only the Diviner sees this: no other role's context reads a happening's `kind`."""
    window = config.continuity_settings()["recent_kinds_episodes"]
    recent = episodes[-window:]
    items = []
    for index, record in enumerate(recent, start=len(episodes) - len(recent) + 1):
        happenings = ((record.get("details") or {}).get("divination") or {}).get("happenings") or []
        kinds = [h["kind"].strip() for h in happenings
                 if isinstance(h, dict) and not h.get("carried_from")
                 and isinstance(h.get("kind"), str) and h["kind"].strip()]
        if kinds:
            items.append(_t(ctx, "diviner_story.recent_kinds_item",
                            episode=record.get("episode") or record.get("id") or index, kinds="; ".join(kinds)))
    if not items:
        return ""
    return (_t(ctx, "diviner_story.recent_kinds") + "\n\n" + _t(ctx, "diviner_story.recent_kinds_intro")
            + "\n" + "\n".join(items))


def _records_include_diviner_output(ctx: dict, records: list[dict]) -> bool:
    markers = {ctx["block_text"]["world_digest"][key] for key in ("caught", "not_caught")}
    return any(record.get("text") and (
        ((record.get("details") or {}).get("divination") or {}).get("happenings")
        or markers.intersection(record["text"].splitlines())) for record in records)


def _diviner_ledger_record(ctx: dict, *, full: bool) -> tuple[str, str, dict]:
    # Import here: the chronicler itself imports this assembler.
    import venus_chronicler as chronicler
    ledger = chronicler.load_ledger(ctx["story_dir"])
    episodes = ((ledger.get("continuity") or {}).get("world") or {}).get("episodes") or []
    state = ledger.get("world_state") or {}
    sections = []
    entries = chronicler.render_world_entries_prose(state.get("world_entries") or [], ctx["places_toml"], audience="diviner",
        resident_names={rid: info["name"] for rid, info in ctx["cast"].items()}, ctx=ctx, world_episodes=episodes,
        compact=not full)
    if entries:
        sections.append(_t(ctx, "diviner_story.world_entries") + "\n\n" + entries)
    keys = ("open_mysteries", "emerging_themes") if full else ("emerging_themes",)
    for key in keys:
        items = [item if isinstance(item, str) else item.get("text") or item.get("question")
                 for item in state.get(key) or [] if isinstance(item, str) or item.get("active", True) is not False]
        items = [item.strip() for item in items if item and item.strip()]
        if items:
            sections.append(_t(ctx, f"diviner_story.{key}") + "\n\n" + "\n".join("- " + item for item in items))
    signal = (ledger.get("active_deep_signal") or "").strip()
    if full and signal:
        sections.append(_t(ctx, "diviner_story.deep_signal") + "\n\n" + signal)
    kinds = _recent_happening_kinds(ctx, episodes)
    if kinds:
        sections.append(kinds)
    recent = []
    if full:
        recent = episodes[-config.continuity_settings()["recent_episodes"]:]
        digests = [
            _t(ctx, "diviner_story.recent_episode_other_mode" if record.get("perspective_mode") and record["perspective_mode"] != ctx["perspective_mode"] else "diviner_story.recent_episode", episode=record.get("episode") or record.get("id") or index, mode=record.get("perspective_mode"))
            + "\n" + record["text"].strip()
            for index, record in enumerate(recent, start=len(episodes) - len(recent) + 1) if record.get("text")
        ]
        if digests:
            sections.append(_t(ctx, "diviner_story.recent") + "\n\n" + "\n\n".join(digests))
    if not sections and not episodes:
        return _t(ctx, "story_start.diviner"), "default starting state", {}
    source = "world ledger (standing state and recent world digests)" if full else "world ledger (standing backdrop)"
    return "\n\n".join(sections), source, {"has_diviner_output": _records_include_diviner_output(ctx, recent)}


def _gen_diviner_full_record(ctx: dict) -> tuple[str, str, dict]:
    return _diviner_ledger_record(ctx, full=True)


def _gen_diviner_story_so_far(ctx: dict) -> tuple[str, str, dict]:
    meta: dict[str, Any] = {}
    if ctx.get("role") == "diviner" and not ctx.get("story_so_far"):
        return _diviner_ledger_record(ctx, full=False)
    if ctx.get("story_so_far"):
        raw = ctx["story_so_far"].strip()
        source = ctx.get("story_so_far_source") or "given story state"
    else:
        state_file = ctx["story_dir"] / "state" / "world.md"
        if state_file.exists():
            raw = state_file.read_text(encoding="utf-8").strip()
            source = "world/story/state/world.md"
            meta["links"] = [_link_spec("state/world.md", state_file)]
        else:
            return _t(ctx, "story_start.diviner"), "default starting state", {}

    if ctx.get("role") == "narrator":
        raw, removed = _strip_markdown_subsection(raw, "### Emerging themes")
        if removed:
            ctx["withheld"].append("Macro emerging_themes withheld from Narrator (Diviner and Chronicler only)")
    return raw, source, meta


def _has_diviner_output(divination: dict) -> bool:
    return any(divination.get(key) for key in
               ("episode_weave", "tonights_weave", "venus_message", "sky_and_weather", "happenings"))


def _gen_narrator_story_so_far(ctx: dict) -> tuple[str, str, dict]:
    # Import here because the chronicler imports this assembler.
    import venus_chronicler as chronicler
    ledger = chronicler.load_ledger(ctx["story_dir"])
    state = ledger.get("world_state") or {}
    if state.get("emerging_themes"):
        ctx["withheld"].append("Macro emerging_themes withheld from Narrator (Diviner and Chronicler only)")
    resident_places = ctx["resident_places"]
    active_places = {h.get("where") for h in ctx["divination"].get("happenings") or [] if h.get("where")}
    active_places.update(place for place in resident_places.values() if place)
    entries = chronicler.render_world_entries_prose(
        state.get("world_entries") or [], ctx["places_toml"], audience="narrator",
        active_places=active_places, resident_places=resident_places,
        resident_names={rid: info["name"] for rid, info in ctx["cast"].items()}, ctx=ctx,
        world_episodes=((ledger.get("continuity") or {}).get("world") or {}).get("episodes") or [])
    sections = []
    if entries:
        sections.append(_t(ctx, "narrator_story.world_entries") + "\n\n" + entries)
    # Faded mysteries and World Pass 2's own developing notes never reach the narrator.
    items = [item if isinstance(item, str) else item.get("text", "") for item in state.get("open_mysteries") or []
             if isinstance(item, str) or item.get("active", True) is not False]
    items = [item.strip() for item in items if item and item.strip()]
    if items:
        sections.append(_t(ctx, "narrator_story.open_mysteries") + "\n\n" + "\n".join("- " + item for item in items))
    if ledger.get("active_deep_signal"):
        sections.append(_t(ctx, "narrator_story.deep_signal") + "\n\n" + ledger["active_deep_signal"].strip())
    return "\n\n".join(sections) or _t(ctx, "narrator_story.empty"), "world ledger (scene-relevant standing state)", {
        "has_diviner_output": _has_diviner_output(ctx["divination"])}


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
    resident_id = ctx["resident_id"]
    character = ctx["characters"][resident_id]
    known = resident_map.entries(character, resident_id)
    if ctx.get("scene_places") is not None:   # the Storyteller: a scene's own places, by the resident's names for them, and only with something to say
        here = {_t(ctx, "round.where_wandered", words=e["place"].strip().rstrip(".")) if resident_map.is_newly_wandered(e) else e["place"]: e for e in known}
        known = [e for label, e in here.items() if label in ctx["scene_places"] and (
            e.get("source") == resident_map.WANDERED_SOURCE
            or e.get(resident_map.VERSION_KEY)   # their own version of the place is something to say
            or any(x.get("description") for x in [*(e.get("knowledge") or []), *(e.get("spatial_relationships") or [])]))]
        if not known:
            return "", f"{resident_id}.toml [world.known_places]: nothing for this scene", {"places": []}
    intro, under = _t(ctx, "places_for_resident.places_intro"), []
    for entry in known:
        lines: list[str] = []   # what is written under it
        under.append((entry["place"], lines))
        if entry.get("source") == resident_map.WANDERED_SOURCE and not entry.get("knowledge"):
            lines.append(f"- {_t(ctx, 'places_for_resident.wandered_unmapped_note')}")
        version = entry.get(resident_map.VERSION_KEY) if ctx.get("perspective_mode") == "multinatural" else None
        if version:  # what it has become for them, then their own answer
            import venus_meeting
            lines += [f"- {text}" for text in venus_meeting.own_words(version)]
        since, before = venus_meeting.remembered(entry) if version else (
            [item["description"] for key in ("knowledge", "spatial_relationships") for item in entry.get(key) or [] if item.get("description")], [])
        lines += [f"- {text}" for text in since]
        if before:
            lines += ["", _t(ctx, "places_for_resident.before_it_changed", place=entry["place"]), *(f"- {text}" for text in before)]
    def drawn(some: list[tuple[str, list[str]]]) -> str:
        return "\n".join([intro, *(line for place, lines in some for line in (f"\n### {place}", *lines))])
    char_dir = ctx["worldbuilding"] / "characters"
    return (
        drawn(under) if under else f"{intro}\n\nNo places are recorded here yet.",
        f"{resident_id}.toml [world.known_places] (resident's own map)",
        {
            "parts": {"names": [place for place, _ in under], "drawn": drawn(some) if (some := [x for x in under if x[1]]) else "", "all_drawn": all(lines for _, lines in under)},
            "places": [entry["place"] for entry in known],
            "links": [_link_spec(f"{resident_id}.toml", char_dir / f"{resident_id}.toml")],
        },
    )


def _gen_places_for_anglerfish(ctx: dict) -> tuple[str, str, dict]:
    return _gen_places_for_resident(ctx)


def _gen_character_personality(ctx: dict) -> tuple[str, str, dict]:
    resident_id = ctx["resident_id"]
    character = ctx["characters"][resident_id]
    pers = character.get("personality") or {}
    voice = (pers.get("voice") or "").strip()
    temperament = pers.get("temperament") or []
    emergent = pers.get("emergent_traits") or []
    # The voice itself is on the card just above each reply, and only there (_gen_turn_recap).
    if not temperament and not emergent:
        return "", f"world/worldbuilding/characters/{resident_id}.toml (empty [personality])", {}
    lines = [_t(ctx, "personality.heading"), "", _t(ctx, "personality.intro"), ""]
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
    lines, changed = [_t(ctx, "world_knowledge.intro"), ""], []
    if ctx.get("perspective_mode") == "multinatural":
        import venus_meeting
        found = ctx.get("found_versions")
        found = venus_meeting.load_met(ctx["story_dir"])["residents"] if found is None else found
        changed = [v for v in (found.get(resident_id) or {}).values() if v.get("met")]
    past = {text: v for v in changed for text in items if text.startswith(v["met"])}
    lines += [_t(ctx, "world_knowledge.item", text=text) for text in items if text not in past]
    for text, version in past.items():   # what it is now, and only then what they knew of it, as memory
        lines += ["", _t(ctx, "world_knowledge.thing_now", thing=version["name"], text=version["what_it_has_become"].strip()), "",
                  _t(ctx, "places_for_resident.before_it_changed", place=version["name"]), _t(ctx, "world_knowledge.item", text=text)]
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
    look = ((ctx["characters"].get(ctx["resident_id"]) or {}).get("body") or {}).get("look")
    return (
        entry["full_text"] + ("\n\n" + _t(ctx, "character_sheet.look", look=look) if look else ""),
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
        if find := (ctx["characters"].get(other_slug, {}).get("body") or {}).get("others_find"):
            block_lines.append(_t(ctx, "character_sheet.others_find", text=find))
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
    # An optional frame and good-at / poor-at from prompts/moods.toml, written as a condition's are.
    # The frame fills `mood`'s {frame}; with no frame for this mood the slot and its colon go.
    mood_def = (ctx.get("mood_defs") or {}).get(mood)
    frame = mood_def["frame"].strip() if mood_def else ""
    mood_template = ctx["block_text"]["character_sheet"]["mood"]
    if "{frame}" in mood_template:   # a world that has written no frame for this mood has only its name to show
        mood_line = _t(ctx, "character_sheet.mood", mood=mood, frame=frame or mood)
    else:  # a `mood` label without {frame}: the frame follows it
        mood_line = _t(ctx, "character_sheet.mood", mood=mood) + (" " + frame if frame else "")
    # What a mood is good or poor at is not listed here: it goes with whatever mood the evening brings, not with the first.
    # The sheet's own [mood_tells] line(s) for this mood, joined, only under a written `mood_tell`
    # label ({tell}; {tells} is accepted too).
    character = (ctx.get("characters") or {}).get(resident_id) or {}
    sheet_tells = mood_tells(character, mood) if isinstance(character.get("mood_tells"), dict) else []
    if sheet_tells and ctx.get("own_wording"):   # the shared frame speaks to a "you", so this body's own tells stand in for it
        frame = ""
        mood_line, sheet_tells = _t(ctx, "character_sheet.mood", mood=mood, frame="; ".join(sheet_tells)), []
    tell_label = (ctx["block_text"].get("character_sheet") or {}).get("mood_tell", "")
    if sheet_tells and tell_label.strip():
        joined = "; ".join(sheet_tells)
        mood_line += "\n" + _t(ctx, "character_sheet.mood_tell", mood=mood, tell=joined, tells=joined)
    tonight_lines = [
        _t(ctx, "character_sheet.tonight_intro"),
        "",
        mood_line,
    ]
    for cond in conditions:
        condition_frame = cond.get("frame") or _t(ctx, "character_sheet.condition_default_frame")
        line = _t(ctx, "character_sheet.condition", name=cond["name"], frame=condition_frame)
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
    if mood_def:
        links.append(_link_spec(f"moods.toml [{mood}]", ctx["prompts_dir"] / MOODS_FILE))
    return tonight_md, f"rolled mood from {resident_id}.toml [moods] + prompts/conditions.toml", {
        "mood": mood,
        "conditions": conditions,
        "links": links,
        "parts": {"starts_as": " ".join(x for x in (frame, "; ".join(mood_tells(character, mood))) if x)},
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
    def without_legacy_pulls(text: str) -> str:
        heading = ctx["block_text"]["state_render"]["resident_pulls_heading"]
        filtered, _ = _strip_markdown_subsection(text, heading)
        return filtered.strip()

    if ctx.get("resident_story_override") is not None:
        return (
            without_legacy_pulls(ctx["resident_story_override"]),
            ctx.get("resident_story_source", "injected fixture state"),
            {},
        )
    state_file = ctx["story_dir"] / "state" / f"{ctx['resident_id']}.md"
    if state_file.exists():
        text = without_legacy_pulls(state_file.read_text(encoding="utf-8"))
        links = [_link_spec(f"state/{ctx['resident_id']}.md", state_file)]
        ledger_file = ctx["story_dir"] / "state" / "ledger.json"
        if ledger_file.exists():
            ledger = json.loads(ledger_file.read_text(encoding="utf-8"))
            journals = vcontinuity.recent_resident_journals(
                ledger, ctx["resident_id"], limit=config.continuity_settings()["recent_episodes"],
            )
            if journals:
                heading = ctx["block_text"]["state_render"]["resident_recent_heading"]
                text, _ = _strip_markdown_subsection(text, heading)
                text = (text + "\n\n" + vcontinuity.render_recent_journals(ctx["block_text"], journals)).strip()
                links.append(_link_spec("state/ledger.json (own journals)", ledger_file))
        return text, f"world/story/state/{ctx['resident_id']}.md + own journal window", {"links": links}
    if vcast.knows_only_the_deep(ctx["resident_id"]):
        key = "story_start.resident_deep"
    else:
        rels = ctx["characters"][ctx["resident_id"]].get("relationships") or {}
        key = "story_start.resident" if rels else "story_start.resident_solo"
    return _t(ctx, key), "default Episode-1 baseline (no chronicler state file yet)", {}


def episode_phase_text(record: dict, resident_id: str | None = None, block_text: dict | None = None) -> str:
    sky = vdice.episode_sky(record)
    if not sky:
        return ""
    prefix = "phase_deep_" if vcast.knows_only_the_deep(resident_id) else "phase_"
    labels = (block_text if block_text is not None else load_block_text())["episode_sky"]
    return labels[prefix + sky["time_of_day"]]


def _episode_sky_line(ctx: dict, record: dict, key: str) -> str:
    sky = vdice.episode_sky(record)
    if not sky:
        return ""
    return _t(ctx, "episode_sky." + key,
              phase_text=episode_phase_text(record, block_text=ctx["block_text"]),
              weather_text=ctx["block_text"]["episode_sky"]["weather_" + sky["sky_weather"]])


def _gen_diviner_episode_sky(ctx: dict) -> tuple[str, str, dict]:
    return _episode_sky_line(ctx, ctx["divination"], "diviner_given"), "episode dice", {}


def _gen_diviner_rolls(ctx: dict) -> tuple[str, str, dict]:
    """What the dice turned up for each happening (rolled in venus_diviner.roll_cues)."""
    cues = ctx["night_setup"].get("cues")
    if not cues:
        return "", "episode dice", {}
    lines = []
    for item in cues.get("fresh") or []:
        values = {"label": _t(ctx, "diviner_rolls." + item["label_key"]), "temper": item["temper"],
                  "motion": item["motion"], "theme": item["theme"]}
        if item.get("place"):
            line = _t(ctx, "diviner_rolls.fresh_item", place=item["place"], **values)
        else:
            line = _t(ctx, "diviner_rolls.fresh_item_no_place", **values)
        if item.get("currents"):  # only with config [diviner] assign_currents_to_happenings, and cards to hand
            line += _t(ctx, "diviner_rolls.carried_currents_suffix", currents=", ".join(item["currents"]))
        lines.append(line)
    returning = cues.get("returning")
    if returning:
        lines.append(_t(ctx, "diviner_rolls.returning_item", place=returning["place"], theme=returning["theme"]))
    text = "\n\n".join((_t(ctx, "diviner_rolls.heading"), _t(ctx, "diviner_rolls.intro"), "\n".join(lines)))
    return text, "episode dice (rolled cues)", {}


def _gen_diviner_carried(ctx: dict) -> tuple[str, str, dict]:
    items = []
    for item in ctx["night_setup"].get("carried") or []:
        resumed = item["resumed"]
        where = resumed["where"]
        senses = venus_reach.expand_sensing(resumed["how_it_can_be_sensed"], ctx["places_toml"])
        what = next((s.get("what") or "" for s in senses if s["from"] == where), "")
        items.append(_t(ctx, "diviner_carried.item", name=item["name"], where=where, summary=" ".join(what.split())))
    text = "\n\n".join((_t(ctx, "diviner_carried.heading"), _t(ctx, "diviner_carried.intro"), "\n".join(items))) if items else ""
    return text, "world ledger (live happenings)", {}


def _gen_diviner_returning_thread(ctx: dict) -> tuple[str, str, dict]:
    thread = ctx["night_setup"].get("returning_thread")
    if not thread:
        return "", "episode dice", {}
    key = "item_mystery" if thread["kind"] == "open_mystery" else "item"
    return "\n\n".join((_t(ctx, "diviner_returning_thread.heading"),
                        _t(ctx, "diviner_returning_thread.intro", place=thread["place"]),
                        _t(ctx, "diviner_returning_thread." + key, thread=thread["text"]))), "episode dice", {}


def _gen_diviner_recent_mysteries(ctx: dict) -> tuple[str, str, dict]:
    """What was left open on the lakeside in the last two nights, for the Diviner to echo or leave be; empty,
    so not shown, when the ledger holds none."""
    import venus_chronicler as chronicler
    recent = chronicler.load_ledger(ctx["story_dir"]).get("recent_mysteries") or []
    if not recent:
        return "", "world ledger (recent mysteries)", {}
    items = [_t(ctx, "taken_up.diviner_item", episode=item["episode"], open_mystery=item["open_mystery"]) for item in recent]
    return ("\n\n".join((_t(ctx, "taken_up.diviner_heading"), _t(ctx, "taken_up.diviner_intro"), "\n".join(items))),
            "world ledger (recent mysteries)", {"count": len(items)})


def _gen_diviner_deep_signal(ctx: dict) -> tuple[str, str, dict]:
    sky = vdice.episode_sky(ctx["divination"])
    signal = ctx["night_setup"].get("deep_signal")
    if sky.get("venus_visible") and "deep_signal" not in ctx["night_setup"]:
        import venus_chronicler as chronicler
        signal = (chronicler.load_ledger(ctx["story_dir"]).get("active_deep_signal") or "").strip()
    text = _t(ctx, "diviner_story.deep_signal_for_venus", signal=signal) if signal and sky.get("venus_visible") else ""
    return text, "world ledger (waiting signal)", {}


def _opening_place_glimpses(ctx: dict, count: int = 2) -> list[dict[str, str]]:
    """Up to `count` known places, each with one clause of its seed §5 description, shown in the resident's own words."""
    dice = ctx["opening_dice"]
    if dice is None:
        return []

    from venus_places import place_clauses
    descriptions = seed_place_descriptions(ctx["seed_text"])
    valid_places = set(descriptions)
    candidates = {}
    for place, canonical in resident_map.labelled_places(ctx["characters"][ctx["resident_id"]], valid_places):
        if canonical is None or canonical == ctx["opening_origin"] or canonical in candidates:
            continue
        _, clauses = place_clauses(descriptions[canonical])
        if clauses:
            candidates[canonical] = (place, clauses)

    rng = random.Random(f"place glimpse:{dice.seed}:{ctx['episode_num']}:{ctx['resident_id']}")
    glimpses = []
    for canonical in rng.sample(list(candidates), min(count, len(candidates))):
        place, clauses = candidates[canonical]
        clause = rng.choice(clauses)
        glimpse = clause[0].upper() + clause[1:] + "."
        glimpses.append({
            "place": place, "glimpse": glimpse,
            "line": _t(ctx, "evening.places_glimpse_item", place=place, glimpse=glimpse),
            "canonical_place": canonical,
        })
    dice.record_place_glimpses(ctx["resident_id"], ctx["episode_num"], glimpses, count=count)
    return glimpses


# Familiar places glimpsed in an opening: two on most nights, one when a wandering hint is shown
# (brief 24 §1), so the unnamed drift is not outnumbered two to one by named spots.
GLIMPSE_COUNT = 2
GLIMPSE_COUNT_WITH_HINT = 1


def _roll_opening_wandering_hint(ctx: dict) -> dict | None:
    """Option B: now and then one unnamed hint from a neighbouring place the resident does not know.

    Rolled on its own generator (venus_wandering.roll_hint), so the night's other dice are untouched.
    Recorded with `_record_opening_wandering_hint` (after the glimpses, so the log keeps its order).
    """
    dice = ctx["opening_dice"]
    if dice is None:
        return None
    character = ctx["characters"][ctx["resident_id"]]
    return venus_wandering.roll_hint(character, ctx["places_toml"], seed=dice.seed, episode=ctx["episode_num"],
                                     resident_id=ctx["resident_id"])


def _record_opening_wandering_hint(ctx: dict, roll: dict | None) -> dict | None:
    """Log the roll whenever a neighbour was eligible, shown or not; the hint to show, or None."""
    if roll is None:
        return None
    ctx["opening_dice"].record_wandering_hint(ctx["resident_id"], ctx["episode_num"], roll)
    if not roll["shown"]:
        return None
    return {**roll, "line": _t(ctx, "evening.wandering_hint_item", from_place=roll["from_label"], hint=roll["hint"])}


def _gen_evening_situation(ctx: dict) -> tuple[str, str, dict]:
    divination = ctx["divination"]
    prior_leavers = ctx.get("prior_leavers") or []
    eligible = resident_map.names(ctx["characters"][ctx["resident_id"]])
    conditions = ctx.get("conditions") or []

    deep = vcast.knows_only_the_deep(ctx["resident_id"])
    phase_text = episode_phase_text(divination, ctx["resident_id"], ctx["block_text"])
    lines = []
    pieces = []
    venus_key = "evening.venus_deep" if deep else "evening.venus"
    if phase_text:
        lines.append(_t(ctx, "episode_sky.resident_phase", phase_text=phase_text))
        pieces.append(["episode_sky.resident_phase", phase_text])
        phase = divination["time_of_day"]
        if phase == "deep_night":
            venus_key += "_absent"
        elif phase in ("predawn", "dawn"):
            venus_key += "_morning"
    else:
        venus_key += "_legacy"
    message = (divination.get("venus_message") or "").strip()
    if message or not phase_text or divination["time_of_day"] == "deep_night":
        lines.append(_t(ctx, venus_key, venus_message=message))
        pieces.append([venus_key, _piece(ctx, venus_key, venus_message=message)])
    if deep:
        ctx["withheld"].append("Topside sky_and_weather withheld from a creature that knows only the deep")
    else:
        lines.extend(["", _t(ctx, "evening.sky", sky_and_weather=(divination.get("sky_and_weather") or "").strip()), ""])
        pieces.append(["evening.sky", (divination.get("sky_and_weather") or "").strip()])
    # Each leaver is (who, place), (who, place, "place" | "direction") or (who, place, shown, gesture),
    # with a canonical place (the destination, or the first place on the leaver's route) shown in this
    # resident's own words. A gesture is the narrator's translation of what this resident saw as the
    # leaver went (D6 parting gesture), never the leaver's own words.
    # departures_unnoticed: others left, but this resident saw none go, so no "no one has left" line.
    departure_start = len(lines)
    if prior_leavers:
        lines.append(_t(ctx, "evening.leavers_heading"))
        for who, where, *rest in prior_leavers:
            shown = rest[0] if rest else None
            gesture = (rest[1] if len(rest) > 1 else None) or None
            suffix = "_with_gesture" if gesture else ""
            extra = {"gesture": str(gesture).strip()} if gesture else {}
            if shown == "direction":
                lines.append(_t(ctx, "evening.leaver_direction" + suffix, who=who,
                                first_place=_resident_place_label(ctx, where), **extra))
            else:
                lines.append(_t(ctx, "evening.leaver" + suffix, who=who, where=_resident_place_label(ctx, where), **extra))
    elif ctx["characters"][ctx["resident_id"]].get("relationships") and not ctx.get("departures_unnoticed"):
        lines.append(_t(ctx, "evening.no_leavers"))
    departure_lines = lines[departure_start:]
    if prior_leavers:
        pieces.append(["evening.leavers", "\n".join(departure_lines[1:])])
    elif departure_lines:
        pieces.append(["evening.leavers", _piece(ctx, "evening.no_leavers")])

    if conditions:
        lines.append("")
        lines.append(_t(ctx, "evening.conditions", frames=" ".join(_condition_frame(ctx, c) for c in conditions)))
        pieces.append(["evening.conditions", " ".join(_condition_frame(ctx, c) for c in conditions)])

    if ctx.get("after_somewhere"):
        lines.append("")
        lines.append(_t(ctx, "taken_up.evening_after", somewhere=ctx["after_somewhere"]))
        pieces.append(["taken_up.evening_after", _piece(ctx, "taken_up.evening_after", somewhere=ctx["after_somewhere"])])

    if eligible:
        lines.append("")
        lines.append(_t(ctx, "evening.places", places="; ".join(eligible)))
        pieces.append(["evening.places", _piece(ctx, "evening.places", places="; ".join(eligible))])

    source = "divination.json (venus_message, sky_and_weather only) + opening turn order"
    hint_roll = _roll_opening_wandering_hint(ctx)
    glimpse_count = GLIMPSE_COUNT_WITH_HINT if hint_roll and hint_roll.get("shown") else GLIMPSE_COUNT
    glimpses = _opening_place_glimpses(ctx, glimpse_count)
    seed_lines = []
    if glimpses:
        lines.extend(["", _t(ctx, "evening.places_glimpse_heading"), *(item["line"] for item in glimpses)])
        pieces.append(["evening.places_glimpse", "\n".join(item["line"] for item in glimpses)])
        entries = seed_place_entries(ctx["seed_text"])
        for item in glimpses:
            number, _ = entries[item["canonical_place"]]
            seed_lines.append([number, number])
        source += " + seed.md §5 (place descriptions)"
    wandering_hint = _record_opening_wandering_hint(ctx, hint_roll)
    if wandering_hint:
        lines.extend(["", _t(ctx, "evening.wandering_hint_heading"), wandering_hint["line"]])
        pieces.append(["evening.wandering_hint", wandering_hint["line"]])
        source += " + places.toml (wandering_hints)"

    if vcast.knows_only_the_deep(ctx["resident_id"]):
        ctx["withheld"].append(
            "Diviner hidden fields withheld: episode_weave, non-deep happenings, and for deep happenings: "
            "name, carries, woven_into_the_currents/soul/places_and_residents, what_begins, where, what_it_leaves_open"
        )
    else:
        ctx["withheld"].append(
            "Diviner hidden fields withheld: episode_weave, all happenings (name, carries, woven_into_*, "
            "what_begins, where, how_it_can_be_sensed, what_it_leaves_open)"
        )
    return "\n".join(lines), source, {
        "parts": {"pieces": pieces},
        "eligible_places": eligible,
        "prior_leavers": prior_leavers,
        "departure_lines": departure_lines,
        "places_glimpsed": glimpses,
        "places_glimpse_count": glimpse_count,
        "wandering_hint": wandering_hint,
        "seed_lines": seed_lines,
    }


def _gen_anglerfish_deep_sight(ctx: dict) -> tuple[str, str, dict]:
    divination = ctx["divination"]
    deep_place = ctx["block_def"].get("place")
    if not deep_place:
        raise KeyError("context-map.toml [blocks.anglerfish_deep_sight] needs `place`")
    deep_items = []
    for h in divination.get("happenings", []):
        entries = h.get("how_it_can_be_sensed") or []
        deep_senses = [s for s in venus_reach.expand_sensing(entries, ctx["places_toml"],
                       vantage=ctx["block_text"]["reach_vantage"]) if s["from"] == deep_place]
        if deep_senses:
            what = deep_senses[0]["what"].strip()
            if deep_place in venus_reach.edge_only_places(entries, ctx["places_toml"]):
                deep_items.append(what)
                continue
            deep_items.append(_t(
                ctx, "deep_sight.item",
                cosmology=h.get("woven_into_the_cosmology", "").strip(),
                what=what,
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
        return "", "no memory query run", {"mode": "none", "recalled": [], "parts": {"memories": []}}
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
            "parts": {"memories": []},
            "recalled": [],
            "blocked_by_visibility": retrieval.blocked_by_visibility,
        }
    lines, told_places, past = [_t(ctx, "memories.intro")], set(), {}
    for m in retrieval.memories:
        rec = m.record
        label = _t(ctx, "memories.label", episode=rec["episode"], kind=_t(ctx, f"memories.kind_{rec['kind']}"))
        changed = None
        if ctx.get("perspective_mode") == "multinatural" and ctx.get("resident_id"):
            import venus_meeting
            changed = venus_meeting.changed_since(rec, ctx["characters"][ctx["resident_id"]])
        if not changed:
            lines.append(_t(ctx, "memories.item", label=label, text=rec["text"].strip()))
            continue
        place, version = changed   # the place is told whole once; a second memory of it points back
        whole, lived = place not in told_places, (version.get("how_it_was_lived") or "").strip()
        told_places.add(place)
        was = " ".join(version.get("how_it_was") or [])
        then = [_t(ctx, "memories.changed", label=label), _t(ctx, "memories.changed_was", text=rec["text"].strip())]
        told_whole = [*then, *([_t(ctx, "memories.changed_place_was", place=place, text=was)] if was else []),
                      *([_t(ctx, "memories.changed_lived", text=lived)] if lived else []),
                      _t(ctx, "memories.changed_now", text=version["what_it_has_become"].strip())]
        told_again = [*then, _t(ctx, "memories.changed_now_again", place=place)]
        lines += told_whole if whole else told_again
        # Turn writing puts memories together itself, from several turns, so it is given both tellings.
        past[rec["id"]] = {"place": place, "whole": told_whole, "again": told_again}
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
        "parts": {"memories": [{"episode": m.record["episode"], "when": _t(ctx, f"memories.kind_{m.record['kind']}"), "text": m.record["text"].strip(),
                                **({"changed": past[m.record["id"]]} if m.record["id"] in past else {})} for m in retrieval.memories]},
        "recalled": trace,
        "blocked_by_visibility": retrieval.blocked_by_visibility,
    }


_STATE_SUFFIXES = ("osity", "ness", "ity", "ful", "ous", "ive", "ing", "ed", "y")


def _state_stem(word: str) -> str:
    """A rough stem for a mood or state word, so "curious" meets "curiosity" and "playful" meets "playing"."""
    w = word.strip().lower()
    for suffix in _STATE_SUFFIXES:
        if w.endswith(suffix) and len(w) - len(suffix) >= 3:
            return w[: -len(suffix)]
    return w


def _body_lines(character: dict) -> list[str]:
    body = character.get("body") or {}
    return [str(item) for kind in ("physical_vocabulary", "form_vocabulary")
            for item in (body.get(kind) or character.get(kind) or [])]


def mood_tells(character: dict, mood: str | None) -> list[str]:
    """The sheet's own body tells for a mood, as written, or [] (S1 plumbing).

    A sheet with a [mood_tells] table uses only that table: its line (or lines) for this mood, or
    [] when the mood has no entry. Without the table, tells are picked out of the body vocabulary.

    The body vocabulary holds tells in two shapes. A line whose
    label names the state ("learning & curiosity: ...") is a tell as a whole. Otherwise a clause
    whose "when ..." names the state is one, kept with its line's label ("ears: pricking forward
    when curious"). Stems must be equal, so "wary" never meets "warmth".
    """
    if not mood:
        return []
    table = character.get("mood_tells")
    if isinstance(table, dict):
        tell = table.get(mood)
        lines = tell if isinstance(tell, list) else [tell] if tell is not None else []
        return [str(t).strip() for t in lines if str(t).strip()]
    target = _state_stem(mood)
    tells: list[str] = []
    for line in _body_lines(character):
        label, sep, content = line.partition(":")
        if not sep:
            label, content = "", line
        prefix = f"{label.strip()}: " if label.strip() else ""
        if any(_state_stem(w) == target for w in re.findall(r"[A-Za-z-]+", label)):
            tells.append(line.strip())
            continue
        for clause in re.split(r"[,;—]", content):
            m = re.search(r"\bwhen\s+(.+)$", clause.strip())
            if m and any(_state_stem(w) == target for w in re.findall(r"[A-Za-z-]+", m.group(1))):
                tells.append(prefix + clause.strip())
    return tells


def _holding_line(ctx: dict, holding: dict) -> str:
    """A failed holding roll, as the resident reads it. `[holding] reaction` may also use {mood}
    (the resident's rolled mood) and {mood_tells} (the sheet's tells for it, possibly empty); an
    optional `[holding] mood_tell` line ({mood}, {tells}) follows only when tells exist (S1)."""
    mood = ctx.get("mood") or ""
    character = (ctx.get("characters") or {}).get(ctx.get("resident_id")) or {}
    tells = mood_tells(character, mood)
    values = dict(reaction=holding["reaction"], touched=holding["touched"], mood=mood)
    if tells:
        line = _t(ctx, "holding.reaction", mood_tells="; ".join(tells), **values)
    else:  # no tells: the {mood_tells} slot goes with the "; " or ", " before it, so no "; )" is left
        line = _t_dropping(ctx, "holding.reaction", "mood_tells", **values)
    if tells and "mood_tell" in (ctx["block_text"].get("holding") or {}):
        line += "\n" + _t(ctx, "holding.mood_tell", mood=mood, tells="; ".join(tells))
    return line


def block_text_line(key: str, prompts_dir: Path | None = None, *, steps: bool = False, **values: Any) -> str:
    """One filled line from prompts/block-text.toml, for wording code places outside an assembled context."""
    return _t({"block_text": load_block_text(prompts_dir, **({"steps": True} if steps else {})), "block_text_used": set()}, key, **values)


def place_label(character: dict, place: str | None, prompts_dir: Path | None = None) -> str | None:
    """How a resident's own prompt names a place it knows, or None when its map does not hold it. A place
    found by wandering and not yet named is an unnamed stretch, with the words that led there: those words
    alone are a direction, and would read as still being on the way."""
    words = resident_map.newly_wandered_words(character, place)
    if words is not None:
        text = load_block_text(prompts_dir)
        return _t({"block_text": text, "block_text_used": set(), "own_wording": text["gathers"] if _gathers(character) else {}},
                  "round.where_wandered", words=words.strip().rstrip("."))
    return resident_map.label_for(character, place)


def somewhere_label(somewhere: str | None, prompts_dir: Path | None = None) -> str:
    """Where a resident off the map is, in the phrase the Narrator gave it."""
    return block_text_line("taken_up.where_somewhere_else", prompts_dir,
                           somewhere=somewhere or block_text_line("taken_up.somewhere_unnamed", prompts_dir))


def _resident_place_label(ctx: dict, place: str) -> str:
    """Do not expose a canonical location the resident has not named in their own map."""
    if place == vm.SOMEWHERE_ELSE:
        here = ctx.get("round_data") or ctx.get("journal_data") or {}
        return somewhere_label(here.get("somewhere"), ctx.get("prompts_dir"))
    return place_label(ctx["characters"][ctx["resident_id"]], place, ctx.get("prompts_dir")) or "an unfamiliar place"


def _place_in_a_piece(ctx: dict, place: str) -> str:
    """A place as a whole page's prompt names it. A stretch that a body in parts drifted into is told without a "you"."""
    words = resident_map.newly_wandered_words(ctx["characters"][ctx["resident_id"]], place) if ctx.get("own_wording") and place != vm.SOMEWHERE_ELSE else None
    return _t(ctx, "round.where_wandered", words=words.strip().rstrip(".")) if words is not None else _resident_place_label(ctx, place)


def _knows_place(ctx: dict, place: str | None) -> bool:
    """Whether this resident has the place by name on its own map."""
    return any(name.casefold() == str(place or "").casefold() for name in resident_map.names(ctx["characters"][ctx["resident_id"]]))


def place_ground(ctx: dict, place: str | None) -> str:
    """Land, water or both, and what is underfoot, as places.toml says it; empty where a world has not said."""
    return ((ctx.get("places_toml") or {}).get(place) or {}).get("ground") or ""


def place_around(ctx: dict, place: str | None) -> str:
    """What a place opens onto, as places.toml says it: enough to know air from water, and it names no place."""
    return "; ".join(((ctx.get("places_toml") or {}).get(place) or {}).get("open_to") or [])


def _round_place_label(ctx: dict, rd: dict) -> str:
    """The round's place; on the first round after a wander into an unknown place, the unnamed-stretch wording."""
    label = _resident_place_label(ctx, rd["place"])
    if rd.get("wander_arrival") and not _knows_place(ctx, rd["place"]):
        return _t(ctx, "round.where_unfamiliar")
    return label


def _taken_up_lines(ctx: dict, data: dict) -> list[str]:
    """What came of something the resident sent, told once, when no outcome of a round tells it."""
    return [_t(ctx, "taken_up.resident_note", what_comes_of_it=data["taken_up"])] if data.get("taken_up") else []


def _on_the_way_line(ctx: dict, rd: dict) -> str | None:
    """Brief 24 §3: while a journey is under way, where the traveller is on the way. The next step is
    named (in the resident's own words) only when it is a place they know and not the destination;
    otherwise `on_the_way_next`, so a canonical name the resident has not learned never shows."""
    journey = rd.get("journey")
    if not journey:
        return None
    values = {"place": _round_place_label(ctx, rd), "destination": journey["destination_label"]}
    if journey.get("next_step_label"):
        return _t(ctx, "round.on_the_way", next_step=journey["next_step_label"], **values)
    return _t(ctx, "round.on_the_way_next", **values)


def _condition_frame(ctx: dict, condition: dict) -> str:
    """What a condition does to a resident, in words. Its bare name is for the dice and the record."""
    return (condition.get("frame") or _t(ctx, "character_sheet.condition_default_frame")).strip()


THE_VISION = "\0the vision\0"   # stands for it until what comes from above the water has been withheld: a vision is let through


def _vision_lines(ctx: dict) -> list[str]:
    return ["", THE_VISION, ""] if (ctx.get("card") or {}).get("vision") else []


def _gen_round_situation(ctx: dict) -> tuple[str, str, dict]:
    rd = ctx["round_data"]
    place = rd["place"]
    neighbours = []  # Residents use their own map, not canonical adjacency.
    others = rd.get("others_here") or []
    prev_outcome = rd.get("previous_outcome", "").strip()
    holding = rd.get("holding_reaction")
    conditions = rd.get("conditions") or ctx.get("conditions") or []
    notices = rd.get("notices") or []

    lines = [_t(ctx, "round.where", place=_round_place_label(ctx, rd))]
    # A creature that wandered somewhere it has no name for still knows whether it is in the open, under trees or in water.
    if not _knows_place(ctx, place) and (around := place_around(ctx, place)):
        lines.append(_t(ctx, "round.around", around="; ".join(x for x in (place_ground(ctx, place), around) if x)))
    lines += _vision_lines(ctx)
    journey_line = _on_the_way_line(ctx, rd)
    if journey_line:
        lines.append(journey_line)
    lines.extend(_taken_up_lines(ctx, rd))
    elsewhere = rd.get("from_elsewhere")
    if elsewhere:
        lines.append("")
        slot = {"sign": "sign", "wish": "friend", "place": "hint"}[elsewhere["kind"]]
        lines.append(_t(ctx, f"from_elsewhere.{elsewhere['kind']}", **{slot: elsewhere["text"]}))
    if rd.get("place_version"):
        import venus_meeting
        lines += ["", *venus_meeting.resident_lines(rd["place_version"], display_name(ctx["cast"][ctx["resident_id"]]["name"]), _round_place_label(ctx, rd),
                                                    {"place_meeting": {**ctx["block_text"]["place_meeting"], **(ctx.get("own_wording") or {}).get("place_meeting", {})}})]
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
            name = _t(ctx, "round.condition_frame", name=c["name"], frame=_condition_frame(ctx, c))
            cond_parts.append(_t(ctx, "round.condition_mods", name=name, mods="; ".join(mods)) if mods else name)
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

    _append_continuing_views(lines, ctx, "round", rd.get("continuing_views"))
    lines.append("")
    if rd.get("body_did"):
        lines += [_t(ctx, "body_first.then_gathers" if ctx.get("own_wording") else "body_first.then", did=rd["body_did"]), ""]
    told_caught = [_t(ctx, "round.caught_whole", text=item["text"]) if item.get("hinted_before") else item["text"] for item in notices]
    if notices:
        lines.append(_t(ctx, "round.caught_heading"))
        reached = ((ctx.get("card") or {}).get("body") or {}).get("reached") or {}
        for item, text in zip(notices, told_caught):
            part = reached.get(str(item["number"]))
            lines.append(_t(ctx, "round.caught_by_part", part=part, text=text) if part
                         else _t(ctx, "round.caught_item", number=item["number"], text=text))
    else:
        lines.append(_t(ctx, "round.caught_nothing"))
    passed = rd.get("passing") or {}
    if passed.get("felt"):
        lines.append(_t(ctx, "round.passing", felt=passed["felt"]))
    for normal in (passed.get("normal_for_me"), rd.get("normal_for_me")):
        if normal:
            lines += ["", normal]

    where = _piece(ctx, "round.where_unfamiliar") if rd.get("wander_arrival") and not _knows_place(ctx, place) else _place_in_a_piece(ctx, place)
    pieces = [["round.where", _piece(ctx, "round.where", place=where)]]
    if not _knows_place(ctx, place) and (around := place_around(ctx, place)):
        pieces.append(["round.around", _piece(ctx, "round.around", around="; ".join(x for x in (place_ground(ctx, place), around) if x))])
    if (ctx.get("card") or {}).get("vision"):
        pieces.append(["vision", THE_VISION])
    if journey_line:
        journey = rd["journey"]
        key = "round.on_the_way" if journey.get("next_step_label") else "round.on_the_way_next"
        pieces.append(["round.on_the_way", _piece(ctx, key, place=where, destination=journey["destination_label"], next_step=journey.get("next_step_label", ""))])
    if rd.get("taken_up"):
        pieces.append(["taken_up.resident_note", _piece(ctx, "taken_up.resident_note", what_comes_of_it=rd["taken_up"])])
    if elsewhere:
        slot = {"sign": "sign", "wish": "friend", "place": "hint"}[elsewhere["kind"]]
        key = f"from_elsewhere.{elsewhere['kind']}"
        pieces.append([key, _piece(ctx, key, **{slot: elsewhere["text"]})])
    if rd.get("place_version"):
        meeting = venus_meeting.resident_lines(rd["place_version"], display_name(ctx["cast"][ctx["resident_id"]]["name"]), _round_place_label(ctx, rd),
                                               {"place_meeting": {**ctx["block_text"]["place_meeting"], **(ctx.get("own_wording") or {}).get("place_meeting", {})}})
        pieces.append(["place_meeting.resident", "\n".join(meeting[2:]).strip()])
    pieces.append(["round.others", "\n".join(_t(ctx, "round.other", who=o["who"], doing=o["doing"]) for o in others) if others else _piece(ctx, "round.nobody")])
    if conditions:
        pieces.append(["round.conditions", "; ".join(cond_parts)])
    if prev_outcome:
        # Come out somewhere new: said in plainer words, from the direction it chose (`wander_direction`).
        came_out = rd.get("wander_direction")
        pieces.append(["round.last_action", _piece(ctx, "round.wander_arrival", direction=came_out) if came_out else prev_outcome])
    for event in rd.get("room_events") or []:
        if isinstance(event, str) and event.strip():
            pieces.append(["round.room_event", event.strip()])
    if holding:
        pieces.append(["holding", _piece(ctx, "holding.reaction", reaction=holding["reaction"], touched=holding["touched"], mood=ctx.get("mood") or "", mood_tells="; ".join(mood_tells((ctx.get("characters") or {}).get(ctx.get("resident_id")) or {}, ctx.get("mood"))))])
    if views := rd.get("continuing_views"):
        pieces.append(["round.views", "\n".join(_t(ctx, "round.views_item", experience=view["experience"], open_text=_t(ctx, "round.views_open", question=view["what_remains_open"]) if view.get("what_remains_open") else "") for view in views)])
    if rd.get("body_did"):
        pieces.append(["body_first.then", rd["body_did"]])
    if notices:
        reached = ((ctx.get("card") or {}).get("body") or {}).get("reached") or {}
        caught = [_t(ctx, "round.caught_by_part", part=reached[str(item["number"])], text=text) if str(item["number"]) in reached else text for item, text in zip(notices, told_caught)]
        pieces.append(["round.caught", "\n".join(caught)])
    else:
        pieces.append(["round.caught", _piece(ctx, "round.caught_nothing")])
    if passed.get("felt"):
        pieces[-1][1] += "\n" + _piece(ctx, "round.passing", felt=passed["felt"])
    for normal in (passed.get("normal_for_me"), rd.get("normal_for_me")):
        if normal:
            pieces.append(["normal_for_me", normal])
    ctx["withheld"].append(
        "Missed perception rolls withheld (resident never told what it missed); other residents' inner thoughts & intentions withheld"
    )
    return "\n".join(lines), f"narrator round state (place={place}, {len(notices)} caught)", {
        "place": place,
        "neighbours": neighbours,
        "notice_count": len(notices),
        "has_holding_reaction": bool(holding),
        "on_the_way": bool(journey_line),
        "parts": {"where": where if ctx.get("own_wording") else _round_place_label(ctx, rd), "catches": told_caught, "pieces": pieces},
    }


def _gen_exchange_situation(ctx: dict) -> tuple[str, str, dict]:
    ex = ctx["exchange_data"]
    lines = [
        *([_t(ctx, "round.last_action", outcome=ex["came_of_it"])] if ex.get("came_of_it") else []),
        _t(ctx, "exchange.where", place=_resident_place_label(ctx, ex["place"])),
        *_vision_lines(ctx),
        _t(ctx, "exchange.who", who=ex["with_who"]) if ex["with_who"] else _t(ctx, "exchange.who_unknown"),
    ]
    if ex.get("also_present"):
        lines.append(_t(ctx, "exchange.also_present", others=", ".join(ex["also_present"])))
    focus = (ex.get("focus") or "").strip()
    if focus and focus.lower() != "each other":
        # A focus that names an active happening anywhere in it would hand the listener the
        # Diviner's internal title, so it is never shown as written.
        happening = next((h for h in ex.get("active_happenings") or []
                          if (h.get("name") or "").strip() and (h.get("name") or "").strip().casefold() in focus.casefold()), None)
        if happening:
            if ctx.get("perspective_mode") == "multinatural":
                view = next((v for v in ex.get("continuing_views") or []
                             if happening.get("id") and v.get("happening_id") == happening["id"]), None)
                if view:
                    _append_continuing_views(lines, ctx, "round", [view])
        else:
            lines.append(_t(ctx, "exchange.focus", focus=focus))
    if ex.get("body_did"):
        lines += ["", _t(ctx, "body_first.then_gathers" if ctx.get("own_wording") else "body_first.then", did=ex["body_did"])]
    lines += [
        "",
        _t(ctx, "exchange.what", what=ex["what_they_did"]),
    ]
    if ex.get("normal_for_me"):
        lines += ["", ex["normal_for_me"]]
    if ex.get("sits"):
        lines += ["", ex["sits"]]
    if ex.get("mystery"):
        lines += ["", _t(ctx, "exchange.mystery_gathers" if ctx.get("own_wording") else "exchange.mystery", truth=ex["mystery"])]
    if ex.get("holding_reaction"):
        lines.append("")
        lines.append(_holding_line(ctx, ex["holding_reaction"]))
    pieces = [["round.last_action", ex["came_of_it"]]] if ex.get("came_of_it") else []
    pieces.append(["exchange.where", _piece(ctx, "exchange.where", place=_place_in_a_piece(ctx, ex["place"]))])
    if (ctx.get("card") or {}).get("vision"):
        pieces.append(["vision", THE_VISION])
    pieces.append(["exchange.who", _piece(ctx, "exchange.who", who=ex["with_who"]) if ex["with_who"] else _piece(ctx, "exchange.who_unknown")])
    if ex.get("also_present"):
        pieces.append(["exchange.also_present", _piece(ctx, "exchange.also_present", others=", ".join(ex["also_present"]))])
    if focus and focus.lower() != "each other" and not happening:
        pieces.append(["exchange.focus", _piece(ctx, "exchange.focus", focus=focus)])
    if focus and focus.lower() != "each other" and happening and ctx.get("perspective_mode") == "multinatural" and view:
        pieces.append(["round.views", _t(ctx, "round.views_item", experience=view["experience"], open_text=_t(ctx, "round.views_open", question=view["what_remains_open"]) if view.get("what_remains_open") else "")])
    if ex.get("body_did"):
        pieces.append(["body_first.then", ex["body_did"]])
    pieces.append(["exchange.what", ex["what_they_did"]])
    if ex.get("normal_for_me"):
        pieces.append(["normal_for_me", ex["normal_for_me"]])
    if ex.get("sits"):
        pieces.append(["exchange.sits", ex["sits"]])
    if ex.get("mystery"):
        pieces.append(["exchange.mystery", ex["mystery"]])
    if ex.get("holding_reaction"):
        holding = ex["holding_reaction"]
        pieces.append(["holding", _piece(ctx, "holding.reaction", reaction=holding["reaction"], touched=holding["touched"], mood=ctx.get("mood") or "", mood_tells="; ".join(mood_tells((ctx.get("characters") or {}).get(ctx.get("resident_id")) or {}, ctx.get("mood"))))])
    ctx["withheld"].append("Other resident's private intention, mood, and rapport roll number withheld")
    return "\n".join(lines), f"narrator exchange state (with={ex['with_who']})", {
        "place": ex["place"],
        "with_who": ex["with_who"],
        "parts": {"where": _place_in_a_piece(ctx, ex["place"]), "pieces": pieces},
    }


def _append_continuing_views(lines: list[str], ctx: dict, section: str, views: list | None) -> None:
    if views:
        lines.extend(["", _t(ctx, f"{section}.views_heading")])
        for view in views:
            question = view.get("what_remains_open")
            open_text = _t(ctx, f"{section}.views_open", question=question) if question else ""
            lines.append(_t(ctx, f"{section}.views_item", experience=view["experience"], open_text=open_text))


def _gen_journal_situation(ctx: dict) -> tuple[str, str, dict]:
    jd = ctx.get("journal_data") or {}
    place = _resident_place_label(ctx, jd["ending_place"]) if jd.get("ending_place") else _t(ctx, "journal.place_default")
    conditions = jd.get("conditions") or ctx.get("conditions") or []
    lines = [_t(ctx, "journal.place", place=place)]
    if (jd.get("journey") or {}).get("destination_label"):
        # Brief 24 §3: the night settled while this resident was still partway to somewhere.
        lines.append(_t(ctx, "journey.journal_paused_on_the_way", destination=jd["journey"]["destination_label"], place=place))
    lines.extend(_taken_up_lines(ctx, jd))
    if conditions:
        lines.append(_t(ctx, "journal.conditions", frames=" ".join(_condition_frame(ctx, c) for c in conditions)))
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
    _append_continuing_views(lines, ctx, "journal", jd.get("continuing_views"))
    notes = [note.strip() for note in (jd.get("episode_notes") or []) if isinstance(note, str) and note.strip()]
    if notes:
        lines += ["", _t(ctx, "journal.episode_notes_heading")]
        lines.extend(f"- {note}" for note in notes)
    others = jd.get("others_here") or []
    if others:
        lines.append("")
        lines.append(_t(ctx, "journal.others_heading"))
        for o in others:
            lines.append(_t(ctx, "journal.other", who=o["who"], doing=o["doing"]))
    # For a whole page: the same things under a turn's own labels. What it noticed and whom it met is in its evening already.
    pieces = [["round.where", _piece(ctx, "round.where", place=_place_in_a_piece(ctx, jd["ending_place"]))]] if jd.get("ending_place") else []
    if (jd.get("journey") or {}).get("destination_label"):
        pieces.append(["round.on_the_way", _t(ctx, "journey.journal_paused_on_the_way", destination=jd["journey"]["destination_label"], place=place)])
    if jd.get("taken_up"):
        pieces.append(["taken_up.resident_note", _piece(ctx, "taken_up.resident_note", what_comes_of_it=jd["taken_up"])])
    pieces.append(["round.others", "\n".join(_t(ctx, "round.other", who=o["who"], doing=o["doing"]) for o in others) if others else _piece(ctx, "round.nobody")])
    if conditions:
        pieces.append(["round.conditions", " ".join(_condition_frame(ctx, c) for c in conditions)])
    if jd.get("last_outcome"):
        pieces.append(["round.last_action", jd["last_outcome"].strip()])
    pieces += [["round.room_event", ev.strip()] for ev in jd.get("room_events") or [] if isinstance(ev, str) and ev.strip()]
    if jd.get("holding_reaction"):
        holding = jd["holding_reaction"]
        pieces.append(["holding", _piece(ctx, "holding.reaction", reaction=holding["reaction"], touched=holding["touched"], mood=ctx.get("mood") or "", mood_tells="; ".join(mood_tells((ctx.get("characters") or {}).get(ctx.get("resident_id")) or {}, ctx.get("mood"))))])
    if views := jd.get("continuing_views"):
        pieces.append(["round.views", "\n".join(_t(ctx, "round.views_item", experience=view["experience"], open_text=_t(ctx, "round.views_open", question=view["what_remains_open"]) if view.get("what_remains_open") else "") for view in views)])
    return "\n".join(lines), "end-of-episode journal state", {"ending_place": place, "parts": {"pieces": pieces}}


def _gen_turn_recap(ctx: dict) -> tuple[str, str, dict]:
    """Compact right-now status strip + 4-bullet synthesis checklist placed right above JSON instructions."""
    name = ctx["cast"][ctx["resident_id"]]["name"]
    character = ctx["characters"][ctx["resident_id"]]
    parts = []
    conditions = ctx.get("conditions") or []

    rd = ctx.get("round_data")
    ex = ctx.get("exchange_data")
    jd = ctx.get("journal_data")
    if rd:
        parts.append(f"Place: {_resident_place_label(ctx, rd['place'])}")
        others = [o["who"] for o in rd.get("others_here") or []]
        parts.append("Also here: " + (", ".join(others) if others else "nobody visibly here"))
        if rd.get("journey"):
            parts.append(_t(ctx, "journey.recap_part", destination=rd["journey"]["destination_label"]))
    elif ex:
        parts.append(f"Place: {_resident_place_label(ctx, ex['place'])}")
        if ex.get("with_who"):   # not told who, when only the trace of a gesture reached it
            parts.append(f"With: {ex['with_who']}")
    elif jd and jd.get("ending_place"):
        ending = _resident_place_label(ctx, jd["ending_place"])
        parts.append(f"Ending place: {ending}")

    voice = ((character.get("personality") or {}).get("voice") or "").strip()
    # What the mood does in this body, never the name of the mood.
    shows = "; ".join(mood_tells(character, ctx["mood"])) or ((ctx.get("mood_defs") or {}).get(ctx["mood"]) or {}).get("frame", "").strip() or ctx["mood"]
    turn = (ctx.get("context_name") or "").rpartition(".")[2]
    mood_def = (ctx.get("mood_defs") or {}).get(ctx["mood"]) or {}
    card_parts = []
    def card_text(key: str, **values: Any) -> str:
        if key in ("parts_busy", "part_returns"):
            card_parts.append([f"voice_card.{key}", _piece(ctx, f"voice_card.{key}", **values)])
        if key.startswith(("awake_", "pulse_")):   # of a body in parts: both lines are one piece, as they stand
            line = _whole_line(ctx, f"voice_card.{key}", **values)
            if card_parts and card_parts[-1][0] == "voice_card.awake_and_pulse":
                card_parts[-1][1] += "\n" + line
            else:
                card_parts.append(["voice_card.awake_and_pulse", line])
        return _t(ctx, f"voice_card.{key}", **values)
    pieces = venus_voice.card_pieces(card_text, display_name(name), voice, shows,
                                   ctx.get("card") or {}, turn, moves=(character.get("voice") or {}).get("feeling_moves") or [],
                                   ready=mood_def.get("frame", "").strip() if (ctx.get("card") or {}).get("mood_feel") else "",
                                   habit_asked=any(q["key"] == venus_voice.HABIT for q in venus_voice.boxes(character, turn, ctx.get("card") or {})))
    if conditions:
        carrying = " ".join(_condition_frame(ctx, c) for c in conditions)
        pieces.append(("carrying", _t(ctx, "turn_recap.carrying", conditions=carrying)))
        card_parts.append(["voice_card.carrying", carrying])
    if parts:
        pieces.append(("status", _t(ctx, "turn_recap.status_line", name=name, parts=" | ".join(parts))))
    checklist = _t(ctx, "turn_recap.journal_checklist" if ctx.get("context_name") == "resident.journal" else "turn_recap.checklist", name=display_name(name))
    lines = [*(line for _, line in pieces), "", _t(ctx, "turn_recap.checklist_heading"), checklist]
    named: dict[str, str] = {}
    for key, line in pieces:
        named[key] = f"{named[key]}\n{line}" if key in named else line
    return "\n".join(lines), "turn status recap + voice cue + synthesis checklist", {
        "status_parts": parts, "parts": {**named, "pieces": card_parts, "checklist": checklist, "own_voice": voice, "moves": " ".join((character.get("voice") or {}).get("feeling_moves") or [])}}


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
        if body.get("look"):
            lines.append(_t(ctx, "narrator_cast.look", look=body["look"]))
        if body.get("others_find"):   # they have never worked this out themselves
            lines.append(_t(ctx, "narrator_cast.others_find", name=display_name(entry["name"]), text=body["others_find"]))
        if body.get("in_play"):
            lines.append(_t(ctx, "narrator_cast.in_play", text=body["in_play"]))
        known_places = resident_map.names(ch)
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


def carried_happening_line(ctx: dict, happening: dict) -> str:
    from venus_carry import sensed_text

    return _t(ctx, "narrator_carried.item", name=happening["name"], place=happening["where"],
              from_episode=happening["carried_from"], what=sensed_text(happening),
              note=_t(ctx, "narrator_carried.edge_only_note") if happening.get("edge_only") else "")


def _gen_narrator_divination(ctx: dict) -> tuple[str, str, dict]:
    """Episode's divination for the Narrator (stripped of host-PC current names)."""
    div = ctx.get("divination") or {}
    weave = (div.get("episode_weave") or div.get("tonights_weave") or "").strip()
    lines = []
    if weave:
        lines.append(f"**Episode weave:** {weave}")
    if div.get("venus_message"):
        lines.append(f"**Venus:** {div['venus_message'].strip()}")
    sky_line = _episode_sky_line(ctx, div, "narrator_line")
    if sky_line:
        lines.append(sky_line)
    if div.get("sky_and_weather"):
        lines.append(f"**Sky and weather:** {div['sky_and_weather'].strip()}")
    happenings = div.get("happenings") or []
    fresh = [h for h in happenings if not h.get("carried_from")]
    carried = [h for h in happenings if h.get("carried_from")]
    if fresh:
        lines.append("")
        lines.append("### Happenings stirring")
        for h in fresh:
            lines.append(f"- **{h.get('name', 'Unnamed')}** (starts at: {h.get('where', '?')})")
            if h.get("what_begins"):
                lines.append(f"  - *What begins:* {h['what_begins'].strip()}")
            if h.get("woven_into_the_cosmology"):
                lines.append(f"  - *Cosmology:* {h['woven_into_the_cosmology'].strip()}")
            if h.get("what_it_leaves_open"):
                lines.append(f"  - *Leaves open:* {h['what_it_leaves_open'].strip()}")
            for s in h.get("how_it_can_be_sensed") or []:
                lines.append(f"  - *From {s['from']}:* full: {s['what'].strip()} | edge: {s['edge'].strip()}")
    if carried:
        lines.extend(["", _t(ctx, "narrator_carried.heading"), _t(ctx, "narrator_carried.intro"),
                      *(carried_happening_line(ctx, h) for h in carried)])
    ctx["withheld"].append("Host-PC readings, day_summary, work, and current names (`carries`) withheld from Narrator")
    return "\n".join(lines), "episode divination.json (in-world fields only)", {"happening_count": len(happenings)}


def _bullets(ctx: dict, items: Any) -> str:
    if isinstance(items, str):
        items = [items]
    items = [str(i).strip() for i in items or [] if str(i).strip()]
    return "\n".join("- " + i for i in items) if items else _t(ctx, "first_contact.none")


_REACTION_LABEL = re.compile(r"\b(startle|startled|alarm)\b", re.IGNORECASE)


def first_contact_body_lines(character: dict, kind: str, sensing_only: bool) -> tuple[list[str], list[str]]:
    """(kept, dropped) body lines for first contact. "look:" lines are always left out.

    With `sensing_only` (S2), a line whose label (the text before its first colon) names a
    startle or alarm is dropped, and so is all of a `form_vocabulary` (the Inkblob's), whose
    entries are, by the sheet's own design, the shapes it takes for a feeling. Lines are kept
    or dropped whole; no line's wording is cut.
    """
    body = character.get("body") or {}
    kept, dropped = [], []
    for item in body.get(kind) or character.get(kind) or []:
        text = str(item)
        label = text.partition(":")[0] if ":" in text else ""
        if text.lstrip().lower().startswith("look:"):
            continue
        if sensing_only and (kind == "form_vocabulary" or _REACTION_LABEL.search(label)):
            dropped.append(text)
        else:
            kept.append(text)
    return kept, dropped


def _gen_narrator_first_contact_input(ctx: dict) -> tuple[str, str, dict]:
    catches = (ctx.get("narrator_data") or {}).get("catches") or []
    sensing_only = config.narrator_settings()["first_contact_sensing_only"]
    lines = [_t(ctx, "first_contact.heading")]
    dropped_by_resident: dict[str, list[str]] = {}
    known = set() if ctx.get("perspective_mode") == "multinatural" else {catch["resident"] for catch in catches}
    for catch in catches:
        rid = catch["resident"]
        character = ctx["characters"][rid]
        kind = "form_vocabulary" if vcast.nature_of(character)["takes_shapes"] else "physical_vocabulary"
        vocab, dropped = first_contact_body_lines(character, kind, sensing_only)
        if dropped:
            dropped_by_resident[rid] = dropped
        perception = (character.get("stats") or {}).get("perception") or {}
        lines += ["", _t(ctx, "first_contact.resident", resident=rid, name=ctx["cast"][rid]["name"]),
                  _t(ctx, "first_contact.place", place=catch["place"]),
                  *([_t(ctx, "first_contact.place_ground", ground=ground)] if (ground := place_ground(ctx, catch["place"])) else []),
                  *([_t(ctx, "first_contact.place_open", around=around)] if (around := place_around(ctx, catch["place"])) else []),
                  _t(ctx, "first_contact.happening", happening=catch["happening"]),
                  _t(ctx, "first_contact.strength", strength=catch["strength"]),
                  _t(ctx, "first_contact.caught_text", text=catch["text"]),
                  *([_t(ctx, f"misreading_things.{catch['astray']}", name=display_name(ctx["cast"][rid]["name"]))] if catch.get("astray") else []),
                  *([character["self"]["lost_part_feels"].format(part=catch["lost_part"])] if catch.get("lost_part") else [])]
        # Sensing-only leaves the Inkblob no body lines; its heading is then left out, not shown empty.
        if vocab or not sensing_only:
            lines.append(_t(ctx, f"first_contact.{kind}", items=_bullets(ctx, vocab)))
        lines += [_t(ctx, "first_contact.good_at", items=_bullets(ctx, perception.get("good_at"))),
                  _t(ctx, "first_contact.poor_at", items=_bullets(ctx, perception.get("poor_at")))]
        if rid not in known:  # multinatural mode: once for each resident, with their first catch
            import venus_meeting
            import venus_places
            known.add(rid)
            lines += venus_meeting.contact_lines(
                character, display_name(ctx["cast"][rid]["name"]), catch["place"], ((ctx["narrator_data"].get("views") or {}).get(rid) or []),
                ctx["block_text"], {who: entry["name"] for who, entry in ctx["cast"].items()}, [line for part in venus_places.resident_view(character, catch["place"]) for line in part])
    if dropped_by_resident:
        ctx["withheld"].append("Startle, alarm and feeling-shape body lines withheld from first contact (sensing only): "
                               + "; ".join(f"{rid}: {len(d)}" for rid, d in dropped_by_resident.items()))
    return "\n".join(lines), "round catches and character sensory vocabulary", {
        "catch_count": len(catches), "sensing_only": sensing_only, "body_lines_dropped": dropped_by_resident}


def _gen_narrator_round_input(ctx: dict) -> tuple[str, str, dict]:
    nd = ctx.get("narrator_data") or {}
    lines = [f"**Round {nd.get('round_num', 1)} of {nd.get('max_rounds', 4)}**"]
    lines.append("")
    lines.append("### Active happenings")
    for h in nd.get("active_happenings") or []:
        places = ", ".join(s["from"] for s in venus_reach.expand_sensing(
            h.get("how_it_can_be_sensed") or [], ctx["places_toml"]))
        lines.append(f"- **{h['name']}** (reaches: {places})")
    lines.append("")
    lines.append("### Residents' intentions this round")
    for res_id, state in (nd.get("residents") or {}).items():
        conds = ", ".join(c["name"] for c in state.get("conditions") or []) or "none"
        lines.append(
            f"- **`{res_id}`** at **{state['place']}** ({state['mood']}; conditions: {conds})"
        )
        if state.get("movement"):
            # Brief 24 §3: this round's step, in the `[journey]` narrator wording code filled in.
            lines.append(f"  - {state['movement']}")
        lines += [f"  - {note}" for note in state.get("taken_up") or []]
        lines.append("  ```json\n  " + json.dumps(state["reply"], ensure_ascii=False) + "\n  ```")
    if lend := nd.get("moods_lend"):
        lines += ["", _t(ctx, "moods_lend.heading"), ""]
        for mood, spec in lend.items():
            mods = "; ".join(_t(ctx, f"character_sheet.condition_{key}", what=spec[key]) for key in ("good_at", "poor_at") if spec.get(key))
            lines.append(_t(ctx, "moods_lend.line", mood=mood, mods=mods))
    return "\n".join(lines), f"narrator round {nd.get('round_num', 1)} state", {}


def _happening_turn_line(ctx: dict, name: str, effect: dict) -> str:
    turn = vdice.canonical_turn(effect["turn"])
    key = {
        "turns toward whoever approached": "turns_toward",
        "answers": "answers" if effect.get("crosses_lake") else "answers_local",
        vdice.LINGER_TURN: "lingers",
    }.get(turn, turn.replace(" ", "_"))
    prefix = "narrator_resolve.turn_effect_"
    places = ", ".join(effect["places"])
    targets = effect["target_places"]
    # Only a local reveal targets its origin, even after a shared happening shifts.
    if turn == "reveals" and effect["origin"] not in targets:
        key = "reveals_shared"
    target = targets[0] if targets else ""
    spreading = turn in ("echoes", "is shared", "answers")
    text = _t(ctx, prefix + key, origin=effect["origin"],
              places=", ".join(effect["previous_places"]) if spreading else places,
              added_place=target, new_place=target, target_place=target,
              added_places=", ".join(targets))
    if effect["edge_only"] and turn != "hides":
        text += " " + _t(ctx, prefix + "hides", places=places)
    return _t(ctx, "narrator_resolve.happening_turn_effect", name=name, turn=turn, effect=text)


def _gen_narrator_resolve_input(ctx: dict) -> tuple[str, str, dict]:
    nd = ctx.get("narrator_data") or {}
    lines = [f"**Resolving Round {nd.get('round_num', 1)} of {nd.get('max_rounds', 4)}**", ""]
    lines.append("### Residents' current places and intentions")
    for res_id, state in (nd.get("residents") or {}).items():
        conds = ", ".join(c["name"] for c in state.get("conditions") or []) or "none"
        lines.append(f"- **`{res_id}`** at **{state['place']}** (conditions: {conds}): {json.dumps(state['reply'], ensure_ascii=False)}")
        if state.get("movement"):
            # Brief 24 §3: this round's step, in the `[journey]` narrator wording code filled in.
            lines.append(f"  - {state['movement']}")
        lines += [f"  - {note}" for note in state.get("taken_up") or []]
        if _gathers((ctx.get("characters") or {}).get(res_id)):
            lines.append("  " + _t(ctx, "narrator_cast.no_you", name=display_name(ctx["cast"][res_id]["name"])))
        established = state.get("established") or {}
        for key in (("memories", "knowledge", "views") if ctx["perspective_mode"] == "multinatural" else ("memories", "knowledge")):
            items = [str(i).strip() for i in established.get(key) or [] if str(i).strip()]
            lines.append(f"  - {_t(ctx, 'narrator_resolve.' + key)}:" + ("" if items else " " + _t(ctx, "narrator_resolve.none")))
            lines += [f"    - {i}" for i in items]
    lines += ["", _t(ctx, "narrator_resolve.scene_world_entries"), "", (nd.get("scene_world_entries") or {}).get("text") or _t(ctx, "narrator_resolve.scene_empty")]
    lines += ["", "### Active conditions"]
    for res_id, state in (nd.get("residents") or {}).items():
        conditions = [
            {**{k: c.get(k) for k in ("id", "name", "frame", "good_at", "poor_at", "future_episodes")},
             # C3: only conditions carried in from an earlier episode carry the mark; the narrator may not clear them.
             **({"carried_from_earlier_episode": True} if c.get("_carried") else {})}
            for c in state.get("conditions") or []
        ]
        lines.append(f"- **`{res_id}`:** " + json.dumps(conditions, ensure_ascii=False))
    # Standing conditions the narrator may set (conditions.toml `set_by`), only under a written
    # `[narrator_resolve] standing_conditions` heading; naming one fills its frame and modifiers.
    standing_heading = (ctx["block_text"].get("narrator_resolve") or {}).get("standing_conditions", "")
    if standing_heading.strip():
        defs = load_conditions(ctx["prompts_dir"])
        standing = [{k: defs[n].get(k) for k in ("name", "frame", "good_at", "poor_at")}
                    for n in condition_names_set_by("narrator", ctx["prompts_dir"])]
        if standing:
            lines += ["", _t(ctx, "narrator_resolve.standing_conditions"),
                      json.dumps(standing, ensure_ascii=False)]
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
    if nd.get("happening_turn_effects"):
        for name, effect in nd["happening_turn_effects"].items():
            lines.append(_happening_turn_line(ctx, name, effect))
    else:
        for h_name, turn_outcome in (nd.get("happening_turns") or {}).items():
            lines.append(f"- **{h_name}:** `{vdice.canonical_turn(turn_outcome)}`")
    return "\n".join(lines), f"narrator resolve inputs (round {nd.get('round_num', 1)})", {}


def _first_meeting_lines(ctx: dict, nd: dict) -> list[str]:
    """For the Narrator, when a gesture reaches somebody who has never met whoever made it: how the listener senses, and what there is of the speaker to meet."""
    names = {"speaker": display_name(nd["speaker_name"]), "listener": display_name(nd["listener_name"])}
    character = ctx["characters"][nd["listener"]]
    kind = "form_vocabulary" if vcast.nature_of(character)["takes_shapes"] else "physical_vocabulary"
    perception = (character.get("stats") or {}).get("perception") or {}
    items = {"senses": first_contact_body_lines(character, kind, True)[0], "good_at": perception.get("good_at"), "poor_at": perception.get("poor_at")}
    return ["", _t(ctx, "first_meeting.heading"), "", _t(ctx, "first_meeting.ask", Listener=names["listener"][0].upper() + names["listener"][1:], **names), "",
            *(_t(ctx, f"first_meeting.{key}", items=_bullets(ctx, lines), **names) for key, lines in items.items() if lines),
            _t(ctx, "first_meeting.look", text=ctx["cast"][nd["speaker"]]["observable_text"], **names)]


def _gen_narrator_exchange_input(ctx: dict) -> tuple[str, str, dict]:
    nd = ctx.get("narrator_data") or {}
    # A parting gesture (D6) whose setting-out place is unknown has no place line; exchanges always have one.
    # A parting gesture has no communication roll, so its call shows no roll line and labels the action as the gesture.
    parting = bool(nd.get("parting"))
    lines = [f"**Place:** {nd['place']}"] if nd.get("place") else []
    lines += [
        f"**Speaker:** `{nd.get('speaker', '?')}` ({nd.get('speaker_name', '?')})",
        f"**Listener:** `{nd.get('listener', '?')}` ({nd.get('listener_name', '?')})",
    ]
    if nd.get("also_present"):
        lines.append(f"**Also present in this exchange:** {', '.join(nd['also_present'])}")
    if nd.get("focus") and str(nd["focus"]).strip().lower() != "each other":
        lines.append(f"**Shared focus (happening / object):** {nd['focus']}")
    lines += [
        f"**Relationship:** {nd.get('relationship_summary', 'strangers')}",
    ]
    if nd.get("learned_ways"):
        lines.append("**Shared signals / ways learned together:** " + "; ".join(nd["learned_ways"]))
    if parting:
        lines += [
            "",
            f"**Opening parting gesture (`parting_gesture`, as they leave):** {nd.get('speaker_action', '')}",
        ]
    else:
        lines += [
            *([f"**How it reaches them:** {nd['how_it_reaches_them']}"] if nd.get("how_it_reaches_them") else []),
            *([_t(ctx, "misreading.could_be_brushed", speaker=display_name(nd["speaker_name"]), listener=display_name(nd["listener_name"]),
                  parts=", ".join(nd["could_be_brushed"]))] if nd.get("could_be_brushed") else []),
            *(_first_meeting_lines(ctx, nd) if nd.get("first_meeting") else []),
            "",
            f"**Speaker's outward intention (`what_i_do`):** {nd.get('speaker_action', '')}",
        ]
        if nd.get("speaker_rolls"):
            speaker = nd["speaker_name"]
            lines += ["", _t(ctx, "narrator_exchange_rolls.heading", speaker=speaker), "",
                      _t(ctx, "narrator_exchange_rolls.intro", speaker=display_name(speaker),
                         listener=display_name(nd["listener_name"])), "",
                      *(f"- {line}" for line in nd["speaker_rolls"])]
    return "\n".join(lines), f"exchange beat ({nd.get('speaker')} -> {nd.get('listener')})", {}


def _meeting_names(nd: dict) -> dict[str, str]:
    speaker, listener = display_name(nd["speaker_name"]), display_name(nd["listener_name"])
    return {"speaker": speaker, "Speaker": speaker[0].upper() + speaker[1:], "listener": listener}


def _gen_narrator_meeting_who(ctx: dict) -> tuple[str, str, dict]:
    nd = ctx["narrator_data"]
    names, focus = _meeting_names(nd), str(nd.get("focus") or "").strip()
    about = [
        f"**Speaker:** `{nd['speaker']}` ({nd['speaker_name']})",
        f"**Listener:** `{nd['listener']}` ({nd['listener_name']})",
        *([f"**Also present in this exchange:** {', '.join(nd['also_present'])}"] if nd.get("also_present") else []),
        *([f"**Shared focus (happening / object):** {focus}"] if focus and focus.lower() != "each other" else []),
        f"**Relationship:** {nd.get('relationship_summary', 'strangers')}",
        *(["**Shared signals / ways learned together:** " + "; ".join(nd["learned_ways"])] if nd.get("learned_ways") else []),
    ]
    first = "\n".join(_first_meeting_lines(ctx, nd)).strip() if nd.get("first_meeting") else ""
    text = "\n\n".join(x for x in (_t(ctx, "meeting.title", **names), _t(ctx, "meeting.place", place=nd["place"]), "\n".join(about), first) if x)
    return text, f"meeting ({nd['speaker']} -> {nd['listener']})", {}


def _gen_narrator_meeting_now(ctx: dict) -> tuple[str, str, dict]:
    """The listener's night, then the one act that comes next. `answering`: the speaker is answering what the listener has just done.
    `saw_them`: all that is known is that it had been shown the listener doing something, so its words may hold that moment again.
    `tried`: what dice were rolled for in this very act, each with `kind`, `what`, `outcome` and perhaps `turn` and `other`."""
    nd = ctx["narrator_data"]
    names = _meeting_names(nd)
    say = lambda key, section="meeting", **v: _t(ctx, f"{section}.{key}", **{**names, **v})
    dice = [say("dice")] if nd.get("tried") else []
    for roll in nd.get("tried") or []:
        other = display_name(roll["other"]) if roll.get("other") else ""
        whom = {"other": other, "Other": other[:1].upper() + other[1:]}
        label = {"attempt": "tried", "hold": "startled", "contest": "contested"}[roll["kind"]]
        if what := str(roll.get("what") or "").strip().rstrip("."):
            dice.append(say(label, what=what, **whom))
        dice.append(say("came", line=" ".join(x for x in (say(roll["outcome"], "meeting_outcome", **whom), roll.get("turn"),
                                                          say("own_turn", "meeting_outcome") if roll["outcome"] in ("partway", "missed") else "") if x)))
    if nd.get("answering"):
        answering = [say("answering_a_stranger" if nd.get("stranger") else "answering") + " " + say("already_lived"), say("answering_starts")]
    else:
        answering = [say("already_lived")] if nd.get("saw_them") else []
    reaches = [say("reaches", line=nd["how_it_reaches_them"]),
               *([_t(ctx, "misreading.could_be_brushed", parts=", ".join(nd["could_be_brushed"]), **{k: names[k] for k in ("speaker", "listener")})] if nd.get("could_be_brushed") else [])]
    whose = "night_whose_gathers" if _gathers((ctx.get("characters") or {}).get(nd["listener"])) else "night_whose"
    return "\n\n".join([say("night"), say(whose), nd["listener_night"], say("pick_up"), say("own_words"), *answering, nd["speaker_action"].strip(), *dice, *reaches]), (
        f"one gesture ({nd['speaker']} -> {nd['listener']})"), {}


def _meeting_boxes(block_text: dict, nd: dict, characters: dict) -> dict[str, str]:
    """What the shared instructions say of the boxes that come first, and of how `what_they_did` is then told."""
    if "listener_night" not in nd:
        return {"{how_it_reaches}": "How it reaches them", "{settled_first}": "", "{how_much_of_it}": "", "{how_it_unfolds}": ""}
    names, ctx = _meeting_names(nd), {"block_text": block_text, "block_text_used": set()}
    say = lambda key: _t(ctx, f"meeting_boxes.{key}", **names)
    settled = [key for key, asked in (("already_over", nd.get("answering") or nd.get("saw_them")), ("what_came_of_it_gathers" if _gathers(characters.get(nd["speaker"])) else "what_came_of_it", nd.get("came_of_it"))) if asked]
    # A gesture that hides something from the listener is told only as far as it reaches them.
    then = [say("leaving_out")] if nd.get("answering") or nd.get("saw_them") else []
    then += [say("only_so_much")] if nd.get("goes_astray") else [say("same_outcome")] if nd.get("came_of_it") else []
    return {"{how_it_reaches}": f"How it reaches {names['listener']}", "{settled_first}": "".join(say(key) + "\n" for key in settled),
            "{how_it_unfolds}": "" if nd.get("sender_unknown") else say("how_it_unfolds") + "\n",   # what it feels already has its pace in it, and this would name who was there
            "{how_much_of_it}": ("" if nd.get("goes_astray") else say("from_the_body")) + (", " + ", and ".join(then) if then else "")}


def _gen_seed_cast_overview(ctx: dict) -> tuple[str, str, dict]:
    heading = _find_numbered_heading(ctx["seed_text"], "## 6.")
    start_l, end_l, body = extract_seed_section(ctx["seed_text"], heading, strip_heading=True)
    clean_h = heading.lstrip("#").strip()
    return (
        body,
        f"world/worldbuilding/seed.md ({heading}, L{start_l}-L{end_l})",
        {
            "lines": [start_l, end_l],
            "seed_lines": [[start_l, end_l]],
            "links": [_link_spec(f"seed.md § {clean_h} (L{start_l}-L{end_l})", ctx["worldbuilding"] / "seed.md", clean_h)],
        },
    )


def _numbered_chronicler_items(ctx: dict, items: list[str], soft_threshold: int, indent: str = "",
                               *, field: str) -> list[str]:
    if not items:
        return [f"{indent}None yet."]
    from venus_growth_contract import sheet_line_evidence

    history = ctx["chronicler_data"].get("growth_history") or []
    sources = sheet_line_evidence(history, field, items)
    out = []
    for idx, (item, source) in enumerate(zip(items, sources), 1):
        out.append(f"{indent}{idx}. {item}")
        if field == "world_knowledge" and not source:
            out.append(indent + _t(ctx, "chronicler.baseline_home_fact_label"))
        if source:
            revision = source.get("revision") or {}
            recent, earlier, omitted = chronicler_evidence(ctx, source["experiences"], earlier=revision.get("experiences") or [])
            if recent:
                out.append(indent + _t(ctx, "world_entry_labels.episodes", citations=chronicler_citations(recent)))
            if revision:
                out.append(indent + chronicler_revision_highlight(ctx, revision))
                if earlier:
                    out.append(indent + _t(ctx, "world_entry_labels.episodes", citations=chronicler_citations(earlier)))
            if omitted:
                out.append(indent + omitted)
    if len(items) > soft_threshold:
        out.append(
            f"{indent}"
            + _t(ctx, "chronicler.soft_consolidate_note", count=len(items), threshold=soft_threshold)
        )
    return out


def _gen_chronicler_resident_dossier(ctx: dict) -> tuple[str, str, dict]:
    res_id = ctx["resident_id"]
    ch = ctx["characters"][res_id]
    shared = ctx["shared_rules"]
    cast = ctx["cast"]
    cd = ctx.get("chronicler_data") or {}
    name = display_name(cast[res_id]["name"])
    char_dir = ctx["worldbuilding"] / "characters"

    lines = [_t(ctx, "chronicler.resident_dossier_intro", name=name, resident_id=res_id), ""]
    lines.append("### Current stats")
    lines.append(_stats_lines(ctx, ch.get("stats", {}), shared["stats"]))
    lines.append("")

    pers_tbl = ch.get("personality") or {}
    emergent = pers_tbl.get("emergent_traits") or []
    lines.append("### Current numbered `emergent_traits` (soft consolidation threshold: 15)")
    lines.extend(_numbered_chronicler_items(ctx, emergent, 15, field="emergent_traits"))
    lines.append("")

    if vcast.nature_of(ch)["takes_shapes"]:
        forms = (ch.get("body") or {}).get("form_vocabulary") or []
        lines.append("### Current numbered `form_vocabulary` (soft consolidation threshold: 25)")
        lines.extend(_numbered_chronicler_items(ctx, forms, 25, field="form_vocabulary"))
        lines.append("")

    world_tbl = ch.get("world") or {}
    known_places = world_tbl.get("known_places") or []
    lines.append("### Current known places")
    lines.append(", ".join(p if isinstance(p, str) else str(p.get("place", "")) for p in known_places) if known_places else "(none)")
    lines.append("")

    knowledge = world_tbl.get("knowledge") or []
    lines.append("### Current numbered `world.knowledge` (soft consolidation threshold: 25)")
    lines.extend(_numbered_chronicler_items(ctx, knowledge, 25, field="world_knowledge"))
    lines.append("")

    rels = ch.get("relationships") or {}
    lines.append("### Current directional relationships (this resident's side only; `ways` soft threshold: 15)")
    if rels:
        for other, r in sorted(rels.items()):
            grp = f" [{r['group']}]" if r.get("group") else ""
            other_nm = cast[other]["name"] if other in cast else other
            lines.append(f"- **{other_nm} (`{other}`)**{grp} — current `closeness = {int(r.get('closeness', 0)):+d}`")
            if r.get("regard"):
                lines.append(f"  - `regard`: {r['regard']}")
            ways = r.get("ways") or []
            lines.append("  - numbered `ways`:")
            lines.extend(_numbered_chronicler_items(ctx, ways, 15, indent="    ", field=f"relationship_updates.{other}.ways"))
    else:
        lines.append("None yet (stranger to all other residents).")
    lines.append("")

    prior_conds = cd.get("prior_conditions") or []
    lines.append(_t(ctx, "chronicler.active_conditions_heading"))
    lines.append("")
    if prior_conds:
        for c in prior_conds:
            pl = f" at {c['place']}" if c.get("place") else ""
            lines.append(f"- `{c['name']}`{pl} ({c.get('episodes_left', 1)} episode(s) remaining)")
    else:
        lines.append(_t(ctx, "chronicler.active_conditions_none"))

    return "\n".join(lines), f"world/worldbuilding/characters/{res_id}.toml + state/ledger.json", {
        "resident_id": res_id,
        "links": [_link_spec(f"{res_id}.toml", char_dir / f"{res_id}.toml")],
    }


def _gen_chronicler_resident_episode(ctx: dict) -> tuple[str, str, dict]:
    res_id = ctx["resident_id"]
    cast = ctx["cast"]
    cd = ctx.get("chronicler_data") or {}
    ep_num = cd.get("episode", 1)
    name = display_name(cast[res_id]["name"])

    lines = [_t(ctx, "chronicler.resident_episode_intro", episode=ep_num, name=name), ""]
    lines.append(f"- **Starting mood:** `{cd.get('starting_mood', 'calm')}`")
    if cd.get("starting_conditions"):
        lines.append("- **Starting conditions:** " + ", ".join(f"`{c}`" for c in cd["starting_conditions"]))
    if cd.get("eligible_relationship_targets"):
        lines.append(
            "- **Residents known or encountered this episode (eligible for `relationship_updates`):** "
            + ", ".join(f"`{r}`" for r in cd["eligible_relationship_targets"])
        )
    else:
        lines.append("- **Residents known or encountered this episode:** none (`relationship_updates` must be `[]`)")
    lines.append("")

    if cd.get("opening"):
        lines.append("### Opening choice")
        lines.append("```json\n" + json.dumps(cd["opening"], ensure_ascii=False, indent=1) + "\n```")
        lines.append("")

    for r_slice in cd.get("rounds") or []:
        rnum = r_slice["round"]
        lines.append(f"### Round {rnum} (at {r_slice.get('place', '?')})")
        if r_slice.get("others_here"):
            lines.append("- **Visibly co-present:** " + "; ".join(f"{o['who']} ({o['doing']})" for o in r_slice["others_here"]))
        if r_slice.get("caught_notices"):
            lines.append("- **What reached their senses:**")
            for n in r_slice["caught_notices"]:
                lines.append(f"  - #{n['number']}: {n['text']}")
        else:
            lines.append("- **What reached their senses:** nothing unusual.")
        lines.append("- **Their round reply:**")
        lines.append("  ```json\n  " + json.dumps({k: v for k, v in (r_slice.get("reply") or {}).items() if k != "page"}, ensure_ascii=False) + "\n  ```")
        if r_slice.get("exchanges"):
            lines.append("- **Exchanges participated in:**")
            for ex_line in r_slice["exchanges"]:
                lines.append(f"  - {ex_line}")
        if r_slice.get("outcome"):
            out = r_slice["outcome"]
            lines.append(f"- **How the round resolved for them (ending at {out.get('new_place', '?')}):** {out.get('outcome', '')}")
            if out.get("holding_reaction"):
                hr = out["holding_reaction"]
                lines.append(f"  - {_t(ctx, 'chronicler.holding_reaction_resident')} {hr.get('reaction', '')} (touched: {hr.get('touched', '')})")
        for ev in r_slice.get("room_events") or []:
            lines.append(f"  - *Visibly happened in the room:* {ev}")
        lines.append("")

    lines.append(f"### Ending state & private journal (ended at {cd.get('ending_place', '?')})")
    if cd.get("ending_conditions"):
        lines.append("- **Conditions at episode end:** " + ", ".join(f"`{c}`" for c in cd["ending_conditions"]))
    lines.append("```json\n" + json.dumps(cd.get("journal") or {}, ensure_ascii=False, indent=1) + "\n```")

    ctx["withheld"].append("Other residents' private journals, unobservable actions, and hidden moods withheld")
    ctx["withheld"].append("Missed perception rolls and un-caught happenings withheld")
    ctx["withheld"].append("Host-PC activity, current labels, and Diviner secret weave withheld")
    return "\n".join(lines), f"episode {ep_num} sealed resident slice ({res_id})", {"episode": ep_num, "resident_id": res_id}


def _render_chronicler_divination_lines(ctx: dict, div: dict, *, world_heading: str | None = None) -> list[str]:
    weave = (div.get("episode_weave") or div.get("tonights_weave") or "").strip()
    lines = [world_heading or "### What stirred in the world (Divination, in-world thematic & sensory fields)"]
    if weave:
        lines.append(f"- **Episode weave:** {weave}")
    if div.get("venus_message"):
        lines.append(f"- **Venus:** {div['venus_message'].strip()}")
    if div.get("sky_and_weather"):
        lines.append(f"- **Sky and weather:** {div['sky_and_weather'].strip()}")
    for h in div.get("happenings") or []:
        if h.get("carried_from"):
            lines.append(carried_happening_line(ctx, h))
            continue
        lines.append(f"- **Happening — {h.get('name', 'Unnamed')}** (began at {h.get('where', '?')})")
        if h.get("what_begins"):
            lines.append(f"  - *What began:* {h['what_begins'].strip()}")
        if h.get("woven_into_the_soul"):
            lines.append(f"  - *Soul & themes:* {h['woven_into_the_soul'].strip()}")
        if h.get("woven_into_the_cosmology"):
            lines.append(f"  - *Cosmology:* {h['woven_into_the_cosmology'].strip()}")
        if world_heading is None and h.get("woven_into_places_and_residents"):
            lines.append(f"  - *Places & residents:* {h['woven_into_places_and_residents'].strip()}")
        if h.get("what_it_leaves_open"):
            lines.append(f"  - *Leaves open:* {h['what_it_leaves_open'].strip()}")
    return lines


def _world_round_events(round_summary: dict, *, include_turns: bool = True) -> list[str]:
    lines = []
    if include_turns:
        for hn, ht in (round_summary.get("happening_turns") or {}).items():
            lines.append(f"  - *Happening turn ({hn}):* `{vdice.canonical_turn(ht)}`")
    for hu in round_summary.get("happening_updates") or []:
        if isinstance(hu, dict) and hu.get("what_shifted"):
            lines.append(f"  - *Happening shift ({hu.get('happening', '?')}):* {hu['what_shifted']}")
    for ex_line in round_summary.get("public_exchanges") or []:
        lines.append(f"  - *Outward exchange:* {ex_line}")
    for ev in round_summary.get("room_events") or []:
        lines.append(f"  - *Visible event at {ev['place']}:* {ev['event']}")
    for act in round_summary.get("outward_outcomes") or []:
        lines.append(f"  - *{act['name']} ({act['place']}):* {act['visible_activity']}")
    return lines


def _world_unattended_turns(ctx: dict, episode_slice: dict) -> list[str]:
    turns = [item for item in episode_slice.get("unnoticed_happenings") or [] if item.get("closing_turn")]
    if not turns:
        return []
    return [_t(ctx, "chronicler.world_episode_unattended_heading"), *[
        f"- **{u['name']}** at {u.get('where', '?')} (closing turn: `{vdice.canonical_turn(u['closing_turn'])}`)"
        for u in turns
    ]]


def render_world_presence_events(episode_slice: dict, block_text: dict) -> str:
    """Render only the outward material the presence check is allowed to read."""
    ctx = {"block_text": block_text, "block_text_used": set()}
    rounds = sorted(episode_slice.get("round_summaries") or [], key=lambda row: row["round"])
    closing = {item["name"]: item["closing_turn"]
               for item in episode_slice.get("unnoticed_happenings") or [] if item.get("closing_turn")}
    happenings = [_t(ctx, "world_passes.presence_happenings_heading")]
    for happening in (episode_slice.get("divination") or {}).get("happenings") or []:
        name = happening["name"]
        happenings.append(carried_happening_line(ctx, happening) if happening.get("carried_from") else
                          _t(ctx, "world_passes.presence_happening_item", name=name,
                             place=happening["where"], text=happening.get("what_begins", "")))
        if name in closing:
            turns = [f"Closing turn: `{vdice.canonical_turn(closing[name])}`"]
        else:
            turns = [f"Round {row['round']}: `{vdice.canonical_turn(turn)}`" for row in rounds
                     if (turn := (row.get("happening_turns") or {}).get(name))]
        if turns:
            happenings.append(_t(ctx, "world_passes.presence_happening_turns", turns=" · ".join(turns)))
    sections = ["\n".join(happenings), _t(ctx, "world_passes.presence_rounds_heading")]
    for round_summary in rounds:
        heading = _t(ctx, "continuity_check.round_heading", round=round_summary["round"])
        sections.append("\n".join([heading, *_world_round_events(round_summary, include_turns=False)]))
    return "\n\n".join(sections)


def _gen_chronicler_world_episode(ctx: dict) -> tuple[str, str, dict]:
    cd = ctx.get("chronicler_data") or {}
    ep_num = cd.get("episode", 1)
    div = cd.get("divination") or {}

    lines = []
    if cd.get("prior_deep_signal"):
        lines.append(f"**Prior unanswered signal from The Deep:** {cd['prior_deep_signal']}")
        lines.append("")
    lines.extend([_t(ctx, "chronicler.world_episode_intro", episode=ep_num), ""])

    # The standing numbered lists each world pass tends are added by
    # tools/venus_world_passes.py, so each appears once per input.
    lines.extend(_render_chronicler_divination_lines(
        ctx, div, world_heading=_t(ctx, "chronicler.world_episode_opening_heading")))
    lines.append("")

    lines.append("### Active and away cast")
    lines.append("- **Active this episode:** " + (", ".join(cd.get("active_residents") or []) or "none"))
    lines.append("- **Away (sat this episode out):** " + (", ".join(cd.get("away_residents") or []) or "none"))
    lines.append("")

    lines.append("### Outward trajectories across the episode")
    for r_traj in cd.get("resident_trajectories") or []:
        sig = f" — *Anglerfish outward deep_signal:* {r_traj['deep_signal']}" if r_traj.get("deep_signal") else ""
        lines.append(
            f"- **{r_traj['name']} (`{r_traj['id']}`):** "
            f"{r_traj['opening_place']} -> {r_traj['ending_place']}{sig}"
        )
    lines.append("")

    lines.append("### How the rounds unfolded in the shared world")
    for r_sum in cd.get("round_summaries") or []:
        rnum = r_sum["round"]
        lines.append(f"- **Round {rnum}:**")
        lines.extend(_world_round_events(r_sum))
    if turns := _world_unattended_turns(ctx, cd):
        lines.extend(["", *turns])
    against = [_t(ctx, "taken_up.across_note", round=r_sum["round"], **row) for r_sum in cd.get("round_summaries") or []
               for row in r_sum.get("answered_across") or []]
    if against:
        lines.extend(["", _t(ctx, "taken_up.against_heading"), *against])
    if cd.get("left_open"):
        lines.extend(["", _t(ctx, "taken_up.world_heading"), *(
            _t(ctx, "taken_up.world_note", name=item["name"], open_mystery=item["open_mystery"]) for item in cd["left_open"])])

    ctx["withheld"].append(
        "Host-PC day-on-venus readings, project names, and current labels (carries, woven_into_the_currents) withheld from World Chronicler"
    )
    ctx["withheld"].append(
        "Residents' private end-of-episode journals and secret inner thoughts withheld from World Chronicler (except outward Anglerfish deep_signal)"
    )
    ctx["withheld"].append("The Diviner's guesses about which residents might notice or take part are withheld")
    return "\n".join(lines), f"episode {ep_num} world continuity input", {
        "episode": ep_num, "has_diviner_output": (_has_diviner_output(div)
                                                  or _records_include_diviner_output(ctx, cd.get("prior_world_episodes") or []))}


def _gen_diviner_places(ctx: dict) -> tuple[str, str, dict]:
    import venus_places
    return venus_places.diviner_text(ctx)


def _gen_narrator_places(ctx: dict) -> tuple[str, str, dict]:
    import venus_places
    return venus_places.narrator_text(ctx)


def _gen_chronicler_places_input(ctx: dict) -> tuple[str, str, dict]:
    import venus_places
    return venus_places.input_text(ctx)


def _gen_chronicler_story_episode(ctx: dict) -> tuple[str, str, dict]:
    cd = ctx.get("chronicler_data") or {}
    ep_num = cd.get("episode", 1)
    div = cd.get("divination") or {}

    lines = [_t(ctx, "chronicler.story_episode_intro", episode=ep_num), ""]
    sky_line = _episode_sky_line(ctx, div, "storyteller_line")
    if sky_line:
        lines.append(sky_line)
    lines.extend(_render_chronicler_divination_lines(ctx, div))
    lines.append("")

    lines.append("### Active and away cast")
    lines.append("- **Active this episode:** " + (", ".join(cd.get("active_residents") or []) or "none"))
    lines.append("- **Away (sat this episode out):** " + (", ".join(cd.get("away_residents") or []) or "none"))
    lines.append("")

    # Group the chronological record by place while retaining movements between places.
    # A scene can contain several residents; outcomes belong to the place where
    # the turn began, with their destination stated explicitly.
    places = []
    def add_place(place):
        if place and place not in places:
            places.append(place)
    for op in cd.get("openings") or []:
        add_place(op.get("where_i_go"))
    for rnd in cd.get("rounds") or []:
        for turn in rnd.get("resident_turns") or []:
            add_place(turn.get("place"))
        for ex in rnd.get("exchanges") or []:
            add_place(ex.get("place"))
        for ev in rnd.get("room_events") or []:
            add_place(ev.get("place"))
    for j in cd.get("journals") or []:
        add_place(j.get("ending_place"))

    for place in places:
        lines += [f"### Scene Thread: {place}", ""]
        for op in cd.get("openings") or []:
            if op.get("where_i_go") == place:
                lines.append(f"- **Opening — {op['name']}** (mood: {op['starting_mood']}): {op['my_opening']}")
        for rnd in cd.get("rounds") or []:
            turns = [t for t in rnd.get("resident_turns") or [] if t.get("place") == place]
            exchanges = [e for e in rnd.get("exchanges") or [] if e.get("place") == place]
            events = [e for e in rnd.get("room_events") or [] if e.get("place") == place]
            if not (turns or exchanges or events):
                continue
            lines += ["", f"#### Round {rnd['round']}"]
            for t in turns:
                lines.append(f"- **{t['name']}**:")
                for notice in t.get("caught_and_read") or []:
                    if t.get("page"):
                        fields = [f"Sensed ({notice.get('happening', '?')}): {notice.get('text', '')}"]
                        fields += [f"{label}: {notice[key]}" for key, label in (("how_i_read_it", "Read"), ("why", "Felt")) if notice.get(key)]
                        lines.append("  - " + " | ".join(fields))
                    else:
                        lines.append(f"  - Sensed ({notice.get('happening', '?')}): {notice.get('text', '')} | Read: {notice.get('how_i_read_it', '')} | Felt: {notice.get('why', '')}")
                if t.get("why"):
                    lines.append(f"  - Felt: {t['why']}")
                if t.get("what_i_do"):
                    lines.append(f"  - Action: {t['what_i_do']} (moving toward: {t.get('move_to') or 'no move'})")
                if t.get("meanwhile"):
                    lines.append(f"  - Body: {t['meanwhile']}")
                for out in rnd.get("outcomes") or []:
                    if out.get("id") == t.get("id"):
                        lines.append(f"  - Outcome (ending at {out.get('new_place', '?')}): {out.get('outcome', '')}")
                        if out.get("holding_reaction"):
                            lines.append(f"  - {_t(ctx, 'chronicler.holding_reaction_story')} {out['holding_reaction']}")
            for ex in exchanges:
                lines.append(f"- **Exchange** ({', '.join(ex['participants'])}; focus: {ex['focus']}):")
                for beat in ex.get("beats") or []:
                    if beat.get("page"):
                        reading = f" | Read: {beat['how_i_read_it']}" if beat.get("how_i_read_it") else ""
                        lines.append(f"  - {beat['speaker']} → {beat['listener']}: {beat['what_they_did']} | Landed: {beat['how_it_landed']}{reading} | Answered: {beat['what_i_do']} | Pulled away: {beat['pulling_away']}")
                    else:
                        lines.append(f"  - {beat['speaker']} → {beat['listener']}: {beat['what_they_did']} | Landed: {beat['how_it_landed']} | Read: {beat['how_i_read_it']} | Answered: {beat['what_i_do']} | Pulled away: {beat['pulling_away']}")
            for ev in events:
                lines.append(f"- Visible event: {ev['event']}")
        for j_arc in cd.get("journals") or []:
            if j_arc.get("ending_place") == place:
                j = j_arc.get("journal") or {}
                lines.append(f"\n#### {j_arc['name']}'s private reflection")
                lines.append(json.dumps(j, ensure_ascii=False, indent=1))
        lines.append("")

    lines.append("### Wider-world happening turns and changes")
    for rnd in cd.get("rounds") or []:
        for name, turn in (rnd.get("happening_turns") or {}).items():
            lines.append(f"- Round {rnd['round']}: {name} — {vdice.canonical_turn(turn)}")
        for change in rnd.get("happening_updates") or []:
            if isinstance(change, dict) and change.get("what_shifted"):
                lines.append(f"- Round {rnd['round']}: {change.get('happening', '?')} — {change['what_shifted']}")
    if cd.get("unnoticed_happenings"):
        lines.append("\n### Happenings no creature directly caught")
        for u in cd["unnoticed_happenings"]:
            what = "" if u.get("carried_from") else f": {u.get('what_begins', '')}"
            lines.append(f"- {u['name']} at {u.get('where', '?')}{what} (closing turn: {vdice.canonical_turn(u.get('closing_turn'))})")
    lines.append("")

    ctx["withheld"].append(
        "Host-PC day-on-venus readings, project names, and current labels (carries, woven_into_the_currents) withheld from Story Chronicler"
    )
    return "\n".join(lines), f"episode {ep_num} complete story material", {"episode": ep_num}


GENERATORS = {
    "diviner_places": _gen_diviner_places,
    "narrator_places": _gen_narrator_places,
    "chronicler_places_input": _gen_chronicler_places_input,
    "seed_full_diviner": _gen_seed_full_diviner,
    "places_reach_diviner": _gen_places_reach_diviner,
    "diviner_story_so_far": _gen_diviner_story_so_far,
    "diviner_full_record": _gen_diviner_full_record,
    "diviner_episode_sky": _gen_diviner_episode_sky,
    "diviner_rolls": _gen_diviner_rolls,
    "diviner_carried": _gen_diviner_carried,
    "diviner_returning_thread": _gen_diviner_returning_thread,
    "diviner_recent_mysteries": _gen_diviner_recent_mysteries,
    "diviner_deep_signal": _gen_diviner_deep_signal,
    "narrator_story_so_far": _gen_narrator_story_so_far,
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
    "narrator_first_contact_input": _gen_narrator_first_contact_input,
    "narrator_round_input": _gen_narrator_round_input,
    "narrator_resolve_input": _gen_narrator_resolve_input,
    "narrator_exchange_input": _gen_narrator_exchange_input,
    "narrator_meeting_who": _gen_narrator_meeting_who,
    "narrator_meeting_now": _gen_narrator_meeting_now,
    "seed_cast_overview": _gen_seed_cast_overview,
    "chronicler_resident_dossier": _gen_chronicler_resident_dossier,
    "chronicler_resident_episode": _gen_chronicler_resident_episode,
    "chronicler_world_episode": _gen_chronicler_world_episode,
    "chronicler_story_episode": _gen_chronicler_story_episode,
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
    """Visibility tags for one context: every role gets all_roles and its own role; a resident (or
    per-resident chronicler, or the storyteller telling that resident's story) also gets each tag in
    context-map.toml [audiences] whose rule it meets."""
    tags = {"all_roles", role}
    if role in RESIDENT_ROLES:
        for tag, rule in (audiences or {}).items():
            if "home_place" in rule and rule["home_place"] in (home_places or []):
                tags.add(tag)
            if "nature" in rule and resident_id and getattr(vcast, rule["nature"])(resident_id) is rule.get("is", True):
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
    rolled_places: list[str] | None = None,
    night_setup: dict | None = None,
    prior_leavers: list[tuple[str, ...]] | None = None,
    departures_unnoticed: bool = False,
    eligible_places: list[str] | None = None,
    opening_origin: str | None = None,
    after_somewhere: str | None = None,
    opening_dice: vdice.Dice | None = None,
    episode_num: int = 1,
    round_data: dict | None = None,
    exchange_data: dict | None = None,
    journal_data: dict | None = None,
    memory_result: vm.RetrievalResult | None = None,
    active_residents: list[str] | None = None,
    resident_places: dict[str, str] | None = None,
    narrator_data: dict | None = None,
    chronicler_data: dict | None = None,
    perspective_mode: str | None = None,
    topside_cues: dict[str, str] | None = None,
    scene_places: list[str] | None = None,
    card: dict | None = None,
    steps: bool = False,
    found_versions: dict[str, dict] | None = None,
) -> AssembledPrompt:
    """Assemble any context declared in context-map.toml with strict visibility enforcement. With `steps`, a turn's blocks hold
    the wording used by turn writing and are read by name (venus_turn_writing.py): together they are not a prompt."""
    paths = config.story_paths()
    wb = worldbuilding or paths["worldbuilding"]
    sdir = story_dir or paths["story"]
    pdir = prompts_dir or PROMPTS
    cmap = context_map or load_context_map(pdir / "context-map.toml")
    _validate_context_modes(cmap)
    perspective_mode = config.validate_perspective_mode(perspective_mode if perspective_mode is not None else config.perspective_mode())

    if context_name not in cmap["contexts"]:
        raise KeyError(f"Unknown context {context_name!r} in context-map.toml")
    ctx_spec = cmap["contexts"][context_name]
    role = ctx_spec["role"]
    if role in RESIDENT_ROLES and not resident_id:
        raise ValueError(f"Context {context_name!r} requires resident_id")

    seed_text = (wb / "seed.md").read_text(encoding="utf-8")
    places_toml = load_places(wb)
    shared_rules, characters = load_characters(wb)
    if characters_override is not None:
        characters = characters_override
        for res_id, character in characters.items():
            _check_mood_tells(res_id, character, shared_rules.get("board"))
    mood_defs = load_moods(pdir, board=shared_rules.get("board"))
    cast = extract_cast_entries(seed_text)
    all_places = seed_places_list(seed_text)

    block_text = load_block_text(pdir, steps=True) if steps else load_block_text(pdir)
    home_places: list[str] = []
    fills: dict[str, str] = {
        "{resident_happening_views_clause}": ((pdir / "shared/narrator-resolve-views-multinatural.md").read_text(encoding="utf-8").strip() + "\n" if perspective_mode == "multinatural" else ""),
        "{handle}": handle,
        "{n}": str(config.continuity_settings()["recent_episodes"]),
        "{multinatural_clause}": (
            block_text["perspective"]["multinatural_clause"]
            if perspective_mode == "multinatural" else ""
        ),
        **{"{%s}" % key: "" if (narrator_data or {}).get("sender_unknown") else block_text["misreading"][key] + end
           for key, end in (("speaker_grounded", "\n"), ("speaker_recognisable", " "))},
        "{how_long}": block_text["first_meeting"]["how_long" if (narrator_data or {}).get("first_meeting") else "how_long_known"],
        **_meeting_boxes(block_text, narrator_data or {}, characters),
    }
    gathers = bool(resident_id) and role in RESIDENT_ROLES and _gathers(characters.get(resident_id))
    own_wording: dict = (block_text.get("gathers") or {}) if gathers else {}
    if resident_id:
        if resident_id not in cast:
            raise ValueError(f"Unknown resident {resident_id!r}; available in seed.md: {sorted(cast)}")
        if resident_id not in characters:
            raise ValueError(f"No character TOML file for {resident_id!r} in {wb / 'characters'}")
        full_name = cast[resident_id]["name"]
        home_places = resolve_home_places(cast[resident_id]["zones"], all_places)
        fills["{Name}"] = full_name
        fills["{name}"] = display_name(full_name)
        fills["{name's}"] = display_name(full_name) + "'s"
        fills["{place_answer_field}"] = (_t({"block_text": block_text, "block_text_used": set(), "own_wording": own_wording}, "place_meeting.answer_field") + "\n"
                                         if (round_data or {}).get("place_version") else "")

        fills["{wonders}"] = ((characters[resident_id].get("voice") or {}).get("wonders")
                              or block_text["voice_card"]["wonders_gathers" if gathers else "wonders"]).strip()
        turn = context_name.rpartition(".")[2]
        own_boxes = venus_voice.boxes(characters[resident_id], turn, card or {})
        for place in venus_sheets.PLACES:
            fills["{%s_fields}" % place] = venus_voice.ask_lines(
                lambda key, **v: _t({"block_text": block_text, "block_text_used": set()}, f"voice_card.{key}", **v), own_boxes, place, card or {})
        # What a vision was comes before anything else asked of the turn.
        at_the_top = "{place_answer_field}" if turn == "round" else "{before_notices_fields}"
        fills[at_the_top] = venus_voice.ask_lines(str, own_boxes, venus_voice.FIRST, card or {}) + fills[at_the_top]

    audience = compute_effective_audience(role, resident_id, home_places, cmap.get("audiences"))
    protected = {}
    if vcast.knows_only_the_deep(resident_id) and role in RESIDENT_ROLES:
        deep_place = cmap["blocks"].get("anglerfish_deep_sight", {}).get("place")
        for happening in (divination or {}).get("happenings") or []:
            protected.update(venus_reach.topside_sensing(
                happening.get("how_it_can_be_sensed") or [], places_toml, deep_place))
        protected.update(topside_cues or {})
    withheld: list[str] = []

    gen_ctx: dict[str, Any] = {
        "worldbuilding": wb,
        "perspective_mode": perspective_mode,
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
        "mood_defs": mood_defs,
        "conditions": conditions or [],
        "story_so_far": story_so_far,
        "story_so_far_source": story_so_far_source,
        "resident_story_override": resident_story_override,
        "resident_story_source": resident_story_source,
        "seed_override": seed_override,
        "divination": divination or {},
        "rolled_places": rolled_places,
        "night_setup": night_setup or {},
        "prior_leavers": prior_leavers or [],
        "departures_unnoticed": departures_unnoticed,
        "eligible_places": eligible_places,
        "opening_origin": opening_origin,
        "after_somewhere": after_somewhere,
        "opening_dice": opening_dice,
        "episode_num": episode_num,
        "round_data": round_data or {},
        "exchange_data": exchange_data or {},
        "journal_data": journal_data or {},
        "card": card or {},
        # A body whose parts act for themselves is described, never addressed: [gathers.*] rewords the lines that say "you".
        "own_wording": own_wording,
        "found_versions": found_versions,
        "memory_result": memory_result,
        "active_residents": active_residents,
        "resident_places": {rid: place for rid, place in (resident_places or {}).items() if rid in (active_residents or []) and place},
        "narrator_data": narrator_data or {},
        "chronicler_data": chronicler_data or {},
        "scene_places": scene_places,
        "context_name": context_name,
        "role": role,
        "withheld": withheld,
        "block_text": block_text,
        "block_text_used": set(),
        "max_inline_experiences": config.continuity_settings().get("max_inline_experiences", 3),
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

        if "mode" in ref and ref["mode"] != perspective_mode:
            skipped_conditional.append({"id": block_id, "requires": ref["mode"]})
            withheld.append(f"Mode block {block_id!r} skipped (requires {ref['mode']!r})")
            continue

        # Conditional inclusion (e.g. when = "study_resident")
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

        if bdef.get("requires_diviner_output") and not any(
                block.meta.get("has_diviner_output") for block in rendered_blocks):
            skipped_optional.append(block_id)
            continue

        kind = bdef["kind"]
        heading = (own_wording.get("headings") or {}).get(block_id) or bdef.get("heading")
        heading = fill_placeholders(heading, fills) if heading else None
        meta: dict[str, Any] = {}
        source_links: list[dict[str, str]] = []
        parts: dict[str, Any] = {}

        if kind == "file":
            fpath = pdir / bdef["source"]
            if gathers and (own := fpath.with_name(f"{fpath.stem}-gathers.md")).exists():
                fpath = own
            raw = fpath.read_text(encoding="utf-8").strip()
            first, last = 1, len(raw.splitlines())
            # `stop_before` / `start_at` take one part of a file, split at a line, so a
            # generated block can sit inside it (the Diviner's dice block before its closing line).
            for key in ("stop_before", "start_at"):
                if key in bdef:
                    lines = raw.splitlines()
                    at = [i for i, line in enumerate(lines) if line.strip() == bdef[key]]
                    if len(at) != 1:
                        raise ValueError(f"Block {block_id!r}: {bdef['source']} needs exactly one line {bdef[key]!r} for {key}")
                    lines = lines[:at[0]] if key == "stop_before" else lines[at[0]:]
                    first, last = (1, at[0]) if key == "stop_before" else (at[0] + 1, len(raw.splitlines()))
                    raw = "\n".join(lines).strip()
            line_count = last
            if resident_id:
                without = venus_voice.unasked(exchange_data, round_data)
                raw = venus_voice.only_what_is_asked(venus_voice.without_replaced(raw, own_boxes, without), without, steps)
            body = fill_placeholders(raw, fills)
            file_source = fpath.relative_to(pdir).as_posix()
            source_detail = f"machinery/prompts/{file_source} (L{first}-L{line_count})"
            source_links = [_link_spec(f"{file_source} (L{first}-L{line_count})", fpath)]
            meta["lines"] = [first, line_count]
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
            source_links, parts = meta.pop("links", []), meta.pop("parts", {})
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

        if kind == "generator":
            body, parts = venus_reach.withhold_topside(body, protected), venus_reach.withhold_topside(parts, protected)
            if THE_VISION in body:
                body = body.replace(THE_VISION, card["vision"]["text"])
            for piece in parts.get("pieces", []):
                if piece[1] == THE_VISION:
                    piece[1] = card["vision"]["text"]
            for item in meta.get("places_glimpsed", []):
                item["line"] = venus_reach.withhold_topside(item["line"], protected)
            if meta.get("wandering_hint"):
                meta["wandering_hint"]["line"] = venus_reach.withhold_topside(meta["wandering_hint"]["line"], protected)
        full_block_text = f"{heading}\n\n{body.strip()}" if heading else body.strip()
        rendered_blocks.append(RenderedBlock(
            block_id=block_id,
            kind=kind,
            source=file_source if kind == "file" else bdef["source"],
            source_detail=source_detail,
            visibility=list(bdef["visibility"]),
            text=full_block_text,
            sha256=_sha256(full_block_text),
            chars=len(full_block_text),
            source_links=source_links,
            meta=meta,
            parts={**parts, "body": body.strip(), **({"asks": venus_voice.questions_in(body)} if kind == "file" and resident_id else {})},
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
