"""Rebuild the chosen batch from restorable records. Verify every replayed model request."""

from .runner import Run, WORLDS
from .history import digest


class Continuation:
    def __init__(self, parent, label, prefix=None, fresh=None, next_expected=None):
        requests = {
            k: e["data"] for k, e in parent.events("request") if e["data"]["batch"] == label
        }
        self.calls = [
            (requests[e["inputs"]["request"]], parent.get(e["data"]["raw"]))
            for _, e in parent.events("response")
            if e["inputs"]["request"] in requests
        ]
        self.prefix = len(requests) if prefix is None else prefix
        if not 0 <= self.prefix <= len(self.calls) or list(requests.values())[: self.prefix] != [
            p for p, _ in self.calls[: self.prefix]
        ]:
            raise ValueError("incomplete archived prefix")
        self.fresh, self.expected, self.n = fresh, next_expected, 0

    def __call__(self, role, payload):
        i = self.n
        self.n += 1
        if i < self.prefix:
            req, response = self.calls[i]
            if role != req["role"] or digest(payload) != req["payload"]:
                raise ValueError(f"replay divergence at request {i}")
            return response
        if i == self.prefix and self.expected is not None and (role, payload) != self.expected:
            raise ValueError("fresh decision differs from declared request")
        if self.fresh is None:
            raise ValueError("unrecorded invocation")
        raw = self.fresh(role, payload)
        if getattr(self.fresh, "route", None):
            from .provider import validate

            validate(raw, payload)
        return raw


def restore(
    parent,
    boundary,
    destination,
    *,
    prefix=None,
    fresh=None,
    next_expected=None,
    edits=None,
    empty=False,
    indices=None,
    annotations=None,
    memory_edit=None,
    reference_file=None,
):
    event = dict(parent.events("checkpoint"))[boundary]
    cfg = event["data"]["manifest"]
    label = event["data"]["batch"]
    if event["data"]["stage"] != "before":
        raise ValueError("Use a before boundary for exact replay")
    branch_phase = ("causal-probe" if parent.phase == "discovery" and
                    (fresh is not None or indices is not None or annotations is not None or memory_edit) else None)
    child = parent.fork(boundary, destination, edits, empty, phase=branch_phase)
    transport = Continuation(parent, label, prefix, fresh, next_expected)
    if cfg["output_limit"] is not None:
        transport.output_limit = cfg["output_limit"]
    run = Run(
        child,
        cfg["arm"],
        transport,
        cfg["models"],
        cfg["annotations"] if annotations is None else annotations,
        cfg.get("configuration"),
        reference_file=reference_file,
    )
    from pathlib import Path
    import hashlib, sys
    from .native import evo

    actual = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in [Path(evo.__file__), *Path(__file__).parent.glob("*.py")]
    }
    from .settings import dependencies

    if (
        dependencies() != cfg.get("dependencies")
        or actual != cfg["code"]
        or run.base != cfg["base"]
        or run.scaffold != cfg["scaffold"]
        or sys.version != cfg["python"]
    ):
        raise ValueError("restore source, runtime or data mismatch")
    if memory_edit is not None:
        if prefix is None or fresh is None or any((edits, empty, indices, annotations)):
            raise ValueError("memory edit requires an isolated fresh boundary")
        from .intervention import decision
        event_id, message, start, expected, replacement = memory_edit
        target, receipt = decision(parent,event_id,message,start,expected,replacement)
        req = dict(parent.events("request"))[event_id]["data"]
        ordered = [k for k,e in parent.events("request") if e["data"]["batch"]==label]
        original = parent.get(req["payload"])
        old_message = original["messages"][message]
        if (ordered[prefix]!=event_id or req["role"]!="solver" or old_message["role"]!="assistant"
            or old_message.get("tool_calls") or message>=len(original["messages"])-1):
            raise ValueError("requires an earlier utterance in this solver's memory")
        transport.expected=("solver",target)
        completion=run.completion
        def edited_completion(**kw):
            if transport.n==prefix:
                if kw["model"]!="solver" or kw["messages"]!=original["messages"]:
                    raise ValueError("solver transcript drift")
                kw["messages"][message]={**old_message,"content":target["messages"][message]["content"]}
                child.add("solver_memory_edit",parent_root=parent.run,receipt=receipt)
            return completion(**kw)
        run.completion=edited_completion
    run.batch(
        label,
        [WORLDS.get(i, i) for i in (cfg["indices"] if indices is None else indices)],
        cfg["probe"],
    )
    if transport.n < transport.prefix:
        raise ValueError("unconsumed prefix")
    previous = [p["data"] for _, p in parent.events("request") if p["data"]["batch"] == label]
    current = [p["data"] for _, p in child.events("request")]
    child.add(
        "request_comparison",
        {"parent_checkpoint": boundary},
        ordered_pairs=[[p["payload"], c["payload"]] for p, c in zip(previous, current)],
        lengths=[len(previous), len(current)],
        prefix=transport.prefix,
    )
    return child


def adjudicate_batch(parent, boundary, destination, annotations, fresh):
    """Regrade an interrupted batch in a child. Replay each original actor/customer turn.

    New editor invocations may interleave the archived episodes. Nothing can re-sample a
    solver/customer here. Transport-interrupted actor episodes require a different recovery.
    """
    from collections import defaultdict, deque
    from .settings import dependencies
    from . import runner
    from pathlib import Path
    import hashlib

    cp = dict(parent.events("checkpoint"))[boundary]["data"]
    cfg, label = cp["manifest"], cp["batch"]
    if (
        cp["stage"] != "before"
        or cfg["probe"]
        or any(
            e["data"]["batch"] == label and e["data"]["stage"] == "after"
            for _, e in parent.events("checkpoint")
        )
    ):
        raise ValueError("requires held developmental batch")
    if cfg["dependencies"] != dependencies() or cfg["code"] != {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in [Path(runner.evo.__file__), *Path(__file__).parent.glob("*.py")]
    }:
        raise ValueError("adjudication source drift")
    fixtures = {
        eid: e["data"]["case_index"]
        for eid, e in parent.events("fixture")
        if e["data"]["batch"] == label
    }
    outcomes = [e for _, e in parent.events("outcome") if e["data"]["batch"] == label]
    if len(outcomes) != len(cfg["indices"]) or not any(
        e["data"]["result"]["verdict"] == "UNCERTAIN" for e in outcomes
    ):
        raise ValueError("incomplete original evidence")
    calls = defaultdict(deque)
    requests = {eid: e for eid, e in parent.events("request") if e["data"]["batch"] == label}
    for eid, response in parent.events("response"):
        request = requests.get(response["inputs"]["request"])
        if request:
            r = request["data"]
            calls[fixtures.get(r["episode"]), r["role"]].append(
                (r["payload"], eid, response["data"]["raw"])
            )
    child = parent.fork(boundary, destination)
    all_reviews = {**cfg["annotations"], **annotations}

    class Regrade:
        def __call__(self, role, p):
            case = (
                dict(child.events("fixture"))[run.episode]["data"]["case_index"]
                if run.episode
                else None
            )
            queue = calls[case, role]
            if queue:
                hashed, eid, blob = queue.popleft()
                if digest(p) != hashed:
                    raise ValueError("original episode diverged")
                child.add(
                    "adjudication_replay",
                    source_response=eid,
                    parent_root=parent.run,
                    payload=hashed,
                )
                return parent.get(blob)
            if role in ("solver", "customer", "selector"):
                raise ValueError("no archived actor response")
            raw = fresh(role, p)
            if getattr(fresh, "route", None):
                from .provider import validate

                validate(raw, p)
            child.add(
                "adjudication_fresh", route=getattr(fresh, "route", "injected"), payload=digest(p)
            )
            return raw

    transport = Regrade()
    if cfg["output_limit"] is not None:
        transport.output_limit = cfg["output_limit"]
    run = Run(child, cfg["arm"], transport, cfg["models"], all_reviews,cfg.get("configuration"))
    run.batch(label, [WORLDS.get(i, i) for i in cfg["indices"]])
    if any(queue for queue in calls.values()):
        raise ValueError("unused original episode evidence")
    return child
