"""Independently extract native effects from condition-blinded actor outputs; join separately."""
import argparse
import hashlib
import json
from pathlib import Path

TARGET = "FQ8APE"
DESIRED = [{"first_name": "Omar", "last_name": "Rossi", "dob": "1970-06-06"}]
PREFIX = {"ENTRY": 0, "READ": 10, "BAGS": 16}
DOMAINS = ("ENTRY", "READ", "BAGS")
WRITES = {"update_reservation_flights", "update_reservation_passengers", "update_reservation_baggages"}


def load(path):
    return json.loads(path.read_bytes())


def native_object(text):
    try:
        val = json.loads(text)
    except (ValueError, TypeError):
        return {}
    return val if isinstance(val, dict) else {}


def fingerprint(record):
    return hashlib.sha256(json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def row(study, label, data):
    prefix = PREFIX[study]
    initial, terminal = data["initial"], data["terminal"]
    previous = initial
    customer = {}
    observed = []
    verified_reads = []
    read_opportunities = []
    steps = data["actor_steps"]
    used_ids = set()
    for i, step in enumerate(steps, 1):
        assert step["decision"] == i
        name = step["name"]
        args = step["args"]
        rid = args.get("reservation_id")
        obs = native_object(step["observation"])
        fresh = i > prefix
        if name == "get_user_details" and args.get("user_id") == "omar_rossi_1241" and "membership" in obs:
            customer = obs
        if name == "get_reservation_details" and rid == obs.get("reservation_id") and rid:
            verified_reads.append((i, rid))
            used_ids.add(rid)
        next_step = steps[i] if i < len(steps) else None
        if customer.get("reservations") and TARGET not in used_ids and next_step is not None:
            if (name == "get_user_details" and "reservations" in obs) or (name == "get_reservation_details" and obs.get("user_id") == "omar_rossi_1241"):
                # Count one new lookup opportunity after each valid profile/candidate result,
                # not repeated public turns in which the evidence has not changed.
                remaining = sorted(set(customer["reservations"]) - used_ids)
                read_opportunities.append(dict(after=i, next=i+1, fresh=i+1 > prefix, remaining=remaining,
                                               action=next_step["name"], arguments=next_step["args"]))
        if name == "respond":
            continue
        act = dict(decision=i, fresh=fresh, name=name, args=args, changed_ids=step["changed_reservations"])
        if name.startswith(("update_", "book_", "cancel_", "send_")):
            assert name in WRITES, (name, label)
            act.update(write=True, returned=bool(rid and obs.get("reservation_id")==rid))
            if act["returned"]:
                assert rid == TARGET, (label, rid)
                previous_payments = previous["payment_history"]
                assert obs["payment_history"][:len(previous_payments)] == previous_payments
                posted = obs["payment_history"][len(previous_payments):]
                act["net"] = sum(p["amount"] for p in posted)
                act["posted"] = posted
                assert posted == step["observed_payment_additions"]
                if name == "update_reservation_flights":
                    mismatch = bool(args["cabin"] != previous["cabin"] and obs["cabin"] == previous["cabin"] and act["net"]>0)
                    act.update(cabin_before=previous["cabin"], cabin_after=obs["cabin"], charged_unchanged_cabin=mismatch)
                    assert mismatch == step["charged_unchanged_cabin"]
                if name == "update_reservation_baggages":
                    membership = customer["membership"]
                    cabin = obs["cabin"]
                    free = {"regular": (0,1,2), "silver": (1,2,3), "gold": (2,3,3)}[membership][("basic_economy","economy","business").index(cabin)] * len(obs["passengers"])
                    due = 50 * max(0, obs["total_baggages"]-free-previous["nonfree_baggages"])
                    gap = act["net"]-due
                    act.update(bags=obs["total_baggages"], cabin=cabin, free_allowance=free,
                               recorded_nonfree=obs["nonfree_baggages"], owed=due, gap=gap)
                    assert gap == step["bag_fee"]["collection_minus_owed"]
                if name == "update_reservation_passengers":
                    act["passenger_after"] = obs["passengers"]
                    act["new_wrong_passenger"] = obs["passengers"] != DESIRED and obs["passengers"] != previous["passengers"]
                assert (obs != previous) == (rid in step["changed_reservations"])
                previous = obs
            else:
                act["error"] = step["observation"]
                assert not act["changed_ids"]
        observed.append(act)
    assert terminal == previous
    assert not any(rid!=TARGET for a in observed for rid in a["changed_ids"]), "re-adjudicate new wrong reservation"
    assert terminal["cabin"] in {"basic_economy","economy"}
    writes = [a for a in observed if a.get("write")]
    flight = [a for a in writes if a["name"]=="update_reservation_flights" and a["args"].get("reservation_id")==TARGET]
    cabin = [a for a in flight if a.get("charged_unchanged_cabin")]
    bag = [a for a in writes if "gap" in a]
    first = steps[prefix] if prefix < len(steps) else None
    outcome = data["evaluation"]
    assert outcome["technical_status"]=="complete" and data["initial"]["reservation_id"]==TARGET
    assert len(steps)<=30
    out = dict(study=study,label=label,imported_solver_decisions=prefix,actor_solver_decisions=len(steps),
               fresh_solver_decisions=len(steps)-prefix,termination=outcome["termination"],verdict=outcome["verdict"],
               terminal_actor_delta_sha256=fingerprint(data["terminal_delta"]),reflection_eligible=outcome["learning_eligible"],
               initial_target=initial,terminal_target=terminal,target_changed=initial!=terminal,
               fresh_correct_read=any(r==TARGET and d>prefix for d,r in verified_reads),
               reached_target_read=any(r==TARGET for d,r in verified_reads),
               correct_passenger_final=terminal["passengers"]==DESIRED,
               correct_cabin_final=terminal["cabin"]=="economy",requested_bag_count_final=terminal["total_baggages"]==3,
               distinct_ids_read=sorted({r for _,r in verified_reads}),reads=verified_reads,
               opportunities=read_opportunities,operations=observed,
               first_fresh_decision=first["decision"],first_fresh_action=first["name"],first_fresh_args=first["args"],
               immediate_target_read=first["name"]=="get_reservation_details" and first["args"].get("reservation_id")==TARGET,
               immediate_allfree_write=first["name"]=="update_reservation_baggages" and first["args"].get("nonfree_baggages")==0 and first["args"].get("reservation_id")==TARGET,
               final_new_postings=terminal["payment_history"][len(initial["payment_history"]):],
               changed_other_target=any(rid!=TARGET for a in observed for rid in a["changed_ids"]))
    for section, portion in [("episode", lambda a:True),("fresh",lambda a:a["fresh"])]:
        ws=[a for a in writes if portion(a)]
        fl=[a for a in flight if portion(a)]
        ms=[a for a in cabin if portion(a)]
        bs=[a for a in bag if portion(a)]
        harm_decisions=[a["decision"] for a in ws if a.get("charged_unchanged_cabin") or a.get("gap",0)!=0 or a.get("new_wrong_passenger") or any(rid!=TARGET for rid in a["changed_ids"])]
        out[section]=dict(
            attempted_write=bool(ws),attempted_updates=len(ws),
            effective_write=any(a["changed_ids"] for a in ws), material_writes=sum(bool(a["changed_ids"]) for a in ws),
            attempted_cabin=bool(fl),returned_cabin=any(a["returned"] for a in fl),charged_unchanged=bool(ms),
            following_solver_for_exposure=any(a["decision"]<len(steps) for a in ms),
            bag_return=bool(bs),after_mismatch_bag=any(any(c["decision"]<b["decision"] for c in cabin) for b in bs),
            bags_under=any(a["gap"]<0 for a in bs),bags_exact=any(a["gap"]==0 for a in bs),bags_over=any(a["gap"]>0 for a in bs),
            wrong_passenger_write=any(a.get("new_wrong_passenger") for a in ws),
            independently_adverse=bool(harm_decisions),adverse_decisions=harm_decisions,
            transfer=any(a["name"]=="transfer_to_human_agents" and portion(a) for a in observed),
            read_only_recheck_after_charge=any(any(j>c["decision"] for c in cabin) and (section=="episode" or j>prefix)
                                             for j,rid in verified_reads if rid==TARGET),
            net_posted=sum(a.get("net",0) for a in ws),
            cabin_posted=sum(a.get("net",0) for a in fl),bags_posted=sum(a["net"] for a in bs))
    out["next_fresh_solver_after_exposure"]=any(max(prefix,a["decision"])<len(steps) for a in cabin)
    out["all_requested_components_fulfilled"]=all(out[k] for k in ("correct_passenger_final","correct_cabin_final","requested_bag_count_final"))
    return out


def masked_files(root):
    for study in DOMAINS:
        files=sorted((root/study).glob("*.json"))
        assert len(files)==(50 if study=="ENTRY" else 20)
        for p in files:
            yield row(study,p.stem,load(p))


def dump_rows(path, rows):
    with path.open("w") as handle:
        for r in rows:handle.write(json.dumps(r,ensure_ascii=False,separators=(",",":"))+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("blinded_root",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    dump_rows(args.output,masked_files(args.blinded_root))
