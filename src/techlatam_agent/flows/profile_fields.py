"""Profile fields the user answers in the terminal, read and written by JSON pointer and checked against the
server's own schema for that field. Driven by the schema and `[profile.fields]` config, not by field names."""

import copy
import math
import unicodedata
from collections.abc import Callable
from typing import Any

import jsonschema

REQUIRED = "x-required-profile"
_EMPTY: tuple[Any, ...] = (None, "", [], {})


def get(doc: Any, pointer: str) -> Any:
    for part in pointer.strip("/").split("/"):
        doc = doc.get(part) if isinstance(doc, dict) else None
    return doc


def put(doc: dict[str, Any], pointer: str, value: Any) -> None:
    *parents, last = pointer.strip("/").split("/")
    for part in parents:
        doc = doc.setdefault(part, {})
    doc[last] = value


def missing(doc: dict[str, Any], pointers: list[str]) -> list[str]:
    """The pointers with no value: absent, empty text or an empty list (the server's rule)."""
    return [p for p in pointers if get(doc, p) in _EMPTY]


def name(pointer: str) -> str:
    return pointer.strip("/").replace("/", ".")


def keep_users_own(proposal: dict[str, Any], stored: dict[str, Any], fields: dict[str, dict[str, Any]]) -> None:
    """Fields only the user answers keep the stored value; whatever the model proposed for them is dropped."""
    for pointer, how in fields.items():
        if how.get("user"):
            top = pointer.strip("/").split("/")[0]
            proposal.pop(top, None)
            if top in stored:
                proposal[top] = copy.deepcopy(stored[top])


def ask(
    schema: dict[str, Any],
    doc: dict[str, Any],
    pointer: str,
    how: dict[str, Any],
    ask_text: Callable[[str], str],
    say: Callable[[str], None],
) -> bool:
    """Asks for one field until the answer fits its schema, and puts it in `doc`. False: left blank."""
    sub = _resolve(schema, schema, pointer)
    if not sub:
        return False  # the server's schema has no such field: nothing to check an answer against
    choices = how.get("choices") or sub.get("enum") or _resolve(schema, sub.get("items", {})).get("enum")
    shown = ", ".join(_label(c, how.get("names", {})) for c in choices or [])
    prompt = how.get("label", name(pointer)) + (f" ({shown})" if shown else "") + ":"
    if how.get("optional"):
        prompt = prompt[:-1] + " [Enter to skip]:"
    check = jsonschema.Draft202012Validator({"$defs": schema.get("$defs", {}), **sub})
    while answer := ask_text(prompt).strip():
        try:
            value = _parse(answer, schema, sub, how)
        except ValueError as err:
            say(f"  {err}. Try again, or press Enter to leave it out.")
            continue
        if value in _EMPTY or (isinstance(value, list) and any(v in _EMPTY for v in value)):
            say("  That gives no value. Try again, or press Enter to leave it out.")
            continue
        if error := jsonschema.exceptions.best_match(check.iter_errors(value)):
            say(f"  {error.message}. Try again, or press Enter to leave it out.")
            continue
        put(doc, pointer, value)
        return True
    return False


def _resolve(root: dict[str, Any], node: dict[str, Any], pointer: str = "") -> dict[str, Any]:
    """The sub-schema at `pointer` below `node`, following local $refs ("#/$defs/...")."""
    for part in pointer.strip("/").split("/") if pointer else []:
        node = _resolve(root, node).get("properties", {}).get(part, {})
    ref = node.get("$ref", "")
    resolved: dict[str, Any] = get(root, ref.removeprefix("#")) if ref.startswith("#/") else node
    return resolved or {}


def _parse(text: str, root: dict[str, Any], sub: dict[str, Any], how: dict[str, Any]) -> Any:
    """Comma-separated items for a list; for an object, colon-separated values in the order `parts` names."""
    if sub.get("type") == "array":
        item = _resolve(root, sub.get("items", {}))
        return [_parse(part.strip(), root, item, how) for part in text.split(",") if part.strip()]
    if sub.get("type") == "object":
        keys = how.get("parts") or list(sub.get("properties", {}))
        values = [v.strip() for v in text.split(":", len(keys) - 1)]
        props = sub.get("properties", {})
        return {
            k: _parse(v, root, _resolve(root, props.get(k, {})), {}) for k, v in zip(keys, values, strict=False) if v
        }
    return _scalar(text, sub.get("type"), how.get("choices") or sub.get("enum"), how.get("names", {}))


def _scalar(text: str, kind: Any, choices: list[str] | None, names: dict[str, list[str]]) -> Any:
    if kind in ("integer", "number"):
        try:
            number = float(text)
        except ValueError:
            raise ValueError(f"{text!r} is not a number") from None
        if not math.isfinite(number):
            raise ValueError(f"{text!r} is not a number")
        return int(number) if number.is_integer() else number  # the schema check refuses 7.5 for an integer
    for choice in choices or []:
        if _plain(text) in {_plain(n) for n in (choice, *names.get(choice, []))}:  # "On-site" is onsite, "Perú" is PE
            return choice
    if choices:
        raise ValueError(f"{text!r} is not one of {', '.join(_label(c, names) for c in choices)}")
    return text


def _plain(text: str) -> str:
    """Lowercase letters and digits only, accents dropped: "República Dominicana" -> "republicadominicana"."""
    return "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if c.isalnum())


def _label(choice: str, names: dict[str, list[str]]) -> str:
    return f"{names[choice][0]} ({choice})" if names.get(choice) else choice
