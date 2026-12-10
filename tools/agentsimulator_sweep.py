#!/usr/bin/env python3
"""AgentSimulator Configuration Sweep v1.0.

Searches the *supported* architecture/delay configurations across four verified
February-2025 code combinations plus the documented December-2024 baseline.

Usage (requires agentsimulator_lab.py in the same folder and its Python venv):

  python agentsimulator_sweep.py --dry-run
  python agentsimulator_sweep.py --screen-batches 2 --screen-runs 10 \
      --confirm-batches 5 --confirm-runs 10 --top 4
  python agentsimulator_sweep.py --resume ~/Desktop/AgentSimulator-Sweep-YYYYMMDD-HHMMSS

One batch executes one *fresh* isolated simulator process that generates a set
of stochastic logs, then validates and evaluates every generated log. The
experiment never changes any files in the original project directories.

WARNING: This is a reproducibility / descriptive similarity search, not proof
of the authors' original runtime settings or a new model's predictive quality.
Searching against the held-out test log can overfit that dataset; confirmation
with new random realizations only assesses Monte Carlo stability.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

try:
    import agentsimulator_lab as lab
except ImportError as exc:
    raise SystemExit(
        'Missing agentsimulator_lab.py. Place agentsimulator_sweep.py beside your '
        'working agentsimulator_lab.py, and use the AgentSimulator .venv/bin/python.'
    ) from exc

VERSION = '1.0.0'
BASED = ('current', 'hybrid', 'hybrid_raw', 'new_raw')
SETTINGS = ('central_no_delay', 'central_with_delay', 'autonomous_no_delay',
            'autonomous_with_delay', 'automatic')
HIST_SETTINGS = ('central_no_delay', 'automatic')
METRICS = tuple(lab.METRICS)


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def atomic_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(data, indent=2, default=str) + '\n')
    os.replace(temp, path)


def read_json(path):
    return json.loads(path.read_text())


def validate_choices(csv_text, allowed, label):
    chosen = [s.strip() for s in csv_text.split(',') if s.strip()]
    if not chosen or len(set(chosen)) != len(chosen) or any(c not in allowed for c in chosen):
        raise ValueError(f'Invalid {label}; allowed: {", ".join(allowed)}')
    return chosen


def make_candidates(variants, settings):
    out = []
    for variant in variants:
        valid = HIST_SETTINGS if variant == 'historical' else SETTINGS
        for setting in settings:
            if setting in valid:
                out.append({'id': f'{variant}__{setting}',
                            'variant': variant, 'setting': setting})
    if not out:
        raise ValueError('Selected variants and settings have no compatible combinations.')
    return out


def safe_python(path):
    # Do NOT resolve symlinks: .venv/bin/python must keep its virtualenv prefix.
    return str(path.expanduser().absolute())


def make_command(python, setting, historical, count):
    command = [str(python), '-u', 'simulate.py',
               '--log_path', 'raw_data/LoanApp.csv.gz',
               '--case_id', 'case_id', '--activity_name', 'activity',
               '--resource_name', 'resource', '--end_timestamp', 'end_time',
               '--start_timestamp', 'start_time', '--num_simulations', str(count)]
    if historical:
        # The Dec 2024 CLI uses type=bool and its repaired manual branch is
        # documented to work for central/no-delays ONLY. Do not silently run
        # unsupported historical settings.
        if setting == 'central_no_delay':
            command.extend(['--central_orchestration', 'True'])
        elif setting != 'automatic':
            raise ValueError(f'Unsupported historical configuration: {setting}')
    else:
        if setting == 'automatic':
            command.append('--determine_automatically')
        else:
            if setting.startswith('central_'):
                command.append('--central_orchestration')
            if setting.endswith('with_delay'):
                command.append('--extr_delays')
    return command


def expected_log_dir(setting):
    if setting == 'automatic':
        return 'main_results'
    if setting.startswith('central_'):
        return 'orchestrated'
    return 'autonomous'


def source_manifest(vmap, variants):
    return {name: lab.source_fingerprints(vmap[name]) for name in variants}


def setup_workspace(workspace, candidate, vmap, canonical_input):
    variant = candidate['variant']
    src = vmap[variant].source
    lab.copy_code_only(src, workspace, canonical_input)
    if variant == 'new_raw':
        original = (vmap['current'].source / 'source/discovery.py').read_text()
        raw = (vmap['hybrid_raw'].source / 'source/discovery.py').read_text()
        if lab.strip_duration_function(original) != lab.strip_duration_function(raw):
            raise RuntimeError('Refusing to build new_raw: unexpected discovery.py differences')
        (workspace / 'source/discovery.py').write_text(raw)
    if variant == 'historical':
        patched = (workspace / 'source/discovery.py').read_text()
        if 'discover_delays = False' not in patched or \
           'central_orchestration = central_orchestration_parameter' not in patched:
            raise RuntimeError('Historical checkout is missing the documented 3-line manual fix')
    if variant in BASED:
        if lab.sha256(workspace / 'simulate.py') != \
           lab.sha256(vmap['current'].source / 'simulate.py'):
            raise RuntimeError('2025-based simulate.py differs unexpectedly; refusing comparison')


def authors_reference(canonical_test, archived_dir, ev):
    archived = lab.simulation_logs(archived_dir)
    if not archived:
        raise FileNotFoundError(f'No archived authors simulated logs found at {archived_dir}')
    test = ev.load_log(canonical_test)
    authors_test = archived_dir / 'test_preprocessed.csv'
    if authors_test.exists() and lab.sha256(authors_test) != lab.sha256(canonical_test):
        raise RuntimeError('Authors archived test CSV differs from the canonical test CSV')
    scores = []
    lengths = []
    for p in archived:
        frame = ev.load_log(p)
        stats, _, _ = lab.diagnostics(frame)
        rows = lab.five_metrics(ev, test, frame)
        scores.append(rows)
        lengths.append(stats)
    frame = pd.DataFrame(scores)
    means = {m: float(frame[m].mean()) for m in METRICS}
    stddevs = {m: float(frame[m].std(ddof=1)) for m in METRICS}
    return {'archived_log_count': len(archived),
            'archived_log_hashes': {p.name: lab.sha256(p) for p in archived},
            'archived_means': means, 'archived_stddevs': stddevs,
            'published': dict(lab.PUBLISHED),
            'archived_mean_case_hours': float(np.mean([d['mean_case_hours'] for d in lengths])),
            'archived_mean_overnight_pct': float(np.mean([d['overnight_pct'] for d in lengths]))}


def comparison_score(means, target):
    # Symmetric, scale-normalized distance: one metric cannot dominate because
    # its units or magnitude are larger than another metric's.
    ratios = [float(means[m]) / float(target[m]) for m in METRICS]
    if any(not np.isfinite(r) or r <= 0 for r in ratios):
        return float('inf')
    return float(np.mean(np.abs(np.log(ratios))))


def mean_abs_pct_error(means, target):
    return 100 * float(np.mean([
        abs(float(means[m]) - float(target[m])) / float(target[m])
        for m in METRICS
    ]))


def candidate_summary(records, candidates, reference, phase, complete_only=True):
    if not records:
        return pd.DataFrame()
    df = pd.DataFrame(records)
    summaries = []
    chosen = {c['id']: c for c in candidates}
    for case_id, group in df[df.phase == phase].groupby('candidate'):
        c = chosen.get(case_id)
        if c is None:
            continue
        means = {m: float(group[m].mean()) for m in METRICS}
        row = {'candidate': case_id, 'variant': c['variant'], 'setting': c['setting'],
               'phase': phase, 'batches': int(group['batch'].nunique()),
               'runs': len(group),
               'mean_case_hours': float(group['mean_case_hours'].mean()),
               'overnight_pct': float(group['overnight_pct'].mean()),
               'negative_duration_events': int(group['negative_activity_durations'].sum()),
               'mean_events': float(group['events'].mean()),
               'score_archived': comparison_score(means, reference['archived_means']),
               'score_published': comparison_score(means, reference['published']),
               'abs_pct_error_archived': mean_abs_pct_error(means, reference['archived_means']),
               'abs_pct_error_published': mean_abs_pct_error(means, reference['published']),
               'mean_case_hours_minus_archived': float(group['mean_case_hours'].mean()
                         - reference['archived_mean_case_hours'])}
        row.update(means)
        summaries.append(row)
    if not summaries:
        return pd.DataFrame()
    result = pd.DataFrame(summaries).sort_values(
        ['score_archived', 'score_published', 'candidate']).reset_index(drop=True)
    result.insert(0, 'rank', np.arange(1, len(result) + 1))
    return result


def collect_records(root):
    records = []
    for path in sorted((root / 'batch_results').glob('*/*/*.json')):
        payload = read_json(path)
        if payload.get('status') == 'success':
            records.extend(payload['rows'])
    return records


def summarize(root, candidates, reference, options):
    records = collect_records(root)
    if records:
        pd.DataFrame(records).to_csv(root / 'per_run_metrics.csv', index=False)
    for phase in ('screen', 'confirm'):
        ranked = candidate_summary(records, candidates, reference, phase)
        if not ranked.empty:
            ranked.to_csv(root / f'{phase}_rankings.csv', index=False)
    return records


def batch_result_path(root, phase, cid, batch):
    return root / 'batch_results' / phase / cid / f'batch_{batch:03d}.json'


def next_workspace(root, phase, cid, batch):
    base = root / 'workspaces' / phase / cid / f'batch_{batch:03d}'
    if not base.exists():
        return base
    n = 1
    while True:
        candidate = root / 'workspaces' / phase / cid / f'batch_{batch:03d}_retry{n:02d}'
        if not candidate.exists():
            return candidate
        n += 1


def execute_batch(root, phase, c, batch, runs, opts, vmap, canonical_input,
                  canonical_test, ev, test):
    result_path = batch_result_path(root, phase, c['id'], batch)
    if result_path.exists():
        entry = read_json(result_path)
        if entry.get('status') == 'success' and len(entry.get('rows', [])) == runs:
            print(f'[SKIP] {phase} {c["id"]} batch={batch} already completed', flush=True)
            return True
        raise RuntimeError(f'Unexpected/incomplete existing result: {result_path}')
    workspace = next_workspace(root, phase, c['id'], batch)
    console = root / 'console' / phase / c['id'] / f'{workspace.name}.log'
    console.parent.mkdir(parents=True, exist_ok=True)
    cmd = make_command(opts['python'], c['setting'], c['variant'] == 'historical', runs)
    started = time.monotonic()
    print(f'\n[RUN] {phase} {c["id"]} | batch {batch + 1} | {runs} runs', flush=True)
    try:
        setup_workspace(workspace, c, vmap, canonical_input)
        env = os.environ.copy()
        env['PYTHONHASHSEED'] = '0'  # Only stabilizes hashing, NOT numpy/random.
        with console.open('w') as stream:
            stream.write('COMMAND: ' + ' '.join(cmd) + '\n')
            stream.write('PYTHONHASHSEED=0 (NOT a complete random seed)\n\n')
            stream.flush()
            completed = subprocess.run(
                cmd, cwd=workspace, stdout=stream, stderr=subprocess.STDOUT,
                env=env, timeout=opts['timeout_minutes'] * 60 if opts['timeout_minutes'] else None)
        if completed.returncode != 0:
            raise RuntimeError(f'Simulator exit status {completed.returncode}; see {console}')
        output = workspace / 'simulated_data' / 'LoanApp.csv' / expected_log_dir(c['setting'])
        found = lab.simulation_logs(output)
        if len(found) != runs:
            raise RuntimeError(f'Found {len(found)} logs in {output}, expected {runs}')
        split = output / 'test_preprocessed.csv'
        if not split.exists() or lab.sha256(split) != lab.sha256(canonical_test):
            raise RuntimeError(f'Test split mismatch or missing in {output}')
        rows = []
        for i, file in enumerate(found):
            # CSV names must be contiguous and freshly generated by this batch.
            if file.name != f'simulated_log_{i}.csv':
                raise RuntimeError(f'Unexpected generated log name: {file.name}')
            frame = ev.load_log(file)
            metrics = lab.five_metrics(ev, test, frame)
            stats, _, _ = lab.diagnostics(frame)
            if stats['cases'] != 200 or stats['invalid_timestamp_rows'] != 0:
                raise RuntimeError(f'Integrity failure in {file}: {stats}')
            if stats['negative_activity_durations'] != 0:
                raise RuntimeError(f'Negative activity durations in {file}: {stats}')
            rows.append({'candidate': c['id'], 'variant': c['variant'],
                         'setting': c['setting'], 'phase': phase,
                         'batch': batch, 'run': i, **metrics,
                         'overnight_pct': stats['overnight_pct'],
                         'mean_case_hours': stats['mean_case_hours'],
                         'negative_activity_durations': stats['negative_activity_durations'],
                         'events': stats['events'], 'cases': stats['cases'],
                         'csv_sha256': lab.sha256(file)})
        payload = {'status': 'success', 'candidate': c, 'phase': phase,
                   'batch': batch, 'runs': runs, 'created_utc': utc_now(),
                   'elapsed_seconds': round(time.monotonic() - started, 2),
                   'workspace': str(workspace), 'console': str(console),
                   'command': cmd, 'test_sha256': lab.sha256(split),
                   'source_hashes': lab.source_fingerprints(
                       lab.Variant(c['id'], workspace, None)),
                   'rows': rows}
        atomic_json(result_path, payload)
        m = {key: float(np.mean([r[key] for r in rows])) for key in METRICS}
        print(f'[OK] {c["id"]}: CTDD={m["CTDD"]:.4f}, '
              f'overnight={np.mean([r["overnight_pct"] for r in rows]):.2f}%, '
              f'elapsed={payload["elapsed_seconds"]:.1f}s', flush=True)
        return True
    except Exception as exc:
        elapsed = time.monotonic() - started
        errfile = root / 'failures' / phase / c['id'] / f'{workspace.name}.json'
        atomic_json(errfile, {'created_utc': utc_now(), 'phase': phase,
                              'candidate': c, 'batch': batch, 'workspace': str(workspace),
                              'console': str(console), 'error': f'{type(exc).__name__}: {exc}',
                              'traceback': traceback.format_exc(),
                              'elapsed_seconds': round(elapsed, 2)})
        print(f'[ERROR] {c["id"]}, batch {batch}: {type(exc).__name__}: {exc}',
              file=sys.stderr, flush=True)
        return False


def bootstrap_score_interval(df, target, rng, samples=1500):
    if df is None or len(df) < 2:
        return (None, None)
    values = df[list(METRICS)].to_numpy(float)
    indices = rng.integers(0, len(values), size=(samples, len(values)))
    scores = []
    for resampled in values[indices]:
        means = {m: float(x) for m, x in zip(METRICS, resampled.mean(axis=0))}
        scores.append(comparison_score(means, target))
    return tuple(float(x) for x in np.quantile(scores, [.025, .975]))


def write_report(root, manifest, reference, candidates):
    rows = collect_records(root)
    df = pd.DataFrame(rows)
    lines = [
        '# AgentSimulator systematic configuration search', '',
        f'Generated: {utc_now()}', '',
        f'Original input SHA-256: `{manifest["canonical_input_sha256"]}`',
        f'Test CSV SHA-256: `{manifest["canonical_test_sha256"]}`', '',
        f'Authors archived runs: **{reference["archived_log_count"]}**.',
        'Primary objective: minimize the average absolute **log ratio** of the '
        'five mean metrics to the authors\' archived mean metrics. This treats '
        'NGD, AEDD, CEDD, REDD, and CTDD symmetrically despite different units.',
        'Published table results are a separate secondary target; both scores '
        'are recorded. Lower scores mean closer numerical matches.', '',
        '## Targets', '',
        '| Metric | Authors archived | Paper table |',
        '| --- | ---: | ---: |',
    ]
    for m in METRICS:
        lines.append(f'| {m} | {reference["archived_means"][m]:.4f} | '
                     f'{reference["published"][m]:.4f} |')
    lines += ['', '## Screen ranking', '']
    screen = candidate_summary(rows, candidates, reference, 'screen')
    confirm = candidate_summary(rows, candidates, reference, 'confirm')
    for phase, table in [('screen', screen), ('confirm', confirm)]:
        if phase == 'confirm':
            lines += ['', '## Independent confirmation ranking', '']
        if table.empty:
            lines.append('No completed results yet.')
            continue
        lines += ['| Rank | Variant | Setting | Runs | Score vs authors | '
                  'Avg. absolute % difference | CTDD | Overnight % |',
                  '| ---: | --- | --- | ---: | ---: | ---: | ---: | ---: |']
        for _, r in table.iterrows():
            lines.append(f'| {int(r["rank"])} | {r["variant"]} | {r["setting"]} | '
                         f'{int(r["runs"])} | {r["score_archived"]:.4f} | '
                         f'{r["abs_pct_error_archived"]:.1f}% | '
                         f'{r["CTDD"]:.4f} | {r["overnight_pct"]:.2f} |')
        if phase == 'confirm':
            rng = np.random.default_rng(20261210)
            intervals = []
            for _, r in table.iterrows():
                part = df[(df.phase == 'confirm') & (df.candidate == r['candidate'])]
                lo, hi = bootstrap_score_interval(part, reference['archived_means'], rng)
                intervals.append({'candidate': r['candidate'], 'score_archived': r['score_archived'],
                                  'boot_ci95_low': lo, 'boot_ci95_high': hi,
                                  'confirm_runs': len(part)})
            pd.DataFrame(intervals).to_csv(root / 'confirm_score_uncertainty.csv', index=False)
            lines += ['', 'The file `confirm_score_uncertainty.csv` contains exploratory '
                      'bootstrap intervals for the composite score. These intervals '
                      'describe run-to-run uncertainty, not uncertainty in the '
                      'historical publication or causal effects.']
    lines += ['', '## Reproducibility and interpretation', '',
        '- Each batch runs in a newly copied **isolated workspace**. Existing '
        'projects and simulation CSV files are never modified.',
        '- The 2025-based variants cover new/old resource scheduler × adjusted/'
        'raw duration calculation × central/autonomous × delays on/off, plus '
        'the simulator\'s automatic-selection mode.',
        '- The 2024 historical implementation is included only for **central '
        'orchestration without delays** and **automatic selection** because its '
        'manual configuration branch and `type=bool` flags do not safely support '
        'the other combinations without additional code changes.',
        '- Simulation batches use a constant Python hash seed, but NumPy/other '
        'random seeds are **not fixed or paired**. Different batches redo '
        'discovery and generate new stochastic replications; runs inside a batch '
        'share that batch\'s fitted model.',
        '- The top candidates are selected on the same Loan Application test '
        'log used for metric evaluation. Confirmation with more simulation '
        'runs assesses stochastic stability **but does not create an independent '
        'held-out test dataset**.',
        '- A close match to the paper or archived means does **not** prove the '
        'authors used that exact version or configuration. Many settings may '
        'produce similar mean distances, and the original software environment '
        'may differ.',
        '- Comparisons are deliberately based on all five metrics instead of '
        'choosing the single most favorable CTDD run.',
        '- Inspect the `failures` directory and batch console logs for errors; '
        'failed batches are excluded from rankings and can be retried with '
        '`--resume`.',
        '- The synthetic calendar-boundary probe failures from the earlier lab '
        'are a separate correctness analysis. This search does not treat them '
        'as an optimization target.', '',
        '## Generated artifacts', '',
        '- `screen_rankings.csv`, `confirm_rankings.csv`',
        '- `per_run_metrics.csv` and `confirm_score_uncertainty.csv`',
        '- `batch_results/` with exact source and generated-log hashes',
        '- `console/`, `workspaces/`, `failures/`',
        '- `manifest.json`, `reference.json`, `selected_for_confirmation.json`', '',
    ]
    (root / 'SEARCH_REPORT.md').write_text('\n'.join(lines) + '\n')


def validate_references(root, manifest, desktop):
    main = desktop / 'AgentSimulator-main'
    canonical_input = main / 'raw_data/LoanApp.csv.gz'
    canonical_test = main / 'our_experiments/loan_automatic_10runs/test_preprocessed.csv'
    for file, key in [(canonical_input, 'canonical_input_sha256'),
                      (canonical_test, 'canonical_test_sha256')]:
        if not file.is_file() or lab.sha256(file) != manifest[key]:
            raise RuntimeError(f'Input file changed or is missing: {file}')
    vmap = lab.variants(desktop)
    for name, original in manifest['source_files'].items():
        current = lab.source_fingerprints(vmap[name])
        for key in ('simulate.py', 'source/discovery.py', 'source/agents/resource.py'):
            if current.get(key) != original.get(key):
                raise RuntimeError(f'Source file changed since experiment creation: {name}/{key}')
    return vmap, canonical_input, canonical_test


def build_parser():
    p = argparse.ArgumentParser(
        description='Sweep valid AgentSimulator configurations, then confirm top candidates',
        formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    p.add_argument('--desktop', type=Path, default=Path.home() / 'Desktop')
    p.add_argument('--python', type=Path, default=None,
                   help='Virtualenv interpreter; do not resolve its symlink')
    p.add_argument('--variants', default='current,hybrid,hybrid_raw,new_raw,historical',
                   help='Comma-separated variants to include')
    p.add_argument('--settings', default=','.join(SETTINGS),
                   help='Comma-separated valid orchestration/delay settings')
    p.add_argument('--screen-batches', type=int, default=2,
                   help='Fresh simulator processes per candidate in screening')
    p.add_argument('--screen-runs', type=int, default=10,
                   help='Simulated logs produced per screening batch')
    p.add_argument('--confirm-batches', type=int, default=5,
                   help='Fresh simulator processes per finalist')
    p.add_argument('--confirm-runs', type=int, default=10,
                   help='Simulated logs per confirmation batch')
    p.add_argument('--top', type=int, default=4,
                   help='Number of best screen candidates to confirm; historical central baseline also included')
    p.add_argument('--timeout-minutes', type=int, default=0,
                   help='Per-batch timeout, zero for none')
    p.add_argument('--output', type=Path, default=None,
                   help='New output directory; existing directories are never overwritten')
    p.add_argument('--resume', type=Path, default=None,
                   help='Resume an interrupted experiment, skipping already completed batches')
    p.add_argument('--dry-run', action='store_true',
                   help='Display the candidate matrix without running simulations')
    p.add_argument('--no-confirm', action='store_true',
                   help='Run screening only; use --resume OUTPUT --confirm-now later')
    p.add_argument('--confirm-now', action='store_true',
                   help='With --resume, perform confirmation after a prior --no-confirm screen')
    return p


def main():
    args = build_parser().parse_args()
    desktop = args.desktop.expanduser().absolute()
    chosen_variants = validate_choices(args.variants, list(BASED) + ['historical'], '--variants')
    chosen_settings = validate_choices(args.settings, SETTINGS, '--settings')
    if any(getattr(args, name) <= 0 for name in ('screen_batches', 'screen_runs',
                                                  'confirm_batches', 'confirm_runs', 'top')):
        raise SystemExit('All counts must be positive integers.')
    if args.resume and args.output:
        raise SystemExit('Use --resume OR --output, not both.')
    if args.confirm_now and not args.resume:
        raise SystemExit('--confirm-now requires --resume OUTPUT_FOLDER')

    if args.resume:
        root = args.resume.expanduser().absolute()
        manifest = read_json(root / 'manifest.json')
        opts = dict(manifest['options'])
        if args.confirm_now:
            opts['no_confirm'] = False
        desktop = Path(manifest['desktop'])
        candidates = manifest['candidates']
        reference = read_json(root / 'reference.json')
        print(f'[RESUME] {root}')
    else:
        if not args.python:
            args.python = desktop / 'AgentSimulator-main/.venv/bin/python'
        interpreter = safe_python(args.python)
        if not Path(interpreter).is_file():
            raise SystemExit(f'Virtualenv interpreter not found: {interpreter}')
        vmap = lab.variants(desktop)
        names_to_verify = [c for c in chosen_variants if c in BASED]
        if names_to_verify:
            # The original harness already verifies every 2025 factorial input.
            lab.verify_factorial_sources(vmap)
        candidates = make_candidates(chosen_variants, chosen_settings)
        if args.dry_run:
            print(f'\nAgentSimulator Sweep | {len(candidates)} candidate configurations')
            for c in candidates:
                print(f'  {c["id"]}')
            print(f'\nScreen: {args.screen_batches} batches x {args.screen_runs} runs '
                  f'per candidate = {len(candidates)*args.screen_batches*args.screen_runs} logs')
            print(f'Confirmation: up to {args.top+1} candidates x '
                  f'{args.confirm_batches} x {args.confirm_runs} logs')
            print('No simulations have been started.')
            return
        opts = {'python': interpreter, 'screen_batches': args.screen_batches,
                'screen_runs': args.screen_runs, 'confirm_batches': args.confirm_batches,
                'confirm_runs': args.confirm_runs, 'top': args.top,
                'timeout_minutes': args.timeout_minutes, 'no_confirm': args.no_confirm}
        main_project = desktop / 'AgentSimulator-main'
        canonical_input = main_project / 'raw_data/LoanApp.csv.gz'
        canonical_test = main_project / 'our_experiments/loan_automatic_10runs/test_preprocessed.csv'
        if not canonical_input.is_file() or not canonical_test.is_file():
            raise SystemExit('Missing raw input or canonical test log in AgentSimulator-main')
        source_files = source_manifest(vmap, chosen_variants)
        stamp = datetime.now().strftime('%Y%m%d-%H%M%S')
        root = args.output.expanduser().absolute() if args.output else \
               desktop / f'AgentSimulator-Sweep-{stamp}'
        if root.exists():
            raise SystemExit(f'Output already exists; refusing to overwrite: {root}')
        root.mkdir(parents=True)
        manifest = {'version': VERSION, 'created_utc': utc_now(),
                    'desktop': str(desktop), 'options': opts,
                    'candidates': candidates, 'source_files': source_files,
                    'canonical_input_sha256': lab.sha256(canonical_input),
                    'canonical_test_sha256': lab.sha256(canonical_test),
                    'warning': 'Monte Carlo matching does not identify authors\' exact historical setup'}
        atomic_json(root / 'manifest.json', manifest)
        print(f'\nAgentSimulator Sweep | output: {root}', flush=True)
        print(f'Candidates: {len(candidates)} | screen batches: '
              f'{opts["screen_batches"]} x {opts["screen_runs"]}, '
              f'confirm batches: {opts["confirm_batches"]} x '
              f'{opts["confirm_runs"]}', flush=True)
        ev = lab.load_evaluator(main_project / 'evaluate_loan.py')
        reference = authors_reference(canonical_test,
                  main_project / 'our_experiments/authors_original_results', ev)
        atomic_json(root / 'reference.json', reference)
    vmap, canonical_input, canonical_test = validate_references(root, manifest, desktop)
    if not Path(opts['python']).is_file():
        raise RuntimeError(f'Virtualenv interpreter missing: {opts["python"]}')
    if sys.executable != opts['python']:
        print(f'[INFO] Simulator uses {opts["python"]}; analysis uses {sys.executable}')
    ev = lab.load_evaluator(desktop / 'AgentSimulator-main/evaluate_loan.py')
    test = ev.load_log(canonical_test)

    print('\n=== SEARCH TARGET: AUTHORS\' ARCHIVED MEAN METRICS ===')
    for m in METRICS:
        print(f'{m}: {reference["archived_means"][m]:.4f} '
              f'(paper: {reference["published"][m]:.4f})')

    failed = 0
    for ci, c in enumerate(candidates, 1):
        print(f'\n=== SCREEN {ci}/{len(candidates)}: {c["id"]} ===', flush=True)
        for batch in range(opts['screen_batches']):
            ok = execute_batch(root, 'screen', c, batch, opts['screen_runs'], opts,
                               vmap, canonical_input, canonical_test, ev, test)
            if not ok:
                failed += 1
            summarize(root, candidates, reference, opts)
            write_report(root, manifest, reference, candidates)

    records = collect_records(root)
    screen = candidate_summary(records, candidates, reference, 'screen')
    if screen.empty:
        raise SystemExit(f'No completed screening candidates. See {root / "failures"}')
    eligible = screen[screen.batches >= opts['screen_batches']].copy()
    if eligible.empty:
        raise SystemExit('No candidate completed the required screening batches.')
    print('\n=== COMPLETED SCREENING RANKING ===')
    print(eligible[['candidate', 'runs', 'score_archived', 'abs_pct_error_archived',
                    'CTDD', 'overnight_pct']].head(20).to_string(index=False,
                    float_format=lambda x: f'{x:.4f}'), flush=True)

    selected_path = root / 'selected_for_confirmation.json'
    if selected_path.exists():
        finalists = read_json(selected_path)['finalists']
    else:
        finalists = list(eligible.head(opts['top']).candidate)
        # Always include the historical central/no-delay reference when offered.
        baseline = 'historical__central_no_delay'
        if baseline in set(eligible.candidate) and baseline not in finalists:
            finalists.append(baseline)
        atomic_json(selected_path, {'selected_utc': utc_now(),
                                    'ranked_by': 'mean absolute log ratio to authors archived metrics',
                                    'finalists': finalists})

    print(f'\nFinalists: {", ".join(finalists)}')
    if not opts['no_confirm']:
        cmap = {c['id']: c for c in candidates}
        for ci, cid in enumerate(finalists, 1):
            c = cmap[cid]
            print(f'\n=== CONFIRM {ci}/{len(finalists)}: {cid} ===', flush=True)
            for batch in range(opts['confirm_batches']):
                ok = execute_batch(root, 'confirm', c, batch, opts['confirm_runs'],
                                   opts, vmap, canonical_input, canonical_test, ev, test)
                if not ok:
                    failed += 1
                summarize(root, candidates, reference, opts)
                write_report(root, manifest, reference, candidates)

    records = summarize(root, candidates, reference, opts)
    write_report(root, manifest, reference, candidates)
    confirm = candidate_summary(records, candidates, reference, 'confirm')
    if not confirm.empty:
        print('\n=== CONFIRMATION: CLOSEST TO AUTHORS ACROSS ALL FIVE METRICS ===')
        print(confirm[['candidate', 'runs', 'score_archived', 'abs_pct_error_archived',
                       'NGD', 'AEDD', 'CEDD', 'REDD', 'CTDD', 'overnight_pct']]
              .to_string(index=False, float_format=lambda x: f'{x:.4f}'), flush=True)
    print(f'\nREPORT: {root / "SEARCH_REPORT.md"}')
    print(f'CHECKPOINT: {root / "manifest.json"}')
    if failed:
        print(f'WARNING: {failed} batch attempts failed; see {root / "failures"}. '
              'You may rerun with --resume.', file=sys.stderr)


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('\nInterrupted. Resume with: python agentsimulator_sweep.py --resume <output-folder>',
              file=sys.stderr)
        sys.exit(130)
