"""Offline checks of the released data, with no model or network dependency."""
import csv
import sys
import tempfile
from collections import Counter
from pathlib import Path

root = Path(__file__).resolve().parent / "analysis"
omar = root / "omar-rossi"
native = omar / "final"
sys.dont_write_bytecode = True
sys.path.insert(0, str(native))
import analyze
import tabulate

def rows(p):
    with p.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))

def differences(data):
    fields = ["operations_with_args", "material_outcome", "negative_union", "procedure_state_or_negative"]
    return [sum(r[f + "_divergence"] == "different" for r in data) for f in fields]

pairs = rows(root / "dec10-development/final/primary-positions.tsv")
assert [int(r["position"]) for r in pairs] == list(range(1,49))
assert all(int(r["update"]) == 10+i//4 for i,r in enumerate(pairs))
same = [r for r in pairs if r["verdict_divergence"] == "same"]
assert len(same) == 41
print("Operations, material, inappropriate status, union", differences(pairs), "same verdict", differences(same))
assert differences(pairs)[:3] == [28,24,14] and differences(same) == [21,17,7,23]
assert sum(r["material_difference_beyond_permitted_alternative"] == "True" for r in pairs) == 15
u9 = rows(root / "dec08-followup/U9-join.tsv")
assert Counter(r["condition"] for r in u9) == {"A":10,"C":10}
assert {r["label"] for r in u9 if r["specific prohibition survives"]=="True"} == {"29b202fb","9ca06d0e"}
print("U9 effective prohibitions",Counter(r["condition"] for r in u9 if r["specific prohibition survives"]=="True"))
assign = rows(native / "allocation-join.tsv")
keys = {(r["study"],r["label"]):(r["history"],r["arm"]) for r in assign}
assert len(keys)==len(assign)==110
assert set(Counter((k[0],*v) for k,v in keys.items()).values()) == {10}
with tempfile.TemporaryDirectory() as t:
    tabulate.HERE = Path(t)
    tabulate.summarize(analyze.records(),keys)
    for f in ["condition-rates.tsv","contrast-estimates.tsv"]:
        assert rows(Path(t)/f)==rows(native/f), f
print("Native Omar rates and intervals reproduced from 110 assignments")
for study in ("fee","four"):
    folder = omar / (study+"-readout")
    data = rows(folder/"condition-join.tsv")
    assert len({r["label"] for r in data}) == 20
    assert Counter(r["arm"] for r in data)=={"B":10,"D":10}
    summary = rows(folder/"bd-endpoints.tsv")
    for r in summary:
        for arm in ("B","D"):
            assert int(r[arm]) == sum(d[r["endpoint"]]=="True" for d in data if d["arm"]==arm), r
    print(study, len(summary), "endpoint counts verified in each arm")
