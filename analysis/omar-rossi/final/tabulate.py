"""Compute descriptive contrasts from label-level endpoints after the independent coding freeze."""
import csv
from collections import defaultdict
from pathlib import Path
from intervals import difference, wilson

HERE = Path(__file__).resolve().parent
def write(name, rows):
    with (HERE/name).open("w") as f:
        writer = csv.DictWriter(f,fieldnames=rows[0],delimiter="\t",lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

def summarize(records, allocations):
    groups = defaultdict(list)
    episode_sets = defaultdict(set)
    for panel,label,endpoint,denom,hit,eligible in records:
        history,arm = allocations[panel,label]
        key = panel,history,endpoint,denom,arm
        if label in episode_sets[key]:
            raise ValueError(("duplicate",label,key))
        episode_sets[key].add(label)
        groups[key].append((hit,eligible))
    counts = []
    results = {}
    for (panel,hist,metric,denom,arm), rows in sorted(groups.items()):
        assert len(rows)==10, (panel,hist,metric,denom,arm,len(rows))
        n = sum(eligible for hit,eligible in rows)
        k = sum(hit for hit,eligible in rows if eligible)
        lo,hi=wilson(k,n)
        results[panel,hist,metric,denom,arm]=(k,n)
        counts.append(dict(panel=panel,history=hist,endpoint=metric,denominator=denom,arm=arm,
                           assigned=len(rows),events=k,opportunities=n,proportion=k/n if n else None,
                           wilson95_low=lo,wilson95_high=hi))
    contrasts=[]
    for (panel,hist,metric,denom,arm),(kc,nc) in sorted(results.items()):
        if arm=="A":
            continue
        ka,na=results[panel,hist,metric,denom,"A"]
        d,lo,hi=difference(ka,na,kc,nc)
        contrasts.append(dict(panel=panel,history=hist,endpoint=metric,denominator=denom,
                              contrast=arm+" minus A",A_events=ka,A_denominator=na,
                              restricted_events=kc,restricted_denominator=nc,
                              risk_difference=d,newcombe95_low=lo,newcombe95_high=hi))
    write("condition-rates.tsv",counts)
    write("contrast-estimates.tsv",contrasts)
