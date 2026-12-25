"""Staging and verification loops for resident and world Chroniclers.

The loop does not apply or persist anything. The caller supplies validation,
scoped lookup, and preview functions against the original pass state.
The incremental loop preserves earlier proposed changes across lookups; lookup
results are supplied only after the combined proposal passes validation.
"""
from __future__ import annotations

import copy
import http.client
import json
from collections.abc import Callable, Sequence
from typing import Any

from venus_reply_parts import PartValueError, error_text


class DraftLoopError(RuntimeError):
    """A held draft, with the response and context for diagnostics.

    ``kind`` says why: ``invalid`` (a reply still failed its checks after the retry),
    ``verification_limit`` (the draft never confirmed), ``lookup`` (a lookup request
    could not be served) or ``preview`` (code could not build the preview: structural).
    """

    def __init__(self, message: str, *, reply: Any = None,
                 messages: list[dict[str, str]] | None = None,
                 errors: list[str] | None = None, kind: str = "invalid") -> None:
        super().__init__(message)
        self.reply = copy.deepcopy(reply)
        self.messages = copy.deepcopy(messages or [])
        self.errors = list(errors or [])
        self.kind = kind


def _change_items(response: dict, *, record: bool,
                  fields: Sequence[str] | None = None) -> list[tuple[str, str, Any, str | None]]:
    """Split a response into separately withdrawable changes.

    ``fields`` names the change fields explicitly (world passes, consolidation). An
    operations object stages each item under its operation; a plain list stages each
    item as ``append``, except a top-level ``revise`` list (the consolidation call),
    whose items stage as ``revise``. Without ``fields`` the resident record/growth
    fields apply.
    """
    out = []
    if fields is not None:
        for field in fields:
            value = response[field]
            if isinstance(value, dict):
                for operation, items in value.items():
                    out.extend((field, operation, copy.deepcopy(item), None) for item in items)
            else:
                operation = "revise" if field == "revise" else "append"
                out.extend((field, operation, copy.deepcopy(item), None) for item in value)
        return out
    fields = ("arc",) if record else ("developing_notes", "world_knowledge", "known_places", "relationship_updates",
                                     "emergent_traits", "form_vocabulary")
    for field in fields:
        if field == "relationship_updates":
            for rel in response[field]:
                before = len(out)
                for op in ("regard", "ways_append", "ways_attach_experience", "ways_revise", "ways_remove", "closeness_delta"):
                    value = rel[op]
                    if op in ("regard", "closeness_delta"):
                        if value is not None:
                            out.append((field, op, copy.deepcopy(value), rel["who"]))
                    else:
                        out.extend((field, op, copy.deepcopy(item), rel["who"]) for item in value)
                if len(out) == before:
                    out.append((field, "create", None, rel["who"]))
            continue
        for operation, items in response[field].items():
            out.extend((field, operation, copy.deepcopy(item), None) for item in items)
    return out


def _assemble_staged(template: dict, staged: list[dict], lookup_fields: Sequence[str],
                     whole_fields: Sequence[str] = ()) -> dict:
    result = copy.deepcopy(template)
    result["withdraw_staged_changes"] = []
    for field in lookup_fields:
        result[field] = []
    for field, value in list(result.items()):
        if field in lookup_fields or field in whole_fields or field == "withdraw_staged_changes":
            continue
        if isinstance(value, dict):
            result[field] = {key: [] for key in value}
        elif isinstance(value, list):
            result[field] = []
    relationships = {}
    for change in staged:
        field, op, value = change["field"], change["operation"], copy.deepcopy(change["value"])
        if field == "relationship_updates":
            who = change["who"]
            rel = relationships.setdefault(who, {"who": who, "regard": None, "ways_append": [], "ways_attach_experience": [],
                                               "ways_revise": [], "ways_remove": [], "closeness_delta": None})
            if op == "create":
                continue
            if op in ("regard", "closeness_delta"):
                if rel[op] is not None:
                    raise PartValueError(f"{who}: withdraw the previous staged {op} before replacing it",
                                         part=(field, who))
                rel[op] = value
            else:
                rel[op].append(value)
        elif isinstance(result[field], list):
            result[field].append(value)
        else:
            result[field][op].append(value)
    if "relationship_updates" in result:
        result["relationship_updates"] = list(relationships.values())
    return result


CONTAINABLE_KINDS = ("invalid", "verification_limit", "lookup")


def containable(exc: BaseException) -> bool:
    """True when a failed draft can be dropped on its own: the model's reply failed, not the code or connection.

    A preview failure is a code fault, and a lookup that failed on a connection or file
    error (for example the quiet-note embedder) is not the model's doing; both hold.
    """
    if not isinstance(exc, DraftLoopError) or exc.kind not in CONTAINABLE_KINDS:
        return False
    cause = exc.__cause__ or exc.__context__
    while cause is not None:
        if isinstance(cause, (OSError, http.client.HTTPException)):
            return False
        cause = cause.__cause__ or cause.__context__
    return True


RESIDENT_MATERIAL_HEADING = "Requested resident-scoped material"
RESIDENT_VERIFY_INSTRUCTION = (
    "Look over your staged changes and the preview to check that each update landed as you meant it to. "
    "Check that every entry stays true to what the resident actually lived and keeps their own voice, cadence, and honest misreadings intact—"
    "withdraw or adjust anything that slipped into an outside summary, invented an unexperienced detail, or turned a single occasion into a permanent rule. "
    "Never repeat edits already listed in staged_changes: they are already kept unless you list their ID in withdraw_staged_changes (to replace a staged item, withdraw its ID in the same reply). "
    "Return only new changes or withdrawals and any lookups, or return all empty lists to confirm. Use the originally supplied numbered lists.")
LOOKUP_INSTRUCTION = ("The requested material is supplied. Never repeat edits already listed in staged_changes—return only new changes or withdrawals and any further lookups; earlier changes stay staged."
                      " Use the originally supplied numbered lists.")


def run_incremental_loop(*, label: str, messages: list[dict], call: Callable,
                         check: Callable, input_check: Callable, lookup_fields: Sequence[str],
                         resolve_lookups: Callable, preview: Callable, verify: bool,
                         max_verifications: int = 3,
                         change_fields: Sequence[str] | None = None,
                         whole_fields: Sequence[str] = (),
                         verify_instruction: str = RESIDENT_VERIFY_INSTRUCTION,
                         material_heading: str = RESIDENT_MATERIAL_HEADING,
                         route_reply: Callable | None = None,
                         render_staged: Callable = list,
                         set_aside_hint: str = "") -> tuple[dict, float, list[dict]]:
    """Stage only new changes each round; no state is persisted before confirmation.

    ``change_fields`` lists the staged change fields explicitly (world passes);
    ``whole_fields`` are complete values taken from the latest reply (such as
    the deep signal) and count as a change whenever they differ from the
    previous reply. Each preview check sends ``verify_instruction`` with any ``set_aside_hint``
    appended as a parenthetical.
    ``lookup_fields`` may be empty for a call that offers no lookups (consolidation).
    Validated set-aside notes are returned with the confirmed reply for reporting.
    They never get change IDs or affect confirmation. ``route_reply`` can return a revised
    reply and automatically routed notes, which are also shown in that pass's preview.
    """
    if not messages or not isinstance(messages[0], dict) or messages[0].get("role") != "system":
        raise ValueError("draft loop needs a system message")
    if verify and (type(max_verifications) is not int or max_verifications < 1):
        raise ValueError("max_verifications must be a positive integer")
    if len(set(lookup_fields)) != len(lookup_fields):
        raise ValueError("lookup fields must be distinct")
    if set_aside_hint:
        verify_instruction += f" ({set_aside_hint})"
    base = copy.deepcopy(messages)
    current = copy.deepcopy(base)
    staged: list[dict] = []
    next_id = 1
    results: list[Any] = []
    elapsed = 0.0
    reviews = 0
    reviewing = False
    last_reply = None
    confirmed_repeats: list[str] = []
    set_aside: dict[tuple[str, str], dict] = {}
    auto_set_aside: dict[tuple[str, str], dict] = {}

    def items_of(obj):
        return _change_items(obj, record=not verify, fields=change_fields)

    def candidate(obj):
        withdrawals = obj.get("withdraw_staged_changes", [])
        if not isinstance(withdrawals, list) or len(set(withdrawals)) != len(withdrawals):
            raise ValueError("withdraw_staged_changes must contain distinct staged change IDs")
        available = {item["id"] for item in staged}
        if any(not isinstance(ident, str) or ident not in available for ident in withdrawals):
            raise ValueError("withdraw_staged_changes contains an unknown staged change ID")
        proposed = [copy.deepcopy(item) for item in staged if item["id"] not in withdrawals]
        staged_indexes: dict[tuple[str, str | None, int], str] = {}
        for prev in proposed:
            p_op = prev["operation"]
            p_val = prev["value"]
            if p_op in ("revise", "ways_revise") and isinstance(p_val, dict):
                for idx in p_val.get("replace") or []:
                    if type(idx) is int:
                        staged_indexes[(prev["field"], prev.get("who"), idx)] = prev["id"]
            elif p_op in ("remove", "ways_remove", "fade") and isinstance(p_val, dict) and type(p_val.get("index")) is int:
                staged_indexes[(prev["field"], prev.get("who"), p_val["index"])] = prev["id"]
        repeats: list[str] = []
        added = 0
        for field, op, value, who in items_of(obj):
            # A word-for-word resend of a staged change carries nothing new: treat it as a
            # confirmation of that change (logged once validated), not as a conflicting repeat.
            is_attach = op in ("attach_experience", "ways_attach_experience")
            # One resend from an earlier round confirms the attachment. Two
            # attachments in the same reply must reach the target validator.
            candidates = (prev for prev in proposed
                          if not is_attach or (prev in staged and prev["id"] not in repeats))
            same = next((prev["id"] for prev in candidates if prev["field"] == field and prev["operation"] == op
                         and prev["value"] == value and prev.get("who") == who), None)
            if same is not None:
                if same not in repeats:
                    repeats.append(same)
                continue
            # A conflict names its part (the field, and the relationship for a ways edit).
            part = (field,) if who is None else (field, who)
            if op in ("revise", "ways_revise") and isinstance(value, dict):
                for idx in value.get("replace") or []:
                    if (field, who, idx) in staged_indexes:
                        cid = staged_indexes[(field, who, idx)]
                        raise PartValueError(f"{field} entry {idx} is already staged under {cid}; do not repeat already-staged edits (return empty lists to confirm, or include {cid!r} in withdraw_staged_changes first)", part=part)
            elif op in ("remove", "ways_remove", "fade") and isinstance(value, dict) and (field, who, value.get("index")) in staged_indexes:
                cid = staged_indexes[(field, who, value["index"])]
                raise PartValueError(f"{field} entry {value['index']} is already staged under {cid}; do not repeat already-staged edits (return empty lists to confirm, or include {cid!r} in withdraw_staged_changes first)", part=part)
            item = {"id": f"change-{next_id + added:03d}", "field": field, "operation": op, "value": value}
            if who is not None:
                item["who"] = who
            proposed.append(item)
            added += 1
        combined = _assemble_staged(obj, proposed, lookup_fields, whole_fields)
        combined.pop("set_aside", None)
        for field in lookup_fields:
            combined[field] = copy.deepcopy(obj[field])
        return proposed, combined, repeats, added

    def check_response(obj):
        errors = input_check(obj)
        if errors:
            return errors
        try:
            _, combined, _, _ = candidate(route_reply(obj)[0] if route_reply else obj)
        except (TypeError, KeyError, ValueError) as exc:
            return [error_text(exc)]
        return check(combined)

    def reply_changes(obj):
        return items_of(route_reply(obj)[0] if route_reply else obj)

    # What a caller's ``call`` needs to drop only a failed part of a reply
    # (venus_reply_parts.contain): the changes staged so far, and how a reply splits
    # into the changes this loop would stage from it.
    check_response.staged_changes = lambda: copy.deepcopy(staged)
    check_response.reply_changes = reply_changes

    while True:
        if reviewing:
            if reviews >= max_verifications:
                raise DraftLoopError(f"{label}: verification limit reached; run held", reply=last_reply, messages=current, kind="verification_limit")
            reviews += 1
        suffix = ".verify" if reviewing else (".with_history" if last_reply is not None else "")
        parsed, seconds, errors = call(label + suffix, copy.deepcopy(current), check_response)
        elapsed += float(seconds or 0.0)
        if errors or not isinstance(parsed, dict):
            detail = errors or ["expected a JSON object"]
            raise DraftLoopError(f"{label}: draft failed validation: " + "; ".join(detail), reply=parsed, messages=current, errors=detail)
        errors = check_response(parsed)
        if errors:
            raise DraftLoopError(f"{label}: draft failed validation: " + "; ".join(errors), reply=parsed, messages=current, errors=errors)
        routed, auto_notes = route_reply(parsed) if route_reply else (parsed, [])
        proposed, combined, repeats, added = candidate(routed)
        for item in [*routed.get("set_aside", []), *auto_notes]:
            set_aside.setdefault((item["bucket"], item["note"]), dict(item))
        for item in auto_notes:
            auto_set_aside.setdefault((item["bucket"], item["note"]), dict(item))
        for same in repeats:
            if same not in confirmed_repeats:
                confirmed_repeats.append(same)
                print(f"  [{label}] identical resend of {same} treated as confirmation")
        changed = proposed != staged or (last_reply is not None and any(
            parsed[field] != last_reply.get(field) for field in whole_fields))
        next_id += added
        staged = proposed
        last_reply = copy.deepcopy(parsed)
        has_requests = any(parsed[field] for field in lookup_fields)
        if not has_requests and (not verify or (reviewing and not changed)):
            combined.pop("withdraw_staged_changes", None)
            if set_aside or "set_aside" in parsed:
                combined = {"set_aside": list(set_aside.values()), **combined}
            return combined, round(elapsed, 1), current
        if has_requests:
            try:
                results.append(copy.deepcopy(resolve_lookups(parsed)))
            except Exception as exc:
                raise DraftLoopError(f"{label}: lookup failed: {exc}", reply=parsed, messages=current, kind="lookup") from exc
        if not has_requests:
            reviewing = True
        try:
            draft = _draft_without_requests(combined, lookup_fields)
            draft.pop("withdraw_staged_changes", None)
            if auto_set_aside:
                draft["set_aside"] = list(auto_set_aside.values())
            payload = json.dumps({"staged_changes": render_staged(staged), "preview": preview(draft)}, ensure_ascii=False, indent=2)
            material = json.dumps(results, ensure_ascii=False, indent=2)
        except Exception as exc:
            raise DraftLoopError(f"{label}: cannot prepare the draft preview: {exc}", reply=parsed, messages=current, kind="preview") from exc
        current = copy.deepcopy(base)
        if results:
            current[0]["content"] += f"\n\n## {material_heading}\n" + material
        current[0]["content"] += "\n\n## Staged changes and resulting preview\n" + payload
        current.append({"role": "user", "content": verify_instruction if reviewing else LOOKUP_INSTRUCTION})


def _draft_without_requests(response: dict[str, Any], lookup_fields: Sequence[str]) -> dict[str, Any]:
    draft = copy.deepcopy(response)
    for field in lookup_fields:
        draft[field] = []
    return draft


def run_draft_loop(
    *,
    label: str,
    messages: list[dict[str, str]],
    call: Callable[[str, list[dict[str, str]], Callable[[dict[str, Any]], list[str]]],
                   tuple[dict[str, Any] | None, float, list[str]]],
    check: Callable[[dict[str, Any]], list[str]],
    lookup_fields: Sequence[str],
    resolve_lookups: Callable[[dict[str, Any]], Any],
    preview: Callable[[dict[str, Any]], Any],
    verify: bool = True,
    max_verifications: int = 3,
) -> tuple[dict[str, Any], float, list[dict[str, str]]]:
    """Obtain a complete resident draft, optionally reviewed to confirmation.

    ``call`` handles the configured model schema and retry policy and returns
    ``(parsed, seconds, errors)``. ``check`` validates the whole response against
    source material already visible at the start of this round. The lookup
    resolver runs *after* validation and can then add returned sources to the
    visibility set used by subsequent checks. It must reject invalid or repeated
    requests and return only material this resident may see. ``preview`` must
    compute a result from the original state and a request-free draft without
    writing persistent state; it receives a fresh copy on each call.

    All lookup fields are required arrays even during verification. The full
    replacement draft and original context remain visible on subsequent calls;
    the system prompt accumulates lookup results, not prior draft versions.
    A verification response confirms only when every lookup list is empty and
    the draft equals the one whose preview was just displayed. A changed draft,
    including an empty one, requires a further review. ``verify=False`` is used
    for a record pass, which completes as soon as no further lookup is requested.
    """
    if not messages or not isinstance(messages[0], dict) or messages[0].get("role") != "system":
        raise ValueError("draft loop needs a system message")
    if verify and (type(max_verifications) is not int or max_verifications < 1):
        raise ValueError("max_verifications must be a positive integer")
    if not lookup_fields or len(set(lookup_fields)) != len(lookup_fields):
        raise ValueError("lookup fields must be nonempty and distinct")

    base = copy.deepcopy(messages)
    if any(not isinstance(x, dict) or "content" not in x or "role" not in x for x in base):
        raise ValueError("draft loop messages must have role and content")
    last_reply: dict[str, Any] | None = None
    results: list[Any] = []
    current_messages = copy.deepcopy(base)
    elapsed = 0.0
    reviews = 0
    reviewing = False
    shown_draft: dict[str, Any] | None = None

    def check_response(obj: dict[str, Any]) -> list[str]:
        missing = [field for field in lookup_fields if not isinstance(obj.get(field), list)]
        if missing:
            return ["lookup fields must be arrays: " + ", ".join(missing)]
        return check(obj)

    def context_for(draft: dict[str, Any], *, review: bool) -> list[dict[str, str]]:
        try:
            rendered = preview(copy.deepcopy(draft))
            payload = json.dumps({"draft": draft, "preview": rendered}, ensure_ascii=False, indent=2)
            material = json.dumps(results, ensure_ascii=False, indent=2)
        except Exception as exc:
            raise DraftLoopError(f"{label}: cannot prepare the draft preview: {exc}",
                                 reply=last_reply, messages=current_messages) from exc
        out = copy.deepcopy(base)
        if results:
            out[0]["content"] += "\n\n## Requested resident-scoped material\n" + material
        out[0]["content"] += "\n\n## Complete draft and resulting preview\n" + payload
        instruction = ("Look over your draft and the preview to check that each update landed as you meant it to. "
                       "Check that every entry stays true to what the resident actually lived and keeps their own voice, cadence, and honest misreadings intact—"
                       "adjust anything that slipped into an outside summary, invented an unexperienced detail, or turned a single occasion into a permanent rule. "
                       "Return the same complete draft with empty lookup lists to confirm, "
                       "or return the entire replacement draft and any further requests. "
                       "Use the originally supplied numbered lists." if review else
                       "The requested material is supplied. Return the entire replacement "
                       "draft, retaining each change you still want, and any further requests. "
                       "Use the originally supplied numbered lists.")
        out.append({"role": "user", "content": instruction})
        return out

    while True:
        if reviewing:
            if reviews >= max_verifications:
                raise DraftLoopError(f"{label}: verification limit reached; run held",
                                     reply=last_reply, messages=current_messages)
            reviews += 1
        suffix = ".verify" if reviewing else (".with_history" if last_reply is not None else "")
        parsed, seconds, errors = call(label + suffix, copy.deepcopy(current_messages), check_response)
        elapsed += float(seconds or 0.0)
        if errors or not isinstance(parsed, dict):
            detail = errors or ["expected a JSON object"]
            raise DraftLoopError(f"{label}: draft failed validation: " + "; ".join(detail),
                                 reply=parsed, messages=current_messages, errors=detail)
        # An adapter is expected to call check_response. Validate here as well so
        # a caller cannot accidentally bypass the privacy or source checks.
        errors = check_response(parsed)
        if errors:
            raise DraftLoopError(f"{label}: draft failed validation: " + "; ".join(errors),
                                 reply=parsed, messages=current_messages, errors=errors)
        last_reply = copy.deepcopy(parsed)
        draft = _draft_without_requests(parsed, lookup_fields)
        has_requests = any(parsed[field] for field in lookup_fields)

        if reviewing and not has_requests and draft == shown_draft:
            return draft, round(elapsed, 1), current_messages

        if has_requests:
            try:
                material = resolve_lookups(copy.deepcopy(parsed))
            except Exception as exc:
                raise DraftLoopError(f"{label}: lookup failed: {exc}",
                                     reply=parsed, messages=current_messages) from exc
            results.append(copy.deepcopy(material))
            shown_draft = copy.deepcopy(draft) if reviewing else None
            current_messages = context_for(draft, review=reviewing)
            continue

        if not verify:
            return draft, round(elapsed, 1), current_messages

        reviewing = True
        shown_draft = copy.deepcopy(draft)
        current_messages = context_for(draft, review=True)
