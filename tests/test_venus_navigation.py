"""Opening intentions are interpreted privately and uncertainty is preserved."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_navigation as navigation


def test_private_interpreter_can_leave_a_mistaken_resident_where_they_are():
    world = {"Jetty": {"neighbours": ["House"]}, "House": {"neighbours": ["Jetty"]}}
    belief = [{"place": "Warm room", "spatial_relationships": [{"description": "Past the water, I think."}]}]

    def caller(label, messages, schema):
        private = json.loads(messages[-1]["content"])
        assert private["world_map"] == world
        assert private["resident_map"] == belief
        assert private["intention"] == "I look for the warm room beyond the water"
        return {"parsed": {"resolved_place": None, "reason": "The intended route is uncertain."}}

    result = navigation.interpret_opening(caller, resident_id="cat", intention="I look for the warm room beyond the water", resident_map=belief, places=world, current_place="Jetty")
    assert result["resolved_place"] == "Jetty"
    assert "uncertain" in result["reason"]


def test_unknown_opening_does_not_fabricate_a_starting_place():
    def caller(label, messages, schema):
        return {"parsed": {"resolved_place": None, "reason": "Unknown."}}

    with pytest.raises(RuntimeError, match="episode held"):
        navigation.interpret_opening(caller, resident_id="cat", intention="Somewhere quiet", resident_map=[], places={"House": {}}, current_place=None)
