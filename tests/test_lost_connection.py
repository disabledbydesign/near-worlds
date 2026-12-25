"""A model that cannot be reached, never answers, or breaks off partway cuts the night off, wherever it happens:
nothing is asked again, nothing is dropped, and no later step waits as long all over again."""
import http.client
import shutil
import sys
import urllib.error
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import venus_chronicler as vchron  # noqa: E402
import venus_continuity_checks as checks  # noqa: E402
import venus_currents as vcurrents  # noqa: E402
import venus_storyteller as vs  # noqa: E402
import venus_world_passes as vworld  # noqa: E402
from test_venus_replay import pilot  # noqa: E402,F401
from test_venus_storyteller import Fake, go, pond  # noqa: E402,F401
from test_world_entry_kinds import entry, world_passes  # noqa: E402
from test_world_passes import run, sandbox, scripted  # noqa: E402,F401

LOST = [TimeoutError("timed out"), ConnectionResetError("reset"), urllib.error.URLError("refused"), http.client.IncompleteRead(b"{")]


def without_journals(reply, m):
    """A closing scene has room for one tense, and the stand-in would make a second scene for the journal."""
    journals = {mo["moment"] for mo in m["moments"] if mo["part"] == "the journal"}
    return {**reply, "moments": [{**x, "keep": "no" if x["moment"] in journals else "yes"} for x in reply["moments"]]}


def files(folder):
    return {p.relative_to(folder): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


@pytest.mark.parametrize("lost", LOST, ids=lambda e: type(e).__name__)
def test_the_chronicler_never_takes_silence_for_a_bad_reply(lost):
    asked = []

    def silent(label, messages, schema):
        asked.append(label)
        raise lost
    with pytest.raises(RuntimeError, match="connection failed during chronicler.record") as caught:
        vchron._call_with_one_retry(silent, "chronicler.record", [], {}, lambda reply: [])
    assert asked == ["chronicler.record"] and vcurrents.was_cut_off(caught.value)


def test_silence_at_any_chronicler_call_leaves_the_world_as_it_was(sandbox, tmp_path):
    wb, story, ep_dir, div = sandbox

    def copied(name):
        for folder in (wb, story, ep_dir):
            shutil.copytree(folder, tmp_path / name / folder.name)
        return tuple(tmp_path / name / f.name for f in (wb, story, ep_dir)) + (div,)
    labels = []
    run(copied("whole"), scripted(calls=labels))
    assert len(set(labels)) == len(labels) > 5
    for n, dead in enumerate(labels):
        here, asked = copied(f"cut-{n}"), []
        before = files(here[0]), files(here[1])

        def silent(label):
            if label == dead:
                raise TimeoutError("timed out")
        with pytest.raises(Exception) as caught:
            run(here, scripted(calls=asked, override=silent))
        assert vcurrents.was_cut_off(caught.value), dead
        assert asked[-1] == dead and asked.count(dead) == 1 and dead + ".retry" not in asked
        assert (files(here[0]), files(here[1])) == before, dead


def test_silence_while_looking_for_what_is_still_there_fades_nothing(tmp_path):
    asked = []

    def silent(label, messages, schema):
        asked.append(label)
        raise TimeoutError("timed out")
    passes = world_passes([entry(1, "phenomenon", [1], text="A violet mist hung by the porch.")], episode=3, span=2)
    with pytest.raises(TimeoutError):
        passes.run(caller=silent, chron_dir=tmp_path, call_with_retry=vchron._call_with_one_retry, max_verifications=3)
    assert asked == [vworld.PRESENCE_LABEL]


@pytest.mark.parametrize("lost", LOST, ids=lambda e: type(e).__name__)
def test_a_continuity_check_does_not_go_on_after_silence(sandbox, tmp_path, lost):
    def silent(*args):
        raise lost
    with pytest.raises(type(lost)):
        checks.run_check("narrator", worldbuilding=sandbox[0], story_dir=sandbox[1], episode=1, mode="multinatural",
                         out_dir=tmp_path / "out", caller=silent, rounds=[], residents=[])


@pytest.mark.parametrize("closing", [False, True], ids=["one teller", "a closing scene by another"])
def test_silence_at_any_storyteller_call_stops_the_telling_there(pond, monkeypatch, closing):
    if closing:
        turn = vs._whose_turn

        def and_a_coda(*args):
            pick = turn(*args)
            return {**pick, "coda": {"resident": next(r for r in ("cat", "octopus") if r != pick["pov_resident"]), "episode": 4}}
        monkeypatch.setattr(vs, "_whose_turn", and_a_coda)
    whole = Fake(choose=without_journals)
    go((*pond[:2], pond[2].parent / "whole"), whole, 4)
    names = whole.names()
    assert len(set(names)) == len(names) and (sum("coda" in name for name in names) > 2) == closing
    kinds = {name.split("-")[0] for name in names}
    assert {"choose", "arrange", "polish", "ending", "title", "record"} <= kinds
    for n, dead in enumerate(names):
        fake, out = Fake(choose=without_journals), pond[2].parent / f"cut-{n}"

        def silent(call, *rest):
            if call["name"] == dead:
                fake.sent.append((dead, ""))
                raise TimeoutError("timed out")
            return fake(call, *rest)
        folder, done = go((*pond[:2], out), silent, 4)
        assert done is None and fake.names() == names[:n + 1], dead
        assert "could not be reached" in (folder / "failure.md").read_text(encoding="utf-8")
        assert not (out / "state").exists() and not (folder / "story.md").exists()


def test_a_cut_off_telling_goes_on_from_the_answers_it_had(pond):
    fake = Fake()

    def silent(call, *rest):
        if call["kind"] == "title":
            raise TimeoutError("timed out")
        return fake(call, *rest)
    folder, _ = go((*pond[:2], pond[2].parent / "cut"), silent, seed=7)
    assert "--reuse" in (folder / "failure.md").read_text(encoding="utf-8") and "--seed 7" in (folder / "failure.md").read_text(encoding="utf-8")
    again = Fake()
    _, done = go((*pond[:2], pond[2].parent / "again"), again, reuse=folder, seed=7)
    assert done and [name.split("-")[0] for name in again.names()] == ["title", "record"]
