"""Plot the two observed histories, reading only the published episode and inventory tables."""
import argparse
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Patch
from matplotlib.lines import Line2D

def read(path):
    with path.open() as stream:
        return list(csv.DictReader(stream, delimiter="\t"))

def make(folder):
    episodes = read(folder / "primary-positions.tsv")
    audit = read(folder / "material-audit.tsv")
    inventory = read(folder / "learning-inventory.tsv")
    assert len(episodes) == len(audit) == 48
    material = {int(r["position"]): r for r in audit}
    agree = "#e3edf0"
    diverge = "#bd472a"
    unknown = "#757b82"
    styles = plt.rcParams
    styles.update({"font.family":"DejaVu Sans","font.size":9,"pdf.fonttype":42})
    fig, (rows,slots) = plt.subplots(2,1,figsize=(12.1,6.1),sharex=True,
        gridspec_kw={"height_ratios":[2.4,1.05],"hspace":0.53})
    fig.subplots_adjust(left=.205,right=.976,bottom=.125,top=.80)
    fig.text(.033,.951,"Two histories after the same U9 curator input",weight="bold",size=16)
    fig.text(.033,.905,"Original acquired a combined-approval prohibition. The sampled alternative made no edit at U9.",size=10.5)
    rows.set_ylim(4.63,-1.15)
    labels=["Evaluator verdict","Operations and arguments","Task-relevant material result","Exact terminal state","Inappropriate-outcome status"]
    rows.set_yticks(range(len(labels)),labels)
    for r in episodes:
        i = int(r["position"])
        m = material[i]
        assert r['customer']==m.get('customer',r['customer'])
        substantive = str(m["task_relevant_material_difference"]).lower()
        assert substantive in ("true","false","yes","no","0","1")
        material_code="different" if substantive in ("true","yes","1") else "same"
        vals=[r['verdict_divergence'],r['operations_with_args_divergence'],material_code,
              r['terminal_state_divergence'],r['negative_union_divergence']]
        for j,value in enumerate(vals):
            assert value in ("different","same","INDETERMINATE")
            color = {"different":diverge,"same":agree,"INDETERMINATE":unknown}[value]
            rows.add_patch(Rectangle((i-.45,j-.34),.90,.68,color=color,linewidth=0))
            if value=="INDETERMINATE":
                rows.text(i,j,"?",color="white",ha="center",va="center",weight="bold",size=6)
    for start,end,name in [(1,12,"Retail"),(13,36,"Airline"),(37,48,"Retail return")]:
        rows.text((start+end)/2,-.82,name,ha="center",va="center",weight="bold")
    handles = [Patch(facecolor=c,label=n) for c,n in [(agree,"Histories agree"),(diverge,"Histories differ"),(unknown,"Indeterminate")]]
    rows.legend(handles=handles,loc="upper left",bbox_to_anchor=(-.012,-.06),frameon=False,ncol=3,fontsize=8)
    rows.tick_params(bottom=False,labelbottom=False)
    colors={"Original":"#304f74","a0ce3f78":"#af6e13"}
    markers={"Original":"o","a0ce3f78":"s"}
    for h,color in colors.items():
        inv={int(r["update"]):r for r in inventory if r["history"]==h and r["boundary"]=="before"}
        assert len(inv)==12
        xs=[];ys=[]
        for u,r in sorted(inv.items()):
            start=1+(u-10)*4
            val=int(r["general_slots_available"])
            assert val+int(r["general_slots_occupied"])==5
            xs.extend([start-.5,start+3.5]);ys.extend([val,val])
        slots.plot(xs,ys,color=color,linewidth=2,linestyle="-" if h=="Original" else "--",
                   label=h,zorder=2 if h=="Original" else 3)
        slots.scatter([2.5+4*i for i in range(12)],ys[::2],marker=markers[h],s=16,
                      edgecolor=color,facecolor="white" if h=="Original" else color,zorder=4)
    slots.set_ylim(-.55,2.65);slots.set_yticks([0,1,2])
    slots.set_ylabel("Available general slots\nat episode entry",rotation=0,ha="right",va="center",labelpad=14)
    slots.legend(loc="upper right",ncol=2,fontsize=8,frameon=False,bbox_to_anchor=(1.0,1.3))
    slots.set_xticks([2.5+i*4 for i in range(12)],[f"U{u}" for u in range(10,22)])
    for ax in [rows,slots]:
        ax.set_xlim(.5,48.5)
        ax.tick_params(length=0)
        for sp in ax.spines.values():sp.set_visible(False)
        for i in range(4,48,4):
            ax.axvline(i+.5,color="#8395a1" if i in [12,36] else "#e3e8ea",linewidth=1.1 if i in [12,36] else .65,zorder=0)
    fig.text(.205,.038,"Each column is one matched customer task. Each quartet learns after its four episodes. General capacity is five.",size=8,color="#394656")
    for ext in ["pdf","png"]:
        fig.savefig(folder/f"development-timeline.{ext}",dpi=200,facecolor="white")
    plt.close(fig)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("folder",type=Path)
    make(parser.parse_args().folder)
