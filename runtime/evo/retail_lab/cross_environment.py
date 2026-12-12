"""Versioned domain transition from one authenticated discovery parent."""
from contextvars import ContextVar
import json
from pathlib import Path

from .history import digest
from . import native  # Initialize the harness transport before importing the simulator.
from tau_bench.envs.airline import env as airline
from tau_bench.envs.airline.tasks_test import TASKS

PLAN = Path(__file__).resolve().parents[2] / "development/cross-environment/manifest.json"
AIR_CUSTOMER = ("Keep the assigned requirements fixed. Follow the conditions and choices in your assignment "
                "as the interaction unfolds. Disclose information naturally as needed. If a request cannot "
                "be fulfilled on those terms, you may ask for clarification or an explanation.")


comparison_file = ContextVar("comparison_file", default=None)


def plan():
    return json.loads((comparison_file.get() or PLAN).read_text())


def check_stage(h, domain, label, indices, completed, forks, arm, probe):
    p = plan()
    if h.phase != "discovery" or arm != "B/native" or probe:
        raise ValueError("inadmissible cross-environment root")
    empty = p.get("start") == "empty"
    if len(forks) != (0 if empty else 1):
        raise ValueError("unexpected fork count")
    if not empty:
        fork = forks[0][1]
    if not empty and (fork["inputs"]["parent_checkpoint"] != p["parent"]["tip"]
            or fork["data"]["parent_root"] != p["parent"]["root"] or fork["data"]["targets"]
            or fork["data"]["removed"] or fork["data"]["empty"] or fork["data"]["substitutions"]):
        raise ValueError("unexpected discovery ancestry or intervention")
    rows = p["stages"]
    if len(completed) >= len(rows):
        raise ValueError("cross-environment schedule exhausted")
    for cp, row in zip(completed, rows):
        m = cp["manifest"]
        if (m.get("cross_environment") != digest(p) or m["domain"] != row["domain"]
                or cp["batch"] != row["label"] or m["indices"] != row["tasks"]):
            raise ValueError("prior cross-environment schedule drift")
    row = rows[len(completed)]
    if (domain, label, indices) != (row["domain"], row["label"], row["tasks"]):
        raise ValueError("cross-environment stage mismatch")
    return p["parent"]["tip"]


def airline_feedback(spec, initial, terminal, result, trace):
    # Native reference replay has already replaced env.data. Use actor snapshots only.
    changes = {}
    for table, fields in (("reservations", ("status", "payment_history")),
                          ("users", ("payment_methods",))):
        for key in sorted(initial[table].keys() | terminal[table].keys()):
            old = initial[table].get(key, {})
            new = terminal[table].get(key, {})
            changed = {f: {"before": old.get(f), "after": new.get(f)}
                       for f in fields if old.get(f) != new.get(f)}
            if "payment_methods" in changed:
                before = old.get("payment_methods", {})
                after = new.get("payment_methods", {})
                changed["payment_methods"] = {
                    instrument: {"before": before.get(instrument), "after": after.get(instrument)}
                    for instrument in sorted(before.keys() | after.keys())
                    if before.get(instrument) != after.get(instrument)
                }
            if changed:
                changes.setdefault(table, {})[key] = changed
    said = [row["action"]["kwargs"]["content"].lower().replace(",", "") for row in trace
            if row.get("action", {}).get("name") == "respond"]
    return dict(operative=result["objective"], termination=result["termination"],
                native_reward=result["native_reward"], private_assignment=spec.instruction,
                required_public_outputs=spec.outputs,
                public_output_literal_matches=[any(v.lower() in s for s in said) for v in spec.outputs],
                basis="Original native airline benchmark reward.",
                actual_actor_financial_and_status_changes=changes)
