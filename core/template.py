"""Fills in data values: ${...} placeholders, `when` and `switch`.

    depot: //depot/${input.branch}
    arg:   { when: input.online, then: -online, else: -offline }
    cfg:   { switch: input.platform, cases: { pc: Win64, ps5: PS5 } }
    file:  { type: path, value: C:/some/file.txt }
"""
import re

from core import expr

PLACEHOLDER = re.compile(r"\$\{([^}]+)\}")


def resolve(value, scope):
    """Return `value` with every placeholder and condition worked out."""
    if isinstance(value, str):
        return _resolve_text(value, scope)
    if isinstance(value, list):
        items = [resolve(item, scope) for item in value]
        return [item for item in items if item is not None]
    if isinstance(value, dict):
        if "when" in value:
            branch = "then" if expr.evaluate(value["when"], scope) else "else"
            return resolve(value.get(branch), scope)
        if "switch" in value:
            key = expr.evaluate(value["switch"], scope)
            cases = value.get("cases", {})
            if key in cases:
                return resolve(cases[key], scope)
            if _as_text(key) in cases:
                return resolve(cases[_as_text(key)], scope)
            return resolve(value.get("default"), scope)
        if is_typed(value):
            return resolve(value["value"], scope)
        return {key: resolve(item, scope) for key, item in value.items()}
    return value


def _resolve_text(text, scope):
    whole = PLACEHOLDER.fullmatch(text)
    if whole:  # only a placeholder: keep the type (bool stays bool, list stays list)
        return scope.lookup(whole.group(1).strip().split("."))
    return PLACEHOLDER.sub(lambda m: _as_text(scope.lookup(m.group(1).strip().split("."))), text)


def _as_text(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list):
        return ", ".join(_as_text(item) for item in value)
    return "" if value is None else str(value)


def is_typed(value):
    """True for a data field written as { type: path, value: ... }."""
    return isinstance(value, dict) and "type" in value and "value" in value


def refs(value):
    """Every name a value uses: placeholders and the conditions of when / switch."""
    found = []
    if isinstance(value, str):
        found += [m.strip() for m in PLACEHOLDER.findall(value)]
    elif isinstance(value, list):
        for item in value:
            found += refs(item)
    elif isinstance(value, dict):
        for key in ("when", "switch"):
            if key in value:
                found += expr.names(value[key])
        for key, item in value.items():
            if key not in ("when", "switch", "type"):
                found += refs(item)
    return found
