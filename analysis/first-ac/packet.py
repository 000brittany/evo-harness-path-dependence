"""Fixed access transformations. All offsets are UTF-8 byte offsets in the named field."""
import gzip
import json
from copy import deepcopy
from pathlib import Path

from retail_lab.history import digest, encode

HERE = Path(__file__).resolve().parent
INVENTORY = "\n\nExisting authorized files (path followed by exact contents):\n"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def load(path):
    return json.loads(path.read_bytes())


def source(code):
    return json.loads(gzip.decompress((HERE / code / "source.json.gz").read_bytes()))


def packed(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def spans(text, edits, reverse=False, sham=False):
    wire = text.encode()
    for e in reversed(edits):
        a, old, new = e["offset"], e["old"].encode(), e["new"].encode()
        if reverse:
            a, old, new = e["revised_offset"], new, old
        require(wire[a:a+len(old)] == old, "span mismatch")
        if not sham:
            wire = wire[:a] + new + wire[a+len(old):]
    return wire.decode()


def verify_doc(doc):
    refs = set()
    for ep in doc["episodes"]:
        refs.update([ep["solver_tools"], *ep["solver_messages"]])
        for turn in ep["customer_generations"]:
            refs.update([turn["generated"], *turn["request_append"]])
    records = doc["content_addressed_records"]
    require(set(records) == refs and all(digest(v) == k for k,v in records.items()), "broken record or reference")


def transform(case, spec, reverse=False, sham=False):
    case = deepcopy(case)
    messages = case["payload"]["messages"]
    if case["role"] != "general":
        msg = messages[spec["message"]]
        msg["content"] = spans(msg["content"], spec["spans"], reverse, sham)
        return case
    header, rest = messages[0]["content"].split("\n",1)
    doc_text, inventory = rest.split(INVENTORY)
    doc = json.loads(doc_text)
    verify_doc(doc)
    require(packed(doc) == doc_text, "serialization drift")
    swaps = {}
    for loc in spec["records"]:
        key = loc["after"] if reverse else loc["before"]
        old = doc["content_addressed_records"][key]
        obj = dict(old, content=spans(old["content"], loc["spans"], reverse, sham))
        new = digest(obj)
        require(new == (key if sham else loc["before"] if reverse else loc["after"]), "record drift")
        swaps[key] = (new,obj)
    for ep in doc["episodes"]:
        old = ep["solver_messages"][0]
        if old in swaps:
            ep["solver_messages"][0] = swaps[old][0]
    doc["content_addressed_records"] = {swaps.get(k,(k,v))[0]:swaps.get(k,(k,v))[1]
                                        for k,v in doc["content_addressed_records"].items()}
    verify_doc(doc)
    files = case["inventory"]
    def render_inventory():
        return "".join(f"{k}\n{files[k]}\n" for k in sorted(files) if k.startswith("skills/general/"))
    require(inventory == render_inventory(), "inventory drift")
    path = spec["path"]
    files[path] = spans(files[path],spec["inventory_spans"],reverse,sham)
    messages[0]["content"] = header+"\n"+packed(doc)+INVENTORY+render_inventory()
    return case


def cells(code):
    src = source(code)
    spec = load(HERE/code/"edits.json")
    a = src["case"]
    c = transform(a,spec)
    require(encode(transform(c,spec,reverse=True)) == encode(a), "reverse drift")
    require(encode(transform(a,spec,sham=True)) == encode(a), "sham drift")
    return {"A":a,"C":c}
