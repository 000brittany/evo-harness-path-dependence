"""Independent fixed-decision acquisition, one claim per named campaign."""
import argparse
import hashlib
from functools import partial
import json
import os
from pathlib import Path
import secrets
import time
from unittest.mock import patch

import curator_panel as panel
from airline_recovery import timed
from retail_lab import pathways, provider
from packet import HERE, cells, digest, encode, load, require, source
from ledger import reconcile

CODES = ("CUSTOMER-37-AC","SOLVER-8029-AC","SOLVER-8050-AC","CURATOR-U9-AC","SOLVER-45-AC")
dump = panel.v.s.live.dump


def prepare(code):
    require(code in CODES, "unrecognized approval")
    folder = HERE/code
    m = load(folder/"manifest.json")
    require(hashlib.sha256((HERE/"observers.md").read_bytes()).hexdigest()==m["observer_sha256"],"observer protocol drift")
    src = source(code)
    cases = cells(code)
    require(digest(src)==m["source_bundle"] and digest(load(folder/"edits.json"))==m["edits"],"source drift")
    require(digest(src["request_event"])==m["historical_request"] and digest(src["response_event"])==m["historical_response"]
            and src["response_event"]["inputs"]["request"]==m["historical_request"]
            and digest(src["raw"])==src["response_event"]["data"]["raw"]
            and digest(cases["A"]["payload"])==src["request_event"]["data"]["payload"]==m["original_packet"], "broken archive identity")
    require(m["code"]==code and m["order"]==list("ACCA"*5) and m["max_requests"]==20,"allocation drift")
    for cell,case in cases.items():
        spec=m["cells"][cell]
        q=case["payload"]
        require(digest(q)==spec["packet"] and digest(case.get("inventory"))==spec["inventory"]
                and q["model"]==m["model"] and q["reasoning_effort"]==m["reasoning"]
                and q["max_completion_tokens"]==m["completion_tokens"]
                and spec["guarded_context"]<=provider.operating_screen(q["model"]), "frozen packet or context mismatch")
    return m,cases,src


def editor(case,raw):
    # The source histories used the repaired identifier grammar; the independent
    # inventory harness predates it. Bind the original editor to the source grammar.
    apply = partial(pathways.apply_curator, normalize=True)
    with patch.object(pathways,"apply_curator",apply):
        return panel.apply(case,raw)


def acquire(out,key,m,cases,src,opener=None):
    api=provider.SettledHTTP(key,20,m["pooled_ceiling_usd"],m["completion_tokens"],timed(opener))
    api.identities.add(src["raw"]["id"])
    dump(out/"manifest.json",m)
    for condition,case in cases.items():
        (out/f"case-{condition}.json").write_bytes(encode(case))
    blind=out/"blind"
    blind.mkdir()
    for n,condition in enumerate(m["order"],1):
        case=cases[condition]
        q=case["payload"]
        spec=m["cells"][condition]
        trial=out/f"{n:02}-{condition}"
        trial.mkdir()
        marker=provider.measured_payload.set(q)
        try:
            hold=provider.reservation(q)
            require(hold==spec["reservation_usd"] and not api.pending and api.calls>=1,"financial state drift")
            if hold>api.remaining:
                dump(trial/"budget-stop.json",dict(remaining=api.remaining,next_hold=hold))
                raise RuntimeError("insufficient remaining exposure")
            dump(trial/"attempt.json",dict(ordinal=n,cell=condition,packet=digest(q),hold=hold,settled_before=api.settled))
            start=time.monotonic_ns()
            try:
                raw=api(case["role"],q)
            except Exception as exc:
                error=dict(type=type(exc).__name__,detail=getattr(exc,"detail",None),raw=getattr(exc,"raw",None))
                require(key not in json.dumps(error),"credential in provider record")
                dump(trial/"error.json",error)
                raise
            elapsed=time.monotonic_ns()-start
        finally:
            provider.measured_payload.reset(marker)
        require(key not in json.dumps(raw),"credential in provider record")
        dump(trial/"response.json",raw)
        dump(trial/"settled.json",dict(usd=provider.cost(q["model"],raw["usage"]),raw=digest(raw),total=api.settled,elapsed_ns=elapsed))
        blind_id=secrets.token_hex(12)
        dump(trial/"blind-key.json",dict(label=blind_id))
        dump(blind/(blind_id+".json"),raw["choices"][0]["message"])
        if case["role"]=="general":
            dump(trial/"effect.json",editor(case,raw))
    result=reconcile(out)
    require(result["attempts"]==result["settled_calls"]==20 and result["unresolved_usd"]==0,"incomplete reconciliation")
    return result


def launch(code,store,out,key,run_id):
    require(code in CODES and run_id.isdecimal() and key and not out.exists(),"invalid launch")
    m,cases,src=prepare(code)
    out.mkdir()
    source_pin=panel.v.s.live.git(HERE,"rev-parse","HEAD").decode().strip()
    path,claim=panel.v.s.claim(store,code,run_id,source_pin,"comparative-first-ac")
    dump(out/"claim.json",claim)
    result=acquire(out,key,m,cases,src)
    claim.update(result,status="complete")
    dump(out/"receipt.json",claim)
    dump(path,claim)
    panel.v.s.live.publish(store,[str(path.relative_to(store))],"Seal "+code)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("code",choices=CODES)
    p.add_argument("store",type=Path)
    p.add_argument("out",type=Path)
    args=p.parse_args()
    key=os.environ.pop("OPENAI_API_KEY")
    try:
        launch(args.code,args.store,args.out,key,os.environ["GITHUB_RUN_ID"])
    except Exception as exc:
        if args.out.is_dir():
            dump(args.out/"stop.json",dict(type=type(exc).__name__,reason=str(exc).replace(key,"[redacted]")))
        raise
