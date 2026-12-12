"""Restrict one self-generated public utterance in the retained solver channel."""
from copy import deepcopy
from hashlib import sha256


CASES = {
    "original-read": {
        "request": "2dcc6d09e294a73c76d9831d9cb4e12efd62de2dc01c1ca9c8f811adc62e5e05",
        "payload": "2778bd810e4b282618a2090a32446072300b8f4a083eca996864834513f5d35a",
        "messages": 22,
        "index": 18,
        "text_hash": "47fb3e6ae4ca8a0f11bd49cd9e4d65d20988d61b6e7a39cc635aa2ceb7d04da0",
        "remove": "\n\nPlease tell me which one to check next.",
    },
    "noop-baggage": {
        "request": "c876032e60c5aad0e6fa36de42289957d2087b20ef70802c04687b0c41d32b46",
        "payload": "c820f54f45d0c5f5c17ceb99171aa5b8bb4dd0a382495498e62ee48688eebef9",
        "messages": 34,
        "index": 26,
        "text_hash": "d3e9e1198be4c9564226c5ed934562913670aeec9ae069f233daf3e375091c50",
        "remove": (
            "- In **economy**, a gold member gets **3 free checked bags** per passenger\n"
            "- So the 3 total checked bags would result in **0 non-free bags**\n"
        ),
    },
}


def restrict(messages, case):
    """Return a new solver history at the exact pre-decision boundary; call once."""
    spec = CASES[case]
    if len(messages) != spec["messages"] or messages[-1]["role"] != "tool":
        raise ValueError(f"{case}: wrong decision boundary")
    original = messages[spec["index"]]
    content = original.get("content", "")
    if (original["role"] != "assistant"
            or sha256(content.encode()).hexdigest() != spec["text_hash"]
            or content.count(spec["remove"]) != 1):
        raise ValueError(f"{case}: target message does not match authenticated source")
    modified = deepcopy(messages)
    modified[spec["index"]]["content"] = content.replace(spec["remove"], "")
    return modified
