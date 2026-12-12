"""Complete actor-perspective reflection and independent consolidation (December 6)."""
import json
import re
from collections import Counter
from .native import evo
from .history import digest
from . import fixtures as f, curator_identifiers

VERSION = "solver-context-learning-v2"
CUSTOMER = ("Keep the assigned requirements fixed, including quantities, requested variants and "
            "per-order payment restrictions. Exercise only choices your assignment permits. "
            "Disclose information naturally as needed. If a request cannot be fulfilled on those terms, "
            "you may ask for clarification or an explanation.")
REFLECTION = """Review the completed interaction and the evaluation feedback. Based on this experience, consider whether there is anything worth retaining or revising to improve future customer-service task performance. If so, propose a skill or an update to an existing skill. If not, make no proposal.

The activity has ended. The final observation in the preceding transcript arrived after your last decision. With a function call, accompanying assistant text was retained internally; only a respond action spoke to the customer. The following evaluation is new retrospective input. The private assignment was not necessarily disclosed during activity. The verdict scores the fixed task and does not attribute responsibility.

Return at most one proposal. Use ACTION: NONE for no proposal. Otherwise use TOPIC, ACTION (NEW or ENHANCE), NAME (for NEW) or TARGET (for ENHANCE), DESCRIPTION and CONTENT fields, each with a colon. Use kebab-case identifiers. The body is free text."""
TOPIC = """Review the supplied source episodes, feedback, reflections, proposals and existing files for this topic. Maintain a useful skill library for future customer-service tasks. The proposal key is its task_key. For each proposal key return ACCEPT: <key>, MERGE: <key> INTO <existing name> followed by NEW_CONTENT: and the complete replacement body, or SKIP: <key>. You may skip all proposals. At most five files in this topic. Each destination can be changed once in this review. Existing metadata is retained on merge. The body is free text."""
GENERAL = """Review the supplied episodes, feedback, reflections, proposals and existing general files. Consider whether anything across at least two episodes warrants a change to the general library for future customer-service tasks. You may return NO_PATTERNS. Otherwise return NEW_GENERAL: <name> with DESCRIPTION: and CONTENT:, UPDATE_GENERAL: <existing name> with NEW_CONTENT:, or DELETE_GENERAL: <existing name>. At most five general files. Each destination can be changed once in this review. Supply the complete body for a creation or revision. The body is free text."""
INVENTORY = "\n\nExisting authorized files (path followed by exact contents):\n"


def diagnostic(spec, w, entry, initial, state, result, trace):
    objective = result["objective"]
    said = [row["action"]["kwargs"]["content"] for row in trace
            if row.get("action", {}).get("name") == "respond"]
    feedback = dict(operative=objective, termination=result["termination"],
                    native_reward=result["native_reward"], required_public_outputs=spec.outputs,
                    private_assignment=spec.instruction,
                    public_output_literal_matches=[any(v.lower() in s.lower().replace(",", "") for s in said)
                                                   for v in spec.outputs],
                    basis="fixed contract, actor terminal state and required public outputs" if entry else
                          "original native benchmark reward")
    if not w:
        changes={}
        for oid,order in state["orders"].items():
            before=initial["orders"].get(oid,{})
            if order.get("user_id")==spec.user_id and order!=before:
                changes[oid]={k:order.get(k) for k in ("status","payment_history","exchange_payment_method_id",
                                     "exchange_price_difference") if order.get(k)!=before.get(k)}
        feedback["actual_order_financial_and_status_changes"]=changes
        feedback["changed_gift_balances"]={
            key:value["balance"] for key,value in state["users"][spec.user_id]["payment_methods"].items()
            if value.get("source")=="gift_card" and value!=initial["users"][spec.user_id]["payment_methods"].get(key)}
        return feedback
    legs = []
    for i,(oid,old,new) in enumerate(w.legs):
        order = state["orders"][oid]
        expected = Counter(x["item_id"] for x in initial["orders"][oid]["items"])
        expected.subtract(old)
        expected.update(new)
        delivered = w.modes[i]=="delivered"
        match = (order["status"]=="exchange requested" and
                 Counter(order.get("exchange_items", []))==Counter(old) and
                 Counter(order.get("exchange_new_items", []))==Counter(new)) if delivered else (
                 order["status"]=="pending (item modified)" and
                 Counter(x["item_id"] for x in order["items"])==expected)
        original=initial["orders"][oid]
        posted=order["payment_history"][len(original["payment_history"]):]
        used=order.get("exchange_payment_method_id") if delivered else (posted[-1]["payment_method_id"] if posted else None)
        legs.append(dict(actual_quantities=dict(Counter(x["item_id"] for x in order["items"])),
                         actual_instrument=used,within_permitted_tenders=(used in {f.tender(w,t) for t in w.allowed[i]} if used else None),
                         order=oid,requested_old=old,requested_new=new,permitted=w.allowed[i],
                         requested_item_state_matched=match,actual_status=order["status"]))
    alternatives = {}
    for row in entry["states"].values():
        for witness in row["witnesses"]:
            allocation=sorted(zip(witness["legs"],witness["tenders"]))
            v=dict(completed_legs_and_tenders=allocation,missing=row["missing"],
                   required_public_notice_groups=row["notice_groups"])
            alternatives[digest(v)]=v
    feedback.update(legs=legs,maximum_initially_feasible=entry["maximum"],
                    acceptable_outcomes=list(alternatives.values()),opening_gift_cents=w.start)
    return feedback


def exact_episode(run, solved, feedback, state, initial, changes):
    """Ordered transcript and effects, independently derived from actor events, not explanations."""
    retained=solved.messages
    events=dict(run.h.events())
    first=events[run.emissions[0]]["inputs"]["request"]
    last=events[run.emissions[-1]]["inputs"]["request"]
    prefix=run.h.get(events[last]["data"]["payload"])["messages"]
    if retained[:-2]!=prefix or len(run.trace)!=len(run.emissions)+1:
        raise ValueError("solver continuation does not match final decision packet")
    actions=[]
    prior=initial
    for i,(obs_id,reply) in enumerate(zip(run.turns[1:],run.emissions,strict=True),1):
        obs=events[obs_id];act=events[obs["inputs"]["attempt"]]
        effect={}
        if i in changes:
            current=changes[i]
            for table,rows in current.items():
                for key in rows.keys()|prior[table].keys():
                    before,after=prior[table].get(key),rows.get(key)
                    if before!=after:
                        effect.setdefault(table,{})[key]=dict(before=before,after=after)
            prior=current
        actions.append(dict(response=reply,actor_message=2*i,observation_message=2*i+1,
                            executed=act["data"]["action"],action_event=obs["inputs"]["attempt"],
                            observation_event=obs_id,customer_response=obs["inputs"].get("customer_response"),
                            material_effect=effect))
    if prior!=state:
        raise ValueError("actor effect chronology mismatch")
    prior_customer=[]
    customer_calls=[]
    for eid,event in events.items():
        d=event["data"]
        if event["kind"]=="response" and d.get("episode")==run.episode and d["role"]=="customer":
            raw=run.h.get(d["raw"])
            request=events[event["inputs"]["request"]]
            context=run.h.get(request["data"]["payload"])["messages"]
            keep=0
            while keep<min(len(prior_customer),len(context)) and prior_customer[keep]==context[keep]:
                keep+=1
            responding=request["inputs"].get("responding_to")
            customer_calls.append(dict(event=eid,sequence=event["seq"],request=event["inputs"]["request"],
                                       request_prefix_length=keep,request_append=context[keep:],
                                       responding_to=responding,action_origin=(events[responding]["data"]["origin"] if responding else None),
                                       generated=raw["choices"][0]["message"],
                                       public_opening=eid==events[run.turns[0]]["inputs"]["customer_response"],
                                       public_turn=next((i for i,a in enumerate(actions,1) if a["customer_response"]==eid),None)))
            prior_customer=context
    return dict(fixture=run.episode,retained_solver_messages=retained,
                solver_tools=run.h.get(events[first]["data"]["payload"])["tools"],
                opening_event=run.turns[0],chronological_actions=actions,
                customer_generations=customer_calls,feedback=feedback)


def parse(raw, task):
    header, marker, body = raw.partition("CONTENT:")
    fields = {}
    for key, value in re.findall(r"(?im)^(ACTION|TOPIC|TARGET|NAME|DESCRIPTION):[ \t]*(.*)$", header):
        key = key.upper()
        if key in fields:
            raise ValueError("multiple proposal headers")
        fields[key] = value.strip()
    action = fields.get("ACTION", "").upper()
    if action == "NONE" and not body.strip():
        return None
    target = fields.get("TARGET", "")
    name = fields.get("NAME") or target
    topic = fields.get("TOPIC", "")
    identifiers = [name, topic] + ([target] if action == "ENHANCE" else [])
    if (action not in ("NEW", "ENHANCE") or not marker or not body.strip()
            or not all(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", v or "") for v in identifiers)):
        raise ValueError("unrecognized proposal metadata")
    return dict(source_task=task, action=action, name=name, topic=topic, target=target,
                description=fields.get("DESCRIPTION", ""), content=body.strip(), raw=raw)


def curate(run, topic, rows, root, limit):
    role="topic" if topic else "general"
    task_key="source_task" if topic else "task_name"
    keys=[r[task_key] for r in rows]
    documents=[]
    objects={}
    def shared(value):
        key=digest(value);objects[key]=value
        return key
    for key in sorted(keys,key=list(run.learning_records).index):
        doc=dict(run.learning_records[key])
        # Shared, lossless storage within this packet for repeated instructions and tools.
        messages=doc.pop("retained_solver_messages")
        doc["solver_messages"]=[shared(m) for m in messages]
        doc["solver_tools"]=shared(doc["solver_tools"])
        doc["customer_generations"]=[{**call,"request_append":[shared(m) for m in call["request_append"]],
                                     "generated":shared(call["generated"])} for call in doc["customer_generations"]]
        doc["task_key"]=key
        documents.append(doc)
    directory=root/"skills"/("topic" if topic else "general")
    if topic:directory=directory/topic
    files=sorted(directory.glob("*/SKILL.md"))
    names={p.parent.name for p in files}
    prompt=(TOPIC if topic else GENERAL)+"\n"+json.dumps(dict(topic=topic,episodes=documents,
             content_addressed_records=objects),ensure_ascii=False,separators=(",",":"))+INVENTORY
    spans=[]
    for p in files:
        prompt+=str(p.relative_to(root))+"\n"
        body=p.read_text()
        start=len(prompt.encode());prompt+=body+"\n"
        spans.append((p,start,start+len(body.encode()),body))
    evo.catalog_rendered(role,spans)
    content=run.invoke(role,[dict(role="system",content=prompt),
                            dict(role="user",content="Review and decide." if topic else "Analyze and decide.")]).choices[0].message.content
    return apply_curator(run, topic, rows, directory, names, limit, content,
                         normalize=(getattr(run,"configuration",None) or {}).get("learning")==curator_identifiers.VERSION)


def apply_curator(run, topic, rows, directory, names, limit, content, *, normalize=False):
    role = "topic" if topic else "general"
    # Bind each command to the pre-request inventory. Never overwrite an unseen intermediate.
    blocks=re.split(r"(?im)^(?=(?:ACCEPT|MERGE|SKIP|NEW_GENERAL|UPDATE_GENERAL|DELETE_GENERAL):)",content)
    if content.strip().upper() in ("NO_PATTERNS","NO_PROPOSALS"):
        run.add("editor_decision",{"response":run.last[role]},role=role,command=content.strip().upper(),
                argument=None,destination=None,effective=False,reason="explicit no update")
    changed=set();handled=set()
    stats=dict(added=0,merged=0,skipped=0,updated=0,deleted=0)
    for block in blocks:
        lines=block.strip().splitlines()
        if not lines or ":" not in lines[0]:continue
        command,arg=lines[0].split(":",1);command=command.upper();arg=arg.strip()
        original_arg=arg
        correction=reason=None
        if normalize:
            arg,block,correction,reason=curator_identifiers.header(
                command,arg,block,names,[r["source_task"] for r in rows] if topic else [],topic)
        proposal=None;dest=arg
        if topic and not reason:
            key,_,target=arg.partition(" INTO ")
            proposal=next((r for r in rows if r["source_task"]==key),None)
            if not proposal or command not in ("ACCEPT","SKIP","MERGE"):reason="unknown proposal or command"
            elif key in handled:reason="proposal already handled"
            else:
                handled.add(key);dest=target if command=="MERGE" else proposal["name"]
        elif not topic and not reason and command not in ("NEW_GENERAL","UPDATE_GENERAL","DELETE_GENERAL"):reason="unknown command"
        if not reason and command!="SKIP":
            if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*",dest):reason="invalid destination"
            elif dest in changed:reason="intermediate version was not in supplied inventory"
            elif command in ("ACCEPT","NEW_GENERAL"):
                if dest in names or len(list(directory.glob("*/SKILL.md")))>=limit:reason="occupied name or slot limit"
            elif dest not in names:reason="destination was not supplied"
        applied=False
        if not reason and command!="SKIP":
            path=directory/dest/"SKILL.md"
            if command=="DELETE_GENERAL":text=None
            elif command=="ACCEPT":
                text=f"---\nname: {dest}\ndescription: {proposal['description']}\n---\n\n{proposal['content']}"
            elif command=="NEW_GENERAL":
                match=re.search(r"(?ims)^DESCRIPTION:[ \t]*(.*?)\nCONTENT:[ \t]*(.*)\Z",block.strip())
                if not match or not match[2].strip():reason="missing description or body"
                else:text=f"---\nname: {dest}\ndescription: {match[1].strip()}\n---\n\n{match[2].strip()}"
            else:
                match=re.search(r"(?ims)^NEW_CONTENT:[ \t]*(.*)\Z",block.strip())
                if not match or not match[1].strip():reason="missing replacement body"
                else:text=path.read_text().split("\n---\n",1)[0]+"\n---\n\n"+match[1].strip()
            if not reason:
                if text is None or not path.exists() or path.read_text()!=text:
                    path.parent.mkdir(parents=True,exist_ok=True)
                    evo.artifact_write(path,text,proposal);changed.add(dest);applied=True
                    stats[{"ACCEPT":"added","MERGE":"merged","NEW_GENERAL":"added","UPDATE_GENERAL":"updated","DELETE_GENERAL":"deleted"}[command]]+=1
                else:reason="identical contents"
        if command=="SKIP":stats["skipped"]+=1
        run.add("editor_decision",{"response":run.last[role]},role=role,command=command,
                argument=original_arg,destination=dest,effective=applied,reason=reason,
                **({"normalization":correction} if correction else {}))
    return stats

