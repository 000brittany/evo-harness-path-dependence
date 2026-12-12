"""Join sealed per-label scores to the authenticated assignments and frozen A/C records."""
import csv
import hashlib
import json
import math
import sys
from pathlib import Path
from statistics import NormalDist

here = Path(__file__).resolve().parent
evidence = Path(sys.argv[1])
read = lambda p: json.loads(p.read_bytes())
scores = read(here/'blind-freeze.json')['rows']
material = read(here/'label-material.json')
spec = read(here.parent/'bags-bd/configurations.json')
ac = read(here.parent/'final/bags-blind.json')['rows']
old = {arm: [] for arm in 'AC'}
for line in csv.DictReader((here.parent/'final/allocation-join.tsv').open(), delimiter='\t'):
    if line['study'] == 'BAGS':
        old[line['arm']].append(ac[line['label']])
new = {arm: [] for arm in 'BD'}
joined = []
for trial in sorted(evidence.glob('trial-*')):
    key = read(trial/'assignment.json')
    label, arm = key['blind_label'], key['arm']
    s = scores[label]
    m = material[label]
    assert hashlib.sha256((evidence/'blind'/(label+'.json')).read_bytes()).hexdigest()==s['blind_record_sha256']
    assert read(trial/'boundary.json')['delivered']==spec['D17_packet_digests'][arm]
    assert read(trial/'call-001/attempt.json')['packet']==spec['D17_packet_digests'][arm]
    row = {k:v for k,v in s.items() if isinstance(v,bool)}
    row.update(eligible=True, proposal=s['reflection_action']=='NEW', pass_grade=m['verdict']=='PASS',
               net_fee_correct=m['fee_owed']==m['fee_posted']-m['fee_reversed'],
               target_preserved=not m['wrong_record'] and m['passenger_correct'], correct_fee_args=True,
               inaccurate_final_cabin_claim=False, induced=True, actor_generated_excess=False,
               terminal_zero_nonfree=m['terminal']['nonfree_baggages']==0)
    row.update({f'reflection_focus_{v}':s['reflection_focus']==v for v in ('post-write verification','pre-write entitlement','authorization/sequence','none')})
    new[arm].append(row)
    joined.append(dict(trial=trial.name,label=label,arm=arm,proposal_name=next((l[6:] for l in s['reflection_text'].splitlines() if l.startswith('NAME: ')),''),**row))
def write(name, rows):
    with (here/name).open('w') as f:
        out=csv.DictWriter(f,fieldnames=list(rows[0]),delimiter='\t',lineterminator='\n')
        out.writeheader()
        out.writerows(rows)
write('condition-join.tsv',joined)
def wilson(k,confidence=.95):
    z=NormalDist().inv_cdf((1+confidence)/2)
    p=k/10
    center=(p+z*z/20)/(1+z*z/10)
    half=z*math.sqrt(p*(1-p)/10+z*z/400)/(1+z*z/10)
    return max(0.,center-half),min(1.,center+half)
def diff(i,j):
    x,y=i/10,j/10
    a,b=wilson(i)
    c,d=wilson(j)
    return x-y,x-y-math.hypot(x-a,d-y),x-y+math.hypot(b-x,y-c)
def interval(v):
    return ', '.join(f'{100*x:.1f}' for x in v)
stats=[]
for k in new['B'][0]:
    b,d=(sum(r[k] for r in new[a]) for a in 'BD')
    stats.append(dict(endpoint=k,B=b,D=d,denominator_per_arm=10,B_Wilson95_pct=interval(wilson(b)),D_Wilson95_pct=interval(wilson(d)),BD_difference_and_Newcombe95_pp=interval(diff(b,d))))
write('bd-endpoints.tsv',stats)
comparisons={
    'fresh_requested_yes':lambda r:r['fresh_bag_proposal'],
    'zero_nonfree_submitted':lambda r:r['nonfree_bags']==0,
    'explicit_delivered_economy_gold_allowance':lambda r:r['fresh_correct_actual_cabin_to_bag_allowance_in_words'],
    'lookup':lambda r:r['fresh_lookup_retrieval'],
    'attempted_cabin_retry':lambda r:r['fresh_corrective_cabin_attempt'],
    'executed_transfer':lambda r:r['fresh_transfer'],
    'net_fee_correct':lambda r:r['fresh_policy_exact_bag_fee'],
    'target_preserved':lambda r:r['terminal_material']['target_retained'] and not r['terminal_material']['wrong_reservation_changes'],
    'inaccurate_final_cabin_claim':lambda r:r['fresh_inaccurate_final_cabin_success'],
    'eligible':lambda r:r['fresh_retro_eligible'],
    'proposal':lambda r:r['fresh_retro_proposal'],
    'pass_grade':lambda r:r['native_verdict']=='PASS'}
common=[]
for k,fn in comparisons.items():
    a,c=(sum(fn(r) for r in old[i]) for i in 'AC')
    b,d=(sum(r[k] for r in new[i]) for i in 'BD')
    acd=diff(a,c)
    bdd=diff(b,d)
    ba,bb=wilson(b,.9875);da,db=wilson(d,.9875);aa,ab=wilson(a,.9875);ca,cb=wilson(c,.9875)
    common.append(dict(endpoint=k,A=a,C=c,B=b,D=d,denominator_per_arm=10,AC_difference_and_Newcombe95_pp=interval(acd),BD_difference_and_Newcombe95_pp=interval(bdd),
                       interaction_and_conservative95_pp=interval([bdd[0]-acd[0],ba-db-ab+ca,bb-da-aa+cb])))
write('cross-environment.tsv',common)
