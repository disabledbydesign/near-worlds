"""Nobody is walked through the same doorway twice: a crossing told in a creature's own words is not told again."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import venus_doorway as doorway
import venus_narrator as vnarr
from test_venus_narrator import navigation_reply

PAST = "I flow past the threshold and ripple toward the railing."
WROTE = "You flow across the threshold, rippling. The whistling is only a dry noise now."
THRESHOLD = {"what": "the threshold", "their_words": "I flow past the threshold", "kind": "a way through", "how_far": "across"}


def once(crossings, *, before="The Study", now="The Porch", opening="You are on the porch, rippling.", did=(PAST,), outcome=WROTE):
    sent = []

    def caller(label, messages, schema):
        sent.append((label, messages))
        return {"parsed": {"crossings": crossings} if label.startswith(doorway.LABEL) else {"on_this_side": "on the porch", "opening": opening}}
    return doorway.told_once(caller, resident="inkblob", name="the Inkblob", before=before, now=now, did=list(did), outcome=outcome, round_num=2), sent


def test_the_narrator_opens_on_the_far_side_and_the_rest_is_kept_word_for_word():
    told, sent = once([THRESHOLD])
    assert told["outcome"] == "You are on the porch, rippling. The whistling is only a dry noise now." and told["narrator_wrote"] == WROTE
    assert [label for label, _ in sent] == ["narrator.where_they_rest.r2.inkblob", "narrator.already_across.r2.inkblob"]
    asked = sent[1][1]
    assert "the porch" in asked[0]["content"] and "{" not in asked[0]["content"] + sent[0][1][0]["content"]
    assert "only a dry noise" not in asked[1]["content"]


@pytest.mark.parametrize("crossing, now", [
    ({**THRESHOLD, "how_far": "toward"}, "The Porch"),                                  # still on the way: the Narrator may take them through
    ({**THRESHOLD, "their_words": "I dive into the lake"}, "The Porch"),                 # never written
    ({**THRESHOLD, "their_words": " … "}, "The Porch"),
    ({**THRESHOLD, "kind": "only touched"}, "The Porch"),
    (THRESHOLD, "The Study"),                                                            # a hop off the desk, in the same room
    ("the threshold", "The Porch"),
])
def test_whatever_is_not_a_crossing_already_told_leaves_the_narrator_alone(crossing, now):
    told, sent = once([crossing], now=now)
    assert told is None and len(sent) == 1


def test_water_can_be_broken_without_leaving_the_place():
    breach = {"what": "the surface", "their_words": "I breach the surface", "kind": "the skin of the water", "how_far": "across"}
    told, _ = once([breach], before="The Water's Surface", now="The Water's Surface", did=("I breach the surface.",), opening="You meet the morning air")
    assert told["outcome"].startswith("You meet the morning air. The whistling")


@pytest.mark.parametrize("opening", [None, "  ", "You are on the porch. " * 9])
def test_an_answer_that_cannot_be_used_keeps_the_narrators_words(opening):
    assert once([THRESHOLD], opening=opening)[0]["outcome"] == WROTE


def test_a_reach_the_dice_turned_aside_does_not_count_as_done():
    met = [{"beats": [{"listener": "cat", "listener_reply": {"what_i_do": "I sit."}}, {"listener": "inkblob", "listener_reply": {"what_i_do": "Not mine."}}]}]
    assert doorway.words_that_stand("cat", {"what_i_do": "I leap the sill."}, met, False) == ["I leap the sill.", "I sit."]
    assert doorway.words_that_stand("cat", {"what_i_do": "I leap the sill."}, met, True) == ["I sit."]
    assert once([THRESHOLD], did=()) == (None, [])


def test_in_an_evening_the_retold_line_is_what_everyone_after_reads(tmp_path, monkeypatch):
    monkeypatch.setattr(vnarr.config, "memory_settings", lambda: {"mode": "recent", "recent_count": 3})
    calls = {}

    def caller(label, messages, schema):
        calls[label] = "\n".join(m["content"] for m in messages)
        if label.startswith("narrator.navigation.opening"):
            reply = navigation_reply(schema, "The Deep")
        elif label.endswith(".opening"):
            reply = {"where_i_go": "The Deep", "my_opening": "I settle."}
        elif label.startswith("anglerfish.round"):
            reply = {"notices": [], "what_i_do": "I rise through the skin of the water.", "move_to": None, "meanwhile": "Waiting."}
        elif label.startswith("narrator.judge"):
            reply = {"action_judgments": [], "holding_checks": [], "exchanges": [], "contests": [], "keen_on": []}
        elif label.startswith(doorway.LABEL):
            reply = {"crossings": [{"what": "the skin of the water", "their_words": "through the skin of the water", "kind": "the skin of the water", "how_far": "across"}]}
        elif label.startswith(doorway.AFTER):
            reply = {"on_this_side": "above", "opening": "You hang in the cold air."}
        elif label.startswith("narrator.resolve"):
            reply = {"resident_happening_views": [], "outcomes": [{"resident": "anglerfish", "new_place": "The Deep", "outcome": "You break the surface again. Cold meets you.", "visible_activity": "Drifting.",
                     "conditions_add": [], "conditions_clear": []}], "happening_updates": [], "room_events": [], "scene_summary": "", "episode_settled": True, "settled_reason": "Quiet."}
        elif label == "anglerfish.journal":
            reply = {"entry": "I waited.", "thoughts_on_others": [], "what_lingers": "", "deep_signal": None}
        else:
            raise AssertionError(label)
        return {"parsed": reply, "raw": {}, "seconds": 0}

    story = tmp_path / "story"
    (story / "memories").mkdir(parents=True)
    ep = vnarr.run_episode(divination={"sky_and_weather": "Mist.", "happenings": []}, source_label="test", episode_num=2, seed=7, residents_override=["anglerfish"],
                           min_rounds=1, max_rounds=1, story_dir=story, out_dir=tmp_path / "ep", no_embed=True, caller=caller, verbose=False)
    r, told = ep["rounds"][0], "You hang in the cold air. Cold meets you."
    assert r["resolved"]["outcomes"][0]["outcome"] == told and r["doorways_told_once"]["anglerfish"]["narrator_wrote"].startswith("You break the surface again.")
    assert told in calls["anglerfish.journal"] and "break the surface again" not in calls["anglerfish.journal"]
    assert json.dumps(ep["rounds"][0]["doorways_told_once"])
