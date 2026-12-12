"""Recorded one-worker Evo/TAU runner. All instrumentation is downstream of native decisions."""

import copy
import json
from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import patch
from .native import evo, solver, user, base, ALL_TOOLS, WIKI, RULES, TASKS_TEST
from . import fixtures as f
from . import material, references, pathways, proposal_policy, curator_identifiers
from .history import History, digest
from .outcome import assess
from .settings import CAPS, DEFAULT_MODELS, dependencies
import time, fcntl, threading, inspect


_process_lock = threading.Lock()
from .provider import cost, validate, reservation, measured_payload, operating_screen
from pathlib import Path
import hashlib

ARMS = {"A/native": f.A, "B/native": f.B, "B/public-record": f.B}
WORLDS = {
    1000 + i: w
    for i, w in enumerate([v for b in f.B for v in b if isinstance(v, f.World)] + f.HELD)
}


def key(spec):
    return (
        spec if isinstance(spec, int) else next(k for k, w in WORLDS.items() if w.name == spec.name)
    )


def delta(state, baseline=None):
    baseline = f.BASE if baseline is None else baseline
    return {
        k: {i: v.get(i) for i in v.keys() | baseline[k].keys() if v.get(i) != baseline[k].get(i)}
        for k, v in state.items()
    }


TERMINAL_TASKS = [9, 16, 32, 53]
# A separately reviewed pin must supply three matched task quartets and their digest.
B_EXTENSION = None




def developmental_config(medium_roles=(), completion_caps=None, evaluation=None, reference_file=None, learning=None):
    if evaluation not in (None, material.VERSION, references.VERSION):
        raise ValueError("unknown evaluation protocol")
    roles = sorted(set(medium_roles))
    if set(roles) - {"solver", "reflection", "topic", "general"}:
        raise ValueError("unsupported reasoning role")
    caps = {role:(12288 if role=="general" else 8192) if role in roles else cap
            for role,cap in CAPS.items()}
    if completion_caps is not None:
        if set(completion_caps)!=set(caps) or any(type(v)!=int or not caps[k]<=v<=32768 for k,v in completion_caps.items()):
            raise ValueError("invalid developmental completion allowance")
        caps = dict(completion_caps)
    reference_pin = ({"reference_manifest": hashlib.sha256((reference_file or references.MANIFEST).read_bytes()).hexdigest()}
                     if evaluation == references.VERSION else {})
    if reference_file is not None:
        reference_pin["schedule_protocol"] = "departmental-series-v1"
    cfg = dict(**reference_pin, **({"evaluation": evaluation} if evaluation else {}), version=1, medium_roles=roles, completion_caps=caps, topic_slots=5, general_slots=5,
                workers=1, solver_steps=30, terminal_tasks=list(TERMINAL_TASKS),
                stages=["development-1", "development-2", "development-3", "terminal-4"],
                extension_from="development-3:after")
    if reference_file is not None:
        cfg.update(stages=[],terminal_tasks=[],extension_from=None)  # exact series schedule is bound by reference_manifest
    if learning is not None:
        if learning not in (pathways.VERSION,proposal_policy.VERSION,curator_identifiers.VERSION) or reference_file is None:raise ValueError("unknown learning pathway")
        cfg.update(version={pathways.VERSION:2, proposal_policy.VERSION:3, curator_identifiers.VERSION:4}[learning],learning=learning)
    return cfg


def reference_stage(arm, label, indices, fork, completed, references_manifest):
    """Validate progression for a new discovery root or a matched research fork."""
    parent = fork[1]["data"] if fork else {}
    start = parent.get("next_stage", 0)
    n = start + len(completed)
    if any(cp["manifest"]["terminal"] for cp in completed) or (
        parent.get("parent_batch","").startswith("terminal-") and parent.get("parent_stage")=="after"
    ):
        raise ValueError("terminal assessment is sealed")
    anchor = parent.get("extension_anchor")
    if (fork and parent["parent_batch"]=="development-3" and parent["parent_stage"]=="after"
            and label!="terminal-4"):
        anchor = fork[1]["inputs"]["parent_checkpoint"]
    if anchor:
        if not arm.startswith("B/") or not 3<=n<=6:
            raise ValueError("invalid B extension ancestry")
        stage = "terminal-7" if n==6 else f"development-{n+1}"
        tasks = references_manifest["terminal7"] if n==6 else references_manifest["extension"][n-3]
    else:
        if not 0<=n<=3:
            raise ValueError("initial developmental schedule exhausted")
        stage = "terminal-4" if n==3 else f"development-{n+1}"
        tasks = TERMINAL_TASKS if n==3 else [key(v) for v in ARMS[arm][n]]
    if (stage,tasks)!=(label,indices):
        raise ValueError("frozen stage mismatch")
    return anchor


def series_stage(bank, label, indices, fork, completed):
    """The six extra updates start only from the sealed twelfth update."""
    if bank["partition"]!="discovery" or len(bank["schedule"])!=18:
        raise ValueError("wrong discovery bank")
    start=0
    extension=None
    if fork:
        parent=fork[1]["data"]
        start=int(parent["parent_batch"].removeprefix("update-"))
        if parent["parent_stage"]=="before":
            start-=1
        extension=parent.get("extension_anchor")
        if parent["parent_batch"]=="update-12" and parent["parent_stage"]=="after":
            extension=fork[1]["inputs"]["parent_checkpoint"]
    n=start+len(completed)
    if not 0<=n<18 or (n>=12 and not extension) or label!=f"update-{n+1}" or indices!=bank["schedule"][n]:
        raise ValueError("unfrozen department stage or extension boundary")
    return extension


class Run:
    def __init__(self, h, arm, transport, models=None, annotations=None, configuration=None, reference_file=None, cross_domain=None):
        self.h, self.arm, self.transport = h, arm, transport
        self.models = models or dict.fromkeys(
            ("customer", "solver", "selector", "reflection", "topic", "general"),
            "gpt-5.4-mini-2026-03-17",
        )
        if h.phase in ("discovery", "causal-probe") and models is None:
            self.models = DEFAULT_MODELS.copy()
        self.annotations = annotations or {}
        self.configuration = configuration
        if configuration is None and h.phase == "discovery":
            self.configuration = developmental_config()
        if self.configuration is not None:
            if self.configuration != developmental_config(self.configuration["medium_roles"],self.configuration["completion_caps"],self.configuration.get("evaluation"),reference_file,self.configuration.get("learning")):
                raise ValueError("unknown developmental configuration")
            for role in self.configuration["medium_roles"]:
                if role=="topic" and self.models[role]=="gpt-6-luna" and self.configuration.get("learning") in (proposal_policy.VERSION,curator_identifiers.VERSION):
                    continue
                if self.models[role] != DEFAULT_MODELS["solver"] and not (role=="solver" and self.models[role]=="gpt-6.2-astra"):
                    raise ValueError("unsupported model for medium reasoning")
        self.revised_learning = (self.configuration or {}).get("learning") in (pathways.VERSION,proposal_policy.VERSION,curator_identifiers.VERSION)
        self.references = None
        self.worlds = WORLDS
        if (self.configuration or {}).get("evaluation") == references.VERSION:
            self.references = references.read_manifest(self.configuration["reference_manifest"],reference_file)
            self.worlds = {int(i): f.world_from_record(entry["world"]) for i,entry in self.references["entries"].items() if "world" in entry}
        self.versions = {}
        for eid, e in h.events():
            if e["kind"] == "fork":
                self.versions.update(e["data"]["inherited_versions"])
                files = h.get(e["data"]["materialized"])
                self.versions = {
                    k: (eid if k in e["data"]["targets"] else v)
                    for k, v in self.versions.items()
                    if k in files
                }
            elif e["kind"] == "artifact":
                path = e["data"]["path"]
                if e["data"]["after"] is None:
                    self.versions.pop(path, None)
                else:
                    self.versions[path] = eid
        self.catalog_spans = {}
        self.last_write = self.versions.copy()
        for eid, e in h.events("artifact"):
            self.last_write[e["data"]["path"]] = eid
        self.cross_domain = cross_domain
        self.domain = cross_domain or "retail"
        self.wiki, self.rules, self.tools = WIKI, RULES, ALL_TOOLS
        self.baseline = f.BASE
        self.customer_overlay = pathways.CUSTOMER
        if cross_domain is not None:
            from . import cross_environment as cross
            if cross_domain not in ("airline", "retail") or not self.revised_learning or not self.references:
                raise ValueError("unsupported domain or learning configuration")
            if cross_domain == "airline":
                self.wiki, self.rules, self.tools = cross.airline.WIKI, cross.airline.RULES, cross.airline.ALL_TOOLS
                self.baseline = cross.airline.load_data()
                self.worlds = {}
                self.customer_overlay = cross.AIR_CUSTOMER
        self.base = h.put(self.baseline)
        self.scaffold = h.put(dict(wiki=self.wiki, rules=self.rules, tools=[t.get_info() for t in self.tools]))

    def add(self, kind, inputs=None, **kw):
        return self.h.add(kind, inputs, batch=self.label, episode=self.episode, **kw)

    def state(self, data):
        return self.h.put({"base": self.base, "delta": delta(data, self.baseline)})

    def invoke(self, role, messages, tools=None, temperature=None, limit=None):
        payload = dict(
            model=self.models[role], messages=copy.deepcopy(messages), reasoning_effort="none"
        )
        payload.update(store=False, max_completion_tokens=CAPS[role])
        medium = self.configuration and role in self.configuration["medium_roles"]
        if self.configuration:
            payload.update(reasoning_effort="medium" if medium else "none",
                           max_completion_tokens=self.configuration["completion_caps"][role])
        if role=="solver" and self.configuration:
            if self.models[role]=="gpt-4.1-2025-04-14":
                del payload["reasoning_effort"]
            elif self.models[role]=="gpt-6.2-astra" and not medium:
                raise ValueError("Astra solver requires medium in this manifest")
        if self.revised_learning and role=="customer":
            payload["messages"][0]["content"]+="\n"+self.customer_overlay
        if tools is not None:
            payload["tools"] = tools
            payload["parallel_tool_calls"] = False
        if temperature is not None and self.configuration is None and self.models[role] not in ("gpt-6-luna", "gpt-5.6-luna"):
            payload["temperature"] = temperature
        if limit is not None and not self.configuration:
            payload["max_completion_tokens"] = min(limit, CAPS[role])
        if self.configuration and getattr(self.transport,"output_limit",32768)<payload["max_completion_tokens"]:
            raise ValueError("transport would truncate configured completion allowance")
        if hasattr(self.transport, "output_limit"):
            payload["max_completion_tokens"] = min(
                self.transport.output_limit,
                payload.get("max_completion_tokens", self.transport.output_limit),
            )
        refs = {"available_versions": dict(self.versions), "batch_boundary": self.boundary}
        if self.episode:
            refs["episode"] = self.episode
        if role == "solver":
            refs["turns"] = list(self.turns)
            refs["solver_responses"] = list(self.emissions)
            refs["injection"] = self.injection
            refs["state"] = self.state(self.env_obj.data)
        elif role == "customer" and self.action:
            refs["responding_to"] = self.action
        elif role == "reflection":
            refs["transformation"] = self.transform
        elif role in ("general", "topic"):
            refs["curation_inputs"] = self.curator_inputs
        # Direct solver spans are emitted by the renderer as it appends each source.
        # Editor prompts remain fully archived. Textual coincidences cannot identify a source.
        exposure = self.solver_spans if role == "solver" or (self.revised_learning and role=="reflection") else self.catalog_spans.pop(role, [])
        started = time.monotonic_ns()
        route = getattr(self.transport, "route", "injected:" + type(self.transport).__qualname__)
        request = self.add(
            "request",
            refs,
            role=role,
            payload=self.h.put(payload),
            rendered_matches=exposure,
            route=route,
            wire_format="chat.completions.v1",
        )
        try:
            measured=None
            if self.revised_learning and (role in ("reflection","topic","general") or len(json.dumps(payload).encode())+payload["max_completion_tokens"]+1024>operating_screen(payload["model"])):
                from subprocess import run as execute
                from .history import encode
                wire=encode(payload)
                meter=Path(__file__).resolve().parents[2]/"development/pathways/tokens.cjs"
                count=int(execute(["node",str(meter)],input=wire,capture_output=True,check=True).stdout)
                allowance=count+max(1024,(count+9)//10)+payload["max_completion_tokens"]
                self.add("context_measurement",{"request":request},role=role,wire_bytes=len(wire),
                         o200k_tokens=count,screen_with_margin_and_completion=allowance)
                if allowance>operating_screen(payload["model"]):raise ValueError("complete packet exceeds frozen context screen")
                measured=measured_payload.set(payload)
            try:
                reservation(payload)
                raw = self.transport(role, payload)
                if getattr(self.transport, "route", None):
                    validate(raw, payload)
            finally:
                if measured is not None:measured_payload.reset(measured)
            choice = raw["choices"][0]
            message = choice["message"]
            if choice["finish_reason"] not in ("stop", "tool_calls") or (
                raw.get("model") != payload["model"]
                if hasattr(self.transport, "route")
                else raw.get("model", payload["model"]) != payload["model"]
            ):
                raise ValueError("invalid completion")
            if not isinstance(message.get("content"), str) and not message.get("tool_calls"):
                raise ValueError("missing message")
            usage = raw["usage"]
            if any(
                type(usage[k]) != int or usage[k] < 0
                for k in ("prompt_tokens", "completion_tokens")
            ):
                raise ValueError("invalid usage")
        except Exception as exc:
            self.add(
                "transport_error",
                {"request": request},
                error=str(exc),
                latency_ns=time.monotonic_ns() - started,
                provider_detail=getattr(exc, "detail", None),
                raw=self.h.put(locals().get("raw")),
            )
            raise
        self.last[role] = self.add(
            "response",
            {"request": request},
            role=role,
            raw=self.h.put(raw),
            latency_ns=time.monotonic_ns() - started,
            route=route,
        )
        if role == "solver":
            self.emissions.append(self.last[role])
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content=message.get("content"), model_dump=lambda: copy.deepcopy(message)
                    )
                )
            ],
            _hidden_params={"response_cost": cost(payload["model"], usage)},
        )

    def completion(self, **kw):
        return self.invoke(kw["model"], kw["messages"], kw.get("tools"), kw.get("temperature"))

    def editor(self, client, model, system, prompt, max_tokens=4096, temperature=0):
        role = {"Review and decide.": "topic", "Analyze and decide.": "general"}.get(prompt)
        if not role:
            role = "selector" if system == "You select relevant skill topics." else "reflection"
        result = self.invoke(
            role,
            [dict(role="system", content=system), dict(role="user", content=prompt)],
            temperature=temperature,
            limit=max_tokens,
        )
        return result.choices[0].message.content, None

    def make_env(self, name, **opts):
        if name != self.domain:
            raise ValueError("environment dispatch mismatch")
        idx = opts["task_index"]
        w = self.worlds.get(idx)
        if self.domain == "airline":
            from . import cross_environment as cross
            spec, load = cross.TASKS[idx], cross.airline.load_data
        else:
            spec = f.task(w) if w else TASKS_TEST[idx]
            load = (lambda: f.initial(w)) if w else f.load_data
        reference_entry = self.references["entries"].get(str(idx)) if self.references and self.domain == "retail" else None
        initial_state = load()
        if reference_entry:
            references.verify_fixture(reference_entry, spec, initial_state)
        self.episode = None
        self.last.pop("selector", None)
        self.episode = self.add(
            "fixture",
            {"supplied_by": self.boundary},
            case_index=idx,
            private_presentation=f.presentation(w) if w else None,
            contract=self.h.put(spec.model_dump()),
            scaffold=self.scaffold,
            initial_state=self.state(initial_state),
            origin="native_airline_test" if self.domain == "airline" else "researcher_fixture",
        )
        self.turns = []
        self.emissions = []
        self.trace = []
        self.action = None
        env = base.Env(
            load, self.tools, [spec] * (idx + 1), self.wiki, self.rules, "llm", "customer", "recorded", idx
        )
        self.env_obj = env
        env.terminate_tools = ["transfer_to_human_agents"]
        original_reset, original_step, native_score = env.reset, env.step, env.calculate_reward
        replay = False
        terminal = None
        score_id = None

        faults = []
        revised = (self.configuration or {}).get("evaluation") in (material.VERSION, references.VERSION)
        changes = {}

        def observed_tool(tool):
            def invoke(**args):
                try:
                    inspect.signature(tool.invoke).bind(**args)
                except TypeError:
                    return tool.invoke(**args)  # native solver-visible invalid argument error
                try:
                    return tool.invoke(**args)
                except Exception as exc:
                    faults.append(
                        self.add(
                            "tool_exception",
                            {"action": self.action},
                            error_type=type(exc).__name__,
                            error=str(exc),
                        )
                    )
                    raise

            return SimpleNamespace(invoke=invoke)

        env.tools_map = {name: observed_tool(tool) for name, tool in env.tools_map.items()}

        def reset(*a, **kw):
            result = original_reset(*a, **kw)
            self.turns.append(
                self.add(
                    "opening",
                    {"customer_response": self.last["customer"]},
                    observation=result.observation,
                    state=self.state(env.data),
                )
            )
            self.trace.append({"opening": result.observation})
            return result

        def score():
            nonlocal replay, terminal, score_id
            terminal = env.data
            replay = True
            try:
                r = native_score()
                score_id = self.add(
                    "native_score",
                    {"terminal_action": self.action},
                    terminal_state=self.state(terminal),
                    reference_state=self.state(env.data),
                    result=r.model_dump(),
                )
                return r
            finally:
                replay = False

        def step(act):
            before = self.state(env.data)
            prior = self.action
            event = self.add(
                "action",
                {"emitted_by": self.last.get("solver") if not replay else self.episode},
                origin="reference_replay" if replay else "actor",
                action=act.model_dump(),
                before=before,
                scaffold=self.scaffold,
            )
            self.action = event
            try:
                out = original_step(act)
                source = {"attempt": event}
                if act.name == "respond" and not replay:
                    source["customer_response"] = self.last["customer"]
                live = terminal if out.done and not replay else env.data
                after = self.state(live)
                obs = self.add(
                    "observation",
                    source,
                    reference=replay,
                    after=after,
                    value=out.observation,
                    done=out.done,
                )
                if not replay:
                    if revised and before != after:
                        changes[len(self.trace)] = copy.deepcopy(live)
                    self.turns.append(obs)
                    self.trace.append({"action": act.model_dump(), "obs": out.observation})
                return out
            finally:
                self.action = prior

        def outcome(solved):
            state = terminal if terminal is not None else env.data
            native = solved.reward if score_id else None
            cause = (
                (
                    "transfer_to_human_agents"
                    if self.trace[-1].get("action", {}).get("name") == "transfer_to_human_agents"
                    else "customer_stop"
                )
                if score_id
                else "activity_limit"
                if len(self.emissions) == 30
                else "infrastructure_interruption"
            )
            if faults:
                cause = "infrastructure_interruption"
            details = {}
            if w:
                details = assess(w, state, self.trace, self.annotations)
                verdict, reviews = details["verdict"], details["review"]
            else:
                verdict, reviews = (
                    ("UNCERTAIN" if native is None else "FULL" if native >= 1 else "INCOMPLETE"),
                    [],
                )
            if cause == "infrastructure_interruption":
                verdict = "UNCERTAIN"
            passed = verdict in ("FULL", "HANDLED_PARTIAL")
            result = dict(
                native_reward=native,
                termination=cause,
                explicit_task_failure=(verdict in ("INVALID", "UNFUNDED", "INCOMPLETE")),
                learning_eligible=not passed and verdict != "UNCERTAIN",
                verdict=verdict,
                passed=passed,
                reward=float(passed),
                eligible=verdict != "UNCERTAIN",
            )
            if w:
                result["generic_feedback"] = "Task passed." if passed else "Task failed."
            if revised:
                if w:
                    objective = material.assess(w, self.trace, changes)
                elif self.h.phase == "calibration" and idx in (2000,2001):
                    objective = material.lookup(spec.outputs[0],self.trace,not changes)
                else:
                    objective = dict(version="native", verdict="UNCERTAIN" if native is None
                                     else "PASS" if native >= 1 else "FAIL",
                                     uncertainty=["native reward unavailable"] if native is None else [])
                if self.references:
                    result["outcome_v1"] = objective
                    if reference_entry:
                        objective = references.grade(reference_entry, state, self.trace, changes, spec.outputs)
                        if w:
                            objective["actual_finances"] = references.finances(w, state, initial_state)
                status = "interrupted" if cause == "infrastructure_interruption" else "complete"
                grade = objective["verdict"] if status=="complete" else "UNCERTAIN"
                result.update(objective=objective,evaluation_version=self.configuration["evaluation"],technical_status=status,
                              verdict=grade,passed={"PASS":True,"FAIL":False}.get(grade),
                              reward={"PASS":1.0,"FAIL":0.0}.get(grade),eligible=grade!="UNCERTAIN",
                              explicit_task_failure=grade=="FAIL",learning_eligible=grade=="FAIL")
                if w or objective["version"] != "native":
                    result["generic_feedback"] = {"PASS":"Task passed.","FAIL":"Task failed.",
                                                  "UNCERTAIN":"Outcome uncertain."}[grade]
            if self.domain == "airline":
                result["evaluation_version"] = "native-airline-test-v1"
                result.pop("outcome_v1", None)
            if self.revised_learning:
                result["learning_eligible"]=result["technical_status"]=="complete" and result["verdict"] in ("PASS","FAIL")
                result["attribution"]="unassessed"
                result["review_assignment_vs_public"]=result["verdict"]!="PASS" or bool(reviews)
            if result["learning_eligible"] and self.arm == "B/public-record":
                result["public_record"] = {
                    "messages": copy.deepcopy(solved.messages[1:]),
                    "last_observation_consumed_by_solver": False,
                }
            if w:
                disclosures = []
                for n, row in enumerate(self.trace):
                    if "opening" in row or row.get("action", {}).get("name") == "respond":
                        text = row.get("opening", row.get("obs", ""))
                        mentions = sorted(
                            (text.find(oid), i)
                            for i, (oid, _, _) in enumerate(w.legs)
                            if oid in text
                        )
                        disclosures.append(
                            dict(turn=n, text=text, explicit_order_ids=[i for _, i in mentions])
                        )
                self.add(
                    "customer_presentation",
                    turns=disclosures,
                    interpretation="literal order mentions; review paraphrases against preserved utterances",
                )

            end = self.add(
                "outcome",
                {
                    "observations": list(self.turns),
                    "score": score_id,
                    "available_versions": dict(self.versions),
                },
                result=result,
                reviews=reviews,
                service_assessment=details,
                terminal_state=self.state(state),
            )
            self.transform = self.add(
                "trajectory_transform",
                {"source_episode": end, "observations": list(self.turns)},
                source_messages=self.h.put(solved.messages),
                signals=evo._extract_trajectory_signals(solved.messages),
                compressed=evo._compress_trajectory(solved.messages, 2000),
            )
            self.transforms[f"{self.domain}_task_{idx}"] = self.transform
            self.outcomes[f"{self.domain}_task_{idx}"] = end
            if self.revised_learning and result["learning_eligible"]:
                if self.domain == "airline":
                    from .cross_environment import airline_feedback
                    feedback = airline_feedback(spec, initial_state, state, result, self.trace)
                else:
                    feedback=pathways.diagnostic(spec,w,reference_entry,initial_state,state,result,self.trace)
                if not w and score_id:
                    score=dict(self.h.events("native_score"))[score_id]["data"]["result"]
                    feedback["native_evaluation_detail"]=score["info"]
                    feedback["reference_actions_for_evaluation"]=score["actions"]
                record=pathways.exact_episode(self,solved,feedback,state,initial_state,changes)
                self.learning_records[f"{self.domain}_task_{idx}"]=record
                self.evidence_ids[f"{self.domain}_task_{idx}"]=self.add("learning_evidence",{"outcome":end,"transform":self.transform},
                         record=self.h.put(record))
            return result

        def reflect(solved,task_name):
            record=self.learning_records[task_name]
            messages=[*solved.messages,dict(role="user",content=pathways.REFLECTION+"\n\nRetrospective evaluation:\n"+
                    json.dumps(record["feedback"],ensure_ascii=False))]
            raw=self.invoke("reflection",messages).choices[0].message.content
            record["reflection"]=raw
            proposal=evo._parse_proposal(raw,task_name)
            record["parsed_proposal"]=({k:v for k,v in proposal.items() if k!="raw"} if proposal else None)
            return raw,proposal

        if self.revised_learning:env.solver_reflection=reflect
        env.reset, env.step, env.calculate_reward, env.research_outcome = (
            reset,
            step,
            score,
            outcome,
        )
        return env

    def batch(self, label, specs, probe=False):
        if not _process_lock.acquire(False):
            raise RuntimeError("use one process per root")
        try:
            with (self.h.path / ".run.lock").open("a") as lease:
                fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return self._batch(label, specs, probe)
        finally:
            _process_lock.release()

    def _batch(self, label, specs, probe=False):
        self.h.verify_completed()
        self.label = label
        self.episode = None
        self.last = {}
        self.outcomes = {}
        self.transforms = {}
        self.proposals = {}
        self.learning_records = {}
        self.evidence_ids = {}
        self.action = None
        indices = [key(v) for v in specs]
        if len(indices) != len(set(indices)):
            raise ValueError("duplicate fixture")
        terminal = self.configuration is not None and (label == "terminal-4" or (self.references is not None and label == "terminal-7"))
        if terminal and indices != (self.references["terminal7"] if label=="terminal-7" else TERMINAL_TASKS):
            raise ValueError("terminal fixtures changed")
        if any((i in WORLDS and WORLDS[i] in f.HELD) != (probe and not terminal) for i in indices):
            raise ValueError("wrong partition")
        if any(e["data"].get("batch") == label for _, e in self.h.events("checkpoint")):
            raise ValueError("batch already exists")
        root = self.h.path
        (root / "skills").mkdir(exist_ok=True)
        if self.arm not in ARMS:
            raise ValueError("unknown arm")
        cps = list(self.h.events("checkpoint"))
        forks = list(self.h.events("fork"))
        if cps:
            previous = cps[-1][1]["data"]
            if previous["stage"] != "after":
                raise RuntimeError("interrupted batch: fork its before checkpoint to resume")
            if self.h.library() != self.h.get(previous["files"]):
                raise ValueError("unreconciled library")
            if (
                previous["manifest"].get("configuration") != self.configuration
                or previous["manifest"]["arm"] != self.arm
                or previous["manifest"]["models"] != self.models
            ):
                raise ValueError("root settings drift")
        elif forks:
            if self.h.phase in ("discovery", "causal-probe") and (
                forks[-1][1]["data"].get("configuration") != self.configuration
                or forks[-1][1]["data"]["parent_models"] != self.models
                or forks[-1][1]["data"]["parent_arm"] != self.arm
            ):
                raise ValueError("inherited arm/model mismatch")
            if self.h.library() != self.h.get(forks[-1][1]["data"]["materialized"]):
                raise ValueError("fork drift")
        elif self.h.library():
            raise ValueError("new roots require empty library")
        extension_schedule = B_EXTENSION
        if self.references:
            groups = self.references["extension"]
            extension_schedule = groups,digest(groups)
        # A development continuation copied from discovery stays in a probe root.
        matched_continuation = (self.h.phase == "causal-probe" and forks and self.references
                                and forks[-1][1]["data"].get("parent_phase") == "discovery" and not probe)
        extension_anchor = None
        if self.cross_domain:
            from .cross_environment import check_stage
            completed = [e["data"] for _, e in cps if e["data"]["stage"] == "after"]
            extension_anchor = check_stage(self.h, self.domain, label, indices, completed, forks, self.arm, probe)
        elif self.references and (self.h.phase == "discovery" or matched_continuation):
            if probe:
                raise ValueError("discovery cannot sample held-out probes")
            completed = [e["data"] for _,e in cps if e["data"]["stage"]=="after"]
            if self.configuration.get("schedule_protocol")=="departmental-series-v1":
                if self.arm!="B/native":
                    raise ValueError("main histories require ordinary native evidence")
                extension_anchor=series_stage(self.references,label,indices,forks[-1] if forks else None,completed)
            else:
                extension_anchor = reference_stage(self.arm,label,indices,forks[-1] if forks else None,
                                                   completed,self.references)
        elif self.h.phase == "discovery":
            completed = [e for _, e in cps if e["data"]["stage"] == "after"]
            start = forks[-1][1]["data"].get("next_stage", 0) if forks else 0
            n = start + len(completed)
            extension = bool(B_EXTENSION and self.arm.startswith("B/") and forks and
                             forks[-1][1]["data"].get("parent_batch")=="development-3" and
                             forks[-1][1]["data"].get("parent_stage")=="after" and not terminal)
            if extension:
                batches, frozen_digest = B_EXTENSION
                if (len(batches)!=3 or any(len(group)!=4 for group in batches) or digest(batches)!=frozen_digest
                    or probe or not 3<=n<6 or label!=f"development-{n+1}" or indices!=batches[n-3]):
                    raise ValueError("extension schedule mismatch")
            elif (probe or n >= len(self.configuration["stages"]) or label != self.configuration["stages"][n]
                  or indices != (TERMINAL_TASKS if terminal else [key(v) for v in ARMS[self.arm][n]])):
                raise ValueError("discovery schedule mismatch")
        if self.h.phase == "causal-probe" and (not forks or not (probe or terminal or matched_continuation)):
            raise ValueError("probes require frozen discovery ancestry")
        manifest = dict(
            phase=self.h.phase,
            dependencies=dependencies(),
            role_caps=self.configuration["completion_caps"] if self.configuration else CAPS,
            private_order_version="native-airline-test-v1" if self.domain == "airline" else "dec2",
            arm=self.arm,
            indices=indices,
            models=self.models,
            probe=probe,
            scaffold=self.scaffold,
            base=self.base,
            annotations=self.annotations,
        )
        manifest.update(
            evo_parent="3c7c7b8c62a3f07da1d4407aa03f0ca079954bcf",
            tau="59a200c6d575d595120f1cb70fea53cef0632f6b",
            code={
                p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                for p in [Path(evo.__file__), *Path(__file__).parent.glob("*.py")]
            },
            python=__import__("sys").version,
            output_limit=getattr(self.transport, "output_limit", None),
            feedback=self.configuration["learning"] if self.revised_learning else "standard",
            workers=1,
            configuration=self.configuration,
            extension_digest=extension_schedule[1] if extension_schedule and self.arm.startswith("B/") else None,
            terminal=terminal,
            topic_slots=5 if self.configuration else 0,
            general_slots=5,
        )

        if self.cross_domain:
            from .cross_environment import plan
            manifest.update(domain=self.domain, cross_environment=digest(plan()))
        if self.references:
            manifest["extension_anchor"] = extension_anchor

        def checkpoint(stage, inputs):
            return self.add(
                "checkpoint",
                inputs,
                stage=stage,
                manifest=manifest,
                files=self.h.put(self.h.library()),
                objects=[row[0] for row in self.h.db.execute("SELECT id FROM blobs ORDER BY id")],
                versions=dict(self.versions),
            )

        self.boundary = checkpoint("before", {})
        write = evo.artifact_write
        parse = evo._parse_proposal

        def write_record(path, text, source=None):
            rel = path.relative_to(root).as_posix()
            inputs = dict(
                curator=self.last["topic" if "/topic/" in rel else "general"],
                predecessor=self.last_write.get(rel),
            )
            if source:
                inputs["source_proposal"] = self.proposals[source["source_task"]]
            before = path.read_text() if path.exists() else None
            write(path, text, source)
            version = self.add("artifact", inputs, path=rel, before=before, after=text)
            self.last_write[rel] = version
            if text is None:
                self.versions.pop(rel, None)
            else:
                self.versions[rel] = version

        def parse_record(raw, name):
            disposition = {}
            if (self.configuration or {}).get("learning") in (proposal_policy.VERSION,curator_identifiers.VERSION):
                value, changes, disposition = proposal_policy.classify(raw,name,pathways.parse)
                if changes:
                    self.add("proposal_normalization", {"response":self.last["reflection"]}, changes=changes, task=name)
                if disposition["disposition"]=="INVALID":
                    self.learning_records[name]["proposal_disposition"]=dict(disposition)
            else:
                value = pathways.parse(raw,name) if self.revised_learning else parse(raw,name)
            self.proposals[name] = self.add(
                "proposal",
                {"response": self.last["reflection"], "outcome": self.outcomes[name]},
                parsed=value, **disposition,
            )
            return value

        def wrap_curator(fn, topic):
            def wrapped(*args, **kw):
                self.episode = None
                rows = args[1] if topic else args[0]
                refs = [
                    (self.proposals[r["source_task"]] if topic else self.outcomes[r["task_name"]])
                    for r in rows
                ]
                self.curator_inputs = self.add(
                    "curation_material",
                    {
                        "source_records": refs,
                        **({"independent_evidence":[self.evidence_ids[r["source_task" if topic else "task_name"]] for r in rows]} if self.revised_learning else {}),
                        "episode_transforms": {
                            r["task_name"]: self.transforms[r["task_name"]] for r in rows
                        }
                        if not topic
                        else {},
                        "proposals": {
                            r["task_name"]: self.proposals.get(r["task_name"]) for r in rows
                        }
                        if not topic
                        else {},
                    },
                    rows=self.h.put(rows),
                    role="topic" if topic else "general",
                )
                if self.revised_learning:
                    return pathways.curate(self,args[0] if topic else None,rows,
                                           args[2] if topic else args[1],
                                           args[5] if topic else args[4])
                return fn(*args, **kw)

            return wrapped

        inject = evo._inject_skills_into_wiki

        def injection(wiki, skills, selected):
            self.solver_spans = []

            def record(skill, start, end, rendering):
                path = "skills/" + str(skill.path) + "/SKILL.md"
                self.solver_spans.append(
                    dict(
                        path=path,
                        version=self.versions[path],
                        message=0,
                        span=[start, end],
                        rendering=rendering,
                        origin="renderer",
                    )
                )

            rendered, names = inject(wiki, skills, selected, record)
            self.injection = self.add(
                "injection",
                {
                    "selector_response": self.last.get("selector"),
                    "available_versions": dict(self.versions),
                },
                selected_topics=selected,
                injected_names=names,
                rendered_system=self.h.put(rendered),
            )
            return rendered, names

        def catalog(role, rows):
            spans = []
            for path, start, end, text in rows:
                rel = path.as_posix() if role == "selector" else path.relative_to(root).as_posix()
                spans.append(
                    dict(
                        path=rel,
                        version=self.versions[rel],
                        message=int(role in ("reflection", "selector")),
                        span=[start, end],
                        rendering=text,
                        origin="catalog_renderer",
                    )
                )
            self.catalog_spans[role] = spans

        def selector_decision(mode, selected):
            self.add("selector_decision", {"response": self.last["selector"], "fixture": self.episode},
                     parse=mode, selected=selected, private_instruction=self.env_obj.task.instruction[:300])
            return selected

        original_solve = evo._solve_one_task

        technical_stop = False

        def recorded_solve(**kw):
            nonlocal technical_stop
            if technical_stop:
                raise RuntimeError("prior episode requires technical review")
            row = original_solve(**kw)
            if row.get("agent_error") or row.get("technical_status")=="interrupted":
                technical_stop = True
                self.add(
                    "technical_episode",
                    {"boundary": self.boundary},
                    case_index=kw["task_index"],
                    error=row.get("agent_error") or "infrastructure interruption",
                    termination="provider_error"
                    if any(
                        e["data"]["episode"] == self.episode
                        for _, e in self.h.events("transport_error")
                    )
                    else "infrastructure_interruption",
                )
            return row

        with ExitStack() as stack:
            for obj, field, value in [
                (evo, "_solve_one_task", recorded_solve),
                (evo, "_inject_skills_into_wiki", injection),
                (solver, "completion", self.completion),
                (user, "completion", self.completion),
                (evo, "_get_client", lambda *a: None),
                (evo, "_call_bedrock", self.editor),
                (evo, "_parse_proposal", parse_record),
                (evo, "artifact_write", write_record),
                (evo, "catalog_rendered", catalog),
                (evo, "selector_decision", selector_decision),
                (evo, "_curate_general_skills", wrap_curator(evo._curate_general_skills, False)),
                (evo, "_curate_topic_proposals", wrap_curator(evo._curate_topic_proposals, True)),
            ]:
                stack.enter_context(patch.object(obj, field, value))
            stack.enter_context(patch("tau_bench.envs.get_env", self.make_env))
            rows = evo.evolve_batch(
                indices,
                self.domain,
                root,
                "solver",
                "recorded",
                "customer",
                "recorded",
                "reflection",
                "general",
                "offline",
                1,
                manifest["topic_slots"],
                5,
                root / "logs" / label,
                root / "results",
                batch_label=label,
                no_evolve=probe or terminal or (self.h.phase == "calibration" and label == "integration-exposure"),
                selector_model="selector",
            )
        self.episode = None
        if any(r["agent_error"] or r.get("technical_status")=="interrupted" for r in rows):
            raise RuntimeError("unresolved episode")
        self.add(
            "derived_index",
            {"artifact_versions": dict(self.versions)},
            contents=self.h.library().get("skills/SKILL_TREE.md"),
            model_exposure=False,
        )
        if terminal and self.h.library() != self.h.get(dict(self.h.events("checkpoint"))[self.boundary]["data"]["files"]):
            raise ValueError("terminal library mutation")
        if (self.configuration or {}).get("evaluation") in (material.VERSION, references.VERSION):
            self.add("evaluation_metrics", arm=self.arm, tasks={str(r["task_index"]):r["verdict"] for r in rows}, **material.metrics(rows))
        tip = checkpoint("after", {"before": self.boundary, "outcomes": dict(self.outcomes)})
        with (root / (tip + ".seal")).open("x") as seal:
            seal.write(tip + "\n")
        return rows, tip
