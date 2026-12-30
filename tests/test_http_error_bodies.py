"""Server refusals retain their details without changing retry behavior."""
import io
import sys
import urllib.error
import urllib.request
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_chronicler as chronicler
import venus_currents as currents
import venus_memory as memory


def refusal(body):
    return urllib.error.HTTPError("http://localhost/api", 503, "Unavailable", {}, io.BytesIO(body))


@pytest.mark.parametrize("retry", [False, True])
@pytest.mark.parametrize("body, expected", [(b"model missing \xff", "model missing \ufffd"), (b"", "")])
def test_answer_keeps_http_error_and_body(monkeypatch, retry, body, expected):
    error = refusal(body)
    calls = []

    def fail(*args, **kwargs):
        calls.append(1)
        if retry and len(calls) == 1:
            raise TimeoutError()
        raise error

    monkeypatch.setattr(urllib.request, "urlopen", fail)
    monkeypatch.setattr(currents, "_wait_for_unload", lambda request: None)
    with pytest.raises(urllib.error.HTTPError) as caught:
        currents._answer(object())
    assert caught.value is error and error.code == 503
    assert str(error) == "HTTP Error 503: Unavailable" + (f": {expected}" if expected else "")
    assert len(calls) == 1 + retry and currents.was_cut_off(error)


def test_embedding_refusal_retains_type_code_and_capped_body(monkeypatch):
    error = refusal(b"x" * 3000)
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **kw: (_ for _ in ()).throw(error))
    with pytest.raises(RuntimeError, match="embed call failed") as caught:
        memory.OllamaEmbedder().embed(["hello"])
    assert caught.value.__cause__ is error and error.code == 503
    assert str(error) == "HTTP Error 503: Unavailable: " + "x" * 2000
    assert str(error) in str(caught.value) and currents.was_cut_off(caught.value)


def test_chronicler_reports_refusal_without_retry():
    error = refusal(b"")
    calls = []

    def caller(*args):
        calls.append(args[0])
        raise error

    with pytest.raises(RuntimeError) as caught:
        chronicler._call_with_one_retry(caller, "record", [], {}, lambda _: [])
    assert str(caught.value) == "Ollama request was refused during record: HTTP Error 503: Unavailable"
    assert caught.value.__cause__ is error and currents.was_cut_off(caught.value)
    assert calls == ["record"]
