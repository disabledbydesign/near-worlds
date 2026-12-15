"""Preview and explicitly apply a conservative legacy resident-map migration.

Preview artifacts include the entire before/after files, hashes, and a readable
diff. No authoritative map descriptions or routes are inferred.
"""
from __future__ import annotations

import argparse
import copy
import difflib
import hashlib
import json
from pathlib import Path

import venus_chronicler as chronicler
import venus_context as context
import venus_resident_map as resident_map


def digest(data: str) -> str:
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def preview(worldbuilding: Path, output: Path) -> int:
    worldbuilding = worldbuilding.resolve()
    output.mkdir(parents=True, exist_ok=False)
    shared, characters = context.load_characters(worldbuilding)
    manifest = {"worldbuilding_fingerprint": digest(str(worldbuilding).casefold()), "files": []}
    diffs = ["# Resident map migration preview\n\nOnly existing place names are migrated. "
             "No visits, descriptions, or connections are assumed. Existing world knowledge "
             "remains in its original character field. Review the full diff before applying.\n"]
    for resident, character in sorted(characters.items()):
        current = (character.get("world") or {}).get("known_places") or []
        if not current or all(isinstance(item, dict) for item in current):
            continue
        if not all(isinstance(item, str) for item in current):
            raise ValueError(f"Mixed structured and legacy places for {resident}")
        path = worldbuilding / "characters" / f"{resident}.toml"
        before = path.read_text(encoding="utf-8")
        updated = copy.deepcopy(character)
        updated["world"]["known_places"] = resident_map.baseline_map(resident, current)
        after = chronicler.dump_character_toml(updated, shared, before)
        (output / f"{resident}.before.toml").write_text(before, encoding="utf-8", newline="\n")
        (output / f"{resident}.after.toml").write_text(after, encoding="utf-8", newline="\n")
        manifest["files"].append({"resident": resident, "before_sha256": digest(before), "after_sha256": digest(after)})
        diffs.append(f"\n## {resident}\n\n```diff\n" + "".join(difflib.unified_diff(
            before.splitlines(keepends=True), after.splitlines(keepends=True),
            fromfile=f"{resident}.before.toml", tofile=f"{resident}.after.toml")) + "```\n")
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output / "REVIEW.md").write_text("".join(diffs), encoding="utf-8")
    return len(manifest["files"])


def apply(worldbuilding: Path, output: Path) -> int:
    worldbuilding = worldbuilding.resolve()
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    if digest(str(worldbuilding).casefold()) != manifest.get("worldbuilding_fingerprint"):
        raise ValueError("Preview belongs to a different worldbuilding directory")
    files = manifest["files"]
    staged = []
    for item in files:
        resident = item["resident"]
        if not resident or Path(resident).name != resident or resident.startswith("."):
            raise ValueError("Invalid resident identifier in manifest")
        target = worldbuilding / "characters" / f"{resident}.toml"
        before = (output / f"{resident}.before.toml").read_text(encoding="utf-8")
        after = (output / f"{resident}.after.toml").read_text(encoding="utf-8")
        if digest(before) != item["before_sha256"] or digest(after) != item["after_sha256"]:
            raise ValueError(f"Preview changed for {resident}; generate and review a fresh preview")
        if digest(target.read_text(encoding="utf-8")) != item["before_sha256"]:
            raise ValueError(f"Character changed since preview: {resident}")
        staged.append((target, before, after))
    written = []
    try:
        for target, before, after in staged:
            chronicler._atomic_write_text(target, after)
            written.append((target, before))
    except Exception:
        for target, before in reversed(written):
            chronicler._atomic_write_text(target, before)
        raise
    return len(staged)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worldbuilding", required=True, type=Path)
    parser.add_argument("--preview-dir", required=True, type=Path)
    parser.add_argument("--apply", action="store_true", help="apply an unchanged, previously reviewed preview")
    args = parser.parse_args()
    if args.apply:
        print(f"Migrated {apply(args.worldbuilding, args.preview_dir)} character files; originals remain in the preview directory.")
    else:
        print(f"Prepared {preview(args.worldbuilding, args.preview_dir)} character files. Review {args.preview_dir / 'REVIEW.md'} before applying.")


if __name__ == "__main__":
    main()
