"""Step 1 of the episode pipeline: collect what happened on this computer, briefly.

    python tools/venus_activity.py --days 7      # look back 7 days
    python tools/venus_activity.py               # since the last --advance run (or 24 hours)
    python tools/venus_activity.py --advance     # also move the watermark to now

Reads, without changing anything, a short account of each piece of work:
  - each AI work session (Claude Code, Codex, Antigravity): its title, the owner's
    opening request and the assistant's final reply in the window, each capped
  - Claude Code memory files that changed in the window
  - git commits in the configured roots: message and files changed
  - Controlled Drift (SQLite on the remote server): tasks done, created or changed in the window (name,
    status, project), plus goals, strategies, projects and the current focus period

Every item keeps a reference to where it came from, so the full detail can be found.
Writes a private record (record.json) and a readable report (report.md) to the output
folder in config (default private/venus-activity/, which git ignores).

Hard rules, not configurable: anything whose path contains "excluded_folder" is skipped, and
common secret patterns are redacted from all text.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sqlite3
import subprocess
import sys
import tomllib
from pathlib import Path
from urllib.parse import unquote

REPO = Path(__file__).resolve().parent.parent
SCHEMA = 2

DEFAULTS = {
    "output": "private/venus-activity",
    "claude_projects": "~/.claude/projects",
    "codex_home": "~/.codex",
    "antigravity_summaries": "~/.gemini/antigravity/conversation_summaries.db",
    "controlled_drift": "",
    "controlled_drift_backend": "",  # "" = whatever Drift itself is set to; "anytype" reads the frozen copy on purpose
    "git_roots": [],
    "skip_dir_names": [".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build"],
    "exclude_paths": [],
    "max_message_chars": 2000,
    "max_memory_chars": 6000,
    "handle": "the person at the keyboard",  # what models call the user; set your own in config.local.toml
}

SECRET_PATTERNS = [
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.DOTALL),
    re.compile(r"\b(sk|rk|pk)-[A-Za-z0-9_\-]{20,}"),
    re.compile(r"\b(ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}|\bgithub_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b"),
    re.compile(r"\bxox[abprs]-[A-Za-z0-9\-]{10,}"),
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-]{20,}"),
    re.compile(r"(?i)\b(api[_-]?key|access[_-]?token|secret|password|passwd)\b(\s*[:=]\s*)[\"']?[^\s\"']{8,}"),
]


# ---------- settings and shared rules ----------

def load_settings(repo: Path = REPO) -> dict:
    settings = dict(DEFAULTS)
    for name in ("config.toml", "config.local.toml"):
        path = repo / name
        if path.exists():
            with path.open("rb") as file:
                settings.update(tomllib.load(file).get("venus", {}))
    return settings


def expand(path: str) -> Path:
    return Path(os.path.expandvars(os.path.expanduser(path)))


def is_excluded_folder(path) -> bool:
    return "excluded_folder" in str(path).lower()


class Rules:
    """Exclusion checks and redaction shared by every source; counts what they caught."""

    def __init__(self, exclude_paths):
        self.exclude = [p.lower().replace("\\", "/") for p in exclude_paths if p]
        self.skipped = {"excluded_folder": 0, "excluded_path": 0}
        self.redactions = 0

    def blocked(self, path) -> str | None:
        text = str(path).replace("\\", "/").lower()
        if is_excluded_folder(text):
            self.skipped["excluded_folder"] += 1
            return "excluded_folder"
        if any(e in text for e in self.exclude):
            self.skipped["excluded_path"] += 1
            return "excluded_path"
        return None

    def redact(self, text: str) -> str:
        for pattern in SECRET_PATTERNS:
            text, n = pattern.subn("[redacted]", text)
            self.redactions += n
        return text


def parse_time(value) -> dt.datetime | None:
    if not value:
        return None
    text = re.sub(r"(\.\d{6})\d+", r"\1", str(value).strip().replace("Z", "+00:00"))
    try:
        t = dt.datetime.fromisoformat(text)
    except ValueError:
        return None
    return (t if t.tzinfo else t.astimezone()).astimezone()


def stamp(t: dt.datetime) -> str:
    return t.isoformat(timespec="seconds")


def thread_label(path: str) -> str:
    home, text = str(Path.home()), str(path)
    return "~" + text[len(home):] if text.lower().startswith(home.lower()) else text


def cap(text: str, limit: int) -> str:
    text = text.strip()
    return text if len(text) <= limit else text[:limit].rstrip() + " [...]"


def modified(path: Path) -> dt.datetime:
    return dt.datetime.fromtimestamp(path.stat().st_mtime).astimezone()


def add_skip(report: dict, reason: str):
    report["skipped"][reason] = report["skipped"].get(reason, 0) + 1


# ---------- AI sessions ----------

INJECTED = re.compile(r"<(system-reminder|environment_context|user_instructions|INSTRUCTIONS)>.*?</\1>", re.DOTALL)
SKIP_USER_PREFIXES = ("<", "# AGENTS.md instructions", "Caveat:", "[Request interrupted")
AUTOMATED_PREFIXES = ("<relay", "<wake", "<task-notification")
AUTOMATED_ENTRYPOINTS = ("sdk-cli", "sdk-ts", "sdk-py")


def clean_user_text(text: str) -> str:
    text = INJECTED.sub("", text).strip()
    return "" if text.startswith(SKIP_USER_PREFIXES) else text


def session_item(source, thread, title, messages, ref, settings, rules: Rules, automated=False, meta=None):
    """One item per session: its title, first owner request and last assistant reply in the window.
    Automated sessions (started by another agent or a script, not typed by the owner) are marked."""
    owner = [m for m in messages if m[1] == "owner"]
    assistant = [m for m in messages if m[1] == "assistant"]
    limit = int(settings["max_message_chars"])
    parts = ["Run by: a helper agent sent the task by another agent or a script; nobody typed in this session"] if automated else []
    if title:
        parts.append(f"Title: {title}")
    if owner:
        parts.append(f"Opening request: {cap(owner[0][2], limit)}")
    if assistant:
        parts.append(f"Final reply: {cap(assistant[-1][2], limit)}")
    return {"source": source, "thread": thread_label(thread), "kind": "work_session",
            "time": stamp(messages[-1][0]), "ref": ref, "text": rules.redact("\n\n".join(parts)),
            "meta": {"title": title, "automated": automated, "started": stamp(messages[0][0]), "owner_messages": len(owner),
                     "assistant_messages": len(assistant), **(meta or {})}}


def collect_claude(settings, since, until, rules: Rules, items: list) -> dict:
    root = expand(settings["claude_projects"])
    report = {"sessions": 0, "memory_files": 0, "skipped": {}}
    if not root.is_dir():
        raise FileNotFoundError(f"folder not found: {root}")
    project_cwd = {}
    for file in sorted(root.glob("*/*.jsonl")):  # top level only: subagent transcripts sit deeper
        if modified(file) < since:
            continue
        messages, cwd, title, automated = [], None, None, False
        for line in file.open(encoding="utf-8", errors="replace"):
            try:
                d = json.loads(line)
            except ValueError:
                continue
            cwd = cwd or d.get("cwd")
            automated = automated or d.get("entrypoint") in AUTOMATED_ENTRYPOINTS
            raw = (d.get("message") or {}).get("content") if d.get("type") == "user" else None
            automated = automated or (isinstance(raw, str) and raw.startswith(AUTOMATED_PREFIXES))
            if d.get("type") == "custom-title":
                title = d.get("customTitle") or title
            if d.get("type") not in ("user", "assistant") or d.get("isSidechain") or d.get("isMeta"):
                continue
            t = parse_time(d.get("timestamp"))
            if not t or not since <= t < until:
                continue
            content = (d.get("message") or {}).get("content")
            if d["type"] == "user":
                if not isinstance(content, str):
                    continue  # lists here are tool results
                text, who = clean_user_text(content), "owner"
            else:
                text = "\n".join(b.get("text", "") for b in content or [] if isinstance(b, dict) and b.get("type") == "text").strip()
                who = "assistant"
            if text:
                messages.append((t, who, text))
        if cwd:
            project_cwd.setdefault(file.parent, cwd)
        if not messages:
            continue
        reason = rules.blocked(cwd or file)
        if reason:
            add_skip(report, reason)
            continue
        items.append(session_item("claude_code", cwd or "?", title, messages, file.name, settings, rules, automated))
        report["sessions"] += 1

    for memory in sorted(root.glob("*/memory/*.md")):
        t = modified(memory)
        if not since <= t < until:
            continue
        project = project_cwd.get(memory.parent.parent) or memory.parent.parent.name
        reason = rules.blocked(project) or rules.blocked(memory)
        if reason:
            add_skip(report, reason)
            continue
        text = memory.read_text(encoding="utf-8", errors="replace")
        items.append({"source": "claude_memory", "thread": thread_label(project), "kind": "memory_file",
                      "time": stamp(t), "ref": f"{memory.parent.parent.name}/memory/{memory.name}",
                      "text": rules.redact(cap(text, int(settings["max_memory_chars"]))),
                      "meta": {"file": memory.name, "chars": len(text)}})
        report["memory_files"] += 1
    return report


def collect_codex(settings, since, until, rules: Rules, items: list) -> dict:
    home = expand(settings["codex_home"])
    report = {"sessions": 0, "skipped": {}}
    if not (home / "sessions").is_dir():
        raise FileNotFoundError(f"folder not found: {home / 'sessions'}")
    titles = {}
    index = home / "session_index.jsonl"
    if index.exists():
        for line in index.open(encoding="utf-8", errors="replace"):
            try:
                row = json.loads(line)
                titles[row["id"]] = row.get("thread_name")
            except (ValueError, KeyError):
                continue
    files = sorted(home.glob("sessions/*/*/*/*.jsonl")) + sorted(home.glob("archived_sessions/*.jsonl"))
    for file in files:
        if modified(file) < since:
            continue
        lines = file.open(encoding="utf-8", errors="replace")
        try:
            meta = json.loads(next(lines)).get("payload", {})
        except (StopIteration, ValueError):
            continue
        if not isinstance(meta.get("source"), str):  # subagents and automatic reviewers
            add_skip(report, "subagent_or_reviewer")
            continue
        messages = []
        for line in lines:
            try:
                d = json.loads(line)
            except ValueError:
                continue
            p = d.get("payload", {})
            if p.get("type") != "message" or p.get("role") not in ("user", "assistant"):
                continue
            t = parse_time(d.get("timestamp"))
            if not t or not since <= t < until:
                continue
            text = "\n".join(c.get("text", "") for c in p.get("content", []) if isinstance(c, dict)).strip()
            who = "assistant"
            if p["role"] == "user":
                text, who = clean_user_text(text), "owner"
            if text:
                messages.append((t, who, text))
        if not messages:
            continue
        cwd = meta.get("cwd") or ""
        reason = rules.blocked(cwd or file)
        if reason:
            add_skip(report, reason)
            continue
        items.append(session_item("codex", cwd or "?", titles.get(meta.get("id")), messages, file.name,
                                  settings, rules, meta.get("source") == "exec", {"mode": meta.get("source")}))
        report["sessions"] += 1
    return report


def collect_antigravity(settings, since, until, rules: Rules, items: list) -> dict:
    db = expand(settings["antigravity_summaries"])
    report = {"conversations": 0, "skipped": {}}
    if not db.exists():
        raise FileNotFoundError(f"file not found: {db}")
    con = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True)
    try:
        rows = con.execute("select conversation_id, title, preview, step_count, last_modified_time, workspace_uris "
                           "from conversation_summaries").fetchall()
    finally:
        con.close()
    for cid, title, preview, steps, changed, uris in rows:
        t = parse_time(changed)
        if not t or not since <= t < until:
            continue
        try:
            workspaces = [unquote(u).removeprefix("file:///") for u in json.loads(uris or "[]")]
        except ValueError:
            workspaces = []
        thread = workspaces[0] if workspaces else "?"
        reason = next(filter(None, (rules.blocked(w) for w in workspaces or [cid])), None)
        if reason:
            add_skip(report, reason)
            continue
        text = "\n\n".join(x for x in (f"Title: {title}" if title else "", f"Preview: {preview}" if preview else "") if x)
        items.append({"source": "antigravity", "thread": thread_label(thread), "kind": "work_session",
                      "time": stamp(t), "ref": cid, "text": rules.redact(text),
                      "meta": {"title": title, "steps": steps}})
        report["conversations"] += 1
    return report


# ---------- git ----------

def find_repos(roots, skip_names, depth=3):
    repos = []
    for root in map(expand, roots):
        if (root / ".git").exists():
            repos.append(root)
            continue
        for dirpath, dirnames, _ in os.walk(root):
            here = Path(dirpath)
            if len(here.relative_to(root).parts) >= depth:
                dirnames[:] = []
            if ".git" in dirnames:
                repos.append(here)
            dirnames[:] = [d for d in dirnames if d not in skip_names and not is_excluded_folder(d)]
    return sorted(set(repos))


def collect_git(settings, since, until, rules: Rules, items: list) -> dict:
    report = {"repos": 0, "commits": 0, "skipped": {}}
    fmt = "%x1e%H%x1f%aI%x1f%s%x1f%b%x1f"
    for repo in find_repos(settings["git_roots"], set(settings["skip_dir_names"])):
        reason = rules.blocked(repo)
        if reason:
            add_skip(report, reason)
            continue
        report["repos"] += 1
        out = subprocess.run(["git", "-C", str(repo), "log", "--all", "--no-merges", "--numstat",
                              f"--since={since.isoformat()}", f"--until={until.isoformat()}", f"--format={fmt}"],
                             capture_output=True, text=True, encoding="utf-8", errors="replace")
        if out.returncode:
            raise RuntimeError(f"git log failed in {repo}: {out.stderr.strip()[:200]}")
        for record in out.stdout.split("\x1e")[1:]:
            sha, when, subject, body, stats = record.split("\x1f", 4)
            files = []
            for row in stats.strip().splitlines():
                added, removed, name = (row.split("\t", 2) + ["", ""])[:3]
                if not is_excluded_folder(name):
                    files.append({"path": name, "added": added, "removed": removed})
            items.append({"source": "git", "thread": thread_label(repo), "kind": "commit",
                          "time": stamp(parse_time(when)), "ref": f"{repo.name}@{sha[:10]}",
                          "text": rules.redact((subject + "\n\n" + body).strip()), "meta": {"files": files}})
            report["commits"] += 1
    return report


# ---------- Controlled Drift ----------

def collect_controlled_drift(settings, since, until, rules: Rules, items: list, standing: dict) -> dict:
    cd = expand(settings["controlled_drift"])
    python = cd / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    reader = REPO / "tools" / "venus_cd_reader.py"
    command = [str(python), str(reader), "--cd-repo", str(cd), "--since", since.isoformat(), "--until", until.isoformat()]
    if settings.get("controlled_drift_backend"):
        command += ["--backend", settings["controlled_drift_backend"]]
    out = subprocess.run(command,
                         capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    if out.returncode:
        raise RuntimeError((out.stderr.strip().splitlines() or ["reader failed"])[-1][:300])
    data = json.loads(out.stdout)
    kinds = {}
    for task in data["tasks"]:
        kind = ("task_done" if task["status"] == "Done"
                else "task_created" if task["created_in_window"] else "task_changed")
        kinds[kind] = kinds.get(kind, 0) + 1
        items.append({"source": "controlled_drift", "thread": ", ".join(task["projects"]) or "(no project)",
                      "kind": kind, "time": task["last_modified"], "ref": task["id"],
                      "text": rules.redact(f"{task['name']} ({task['status']})"),
                      "meta": {"status": task["status"], "projects": task["projects"]}})
    for key, rows in data["standing"].items():
        standing[key] = [{k: rules.redact(v) if isinstance(v, str) else v for k, v in row.items()} for row in rows]
    if data.get("tasks_total") and not data.get("tasks_with_change_dates"):
        # Without change dates "no tasks in the window" is not a finding, and a Quiet report would be false.
        raise RuntimeError(f"Drift's store returned {data['tasks_total']} tasks but none with a change date, so "
                           "task activity cannot be read (the remote server does not expose modified_at/created_at yet)")
    return {"tasks": kinds, "objects_in_space": data["object_count"],
            "standing": {k: len(v) for k, v in data["standing"].items()}}


# ---------- run ----------

def window(args, state_path: Path, now: dt.datetime):
    if args.days is not None:
        return now - dt.timedelta(days=args.days), f"last {args.days:g} days"
    if state_path.exists():
        return parse_time(json.loads(state_path.read_text(encoding="utf-8"))["until"]), "since last advanced run"
    return now - dt.timedelta(days=1), "first run: last 24 hours"


def collect(settings, since, until):
    rules = Rules(settings["exclude_paths"])
    items, standing, sources = [], {}, {}
    plan = [
        ("claude_code", settings["claude_projects"], lambda: collect_claude(settings, since, until, rules, items)),
        ("codex", settings["codex_home"], lambda: collect_codex(settings, since, until, rules, items)),
        ("antigravity", settings["antigravity_summaries"], lambda: collect_antigravity(settings, since, until, rules, items)),
        ("git", settings["git_roots"], lambda: collect_git(settings, since, until, rules, items)),
        ("controlled_drift", settings["controlled_drift"], lambda: collect_controlled_drift(settings, since, until, rules, items, standing)),
    ]
    for name, configured, run in plan:
        if not configured:
            sources[name] = {"status": "not_configured"}
            continue
        before = len(items)
        try:
            sources[name] = {"status": "ok", **run()}
        except Exception as exc:
            del items[before:]  # a failed source contributes nothing partial
            sources[name] = {"status": "failed", "error": f"{type(exc).__name__}: {exc}"}
    items.sort(key=lambda i: i["time"])
    failed = [n for n, s in sources.items() if s["status"] == "failed"]
    status = "incomplete" if failed else ("activity" if items else "quiet")
    return {"schema": SCHEMA, "status": status, "window": {"since": stamp(since), "until": stamp(until)},
            "sources": sources, "exclusions": {**rules.skipped, "secrets_redacted": rules.redactions},
            "items": items, "standing_context": standing}


STATUS_TEXT = {
    "activity": "Activity found.",
    "quiet": "Quiet: every configured source was checked and nothing happened in this window. This is a valid result.",
    "incomplete": "Incomplete: at least one source could not be read, so a quiet result here cannot be trusted.",
}


def headline(item) -> str:
    if item["kind"] == "work_session":
        parts = dict(p.split(": ", 1) for p in item["text"].split("\n\n") if ": " in p)
        text = (item["meta"].get("title") or parts.get("Opening request") or parts.get("Final reply")
                or parts.get("Preview") or "").strip()
        first = text.splitlines()[0][:120] if text else "(empty)"
        return ("[automated] " if item["meta"].get("automated") else "") + first
    if item["kind"] == "memory_file":
        return f"memory changed: {item['meta']['file']}"
    return (item["text"].strip().splitlines() or [""])[0][:120]


def render_report(record) -> str:
    items = record["items"]
    total = sum(len(i["text"]) for i in items)
    w = record["window"]
    lines = ["# Venus activity: step 1 record", "",
             f"**Window:** {w['since'][:16]} to {w['until'][:16]} ({w.get('basis', '')})",
             f"**Status:** {STATUS_TEXT[record['status']]}",
             f"**Size:** {len(items)} items, {total:,} characters", "",
             "## Sources", "", "| Source | Status | What it read |", "|---|---|---|"]
    for name, s in record["sources"].items():
        detail = "; ".join(f"{k}: {v}" for k, v in s.items() if k != "status" and v != {})
        lines.append(f"| {name} | {s['status']} | {detail} |")
    lines += ["", "**Exclusions:** " + ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in record["exclusions"].items()), "",
              "## Day by day", "",
              "One row per item. Check it against what you remember doing.", ""]
    day = None
    for item in items:
        if item["time"][:10] != day:
            day = item["time"][:10]
            lines += ["", f"### {day}", "", "| Time | Source | Where | What |", "|---|---|---|---|"]
        where = item["thread"].replace("|", "/")
        lines.append(f"| {item['time'][11:16]} | {item['source']} | {where} | {headline(item).replace('|', '/')} |")
    if record["standing_context"]:
        lines += ["", "## Standing context (Controlled Drift)", ""]
        lines += [f"- {k}: {len(v)}" for k, v in record["standing_context"].items()]
    lines += ["", "Full text of every item is in record.json beside this report."]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--days", type=float, help="look back this many days instead of since the last run")
    parser.add_argument("--advance", action="store_true", help="record this window's end as the next run's start")
    parser.add_argument("--output", type=Path, help="override the output folder")
    parser.add_argument("--snapshot", action="store_true", help="keep a timestamped copy instead of refreshing today's folder in place")
    args = parser.parse_args(argv)

    settings = load_settings()
    out_root = args.output or (REPO / settings["output"])
    state_path = out_root / "state.json"
    now = dt.datetime.now().astimezone()
    since, basis = window(args, state_path, now)

    record = collect(settings, since, now)
    record["window"]["basis"] = basis
    run_name = now.strftime("%Y%m%d-%H%M%S") if args.snapshot else now.strftime("%Y-%m-%d")
    run_dir = out_root / run_name
    run_dir.mkdir(parents=True, exist_ok=not args.snapshot)
    (run_dir / "record.json").write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
    (run_dir / "report.md").write_text(render_report(record), encoding="utf-8")
    if args.advance and record["status"] != "incomplete":
        state_path.write_text(json.dumps({"until": record["window"]["until"]}), encoding="utf-8")

    size = sum(len(i["text"]) for i in record["items"])
    print(f"{record['status']}: {len(record['items'])} items, {size:,} characters -> {run_dir}")
    for name, s in record["sources"].items():
        print(f"  {name:17} {s['status']}" + (f"  {s['error']}" if s["status"] == "failed" else ""))
    return 1 if record["status"] == "incomplete" else 0


if __name__ == "__main__":
    sys.exit(main())
