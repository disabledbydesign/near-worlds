"""A second ask in world building is only for the numbered answers that were missing or empty."""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_relationships as vrel  # noqa: E402
import venus_worlding as vworld  # noqa: E402

ROW = {"number": vworld._numbered(3), "what": vrel.TEXT}
SCHEMA = vrel.obj({"whole": vrel.TEXT, "things": vrel.rows(ROW, minItems=3, maxItems=3)})


def check(reply):
    empty = [] if reply["whole"].strip() and all(row["what"].strip() for row in reply["things"]) else ["every field needs words in it"]
    return vworld._once(3, "things")(reply) + empty


def ask(*replies):
    calls, left = [], iter(replies)

    def caller(label, messages, schema):
        calls.append((label, copy.deepcopy(messages), schema))
        return {"parsed": next(left)}
    return lambda: vrel.ask(caller, "step", "Opening", "Ask", SCHEMA, check), calls


def things(**said):
    return [{"number": int(n[1:]), "what": text} for n, text in said.items()]


@pytest.mark.parametrize("first", [things(n1="a", n2=" ", n3="c"), things(n1="a", n3="c"), things(n1="a", n2="x", n3="c") + things(n2="y")])
def test_only_the_missing_answer_is_asked_for(first):
    go, calls = ask({"whole": "W", "things": first}, {"things": things(n1="other words", n2="b")})
    assert go() == {"whole": "W", "things": things(n1="a", n2="b", n3="c")}
    label, messages, schema = calls[1]
    assert label == "step.retry" and list(schema["properties"]) == ["things"]
    assert schema["properties"]["things"]["items"]["properties"]["number"]["enum"] == [2] and "2" in messages[-1]["content"]


def test_answers_only_out_of_order_are_not_asked_for():
    go, calls = ask({"whole": "W", "things": things(n2="b", n1="a", n3="c")})
    assert go()["things"] == things(n1="a", n2="b", n3="c") and len(calls) == 1


@pytest.mark.parametrize("first", [None, {"whole": "", "things": things(n1="a", n2="b", n3="c")}])
def test_trouble_elsewhere_asks_for_all_of_it(first):
    good = {"whole": "W", "things": things(n1="a", n2="b", n3="c")}
    go, calls = ask(first, good)
    assert go() == good and calls[1][1:] == calls[0][1:]


def test_a_second_ask_that_fails_ends_as_before():
    go, _ = ask({"whole": "W", "things": things(n1="a", n3="c")}, {"things": things(n2=" ")})
    with pytest.raises(vrel.CallFailed):
        go()
