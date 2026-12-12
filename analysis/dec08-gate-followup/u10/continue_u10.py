"""Restore the experimental editor draw at its original request; run one native quartet."""
import hashlib
import json
import os
import sys
import tarfile
import tempfile
from pathlib import Path
import custody
import series_live as series
from retail_lab.history import History, digest
from retail_lab.native import evo

HERE = Path(__file__).resolve().parent
M = json.loads((HERE/"manifest.json").read_text())
BANK = series.HERE/"pathways/discovery.json"
MODELS, CONFIG = series.settings("DISC-FULL", BANK)
ARM = "B/native"

def extract(store, tag, expected, root):
    archive = root/(tag+".tgz")
    custody.retrieve(store, tag, archive)
    if hashlib.sha256(archive.read_bytes()).hexdigest()!=expected:
        raise ValueError("source archive drift")
    folder=root/tag
    with tarfile.open(archive) as bundle:
        bundle.extractall(folder,filter="data")
    return folder

def restore(label,store,out):
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        parent=extract(store,M["history_archive"],M["history_sha256"],root)
        experiment=extract(store,M["experimental_archive"],M["experimental_sha256"],root)
        source=History(parent/"history")
        try:
            req=M["request"]
            prefix={}
            for k,e in source.events():
                prefix[k]=e
                if k==req:break
            event=prefix[req]
            versions=event["inputs"]["available_versions"].copy()
            files={path:prefix[v]["data"]["after"] for path,v in versions.items()}
            case=json.loads((experiment/"case-A.json").read_text())
            assert files==case["inventory"] and source.get(event["data"]["payload"])==case["payload"]
            trial=experiment/M["children"][label]
            read=lambda name:json.loads((trial/name).read_text())
            raw=read("response.json");effect=read("effect.json")
            assert read("blind-key.json")["label"].startswith(label) and digest(raw)==read("settled.json")["raw"]
            expected=json.loads((HERE.parent.parent/"decision-gate"/f"inventory-{label}.json").read_text())
            assert effect["after"]==expected
            h=History(out/"history",new=True,phase="causal-probe")
            anchor=h.add("experimental_parent",dict(historical_request=req),parent_root=source.run,
                prefix_seq=event["seq"],archive=M["history_sha256"],experiment=M["experimental_sha256"],
                draw=M["children"][label],packet=h.put(case["payload"]),input_versions=versions.copy())
            response=h.add("experimental_response",dict(boundary=anchor),raw=h.put(raw),label=label)
            for decision in effect["decisions"]:
                h.add("experimental_editor_decision",dict(response=response),**decision)
            for write in effect["writes"]:
                path=write["path"]
                assert files[path]==write["before"]
                files[path]=write["after"]
                versions[path]=h.add("experimental_write",dict(curator=response,predecessor=versions[path]),**write)
            assert files==expected
            for name,body in files.items():
                path=h.path/name;path.resolve().relative_to(h.path.resolve()/"skills")
                path.parent.mkdir(parents=True,exist_ok=True);path.write_text(body)
            evo.update_skill_tree(h.path)
            seal=h.add("experimental_inventory",dict(response=response),files=h.put(files),versions=versions)
            h.add("fork",dict(parent_checkpoint=seal),parent_batch="update-9",parent_stage="after",
                next_stage=9,parent_phase="discovery",parent_arm=ARM,parent_models=MODELS,configuration=CONFIG,
                parent_root=source.run,targets={},inherited_versions=versions,materialized=h.put(h.library()))
            return h
        finally: source.db.close()

def run(label,store,out,key,opener=None):
    h=restore(label,store,out)
    try:
        record,ids=series.live.run_stage(out,h,ARM,"update-10",M["tasks"],M["ceiling"],set(),key,opener,
            models=MODELS,configuration=CONFIG,reference_file=BANK)
        h.verify_completed()
        episodes=[e["data"]["case_index"] for _,e in h.events("fixture")]
        assert episodes==M["tasks"]
        files=json.loads((HERE.parent.parent/"decision-gate"/f"inventory-{label}.json").read_text())
        focal=next(path for path in files if 'detect-and-clarify-multi-order' in path)
        reflections=[]
        for k,e in h.events("request"):
            d=e["data"];q=h.get(d["payload"])
            if d["role"]=="solver":
                assert any(hit["path"]==focal and hit["rendering"] in q["messages"][0]["content"] for hit in d["rendered_matches"])
            if d["role"]=="reflection":
                assert "Retrospective evaluation:" in q["messages"][-1]["content"]
                reflections.append(dict(request=k,episode=d["episode"],complete_payload=d["payload"]))
        assert len(reflections)==4
        series.live.dump(out/"reflection-index.json",reflections)
        record.update(label=label,inventory=digest(files),tasks=episodes)
        series.live.dump(out/"stage.json",record)
        return record
    finally:h.db.close()

if __name__=="__main__":
    code,store,out=sys.argv[1:];label=code.removeprefix("U10-");store=Path(store);out=Path(out)
    assert code=="U10-"+label and label in M["children"] and not out.exists()
    key=os.environ.pop("OPENAI_API_KEY");pin=series.live.git(HERE,"rev-parse","HEAD").decode().strip()
    path,claim=series.claim(store,code,os.environ["GITHUB_RUN_ID"],pin,"confirmation-u10")
    out.mkdir();series.live.dump(out/"claim.json",claim)
    stage=out/"update-10";stage.mkdir()
    series.live.dump(out/"segment.json",dict(usd=M["ceiling"],max_calls=series.live.SPEC["limits"]["development"][0],inherited_settled=0.,inherited_calls=0))
    record=run(label,store,stage,key);claim.update(status="complete",stages=[record],settled_usd=record["settled"],settled=record["settled"],calls=record["calls"],unresolved_usd=0)
    series.live.dump(out/"receipt.json",claim);series.live.dump(path,claim)
    series.live.publish(store,[str(path.relative_to(store))],"Seal "+code)
