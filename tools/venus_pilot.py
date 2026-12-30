"""Run one isolated pilot episode: new NAME, run NAME --day YYYY-MM-DD, status NAME."""
from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import json
import os
import random
import re
import shutil
import sys
import uuid
from pathlib import Path

import config
import venus_activity as activity
import venus_carry as carry
import venus_call_times as call_times
import venus_currents as currents
import venus_diviner as diviner
import venus_shows_through as shows_through
import venus_narrator as narrator
import venus_chronicler as chronicler
import venus_continuity_checks as continuity_checks
import venus_relationships as vrel
import venus_context as vctx
import venus_turn_writing
import venus_taken_up as tu

PILOTS = config.REPO / "private" / "pilot"
# One context size for every step. Ollama reloads the whole model (about 22 GB in RAM) whenever
# the size changes, and during a reload the old and new copies briefly overlap; with a normal
# desktop open that pushed Windows to its commit limit and killed pilot5 episode 5. The size only
# sets capacity, so this does not change what the model is asked.
NUM_CTX = 65536


def _inside(path: Path, root: Path) -> Path:
    resolved, base = path.resolve(), root.resolve()
    if not resolved.is_relative_to(base):
        raise ValueError(f"Path escapes pilot: {path}")
    return resolved


def _pilot(name: str) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", name):
        raise ValueError("Pilot name must contain only letters, numbers, underscores or hyphens")
    private = config.REPO / "private"
    _inside(PILOTS, private)
    sources = config.story_paths()
    for source in (sources.get("root"), sources["worldbuilding"], sources["story"]):
        if source is not None and private.resolve().is_relative_to(Path(source).resolve()):
            raise ValueError("Private output resolves inside the real world")
    candidate = PILOTS / name
    if PILOTS.is_symlink() or candidate.is_symlink() or (hasattr(candidate, "is_junction") and candidate.is_junction()):
        raise ValueError("Pilot paths cannot be links")
    path = _inside(candidate, PILOTS)
    _inside(path, private)
    return path


def _check_tree(root: Path) -> None:
    # Reject links and junctions before any downstream code writes through them.
    for path in [root, *root.rglob('*')]:
        _inside(path, root)
        if path.is_symlink() or (hasattr(path, 'is_junction') and path.is_junction()):
            raise ValueError(f"Links are not allowed in a pilot: {path}")


def _write(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def new(name: str) -> None:
    root = _pilot(name)
    root.mkdir(parents=True, exist_ok=False)
    try:
        sources = config.story_paths()
        for key in ("worldbuilding", "story"):
            _check_tree(sources[key])
            shutil.copytree(sources[key], _inside(root / "world" / key, root), symlinks=False)
        # The chronicler refuses to apply to legacy resident maps. Migrate this private copy only
        # (place names carried over, nothing inferred); REVIEW.md stays beside the pilot. The real
        # character sheets are migrated only after the Human reviews it (docs/resident-map-and-conditions-design.md).
        import migrate_resident_maps as migrate
        if (root / "world" / "worldbuilding" / "characters" / "_shared.toml").is_file() and migrate.preview(root / "world" / "worldbuilding", root / "resident-map-migration"):
            migrate.apply(root / "world" / "worldbuilding", root / "resident-map-migration")
        _write(root / "pilot.json", {"days": [], "episodes": []})
    except BaseException:
        shutil.rmtree(root)
        raise
    print(f"Created pilot {name}")


def _canonical_legacy_map_residents() -> list[str]:
    """Return resident IDs in the canonical world/ still using legacy string known_places."""
    wb = config.story_paths().get("worldbuilding")
    if not wb or not (Path(wb) / "characters" / "_shared.toml").is_file():
        return []
    import venus_context as vctx
    _, characters = vctx.load_characters(Path(wb))
    return sorted(
        rid for rid, ch in characters.items()
        if any(isinstance(item, str) for item in ((ch.get("world") or {}).get("known_places") or []))
    )


def _print_migration_reminder() -> None:
    legacy = _canonical_legacy_map_residents()
    if not legacy:
        return
    print("Reminder: canonical world/ still uses legacy string resident maps (" + ", ".join(legacy) + ").")
    print("  Pilots migrate only their isolated copy. Before running real --apply episodes on world/, preview and apply:")
    print("    python tools/migrate_resident_maps.py --worldbuilding ../world/worldbuilding --preview-dir private/resident-map-migration")
    print("    (review private/resident-map-migration/REVIEW.md, then re-run with --apply)")


WATCH_LIST = config.REPO / "docs" / "pilot7-watch-list.md"
LOOK_FOR = "LOOK-FOR.md"


def look_for(episode: int, path: Path | None = None) -> list[str]:
    """The lines still unticked for this night, under a heading such as "## Night 1" or "## Nights 4 and 5", and then whatever
    has to be done "## Before night 2", which is said as night 1 ends."""
    path = path or WATCH_LIST
    if not path.is_file():
        return []
    out, here, first = [], False, ""
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            before = line == f"## Before night {episode + 1}"
            here = before or bool(re.match(r"## Nights?\b", line)) and str(episode) in re.findall(r"\d+", line)
            first = f"Before night {episode + 1}: " if before else ""
        elif here and line.startswith("- [ ] "):
            out.append(first + line.removeprefix("- [ ] ").replace("**", ""))
    return out


def _print_look_for(episode: int, out: Path | None = None) -> None:
    """Say it, and with `out` leave it beside the night's own files too, where whoever reviews them will come across it."""
    if lines := look_for(episode):
        if out is not None:
            (out / LOOK_FOR).write_text(
                f"# What to look for in night {episode}\n\nRead this before the night's files, and tell the owner what you found for each line, also when it did not come up. "
                f"A line marked TEST has had no other test on Gemma: this night is it. The whole plan is in docs/{WATCH_LIST.name}.\n\n"
                + "".join(f"- [ ] {line}\n" for line in lines), encoding="utf-8")
        print(f"Look for in night {episode}, and tell the owner what you found (docs/{WATCH_LIST.name}):")
        for line in lines:
            print(f"  - {line}")


def status(name: str) -> None:
    root = _pilot(name)
    _check_tree(root)
    data = json.loads((root / "pilot.json").read_text(encoding="utf-8"))
    print("Days used: " + (", ".join(data["days"]) or "none"))
    print("Episodes completed: " + (", ".join(str(x) for x in data["episodes"]) or "none"))
    for item in data.get("taken_up") or []:
        print(f"Taken up by the Narrator in episode {item['episode']}: {item['summary']}")
    for item in data.get("writing_steps") or []:
        print(f"Written in steps in episode {item['episode']}: {item['summary']}")
    if data["episodes"]:
        _print_look_for(int(data["episodes"][-1]))
    _print_migration_reminder()


# What a night leaves while it runs, so a cut-off one can be continued: the pilot's world as the night found
# it, and the day's activity record. Both go when the night ends, however it ends.
RUNNING = "running"
_was_cut_off = currents.was_cut_off  # the model could not be reached: the night was cut off


@contextlib.contextmanager
def _only_one(root: Path):
    """Hold the pilot for one run. The lock goes with the program, so a killed run never leaves it behind."""
    with (root / "running.lock").open("a+b") as handle:
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise ValueError("This pilot is already running a night") from None
        try:
            yield
        finally:
            if os.name == "nt":
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)


def _set_aside(out: Path, prefix: str) -> Path:
    aside = out.with_name(f"{prefix}-{out.name}")
    if aside.exists():
        aside = out.with_name(f"{prefix}-{out.name}-{uuid.uuid4().hex[:8]}")
    out.rename(aside)
    return aside


def _keep_world(root: Path) -> None:
    """Copy the pilot's world before the night touches it."""
    kept = _inside(root / RUNNING, root)
    if kept.exists():
        shutil.rmtree(kept)
    for key in ("worldbuilding", "story"):
        shutil.copytree(root / "world" / key, kept / key)


def _put_world_back(root: Path) -> None:
    kept = _inside(root / RUNNING, root)
    for key in ("worldbuilding", "story"):
        if not (kept / key).is_dir():
            raise ValueError(f"Cannot continue the night: {kept / key} is missing")
    for key in ("worldbuilding", "story"):
        target = _inside(root / "world" / key, root)
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(kept / key, target)


def _night_over(root: Path, data: dict) -> None:
    """Record that no night is under way, then drop what was kept for continuing it."""
    data.pop(RUNNING, None)
    _write(root / "pilot.json", data)
    shutil.rmtree(_inside(root / RUNNING, root), ignore_errors=True)


def collect_day(day: dt.date, out: Path, strict: bool = True) -> dict:
    start, end = currents.day_window(day)
    record = activity.collect(activity.load_settings(), start, end)
    record["window"]["basis"] = "pilot day"
    _write(out / "record.json", record)
    (out / "report.md").write_text(activity.render_report(record), encoding="utf-8")
    if record["status"] == "incomplete":
        failed = sorted(k for k, v in record.get("sources", {}).items() if v.get("status") == "failed")
        if strict:
            raise RuntimeError("Activity collection was incomplete (failed: " + ", ".join(failed) + ")")
        print("Dry run: activity collection incomplete (failed: " + ", ".join(failed) + "); continuing the preview.")
    return record


def run_currents(record: dict, day: dt.date, out: Path, dry_run: bool) -> dict:
    packet = currents.build_packet(record, day)
    out.mkdir(parents=True, exist_ok=True)
    (out / currents.INPUT_FILE).write_text(currents.model_input_text(currents.shape_messages(packet)), encoding="utf-8")
    _write(out / "input.json", packet)
    if dry_run or not packet["items"]:
        return dict(diviner.QUIET_DAY)

    def caller(messages, schema):
        return currents.call_ollama("gemma4:26b", messages, NUM_CTX, 0.7, False, schema=schema)

    # The domain cooldown reads this pilot's earlier nights (runs/*/currents/currents-metadata.json).
    # Both of a night's rolls are kept, so a cut-off night asks the same questions again and can reuse the replies.
    seed = currents.keep("pilot currents seed", lambda: random.SystemRandom().randrange(1, 2**31))
    result = currents.run_steps(packet, caller=caller, out=out, diag=out, history_roots=[out.parent.parent], seed=seed,
                                num_ctx=NUM_CTX)
    return result["handoff"]


def run_diviner(reading: dict, packet: dict, out: Path, wb: Path, story: Path, dry_run: bool, *,
                perspective_mode: str | None = None, diagnostics_root: Path | None = None,
                dice_seed: int | None = None, caller=None, check_continuity: bool = True,
                match_threads: bool = True) -> dict:
    seed = diviner.seed_text(wb / "seed.md")
    places_data = vctx.load_places(wb)
    ledger = chronicler.load_ledger(story)
    embedder = diviner.thread_embedder() if not dry_run and match_threads else None
    if dice_seed is None:
        dice_seed = currents.keep("pilot dice seed", lambda: diviner.vdice.random.randrange(10 ** 6))
    night, model_reading = diviner.prepare_night(ledger, places_data, reading, world_seed=seed, seed=dice_seed,
                                                 late_night=bool(packet.get("late_night")), embedder=embedder)
    dice, sky = night.dice, night.sky
    assembled = diviner.assemble_diviner_system(worldbuilding=wb, story_dir=story, perspective_mode=perspective_mode,
                                                night=night)
    messages = diviner.night_messages(assembled, model_reading)
    out.mkdir(parents=True, exist_ok=True)
    (out / diviner.INPUT_FILE).write_text(currents.model_input_text(messages), encoding="utf-8")
    (out / diviner.ANNOTATED_FILE).write_text(assembled.render_annotated(base_dir=out), encoding="utf-8")
    dice.save(out / "dice-rolls.json", sky=night.audit())
    _write(out / "manifest.json", assembled.manifest)
    _write(out / "run.json", {**diviner.prompt_size(messages), "perspective_mode": perspective_mode,
                              **night.audit(), "dice_rolls": dice.log})
    if dry_run:
        result = {"episode_weave": "", "venus_message": None, "sky_and_weather": "Dry-run placeholder; no divination was generated.",
                  "happenings": [], "dice_seed": dice.seed, "rolled_cues": diviner.handoff_cues(night.cues), **sky}
        diviner.check_divination(assembled, result, worldbuilding=wb, story_dir=story, out_dir=out, mode=perspective_mode, dry_run=True, diagnostics_root=diagnostics_root)
        return result
    schema = diviner.night_schema(places_data, night)
    response = (caller(messages, schema) if caller is not None else
                currents.call_ollama("gemma4:26b", messages, NUM_CTX, 0.8, False, schema=schema))
    _write(out / "raw-response.json", response)
    result = json.loads(response.get("message", {}).get("content", ""))
    result, _ = shows_through.read_and_reshape(
        result, packet, messages=messages, out=out, schema=schema,
        reader=caller or (lambda m, s: currents.call_ollama("gemma4:26b", m, NUM_CTX, shows_through.TEMPERATURE, False, schema=s)),
        diviner=lambda m, s: (caller(m, s) if caller is not None else
                           currents.call_ollama("gemma4:26b", m, NUM_CTX, 0.8, False, schema=s)))
    sensing_checks = diviner.resolve_sensing(result, places_data)
    result, normalizations = diviner.add_episode_sky(result, sky)
    checks = diviner.check_night(model_reading, result, response, NUM_CTX, night)
    result["dice_seed"] = dice.seed
    result["rolled_cues"] = diviner.handoff_cues(night.cues)
    if night.returning_thread:
        result["returning_thread"] = night.returning_thread
    _write(out / "checks.json", {**checks, **sensing_checks, **diviner.prompt_size(messages), "episode_sky_normalizations": normalizations,
                                 "novelty": diviner.novelty_log(result, ledger, embedder)})
    _write(out / diviner.HANDOFF_FILE, result)
    diviner.check_divination(assembled, result, worldbuilding=wb, story_dir=story, out_dir=out,
                             mode=perspective_mode, diagnostics_root=diagnostics_root,
                             skip_reason=None if check_continuity else "Stage A2 runs the Diviner and world passes only")
    return result


def run(name: str, day: str, dry_run: bool = False, *, confirm_mode_change: bool = False, diagnostics_root: Path | None = None) -> None:
    with currents.keeping_calls():
        _night(name, day, dry_run, confirm_mode_change=confirm_mode_change, diagnostics_root=diagnostics_root)


def _night(name: str, day: str, dry_run: bool, *, confirm_mode_change: bool, diagnostics_root: Path | None) -> None:
    if not dry_run:
        vctx.require_ready_prompts()
    date = dt.date.fromisoformat(day)
    if date.isoformat() != day:
        raise ValueError("Day must be YYYY-MM-DD")
    root = _pilot(name)
    if not (root / "pilot.json").is_file():
        raise ValueError("Pilot does not exist")
    with contextlib.nullcontext() if dry_run else _only_one(root):
        _run_night(root, name, day, date, dry_run, confirm_mode_change, diagnostics_root)


def _check_drift(wb: Path, story: Path) -> None:
    """Stop before the first model call when a place's lines or relationships no longer match its description in seed.md."""
    named = vrel.load(story)
    amiss = vrel.drifted(wb, named) if named["records"] else []  # nothing named, so nothing grows from the lines tonight
    if amiss:
        raise ValueError("The descriptions in seed.md have moved on without what is made from them:\n  " + "\n  ".join(amiss)
                         + "\nTo mend it: venus_relationships.py cut, then run (only the changed places are asked again), then apply.")


def _run_night(root: Path, name: str, day: str, date: dt.date, dry_run: bool, confirm_mode_change: bool,
               diagnostics_root: Path | None) -> None:
    """One night. Cut off (killed, or the model out of reach), it is continued by the same command: the world
    goes back to how the night found it, and replies already saved are used again (`currents.resumable`)."""
    _check_tree(root)
    if not dry_run:
        _inside(config.embedding_settings()["cache_dir"], config.REPO / "private")
    wb = _inside(root / "world" / "worldbuilding", root)
    story = _inside(root / "world" / "story", root)
    data = json.loads((root / "pilot.json").read_text(encoding="utf-8"))
    cut_off = data.get(RUNNING)
    continuing = bool(cut_off) and cut_off["day"] == day and not dry_run
    if day in data["days"] and not continuing:
        raise ValueError(f"Day {day} was already used")
    if cut_off and not continuing:
        raise ValueError(f"The night of {cut_off['day']} was cut off; run that day again to finish it first")
    if continuing:
        half = _inside(root / cut_off["folder"], root)
        if half.exists():
            aside = _set_aside(half, "cut-off")
            shutil.copytree(root / "world", aside / "world-when-cut-off", dirs_exist_ok=True)
        _put_world_back(root)
        print(f"Continuing the night of {day}, which was cut off", flush=True)
    perspective_mode = chronicler.check_mode_change(story, confirm_mode_change=confirm_mode_change)
    episode = chronicler.next_episode_number(story)
    if not dry_run and perspective_mode == "multinatural" and episode >= config.place_meeting_settings()["from_episode"]:
        _check_drift(wb, story)
    suffix = f"-dry-run-{uuid.uuid4().hex[:8]}" if dry_run else ""
    out = _inside(root / "runs" / f"episode-{episode:03d}-{day}{suffix}", root)
    if out.exists():
        _set_aside(out, "cut-off")  # cut off before the day was written down
    out.mkdir(parents=True, exist_ok=False)
    if not dry_run and not continuing:
        _keep_world(root)
        data["days"].append(day)
        data[RUNNING] = {"day": day, "episode": episode, "folder": str(out.relative_to(root))}
        _write(root / "pilot.json", data)
    narrated = False
    if not dry_run:
        currents.keep_calls_in(out / "calls")
    try:
        kept_day = root / RUNNING / "activity"
        if continuing and (kept_day / "record.json").is_file():
            shutil.copytree(kept_day, out / "activity")
            record = json.loads((kept_day / "record.json").read_text(encoding="utf-8"))
        else:
            record = collect_day(date, out / "activity", strict=not dry_run)
            if not dry_run and (out / "activity").is_dir():
                partial = kept_day.with_name("activity-partial")
                shutil.copytree(out / "activity", partial, dirs_exist_ok=True)
                partial.rename(kept_day)
        reading = run_currents(record, date, out / "currents", dry_run)
        if not dry_run and not (out / "currents" / currents.HANDOFF_FILE).exists():
            _write(out / "currents" / currents.HANDOFF_FILE, reading)
        packet = json.loads((out / "currents" / "input.json").read_text(encoding="utf-8"))
        div = run_diviner(reading, packet, out / "diviner", wb, story, dry_run, perspective_mode=perspective_mode, **({"diagnostics_root": diagnostics_root} if diagnostics_root is not None else {}))
        check_path = out / "diviner" / "continuity-check-diviner.json"
        div_check = json.loads(check_path.read_text(encoding="utf-8")) if check_path.exists() else None
        ep_dir = out / "episode"
        caller = None if dry_run else narrator._default_ollama_caller("gemma4:26b", NUM_CTX, 0.8, False)
        result = narrator.run_episode(divination=div, source_label=str((out / "diviner").relative_to(config.REPO)), episode_num=episode,
                                      worldbuilding=wb, story_dir=story, out_dir=ep_dir, dry_run=dry_run,
                                      no_embed=dry_run, tired=bool(packet.get("late_night")), caller=caller,
                                      confirm_mode_change=confirm_mode_change, diviner_check=div_check, diagnostics_root=diagnostics_root,
                                      continuity_caller=None if dry_run else narrator._default_ollama_caller("gemma4:26b", NUM_CTX, 0.2, False))
        if dry_run:
            # A preview cannot fabricate the model's episode. Use an explicitly empty skeleton.
            _write(ep_dir / "episode.json", {"episode": episode, "perspective_mode": perspective_mode, "active_residents": result["active"],
                                             "residents": {resident: {} for resident in result["active"]}, "rounds": [], "continuity_checks": result["continuity_checks"],
                                             **{k: result[k] for k in ("time_of_day", "venus_visible", "sky_weather") if k in result}})
        elif not isinstance(result, dict) or result.get("episode") != episode:
            raise RuntimeError("Narrator did not complete the episode")
        narrated = not dry_run
        night_taken = [] if dry_run else result.get("taken_up") or []
        night_steps = [] if dry_run else result.get("writing_steps") or []
        caller = None if dry_run else chronicler._default_ollama_caller("gemma4:26b", NUM_CTX, 0.5, False)
        result = chronicler.run_chronicler(ep_dir=ep_dir, divination=div, worldbuilding=wb, story_dir=story,
                                           apply=True, dry_run=dry_run, no_embed=dry_run, caller=caller,
                                           confirm_mode_change=confirm_mode_change)
    except Exception as exc:
        applied = not dry_run and int(chronicler.load_ledger(story).get("last_episode", 0)) >= episode
        if _was_cut_off(exc) and not dry_run and not applied:
            print(f"The night of {day} was cut off; run the same command to continue it", file=sys.stderr)
        elif applied:
            if episode not in data["episodes"]:
                data["episodes"].append(episode)
            _night_over(root, data)
        elif narrated:
            # The episode itself ran; a chronicler stop is a hold. Keep the day and the folder
            # so the held episode can be reviewed and its chronicler finished, never rerun.
            data.setdefault("held", []).append({"day": day, "episode": episode, "folder": str(out.relative_to(root)), "error": str(exc)})
            _night_over(root, data)
        elif not dry_run:
            failed = _set_aside(out, "failed")
            data["days"].remove(day)
            data.setdefault("failed_attempts", []).append({"day": day, "folder": str(failed.relative_to(root)), "error": str(exc)})
            _night_over(root, data)
        raise
    if dry_run:
        print("Dry run: later prompts use empty placeholder handoffs; no episode was completed.")
    elif not isinstance(result, dict) or result.get("mode") != "applied" or not result.get("validation", {}).get("passed"):
        data.setdefault("held", []).append({"day": day, "episode": episode, "folder": str(out.relative_to(root)),
                                            "error": "Chronicler held the episode"})
        _night_over(root, data)
        raise RuntimeError("Chronicler held the episode; no further steps run")
    else:
        data["episodes"].append(episode)
        for item in result.get("contained_failures") or []:
            # A contained call dropped only its own changes; the dossier says what failed.
            data.setdefault("contained_failures", []).append({"day": day, "episode": episode, "folder": str(out.relative_to(root)),
                                                              **{k: item.get(k) for k in ("label", "dropped", "dossier")}})
            print(f"Contained failure in episode {episode}: {item.get('label')} (dropped {item.get('dropped')}; dossier {item.get('dossier')})")
        if night_taken:
            data.setdefault("taken_up", []).append({"day": day, "episode": episode, "count": len(night_taken),
                                                     "summary": tu.summary(night_taken)})
        if night_steps:   # if a step often has to be asked again, its prompt is wrong
            data.setdefault("writing_steps", []).append({"day": day, "episode": episode, "summary": venus_turn_writing.summary(night_steps)})
        _night_over(root, data)
        report(name, diagnostics_root=diagnostics_root)
        print(f"Taken up by the Narrator: {tu.summary(night_taken)}")
        if night_steps:
            print(f"Written in steps: {venus_turn_writing.summary(night_steps)}")
        print(f"Completed episode {episode} for {day}: {out}")
        if times := call_times.report(out / "calls"):
            (out / call_times.REPORT).write_text(times, encoding="utf-8")
            print(times.split("\n\n")[1])
        _print_look_for(episode, out)


def report(name: str, *, diagnostics_root: Path | None = None) -> None:
    root = _pilot(name)
    if not (root / "pilot.json").is_file():
        raise ValueError("Pilot does not exist")
    folder = Path(diagnostics_root or config.REPO / "private" / "diagnostics") / "continuity" / name
    episodes = {}
    for path in sorted(folder.glob("episode-*-*.json")):
        match = re.fullmatch(r"episode-(\d+)-(diviner|narrator)\.json", path.name)
        if match:
            try:
                value = json.loads(path.read_text(encoding="utf-8"))
                if not isinstance(value, dict):
                    raise ValueError("diagnostics must be an object")
            except (OSError, UnicodeError, ValueError):
                value = {"status": "unreadable", "count": 0}
            episodes.setdefault(int(match[1]), {})[match[2]] = value
    totals = {"diviner": 0, "narrator": 0}
    for number, checks in sorted(episodes.items()):
        for kind in totals:
            totals[kind] += checks.get(kind, {}).get("count", 0)
        mode = next(iter(checks.values())).get("mode", "unknown")
        print(f"Episode {number:03d} ({mode}): Diviner {checks.get('diviner', {}).get('count', 0)}, Narrator {checks.get('narrator', {}).get('count', 0)} candidates")
    print(f"Totals: Diviner {totals['diviner']}, Narrator {totals['narrator']} candidates ({len(episodes)} episodes)")
    for kind in ("diviner", "narrator"):
        completed = [c[kind] for c in episodes.values() if c.get(kind, {}).get("status") == "ok"]
        flags = sum(c.get("count", 0) for c in completed)
        rate = f"{flags / len(completed):.2f}" if completed else "n/a"
        print(f"  {kind.title()} rate: {rate} candidates per completed check ({len(completed)} completed)")
    for number, checks in sorted(episodes.items()):
        print(f"  Episode {number:03d} status: Diviner {checks.get('diviner', {}).get('status', 'missing')}, Narrator {checks.get('narrator', {}).get('status', 'missing')}")
        for kind, check in checks.items():
            modes = check.get("record_modes", [])
            print(f"    {kind.title()} checked record modes: " + (", ".join(f"{m.get('episode')}: {m.get('mode') or 'unknown'}" for m in modes) or "none"))
    _print_migration_reminder()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for cmd in ("new", "status", "report"):
        sub.add_parser(cmd).add_argument("name")
    p = sub.add_parser("run")
    p.add_argument("name")
    p.add_argument("--day", required=True)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--confirm-mode-change", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command == "run":
            run(args.name, args.day, args.dry_run, confirm_mode_change=args.confirm_mode_change)
        elif args.command == "new":
            new(args.name)
        elif args.command == "report":
            report(args.name)
        else:
            status(args.name)
    except (Exception, SystemExit) as exc:
        print(f"Pilot stopped: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    with currents.resumable():
        sys.exit(main())

