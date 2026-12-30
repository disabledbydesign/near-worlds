"""Step 2 of the episode pipeline: read one day of activity into Venus's currents, as metaphor in steps.

    python tools/venus_currents.py --day 2026-11-29                  # latest step-1 record
    python tools/venus_currents.py --day 2026-11-29 --seed 7         # fix the domain dice
    python tools/venus_currents.py --day 2026-11-29 --dry-run        # build the shape call's input only
    python tools/venus_currents.py --rerender <run folder name>      # redo the handoff and checks

Takes one day (05:00 to 05:00) from a step-1 record, builds a structured input packet, and makes
three local model calls through Ollama (docs/pilot7-build-plan.md §2 A4 and §9.1-§9.4), each blind
to what it does not need:
  1 the shape    (prompts/roles/currents-shape.md) reads the day's items only and traces each
                 stretch as bare movement.
  2 the vehicle  (prompts/roles/currents-vehicle.md) sees only the bare patterns and three far
                 places per pattern, rolled by code from prompts/metaphor-domains.toml.
  3 the telling  (prompts/roles/currents-telling.md) sees only the chosen scenes (place, palette,
                 beats, scene, trace), never a word of Call 1, and writes the current cards.

Each run folder in private/venus-currents/ (git-ignored) holds what passes between the calls:
  1-shape-input.txt, 1-shape-reply.json        the shape call's exact input and accepted reply
  2-vehicle-input.txt, 2-vehicle-reply.json    the same for the vehicle call
  3-telling-input.txt, 3-telling-reply.json    the same for the telling call
  day-on-venus.json      exactly what step 3 receives: {"venus_currents": [cards]}
  currents-metadata.json each card's item ids, scale, movement family and domain (never shown to a model)
Checks, every raw reply, the dice and the run record go to private/diagnostics/venus-currents/.
"""
from __future__ import annotations

import argparse
import copy
import contextlib
import datetime as dt
import http.client
import json
import os
import random
import re
import sys
import time
import tomllib
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config  # noqa: E402
import venus_activity as va  # noqa: E402
import venus_growth_contract as vgrowth  # noqa: E402
from venus_http import include_error_body  # noqa: E402

REPO = va.REPO
PROMPTS = REPO / "prompts"
ROLES = PROMPTS / "roles"
DOMAINS_FILE = PROMPTS / "metaphor-domains.toml"
BLOCK_TEXT_FILE = PROMPTS / "block-text.toml"
BLOCK_SECTION = "currents_metaphor"
OUTPUT = REPO / "private" / "venus-currents"          # what is passed on: for review
DIAGNOSTICS = REPO / "private" / "diagnostics" / "venus-currents"  # checks and raw data: for code
SHAPE, VEHICLE, TELLING = "1-shape", "2-vehicle", "3-telling"
ROLE_FILES = {SHAPE: "currents-shape", VEHICLE: "currents-vehicle", TELLING: "currents-telling"}
INPUT_FILE, HANDOFF_FILE = f"{SHAPE}-input.txt", "day-on-venus.json"
METADATA_FILE, STATE_FILE = "currents-metadata.json", "state.json"
DAY_STARTS = 5  # hour: work after midnight belongs to the day before

# The only vehicle fields that cross the blind wall into the telling call (§9.3).
TELLING_FIELDS = ("chosen", "sensory_palette", "beats", "the_scene", "leftover_trace")
CARD_FIELDS = ("told_as", "name", "what_happens", "small_details", "left_behind")

LIGHT = ("light_playful", "quiet_homely", "lush_strange")
HEAVY = ("slow_change", "weather_tide")
REGISTERS = LIGHT + HEAVY
LIGHT_FAMILIES = ("wandering_or_browsing", "tuning_or_tinkering", "sudden_shift")
SEASONS = ("spring", "summer", "autumn", "winter")


class StepTwoError(RuntimeError):
    """A metaphor call could not give a usable reply, even after its one retry."""


# ---------- settings and prompt files ----------

CURRENTS_DEFAULTS = {
    "domain_cooldown_nights": 6,
    "season_boost": 1.5,
    "any_season_weight": 1.0,
    "off_season_weight": 0.2,
    "recent_use_window": 30,
    "recent_use_factor": 0.25,
    "hemisphere": "north",
    "season_override": "",
    "domain_distance_guard": False,
    "domain_distance_ceiling": 0.75,
    "domain_distance_max_tries": 3,
}


def currents_settings() -> dict:
    """Merged [currents] config (Pilot 7 A4)."""
    settings = {**CURRENTS_DEFAULTS, **config._merged_section("currents")}
    nights = settings["domain_cooldown_nights"]
    if type(nights) is not int or nights < 0:
        raise ValueError("[currents].domain_cooldown_nights must be a nonnegative integer")
    for key in ("season_boost", "any_season_weight", "off_season_weight"):
        if type(settings[key]) not in (int, float) or settings[key] <= 0:
            raise ValueError(f"[currents].{key} must be a positive number")
    window = settings["recent_use_window"]
    if type(window) is not int or window < 0:
        raise ValueError("[currents].recent_use_window must be a nonnegative integer")
    factor = settings["recent_use_factor"]
    if type(factor) not in (int, float) or not 0 < factor <= 1:
        raise ValueError("[currents].recent_use_factor must be a number above 0 and at most 1")
    if settings["hemisphere"] not in ("north", "south"):
        raise ValueError('[currents].hemisphere must be "north" or "south"')
    if settings["season_override"] not in ("", *SEASONS):
        raise ValueError('[currents].season_override must be "" or one of ' + ", ".join(SEASONS))
    if not isinstance(settings["domain_distance_guard"], bool):
        raise ValueError("[currents].domain_distance_guard must be true or false")
    ceiling = settings["domain_distance_ceiling"]
    if type(ceiling) not in (int, float) or not 0 < ceiling <= 1:
        raise ValueError("[currents].domain_distance_ceiling must be greater than 0 and at most 1")
    tries = settings["domain_distance_max_tries"]
    if type(tries) is not int or tries < 0:
        raise ValueError("[currents].domain_distance_max_tries must be a nonnegative integer")
    return settings


def season_for(day: dt.date, hemisphere: str = "north", override: str = "") -> str:
    """The meteorological season of the day packet's date. Computed in memory only."""
    if override:
        return override
    month = day.month if hemisphere == "north" else (day.month + 5) % 12 + 1  # six months on
    return SEASONS[(month % 12) // 3 - 1]  # Mar-May spring ... Dec-Feb winter


def block_text() -> dict:
    return tomllib.loads(BLOCK_TEXT_FILE.read_text(encoding="utf-8"))[BLOCK_SECTION]


def fill(key: str, **values) -> str:
    """One [currents_metaphor] line, every {slot} filled. Fails loudly on a missing slot."""
    template = block_text()[key]
    needed = set(re.findall(r"\{(\w+)\}", template))
    if needed - set(values):
        raise ValueError(f"block-text.toml [{BLOCK_SECTION}] {key} needs {sorted(needed - set(values))}")
    for name, value in values.items():
        template = template.replace("{" + name + "}", str(value))
    return template


def role_prompt(call: str) -> str:
    text = (ROLES / f"{ROLE_FILES[call]}.md").read_text(encoding="utf-8")
    return text.replace("{handle}", va.load_settings()["handle"]) if call == SHAPE else text


def role_schema(call: str) -> dict:
    return json.loads((ROLES / f"{ROLE_FILES[call]}.schema.json").read_text(encoding="utf-8"))


def shape_schema(item_count: int) -> dict:
    """§9.1's schema; a thin day (under three items) asks for as many stretches as it has items."""
    schema = role_schema(SHAPE)
    stretches = schema["properties"]["stretches"]
    stretches["minItems"] = min(stretches["minItems"], max(1, item_count))
    return schema


def exact_schema(call: str, key: str, n: int) -> dict:
    schema = role_schema(call)
    schema["properties"][key]["minItems"] = schema["properties"][key]["maxItems"] = n
    return schema


def load_domains(path: Path | None = None) -> list[dict]:
    domains = tomllib.loads((path or DOMAINS_FILE).read_text(encoding="utf-8"))["domains"]
    texts = set()
    for d in domains:
        if not d.get("text") or d.get("register") not in REGISTERS or not d.get("realm") \
                or not d.get("seasons") or any(s not in ("any", *SEASONS) for s in d["seasons"]):
            raise ValueError(f"metaphor-domains.toml: malformed domain {d!r}")
        if d["text"] in texts:
            raise ValueError(f"metaphor-domains.toml: {d['text']!r} appears twice")
        texts.add(d["text"])
    return domains


# ---------- input packet ----------

SOURCE_NAMES = {"claude_code": "Claude (in Claude Code)", "codex": "Codex",
                "antigravity": "Gemini (in Antigravity)", "claude_memory": "Claude's memory notes",
                "git": "git", "controlled_drift": "Controlled Drift (planning system)"}


def day_window(day: dt.date):
    start = dt.datetime.combine(day, dt.time(DAY_STARTS)).astimezone()
    return start, start + dt.timedelta(days=1)


def short_thread(thread: str) -> str:
    parts = [p for p in re.split(r"[\\/]", thread) if p and p not in ("~", "C:")]
    return "/".join(parts[-2:]) if parts else "home folder"


def build_packet(record: dict, day: dt.date) -> dict:
    """The day's saved packet. `background` is kept for the record; no model reads it any more."""
    start, end = day_window(day)
    items, late = [], False
    chosen = [i for i in record["items"] if start <= va.parse_time(i["time"]) < end]
    for n, item in enumerate(chosen, 1):
        t = va.parse_time(item["time"])
        meta = item.get("meta", {})
        automated = bool(meta.get("automated"))
        if t.hour < DAY_STARTS and not automated:
            late = True
        entry = {"id": f"i{n:02d}", "time": t.strftime("%H:%M"), "source": SOURCE_NAMES.get(item["source"], item["source"]), "kind": item["kind"],
                 "where": short_thread(item["thread"]), "text": item["text"]}
        if item["kind"] == "work_session":
            entry.update(automated=automated, messages_typed=meta.get("owner_messages"),
                         replies=meta.get("assistant_messages"))
        if item["kind"] == "commit":
            entry["files_changed"] = len(meta.get("files", []))
        entry["record_ref"] = item["ref"]
        items.append(entry)
    standing = record.get("standing_context", {})
    keep = lambda row, keys: {k: row.get(k) for k in keys if row.get(k) not in (None, "", [])}
    background = {
        "goals": [keep(g, ("name", "status", "engagement", "horizon", "reaching_for", "context", "barriers", "resolution"))
                  for g in standing.get("goals", []) if g.get("name")],
        "projects": [keep(p, ("name", "engagement", "parent", "goals", "context"))
                     for p in standing.get("projects", []) if p.get("name") and p.get("engagement") != "Done"],
        "strategies": [keep(s, ("name", "status", "what_for")) for s in standing.get("strategies", [])],
        "focus_period": standing.get("focus_period", []),
    }
    return {"day": day.isoformat(), "day_runs": f"{DAY_STARTS:02d}:00 to {DAY_STARTS:02d}:00 the next morning",
            "background": background, "late_night": late, "item_count": len(items), "items": items}


def model_view(packet: dict) -> list:
    """What the shape call sees: the day's items, in step 1's order, without record references.
    No background (goals, projects), no date."""
    items = json.loads(json.dumps(packet.get("items", [])))
    for item in items:
        item.pop("record_ref", None)
    return items


def shape_messages(packet: dict) -> list:
    return [{"role": "system", "content": role_prompt(SHAPE)},
            {"role": "user", "content": fill("shape_user_intro") + "\n\n"
                                        + json.dumps(model_view(packet), ensure_ascii=False, indent=1)}]


def vehicle_input(stretches: list, rolls: list) -> list:
    """Per stretch exactly: pattern, movement_family, the_pattern, how_it_ended, the three rolled places.
    Never item ids, scale or day text."""
    return [{"pattern": n, "movement_family": s["movement_family"], "the_pattern": s["the_pattern"],
             "how_it_ended": s["how_it_ended"], "places_the_dice_turned_up": [d["text"] for d in roll["domains"]]}
            for n, (s, roll) in enumerate(zip(stretches, rolls), 1)]


def vehicle_messages(stretches: list, rolls: list) -> list:
    return [{"role": "system", "content": role_prompt(VEHICLE)},
            {"role": "user", "content": fill("vehicle_user_intro") + "\n\n"
                                        + json.dumps(vehicle_input(stretches, rolls), ensure_ascii=False, indent=1)}]


def telling_input(vehicles: list) -> list:
    """The blind wall: only the vehicle-world fields cross into the telling call."""
    return [{k: v.get(k) for k in TELLING_FIELDS} for v in vehicles]


def telling_messages(vehicles: list) -> list:
    return [{"role": "system", "content": role_prompt(TELLING)},
            {"role": "user", "content": fill("telling_user_intro") + "\n\n"
                                        + json.dumps(telling_input(vehicles), ensure_ascii=False, indent=1)}]


# ---------- model call ----------

# A constrained reply can fall into a repetition loop inside a JSON string and run until the whole
# context is full (pilot5 episode 3: 52,000 tokens, 31 minutes, cut-off JSON). Real replies seen so
# far stay under about 3,500 tokens, so this is generous headroom, not a style limit.
MAX_OUTPUT_TOKENS = 12288
MAX_LENGTH_RETRIES = 2


_RUN = None  # the saved-reply run while a script is inside resumable()


@contextlib.contextmanager
def resumable():
    """Save each model reply as it arrives, so rerunning the same command after a halt reuses them.

    Uses an optional test_outputs.py helper from [venus].test_outputs_dir (or VENUS_TEST_OUTPUTS_DIR)
    and does nothing when none is configured. Saved copies are deleted when the block ends normally,
    so a finished trial is never reused."""
    global _RUN
    configured = os.environ.get("VENUS_TEST_OUTPUTS_DIR") or va.load_settings().get("test_outputs_dir") or ""
    if not configured:
        yield
        return
    folder = va.expand(configured)
    if not (folder / "test_outputs.py").is_file():
        yield
        return
    if str(folder) not in sys.path:
        sys.path.append(str(folder))
    import test_outputs
    with test_outputs.session("near-worlds") as run:
        _RUN = run
        try:
            yield
        finally:
            _RUN = None


# The model could not be reached, never answered, or broke off partway: the run was cut off, and nothing is wrong with
# what it made. No step may take one of these for a bad reply, ask again or go on without it.
CUT_OFF = (urllib.error.URLError, ConnectionError, TimeoutError, http.client.HTTPException)


def was_cut_off(exc: BaseException | None) -> bool:
    while exc is not None:
        if isinstance(exc, CUT_OFF):
            return True
        exc = exc.__cause__  # the chronicler reports a lost connection as its own error
    return False


def keep(label: str, make):
    """A value such as a fresh dice seed that a rerun has to get back unchanged."""
    return make() if _RUN is None else _RUN.call({"keep": label}, make)


PROSE = "prose"   # in place of a schema: whatever it writes, in no form at all


def call_ollama(model: str, messages: list, num_ctx: int, temperature: float, think: bool,
                host: str = "http://127.0.0.1:11434", schema: dict | str | None = None) -> dict:
    """One reply: JSON, in the shape of `schema` if there is one. With PROSE for a schema, whatever it writes."""
    body = {"model": model, "messages": messages, "format": schema or "json", "stream": False, "think": think,
            "truncate": False, "shift": False,
            "options": {"num_ctx": num_ctx, "temperature": temperature, "num_predict": MAX_OUTPUT_TOKENS}}
    if schema == PROSE:
        del body["format"]
    request = urllib.request.Request(f"{host}/api/chat", data=json.dumps(body).encode("utf-8"),
                                     headers={"Content-Type": "application/json"})
    began = time.monotonic()
    reply = _send(request) if _RUN is None else _RUN.call({"host": host, "body": body}, lambda: _send(request))
    _keep_call(messages, schema, temperature, reply, round(time.monotonic() - began, 1))
    return reply


# Every call of a pilot night, kept whole beside the night: what was sent, what came back, and how long the reading and the
# writing took. A call kept this way can be asked again with one piece taken out, to see whether anything is lost.
_CALLS: Path | None = None
_LABEL = ""


@contextlib.contextmanager
def keeping_calls():
    """Inside this, keep_calls_in() says where; on the way out, nothing more is kept."""
    global _CALLS
    try:
        yield
    finally:
        _CALLS = None


def keep_calls_in(folder: Path) -> None:
    global _CALLS
    _CALLS = folder


def about_to_ask(label: str) -> None:
    """The name of the next call, for the record."""
    global _LABEL
    _LABEL = label


def _keep_call(messages: list, schema: dict | str | None, temperature: float, reply: dict, seconds: float) -> None:
    global _LABEL
    label, _LABEL = _LABEL, ""
    if _CALLS is None:
        return
    _CALLS.mkdir(parents=True, exist_ok=True)
    number = len(list(_CALLS.glob("*.json"))) + 1
    (_CALLS / f"{number:03d}.json").write_text(json.dumps(
        {"label": label or (schema if schema == PROSE else "+".join(list((schema or {}).get("properties") or {})[:3])) or "unnamed", "seconds": seconds, "temperature": temperature,
         "messages": messages, "schema": schema, "reply": reply}, ensure_ascii=False), encoding="utf-8")


# While the gate on Venus holds a call back for someone else's sake, it sends a blank every ten seconds. A call it has
# let through gets nothing until the reply. So not one byte in all this time was never a pause: Gemma has frozen.
SILENCE_SECONDS = 1200
# A frozen Gemma unloads by itself after five minutes with no calls, and the next call loads it fresh.
UNLOAD_SECONDS = 420
UNLOAD_POLL_SECONDS = 15


def _send(request) -> dict:
    for attempt in range(MAX_LENGTH_RETRIES + 1):
        result = _answer(request)
        if result.get("done_reason") != "length":
            return result
        print(f"  [model reply hit the {MAX_OUTPUT_TOKENS}-token cap (attempt {attempt + 1}); "
              + ("retrying]" if attempt < MAX_LENGTH_RETRIES else "giving up]"), flush=True)
    return result  # still cut off: callers see invalid JSON and handle it as before


def _answer(request) -> dict:
    """The reply to one call. If Gemma freezes, leave it alone until it unloads, then ask once more, and only once.

    Not covered: once a pause has begun sending blanks, they go on while the call runs, so a freeze straight after a
    pause is waited on for good."""
    try:
        try:
            response = urllib.request.urlopen(request, timeout=SILENCE_SECONDS)
        except TimeoutError:  # sent, and not one byte back; a Venus that cannot be reached is a URLError, and stops here
            print(f"  [no sign of Gemma in {SILENCE_SECONDS // 60} minutes; leaving it quiet until it unloads, "
                  "then asking once more]", flush=True)
            _wait_for_unload(request)
            # Always back through the gate: if it has paused by now, it holds this call like any other.
            response = urllib.request.urlopen(request, timeout=SILENCE_SECONDS)
    except urllib.error.HTTPError as exc:
        include_error_body(exc)
        raise
    with response:
        result = json.loads(response.read().decode("utf-8"))
    if "error" in result and "message" not in result:
        # Once a pause has begun an answer, the gate can only report a failure inside it.
        raise ConnectionError(f"Gemma's reply was an error: {result['error']}")
    return result


def _wait_for_unload(request) -> None:
    """Make no model calls until nothing is loaded, or the time is up. Asking what is loaded does not keep it loaded."""
    url = urllib.parse.urljoin(request.full_url, "/api/ps")
    end = time.monotonic() + UNLOAD_SECONDS
    while time.monotonic() < end:
        time.sleep(UNLOAD_POLL_SECONDS)
        try:
            with urllib.request.urlopen(url, timeout=10) as response:
                if json.loads(response.read().decode("utf-8")).get("models") == []:
                    return
        except (*CUT_OFF, ValueError):
            pass  # no telling yet; keep quiet


def model_input_text(messages) -> str:
    return "\n\n".join(f"===== {m['role']} =====\n{m['content']}" for m in messages) + "\n"


def _content(response: dict) -> str:
    return (response.get("message") or {}).get("content") or ""


def _parse(response: dict, schema: dict):
    """(parsed reply, None) or (None, what was wrong)."""
    if response.get("done_reason") == "length":
        return None, "cut off at the output-token cap"
    try:
        parsed = json.loads(_content(response))
    except ValueError as exc:
        return None, f"{type(exc).__name__}: {exc}"
    errors = vgrowth.validate_schema(parsed, schema)
    return (None, "; ".join(map(str, errors))) if errors else (parsed, None)


def _write_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


class _Calls:
    """Runs the three calls and keeps every attempt's exact input and raw reply on disk."""

    def __init__(self, caller, out: Path, diag: Path):
        self.caller, self.out, self.diag = caller, out, diag
        self.attempts: dict[str, list] = {}

    def send(self, call: str, messages: list, schema: dict) -> dict:
        response = self.caller(messages, schema)
        self.attempts.setdefault(call, []).append({"messages": messages, "response": response})
        _write_json(self.diag / f"{call}-attempts.json", self.attempts[call])
        _write_json(self.diag / f"{call}-raw-response.json", response)
        (self.out / f"{call}-input.txt").write_text(model_input_text(messages), encoding="utf-8")
        return response

    def ask(self, call: str, messages: list, schema: dict, log: dict):
        """One call, with one parse_retry if the reply is not JSON of the right shape or was cut off."""
        response = self.send(call, messages, schema)
        parsed, error = _parse(response, schema)
        if error:
            log.setdefault("parse_retries", []).append({"call": call, "error": error})
            messages = messages + [{"role": "assistant", "content": _content(response)},
                                   {"role": "user", "content": fill("parse_retry")}]
            response = self.send(call, messages, schema)
            parsed, error = _parse(response, schema)
            if error:
                raise StepTwoError(f"{call}: no usable reply after the retry ({error})")
        return parsed, messages, response

    def retry(self, call: str, messages: list, response: dict, text: str, schema: dict):
        """One content retry after a usable reply: (parsed or None, messages, response, error)."""
        messages = messages + [{"role": "assistant", "content": _content(response)}, {"role": "user", "content": text}]
        response = self.send(call, messages, schema)
        parsed, error = _parse(response, schema)
        return parsed, messages, response, error

    def accept(self, call: str, messages: list, parsed: dict) -> None:
        (self.out / f"{call}-input.txt").write_text(model_input_text(messages), encoding="utf-8")
        _write_json(self.out / f"{call}-reply.json", parsed)


def _stats(response: dict) -> dict:
    return {"prompt_tokens": response.get("prompt_eval_count") or 0, "output_tokens": response.get("eval_count"),
            "finished_normally": response.get("done_reason") == "stop",
            "seconds": round((response.get("total_duration") or 0) / 1e9, 1)}


# ---------- domain rolls (§9.4) ----------

def load_history(roots) -> list:
    """Earlier nights' chosen domains, from machinery's own saved step-2 metadata (never world/).
    One entry per day: the most recently written run of that day."""
    by_day: dict[str, tuple] = {}
    for root in roots:
        root = Path(root)
        if not root.is_dir():
            continue
        for path in root.rglob(METADATA_FILE):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except ValueError:
                continue
            day = data.get("day")
            if not isinstance(day, str):
                continue
            mtime = path.stat().st_mtime
            if day not in by_day or mtime > by_day[day][0]:
                by_day[day] = (mtime, [c.get("domain") for c in data.get("venus_currents", []) if c.get("domain")])
    return [{"day": day, "domains": domains} for day, (_, domains) in sorted(by_day.items())]


def _plan(family: str, scale: str):
    """Register limits per slot, and caps over the three (rule 4)."""
    if family == "waiting_or_simmering":
        slots = [("quiet_homely",), ("slow_change", "lush_strange"), LIGHT]
    elif family in ("gathering_or_sorting", "handing_on_or_clearing"):
        slots = [("light_playful", "quiet_homely"), ("lush_strange", "slow_change"), REGISTERS]
    elif family == "snag_and_detour":
        slots = [("light_playful", "quiet_homely"), REGISTERS, REGISTERS]
    else:  # wandering_or_browsing, tuning_or_tinkering, sudden_shift
        slots = [LIGHT, LIGHT, REGISTERS]
    max_heavy = 1 if family in LIGHT_FAMILIES or scale == "passing" else 3
    return slots, max_heavy, 1  # at most one weather_tide on every stretch


class DistanceGuard:
    """Optional: compare each rolled place with the day's item texts and last night's chosen places
    (local nomic-embed-text on the CPU), and turn away a place closer than the ceiling."""

    def __init__(self, embedder, day_texts: list, previous_domains: list, ceiling: float):
        self.embedder, self.ceiling = embedder, ceiling
        self.references = [t[:2000] for t in [*day_texts, *previous_domains] if t]
        self.vectors = embedder.embed(self.references) if self.references else []

    def score(self, text: str) -> float:
        import venus_memory as vm
        if not self.vectors:
            return 0.0
        vector = self.embedder.embed([text])[0]
        return round(max(vm.cosine_similarity(vector, ref) for ref in self.vectors), 4)


def roll_domains(stretches: list, pool: list, *, rng: random.Random, day: str, history: list, settings: dict,
                 season: str, guard: DistanceGuard | None = None) -> tuple[list, dict]:
    """Three far places per stretch, by rules 1-5 of §9.4 (and 6 when the guard is on).
    Recent use (Gemini brief 21, the Human's decision): a place chosen on one of the last
    `recent_use_window` activity nights rolls at `recent_use_factor ** heat`, where each earlier
    choice at age a (1 = the previous activity night) adds (window - a) / window to its heat.
    Only chosen places count; the weight multiplies the season weight inside each bucket."""
    earlier = sorted({h["day"] for h in history if h["day"] < day}, reverse=True)
    cooldown_days = set(earlier[:settings["domain_cooldown_nights"]])
    window, factor = settings["recent_use_window"], settings["recent_use_factor"]
    age_of = {d: i for i, d in enumerate(earlier[:window], 1)}
    use_ages: dict[str, list] = {}
    for h in history:
        if h["day"] in age_of:
            for d in h["domains"]:
                use_ages.setdefault(d, []).append(age_of[h["day"]])
    cooldown = {d for h in history if h["day"] in cooldown_days for d in h["domains"]}
    last_used: dict[str, str] = {}
    for h in history:
        if h["day"] < day:
            for d in h["domains"]:
                last_used[d] = max(last_used.get(d, ""), h["day"])

    def season_weight(d):
        if season in d["seasons"]:
            return settings["season_boost"]
        return settings["any_season_weight"] if "any" in d["seasons"] else settings["off_season_weight"]

    def recency_weight(d):
        ages = use_ages.get(d["text"], [])
        return factor ** sum((window - a) / window for a in ages) if ages else 1.0

    def weight(d):
        return season_weight(d) * recency_weight(d)

    used_tonight: set[str] = set()
    log = {"season": season, "cooldown_days": sorted(cooldown_days), "cooled_domains": sorted(cooldown),
           "recent_use": {"window": window, "factor": factor},
           "relaxed": [], "least_recently_used": [], "distances": []}

    def pick(registers, realms, exclude):
        base = [d for d in pool if d["register"] in registers and d["realm"] not in realms
                and d["text"] not in used_tonight and d["text"] not in exclude]
        fresh, source = [d for d in base if d["text"] not in cooldown], "fresh"
        if not fresh and base:
            oldest = min(last_used.get(d["text"], "") for d in base)
            fresh, source = [d for d in base if last_used.get(d["text"], "") == oldest], "least_recently_used"
        if not fresh:
            return None, None
        return rng.choices(fresh, weights=[weight(d) for d in fresh])[0], source

    rolls = []
    for n, stretch in enumerate(stretches, 1):
        slots, max_heavy, max_wt = _plan(stretch.get("movement_family"), stretch.get("scale"))
        picked = []
        for slot in slots:
            def allowed(registers):
                regs = set(registers)
                if sum(p["register"] == "weather_tide" for p in picked) >= max_wt:
                    regs.discard("weather_tide")
                if sum(p["register"] in HEAVY for p in picked) >= max_heavy:
                    regs -= set(HEAVY)
                return regs
            realms = {p["realm"] for p in picked}
            tried, choice, source = [], None, None
            for attempt in range(1 + (settings["domain_distance_max_tries"] if guard else 0)):
                exclude = {t["domain"]["text"] for t in tried}
                choice, source = pick(allowed(slot), realms, exclude)
                if choice is None:  # the bucket is empty even counting cooled places: widen the register
                    choice, source = pick(allowed(REGISTERS), realms, exclude)
                    if choice is not None:
                        log["relaxed"].append({"pattern": n, "wanted": list(slot), "got": choice["register"]})
                if choice is None:
                    break
                if guard is None:
                    break
                score = guard.score(choice["text"])
                log["distances"].append({"pattern": n, "domain": choice["text"], "closest_similarity": score,
                                         "turned_away": score > guard.ceiling})
                tried.append({"domain": choice, "source": source, "score": score})
                if score <= guard.ceiling:
                    break
            if guard is not None and tried and tried[-1]["score"] > guard.ceiling:
                best = min(tried, key=lambda t: t["score"])  # every try was too close: keep the farthest
                choice, source = best["domain"], best["source"]
            if choice is None:
                raise StepTwoError(f"no far place left to roll for pattern {n}")
            if source == "least_recently_used":
                log["least_recently_used"].append({"pattern": n, "domain": choice["text"]})
            used_tonight.add(choice["text"])
            picked.append({**choice, "season_weight": season_weight(choice),
                           "recency_weight": round(recency_weight(choice), 4),
                           "recent_use_ages": sorted(use_ages.get(choice["text"], [])),
                           "weight": round(weight(choice), 4), "source": source})
        rng.shuffle(picked)  # the slot order says nothing to the vehicle call
        rolls.append({"pattern": n, "movement_family": stretch.get("movement_family"), "scale": stretch.get("scale"),
                      "domains": picked})
    return rolls, log


# ---------- Call 2 and Call 3 matching ----------

def _norm(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip().strip("\"'“”‘’").rstrip(".").strip().casefold()


def order_vehicles(vehicles: list, n: int) -> tuple[list, bool]:
    """Vehicles in pattern order; off numbering falls back to the reply's own order."""
    numbers = [v.get("pattern") for v in vehicles]
    if sorted(numbers) == list(range(1, n + 1)):
        return sorted(vehicles, key=lambda v: v["pattern"]), False
    return list(vehicles), True


def chosen_mismatches(vehicles: list, rolls: list) -> list:
    bad = []
    for n, (v, roll) in enumerate(zip(vehicles, rolls), 1):
        offered = [d["text"] for d in roll["domains"]]
        if _norm(v.get("chosen")) not in {_norm(o) for o in offered}:
            bad.append({"pattern": n, "chosen": v.get("chosen"), "offered": offered})
    return bad


def canonical_chosen(vehicle: dict, roll: dict) -> dict | None:
    return next((d for d in roll["domains"] if _norm(d["text"]) == _norm(vehicle.get("chosen"))), None)


def match_cards(cards: list, expected: list) -> tuple[list, list]:
    """Pair each card with a scene (index into `expected`): by `told_as` first, then by position.
    Returns (scene index per card, mismatches)."""
    free = list(range(len(expected)))
    pairs: list = [None] * len(cards)
    for i, card in enumerate(cards):
        j = next((j for j in free if _norm(expected[j]) == _norm(card.get("told_as"))), None)
        if j is not None:
            pairs[i] = j
            free.remove(j)
    mismatches = []
    for i, card in enumerate(cards):
        if pairs[i] is None:
            pairs[i] = free.pop(0) if free else min(i, len(expected) - 1)
            mismatches.append({"card": i, "name": card.get("name"), "told_as": card.get("told_as"), "expected": expected[pairs[i]]})
    return pairs, mismatches


# ---------- the run ----------

def run_steps(packet: dict, *, caller, out: Path, diag: Path, history_roots=(), num_ctx: int = 65536,
              seed: int | None = None, settings: dict | None = None, embedder=None, domains: list | None = None) -> dict:
    """The three calls for one day. `caller(messages, schema)` returns an Ollama-style response.
    Writes every input and reply, the handoff, the metadata and the checks; returns them."""
    out, diag = Path(out), Path(diag)
    out.mkdir(parents=True, exist_ok=True)
    diag.mkdir(parents=True, exist_ok=True)
    settings = settings or currents_settings()
    seed = random.SystemRandom().randrange(1, 2**31) if seed is None else seed
    rng = random.Random(seed)
    calls = _Calls(caller, out, diag)
    log: dict = {"seed": seed}
    state: dict = {"seed": seed, "log": log}

    # Call 1: the shape
    messages = shape_messages(packet)
    schema = shape_schema(len(packet["items"]))
    shape, messages, response = calls.ask(SHAPE, messages, schema, log)
    calls.accept(SHAPE, messages, shape)
    state["stretches"] = stretches = shape["stretches"]
    log[SHAPE] = _stats(response)

    # The dice
    day = str(packet.get("day") or "")
    try:
        season = season_for(dt.date.fromisoformat(day), settings["hemisphere"], settings["season_override"])
    except ValueError:
        season = settings["season_override"] or "any"
    history = load_history(history_roots)
    guard = None
    if settings["domain_distance_guard"]:
        if embedder is None:
            import venus_memory as vm
            emb = config.embedding_settings()
            embedder = vm.OllamaEmbedder(model=emb["model"], url=emb["url"], num_gpu=0)
        earlier = [h for h in history if h["day"] < day]
        guard = DistanceGuard(embedder, [i.get("text") or "" for i in packet["items"]],
                              earlier[-1]["domains"] if earlier else [], settings["domain_distance_ceiling"])
    rolls, roll_log = roll_domains(stretches, domains or load_domains(), rng=rng, day=day, history=history,
                                   settings=settings, season=season, guard=guard)
    state["rolls"] = rolls
    _write_json(diag / "domain-rolls.json", {"seed": seed, "guard": bool(guard), **roll_log, "rolls": rolls})

    # Call 2: the vehicle
    n = len(stretches)
    messages = vehicle_messages(stretches, rolls)
    schema = exact_schema(VEHICLE, "vehicles", n)
    reply, messages, response = calls.ask(VEHICLE, messages, schema, log)
    vehicles, off = order_vehicles(reply["vehicles"], n)
    bad = chosen_mismatches(vehicles, rolls)
    chosen_log = {"numbering_off": off, "found": bad, "retried": bool(bad), "after_retry": [], "outcome": "clean"}
    if bad:
        # With the numbering off, a pattern cannot be named to the model, so all of them are asked for again.
        numbers = [b["pattern"] for b in bad]
        asked = schema if off else exact_schema(VEHICLE, "vehicles", len(bad))
        if not off:
            asked["properties"]["vehicles"]["items"]["properties"]["pattern"]["enum"] = numbers
        chosen_log["asked_for_all"] = off
        text = "\n\n".join(fill("vehicle_chosen_retry" if off else "vehicle_part", pattern=b["pattern"], chosen=b["chosen"],
                                offered=", ".join(f'"{o}"' for o in b["offered"])) for b in bad)
        parsed, retry_messages, retry_response, error = calls.retry(VEHICLE, messages, response, text, asked)
        if parsed is None:
            chosen_log.update(outcome="retry_unusable", retry_error=error)
        else:
            if not off:
                mended = {v["pattern"]: v for v in parsed["vehicles"] if v["pattern"] in numbers}
                parsed = {**reply, "vehicles": [mended.get(v["pattern"], v) for v in vehicles]}
            reply, messages, response = parsed, retry_messages, retry_response
            vehicles, off = order_vehicles(reply["vehicles"], n)
            chosen_log["numbering_off"] = chosen_log["numbering_off"] or off
            chosen_log["after_retry"] = chosen_mismatches(vehicles, rolls)
            chosen_log["outcome"] = "still_mismatched" if chosen_log["after_retry"] else "clean_after_retry"
    log["chosen_check"] = chosen_log
    calls.accept(VEHICLE, messages, reply)
    for v, roll in zip(vehicles, rolls):
        match = canonical_chosen(v, roll)
        if match is not None:
            v["chosen"] = match["text"]
    state["vehicles"] = vehicles
    log[VEHICLE] = _stats(response)

    # Call 3: the telling (only the vehicle-world fields cross)
    messages = telling_messages(vehicles)
    schema = exact_schema(TELLING, "venus_currents", n)
    reply, messages, response = calls.ask(TELLING, messages, schema, log)
    expected = [v.get("chosen") for v in vehicles]
    pairs, bad = match_cards(reply["venus_currents"], expected)
    told_log = {"found": bad, "retried": bool(bad), "after_retry": [], "outcome": "clean"}
    if bad:
        text = "\n\n".join(fill("telling_part", name=b["name"], told_as=b["told_as"], expected=b["expected"])
                           for b in bad)
        parsed, retry_messages, retry_response, error = calls.retry(TELLING, messages, response, text, exact_schema(TELLING, "venus_currents", len(bad)))
        if parsed is None:
            told_log.update(outcome="retry_unusable", retry_error=error)
        else:
            mended = dict(zip((b["card"] for b in bad), parsed["venus_currents"]))   # asked for in this order
            reply = {**reply, "venus_currents": [mended.get(i, card) for i, card in enumerate(reply["venus_currents"])]}
            messages, response = retry_messages, retry_response
            pairs, told_log["after_retry"] = match_cards(reply["venus_currents"], expected)
            told_log["outcome"] = "still_mismatched" if told_log["after_retry"] else "clean_after_retry"
    log["told_as_check"] = told_log
    calls.accept(TELLING, messages, reply)
    state["cards"], state["pairs"] = reply["venus_currents"], pairs
    log[TELLING] = _stats(response)

    _write_json(diag / STATE_FILE, state)
    return finish(packet, state, out, diag, num_ctx)


def handoff(cards: list) -> dict:
    """What step 3 (the Diviner) receives: the cards in Call 3's order, and nothing else."""
    return {"venus_currents": [{k: card.get(k) for k in CARD_FIELDS} for card in cards]}


def metadata(packet: dict, state: dict) -> dict:
    """Per card, aligned with venus_currents: the links back to the day. Never shown to a model."""
    rows = []
    for card, j in zip(state["cards"], state["pairs"]):
        stretch, vehicle, roll = state["stretches"][j], state["vehicles"][j], state["rolls"][j]
        match = canonical_chosen(vehicle, roll)
        rows.append({"name": card.get("name"), "item_ids": stretch.get("item_ids", []), "scale": stretch.get("scale"),
                     "movement_family": stretch.get("movement_family"), "domain": match["text"] if match else None})
    return {"day": packet.get("day"), "venus_currents": rows}


def check(packet: dict, state: dict, num_ctx: int) -> dict:
    ids = {i["id"] for i in packet["items"]}
    cards = state["cards"]
    log = state["log"]
    numbers = []
    for c in cards:
        text = " ".join([str(c.get(k) or "") for k in ("told_as", "name", "what_happens", "left_behind")]
                        + [str(x) for x in c.get("small_details") or []])
        if re.search(r"\b\d{1,2}[:.]\d{2}\b|\b\d{1,2}\s?(am|pm)\b|\b20\d\d\b|\b\d+\s+hours?\b", text, re.I):
            numbers.append(c.get("name"))
    names = [c.get("name") for c in cards]
    calls = {call: log.get(call, {}) for call in (SHAPE, VEHICLE, TELLING)}
    results = {
        "seed": state.get("seed"),
        "stretches": len(state["stretches"]),
        "unknown_ids_in_stretches": sorted({i for s in state["stretches"] for i in s.get("item_ids", [])} - ids),
        "items_in_no_stretch": sorted(ids - {i for s in state["stretches"] for i in s.get("item_ids", [])}),
        "vehicle_numbering_off": log.get("chosen_check", {}).get("numbering_off", False),
        "chosen_check": log.get("chosen_check"),
        "told_as_check": log.get("told_as_check"),
        "parse_retries": log.get("parse_retries", []),
        "duplicate_card_names": sorted({n for n in names if names.count(n) > 1}),
        "times_or_numbers_in_currents": numbers,
        "calls": calls,
        "prompt_tokens": max((c.get("prompt_tokens") or 0 for c in calls.values()), default=0),
        "context_size": num_ctx,
        "seconds": round(sum(c.get("seconds") or 0 for c in calls.values()), 1),
    }
    problems = [k for k in ("unknown_ids_in_stretches", "times_or_numbers_in_currents")
                if results[k]]
    for key, check_log in (("chosen_still_mismatched", log.get("chosen_check")),
                           ("told_as_still_mismatched", log.get("told_as_check"))):
        if check_log and check_log.get("outcome") in ("still_leaking", "still_mismatched", "retry_unusable"):
            problems.append(key)
    if any((c.get("prompt_tokens") or 0) >= num_ctx * 0.9 for c in calls.values()):
        problems.append("prompt_near_context_limit")
    if any(c and not c.get("finished_normally") for c in calls.values()):
        problems.append("did_not_finish_normally")
    results["problems"] = problems
    return results


def finish(packet: dict, state: dict, out: Path, diag: Path, num_ctx: int) -> dict:
    reading, meta = handoff(state["cards"]), metadata(packet, state)
    checks = check(packet, state, num_ctx)
    _write_json(diag / "checks.json", checks)
    _write_json(out / METADATA_FILE, meta)
    _write_json(out / HANDOFF_FILE, reading)
    return {"handoff": reading, "metadata": meta, "checks": checks}


def write_handoff(name: str) -> dict:
    """Rewrite the handoff, metadata and checks from a saved run, calling no model."""
    diag = DIAGNOSTICS / name
    packet = json.loads((diag / "input.json").read_text(encoding="utf-8"))
    state = json.loads((diag / STATE_FILE).read_text(encoding="utf-8"))
    meta = json.loads((diag / "run.json").read_text(encoding="utf-8"))
    return finish(packet, state, OUTPUT / name, diag, meta["num_ctx"])["checks"]


def print_checks(checks: dict):
    print(f"checks: {'all passed' if not checks['problems'] else ', '.join(checks['problems'])} "
          f"({checks['seconds']} s, largest prompt {checks['prompt_tokens']} of {checks['context_size']} tokens, "
          f"seed {checks.get('seed')})")
    for key in checks["problems"]:
        if checks.get(key):
            print(f"  {key}: {checks[key]}")
    for key in ("chosen_check", "told_as_check"):
        if (checks.get(key) or {}).get("retried"):
            print(f"  (note) {key} retry: {checks[key].get('outcome')}")
    if checks.get("vehicle_numbering_off"):
        print("  (note) the vehicle call numbered its patterns off; matched by position")
    if checks.get("parse_retries"):
        print(f"  (note) parse retries: {checks['parse_retries']}")
    if checks.get("duplicate_card_names"):
        print(f"  (note) duplicate card names: {checks['duplicate_card_names']}")


# ---------- command line ----------

def latest_record() -> Path:
    runs = sorted((REPO / va.load_settings()["output"]).glob("*/record.json"))
    if not runs:
        raise SystemExit("No step-1 record found. Run tools/venus_activity.py first.")
    return runs[-1]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--day", help="YYYY-MM-DD")
    parser.add_argument("--record", type=Path, help="step-1 record.json (default: the latest)")
    parser.add_argument("--model", default="gemma4:26b")
    parser.add_argument("--num-ctx", type=int, default=65536)
    parser.add_argument("--temperature", type=float, default=0.7)
    parser.add_argument("--think", action="store_true", help="let the model reason before answering")
    parser.add_argument("--seed", type=int, help="seed for the domain dice (default: a fresh one, recorded)")
    parser.add_argument("--dry-run", action="store_true", help="build and save the shape call's input, call no model")
    parser.add_argument("--snapshot", action="store_true", help="keep a timestamped copy instead of refreshing this day's folder in place")
    parser.add_argument("--rerender", help="rewrite the handoff and checks of an existing run (its folder name), calling no model")
    args = parser.parse_args(argv)

    if args.rerender:
        print_checks(write_handoff(Path(args.rerender).name))
        return 0
    if not args.day:
        parser.error("--day is required")

    record_path = args.record or latest_record()
    record = json.loads(record_path.read_text(encoding="utf-8"))
    packet = build_packet(record, dt.date.fromisoformat(args.day))
    messages = shape_messages(packet)
    tag = "dry-run" if args.dry_run else re.sub(r"[^A-Za-z0-9.\-]+", "-", args.model)
    base_name = f"{args.day}_{tag}"
    name = f"{base_name}_{time.strftime('%H%M%S')}" if args.snapshot else base_name
    run_dir, data = OUTPUT / name, DIAGNOSTICS / name
    if not args.snapshot:
        import shutil
        for d in (run_dir, data):
            if d.exists():
                shutil.rmtree(d)
    run_dir.mkdir(parents=True, exist_ok=True)
    data.mkdir(parents=True, exist_ok=True)
    (run_dir / INPUT_FILE).write_text(model_input_text(messages), encoding="utf-8")
    (data / "input.json").write_text(json.dumps({"record": str(record_path.relative_to(REPO)), **packet},
                                                ensure_ascii=False, indent=1), encoding="utf-8")
    seed = keep("dice_seed", lambda: random.SystemRandom().randrange(1, 2**31)) if args.seed is None else args.seed
    (data / "run.json").write_text(json.dumps({"model": args.model, "num_ctx": args.num_ctx, "temperature": args.temperature,
                                               "think": args.think, "seed": seed}, ensure_ascii=False, indent=1),
                                   encoding="utf-8")
    print(f"{packet['item_count']} items, {sum(len(i['text']) for i in packet['items']):,} characters, "
          f"late night: {packet['late_night']} -> {run_dir}")
    if args.dry_run or not packet["items"]:
        return 0

    def caller(msgs, schema):
        return call_ollama(args.model, msgs, args.num_ctx, args.temperature, args.think, schema=schema)

    try:
        result = run_steps(packet, caller=caller, out=run_dir, diag=data, history_roots=[OUTPUT],
                           num_ctx=args.num_ctx, seed=seed)
    except StepTwoError as exc:
        print(f"Step 2 stopped: {exc}; see {data}")
        return 1
    print_checks(result["checks"])
    return 0


if __name__ == "__main__":
    with resumable():
        sys.exit(main())
