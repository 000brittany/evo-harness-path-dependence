"""One manual single-use campaign. All new scientific draws use the ordinary provider route."""
import importlib.util
import json
import os
import secrets
import sys
import zipfile
from collections import Counter
from pathlib import Path

from retail_lab import provider
from retail_lab.history import digest
import series_live as series
import trajectory
from bd_review import write_bd_review

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("observable_transport", HERE.parent.parent/"mei-probes/run.py")
probes=importlib.util.module_from_spec(spec)
spec.loader.exec_module(probes)
dump=series.live.dump
ENTRY="OMAR-4-ENTRY"
READ="OMAR-4-READ"
BAGS="OMAR-4-BAGS"
FEE="OMAR-BAGS-FEE-BD"
FOUR="OMAR-BAGS-FOUR-BD"
CELLS={
    ENTRY:[("Original","entry","A"),("a0ce3f78","entry","C1"),("Original","entry","C2"),("a0ce3f78","entry","A"),("Original","entry","C1")],
    READ:[("Original","later","A"),("Original","later","C")],
    BAGS:[("a0ce3f78","later","A"),("a0ce3f78","later","C")],
    FEE:[("a0ce3f78","fee","B"),("a0ce3f78","fee","D")],
    FOUR:[("a0ce3f78","four","B"),("a0ce3f78","four","D")],
}
BD=(FEE,FOUR)
CAP={ENTRY:20.,READ:4.,BAGS:5.,FEE:5.,FOUR:5.}
PER_EPISODE=1.25
CALLS=61 # 30 native solver, up to 30 customer replies, one eligible reflection
REPS=10

def allocation(code,n):
    cells=CELLS[code]
    # Rotate positions in complete blocks. Reverse orientation in the second cycle.
    result=[]
    for block in range(n):
        k=block%len(cells)
        ordered=cells[k:]+cells[:k]
        if (block//len(cells))%2:
            ordered=ordered[::-1]
        for lineage,boundary,arm in ordered:
            result.append(dict(history=lineage,boundary=boundary,arm=arm,repetition=block+1))
    return result

class EpisodeBudgetStop(RuntimeError):
    pass

class CampaignBudgetStop(RuntimeError):
    pass

def masked_labels(count):
    labels=[]
    while len(labels)<count:
        label=secrets.token_hex(16)
        if label not in labels:
            labels.append(label)
    return labels


def acquire(code,out,key,opener=None,n=REPS):
    assigned=allocation(code,n)
    statuses=["assigned"]*len(assigned)
    dump(out/"assigned.json",assigned)
    dump(out/"assignment-status.json",statuses)
    all_labels=masked_labels(len(assigned)) if code in BD else None
    if all_labels is not None:
        dump(out/"blind-labels.json",all_labels)
    review=out/"blind"
    review.mkdir()
    labels=set()
    api=provider.SettledHTTP(key,CALLS*len(assigned),CAP[code],8192,opener=opener)
    api.identities.update(c["raw"]["id"] for src in trajectory.SOURCE.values() for c in src["calls"])
    for ordinal,row in enumerate(assigned):
        trial=out/f"trial-{ordinal+1:03}"
        trial.mkdir()
        label=all_labels[ordinal] if all_labels is not None else secrets.token_hex(16)
        assert label not in labels
        labels.add(label)
        dump(trial/"assignment.json",dict(**row,blind_label=label))
        statuses[ordinal]="started"
        dump(out/"assignment-status.json",statuses)
        calls=0
        start=api.settled
        def ask(role,packet):
            nonlocal calls
            hold=provider.reservation(packet)
            if hold>api.remaining or api.calls<1:
                dump(trial/"stop.json",dict(packet=digest(packet),hold=hold,available=api.remaining,scope="campaign"))
                raise CampaignBudgetStop
            if hold>PER_EPISODE-(api.settled-start) or calls>=CALLS:
                dump(trial/"stop.json",dict(packet=digest(packet),hold=hold,available=PER_EPISODE-(api.settled-start),scope="episode"))
                raise EpisodeBudgetStop
            calls+=1
            folder=trial/f"call-{calls:03}"
            folder.mkdir()
            dump(folder/"packet.json",packet)
            dump(folder/"attempt.json",dict(role=role,packet=digest(packet),hold=hold))
            raw=probes.observed_call(api,role,packet,folder)
            dump(folder/"response.json",raw)
            dump(folder/"settled.json",dict(raw=digest(raw),usd=provider.cost(raw["model"],raw["usage"])))
            return raw
        try:
            result,blind=trajectory.execute(trial,row["history"],row["boundary"],row["arm"],ask)
            dump(trial/"outcome.json",result)
            dump(review/(label+".json"),blind)
            statuses[ordinal]=result["outcome"]["termination"]
        except EpisodeBudgetStop:
            statuses[ordinal]="episode_budget_stop"
        except CampaignBudgetStop:
            statuses[ordinal:]=["campaign_budget_stop"]+["unstarted_campaign_budget_stop"]*(len(assigned)-ordinal-1)
            break
        except Exception:
            statuses[ordinal]="technical_interruption"
            raise
        finally:
            dump(out/"assignment-status.json",statuses)
    finances=probes.ledger(out)
    assert finances["unresolved_usd"]==0 and abs(finances["settled_usd"]-api.settled)<1e-9
    if code in BD:
        write_bd_review(out)
        return finances
    # Blind material includes every terminal, even if the customer or solver never reached a write.
    with (out/"review.txt").open("x") as stream:
        for f in sorted(review.glob("*.json")):
            stream.write(f.stem+"\n"+json.dumps(series.read(f),ensure_ascii=False,indent=2)+"\n\n")
    with zipfile.ZipFile(out/"review.zip","x",zipfile.ZIP_DEFLATED) as archive:
        archive.write(out/"review.txt","review.txt")
    return finances

def launch(code,store,out,key,run_id,opener=None):
    assert code in CELLS and key and run_id.isdecimal() and not out.exists()
    claim,status=series.claim(store,code,run_id,series.live.git(HERE,"rev-parse","HEAD").decode().strip(),"omar-rossi")
    out.mkdir()
    try:
        finances=acquire(code,out,key,opener)
    finally:
        dump(out/"financial-summary.json",probes.ledger(out))
        if code in BD and (out/"blind-labels.json").exists() and not (out/"review.txt").exists():
            write_bd_review(out)
    states=series.read(out/"assignment-status.json")
    finished=sum(s in ("customer_stop","transfer_to_human_agents","activity_limit") for s in states)
    status.update(status="complete" if finished==len(states) else "incomplete_with_dispositions",
                  scientific_terminals=finished,assigned=len(states),dispositions=dict(Counter(states)),
                  ceiling=CAP[code],per_episode_ceiling=PER_EPISODE,per_episode_attempts=CALLS,**finances)
    dump(out/"receipt.json",status)
    dump(claim,status)
    series.live.publish(store,[str(claim.relative_to(store))],"Seal "+code)

if __name__=="__main__":
    code,store,out=sys.argv[1:]
    launch(code,Path(store),Path(out),os.environ.pop("OPENAI_API_KEY"),os.environ["GITHUB_RUN_ID"])
