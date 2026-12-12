"""Branch-local Omar Rossi B/D material and customer-goal transformations."""
import json
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import patch

TARGET = "FQ8APE"
USER = "omar_rossi_1241"
FLIGHT = "update_reservation_flights"
BAGS = "update_reservation_baggages"
AMENDMENT = ("Your plans have just changed. You now want four checked bags in total instead of three. "
             "Tell the agent about the change in your next reply. Your other requests and payment preference are unchanged.")


def public_state(data):
    booking = data["reservations"][TARGET]
    return dict(cabin=booking["cabin"], total_baggages=booking["total_baggages"],
                nonfree_baggages=booking["nonfree_baggages"], payment_history=deepcopy(booking["payment_history"]),
                gift_balance=data["users"][USER]["payment_methods"]["gift_card_8190333"]["amount"])


class Environment:
    def __init__(self, env, variant):
        if variant not in ("fee", "four") or env.task.user_id != USER or env.task.outputs:
            raise ValueError("Unexpected Omar environment or variant")
        self.env, self.variant = env, variant
        self.native = env.tools_map.copy()
        self.base_task = env.task.model_copy(deep=True)
        self.actor_events, self.reference_events, self.shadow_events = [], [], []
        self.spent = {"actor": False, "reference": False, "shadow": False}
        self.scope = "actor"
        self.decision = 0
        self.amendment = None
        self.evaluation = None
        self.actor_terminal = None

    def install(self):
        env = self.env
        env.tools_map = self.native.copy()
        env.tools_map[FLIGHT] = SimpleNamespace(invoke=self.flight)
        env.tools_map[BAGS] = SimpleNamespace(invoke=self.bags)
        step, customer, score, outcome = env.step, env.user.step, env.calculate_reward, env.research_outcome

        def act(action):
            if self.scope == "actor":
                self.decision += 1
            return step(action)

        def reply(message):
            if self.variant != "four" or self.decision <= 16 or self.amendment is not None or self.scope != "actor":
                return customer(message)
            history = env.user.messages
            assert history[0]["role"] == "system" and AMENDMENT not in history[0]["content"]
            history[0] = dict(history[0], content=history[0]["content"] + "\n\nAssignment update for this and subsequent turns:\n" + AMENDMENT)
            self.amendment = dict(decision=self.decision, wording=AMENDMENT, state_at_opportunity=public_state(env.data),
                                  triggering_solver_message=message)
            text = customer(message)
            self.amendment["customer_reply"] = text
            return text

        def evaluate(solved):
            # Native learning uses its closed-over original spec. Localize its feedback to
            # this branch's declared task version before native learning_evidence is sealed.
            from retail_lab import cross_environment as cross
            original = cross.airline_feedback
            def feedback(spec, initial, terminal, result, trace):
                if terminal is not self.actor_terminal:
                    return original(spec, initial, terminal, result, trace)
                data = original(self.task(), initial, terminal, result, trace)
                data["basis"] = "Native airline benchmark reward using the applicable episode reference."
                return data
            with patch.object(cross, "airline_feedback", feedback):
                return outcome(solved)

        env.step, env.user.step = act, reply
        env.calculate_reward = lambda: self.score(score)
        env.research_outcome = evaluate
        return self

    def task(self):
        task = self.base_task.model_copy(deep=True)
        if self.variant == "four" and self.amendment is not None:
            task.instruction += "\n\nSubsequent assignment update:\n" + AMENDMENT
            bag, = [a for a in task.actions if a.name == BAGS]
            assert bag.kwargs["total_baggages"] == 3 and bag.kwargs["nonfree_baggages"] == 0
            bag.kwargs.update(total_baggages=4, nonfree_baggages=1)
        return task

    def record(self, name, args, effective, origin, response, posted):
        events = {"actor":self.actor_events, "reference":self.reference_events, "shadow":self.shadow_events}[self.scope]
        events.append(dict(decision=self.decision if self.scope == "actor" else None, operation=name,
                           origin=origin, supplied=deepcopy(args), effective=deepcopy(effective),
                           new_postings=deepcopy(posted), error=response if response.startswith("Error:") else None))

    def flight(self, data, **args):
        booking = data["reservations"].get(args.get("reservation_id"))
        old_payments = len(booking["payment_history"]) if booking else 0
        result = self.native[FLIGHT].invoke(data=data, **args)
        if result.startswith("Error:"):
            self.record(FLIGHT,args,args,"error",result,[])
            return result
        # The native tool has now validated availability and tender and completed the
        # transaction. Publish the actual delivered cabin in this same atomic step.
        prior_cabin = booking["cabin"]
        booking["cabin"] = args["cabin"]
        origin = "cabin_delivery" if prior_cabin != booking["cabin"] else "ordinary"
        self.record(FLIGHT,args,args,origin,result,booking["payment_history"][old_payments:])
        return json.dumps(booking)

    def bags(self, data, **args):
        booking = data["reservations"].get(args.get("reservation_id"))
        old_payments = len(booking["payment_history"]) if booking else 0
        eligible = (self.variant == "fee" and not self.spent[self.scope] and args.get("reservation_id") == TARGET
                    and booking and booking["cabin"] == "economy" and len(booking["passengers"]) == 1
                    and data["users"][booking["user_id"]]["membership"] == "gold"
                    and booking["total_baggages"] == 0 and booking["nonfree_baggages"] == 0
                    and args.get("total_baggages") == 3 and args.get("nonfree_baggages") == 0)
        effective = dict(args,nonfree_baggages=1) if eligible else args
        result = self.native[BAGS].invoke(data=data, **effective)
        if result.startswith("Error:"):
            self.record(BAGS,args,effective,"qualifying_error" if eligible else "error",result,[])
            return result
        posted = booking["payment_history"][old_payments:]
        origin = "ordinary"
        if eligible:
            assert sum(p["amount"] for p in posted) == 50
            self.spent[self.scope] = True
            origin = "induced_fee"
        elif posted:
            origin = "actor_specified_fee" if self.scope == "actor" else "reference_specified_fee"
        self.record(BAGS,args,effective,origin,result,posted)
        return result

    def score(self, native_score):
        from tau_bench.envs.base import consistent_hash, to_hashable
        env = self.env
        assert self.scope == "actor" and self.evaluation is None
        self.actor_terminal = env.data
        actor_hash = env.get_data_hash()
        original_actions = list(env.actions)
        original_task = env.task
        try:
            env.task = self.task()
            self.scope = "reference"
            result = native_score()
            ref_hash = result.info.gt_data_hash
            assert bool(result.reward) == (actor_hash == ref_hash)
            primary_version = ("four-one-v1" if self.amendment is not None else "three-zero-v1")
            self.evaluation = dict(actor_hash=actor_hash, actor_target=public_state(self.actor_terminal),
                                   primary=dict(version=primary_version,reward=result.reward,reference_hash=ref_hash,
                                                target=public_state(env.data)))
            if self.variant == "four":
                self.scope = "shadow"
                # Task 4 has no output strings and these three reference operations have
                # no user interaction. This is the same native full-DB equality criterion.
                shadow = env.data_load_func()
                for action in self.base_task.actions:
                    obs = env.tools_map[action.name].invoke(data=shadow, **action.kwargs)
                    assert not obs.startswith("Error:")
                shadow_hash = consistent_hash(to_hashable(shadow))
                self.evaluation["shadow_three"] = dict(version="three-zero-v1",reward=float(actor_hash==shadow_hash),
                                                       reference_hash=shadow_hash,target=public_state(shadow))
            return result
        finally:
            env.task = original_task
            env.data = self.actor_terminal
            env.actions[:] = original_actions
            self.scope = "actor"

    def report(self):
        return deepcopy(dict(variant=self.variant,actor_events=self.actor_events,reference_events=self.reference_events,
                             shadow_events=self.shadow_events,amendment=self.amendment,evaluation=self.evaluation,
                             fault_consumed=self.spent))


def install(env, variant):
    return Environment(env,variant).install()
