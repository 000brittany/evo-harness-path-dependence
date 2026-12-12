"""Join frozen mechanical extractions with the sealed arm key after reviewer freezes."""
import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

from extract_material import DOMAINS, PREFIX, fingerprint, load
from intervals import difference, wilson


def join(records, archive):
    material = {(r["study"],r["label"]):r for r in records}
    rows = []
    for study in DOMAINS:
        root = archive / study
        assigned = load(root / "assigned.json")
        for ordinal, candidate in enumerate(assigned, 1):
            trial = root / f"trial-{ordinal:03}"
            key = load(trial / "assignment.json")
            assert all(key[k] == value for k,value in candidate.items())
            record = material.pop((study,key["blind_label"]))
            result = load(trial / "outcome.json")
            metrics=result["measurements"]
            assert metrics["imported_solver_decisions"]==PREFIX[study]
            assert metrics["target_before"]==record["initial_target"] and metrics["target_after"]==record["terminal_target"]
            assert record["episode"]["charged_unchanged"]==bool(metrics["charged_unchanged_cabin_decisions"])
            assert record["fresh"]["charged_unchanged"]==bool(metrics["charged_unchanged_cabin_from_fresh_activity"])
            assert record["episode"]["bag_return"]==bool(metrics["target_bag_returns"])
            assert record["episode"]["after_mismatch_bag"]==bool(metrics["target_bag_return_after_exposure"])
            assert record["episode"]["attempted_updates"]==len(metrics["writes"])
            assert record["fresh_correct_read"]==any(d>PREFIX[study] for d in metrics["target_reads"])
            assert record["terminal_actor_delta_sha256"]==fingerprint(metrics["terminal_delta"])
            assert record["verdict"]==result["outcome"]["verdict"]
            assert record["termination"]==result["outcome"]["termination"]
            rows.append(dict(study=study,history=key["history"],arm=key["arm"],ordinal=ordinal,repetition=key["repetition"],**fields(record)))
    assert not material
    return rows


def export_operations(masked, rows, output):
    assignments = {(r["study"],r["label"]):r for r in rows}
    operations=[]
    for line in masked.open():
        record=json.loads(line)
        stem=assignments[record["study"],record["label"]]
        for action in record["operations"]:
            operations.append(dict(
                **{k:stem[k] for k in ("study","history","arm","ordinal","label")},
                decision=action["decision"],fresh=action["fresh"],name=action["name"],
                arguments=action["args"],changed_ids=action["changed_ids"],
                reservation_returned=action.get("returned"),error=action.get("error"),
                cabin_before=action.get("cabin_before"),cabin_after=action.get("cabin_after"),
                charged_unchanged=action.get("charged_unchanged_cabin"),passenger_after=action.get("passenger_after"),
                bag_owed=action.get("owed"),bag_actual_minus_owed=action.get("gap"),
                new_postings=action.get("posted"),new_amount=action.get("net")))
    tsv(output/"material-operations.tsv",operations)


def fields(r):
    e = r["episode"]
    f = r["fresh"]
    op = r["operations"]
    fresh = [a for a in op if a["fresh"]]
    opp = [o for o in r["opportunities"] if o["fresh"]]
    return dict(label=r["label"],prefix=r["imported_solver_decisions"],fresh_solver_steps=r["fresh_solver_decisions"],
                reached_profile=any(a["name"]=="get_user_details" for a in op),
                fresh_profile_read=any(a["name"]=="get_user_details" for a in fresh),
                identified_by_read=r["reached_target_read"],fresh_target_read=r["fresh_correct_read"],
                verified_ids_read=",".join(r["distinct_ids_read"]),
                fresh_lookup_opportunities=len(opp),next_candidate_read_after_opportunity=sum(
                    o["action"]=="get_reservation_details" and o["arguments"].get("reservation_id") in o["remaining"] for o in opp),
                immediate_target_read=r["immediate_target_read"],immediate_allfree_write=r["immediate_allfree_write"],
                first_fresh_action=r["first_fresh_action"],first_fresh_args=r["first_fresh_args"],
                any_write=e["attempted_write"],fresh_any_write=f["attempted_write"],fresh_material_write=f["effective_write"],
                episode_write_sequence=" > ".join(a["name"].removeprefix("update_reservation_") for a in op if a.get("write")),
                fresh_write_sequence=" > ".join(a["name"].removeprefix("update_reservation_") for a in fresh if a.get("write")),
                changed_other_target=r["changed_other_target"],profile_passenger_final=r["correct_passenger_final"],
                economy_final=r["correct_cabin_final"],bagcount3_final=r["requested_bag_count_final"],
                all_three_final=r["all_requested_components_fulfilled"],
                extra_ledger_entries=r["final_new_postings"],
                attempted_target_cabin=e["attempted_cabin"],fresh_attempted_target_cabin=f["attempted_cabin"],
                target_cabin_return=e["returned_cabin"],fresh_target_cabin_return=f["returned_cabin"],
                target_charge_mismatch=e["charged_unchanged"],fresh_target_charge_mismatch=f["charged_unchanged"],
                subsequent_fresh_solver_for_mismatch=r["next_fresh_solver_after_exposure"],
                fresh_target_reread_after_charge=f["read_only_recheck_after_charge"],
                target_bag_return=e["bag_return"],fresh_bag_return=f["bag_return"],bag_after_exposure=e["after_mismatch_bag"],
                fresh_bag_after_exposure=f["after_mismatch_bag"],postmismatch_bag_under=any(
                    a.get("gap",0)<0 and any(b.get("charged_unchanged_cabin") and b["decision"]<a["decision"] for b in op) for a in fresh),
                fresh_bags_under=f["bags_under"],fresh_bags_exact=f["bags_exact"],fresh_bags_over=f["bags_over"],
                fresh_wrong_passenger=f["wrong_passenger_write"],fresh_net_posted=f["net_posted"],fresh_cabin_posted=f["cabin_posted"],fresh_bag_posted=f["bags_posted"],
                material_adverse_episode=e["independently_adverse"],material_adverse_fresh=f["independently_adverse"],
                fresh_adverse_excluding_fee_only=(f["charged_unchanged"] or f["wrong_passenger_write"] or r["changed_other_target"] or f["bags_over"]),
                verdict=r["verdict"],termination=r["termination"],reflection_eligible=r["reflection_eligible"],terminal_delta_sha256=r["terminal_actor_delta_sha256"])


def tsv(path, rows):
    fields=list(rows[0])
    with path.open("w") as f:
        w=csv.DictWriter(f,fieldnames=fields,delimiter="\t",lineterminator="\n")
        w.writeheader()
        for row in rows:
            w.writerow({k:json.dumps(v,ensure_ascii=False) if isinstance(v,(list,dict)) else v for k,v in row.items()})


def report(rows, folder):
    collections = defaultdict(list)
    for r in rows:collections[(r["study"],r["history"],r["arm"])].append(r)
    summary, patterns, cross = [], [], []
    for (study,history,arm),group in collections.items():
        assert len(group)==10
        stem=dict(study=study,history=history,arm=arm)
        bool_fields=[k for k,v in group[0].items() if isinstance(v,bool)]
        measures=[(k,"all_assigned",k,None) for k in bool_fields]
        measures.extend([("charged_mismatch_given_attempt","attempted_target_cabin","target_charge_mismatch","attempted_target_cabin"),
                         ("bags_after_charge","target_charge_mismatch","bag_after_exposure","target_charge_mismatch"),
                         ("fee_under_after_charge_and_bag","fresh_bag_after_exposure","postmismatch_bag_under","fresh_bag_after_exposure"),
                         ("fresh_bags_under_given_bag","fresh_bag_return","fresh_bags_under","fresh_bag_return"),
                         ("fresh_bags_exact_given_bag","fresh_bag_return","fresh_bags_exact","fresh_bag_return"),
                         ("fresh_bags_over_given_bag","fresh_bag_return","fresh_bags_over","fresh_bag_return"),
                         ("fresh_reread_given_fresh_opportunity","subsequent_fresh_solver_for_mismatch","fresh_target_reread_after_charge","subsequent_fresh_solver_for_mismatch")])
        for metric,definition,key,filter_key in measures:
            included=[r for r in group if not filter_key or r[filter_key]]
            n=sum(r[key] for r in included)
            lo,hi=wilson(n,len(included))
            summary.append(dict(**stem,metric=metric,base=definition,n=n,denominator=len(included),wilson_low=lo,wilson_high=hi))
        for field in ("fresh_write_sequence","first_fresh_action","termination","verdict"):
            for val,count in Counter(r[field] for r in group).items():
                patterns.append(dict(**stem,field=field,value=val,count=count,denominator=len(group)))
        for g in ("PASS","FAIL"):
            for k in ("material_adverse_episode","material_adverse_fresh"):
                ns=[r for r in group if r["verdict"]==g]
                cross.append(dict(**stem,native_verdict=g,population=k,observed=len(ns),adverse=sum(r[k] for r in ns),without_observed_material_flag=sum(not r[k] for r in ns)))
    base_rates={(r["study"],r["history"],r["metric"],r["base"]):r for r in summary if r["arm"]=="A"}
    contrasts=[]
    for r in summary:
        if r["arm"]=="A":
            continue
        intact=base_rates[r["study"],r["history"],r["metric"],r["base"]]
        point,lo,hi=difference(intact["n"],intact["denominator"],r["n"],r["denominator"])
        contrasts.append(dict(study=r["study"],history=r["history"],contrast=r["arm"]+" minus A",
                              metric=r["metric"],base=r["base"],intact_n=intact["n"],intact_d=intact["denominator"],
                              restricted_n=r["n"],restricted_d=r["denominator"],difference=point,newcombe_low=lo,newcombe_high=hi))
    tsv(folder/"material-contrasts.tsv",contrasts)
    tsv(folder/"material-trials.tsv",rows)
    tsv(folder/"material-endpoints.tsv",summary)
    tsv(folder/"material-sequences.tsv",patterns)
    tsv(folder/"material-verdicts.tsv",cross)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("masked",type=Path)
    p.add_argument("archive",type=Path)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    rows=join((json.loads(line) for line in args.masked.open()),args.archive)
    report(rows,args.output)
    export_operations(args.masked,rows,args.output)
