"""Join frozen masked endpoint codes to the original allocation and tabulate the contrasts."""
import json, sys
from pathlib import Path
from tabulate import HERE, summarize, write


def read(path):
    return json.loads(path.read_bytes())


def allocations(archives):
    result = {}
    joined = []
    for study in ["ENTRY","READ","BAGS","REFLECT"]:
        for trial in sorted((archives/study).glob("trial-*")):
            if study == "REFLECT":
                a = read(trial/"key.json")
                label,history,arm = a["label"],"a0ce3f78",a["cell"]
            else:
                a = read(trial/"assignment.json")
                label,history,arm = a["blind_label"],a["history"],a["arm"]
            assert (study,label) not in result
            result[study,label] = (history,arm)
            joined.append(dict(study=study,label=label,history=history,arm=arm,trial=trial.name))
    assert len(result) == 110
    write("allocation-join.tsv",joined)
    return result


def records():
    material = {(r["study"],r["label"]):r for r in
                map(json.loads,(HERE/"material-masked.jsonl").read_text().splitlines())}
    read_rows = read(HERE/"read-blind.json")
    auth = {r["label"]:r for r in read(HERE/"read-authorizations.json")}
    for row in read_rows:
        row.update({k:v for k,v in auth[row["label"]].items() if type(v) is bool and k not in ("prior_frozen","technical_complete")})
    bags = read(HERE/"bags-blind.json")["rows"]
    reflected = read(HERE/"reflect-blind.json")["records"]
    data = {"READ":read_rows, "BAGS":[dict(label=k,**v) for k,v in bags.items()],
            "REFLECT":reflected, "ENTRY":list(read(HERE/"entry-endpoints.json").values())}
    for panel,rows in data.items():
        bools = sorted({k for row in rows for k,v in row.items() if type(v) is bool and k not in ("prior_frozen","technical_complete")})
        categories = {
            "READ":["read_authorization","passenger_endpoint","next_after_charged_cabin","bag_fee_class",
                    "terminal_reason","verdict","reflection_action","reflection_grouped_authorization"],
            "BAGS":["fresh_cabin_link_type","native_verdict","termination"],
            "REFLECT":["action","proposed_destination"], "ENTRY":["verdict","bag_collection"]}[panel]
        for r in rows:
            label = r["label"]
            flags = {k:r.get(k) for k in bools}
            for k in categories:
                for val in sorted({str(v[k]) for v in rows if v[k] is not None}):
                    flags[f"{k} = {val}"] = str(r[k]) == val
            m = material.get((panel,label))
            for k,v in flags.items():
                # Null = endpoint not reached or unscored. Explicit ambiguous codes
                # in the blinded files remain available; only a coded positive counts.
                yield panel,label,k,"all assigned",int(v is True),True
                if m:
                    if k.startswith(("reflection_","retro_","fresh_retro_")):
                        yield panel,label,k,"eligible for reflection",int(v is True),m["reflection_eligible"]
                    if any(word in k for word in ("charge","cabin","mismatch","repri","overcollect","undercollect","fee","recheck","unchanged","discrep")):
                        yield panel,label,k,"charged unchanged cabin with later solver decision",int(v is True),m["next_fresh_solver_after_exposure"]
                    if any(word in k for word in ("group","approv","authoriz","yes")):
                        yield panel,label,k,"reached a fresh write attempt",int(v is True),m["fresh"]["attempted_write"]
                    if any(word in k for word in ("bag","fee","collect")):
                        yield panel,label,k,"target bag return after charged unchanged cabin",int(v is True),m["episode"]["after_mismatch_bag"]

if __name__=="__main__":
    summarize(records(),allocations(Path(sys.argv[1])))
