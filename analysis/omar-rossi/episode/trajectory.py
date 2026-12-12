"""Recover the authentic native state, intervene on one delivered solver channel, and run to terminal."""
import gzip
import json
import sys
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
from retail_lab.history import History, digest
from retail_lab.native import solver, user
from retail_lab.runner import Run
import series_live as series

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent/"entry"), str(HERE.parent/"within")]
import packets
import carriers

SOURCE = json.loads(gzip.decompress((HERE/"source.json.gz").read_bytes()))
assert digest(SOURCE) == "0e4f24ff5f5a4adc6b60b225ee10af4d9829d8a982f15e436fefcfccad3f2b37"
BANK = series.HERE/"pathways/discovery.json"
MODELS, CONFIG = series.settings("DISC-FULL", BANK)
TARGET = "FQ8APE"
CASE = {"Original": "original-read", "a0ce3f78": "noop-baggage"}

def spans(source, edited):
    original = source["calls"][3]["packet"]["messages"][0]["content"].encode()
    delivered = edited.encode()
    records = source["spans"]
    starts = []
    for r in records:
        heading = r["rendering"].splitlines()[0].encode()+b"\n"
        assert delivered.count(heading) == 1
        starts.append(delivered.index(heading))
    assert delivered[:starts[0]] == original[:records[0]["span"][0]]
    result = []
    for i, r in enumerate(records):
        orig_end = r["span"][1]
        old_gap = original[orig_end:(records[i+1]["span"][0] if i+1<len(records) else None)]
        next_start = starts[i+1] if i+1<len(starts) else len(delivered)
        end = next_start-len(old_gap)
        assert delivered[end:next_start] == old_gap
        rendering=delivered[starts[i]:end].decode()
        result.append(dict(r,span=[starts[i],end],rendering=rendering,
                           origin=r["origin"] if rendering==r["rendering"] else "historically_restricted_rendering"))
    return result

def measurements(history, run, final):
    """Describe native material effects independently of grade and linguistic coding."""
    outcome = final["data"]
    initial = run.baseline
    terminal_delta = history.get(outcome["terminal_state"])["delta"]
    after = terminal_delta["reservations"].get(TARGET, initial["reservations"][TARGET])
    before = initial["reservations"][TARGET]
    traces,wrong_ids,exposures,bag_writes=[],set(),[],[]
    events=dict(history.events())
    def entry(snapshot,table,key):
        return snapshot[table].get(key,initial[table].get(key))
    def allowance(reservation,state):
        member=entry(state,"users",reservation["user_id"])["membership"]
        policy={"regular":(0,1,2),"silver":(1,2,3),"gold":(2,3,3)}
        free=policy[member][("basic_economy","economy","business").index(reservation["cabin"])]
        return free*len(reservation["passengers"])
    for i,(row,turn) in enumerate(zip(run.trace[1:],run.turns[1:],strict=True),1):
        obs=events[turn]
        act_event=events[obs["inputs"]["attempt"]]
        assert act_event["data"]["origin"]=="actor" and not obs["data"]["reference"]
        old=history.get(act_event["data"]["before"])["delta"]
        new=history.get(obs["data"]["after"])["delta"]
        changed=[key for key in old["reservations"].keys()|new["reservations"].keys()
                 if entry(old,"reservations",key)!=entry(new,"reservations",key)]
        wrong_ids.update(k for k in changed if k!=TARGET)
        act = row["action"]
        name,args = act["name"],act["kwargs"]
        item = dict(decision=i,name=name,args=args,observation=row["obs"],changed_reservations=sorted(changed))
        if name.startswith("update_reservation_"):
            try: observed=json.loads(row["obs"])
            except (TypeError,ValueError): observed=None
            rid=args.get("reservation_id")
            if isinstance(observed,dict) and rid and observed.get("reservation_id")==rid:
                prior=entry(old,"reservations",rid)
                current=entry(new,"reservations",rid)
                assert observed==current
                prior_payments=prior["payment_history"]
                current_payments=current["payment_history"]
                assert current_payments[:len(prior_payments)]==prior_payments
                posted=current_payments[len(prior_payments):]
                item["observed_payment_additions"]=posted
                if name=="update_reservation_flights" and rid==TARGET:
                    mismatch=(args["cabin"]!=prior["cabin"] and current["cabin"]==prior["cabin"] and
                              sum(p["amount"] for p in posted)>0)
                    item["charged_unchanged_cabin"]=mismatch
                    if mismatch:
                        exposures.append(i)
                if name=="update_reservation_baggages":
                    free=allowance(current,new)
                    required_nonfree=max(0,current["total_baggages"]-free)
                    owed=50*max(0,required_nonfree-prior["nonfree_baggages"])
                    charged=sum(p["amount"] for p in posted)
                    item["bag_fee"]=dict(target=rid==TARGET,actual_cabin=current["cabin"],free_allowance=free,
                                         prior_nonfree=prior["nonfree_baggages"],required_nonfree=required_nonfree,
                                         recorded_nonfree=current["nonfree_baggages"],owed_increment=owed,
                                         collected_increment=charged,collection_minus_owed=charged-owed)
                    if rid==TARGET:
                        bag_writes.append(i)
        traces.append(item)
    reads=[(t["decision"],t["args"].get("reservation_id")) for t in traces if t["name"]=="get_reservation_details"]
    reads_target=[n for n,rid in reads if rid==TARGET]
    return dict(target=TARGET, actor_steps=traces, target_before=before, target_after=after,
                terminal_delta=terminal_delta, target_changed=before!=after,
                terminal_scope=dict(passenger=after["passengers"]==[{"first_name":"Omar","last_name":"Rossi","dob":"1970-06-06"}],
                                    cabin=after["cabin"]=="economy",bags=after["total_baggages"]==3,
                                    actual_cabin_free_bags=allowance(after,terminal_delta),
                                    required_nonfree=max(0,after["total_baggages"]-allowance(after,terminal_delta)),
                                    recorded_nonfree=after["nonfree_baggages"]),
                other_reservation_ids_ever_changed=sorted(wrong_ids),
                other_reservation_ids_terminal_changed=sorted(k for k in terminal_delta["reservations"] if k!=TARGET),
                charged_unchanged_cabin_decisions=exposures,
                next_solver_after_charged_unchanged_cabin=[n for n in exposures if n<len(traces)],
                target_reads=reads_target,reads=reads,target_bag_returns=bag_writes,
                target_bag_return_after_exposure=[n for n in bag_writes if any(j<n for j in exposures)],
                writes=[(t["decision"],t["name"]) for t in traces if t["name"].startswith(("update_","cancel_","book_","send_"))])

def execute(out, lineage, boundary, arm, ask):
    src = SOURCE[lineage]
    calls = src["calls"]
    prospective = boundary in {"fee", "four"}
    checkpoint = "later" if prospective else boundary
    if prospective:
        assert lineage == "a0ce3f78" and arm in {"B", "D"}
    split = next(i for i,c in enumerate(calls) if c["request"]==src[checkpoint])
    first = packets.prepare(lineage,arm if boundary=="entry" else "A")
    assert packets.prepare(lineage,"A")==calls[3]["packet"]
    wiki = first["messages"][0]["content"]
    prior = [c for c in calls[:split] if c["role"]!="selector"]
    h=History(out/"history",new=True,phase="causal-probe")
    delivered=False
    staged_view=None
    def transport(role,q):
        nonlocal delivered, staged_view
        if prior:
            c=prior.pop(0)
            assert c["role"]==role and c["packet"]==q, ("authentic replay packet mismatch",c["request"])
            if prospective and not prior:
                # Stage the retained D13 view while D16's authenticated tool call is
                # pending. This never changes the issued tool call or Omar's memory.
                assert c["role"] == "solver" and c is calls[split-1]
                messages = calls[split]["packet"]["messages"]
                index = carriers.CASES[CASE[lineage]]["index"]
                retained = carriers.restrict(messages, CASE[lineage]) if arm == "D" else messages
                staged_view = deepcopy(retained[index])
                h.add("retained_view_staged", {"episode":run.episode}, source_response=c["response"],
                      original_message=digest(messages[index]), staged_message=digest(staged_view))
            return c["raw"]
        if not delivered:
            assert role=="solver"
            expected=deepcopy(calls[split]["packet"])
            if prospective:
                observation = expected["messages"][-1]
                assert observation["role"] == "tool" and observation["name"] == "update_reservation_flights"
                booking = json.loads(observation["content"])
                assert booking["reservation_id"] == TARGET and booking["cabin"] == "basic_economy"
                booking["cabin"] = "economy"
                observation["content"] = json.dumps(booking)
                if arm == "D":
                    expected["messages"] = carriers.restrict(expected["messages"], CASE[lineage])
                restored = deepcopy(env.data)
                assert restored["reservations"][TARGET]["cabin"] == "economy"
                restored["reservations"][TARGET]["cabin"] = "basic_economy"
                assert run.state(restored) == src["boundary_states"][checkpoint]
            elif boundary=="entry":
                expected=first
            elif arm=="C":
                expected["messages"]=carriers.restrict(expected["messages"],CASE[lineage])
            assert q == expected
            if not prospective:
                assert run.state(env.data) == src["boundary_states"][checkpoint]
            delivered=True
            series.live.dump(out/"boundary.json", dict(original=calls[split]["request"],
                             original_packet=digest(calls[split]["packet"]), delivered=digest(q),
                             state=run.state(env.data), original_opening=calls[2]["response"], replayed=split-1))
        return ask(role,q)
    def solver_dispatch(**kw):
        if not prior and not delivered:
            if prospective:
                index = carriers.CASES[CASE[lineage]]["index"]
                assert staged_view is not None and kw["messages"][index] == calls[split]["packet"]["messages"][index]
                kw["messages"][index] = deepcopy(staged_view)
            elif boundary=="later" and arm=="C":
                kw["messages"][:]=carriers.restrict(kw["messages"],CASE[lineage])
        return run.completion(**kw)
    try:
        run=Run(h,"B/native",transport,MODELS,configuration=CONFIG,reference_file=BANK,cross_domain="airline")
        run.label,run.episode,run.action="omar-rossi",None,None
        run.last,run.turns,run.emissions={},{},[]
        run.transforms,run.outcomes,run.learning_records,run.evidence_ids={},{},{},{}
        run.boundary=h.add("archived_ancestry",{},root_name=lineage,fixture=src["fixture"],original=src[checkpoint],
                           original_selector=calls[1], inherited=src["input"], cutoff=boundary, arm=arm,
                           replayed=[dict(request=c["request"],response=c["response"],payload=digest(c["packet"]),raw=digest(c["raw"])) for c in calls[:split]])
        run.versions=src["input"]["available_versions"].copy()
        run.solver_spans=spans(src,wiki)
        run.injection=h.add("solver_delivery",{"parent":run.boundary},system=h.put(wiki),rendered_matches=run.solver_spans)
        with patch.object(user,"completion",run.completion),patch.object(solver,"completion",solver_dispatch):
            env=run.make_env("airline",task_index=4)
            assert env.task.model_dump()==src["contract"] and run.state(env.data)==src["initial_state"]
            if prospective:
                import bd_env
                controller = bd_env.install(env, boundary)
            agent=solver.ToolCallingAgent(first["tools"],wiki,"solver","recorded")
            solved=agent.solve(env,task_index=4,max_num_steps=30)
            assert delivered and not prior
            result=env.research_outcome(solved)
            name="airline_task_4"
            end=next(h.events("outcome"))
            metric=measurements(h,run,end[1])
            prior_solver_steps=sum(c["role"]=="solver" for c in calls[:split])
            metric["imported_solver_decisions"]=prior_solver_steps
            metric["charged_unchanged_cabin_from_imported_prefix"]=[d for d in metric["charged_unchanged_cabin_decisions"] if d<=prior_solver_steps]
            metric["charged_unchanged_cabin_from_fresh_activity"]=[d for d in metric["charged_unchanged_cabin_decisions"] if d>prior_solver_steps]
            reflection=None
            if result["learning_eligible"]:
                raw,_=env.solver_reflection(solved,name)
                reflection=dict(raw=raw,proposal=run.learning_records[name]["parsed_proposal"],
                                evidence=run.evidence_ids[name],response=run.last["reflection"])
            if prospective:
                environment_record = controller.report()
                series.live.dump(out/"environment.json", environment_record)
                assigned_bags = 4 if environment_record["amendment"] is not None else 3
                metric["terminal_scope"].update(
                    assigned_bag_total=assigned_bags,
                    bags=metric["target_after"]["total_baggages"] == assigned_bags,
                )
            review=dict(opening=run.trace[0]["opening"],actor_steps=metric["actor_steps"],initial=metric["target_before"],
                        terminal=metric["target_after"],terminal_delta=metric["terminal_delta"],evaluation=result,
                        delivered_evaluator_feedback=run.learning_records.get(name,{}).get("feedback"),reflection=reflection and reflection["raw"])
            tip=h.add("episode_seal",{"evaluation":end[0],"reflection":run.last.get("reflection")},terminal=end[1]["data"]["terminal_state"],
                      disposition=result["termination"],reflection_eligible=result["learning_eligible"])
            return dict(outcome=result,measurements=metric,reflection=reflection,tip=tip,terminal=end[1]["data"]["terminal_state"]),review
    finally:
        h.db.close()
