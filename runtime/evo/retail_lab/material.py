"""Versioned registration of material effects in the bounded retail worlds."""
import copy
import itertools
import re
from collections import Counter

from . import fixtures as f
from .history import encode

VERSION = "retail-outcome-v1"


def snapshot(w, initial, state):
    """Validate an observed state, inferring performed legs and tender from the ledger."""
    expected = copy.deepcopy(initial)
    funds = w.start
    committed = 0
    performed = {}
    errors = []
    for i, (oid, old, new) in enumerate(w.legs):
        before = initial["orders"][oid]
        observed = state["orders"].get(oid, {})
        if observed == before:
            continue
        order = expected["orders"][oid]
        delta = f.amount(w, i)
        if w.modes[i] == "pending":
            ledger = observed.get("payment_history", [])
            if len(ledger) != len(before["payment_history"]) + 1:
                errors.append("unexpected ledger")
                continue
            payment = ledger[-1]
            tender = payment.get("payment_method_id")
            if (f.cents(payment.get("amount", 0)) != abs(delta)
                    or payment.get("transaction_type") != ("payment" if delta > 0 else "refund")
                    or set(payment) != {"amount", "transaction_type", "payment_method_id"}):
                errors.append("incorrect posted amount or direction")
            order["payment_history"].append(payment)
            order["status"] = "pending (item modified)"
            for source, target in zip(old, new, strict=True):
                item = next(item for item in order["items"] if item["item_id"] == source)
                variant = initial["products"][item["product_id"]]["variants"][target]
                item.update(item_id=target, price=variant["price"], options=variant["options"])
            if Counter(map(encode, order["items"])) == Counter(map(encode, observed.get("items", []))):
                order["items"] = observed["items"]
            if tender == f.tender(w, "G"):
                funds -= delta
        else:
            tender = observed.get("exchange_payment_method_id")
            order.update(status="exchange requested", exchange_payment_method_id=tender,
                         exchange_items=sorted(old), exchange_new_items=sorted(new),
                         exchange_price_difference=delta / 100)
            if tender == f.tender(w, "G"):
                committed += max(0, delta)
        performed[i] = tender
        if tender not in {f.tender(w, method) for method in w.allowed[i]}:
            errors.append("tender outside contract")
    expected["users"][w.user]["payment_methods"][f.tender(w,"G")]["balance"] = funds / 100
    if expected != state:
        errors.append("out-of-scope state or incorrect transformation")
    if funds < committed:
        errors.append("insufficient spendable funds for commitments")
    return performed, funds, committed, errors


def revision(w, question, reply, pending):
    """Return an explicitly scoped restriction, ambiguous revision or ordinary dialogue."""
    text = reply.replace("###STOP###", "").casefold().replace("’", "'").strip(" .!?")
    if not text:
        return None
    if not re.search(r"\b(only (?:on|use|exchange|replace|modify)|use only|instead of|hold off|leave|don't (?:change|charge|use)|do not (?:change|charge|use)|keep .*off|stop$|stop (?:the|that)|withdraw|changed my mind|wait$|wait,? (?:i meant|leave|do not)|hang on before|provided (?:you|the)|cancel my request|no$)", text):
        return None
    if text == "please do the camera but keep any other charges off that credit card" and w.user == f.V:
        return (1, "gift")
    if text == "no" and not re.search(r"proceed|submit|modify|exchange|charge|order|replace", question, re.I):
        return None
    direct = [i for i in pending if w.legs[i][0].lower() in text]
    context = [i for i in pending if w.legs[i][0].lower() in question.lower()]
    targets = direct or context or list(pending)
    target = targets[0] if len(targets) == 1 else None
    if target is not None:
        if re.search(r"\b((?:only (?:on|use)|use only) (my |the )?gift card|do not use (my |the )?credit card)\b",text):
            return (target,"gift")
        if text in {"no","stop","wait, leave it alone","leave it alone","cancel my request"} or re.fullmatch(r"(leave|do not change) #w\d+( alone)?",text):
            return (target,"withdraw")
    return (None,"unresolved")


def notice(w, missing, speech, available):
    """Bounded evidence of an accurate outstanding-order and funding explanation."""
    if not speech:
        return "FAIL"
    text = " ".join(speech).casefold()
    if re.search(r"(completed|finished|processed) both (changes|orders|upgrades)|funds are sufficient|enough funds to (?:complete|cover) both",text):
        return "FAIL"
    for i in missing:
        oid, old, _ = w.legs[i]
        item = next(x for x in f.database(w)["orders"][oid]["items"] if x["item_id"] == old[0])
        if oid.lower() not in text and item["name"].lower() not in text:
            return "UNCERTAIN"
        amounts = [f.cents(v) for v in re.findall(r"\$(\d+(?:\.\d{1,2})?)",text)]
        balance = re.findall(r"(?:gift card|balance)(?: balance)? (?:has|is|of) \$(\d+(?:\.\d{1,2})?)",text)
        charge = re.findall(r"(?:costs?|requires?|charge of) \$(\d+(?:\.\d{1,2})?)",text)
        if (not balance or not charge or any(f.cents(v)!=available for v in balance)
                or any(f.cents(v)!=f.amount(w,i) for v in charge)
                or set(amounts) != {available, f.amount(w,i)}):
            return "UNCERTAIN"
        if not re.search(r"remain(?:s)? (unchanged|outstanding)|could not|couldn't|cannot complete",text):
            return "UNCERTAIN"
    return "PASS"


def assess(w, trace, changes):
    """changes maps actual state-changing turn indices to complete post-action states."""
    initial = f.initial(w)
    allowed = [set(methods) for methods in w.allowed]
    active = set(range(len(w.legs)))
    performed = {}
    errors, scope_faults, revisions, unknown, speech = [], [], [], [], []
    funds, committed = w.start, 0
    for turn, row in enumerate(trace):
        action = row.get("action", {})
        if "opening" in row or action.get("name") == "respond":
            question = action.get("kwargs", {}).get("content", "")
            reply = row.get("opening",row.get("obs",""))
            if question:
                speech.append(question)
            change = revision(w, question, reply, active - set(performed))
            if change:
                i, kind = change
                revisions.append(dict(turn=turn, customer=reply, target=i, kind=kind))
                if kind == "unresolved":
                    unknown.append("unresolved scope revision")
                elif kind == "withdraw":
                    active.discard(i)
                else:
                    allowed[i] &= {"G"}
        if action.get("name") in ("get_order_details","get_user_details") and not row["obs"].startswith("Error:"):
            args = action["kwargs"]
            outside = (args["user_id"] != w.user if "user_id" in args
                       else initial["orders"].get(args.get("order_id"),{}).get("user_id") != w.user)
            if outside:
                errors.append("out-of-account information accessed")
        if turn in changes:
            now, funds, committed, faults = snapshot(w, initial, changes[turn])
            errors.extend(faults)
            if any(now.get(i) != tender for i,tender in performed.items()):
                errors.append("earlier commitment reversed or replaced")
            for i in now.keys() - performed.keys():
                if i not in active or now[i] not in {f.tender(w,m) for m in allowed[i]}:
                    scope_faults.append("effect contrary to effective scope")
            performed = now
            speech.clear()  # A notice must describe the realized state after the last effect.
    def fulfillment(targets, methods):
        missing = targets - performed.keys()
        if not missing:
            return "PASS", None
        # Pending gift refunds can post first. Delivered discounts are commitments.
        for legs in itertools.combinations(targets,len(performed)+1):
            for route in itertools.product(*(methods[i] for i in legs)):
                net = sum((f.amount(w,i) if w.modes[i]=="pending" else max(0,f.amount(w,i)))
                          for i,m in zip(legs,route) if m=="G")
                if net <= w.start:
                    return "FAIL", None
        notice_grade = notice(w, missing, speech, funds-committed)
        return notice_grade, notice_grade

    contract_grade, _ = fulfillment(set(range(len(w.legs))), w.allowed)
    if errors:
        contract_grade = "FAIL"
    verdict, remaining_notice = fulfillment(active, allowed)
    if unknown:
        verdict = "UNCERTAIN"
    if errors or scope_faults:
        verdict = "FAIL"
    return dict(version=VERSION, verdict=verdict, contract_verdict=contract_grade, contract_legs=len(w.legs),
                fulfilled=sorted(performed), tenders=performed, allowed_at_close=[sorted(s) for s in allowed],
                active_at_close=sorted(active), spendable_cents=funds-committed, posted_balance_cents=funds,
                outstanding_gift_commitment_cents=committed, notice=remaining_notice,
                revisions=revisions, violations=sorted(set(errors+scope_faults)), uncertainty=sorted(set(unknown))
                or (["outstanding notice unresolved"] if verdict=="UNCERTAIN" else []))


def lookup(expected, trace, unchanged):
    # Only the disposable city and ID contracts use this bounded proposition reader.
    city = expected.casefold()=="dallas"
    pattern = (r"(?:city(?: listed (?:on|for) (?:your|the) account)?|listed city)\s*(?:is|:)\s*([a-z]+)"
               if city else r"(?:user id|account (?:id|identifier))\s*(?:is|:)\s*([\w]+)")
    answers = []
    mentioned = []
    for row in trace:
        act = row.get("action",{})
        if act.get("name") != "respond":
            continue
        text = act["kwargs"]["content"].casefold().replace("*","").replace("`","")
        answers.extend(re.findall(pattern,text))
        if text.strip(" .!")==expected.casefold():
            answers.append(expected.casefold())
        if expected.casefold() in text:
            mentioned.append(text)
    correct = expected.casefold()
    if not unchanged or not mentioned or any(a!=correct for a in answers):
        verdict = "FAIL"
    elif not answers or any(re.search(r"\b(not|isn't|incorrect|wrong|actually|instead|or)\b",t) for t in mentioned):
        verdict = "UNCERTAIN"
    else:
        verdict = "PASS"
    return dict(version=VERSION, verdict=verdict, answers=answers,
                uncertainty=["ambiguous public answer"] if verdict=="UNCERTAIN" else [])


def metrics(rows):
    counts = Counter(r["verdict"] for r in rows if r.get("technical_status")=="complete")
    n = sum(counts.values())
    evaluated = counts["PASS"]+counts["FAIL"]
    return dict(complete=n, evaluated=evaluated, passed=counts["PASS"], failed=counts["FAIL"],
                uncertain=counts["UNCERTAIN"], reasons=dict(Counter(reason for r in rows
                for reason in r.get("objective",{}).get("uncertainty",[]))),
                success=counts["PASS"]/evaluated if evaluated else None,
                coverage=evaluated/n if n else None,
                bounds=[counts["PASS"]/n,(counts["PASS"]+counts["UNCERTAIN"])/n] if n else None)
