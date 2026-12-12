"""One manual continuation of the intact no-op. Every stage starts from durable custody."""
from contextlib import nullcontext
import os
from pathlib import Path
import shutil
import sys
import tempfile
from unittest.mock import patch

from airline_recovery import timed
import matched48_ledger
import series_live as series
from retail_lab import cross_environment as cross
from retail_lab.history import History, digest

HERE = Path(__file__).resolve().parent
BANK = series.HERE / "pathways/discovery.json"
PLAN = series.HERE / "airline-comparisons/FULL-RETAIL.json"
LABEL = "a0ce3f78"
CODE = "A0CE3F78-U11-21"
PARENT_RUN = "48139462020"
PARENT_SHA = "d2b6946249ac30891bdc9c9e318c8b3a47d55bd96c5232030bdccd9aaaf0153b"
PARENT_ROOT = "e6488e7b-e101-4a9b-b4ba-ed12e5a82c34"
PARENT_TIP = "88de3e0ea3aad72d7cbf7f90c16fe60c357ac555671aa1d81e7259b9af84b6e1"
CAPS = {"retail":6.50, "airline":19.50, "return":7.00}
QUARTET = 4.
CALLS = 261
MODELS, CONFIG = series.settings("DISC-FULL", BANK)
live = series.live
read = series.read
dump = live.dump


def schedule():
    retail = read(BANK)["schedule"]
    original = read(PLAN)
    assert original["models"] == MODELS and original["configuration"] == CONFIG
    assert original["segments"]["RETURN-FULL-RETAIL"] == [19,21,783,CAPS["return"]]
    rows = [dict(label=f"update-{n}",tasks=retail[n-1],domain="retail",phase="retail") for n in (11,12)]
    rows += [dict(row, phase="airline" if i<6 else "return") for i,row in enumerate(original["stages"])]
    assert len(rows)==11 and all(len(r["tasks"])==4 and r["label"]==f"update-{n}"
                                 and r["domain"]==("airline" if 13<=n<=18 else "retail")
                                 for n,r in enumerate(rows,11))
    return rows


def verify(folder, record, predecessor=None):
    """Check stage identity, sealed library, ancestry, ledger and role allocation on retrieval."""
    h = History(folder / "history")
    try:
        h.verify_completed()
        after = [(k,e["data"]) for k,e in h.events("checkpoint") if e["data"]["stage"]=="after"]
        tip, cp = after[-1]
        assert h.run==PARENT_ROOT and record["root"]==h.run and h.phase=="causal-probe"
        assert after[0][0]==PARENT_TIP and tip==record["tip"] and cp["batch"]==record["stage"]
        assert [s["batch"] for _,s in after]==[f"update-{n}" for n in range(10,10+len(after))]
        if predecessor:
            assert after[-2][0]==predecessor and record["parent_tip"]==predecessor
        assert h.library()==h.get(cp["files"]) and cp["manifest"]["configuration"]==CONFIG
        assert cp["manifest"]["models"]==MODELS and cp["manifest"]["indices"]==record["tasks"]
        settled, ids = live.reconcile(folder,h,record["stage"])
        assert settled==record["settled"] and len(ids)==record["calls"] and len(ids)<=CALLS and settled<=QUARTET
        return ids
    finally:
        h.db.close()


def guard(plan, row, h):
    def check(history, domain, name, indices, completed, forks, arm, probe):
        after = [(k,e["data"]) for k,e in h.events("checkpoint") if e["data"]["stage"]=="after"]
        assert history is h and h.phase=="causal-probe" and h.run==plan["parent"]["root"]==PARENT_ROOT
        assert after[0][0]==PARENT_TIP and after[2][0]==plan["parent"]["tip"]
        assert len(forks)==1 and arm==series.ARM and not probe
        assert completed==[d for _,d in after] and len(completed)==int(name[7:])-10
        assert [d["batch"] for d in completed]==[f"update-{n}" for n in range(10,10+len(completed))]
        assert (domain,name,indices)==(row["domain"],row["label"],row["tasks"]) and cross.plan()==plan
        for (_, prior), expected in zip(after[3:],plan["stages"]):
            assert prior["manifest"]["cross_environment"]==digest(plan)
            assert (prior["batch"],prior["manifest"]["domain"],prior["manifest"]["indices"]) == (
                expected["label"],expected["domain"],expected["tasks"])
        return after[2][0]
    return check


def index_stage(h, row):
    batch = row["label"]
    fixtures = [(k,e["data"]) for k,e in h.events("fixture") if e["data"]["batch"]==batch]
    assert [e["case_index"] for _,e in fixtures]==row["tasks"]
    reflections = []
    expected = {x["task"]:x["contract"] for x in read(PLAN)["episodes"] if x["stage"]==int(batch[7:])} if row["phase"]!="retail" else {}
    for k,e in fixtures:
        if expected:
            assert e["contract"]==expected[e["case_index"]]
    replies = {e["inputs"]["request"]:k for k,e in h.events("response") if e["data"]["batch"]==batch}
    for req, e in h.events("request"):
        d=e["data"]
        if d["batch"]!=batch or d["role"]!="reflection":
            continue
        q=h.get(d["payload"])
        assert "Retrospective evaluation:" in q["messages"][-1]["content"] and req in replies
        reflections.append(dict(request=req, complete_payload=d["payload"], episode=d["episode"],
                                response=replies[req]))
    return reflections


def launch(code,store,out,key,run_id,opener_for=None):
    if code!=CODE or not run_id.isdecimal() or not key or out.exists():
        raise ValueError("Unknown campaign or invalid manual run")
    rows=schedule()
    claim_path, claim=series.claim(store,code,run_id,live.git(HERE,"rev-parse","HEAD").decode().strip(),"confirmation-noop-extension")
    out.mkdir()
    with tempfile.TemporaryDirectory() as tmp:
        cache=Path(tmp)
        original=cache/"original"
        assert live.readback(store,PARENT_RUN,original)==PARENT_SHA
        parent_claim=read(original/"receipt.json")
        assert parent_claim==read(store/"campaigns/confirmation-u10"/f"U10-{LABEL}.json")
        assert parent_claim["status"]=="complete" and parent_claim["unresolved_usd"]==0
        assert parent_claim["run_id"]==PARENT_RUN and parent_claim["code"]=="U10-"+LABEL
        prior=original/"update-10"
        previous=read(prior/"stage.json")
        assert parent_claim["stages"]==[previous] and previous["tip"]==PARENT_TIP and previous["label"]==LABEL
        inherited=matched48_ledger.reconcile(original)
        assert inherited==read(original/"financial-summary.json") and inherited["outstanding"]==0
        seen=verify(prior,previous)
        assert inherited["cumulative_attempts"]==len(seen)==102 and inherited["cumulative_settled"]==previous["settled"]
        dump(out/"segment.json",dict(usd=sum(CAPS.values()),max_calls=len(rows)*CALLS,
                                      inherited_settled=previous["settled"],inherited_calls=len(seen)))
        dump(out/"schedule.json",rows)
        claim.update(parent_run=PARENT_RUN,parent_archive=PARENT_SHA,parent_tip=PARENT_TIP,
                     phase_ceilings=CAPS,quartet_ceiling=QUARTET,quartet_calls=CALLS,
                     inherited=inherited, prospective_cap=sum(CAPS.values()))
        spent={phase:0. for phase in CAPS}
        plan=None
        for row in rows:
            batch=row["label"]
            n=int(batch[7:])
            phase=row["phase"]
            folder=out/batch
            folder.mkdir()
            shutil.copytree(prior/"history",folder/"history")
            h=History(folder/"history")
            try:
                if n==13:
                    native=read(PLAN)
                    plan=dict(native,parent=dict(root=PARENT_ROOT,tip=previous["tip"],stage="update-12",
                              archive_sha256=previous["archive_sha256"]),source_schedule_sha256=digest(native),
                              child_label=LABEL,experimental_u10_tip=PARENT_TIP)
                    dump(out/"cross-plan.json",plan)
                if plan:
                    shutil.copyfile(out/"cross-plan.json",folder/"cross-plan.json")
                token=cross.comparison_file.set(out/"cross-plan.json" if plan else PLAN)
                try:
                    hook=patch.object(cross,"check_stage",guard(plan,row,h)) if plan else nullcontext()
                    with hook:
                        rec,ids=live.run_stage(folder,h,series.ARM,batch,row["tasks"],min(QUARTET,CAPS[phase]-spent[phase]),seen,key,
                                       timed(opener_for(n) if opener_for else None),models=MODELS,configuration=CONFIG,
                                       reference_file=BANK,cross_domain=row["domain"] if plan else None)
                    dump(folder/"reflection-index.json",index_stage(h,row))
                finally:
                    cross.comparison_file.reset(token)
            finally:
                h.db.close()
            rec.update(label=LABEL,tasks=row["tasks"],domain=row["domain"],parent_tip=previous["tip"])
            dump(folder/"stage.json",rec)
            series.preserve(folder,store,f"{run_id}-{batch}",rec)
            prior=cache/batch
            assert live.readback(store,rec["archive"],prior)==rec["archive_sha256"]
            assert verify(prior,rec,previous["tip"])==ids and not (ids & seen)
            seen.update(ids)
            spent[phase]+=rec["settled"]
            assert spent[phase]<=CAPS[phase]
            previous=rec
            claim["stages"].append(rec)
            claim.update(status="running",phase_settled=spent.copy(),settled=inherited["cumulative_settled"]+sum(spent.values()),calls=len(seen))
            dump(claim_path,claim)
            live.publish(store,[str(claim_path.relative_to(store))],"Verify no-op "+batch)
        claim.update(status="complete")
        dump(out/"receipt.json",claim)
        dump(out/"financial-summary.json",matched48_ledger.reconcile(out))
        dump(claim_path,claim)
        live.publish(store,[str(claim_path.relative_to(store))],"Seal "+code)


if __name__=="__main__":
    code,store,out=sys.argv[1:]
    launch(code,Path(store),Path(out),os.environ.pop("OPENAI_API_KEY"),os.environ["GITHUB_RUN_ID"])
