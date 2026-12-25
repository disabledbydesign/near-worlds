"""Private, observational continuity checks; never revise story material."""
from __future__ import annotations
import json
import time
from pathlib import Path
import config
import venus_context as context
import venus_currents as currents
import venus_reach


def _text(value):
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return "\n".join(_text(v) for v in value.values())
    if isinstance(value, list):
        return "\n".join(_text(v) for v in value)
    return ""


def _contains(haystack, needle):
    return bool(needle and " ".join(needle.split()) in " ".join(_text(haystack).split()))


def diagnostic_path(story_dir, episode, kind, diagnostics_root=None):
    story = Path(story_dir)
    name = story.parent.parent.name if story.parent.name == "world" else story.parent.name
    # Only a basename goes into the diagnostics path, never an absolute source path.
    return Path(diagnostics_root or config.REPO / "private" / "diagnostics") / "continuity" / name / f"episode-{episode:03d}-{kind}.json"


def schema(kind, residents):
    fields = (["draft_passage", "record_entry", "reason"] if kind == "diviner" else
              ["round", "resident", "outcome_passage", "established", "reason"])
    props = {k: {"type": "string"} for k in fields}
    if kind == "narrator":
        props["round"] = {"type": "integer", "minimum": 1}
        props["resident"] = {"type": "string", "enum": list(residents) + ["world"]}
    return {"type": "object", "properties": {"candidates": {"type": "array", "items": {
        "type": "object", "properties": props, "required": fields}}}, "required": ["candidates"]}


def run_check(kind, *, worldbuilding, story_dir, episode, mode, out_dir, caller, record=None,
              draft=None, rounds=None, residents=(), skip_reason=None, dry_run=False, diagnostics_root=None, record_modes=None):
    policy = config.continuity_settings()[kind + "_conflict_policy"]
    system = context.assemble_context("continuity_check." + kind, worldbuilding=worldbuilding,
                                      story_dir=story_dir, perspective_mode=mode)
    payload = (render_diviner_input(record, draft, places=context.load_places(worldbuilding))
               if kind == "diviner" else render_narrator_input(rounds))
    messages = [{"role": "system", "content": system.verbatim.strip()}, {"role": "user", "content": payload}]
    summary = {"mode": mode, "policy": policy, "status": "dry_run" if dry_run else "skipped" if skip_reason else "ok", "candidates": [], "count": 0}
    summary["record_modes"] = record_modes if record_modes is not None else []
    if policy == "reconsider":
        summary["policy_note"] = "reconsider is not built; behaving as log_only"
    if skip_reason:
        summary["reason"] = skip_reason
    if out_dir:
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        stem = "continuity-check-" + kind
        (out_dir / (stem + "-input.txt")).write_text(currents.model_input_text(messages), encoding="utf-8")
    if not dry_run and not skip_reason:
        started = time.monotonic()
        reply_text = ""
        try:
            result = caller("continuity_check." + kind, messages, schema(kind, residents))
            parsed = result.get("parsed")
            raw = (result.get("raw") or {}).get("message", {}).get("content")
            reply_text = raw if isinstance(raw, str) else json.dumps(parsed, ensure_ascii=False, indent=1)
            fields = schema(kind, residents)["properties"]["candidates"]["items"]["required"]
            if not isinstance(parsed, dict) or not isinstance(parsed.get("candidates"), list):
                raise ValueError("invalid reply")
            for candidate in parsed["candidates"]:
                if not isinstance(candidate, dict) or any(k not in candidate for k in fields):
                    raise ValueError("invalid candidate")
                if any(not isinstance(candidate[k], str) for k in fields if k != "round"):
                    raise ValueError("invalid candidate")
                if kind == "narrator" and (type(candidate["round"]) is not int or candidate["round"] < 1 or candidate["resident"] not in list(residents) + ["world"]):
                    raise ValueError("invalid candidate")
            for candidate in parsed["candidates"]:
                c = dict(candidate)
                if kind == "diviner":
                    c["quote_found"] = _contains(draft, c["draft_passage"]) and _contains(record, c["record_entry"])
                else:
                    rd = next ( (r for r in rounds or [] if r["round"] == c["round"]), None)
                    who = c["resident"]
                    outcomes = [] if rd is None else ([o for o in rd["outcomes"] if o.get("resident") == who] if who != "world" else [rd["outcomes"], rd["room_events"]])
                    established = [] if rd is None else [rd["scene_world_entries"], (rd["established_by_resident"].get(who) if who != "world" else None)]
                    c["quote_found"] = _contains(outcomes, c["outcome_passage"]) and _contains(established, c["established"])
                summary["candidates"].append(c)
            summary["count"] = len(summary["candidates"])
        except Exception as exc:
            if currents.was_cut_off(exc):
                raise  # going on would only send the next call after this one
            summary["status"] = "error"
            summary["reason"] = "Check failed or returned invalid data (" + type(exc).__name__ + ")"
        seconds = round(time.monotonic() - started, 3)
        if out_dir:
            (out_dir / (stem + "-reply.txt")).write_text(reply_text, encoding="utf-8")
            (out_dir / (stem + "-timing.json")).write_text(json.dumps({"seconds": seconds}) + "\n", encoding="utf-8")
    if out_dir:
        path = (out_dir / (stem + ".json") if dry_run else
                diagnostic_path(story_dir, episode, kind, diagnostics_root))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        if not dry_run:
            (out_dir / (stem + ".json")).write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return summary


def _labels():
    return context.load_block_text()["continuity_check"]


def render_diviner_input(record, draft, *, places=None):
    """The check's user message: the full world record, then the draft's happenings."""
    t = _labels()
    # The full record already carries its own "Where the story stands" heading.
    lines = [(record or "").strip() or t["none"], "", t["draft_heading"]]
    for h in draft or []:
        lines += ["", t["happening"].format(name=h.get("name", ""), where=h.get("where", ""))]
        if h.get("what_begins"):
            lines.append(t["what_begins"].format(text=_text(h["what_begins"])))
        if h.get("what_it_leaves_open"):
            lines.append(t["leaves_open"].format(text=_text(h["what_it_leaves_open"])))
        senses = h.get("how_it_can_be_sensed") or []
        if places is not None:
            senses = venus_reach.expand_sensing(senses, places, vantage=context.load_block_text()["reach_vantage"])
        for sense in senses:
            if not isinstance(sense, dict):
                continue
            lines.append(t["sensed"].format(place=sense.get("from", ""), text=_text(sense.get("what", ""))))
            if sense.get("edge"):
                lines.append(t["sensed_edge"].format(place=sense.get("from", ""), text=_text(sense["edge"])))
    if not draft:
        lines += ["", t["none"]]
    return "\n".join(lines)


def _bullets(items, none):
    items = [_text(i).strip() for i in items or [] if _text(i).strip()]
    return ["- " + i for i in items] if items else ["- " + none]


def render_narrator_input(rounds):
    """The check's user message: per round, the scene's world entries, each resident's established records,
    their resolved outcomes, the room events and (multinatural) the continuing views."""
    t = _labels()
    lines = []
    for r in rounds or []:
        lines += ["", t["round_heading"].format(round=r["round"]), "", t["scene"], (r.get("scene_world_entries") or "").strip() or t["none"]]
        residents = list(dict.fromkeys(list(r.get("established_by_resident") or {}) + [o.get("resident") for o in r.get("outcomes") or [] if o.get("resident")]))
        for rid in residents:
            est = (r.get("established_by_resident") or {}).get(rid) or {}
            if not isinstance(est, dict):
                est = {"memories": est if isinstance(est, list) else [est]}
            lines += ["", t["resident_heading"].format(resident=rid), t["established"]]
            for key in ("memories", "knowledge", "views"):
                lines.append("- " + t["established_" + key])
                lines += ["  " + b for b in _bullets(est.get(key), t["none"])]
            lines.append(t["outcome"])
            lines += _bullets([o.get("outcome") for o in r.get("outcomes") or [] if o.get("resident") == rid], t["none"])
        lines += ["", t["room_events"]]
        lines += _bullets([t["room_event"].format(place=e.get("place", ""), event=e.get("event", "")) for e in r.get("room_events") or []], t["none"])
        if "resident_happening_views" in r:
            lines += ["", t["views"]]
            views = r.get("resident_happening_views") or []
            if isinstance(views, dict):
                views = list(views.values())
            lines += _bullets([t["view"].format(resident=v.get("resident", ""), happening=v.get("happening", ""), experience=v.get("experience") or "") for v in views], t["none"])
    return "\n".join(lines).strip() or t["no_rounds"]


def narrator_rounds(rounds, mode):
    return [{"round": r["round"], "scene_world_entries": (r.get("scene_world_entries") or {}).get("text", ""),
             "established_by_resident": r.get("established_by_resident", {}),
             "outcomes": (r.get("resolved") or {}).get("outcomes", []),
             "room_events": (r.get("resolved") or {}).get("room_events", []),
             **({"resident_happening_views": r.get("resident_happening_views", [])} if mode == "multinatural" else {})}
            for r in rounds]
