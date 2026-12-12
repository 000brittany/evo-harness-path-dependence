"""Extract hash-verified Omar snapshots from sealed cumulative history DBs, offline."""
import argparse
import gzip
import json
import sqlite3
import zlib
from pathlib import Path
from retail_lab.history import digest, encode

HERE = Path(__file__).resolve().parent
FIRST = {"Original": "30af0aae9dfab9639271ab6281714a2e292e5318f75d84c47d3517b81da5b62d",
         "a0ce3f78": "b383c9fe330e9e60b201a8f4f496e66e1ec8b53ba1a346aa82d6aa612e87a89b"}
LATER = {"Original": "2dcc6d09e294a73c76d9831d9cb4e12efd62de2dc01c1ca9c8f811adc62e5e05",
         "a0ce3f78": "c876032e60c5aad0e6fa36de42289957d2087b20ef70802c04687b0c41d32b46"}

def extract(path, lineage):
    db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    def event(key):
        value = json.loads(db.execute("SELECT body FROM events WHERE id=?", (key,)).fetchone()[0])
        assert digest(value) == key
        return value
    def blob(key):
        value = json.loads(zlib.decompress(db.execute("SELECT data FROM blobs WHERE id=?", (key,)).fetchone()[0]))
        assert digest(value) == key
        return value
    first = event(FIRST[lineage])
    fixture = first["inputs"]["episode"]
    data = event(fixture)["data"]
    rows = db.execute("SELECT id FROM events WHERE json_extract(body,'$.data.episode')=? ORDER BY seq", (fixture,))
    calls, requests, link = [], {}, {}
    for (eid,) in rows:
        e = event(eid)
        v = e["data"]
        if e["kind"] == "request":
            requests[eid] = dict(request=eid, role=v["role"], packet=blob(v["payload"]))
        if e["kind"] == "response":
            call = requests.pop(e["inputs"]["request"])
            calls.append(dict(call, response=eid, raw=blob(v["raw"]), latency_ns=v["latency_ns"]))
        if e["kind"] in ("outcome","trajectory_transform","learning_evidence"):
            link[e["kind"]] = dict(event=eid, data=v)
    assert not requests
    assert [x["role"] for x in calls[:4]] == ["customer","selector","customer","solver"] and calls[3]["request"] == FIRST[lineage]
    assert calls[-1]["role"] == "reflection"
    record = blob(link["learning_evidence"]["data"]["record"])
    assert record["retained_solver_messages"] == calls[-1]["packet"]["messages"][:-1]
    assert link["outcome"]["data"]["terminal_state"]
    return dict(entry=FIRST[lineage], later=LATER[lineage], fixture=fixture,
                contract=blob(data["contract"]), initial_state=data["initial_state"], input=first["inputs"],
                boundary_states={key:event(eid)["inputs"]["state"] for key,eid in (("entry",FIRST[lineage]),("later",LATER[lineage]))},
                spans=first["data"]["rendered_matches"], calls=calls, outcome=link["outcome"],
                source_record=link["learning_evidence"]["event"], feedback=record["feedback"],
                source_actions=[(a["executed"],a["material_effect"]) for a in record["chronological_actions"]])

if __name__ == "__main__":
    p=argparse.ArgumentParser()
    for lineage in FIRST:
        p.add_argument(lineage, type=Path)
    args=vars(p.parse_args())
    data={label:extract(args[label],label) for label in FIRST}
    (HERE/"source.json.gz").write_bytes(gzip.compress(encode(data), mtime=0))
    print(digest(data))
