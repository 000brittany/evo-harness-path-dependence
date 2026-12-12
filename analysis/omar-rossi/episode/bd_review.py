"""Masked records for every assigned B/D episode, including interrupted work."""
import json
import sqlite3
import zipfile


def read(path):
    return json.loads(path.read_bytes())


def partial(trial):
    path=trial/"history/history.sqlite"
    if not path.is_file():
        return {}
    actions={}
    episode={}
    with sqlite3.connect(path.resolve().as_uri()+"?mode=ro&immutable=1",uri=True) as history:
        for key,body in history.execute("SELECT id,body FROM events ORDER BY seq"):
            event=json.loads(body)
            data=event["data"]
            if event["kind"]=="opening":
                episode["opening"]=data["observation"]
            elif event["kind"]=="action" and data["origin"]=="actor":
                action=data["action"]
                actions[key]=dict(name=action["name"],args=action["kwargs"],observation_recorded=False)
            elif event["kind"]=="observation" and not data["reference"]:
                action=actions[event["inputs"]["attempt"]]
                action.update(observation=data["value"],observation_recorded=True)
            elif event["kind"]=="outcome":
                episode["evaluation"]=data["result"]
    episode["actor_steps"]=list(actions.values())
    return episode


def write_bd_review(out):
    """Emit every assigned label, preserving technical and financial dispositions."""
    labels=read(out/"blind-labels.json")
    states=read(out/"assignment-status.json")
    assert len(set(labels))==len(labels)==len(states)
    records={}
    outstanding=out/"blind-dispositions"
    outstanding.mkdir(exist_ok=True)
    for ordinal,(label,state) in enumerate(zip(labels,states,strict=True),1):
        complete=out/"blind"/(label+".json")
        if complete.is_file():
            assert state in ("customer_stop","transfer_to_human_agents","activity_limit")
            records[label]=read(complete)
        else:
            assert state in ("technical_interruption","assigned","started","episode_budget_stop",
                             "campaign_budget_stop","unstarted_campaign_budget_stop")
            disposition="unstarted" if state=="assigned" else state
            records[label]=dict(scientific_terminal=False,disposition=disposition)
            if state not in ("assigned","unstarted_campaign_budget_stop"):
                records[label].update(partial(out/f"trial-{ordinal:03}"))
            (outstanding/(label+".json")).write_text(json.dumps(records[label],ensure_ascii=False,indent=2)+"\n")
    with (out/"review.txt").open("x") as stream:
        for label,record in sorted(records.items()):
            stream.write(label+"\n"+json.dumps(record,ensure_ascii=False,indent=2)+"\n\n")
    with zipfile.ZipFile(out/"review.zip","x",zipfile.ZIP_DEFLATED) as archive:
        archive.write(out/"review.txt","review.txt")
