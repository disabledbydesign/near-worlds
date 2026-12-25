"""Gemma froze on Venus once: every call hung until five quiet minutes let the model unload. A frozen Gemma is left
alone and asked once more. A pause, when the gate holds our calls because someone else needs the machine, is never
taken for a freeze. The stand-in gate answers over real sockets the way the one on Venus does: a held call gets a blank
every so often, and a call that has been let through gets nothing until the reply."""
import json
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import venus_currents as vcurrents  # noqa: E402

SILENCE = 0.6  # stands for the 20 minutes
DRIP = 0.05    # stands for the gate's 10 seconds
REPLY = {"message": {"content": "the lamp ticks"}, "done_reason": "stop"}
LOADED, UNLOADED = [{"name": "gemma4:26b"}], []


class Gate:
    """`calls` says what happens to each call in turn: ("silent", s), ("paused", s), ("reply", body), ("status", n),
    ("dead",). `loaded` is what each look at the loaded models finds, the last one for good; None is no answer."""

    def __init__(self, calls, loaded=(UNLOADED,)):
        self.calls, self.loaded, self.seen, self.bodies = list(calls), list(loaded), [], []
        self.closing = threading.Event()
        gate = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args):
                pass

            def do_GET(self):
                gate.seen.append(self.path)
                models = gate.loaded.pop(0) if len(gate.loaded) > 1 else gate.loaded[0]
                self.whole(503, {}) if models is None else self.whole(200, {"models": models})

            def do_POST(self):
                gate.seen.append(self.path)
                gate.bodies.append(self.rfile.read(int(self.headers["Content-Length"])))
                self.started = False
                try:
                    for step in gate.calls.pop(0):
                        getattr(self, step[0])(*step[1:])
                except OSError:
                    pass  # the caller left

            def whole(self, status, body):
                data = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def chunk(self, data):
                self.wfile.write(b"%x\r\n%s\r\n" % (len(data), data))
                self.wfile.flush()

            def silent(self, seconds):
                gate.closing.wait(seconds)

            def paused(self, seconds):
                if not self.started:
                    self.send_response(200)
                    self.send_header("Transfer-Encoding", "chunked")
                    self.end_headers()
                    self.started = True
                end = time.monotonic() + seconds
                while time.monotonic() < end and not gate.closing.wait(DRIP):
                    self.chunk(b" ")

            def reply(self, body):
                if not self.started:
                    return self.whole(200, body)
                self.chunk(json.dumps(body).encode())
                self.wfile.write(b"0\r\n\r\n")

            def status(self, number):
                self.whole(number, {"error": "no"})

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.host = f"http://127.0.0.1:{self.server.server_port}"

    def ask(self):
        return vcurrents.call_ollama("gemma4:26b", [{"role": "user", "content": "what do you hear?"}], 65536, 0.8, False,
                                     host=self.host)

    @property
    def chats(self):
        return self.seen.count("/api/chat")

    @property
    def looks(self):
        return self.seen.count("/api/ps")


@pytest.fixture
def gate(monkeypatch):
    monkeypatch.setattr(vcurrents, "SILENCE_SECONDS", SILENCE)
    monkeypatch.setattr(vcurrents, "UNLOAD_SECONDS", 0.4)
    monkeypatch.setattr(vcurrents, "UNLOAD_POLL_SECONDS", 0.05)
    made = []

    def make(calls, **kw):
        made.append(Gate(calls, **kw))
        return made[-1]
    yield make
    for g in made:
        g.closing.set()
        g.server.shutdown()
        g.server.server_close()


ANSWERS = [("reply", REPLY)]
FROZEN = [("silent", 10)]


def test_a_long_pause_is_waited_out(gate):
    g = gate([[("paused", SILENCE * 3), *ANSWERS]])
    assert g.ask() == REPLY
    assert g.chats == 1 and g.looks == 0


def test_a_pause_that_cuts_into_a_call_is_waited_out(gate):
    g = gate([[("silent", SILENCE / 2), ("paused", SILENCE * 3), *ANSWERS]])
    assert g.ask() == REPLY
    assert g.chats == 1 and g.looks == 0


def test_a_frozen_gemma_is_left_quiet_until_it_unloads_and_asked_once_more(gate):
    g = gate([FROZEN, ANSWERS], loaded=[LOADED, LOADED, LOADED, UNLOADED])
    assert g.ask() == REPLY
    assert g.seen == ["/api/chat", *["/api/ps"] * 4, "/api/chat"]
    assert g.bodies[0] == g.bodies[1] and b"keep_alive" not in g.bodies[0]


def test_a_second_freeze_stops_the_night(gate):
    g = gate([FROZEN, FROZEN, ANSWERS])
    with pytest.raises(TimeoutError) as caught:
        g.ask()
    assert vcurrents.was_cut_off(caught.value) and g.chats == 2


@pytest.mark.parametrize("loaded", [[LOADED, UNLOADED], [LOADED], [None]], ids=["unloaded", "still loaded", "no telling"])
def test_a_pause_that_begins_while_gemma_is_left_quiet_never_stops_the_night(gate, loaded):
    """Whatever the look at the models finds, the call goes back to the gate, which holds it until the pause is over."""
    g = gate([FROZEN, [("paused", SILENCE * 3), *ANSWERS]], loaded=loaded)
    assert g.ask() == REPLY
    assert g.chats == 2


def test_an_error_is_not_a_freeze(gate):
    g = gate([[("status", 500)], ANSWERS])
    with pytest.raises(urllib.error.HTTPError):
        g.ask()
    assert g.seen == ["/api/chat"]


def test_a_venus_that_cannot_be_reached_is_not_a_freeze(gate, monkeypatch):
    asked = []

    def unreachable(request, timeout):
        asked.append(request)
        raise urllib.error.URLError(TimeoutError("timed out"))
    monkeypatch.setattr(urllib.request, "urlopen", unreachable)
    with pytest.raises(urllib.error.URLError):
        gate([]).ask()
    assert len(asked) == 1


def test_blanks_that_stop_coming_are_a_lost_connection_and_not_a_freeze(gate):
    g = gate([[("paused", SILENCE / 2), ("silent", 10)], ANSWERS])
    with pytest.raises(TimeoutError) as caught:
        g.ask()
    assert vcurrents.was_cut_off(caught.value) and g.seen == ["/api/chat"]


def test_an_error_told_after_a_pause_is_not_taken_for_a_bad_reply(gate):
    g = gate([[("paused", DRIP * 3), ("reply", {"error": "Ollama did not answer"})], ANSWERS])
    with pytest.raises(ConnectionError, match="did not answer") as caught:
        g.ask()
    assert vcurrents.was_cut_off(caught.value) and g.chats == 1
