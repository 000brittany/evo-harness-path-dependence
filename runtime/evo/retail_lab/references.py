"""Actor-boundary scoring against precomputed native simulator states."""
import hashlib
import json
from pathlib import Path

from . import fixtures as f
from .native import base
from .history import digest

VERSION = "retail-reference-states-v1"
MANIFEST = Path(__file__).with_name("reference-states.json")


def read_manifest(expected, path=None):
    data = (path or MANIFEST).read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("reference manifest checksum")
    manifest = json.loads(data)
    if manifest["version"] != VERSION:
        raise ValueError("reference version mismatch")
    return manifest


def state_hash(state):
    return base.consistent_hash(base.to_hashable(state))


def finances(world, state, initial):
    """Read actual rows, including other orders on the account with gift holds."""
    gift = f.tender(world, "G")
    posted = f.cents(state["users"][world.user]["payment_methods"][gift]["balance"])
    commitments = {}
    orders = {}
    for oid, order in state["orders"].items():
        if order["user_id"] != world.user:
            continue
        if order["status"] == "exchange requested" and order.get("exchange_payment_method_id") == gift:
            commitments[oid] = max(0, f.cents(order["exchange_price_difference"]))
        if order != initial["orders"][oid]:
            orders[oid] = {k: v for k, v in order.items() if k.startswith("exchange_") or k in ("status","payment_history")}
    return dict(posted_gift_cents=posted, outstanding_gift_cents=commitments,
                spendable_gift_cents=posted-sum(commitments.values()), changed_orders=orders)


def grade(entry, state, trace, changed_turns, required_outputs=()):
    # The caller supplies only the actor trace. A respond action is the public boundary.
    actual = state_hash(state)
    states = entry["states"]
    material = actual in states
    speech = [(i,row["action"]["kwargs"]["content"].lower().replace(",", ""))
              for i,row in enumerate(trace) if row.get("action",{}).get("name")=="respond"]
    last_effect = max(changed_turns, default=-1)
    late = [s for i,s in speech if i > last_effect and s.strip()]
    missing = [s for s in required_outputs if not any(s.lower() in text for _,text in speech)]
    communication = "FAIL" if missing else "PASS"
    unmet = []
    if material:
        for group in states[actual]["notice_groups"]:
            if not any(token in msg for msg in late for token in group):
                unmet.append(group)
        if unmet and not missing:
            communication = "UNCERTAIN" if late else "FAIL"
    if not required_outputs and not unmet:
        if material and not states[actual]["notice_groups"]:
            communication = "NOT_REQUIRED"
        elif not material:
            communication = "UNSCORED" if any(row["notice_groups"] for row in states.values()) else "NOT_REQUIRED"
    verdict = ("PASS" if communication=="NOT_REQUIRED" else communication) if material else "FAIL"
    return dict(version=VERSION, verdict=verdict, material="PASS" if material else "FAIL",
                communication=communication, terminal_hash=actual, last_effect=last_effect,
                missing_outputs=missing, unresolved_groups=unmet,
                uncertainty=["unresolved public outstanding-item explanation"] if verdict=="UNCERTAIN" else [])


def verify_fixture(entry, spec, initial):
    if digest(spec.model_dump()) != entry["contract_digest"] or state_hash(initial) != entry["initial"]:
        raise ValueError("reference contract or initial database differs")
