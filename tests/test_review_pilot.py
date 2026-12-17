import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import review_pilot as review


def test_diviner_links_only_hash_verified_source_text(tmp_path):
    opening = "## Role\n\nObserve what you hear."
    seed = "## Seed\n\nAn old bell."
    saved = f"===== system =====\n{opening}\n\n{seed}\n\n===== user =====\nListen.\n"
    source_names = ["machinery/prompts/role.md (L1-L3)", "world/worldbuilding/seed.md (L4-L6)"]
    blocks = [
        {"id": key, "source": source, "chars": len(body), "sha256": hashlib.sha256(body.encode()).hexdigest()}
        for key, source, body in zip(("role", "seed"), source_names, (opening, seed))
    ]
    (tmp_path / "manifest.json").write_text(json.dumps({"blocks": blocks}), encoding="utf-8")
    prompt = tmp_path / "model-input.txt"
    prompt.write_text(saved, encoding="utf-8")
    record = review.diviner_input(tmp_path)
    assert [source["text"] for source in record["sources"][:2]] == [opening, seed]

    prompt.write_text(saved.replace("old", "new"), encoding="utf-8")
    assert [source["label"] for source in review.diviner_input(tmp_path)["sources"]] == [
        source_names[0], "Currents handoff"
    ]


def test_annotation_requires_a_match_in_the_actual_pass():
    annotation = (
        "> [!info] Block 1 · `seed` · [seed.md (L2-L4)](seed.md) · visibility: owner\n\n"
        "A passage from the seed.\n\n---\n\n"
        "> [!info] Block 2 · `role` · [role.md (L1-L3)](role.md) · visibility: owner\n\n"
        "The earlier role instructions.\n"
    )
    actual = "A passage from the seed.\n\nInstructions for the new role."
    assert review.annotated_sources(annotation, actual) == [
        {"label": "seed.md (L2-L4)", "text": "A passage from the seed.", "detail": "Seed"}
    ]


def test_partial_attempt_keeps_its_own_input_even_without_output(tmp_path):
    complete = tmp_path / "runs/episode-001-complete/episode"
    failed = tmp_path / "runs/failed-episode-001-attempt/diviner"
    complete.mkdir(parents=True)
    failed.mkdir(parents=True)
    manifest = {"failed_attempts": [{"folder": "runs/failed-episode-001-attempt", "error": "Stopped here."}]}
    (tmp_path / "pilot.json").write_text(json.dumps(manifest), encoding="utf-8")
    (complete / "episode.json").write_text('{"episode": 1}', encoding="utf-8")
    (failed / "model-input.txt").write_text("===== system =====\nKeep </script> as text.\n", encoding="utf-8")
    runs = review.load_pilot(tmp_path)
    assert [run["partial"] for run in runs] == [False, True]
    assert "diviner" not in runs[0]["entries"]
    assert runs[1]["failure"] == "Stopped here."
    assert runs[1]["entries"]["diviner"]["value"] is None
    data = review.review_data(runs)
    assert "</script>" not in data
    decoded = json.loads(data)
    choice = decoded["runs"][1]["entries"]["diviner"]["input"]["options"][0]
    assert "Keep </script> as text." in decoded["texts"][choice["text"]]


def test_storyteller_has_its_own_episode_section(tmp_path):
    folder = tmp_path / "episode/chronicler"
    folder.mkdir(parents=True)
    (folder / "chronicler-growth-world-reply.json").write_text('{"open_mysteries": []}', encoding="utf-8")
    (folder / "chronicler-story-reply.json").write_text('{"episode_story": "The room grew quiet."}', encoding="utf-8")

    run = review.PilotRun(tmp_path, 1, False, {}, "").collect()
    sections = {section["id"]: section["entries"] for section in run["sections"]}
    assert sections["continuity"] == ["world-growth-final"]
    assert sections["storyteller"] == ["storyteller"]
    assert run["entries"]["storyteller"]["value"] == "The room grew quiet."
