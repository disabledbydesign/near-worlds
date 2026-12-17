"""Synthetic tests for tools/venus_activity.py. Nothing here reads real activity."""
import datetime as dt
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_activity as va  # noqa: E402

NOW = dt.datetime.now().astimezone()
SINCE = NOW - dt.timedelta(days=1)
UNTIL = NOW + dt.timedelta(minutes=5)


def iso(t):
    return t.astimezone(dt.timezone.utc).isoformat().replace("+00:00", "Z")


def settings(**over):
    s = dict(va.DEFAULTS)
    s.update({"claude_projects": "", "codex_home": "", "antigravity_summaries": ""})
    s.update(over)
    return s


def write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")


def claude_rows(cwd, when=NOW):
    return [
        {"type": "custom-title", "customTitle": "Tidy the essay"},
        {"type": "user", "cwd": cwd, "timestamp": iso(when - dt.timedelta(days=3)), "uuid": "u0",
         "message": {"content": "too old"}},
        {"type": "user", "cwd": cwd, "timestamp": iso(when), "uuid": "u1",
         "message": {"content": "<system-reminder>injected</system-reminder>Please tidy the draft"}},
        {"type": "user", "cwd": cwd, "timestamp": iso(when), "uuid": "u2",
         "message": {"content": [{"type": "tool_result", "content": "tool output"}]}},
        {"type": "assistant", "cwd": cwd, "timestamp": iso(when), "uuid": "a1",
         "message": {"content": [{"type": "text", "text": "Working on it."}, {"type": "tool_use", "name": "Bash"}]}},
        {"type": "user", "cwd": cwd, "timestamp": iso(when), "uuid": "u3", "message": {"content": "Shorter please"}},
        {"type": "user", "cwd": cwd, "timestamp": iso(when), "uuid": "u4", "isSidechain": True,
         "message": {"content": "subagent prompt"}},
        {"type": "assistant", "cwd": cwd, "timestamp": iso(when), "uuid": "a2",
         "message": {"content": [{"type": "text", "text": "Done. Key sk-abcdefghijklmnopqrstuvwx"}]}},
    ]


def test_no_sources_is_quiet():
    record = va.collect(settings(), SINCE, UNTIL)
    assert record["status"] == "quiet" and record["items"] == []
    assert all(s["status"] == "not_configured" for s in record["sources"].values())


def test_claude_session_becomes_one_brief_item(tmp_path):
    write_jsonl(tmp_path / "proj" / "s1.jsonl", claude_rows("C:/work/essay"))
    write_jsonl(tmp_path / "proj" / "s1" / "subagents" / "x.jsonl", claude_rows("C:/work/essay"))
    record = va.collect(settings(claude_projects=str(tmp_path)), SINCE, UNTIL)
    [item] = record["items"]
    assert item["text"] == ("Title: Tidy the essay\n\nOpening request: Please tidy the draft\n\n"
                            "Final reply: Done. Key [redacted]")
    assert item["meta"]["owner_messages"] == 2 and item["meta"]["assistant_messages"] == 2
    assert record["exclusions"]["secrets_redacted"] == 1


def test_long_messages_are_capped(tmp_path):
    rows = [{"type": "user", "cwd": "C:/w", "timestamp": iso(NOW), "uuid": "u", "message": {"content": "x" * 50}}]
    write_jsonl(tmp_path / "p" / "s.jsonl", rows)
    record = va.collect(settings(claude_projects=str(tmp_path), max_message_chars=10), SINCE, UNTIL)
    assert record["items"][0]["text"] == "Opening request: " + "x" * 10 + " [...]"


def test_claude_memory_files_changed_in_window(tmp_path):
    write_jsonl(tmp_path / "proj" / "s1.jsonl", claude_rows("C:/work/essay"))
    memory = tmp_path / "proj" / "memory"
    memory.mkdir()
    (memory / "decisions.md").write_text("Chose the shorter title", encoding="utf-8")
    old = memory / "old.md"
    old.write_text("old", encoding="utf-8")
    stamp = (NOW - dt.timedelta(days=5)).timestamp()
    os.utime(old, (stamp, stamp))
    record = va.collect(settings(claude_projects=str(tmp_path)), SINCE, UNTIL)
    mem = [i for i in record["items"] if i["kind"] == "memory_file"]
    assert [(i["thread"], i["text"]) for i in mem] == [("C:/work/essay", "Chose the shorter title")]


def test_excluded_folder_and_excluded_sessions_are_skipped(tmp_path):
    write_jsonl(tmp_path / "a" / "s.jsonl", claude_rows("C:/Users/x/Private Notes/notes"))
    (tmp_path / "a" / "memory").mkdir()
    (tmp_path / "a" / "memory" / "m.md").write_text("never read", encoding="utf-8")
    write_jsonl(tmp_path / "b" / "s.jsonl", claude_rows("C:/Users/x/code/ak980-pet"))
    record = va.collect(settings(claude_projects=str(tmp_path), exclude_paths=["code/ak980-pet"]), SINCE, UNTIL)
    assert record["items"] == [] and record["status"] == "quiet"
    assert record["sources"]["claude_code"]["skipped"] == {"excluded_folder": 2, "excluded_path": 1}


def test_codex_titles_archives_and_reviewers(tmp_path):
    msg = lambda role, text: {"timestamp": iso(NOW), "type": "response_item",
                              "payload": {"type": "message", "role": role, "content": [{"text": text}]}}
    write_jsonl(tmp_path / "sessions" / "2026" / "12" / "05" / "main.jsonl",
                [{"payload": {"id": "t1", "cwd": "C:/work/app", "source": "vscode"}},
                 msg("user", "# AGENTS.md instructions\nrules"), msg("developer", "system text"),
                 msg("user", "Fix the parser"), msg("assistant", "Looking."), msg("assistant", "Fixed it.")])
    write_jsonl(tmp_path / "sessions" / "2026" / "12" / "05" / "review.jsonl",
                [{"payload": {"id": "t2", "cwd": "C:/work/app", "source": {"subagent": "review"}}},
                 msg("user", "judge this action")])
    write_jsonl(tmp_path / "archived_sessions" / "old.jsonl",
                [{"payload": {"id": "t3", "cwd": "C:/work/site", "source": "vscode"}}, msg("user", "Archive me")])
    write_jsonl(tmp_path / "session_index.jsonl", [{"id": "t1", "thread_name": "Parser fix"}])
    record = va.collect(settings(codex_home=str(tmp_path)), SINCE, UNTIL)
    texts = sorted(i["text"] for i in record["items"])
    assert texts == ["Opening request: Archive me",
                     "Title: Parser fix\n\nOpening request: Fix the parser\n\nFinal reply: Fixed it."]
    assert record["sources"]["codex"]["skipped"] == {"subagent_or_reviewer": 1}


def test_antigravity_summaries(tmp_path):
    db = tmp_path / "summaries.db"
    con = sqlite3.connect(db)
    con.execute("create table conversation_summaries (conversation_id text, title text, preview text, "
                "step_count int, last_modified_time text, workspace_uris text)")
    rows = [("c1", "Design the shop sign", "neon", 12, str(NOW.astimezone(dt.timezone.utc)), '["file:///c%3A/work/shop"]'),
            ("c2", "Pet art", "", 3, str(NOW.astimezone(dt.timezone.utc)), '["file:///c%3A/code/ak980-pet"]'),
            ("c3", "Old", "", 3, str((NOW - dt.timedelta(days=4)).astimezone(dt.timezone.utc)), '[]')]
    con.executemany("insert into conversation_summaries values (?,?,?,?,?,?)", rows)
    con.commit()
    con.close()
    record = va.collect(settings(antigravity_summaries=str(db), exclude_paths=["code/ak980-pet"]), SINCE, UNTIL)
    assert [(i["thread"], i["text"]) for i in record["items"]] == [("c:/work/shop", "Title: Design the shop sign\n\nPreview: neon")]
    assert record["sources"]["antigravity"]["skipped"] == {"excluded_path": 1}


def test_failed_source_makes_run_incomplete(tmp_path):
    record = va.collect(settings(claude_projects=str(tmp_path / "missing")), SINCE, UNTIL)
    assert record["status"] == "incomplete"
    assert record["sources"]["claude_code"]["status"] == "failed"


def test_git_commits_in_window(tmp_path):
    repo = tmp_path / "proj"
    repo.mkdir()
    run = lambda *a: subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True)
    run("init", "-q")
    (repo / "a.txt").write_text("one\ntwo\n", encoding="utf-8")
    run("add", ".")
    run("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "Add a", "-m", "Body line")
    record = va.collect(settings(git_roots=[str(tmp_path)]), SINCE, UNTIL)
    item = record["items"][0]
    assert item["text"] == "Add a\n\nBody line"
    assert item["meta"]["files"] == [{"path": "a.txt", "added": "2", "removed": "0"}]


def test_report_lists_days_and_headlines(tmp_path):
    write_jsonl(tmp_path / "proj" / "s.jsonl", claude_rows("C:/work/essay"))
    record = va.collect(settings(claude_projects=str(tmp_path)), SINCE, UNTIL)
    record["window"]["basis"] = "test"
    report = va.render_report(record)
    assert "Activity found." in report and f"### {NOW.date().isoformat()}" in report
    assert "| C:/work/essay | Tidy the essay |" in report


def test_relayed_session_is_marked_automated(tmp_path):
    rows = [{"type": "user", "cwd": "C:/w", "timestamp": iso(NOW), "uuid": "u", "isMeta": True,
             "message": {"content": '<relay from="coordinator">do the task</relay>'}},
            {"type": "assistant", "cwd": "C:/w", "timestamp": iso(NOW), "uuid": "a",
             "message": {"content": [{"type": "text", "text": "Prepared the portal checklist."}]}}]
    write_jsonl(tmp_path / "p" / "s.jsonl", rows)
    record = va.collect(settings(claude_projects=str(tmp_path)), SINCE, UNTIL)
    item = record["items"][0]
    assert item["meta"]["automated"] and item["text"].startswith("Run by: a helper agent")
    assert va.headline(item) == "[automated] Prepared the portal checklist."


def _fake_reader(monkeypatch, payload):
    class Done:
        returncode = 0
        stdout = json.dumps(payload)
        stderr = ""
    monkeypatch.setattr(va.subprocess, "run", lambda *a, **kw: Done())


def _drift_payload(**over):
    base = {"object_count": 3, "tasks": [], "standing": {"goals": [{"name": "G"}], "strategies": [], "projects": [], "focus_period": []},
            "tasks_total": 0, "tasks_with_change_dates": 0}
    base.update(over)
    return base


def test_drift_store_without_change_dates_fails_instead_of_reporting_quiet(monkeypatch, tmp_path):
    _fake_reader(monkeypatch, _drift_payload(tasks_total=40, tasks_with_change_dates=0))
    record = va.collect(settings(controlled_drift=str(tmp_path)), SINCE, UNTIL)
    assert record["status"] == "incomplete"
    assert record["sources"]["controlled_drift"]["status"] == "failed"
    assert "none with a change date" in record["sources"]["controlled_drift"]["error"]


def test_drift_store_with_change_dates_and_no_tasks_in_window_is_quiet(monkeypatch, tmp_path):
    _fake_reader(monkeypatch, _drift_payload(tasks_total=40, tasks_with_change_dates=40))
    record = va.collect(settings(controlled_drift=str(tmp_path)), SINCE, UNTIL)
    assert record["sources"]["controlled_drift"]["status"] == "ok" and record["status"] == "quiet"
