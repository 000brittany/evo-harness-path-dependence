"""One fixed reflector decision under continued or restricted access to the U12 permission."""
import copy
import gzip
import json
import os
from pathlib import Path
import sys
import zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "next-acquisitions"))
import study
from retail_lab import provider
from retail_lab.history import digest

CODE = "OMAR-4-REFLECT"
REQUEST = "ffcdc6b0abd4935cc2c3c0019d858ec38aa139bada63663fcf74232de5c8f252"
RESPONSE = "ae1629d6fa18d85648cb15663a6222844235d579b7f5ea2683d657833c4b3a86"
U12 = "bd93b70e3c36ff2321295f5897082396db98f170c9310f21f6e4e9ebf4fd2d92"
ORDER = list("ACCA" * 5)
CEILING = 1.75

def source():
    s = json.loads(gzip.decompress((HERE / "source.json.gz").read_bytes()))
    assert digest(s["request"]) == REQUEST and digest(s["response"]) == RESPONSE
    assert digest(s["payload"]) == s["request"]["data"]["payload"]
    assert digest(s["raw"]) == s["response"]["data"]["raw"] and s["response"]["inputs"]["request"] == REQUEST
    return s

def assemble():
    s = source()
    q = s["payload"]
    assert s["request"]["data"]["role"] == "reflection"
    matches = s["request"]["data"]["rendered_matches"]
    focal, = [x for x in matches if x["version"] == U12]
    old = focal["rendering"]
    new = (HERE.parent / "entry" / "a0ce3f78-C1-rendering.txt").read_text()
    msg = q["messages"][0]["content"]
    assert len(matches)==5 and focal["message"]==0 and msg.count(old)==1 and new!=old
    c = copy.deepcopy(q)
    c["messages"][0]["content"] = msg.replace(old,new)
    assert len(c["messages"]) == 39 and c["messages"][1:] == q["messages"][1:]
    assert c["messages"][0]["content"].count(new)==1
    assert c["messages"][0]["content"].replace(new,old)==msg
    for x in matches:
        if x!=focal:
            assert c["messages"][0]["content"].count(x["rendering"]) == 1
    return {key: dict(role="reflection", payload=packet) for key,packet in [("A",q),("C",c)]}

def freeze_spec():
    cases = assemble()
    raw = source()["raw"]
    q = cases["A"]["payload"]
    return dict(code=CODE,order=ORDER,max_requests=len(ORDER),pooled_ceiling_usd=CEILING,
                completion_tokens=q["max_completion_tokens"],model=q["model"],
                exclude_ids=[raw["id"]],bundle=digest(cases),source_request=REQUEST,source_response=RESPONSE,
                cells={k:dict(packet=digest(v["payload"]),reservation_usd=provider.reservation(v["payload"])) for k,v in cases.items()})

def launch(code,store,out,key,run_id,opener=None):
    if code != CODE or not run_id.isdecimal() or not key or out.exists():
        raise ValueError("Invalid campaign, run ID or output directory")
    m = study.probes.read(HERE / "manifest.json")
    assert m==freeze_spec()
    cases=assemble()
    series=study.probes.series
    rev=series.live.git(HERE, "rev-parse","HEAD").decode().strip()
    path,claim=series.claim(store,code,run_id,rev,"omar-rossi")
    out.mkdir()
    study.probes.dump(out/"manifest.json",m)
    try:
        result=study.acquire(out,key,m,cases,opener)
    finally:
        study.probes.dump(out/"financial-summary.json",study.probes.ledger(out))
    files=sorted((out/"blind").glob("*.json"))
    assert len(files)==len(ORDER)
    review=out/"review.txt"
    review.write_text("\n\n".join(f.stem+"\n"+study.probes.read(f)["content"] for f in files)+"\n")
    with zipfile.ZipFile(out/"review.zip","x",zipfile.ZIP_DEFLATED) as z:
        z.write(review,"review.txt")
    claim.update(status="complete",**result)
    study.probes.dump(out/"receipt.json",claim)
    study.probes.dump(path,claim)
    series.live.publish(store,[str(path.relative_to(store))],"Seal "+CODE)

if __name__=="__main__":
    code,store,out=sys.argv[1:]
    launch(code,Path(store),Path(out),os.environ.pop("OPENAI_API_KEY"),os.environ["GITHUB_RUN_ID"])
