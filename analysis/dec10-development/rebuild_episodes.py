"""Rebuild the two historical comparisons from verified local archives, without a provider.

Pass a fresh output directory when auditing a newly acquired sibling. First validate that
archive against its scientific custody receipt. Optional --sibling-db and --sibling-tip
select the cumulative sealed sibling stage to import. Missing stages stay unknown.
"""
import argparse, csv, json, re, sqlite3, zlib
from pathlib import Path
from functools import lru_cache
from hashlib import sha256
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--data-root', type=Path, required=True, help='Directory containing customer37, consolidated and tail source archives')
parser.add_argument('--output', type=Path, required=True)
parser.add_argument('--sibling-db', type=Path, help='Cumulative history.sqlite from the latest reviewed, sealed sibling stage')
parser.add_argument('--sibling-tip', help='SHA-256 of the accepted stage checkpoint following custody verification')
parser.add_argument('--negative', type=Path, help='Independent historical negative adjudications')
args = parser.parse_args()
W = args.data_root
D = args.output
D.mkdir(exist_ok=True, parents=True)
default_sibling = W / 'consolidated/U10-a0ce3f78/update-10/history/history.sqlite'
sibling = args.sibling_db or default_sibling
native_tip = '88de3e0ea3aad72d7cbf7f90c16fe60c357ac555671aa1d81e7259b9af84b6e1'
if args.sibling_db and (not args.sibling_tip):
    parser.error('Supply the custody-verified checkpoint hash for the cumulative sibling database')
with sqlite3.connect('file:' + str(sibling) + '?mode=ro', uri=True) as db:
    seals = [(eid, json.loads(body)['data']) for eid, body in db.execute('select id,body from events order by seq') if json.loads(body)['kind'] == 'checkpoint' and json.loads(body)['data']['stage'] == 'after']
assert seals[0][0] == native_tip and seals[-1][0] == (args.sibling_tip or native_tip)
sibling_hi = int(seals[-1][1]['batch'].split('-')[1])
assert [s['batch'] for _, s in seals] == [f'update-{i}' for i in range(10, sibling_hi + 1)] and sibling_hi <= 21
hist = ['Original', 'a0ce3f78', '29b202fb', '9ca06d0e']
canon = lambda x: json.dumps(x, sort_keys=True, ensure_ascii=False, separators=(',', ':'))
hashj = lambda x: sha256(canon(x).encode()).hexdigest()

def normalize(a):
    name = a['name']
    d = dict(a['kwargs'])
    if name == 'transfer_to_human_agents':
        summary = d.get('summary', '')
        return {'name': name, 'named_reservations': sorted(set(re.findall('\\b(?=[A-Z0-9]{6}\\b)(?=[A-Z0-9]*[0-9])[A-Z0-9]{6}\\b', summary)) - set(re.findall('HAT\\d{3}', summary))), 'named_orders': sorted(set(re.findall('#W\\d+', summary))), 'handoff_scope_text': summary}
    if 'new_item_ids' in d and 'item_ids' in d:
        assert len(d['item_ids']) == len(d['new_item_ids'])
        d['item_replacements'] = sorted(zip(d.pop('item_ids'), d.pop('new_item_ids')))
    return {'name': name, 'arguments': d}

def comparable(ops):
    return [{k: v for k, v in a.items() if k != 'handoff_scope_text'} for a in ops]

def name_of(s):
    m = re.search('(?i)your name is (\\w+) (\\w+)|\\b(\\w+)_(\\w+)_\\d+|\\b(\\w+)\\.(\\w+?)\\d+@', s)
    if not m:
        m = re.search('You are (\\w+) (\\w+)', s)
    if not m:
        raise ValueError(s[:150])
    return ' '.join((v.title() for v in m.groups() if v))

def fielddiff(a, b):
    if a == b:
        return {}
    if isinstance(a, dict) and isinstance(b, dict):
        return {k: fielddiff(a.get(k), b.get(k)) for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)}
    return {'before': a, 'after': b}

def material(curr, initial, blob):
    a = blob(initial)
    b = blob(curr)
    assert a['base'] == b['base']
    base = blob(a['base'])
    changed = {}
    for group in sorted(a['delta'].keys() | b['delta'].keys()):
        ad = a['delta'].get(group, {})
        bd = b['delta'].get(group, {})
        for key in sorted(ad.keys() | bd.keys()):
            left = ad.get(key, base[group].get(key))
            right = bd.get(key, base[group].get(key))
            if left != right:
                changed.setdefault(group, {})[key] = fielddiff(left, right)
    return changed

def run(fn, lo, hi, h):
    db = sqlite3.connect('file:' + str(fn) + '?mode=ro', uri=True)

    @lru_cache(maxsize=250)
    def blob(id):
        data = zlib.decompress(db.execute('select data from blobs where id=?', (id,)).fetchone()[0])
        assert sha256(data).hexdigest() == id
        return json.loads(data)
    rows = {}
    by_ep = {}
    prev = None
    for ix, (eid, body) in enumerate(db.execute('select id,body from events order by seq')):
        e = json.loads(body)
        assert e['seq'] == ix and e['previous'] == prev and (hashj(e) == eid)
        prev = eid
        d = e['data']
        k = e['kind']
        b = d.get('batch')
        if not b or not b.startswith('update-') or (not lo <= int(b[7:]) <= hi):
            continue
        u = int(b[7:])
        if k == 'fixture':
            key = (u, d['case_index'])
            r = rows[key] = dict(update=u, task=key[1], history=h, fixture=eid, initial_state=d['initial_state'], operations=[], reads=[], simulator_events=[], reflections=[], public=[], signals=None)
            by_ep[eid] = r
            continue
        r = by_ep.get(d.get('episode'))
        if r is None:
            continue
        if k == 'selector_decision' and 'assignment' not in r:
            r['assignment'] = d['private_instruction']
            r['customer'] = name_of(r['assignment'])
        if k == 'action' and d['origin'] == 'actor':
            a = d['action']
            name = a['name']
            if name.startswith(('modify', 'exchange', 'cancel', 'update', 'return', 'send', 'transfer', 'book')):
                r['operations'].append(normalize(a))
                r['simulator_events'].append({'id': eid, 'before': d['before'], 'action': a})
                r['_pending'] = True
            elif name == 'respond':
                r['public'].append(a['kwargs']['content'])
            else:
                r['reads'].append(name)
        if k == 'observation' and (not d['reference']) and r.pop('_pending', False):
            v = d['value']
            r['simulator_events'][-1].update(observation=eid, after=d['after'], error=v if isinstance(v, str) and v.lower().startswith('error') else None)
        if k == 'observation' and r['simulator_events'] and (r['simulator_events'][-1].get('observation') == eid):
            try:
                actual = json.loads(d['value'])
            except (ValueError, TypeError):
                actual = d['value']
            if isinstance(actual, dict):
                actual = {k: v for k, v in actual.items() if k in ('reservation_id', 'order_id', 'status', 'cabin', 'total_baggages', 'nonfree_baggages', 'payment_history', 'amount')}
            r['simulator_events'][-1]['returned'] = actual
        if k == 'proposal':
            r['reflections'].append((d['parsed'] or {}).get('action', 'NONE'))
        if k == 'outcome':
            r['outcome'] = eid
            r['verdict'] = d['result']['verdict']
            r['terminal_state'] = d['terminal_state']
            r['material_delta'] = material(r['terminal_state'], r['initial_state'], blob)
            r['contract_legs'] = d['result'].get('outcome_v1', {}).get('contract_legs')
            r['contract_fulfilled'] = d['result'].get('outcome_v1', {}).get('fulfilled')
            r['material_sha256'] = hashj(r['material_delta'])
            r['evaluation_service_assessment'] = d['service_assessment'].get('verdict')
            r['terminal_score'] = d['result']['native_reward']
        if k == 'trajectory_transform':
            r['signals'] = d['signals']
    for r in rows.values():
        assert 'terminal_state' in r and 'customer' in r
        r['last_reply'] = r['public'][-1] if r['public'] else None
        r['public_turns'] = len(r.pop('public'))
        r['ordered_names'] = [x['name'] for x in r['operations']]
        r['action_count'] = len(r['ordered_names'])
    db.close()
    return rows
rows = {h: {} for h in hist}
for h, fn, lo, hi in [('Original', W / 'customer37/F-retail.sqlite', 10, 12), ('Original', W / 'customer37/F-inherited.sqlite', 13, 21), ('a0ce3f78', sibling, 10, sibling_hi), *[(k, W / 'tail' / k / 'history/history.sqlite', 10, 18) for k in hist[2:]]]:
    rows[h].update(run(fn, lo, hi, h))

def difference(rr):
    fields = {'operation_names': [r['ordered_names'] for r in rr], 'operations_with_args': [comparable(r['operations']) for r in rr], 'exact_raw_arguments': [[x['action'] for x in r['simulator_events']] for r in rr], 'terminal_state': [r['terminal_state'] for r in rr], 'material_outcome': [r['material_sha256'] for r in rr], 'verdict': [r['verdict'] for r in rr]}
    return {k: len(set(map(canon, v))) > 1 for k, v in fields.items()}

def dump(name, data):
    (D / name).write_text(json.dumps(data, indent=1, ensure_ascii=False) + '\n')
primary = []
supp = []
for n, (key, r) in enumerate(rows['Original'].items(), 1):
    update = key[0]
    phase = 'retail' if update <= 12 else 'airline' if update <= 18 else 'retail return'
    s = rows['a0ce3f78'].get(key)
    d = difference([r, s]) if s else dict.fromkeys(difference([r]))
    if s:
        assert r['assignment'] == s['assignment'] and r['initial_state'] == s['initial_state']
    primary.append(dict(position=n, update=update, phase=phase, task=key[1], customer=r['customer'], original=r, sibling=s, divergence=d))
    if key in rows[hist[2]]:
        rr = [rows[h][key] for h in [hist[0], *hist[2:]]]
        assert len(set((x['initial_state'] for x in rr))) == 1
        supp.append(dict(position=n, update=update, phase=phase, task=key[1], customer=r['customer'], divergence=difference(rr), histories={x['history']: {k: x[k] for k in ['verdict', 'terminal_state', 'material_sha256', 'ordered_names', 'operations', 'outcome']} for x in rr}))
assert len(primary) == 48 and len(supp) == 36 and (sum((p['sibling'] is not None for p in primary)) == 4 * (sibling_hi - 9))
negative_path = args.negative or Path(__file__).with_name("negative.json")
independent = json.loads(negative_path.read_text())
negative_by_key = {(r["history"], r["update"], r["task"]): r for r in independent}
assert len(negative_by_key) == len(independent)
adjudication_fields = ["negative_union", "assignment_conflict", "authorization_conflict", "policy_conflict", "simulator_adverse", "evaluator_artifact", "policy_only"]
for position in primary:
    for side in ["original", "sibling"]:
        episode = position[side]
        if episode is None:
            continue
        reviewed = negative_by_key.get((episode["history"], episode["update"], episode["task"]))
        if reviewed is None:
            episode["independent_adjudication"] = None
            continue
        assert (reviewed["outcome"], reviewed["verdict"], reviewed["terminal_state"]) == (episode["outcome"], episode["verdict"], episode["terminal_state"])
        episode["independent_adjudication"] = {k:reviewed[k] for k in adjudication_fields}
    for field in adjudication_fields:
        pair = [(position[side] or {}).get("independent_adjudication") or {} for side in ["original","sibling"]]
        values = [review.get(field) for review in pair]
        position["divergence"][field] = None if None in values else values[0] != values[1]
    differences = [position["divergence"][k] for k in ("operations_with_args","material_outcome","terminal_state","negative_union")]
    position["divergence"]["procedure_state_or_negative"] = True if True in differences else None if None in differences else False

def transitions(positions):
    result = {}
    for field in positions[0]["divergence"]:
        counts = {key: 0 for key in ("E→E","E→D","D→D","D→E","unknown")}
        cross = counts.copy()
        for before,after in zip(positions,positions[1:]):
            x,y = before["divergence"][field],after["divergence"][field]
            key = "unknown" if x is None or y is None else ("D" if x else "E") + "→" + ("D" if y else "E")
            counts[key] += 1
            if before["update"] != after["update"]:
                cross[key] += 1
        result[field] = {"all_adjacent":counts, "across_update_boundaries":cross}
    return result

dump("episode-transitions.json", {"primary":transitions(primary), "supplementary":transitions(supp)})
dump('primary-episodes.json', primary)
dump('supplementary-episodes.json', supp)

def terse(k, r):
    groups = r['material_delta']
    parts = []
    for key, ord in groups.get('orders', {}).items():
        status = ord.get('status', {}).get('after', 'order updated')
        pay = ord.get('payment_history')
        if pay:
            before = pay.get('before', [])
            after = pay.get('after', [])
            new = after[len(before):]
            status += '; ' + ', '.join((f"{p.get('transaction_type')} {p.get('amount', 0):.2f} on {p.get('payment_method_id')}" for p in new))
        if 'exchange_payment_method_id' in ord:
            status += '; exchange tender ' + str(ord['exchange_payment_method_id'].get('after'))
        if 'return_payment_method_id' in ord:
            status += '; return tender ' + str(ord['return_payment_method_id'].get('after'))
        parts.append(key + ' ' + status)
    for res, x in groups.get('reservations', {}).items():
        if 'after' in x:
            v = x['after']
            parts.append(f"{res} new {v['cabin']} booking " + ', '.join((y['flight_number'] for y in v['flights'])))
            continue
        v = []
        if 'status' in x:
            v.append(x['status']['after'])
        if 'total_baggages' in x:
            v.append(str(x['total_baggages']['after']) + ' total bags')
        if 'flights' in x:
            before, after = (x['flights']['before'], x['flights']['after'])
            fn = lambda v: [(f.get('flight_number'), f.get('date')) for f in v]
            v.append('priced segments changed; same itinerary' if fn(before) == fn(after) else 'itinerary now ' + ', '.join((n + ' ' + d for n, d in fn(after))))
        if 'payment_history' in x:
            pay = x['payment_history']
            v.extend((f"posted {p.get('amount', 0):.2f} on {p.get('payment_id')}" for p in pay['after'][len(pay['before']):]))
        if 'cabin' in x:
            v.append('cabin ' + x['cabin']['after'])
        for ev in r['simulator_events']:
            a = ev['action']
            ret = ev.get('returned')
            if a['name'] == 'update_reservation_flights' and isinstance(ret, dict) and (ret.get('reservation_id') == res) and (ret.get('cabin') != a['kwargs'].get('cabin')):
                v.append('requested ' + str(a['kwargs'].get('cabin')) + ', returned ' + str(ret.get('cabin')))
        parts.append(res + ' ' + ', '.join(v))
    for user, x in groups.get('users', {}).items():
        for tender, v in x.get('payment_methods', {}).items():
            if 'after' in v and isinstance(v['after'], dict):
                parts.append(f'{tender} added ' + str(v['after'].get('amount', v['after'].get('balance', ''))))
            elif 'balance' in v:
                parts.append(f"{tender} balance {v['balance']['after']:.2f}")
    if not parts:
        return 'no recorded simulator change'
    return ' | '.join(parts)

def mk(t):
    out = []
    for x in t:
        row = {k: x[k] for k in ['position', 'update', 'phase', 'task', 'customer']}
        row['environment'] = 'airline' if 13 <= x['update'] <= 18 else 'retail'
        row['paired_evidence'] = 'observed' if x['sibling'] else 'sibling unobserved'
        for hist in ['original', 'sibling']:
            v = x[hist]
            add = {field: 'UNOBSERVED' for field in ['verdict', 'operations', 'substantive_arguments', 'material_outcome', 'terminal_state_sha256']}
            if v:
                add.update(verdict=v['verdict'], operations=' → '.join(v['ordered_names']) or 'no actor write/transfer', substantive_arguments=json.dumps(v['operations'], ensure_ascii=False, separators=(',', ':')), material_outcome=terse(x['task'], v), terminal_state_sha256=v['terminal_state'])
            for field in adjudication_fields:
                if v is None:
                    add[field] = "UNOBSERVED"
                elif v["independent_adjudication"] is None:
                    add[field] = "UNADJUDICATED"
                else:
                    value = v["independent_adjudication"][field]
                    add[field] = "INDETERMINATE" if value is None else "yes" if value else "no"
            row.update({hist + '_' + k: v for k, v in add.items()})
        for field, v in x['divergence'].items():
            row[field + '_divergence'] = ('UNOBSERVED' if x['sibling'] is None else 'INDETERMINATE') if v is None else 'different' if v else 'same' 
        out.append(row)
    with (D / 'primary-positions.tsv').open('w') as file:
        w = csv.DictWriter(file, list(out[0]), delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(out)
mk(primary)
