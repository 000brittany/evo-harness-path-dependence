"""Construct a declared, single-message UTF-8 byte edit of a recorded invocation."""
from .history import digest


def decision(history, event_id, message, start, expected, replacement):
    request = dict(history.events("request"))[event_id]["data"]
    parent = request["payload"]
    payload = history.get(parent)
    content = payload["messages"][message]["content"].encode()
    old = expected.encode()
    if start < 0 or message < 0 or not old or content[start:start+len(old)] != old:
        raise ValueError("unexpected recorded span")
    payload["messages"][message]["content"] = (
        content[:start] + replacement.encode() + content[start+len(old):]
    ).decode()
    return payload, dict(event=event_id, parent=parent, child=digest(payload),
                         role=request["role"], message=message, start=start,
                         expected=expected, replacement=replacement)
