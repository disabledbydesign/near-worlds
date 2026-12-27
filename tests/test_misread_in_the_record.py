"""A misread gesture goes into the world's record both ways: what was done, and what the other one took it for."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import venus_chronicler as chronicler
import venus_places as places

CAST = {"cat": {"name": "The Cat"}, "octopus": {"name": "The Octopus"}}


def slice_of(beat):
    beat = {"speaker": "cat", "listener": "octopus", "listener_reply": {"how_i_read_it": "a warning"}, **beat}
    episode = {"episode": 1, "active_residents": [], "residents": {}, "rounds": [{"round": 1, "exchanges": [{"place": "The Dock", "participants": ["cat", "octopus"], "beats": [beat]}]}]}
    return chronicler.build_world_chronicler_slice(episode, {"happenings": []}, CAST, {"The Dock"}, {})["round_summaries"]


@pytest.mark.parametrize("beat, both, done", [
    ({"what_they_did": "The Cat waves hello."}, "The Cat waves hello.", "The Cat waves hello."),
    ({"what_they_did": "A raised paw.", "what_happened": "The Cat waves hello.", "misread": {"mechanic": "what_is_normal_for_me"}},
     "The Cat waves hello. (what reached The Octopus: A raised paw; what The Octopus took it for: a warning)", "The Cat waves hello."),
    ({"what_they_did": "A glint of claw.", "what_happened": "A glint of claw.", "misread": {"mechanic": "details_without_the_whole", "what_was_held_back": "waves hello"}},
     "waves hello (what reached The Octopus: A glint of claw; what The Octopus took it for: a warning)", "waves hello"),
    ({"what_they_did": "A stir of air.", "what_happened": "A stir of air.", "misread": {"mechanic": "effect_without_a_cause", "what_was_held_back": "waves hello"}},
     "waves hello (what reached The Octopus: A stir of air; what The Octopus took it for: a warning)", "waves hello"),
    ({"what_they_did": "A stir of air.", "what_happened": "A stir of air.", "misread": {"mechanic": "effect_without_a_cause", "what_was_meant": "I wave hello."}},
     "I wave hello. (what reached The Octopus: A stir of air; what The Octopus took it for: a warning)", "I wave hello."),
    ({"what_they_did": "The Cat waves. An ear flicks.", "what_happened": "The Cat waves. An ear flicks.", "misread": {"mechanic": "the_body_says_something_extra"}},
     "The Cat waves. An ear flicks. (what The Octopus took it for: a warning)", "The Cat waves. An ear flicks."),
    ({"what_they_did": "The Cat waves hello.", "misread": {"mechanic": "busy_so_it_is_missed"}, "listener_reply": {"how_i_read_it": ""}},
     "The Cat waves hello. (The Octopus was busy elsewhere and missed it)", "The Cat waves hello."),
])
def test_the_world_is_told_both_sides_and_a_place_only_what_was_done(beat, both, done):
    summaries = slice_of(beat)
    assert summaries[0]["public_exchanges"] == [f"at The Dock (focus: each other): The Cat -> The Octopus: {both}"]
    account = "\n".join(places.outward_account(summaries))
    assert account.endswith(f"The Cat -> The Octopus: {done}") and "took it for" not in account
