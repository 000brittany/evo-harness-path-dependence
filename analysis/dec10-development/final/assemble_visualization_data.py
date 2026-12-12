"""Assemble the 48 matched episode and slot records into one flat visualization table."""
import csv
from pathlib import Path
import sys

def read(path):
    with path.open() as stream:
        return list(csv.DictReader(stream, delimiter="\t"))

def assemble(folder):
    episodes=read(folder/'primary-positions.tsv')
    outcomes={int(r['position']):r for r in read(folder/'material-audit.tsv')}
    slots={(r['history'],int(r['update']),r['boundary']):r for r in read(folder/'learning-inventory.tsv')}
    assert len(episodes)==len(outcomes)==48 and len(slots)==48
    output=[]
    for n,e in enumerate(episodes,1):
        u=int(e['update'])
        m=outcomes[n]
        assert int(e['position'])==n and m['customer']==e['customer']
        row={k:e[k] for k in ['position','update','phase','task','customer']}
        row['position_in_quartet']=(n-1)%4+1
        for short,h in [('original','Original'),('sibling','a0ce3f78')]:
            for field in ['verdict','operations','negative_union','assignment_conflict','authorization_conflict',
                          'policy_conflict','simulator_adverse','policy_only','evaluator_artifact','terminal_state_sha256']:
                row[f'{short}_{field}']=e[f'{short}_{field}']
            for boundary,prefix in [('before','at_entry'),('after','after_quartet')]:
                s=slots[h,u,boundary]
                for field in ['general_slots_occupied','general_slots_available','topic_files','all_skills_excluding_index','seal']:
                    row[f'{short}_{field}_{prefix}']=s[field]
        for field in ['verdict_divergence','operations_with_args_divergence','negative_union_divergence','terminal_state_divergence']:
            row[field]=e[field]
        row['frozen_material_delta_divergence']=e['material_outcome_divergence']
        row['task_relevant_material_difference']=m['task_relevant_material_difference']
        row['material_difference_beyond_permitted_alternative']=m['material_difference_beyond_permitted_alternative']
        row['material_comparison']=m['comparison']
        output.append(row)
    with (folder/'visualization-data.csv').open('w') as out:
        writer=csv.DictWriter(out,output[0],lineterminator='\n')
        writer.writeheader()
        writer.writerows(output)

if __name__=='__main__':
    assemble(Path(sys.argv[1]))
