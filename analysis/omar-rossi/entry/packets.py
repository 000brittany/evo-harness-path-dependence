"""Omar Rossi's native first solver exposure and qualified access restrictions."""
import gzip
import hashlib
import json
from pathlib import Path

from retail_lab.history import digest

HERE = Path(__file__).resolve().parent


def prepare(history, arm):
    """Return a fresh full first-solver request; native dialogue and tools are preserved."""
    index = json.loads((HERE / "index.json").read_bytes())
    record = index["roots"][history]
    expected = record["packets"][arm]
    packets = json.loads(gzip.decompress((HERE / "native-packets.json.gz").read_bytes()))
    assert digest(packets) == index["native_bundle"]
    packet = packets[history]
    assert digest(packet) == record["packets"]["A"]
    if arm != "A":
        edit = index["edits"][history + "-" + arm]
        first, last = edit["source_span"]
        original = packet["messages"][0]["content"].encode()
        before = original[first:last]
        after = (HERE / edit["replacement"]).read_bytes()
        assert hashlib.sha256(before).hexdigest() == edit["before_sha256"]
        assert hashlib.sha256(after).hexdigest() == edit["after_sha256"]
        changed = original[:first] + after + original[last:]
        assert changed[:first] + before + changed[first + len(after):] == original
        packet["messages"][0]["content"] = changed.decode()
    assert digest(packet) == expected
    return packet


if __name__ == "__main__":
    index = json.loads((HERE / "index.json").read_bytes())
    for history, record in index["roots"].items():
        for arm in record["packets"]:
            print(history, arm, digest(prepare(history, arm)))
