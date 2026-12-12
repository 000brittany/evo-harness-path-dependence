"""Render the U9 decision and pairwise task outcomes for the archived four histories."""
import csv
from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Patch

folder=Path(__file__).resolve().parent
def table(name):
    with (folder/name).open() as stream:
        return list(csv.DictReader(stream,delimiter='\t'))

decisions=table('branch-decisions.tsv')
rows=table('matched-episodes.tsv')
pairs=list(dict.fromkeys((r['left'],r['right']) for r in rows))
fig,(tree,chart)=plt.subplots(1,2,figsize=(14,5.4),gridspec_kw={'width_ratios':[1.05,2.55]})
fig.subplots_adjust(left=.035,right=.98,top=.72,bottom=.23,wspace=.49)
fig.text(.037,.925,'One shared history, four U9 curator outcomes',weight='bold',fontsize=20)
fig.text(.037,.857,'The first independently generated customer episodes occur at U10. Each square compares one matched task.',fontsize=11)
tree.set_xlim(0,1);tree.set_ylim(-.6,3.6);tree.axis('off')
tree.text(.03,3.96,'Development through U9',fontsize=12,weight='bold')
tree.text(0,1.52,'36 common\nepisodes',va='center',fontsize=10)
tree.plot([.31,.45],[1.5,1.5],color='#526676',lw=1.2)
tree.plot([.45,.45],[0,3],color='#526676',lw=1.2)
for j,d in enumerate(decisions):
    y=3-j;name=d['history']
    tree.plot([.45,.53],[y,y],color='#526676',lw=1.2)
    tree.scatter(.53,y,s=35,color='#425d75')
    tree.text(.60,y+.11,name,weight='bold',fontsize=10,va='center')
    tree.text(.60,y-.17,'No edit' if name=='a0ce3f78' else 'Multi-order revision',fontsize=8,color='#475868')
colors={'same':'#dbe6e8','tender':'#d9af62','material':'#ab432f'}
mapping={pair:i for i,pair in enumerate(pairs)}
for r in rows:
    i=int(r['position']);j=mapping[r['left'],r['right']]
    category='material' if r['material_beyond_permitted']=='True' else 'tender' if r['task_relevant_material']=='True' else 'same'
    chart.add_patch(Rectangle((i-.43,j-.32),.86,.64,facecolor=colors[category],edgecolor='none'))
chart.set(xlim=(.5,48.5),ylim=(5.6,-.62))
chart.set_yticks(range(6),[f'{a} / {b}' for a,b in pairs],fontsize=9)
chart.set_xticks([2.5+4*i for i in range(12)],[f'U{v}' for v in range(10,22)],fontsize=8)
chart.tick_params(length=0)
for spine in chart.spines.values():spine.set_visible(False)
for x in (12.5,36.5):chart.axvline(x,color='#93a3aa',lw=.8)
for x,name in [(6.5,'Retail'),(24.5,'Airline'),(42.5,'Retail return')]:
    chart.text(x,-.95,name,fontsize=11,weight='bold',ha='center')
chart.text(42.5,2.9,'Only the primary\npair continued',ha='center',va='center',fontsize=8,color='#5b6b71')
fig.legend([Patch(color=colors[k]) for k in ('same','tender','material')],['Same material result','Permitted tender difference only','Other customer-facing difference'],loc='lower center',bbox_to_anchor=(.62,.04),ncol=3,frameon=False,fontsize=9)
for ext in ['png','pdf']: fig.savefig(folder/f'developmental-branches.{ext}',dpi=170,facecolor='white')
