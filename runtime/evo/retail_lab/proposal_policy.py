"""Opt-in nonblocking proposal policy. Only parser format errors are dispositions."""
import re

VERSION = "solver-context-invalid-proposal-v1"

# Only ASCII words separated by a single hyphen or horizontal whitespace.
WORDS = re.compile(r"[A-Za-z0-9]+(?:(?:-|[ \t]+)[A-Za-z0-9]+)*")
FIELD = re.compile(r"^(TOPIC|NAME|TARGET):([ \t]*)([^\r\n]*?)([ \t]*)(\r?)$", re.I | re.M | re.ASCII)


def normalized(raw, task, strict):
    try:
        return strict(raw, task), []
    except ValueError as error:
        if str(error) != "unrecognized proposal metadata":
            raise
    header, marker, body = raw.partition("CONTENT:")
    changes = []
    def field(match):
        key, space, value, trailing, carriage = match.groups()
        if not WORDS.fullmatch(value) or re.search(r"[ \t]+or[ \t]+", value, re.I):
            raise ValueError("unrecognized proposal metadata")
        normalized = re.sub(r"[ \t]+", "-", value.lower())
        if value != normalized:
            changes.append(dict(field=key.upper(), original=value, normalized=normalized))
        return key + ":" + space + normalized + trailing + carriage
    header = FIELD.sub(field, header)
    proposal = strict(header + marker + body, task)
    if proposal:
        proposal["raw"] = raw
    return proposal, changes


def classify(raw, task, strict):
    try:
        value, changes = normalized(raw, task, strict)
    except ValueError as exc:
        if str(exc) not in {"multiple proposal headers", "unrecognized proposal metadata"}:
            raise
        return None, [], {"disposition":"INVALID", "reason":str(exc)}
    return value, changes, {"disposition":value["action"] if value else "NONE"}
