"""Render the final workbook, summarized trajectories and enriched timeline from the audited rows in this directory. Run after the pinned parent rebuild and independent adjudication."""
import csv, json
from pathlib import Path
from collections import Counter

def phase(p):
    return 'retail' if p < 13 else 'early airline' if p < 16 else 'late airline' if p < 19 else 'retail return'

def yn(v):
    return 'U' if v is None else 'D' if v else 'E'

def digest(group):
    n = len(group)
    same = [r for r in group if r['divergence']['verdict'] is False]
    unknown = sum((r['divergence']['verdict'] is None for r in group))
    fields = list(group[0]['divergence'])
    flags = ['negative_union', 'assignment_conflict', 'authorization_conflict', 'policy_conflict', 'simulator_adverse', 'evaluator_artifact', 'policy_only']
    sidecounts = {side: {k: dict(Counter((str((r[side] or {}).get('independent_adjudication', {}).get(k)) for r in group))) for k in flags} for side in ['original', 'sibling']}
    return {'negative_by_history': sidecounts, 'positions': n, 'same_verdict': len(same), 'different_verdict': n - len(same) - unknown, 'unobserved_verdict': unknown, 'original_verdicts': dict(Counter((r['original']['verdict'] for r in group))), 'sibling_verdicts': dict(Counter(((r['sibling'] or {}).get('verdict', 'UNOBSERVED') for r in group))), 'divergence': {field: dict(Counter((yn(r['divergence'][field]) for r in group))) for field in fields}, 'same_verdict_differences': {field: dict(Counter((yn(r['divergence'][field]) for r in same))) for field in fields}, 'same_verdict_overlap': dict(Counter((' '.join((k + '=' + yn(r['divergence'][k]) for k in ['operations_with_args', 'material_outcome', 'terminal_state', 'negative_union'])) for r in same)))}

def trans(group):
    out = {}
    for field in group[0]['divergence']:
        counts = Counter()
        across = Counter()
        for a, b in zip(group, group[1:]):
            k = yn(a['divergence'][field]) + '→' + yn(b['divergence'][field])
            counts[k] += 1
            if a['update'] != b['update']:
                across[k] += 1
        out[field] = {'all': {k: counts[k] for k in ['E→E', 'E→D', 'D→D', 'D→E', *sorted((x for x in counts if 'U' in x))]}, 'across_quartets': {k: across[k] for k in ['E→E', 'E→D', 'D→D', 'D→E', *sorted((x for x in across if 'U' in x))]}}
    return out

def make(data):
    out = {'overall': digest(data), 'phase': {}, 'quartet': {}, 'cumulative': {}, 'transitions': trans(data)}
    for u in range(10, 22):
        out['quartet'][str(u)] = digest([r for r in data if r['update'] == u])
        out['cumulative'][str(u)] = digest([r for r in data if r['update'] <= u])
    for g in ['retail', 'early airline', 'late airline', 'retail return']:
        section = [r for r in data if phase(r['update']) == g]
        out['phase'][g] = {**digest(section), 'transitions': trans(section)}
    return out
from pathlib import Path
from collections import Counter
import csv, json
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, Alignment, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo
D = Path(__file__).resolve().parent
data = json.loads((D / 'primary-episodes.json').read_text())
details = list(csv.DictReader((D / 'primary-positions.tsv').open(), delimiter='\t'))
audit = list(csv.DictReader((D / 'material-audit.tsv').open(), delimiter='\t'))
assert len(audit) == 48
for r, a, detail in zip(data, audit, details):
    for key in ['comparison', 'episode_audit', 'task_relevant_material_difference', 'material_difference_beyond_permitted_alternative']:
        detail[key] = a[key]
    assert int(a['position']) == r['position']
    r['divergence']['task_relevant_material_difference'] = a['task_relevant_material_difference'] == 'True'
    r['divergence']['material_difference_beyond_permitted_alternative'] = a['material_difference_beyond_permitted_alternative'] == 'True'
    needed = [r['divergence'][k] for k in ['operations_with_args', 'task_relevant_material_difference', 'negative_union']]
    r['divergence']['substantive_procedure_material_or_negative'] = True if True in needed else None if None in needed else False
with (D / 'primary-positions.tsv').open('w') as handle:
    writer = csv.DictWriter(handle, fieldnames=list(details[0]), delimiter='\t', lineterminator='\n')
    writer.writeheader()
    writer.writerows(details)
stats = make(data)
(D / 'trajectory-counts.json').write_text(json.dumps(stats, indent=2) + '\n')
wb = Workbook()
wb.remove(wb.active)

def sheet(name, headers, rows, widths, wrap=(), height=None):
    s = wb.create_sheet(name)
    s.append(headers)
    for row in rows:
        s.append(row)
    s.freeze_panes = 'B2'
    s.auto_filter.ref = s.dimensions
    s.sheet_view.showGridLines = False
    s.row_dimensions[1].height = 42
    for c in s[1]:
        c.fill = PatternFill('solid', fgColor='1E3E53')
        c.font = Font(name='Calibri', bold=True, color='FFFFFF', size=11)
        c.alignment = Alignment(wrap_text=True, vertical='center')
    for i, w in enumerate(widths, 1):
        s.column_dimensions[get_column_letter(i)].width = w
    for i in range(2, s.max_row + 1):
        if height:
            s.row_dimensions[i].height = height
        for j in range(1, s.max_column + 1):
            c = s.cell(i, j)
            c.font = Font(name='Calibri', size=11, color='19384A')
            if i % 2 == 0:
                c.fill = PatternFill('solid', fgColor='EBF2F4')
            c.alignment = Alignment(wrap_text=j in wrap, vertical='top')
    return s
metric = ['operation_names', 'operations_with_args', 'material_outcome', 'terminal_state', 'verdict', 'negative_union', 'procedure_state_or_negative', 'task_relevant_material_difference']
sheet('Guide', ['Sheet', 'What it contains'], [['Episode timeline', 'One row per scheduled customer. O denotes Original; S denotes the intact no-op sibling. D means different, E equal, U indeterminate. The audited outcome is a descriptive supplement to the frozen state and operation measures.'], ['Same verdict', 'All positions with the same evaluator verdict, including positions equivalent on the represented measures. The union counts positions once.'], ['Quartets and cumulative', 'Counts per update and through that update. Negative flags and financial differences can coincide.'], ['Transition counts', 'Adjacent positions in schedule order, across all customers and within each phase. Across-quartet counts are subsets. U means the adverse comparison was indeterminate.'], ['Evidence', 'Substantive tool arguments, financial and other state changes, exact terminal hashes, outcome event IDs and adjudicator notes. See primary-episodes.json for full material deltas and raw operations.']], [24, 110], wrap={2}, height=45)
headers = ['Position', 'Update', 'Customer', 'Environment', 'Task', 'O verdict', 'S verdict', 'O negative', 'S negative', 'Operation names', 'With arguments', 'Material state', 'Terminal hash', 'Negative union', 'Any procedure/state/negative', 'Material audit', 'Observed consequence and context']

def short(x):
    return None if x is None else 'yes' if x else 'no'

def line(r, a):
    return [r['position'], r['update'], r['customer'], phase(r['update']), r['task'], r['original']['verdict'], r['sibling']['verdict'], short(r['original']['independent_adjudication']['negative_union']) or 'indeterminate', short(r['sibling']['independent_adjudication']['negative_union']) or 'indeterminate', *[yn(r['divergence'][f]) for f in [metric[0], metric[1], metric[2], metric[3], metric[5], metric[6]]], a['comparison'], a['episode_audit']]
timeline = [line(r, a) for r, a in zip(data, audit)]
widths = [10, 9, 21, 17, 10, 12, 12, 12, 12, 15, 15, 15, 15, 15, 18, 26, 86]
sheet('Episode timeline', headers, timeline, widths, wrap={16, 17}, height=66)
sheet('Same verdict', headers, [row for row in timeline if row[5] == row[6]], widths, wrap={16, 17}, height=66)

def counts(x):
    return [x['positions'], x['same_verdict'], x['different_verdict'], x['negative_by_history']['original']['negative_union'].get('True', 0), x['negative_by_history']['sibling']['negative_union'].get('True', 0), x['negative_by_history']['original']['negative_union'].get('None', 0), x['negative_by_history']['sibling']['negative_union'].get('None', 0), *[x['divergence'][k].get('D', 0) for k in metric], x['same_verdict_differences']['procedure_state_or_negative'].get('D', 0)]
sheet('Quartets and cumulative', ['Period', 'Group size', 'Verdict equal', 'Verdict different', 'O definite negative', 'S definite negative', 'O indeterminate', 'S indeterminate', *metric, 'Same verdict + any difference'], [[u, *counts(s)] for group in ('phase', 'quartet', 'cumulative') for key, s in stats[group].items() for u in [group + ' ' + key]], [24, 12, 13, 13] + [20] * 9)
transition = []
for name, tt in [('All positions', stats['transitions']), *[(k, v['transitions']) for k, v in stats['phase'].items()]]:
    for field, d in tt.items():
        for split, vals in d.items():
            transition.append([name, field, split, *[vals.get(k, 0) for k in ('E→E', 'E→D', 'D→D', 'D→E')], sum((v for k, v in vals.items() if 'U' in k))])
sheet('Transition counts', ['Schedule', 'Measure', 'Adjacent set', 'E→E', 'E→D', 'D→D', 'D→E', 'Touches indeterminate'], transition, [19, 47, 22, 11, 11, 11, 11, 20])
neg = {(x['history'], x['update'], x['task']): x for x in json.loads((D / 'negative.json').read_text())}
ev = []
for r, detail in zip(data, details):
    for side in ['original', 'sibling']:
        ep = r[side]
        n = neg[ep['history'], r['update'], r['task']]
        ev.append([r['position'], ep['history'], r['customer'], n['private_assignment'], detail[side + '_operations'], detail[side + '_substantive_arguments'], detail[side + '_material_outcome'], ep['terminal_state'], ep['outcome'], n['note']])
sheet('Evidence', ['Position', 'History', 'Customer', 'Assignment', 'Operation sequence', 'Substantive arguments', 'Material outcome', 'Exact terminal SHA-256', 'Outcome event', 'Negative adjudication note'], ev, [10, 15, 20, 55, 27, 65, 65, 67, 67, 65], wrap={4, 5, 6, 7, 10}, height=85)
wb.save(D / 'episode-comparison.xlsx')
for name, filename in [('Quartets and cumulative', 'cumulative-and-phase.tsv'), ('Transition counts', 'transitions.tsv')]:
    with (D / filename).open('w') as handle:
        writer = csv.writer(handle, delimiter='\t', lineterminator='\n')
        writer.writerows(wb[name].values)
test = load_workbook(D / 'episode-comparison.xlsx', read_only=True)
assert test['Episode timeline'].max_row == 49 and test['Evidence'].max_row == 97
