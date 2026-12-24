"""Brief 39: something from elsewhere may reach a resident who is alone. Code and dice only; model calls are stubbed."""
import collections
import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import config  # noqa: E402
import venus_context as vctx  # noqa: E402
import venus_elsewhere as el  # noqa: E402
import venus_night as vn  # noqa: E402
import test_venus_taken_up as t  # noqa: E402

CFG = {"chance_by_round": [1.0, 1.0, 1.0], "place_weight": 0.5,
       "friend_weight_by_closeness": [0.15, 0.25, 0.5, 0.75], "distance_factor": 0.6}


@pytest.fixture(scope="module")
def world():
    wb = config.story_paths()["worldbuilding"]
    _, characters = vctx.load_characters(wb)
    return copy.deepcopy(characters), vctx.load_places(wb)


def roll(world, who, here, others, seed=1, used=None, round_num=1, cfg=CFG):
    return el.roll(who, here, characters=world[0], signs={o: [f"{o} sign {n}" for n in (1, 2)] for o in world[0]}, places=world[1], others=[{"resident": o, "place": p} for o, p in others.items()],
                   used=used if used is not None else set(), seed=seed, episode=1, round_num=round_num, cfg=cfg)


def test_a_neighbour_sends_an_unnamed_sign_and_a_farther_friend_a_wish(world):
    kinds = collections.defaultdict(set)
    for seed in range(60):
        r = roll(world, "cat", "The Porch", {"octopus": "The Dock", "inkblob": "The Toolshed"}, seed)
        kinds[r["kind"]].add((r["who"], r["from_place"], r["text"]))
    assert {who for who, _, _ in kinds["sign"]} == {"octopus"} and all(place == "The Dock" and "octopus sign" in text for _, place, text in kinds["sign"])
    assert kinds["wish"] == {("inkblob", None, None)}
    assert kinds["place"] and all(who is None and text for who, _, text in kinds["place"])


def test_closeness_raises_and_distance_lowers_a_friends_weight(world):
    near = roll(world, "cat", "The Porch", {"octopus": "The Dock"})["weights"]["sign:octopus"]
    far = roll(world, "cat", "The Porch", {"octopus": "The Old Orchard"})["weights"]["wish:octopus"]
    unmet = roll(world, "cat", "The Porch", {"axolotl": "The Dock"})["weights"]["sign:axolotl"]
    assert near > far > 0 and near > unmet > 0
    assert "wish:axolotl" not in roll(world, "cat", "The Porch", {"axolotl": "The Old Orchard"})["weights"]  # nobody misses a stranger


def test_about_three_in_four_evenings_alone_bring_something(world):
    """Agreed with the Human: about 75% in all, likeliest in round 2, least likely in round 1."""
    cfg = config.elsewhere_settings()
    one, two, three, later = [roll(world, "cat", "The Porch", {"octopus": "The Dock"}, round_num=n, cfg=cfg)["chance"] for n in (1, 2, 3, 4)]
    assert one < three < two and later == 0
    assert 1 - (1 - one) * (1 - two) * (1 - three) == pytest.approx(0.75, abs=0.01)


def test_nothing_comes_twice_in_a_night(world):
    used, seen = set(), []
    for seed in range(40):
        r = roll(world, "cat", "The Porch", {"octopus": "The Dock", "inkblob": "The Toolshed"}, seed, used)
        if r is None:
            break
        el.mark_used(used, r)
        seen.append((r["kind"], r["text"] or r["who"]))
    assert len(seen) == len(set(seen)) and r is None  # and in the end there is nothing left to come


def test_every_resident_has_signs_and_none_reads_its_own():
    wb = config.story_paths()["worldbuilding"]
    shared, characters = vctx.load_characters(wb)
    assert set(shared[el.SIGNS_KEY]) == set(characters) and all(len(v) >= 3 for v in shared[el.SIGNS_KEY].values())


def always(monkeypatch, chance=1.0):
    monkeypatch.setattr(config, "elsewhere_settings", lambda: {**CFG, "chance_by_round": [chance] * 3, "place_weight": 0.0})


def test_it_reaches_a_resident_who_is_alone_and_the_narrator_can_follow_it(tmp_path, monkeypatch, world):
    always(monkeypatch)
    monkeypatch.setattr(el, "_texts", lambda values, used: [s for s in ["a soft tapping"] if s not in used])
    ep, _, prompts, _ = t.night(tmp_path, monkeypatch, residents=("octopus", "cat"), openings={"octopus": "The Porch"},
                                rounds={"octopus": [{"move_to": "The Study"}, {}, {}]})
    assert [(x["resident"], x["round"], x["kind"], x["who"]) for x in ep["from_elsewhere"] if x["came"]] == [
        ("octopus", 1, "sign", "cat"), ("cat", 1, "sign", "octopus")]
    line = vctx.block_text_line("from_elsewhere.sign", sign="a soft tapping")
    assert line in prompts["octopus.round1"] and prompts["octopus.round1"].index(line) < prompts["octopus.round1"].index("What your senses catch")
    nav = json.loads(prompts["narrator.navigation.round1.octopus"].split("\n\n", 1)[1])
    assert nav["wandering_hint"] == {"from_place": "The Porch", "hint": "a soft tapping", "comes_from": "The Study"}
    # Together from round 2: nothing more comes, and nobody is pulled away.
    assert line not in prompts["octopus.round2"] and line not in prompts["cat.round2"]


def test_nothing_comes_on_a_journey_or_off_the_map(tmp_path, monkeypatch, world):
    always(monkeypatch)
    ep, _, _, _ = t.night(tmp_path, monkeypatch, residents=("octopus", "cat"), openings={"octopus": t.NOWHERE_WORDS})
    assert not [x for x in ep["from_elsewhere"] if x["resident"] == "octopus"]


def test_the_other_dice_do_not_change(tmp_path, monkeypatch, world):
    logs = []
    for name, chance in (("a", 0.0), ("b", 1.0)):
        always(monkeypatch, chance)
        (tmp_path / name).mkdir()
        t.night(tmp_path / name, monkeypatch, residents=("octopus", "cat"), openings={"octopus": "The Porch"})
        logs.append(json.loads((tmp_path / name / "ep" / "dice-rolls.json").read_text(encoding="utf-8")))
    assert logs[0] == logs[1]


def test_it_is_answered_in_its_own_two_fields_only_when_something_came(tmp_path, monkeypatch, world):
    plain, asked = vn.round_schema(1, []), vn.round_schema(1, [], elsewhere=True)
    assert "do_i_follow" not in plain["properties"]
    assert list(asked["properties"]) == asked["required"] == ["meanwhile", "notices", "what_crosses_my_mind", "from_elsewhere", "do_i_follow", "what_i_wonder", "how_it_feels_in_me", "how_my_body_shows_it", "what_it_makes_me_want", "what_i_do", "move_to"]
    always(monkeypatch)
    _, _, _, schemas = t.night(tmp_path, monkeypatch, residents=("octopus", "cat"), openings={"octopus": "The Porch"},
                               rounds={"octopus": [{"move_to": "The Study"}, {}, {}]})
    assert "do_i_follow" in schemas["octopus.round1"]["properties"] and "do_i_follow" not in schemas["octopus.round2"]["properties"]


@pytest.mark.parametrize("choice, ends", [("follow", "The Study"), ("stay", "The Porch")])
def test_following_without_saying_where_still_goes_and_staying_stays(tmp_path, monkeypatch, world, choice, ends):
    always(monkeypatch)
    monkeypatch.setattr(el, "_texts", lambda values, used: [s for s in ["a soft tapping"] if s not in used])
    asked = []

    def navigate(label, data):
        asked.append(data["where_i_go"])
        return {"pull": "x", "on_the_lakeside": True, "left_behind": None, "reason": "x",
                "fitting_places": [(data["wandering_hint"] or {}).get("comes_from") or data["where_i_go"]]}
    ep, _, _, _ = t.night(tmp_path, monkeypatch, residents=("octopus", "cat"), openings={"octopus": "The Porch"}, navigate=navigate,
                          rounds={"octopus": [{"from_elsewhere": "It tugs.", "do_i_follow": choice}, {}, {}]})
    assert ("a soft tapping" in asked) == (choice == "follow")
    assert ep["rounds"][0]["movements"]["octopus"]["tried"] == ("a soft tapping" if choice == "follow" else None)
    assert ep["residents"]["octopus"]["ending_place"] == ends
