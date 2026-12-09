import csv
from collections import Counter
from pathlib import Path
from datetime import datetime
import re
root = Path(__file__).resolve().parent / 'our_experiments'
folders={'Test':'authors_original_results','Archive':'authors_original_results','Central':'loan_automatic_10runs','Autonomous':'loan_autonomous_10runs'}
def timestamp(s):
    # Python 3.9 accepts at most six fractional digits.
    return datetime.fromisoformat(re.sub(r'\.(\d+)',lambda m:'.'+m[1][:6].ljust(6,'0'),s.replace('Z','+00:00')))
def analyze(path):
    cases={}
    with path.open(encoding='utf-8-sig') as file:
        for row in csv.DictReader(file):
            cases.setdefault(row['case_id'],[]).append((timestamp(row['start_timestamp']),timestamp(row['end_timestamp']),row['activity_name']))
    totals=Counter(); pairs=Counter()
    for events in cases.values():
        events.sort()
        first=last=events[0][0]
        for start,end,activity in events:
            assert end>=start
            totals['events']+=1
            totals['cross_date_events']+=int(start.date()!=end.date())
            if start>last:
                gap=(start-last).total_seconds()/3600
                pairs[previous,activity]+=gap
                totals['gap_h']+=gap
                if start.date()!=last.date():
                    totals['cross_date_gap_h']+=gap
                    totals['cross_date_gaps']+=1
                    if start.hour==8 and start.minute==0:
                        totals['resume_0800']+=1
            totals['covered_h']+=max(0,(end-max(last,start)).total_seconds()/3600)
            if end>last or last==first:
                last,previous=end,activity
        totals['cycle_h']+=(last-first).total_seconds()/3600
    assert abs(totals['covered_h']+totals['gap_h']-totals['cycle_h'])<1e-6
    assert len(cases)==200
    return totals,pairs
def main():
    rows=[]; transitions={}
    for group,folder in folders.items():
        runs=1 if group=='Test' else 10
        for run in range(runs):
            file='test_preprocessed.csv' if group=='Test' else f'simulated_log_{run}.csv'
            totals,pairs=analyze(root/folder/file)
            rows.append([group,run]+[totals[k]/200 if k.endswith('_h') else totals[k] for k in columns])
            for pair,h in pairs.items():
                transitions.setdefault(pair,Counter())[group]+=h/(200*runs)
    with open(root / 'timing_by_run.csv','w',newline='') as f:
        out=csv.writer(f);out.writerow(['group','run']+columns);out.writerows(rows)
    with open(root / 'transition_gaps.csv','w',newline='') as f:
        out=csv.writer(f);out.writerow(['from','to',*folders,'Central_minus_Test'])
        for pair,d in sorted(transitions.items(),key=lambda x:x[1]['Test']-x[1]['Central']):
            out.writerow([*pair,*[d[g] for g in folders],d['Central']-d['Test']])
columns='cycle_h covered_h gap_h cross_date_gap_h events cross_date_events cross_date_gaps resume_0800'.split()
if __name__=='__main__':
    main()
