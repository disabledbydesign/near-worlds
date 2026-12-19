"""Read Controlled Drift's data for tools/venus_activity.py. Read-only.

Runs under Controlled Drift's own Python environment and uses its own reader. Since 2026-12-16
Drift's live store is SQLite on the remote server, reached through Drift's server (store.json backend
"remote"); this script never opens the database file, never sees a key and only reads. It
refuses to run if the store setting says Anytype, because Anytype is now a frozen copy and
would quietly feed old tasks into the episodes, unless `--backend anytype` asks for the frozen
copy on purpose (pilots of days before 2026-12-16 11:19 use it; Drift's own setting is not
changed). Prints JSON:
tasks changed in the window, plus goals, strategies, projects and the current focus
period as standing context.
"""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path

PROJECT_CONTEXT_CHARS = 1500


def use_utf8_output():
    """Write UTF-8 whatever the console code page is. Piped on Windows, stdout defaults to cp1252,
    which cannot write characters such as the arrow and would stop the run; the caller
    (tools/venus_activity.py) reads this script's output as UTF-8."""
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")


def when(value):
    if not value:
        return None
    t = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    return (t if t.tzinfo else t.astimezone()).astimezone()


def values(obj):
    out = {}
    for p in obj.get("properties", []):
        fmt, key = p.get("format"), p.get("key")
        if fmt == "text":
            out[key] = p.get("text")
        elif fmt == "select":
            out[key] = (p.get("select") or {}).get("name")
        elif fmt == "multi_select":
            out[key] = [t.get("name") for t in p.get("multi_select") or []]
        elif fmt == "date":
            out[key] = p.get("date")
        elif fmt in ("checkbox", "number"):
            out[key] = p.get(fmt)
        elif fmt == "objects":
            out[key] = p.get("objects") or []
    return out


def main():
    use_utf8_output()
    parser = argparse.ArgumentParser()
    parser.add_argument("--cd-repo", required=True)
    parser.add_argument("--since", required=True)
    parser.add_argument("--until", required=True)
    parser.add_argument("--backend", choices=["anytype"], help="read the frozen Anytype copy on purpose")
    args = parser.parse_args()
    sys.path.insert(0, str(Path(args.cd_repo) / "scripts"))
    import os
    import cd_paths
    if args.backend:
        os.environ["CD_STORAGE_BACKEND"] = args.backend   # this process only
    backend = cd_paths.backend_name()
    if backend not in ("remote", "sqlite") and args.backend != "anytype":
        raise SystemExit(f"Controlled Drift's store setting is {backend!r}; its live data is on the remote server "
                         "(backend 'remote'). Not reading the frozen Anytype copy.")
    from gsdo_anytype import fetch_all_objects, get_space_id

    since, until = when(args.since), when(args.until)
    objects = [o for o in fetch_all_objects(get_space_id()) if not o.get("archived")]
    names = {o["id"]: o.get("name") or "" for o in objects}
    kind = lambda o: (o.get("type") or {}).get("name")
    ref = lambda ids: [names[i] for i in ids if i in names]

    tasks = []
    tasks_total = tasks_dated = 0
    for o in objects:
        if kind(o) != "Task":
            continue
        v = values(o)
        tasks_total += 1
        tasks_dated += bool(v.get("last_modified_date"))
        changed = when(v.get("last_modified_date"))
        if not changed or not since <= changed < until:
            continue
        created = when(v.get("created_date"))
        tasks.append({"id": o["id"], "name": o.get("name") or "", "status": v.get("gsdo_task_status"),
                      "context": v.get("gsdo_context"), "snippet": o.get("snippet"),
                      "projects": ref(v.get("linked_projects", [])),
                      "last_modified": changed.isoformat(timespec="seconds"),
                      "created_in_window": bool(created and since <= created < until)})

    standing = {"goals": [], "strategies": [], "projects": [], "focus_period": []}
    now = until
    for o in objects:
        v, k = values(o), kind(o)
        if k == "Goal":
            standing["goals"].append({"name": o.get("name"), "status": v.get("gsdo_goal_status"),
                                      "engagement": v.get("goal_engagement"), "horizon": v.get("gsdo_horizon"),
                                      "reaching_for": v.get("gsdo_reaching_for_(text)"), "context": v.get("gsdo_context"),
                                      "barriers": v.get("gsdo_barriers"), "resolution": v.get("resolution_condition")})
        elif k == "Strategy":
            standing["strategies"].append({"name": o.get("name"), "status": v.get("gsdo_strategy_status"),
                                           "what_for": v.get("gsdo_what_for"), "context": v.get("gsdo_context")})
        elif k == "Project":
            standing["projects"].append({"name": o.get("name"), "engagement": v.get("engagement"),
                                         "goals": ref(v.get("gsdo_goal_link", [])),
                                         "parent": ref(v.get("gsdo_parent_project", [])),
                                         "context": (v.get("gsdo_context") or "")[:PROJECT_CONTEXT_CHARS]})
        elif k == "Focus Period":
            start, end = when(v.get("period_start")), when(v.get("period_end"))
            if start and end and start <= now <= end:
                standing["focus_period"].append({"name": o.get("name"), "intent": v.get("intent"),
                                                 "foreground_projects": ref(v.get("foreground_projects", []))})

    json.dump({"object_count": len(objects), "tasks": tasks, "standing": standing,
               "tasks_total": tasks_total, "tasks_with_change_dates": tasks_dated}, sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    main()
