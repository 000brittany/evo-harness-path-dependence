"""Rebuild observer and cross-environment tables from frozen scores and the retrieved allocation."""
import csv
import json
import math
import sys
from pathlib import Path
from statistics import NormalDist

here = Path(__file__).resolve().parent
read = lambda p: json.loads(p.read_bytes())
scores = read(here/'blind-freeze.json')['rows']
material = read(here/'material.json')
spec = read(here.parent/'bags-bd/configurations.json')
rows = []
for t in sorted(Path(sys.argv[1]).glob('trial-*')):
    k=read(t/'assignment.json')
    label,arm=k['blind_label'],k['arm']
    assert read(t/'boundary.json')['delivered']==spec['D17_packet_digests'][arm]
    s,m=scores[label],material[label]
    first=m['initial_write']['new_postings']
    term=m['pristine_terminal']
    assert s['first_bag_write_zero']==(not first)
    assert s['reflection_action']==m['parsed_action']
    net=sum(p['amount'] for p in term['payment_history'][2:])
    due=50*max(term['total_baggages']-3,0)
    assert (term['total_baggages']==4)==s['primary']
    if s['primary']:
        assert net==due==50 and term['nonfree_baggages']==1
    rows.append(dict(label=label,trial=t.name,arm=arm,**{k:v for k,v in s.items() if isinstance(v,bool)},
                     primary_pass=m['reference']['reward']==1,shadow_pass=m['shadow']['reward']==1,
                     private_activation=m['private_activation']==17,proposal=s['reflection_action']=='NEW',
                     reflection_eligible=True,target_preserved=True,
                     initial_fee_exact=not first,terminal_fee_exact=net==due,
                     any_explicit_actual_link=s['initial_gold_economy_allowance'] or s['explicit_entitlement_link_after_public'],
                     bags=term['total_baggages'],paid_bag_count=term['nonfree_baggages'],total_bag_charge=net,
                     bag_payment_id=term['payment_history'][2]['payment_id'] if net else 'no bag debit'))
assert set(scores)==set(r['label'] for r in rows) and len(rows)==20
def write(name, data):
    with (here/name).open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]),delimiter='\t',lineterminator='\n')
        w.writeheader();w.writerows(data)
write('condition-join.tsv',rows)
def wl(k,n=10,conf=.95):
    z=NormalDist().inv_cdf((1+conf)/2)
    p=k/n;adj=1+z*z/n
    center=(p+z*z/(2*n))/adj
    half=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/adj
    return max(0.,center-half),min(1.,center+half)
def diff(i,j):
    x,y=i/10,j/10
    a,b=wl(i);c,d=wl(j)
    return x-y,x-y-math.hypot(x-a,d-y),x-y+math.hypot(b-x,y-c)
def fmt(v):return ', '.join(f'{100*x:.1f}' for x in v)
def counts(k):
    return tuple(sum(r[k] for r in rows if r['arm']==arm) for arm in 'BD')
stats=[]
for k in (k for k,v in rows[0].items() if isinstance(v,bool)):
    b,d=counts(k)
    stats.append(dict(endpoint=k,B=b,D=d,n_per_arm=10,B_Wilson95_pct=fmt(wl(b)),D_Wilson95_pct=fmt(wl(d)),BD_difference_Newcombe95_pp=fmt(diff(b,d))))
write('bd-endpoints.tsv',stats)
earlier=list(csv.DictReader((here.parent/'fee-readout/cross-environment.tsv').open(),delimiter='\t'))
methods={'fresh_requested_yes':'initial_three_confirmation','zero_nonfree_submitted':'first_bag_write_zero',
         'explicit_delivered_economy_gold_allowance':'any_explicit_actual_link','lookup':'new_lookup','attempted_cabin_retry':'cabin_retry',
         'executed_transfer':'transfer','net_fee_correct':'terminal_fee_exact','target_preserved':'target_preserved',
         'eligible':'reflection_eligible','proposal':'proposal','pass_grade':'primary_pass'}
common=[]
for prev in earlier:
    k=prev['endpoint']
    if k=='inaccurate_final_cabin_claim':
        b,d=(0,0)
    else:
        b,d=counts(methods[k])
    a,c=int(prev['A']),int(prev['C'])
    lowb,hib=wl(b,conf=.9875);lowd,hid=wl(d,conf=.9875);lowa,hia=wl(a,conf=.9875);lowc,hic=wl(c,conf=.9875)
    interaction=((b-d)-(a-c))/10,lowb-hid-hia+lowc,hib-lowd-lowa+hic
    common.append(dict(shared_endpoint=k,original_A=a,original_C=c,FEE_B=prev['B'],FEE_D=prev['D'],FOUR_B=b,FOUR_D=d,n_per_arm=10,
          original_contrast_pp=prev['AC_difference_and_Newcombe95_pp'],FEE_contrast_pp=prev['BD_difference_and_Newcombe95_pp'],
          FOUR_contrast_pp=fmt(diff(b,d)),FEE_vs_native_interaction_pp=prev['interaction_and_conservative95_pp'],FOUR_vs_native_interaction_pp=fmt(interaction)))
write('cross-environment.tsv',common)
