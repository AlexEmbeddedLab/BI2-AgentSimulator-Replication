#!/usr/bin/env python3
"""Recalculate the Loan Application replication results from saved CSV logs.

Run from the AgentSimulator project root using the Python 3.9 .venv:
    python evaluate_loan.py

Uses the same five log_distance_measures settings as the group's original
per-run evaluations. Does NOT run the simulator or modify event logs.
"""
from pathlib import Path
import hashlib
import pandas as pd
from log_distance_measures.config import EventLogIDs, AbsoluteTimestampType, discretize_to_hour
from log_distance_measures.n_gram_distribution import n_gram_distribution_distance
from log_distance_measures.absolute_event_distribution import absolute_event_distribution_distance
from log_distance_measures.circadian_event_distribution import circadian_event_distribution_distance
from log_distance_measures.relative_event_distribution import relative_event_distribution_distance
from log_distance_measures.cycle_time_distribution import cycle_time_distribution_distance

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'our_experiments'
FOLDERS = {
    'Central': OUT / 'loan_automatic_10runs',
    'Autonomous': OUT / 'loan_autonomous_10runs',
}
COLS = ['NGD', 'AEDD', 'CEDD', 'REDD', 'CTDD']
IDS = EventLogIDs(
    case='case_id', activity='activity', start_time='start_time',
    end_time='end_time', resource='resource',
)


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def load_log(path):
    frame = pd.read_csv(path)
    frame = frame.rename(columns={
        'activity_name': 'activity',
        'start_timestamp': 'start_time',
        'end_timestamp': 'end_time',
    })
    for col in ('start_time', 'end_time'):
        frame[col] = pd.to_datetime(frame[col], utc=True, format='mixed')
    return frame


def evaluate(folder):
    test = load_log(folder / 'test_preprocessed.csv')
    results = []
    for index in range(10):
        sim = load_log(folder / f'simulated_log_{index}.csv')
        results.append({
            'Run': index,
            'Events': len(sim),
            'Cases': sim['case_id'].nunique(),
            'NGD': n_gram_distribution_distance(test, IDS, sim, IDS, n=3),
            'AEDD': absolute_event_distribution_distance(
                test, IDS, sim, IDS,
                discretize_type=AbsoluteTimestampType.BOTH,
                discretize_event=discretize_to_hour,
            ),
            'CEDD': circadian_event_distribution_distance(
                test, IDS, sim, IDS,
                discretize_type=AbsoluteTimestampType.BOTH,
            ),
            'REDD': relative_event_distribution_distance(
                test, IDS, sim, IDS,
                discretize_type=AbsoluteTimestampType.BOTH,
                discretize_event=discretize_to_hour,
            ),
            'CTDD': cycle_time_distribution_distance(
                test, IDS, sim, IDS, bin_size=pd.Timedelta(hours=1),
            ),
        })
        print(f'  Evaluated {folder.name}, run {index + 1}/10')
    detail = pd.DataFrame(results)
    summary = pd.DataFrame({
        'Mean': detail[COLS].mean(),
        'StdDev': detail[COLS].std(ddof=1),
        'Min': detail[COLS].min(),
        'Max': detail[COLS].max(),
    })
    return detail, summary


def main():
    missing = [str(folder) for folder in FOLDERS.values() if not folder.is_dir()]
    if missing:
        raise SystemExit('Missing saved experiment directories: ' + ', '.join(missing))

    hashes = {name: sha256(folder / 'test_preprocessed.csv') for name, folder in FOLDERS.items()}
    print('Test-log SHA256 hashes:')
    for name, value in hashes.items():
        print(f'  {name}: {value}')
    if len(set(hashes.values())) != 1:
        raise SystemExit('ERROR: test CSVs differ; comparison is not like-for-like.')

    summaries = {}
    for name, folder in FOLDERS.items():
        details, summary = evaluate(folder)
        prefix = 'loan_10runs' if name == 'Central' else 'loan_autonomous'
        details.to_csv(OUT / f'{prefix}_metrics.csv', index=False)
        summary.to_csv(OUT / f'{prefix}_summary.csv')
        summaries[name] = summary
        print(f'\n{name} metric summary:')
        print(summary.to_string(float_format=lambda n: f'{n:.4f}'))

    comparison = pd.DataFrame({
        'Central': summaries['Central'].loc[COLS, 'Mean'],
        'Autonomous': summaries['Autonomous'].loc[COLS, 'Mean'],
    })
    comparison['Difference (Auto - Central)'] = comparison['Autonomous'] - comparison['Central']
    comparison.to_csv(OUT / 'loan_configuration_comparison.csv')
    print('\nFINAL COMPARISON (lower = better):')
    print(comparison.to_string(float_format=lambda n: f'{n:.4f}'))
    print('\nSaved all evaluation CSVs in', OUT)


if __name__ == '__main__':
    main()
