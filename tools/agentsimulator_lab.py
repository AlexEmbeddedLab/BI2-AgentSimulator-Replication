#!/usr/bin/env python3
"""AgentSimulator Replication Lab: isolated multi-variant experiments and diagnostics.

Designed for the Loan Application replication project. Run with the existing
AgentSimulator virtual environment (Python 3.9+ with project dependencies).

Read-only mode (analyzes snapshots of existing logs):
    python agentsimulator_lab.py analyze

Fresh experiments, run only in NEW isolated workspaces:
    python agentsimulator_lab.py run --runs 10

Experimental factor matrix:
  current     : Feb 2025 resource.py + Feb 2025 calendar-adjusted durations
  hybrid      : Dec 2024 resource.py + Feb 2025 calendar-adjusted durations
  hybrid_raw  : Dec 2024 resource.py + raw elapsed-time durations
  new_raw     : Feb 2025 resource.py + raw elapsed-time durations (created by
                swapping ONLY discovery.py from hybrid_raw; AST-verified)
  historical  : Dec 2024 implementation with documented manual-config fix
  authors     : author's saved simulations, never executed by this harness

The four 2025-based variants form a genuine 2x2 component-factorial test,
subject to the other code remaining unchanged and independent stochastic runs.
The complete 2024 version is a separate historical reference.

Output includes: independent CSVs, Markdown report, code/input fingerprints,
console logs, overnight-event diagnostics, case durations, overlap/gap measures,
resource/hour analysis, and bootstrap confidence intervals for mean metrics.
Nothing under the original project directories is modified.
"""

from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

METRICS = ("NGD", "AEDD", "CEDD", "REDD", "CTDD")
PUBLISHED = {"NGD": 0.07, "AEDD": 2.78, "CEDD": 0.21, "REDD": 1.34, "CTDD": 1.49}
NAMES = {
    "current": "Feb2025_new_scheduler_adjusted_duration",
    "historical": "Dec2024_controlled_original",
    "hybrid": "Feb2025_old_scheduler_adjusted_duration",
    "hybrid_raw": "Feb2025_old_scheduler_elapsed_duration",
    "new_raw": "Feb2025_new_scheduler_elapsed_duration",
    "authors": "Authors_archived_simulations",
}
ALL = tuple(NAMES)
DEFAULT_ANALYZE = ("current", "historical", "hybrid", "hybrid_raw", "authors")
DEFAULT_RUN = ("current", "historical", "hybrid", "hybrid_raw", "new_raw")


@dataclass(frozen=True)
class Variant:
    name: str
    source: Path
    folder: Optional[Path]
    is_historical: bool = False
    generated: bool = False


def variants(desktop: Path) -> Dict[str, Variant]:
    main = desktop / "AgentSimulator-main"
    old = desktop / "AgentSimulator-dec2024-controlled"
    hybrid = desktop / "AgentSimulator-2025-old-scheduler"
    hybrid_raw = desktop / "AgentSimulator-hybrid-raw-duration"
    return {
        "current": Variant("current", main,
                           main / "our_experiments/loan_automatic_10runs"),
        "historical": Variant("historical", old,
                              old / "simulated_data/LoanApp.csv/orchestrated", True),
        "hybrid": Variant("hybrid", hybrid,
                          hybrid / "simulated_data/LoanApp.csv/orchestrated"),
        "hybrid_raw": Variant("hybrid_raw", hybrid_raw,
                              hybrid_raw / "simulated_data/LoanApp.csv/orchestrated"),
        "new_raw": Variant("new_raw", main, None, False, True),
        "authors": Variant("authors", main,
                           main / "our_experiments/authors_original_results"),
    }


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def source_fingerprints(v: Variant) -> dict:
    entries = {}
    for subpath in ("simulate.py", "source/discovery.py", "source/agents/resource.py"):
        p = v.source / subpath
        if p.is_file():
            entries[subpath] = sha256(p)
    try:
        completed = subprocess.run(
            ["git", "-C", str(v.source), "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=8,
        )
        if completed.returncode == 0:
            entries["git_head"] = completed.stdout.strip()
            status = subprocess.run(
                ["git", "-C", str(v.source), "status", "--porcelain", "--",
                 "simulate.py", "source/discovery.py", "source/agents/resource.py"],
                capture_output=True, text=True, timeout=8,
            )
            entries["tracked_source_changes"] = status.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        pass
    return entries


def simulation_logs(folder: Path) -> List[Path]:
    if not folder.exists():
        return []
    matches = []
    for p in folder.iterdir():
        match = re.fullmatch(r"simulated_log_(\d+)\.csv", p.name)
        if p.is_file() and match:
            matches.append((int(match.group(1)), p))
    return [p for _, p in sorted(matches)]


def load_evaluator(path: Path):
    if not path.is_file():
        raise FileNotFoundError(f"Evaluation script missing: {path}")
    spec = importlib.util.spec_from_file_location("agentsimulator_loan_evaluation", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load evaluator: {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for name in ("load_log", "IDS", "n_gram_distribution_distance",
                 "absolute_event_distribution_distance", "circadian_event_distribution_distance",
                 "relative_event_distribution_distance", "cycle_time_distribution_distance",
                 "AbsoluteTimestampType", "discretize_to_hour"):
        if not hasattr(mod, name):
            raise RuntimeError(f"Evaluator missing expected function/constant {name}")
    return mod


def five_metrics(ev, test: pd.DataFrame, sim: pd.DataFrame) -> dict:
    ids = ev.IDS
    kind = ev.AbsoluteTimestampType.BOTH
    hour = ev.discretize_to_hour
    return {
        "NGD": float(ev.n_gram_distribution_distance(test, ids, sim, ids, n=3)),
        "AEDD": float(ev.absolute_event_distribution_distance(
            test, ids, sim, ids, discretize_type=kind, discretize_event=hour)),
        "CEDD": float(ev.circadian_event_distribution_distance(
            test, ids, sim, ids, discretize_type=kind)),
        "REDD": float(ev.relative_event_distribution_distance(
            test, ids, sim, ids, discretize_type=kind, discretize_event=hour)),
        "CTDD": float(ev.cycle_time_distribution_distance(
            test, ids, sim, ids, bin_size=pd.Timedelta(hours=1))),
    }


def diagnostics(df: pd.DataFrame) -> Tuple[dict, pd.DataFrame, pd.DataFrame]:
    """Event-level diagnostics. All timestamps in UTC; shift hours are NOT inferred."""
    d = df.copy()
    for col in ("start_time", "end_time"):
        if not pd.api.types.is_datetime64_any_dtype(d[col]):
            d[col] = pd.to_datetime(d[col], utc=True, format="mixed", errors="coerce")
    valid = d.start_time.notna() & d.end_time.notna()
    d = d.loc[valid].copy()
    elapsed = (d.end_time - d.start_time).dt.total_seconds()
    overnight = d.end_time.dt.normalize() > d.start_time.dt.normalize()
    d["_overnight"] = overnight
    d["_elapsed_s"] = elapsed
    by_resource = (d.groupby("resource", dropna=False)
                   .agg(events=("_overnight", "size"),
                        overnight=("_overnight", "sum"),
                        mean_activity_hours=("_elapsed_s", lambda s: float(s.mean() / 3600)))
                   .reset_index())
    by_resource["overnight_pct"] = (
        100 * by_resource["overnight"] / by_resource["events"]
    )
    by_resource = by_resource.sort_values(
        ["overnight", "events"], ascending=[False, False]
    )
    hours = (d.groupby(d.start_time.dt.hour).size()
             .reindex(range(24), fill_value=0)
             .rename_axis("hour_utc").reset_index(name="starts"))

    cases = d.groupby("case_id").agg(
        start=("start_time", "min"), end=("end_time", "max")
    )
    case_hours = (cases.end - cases.start).dt.total_seconds() / 3600

    # Adjacent-event gap statistics. Do not equate these with overnight ACTIVITY
    # intervals. Overlapping activities can complicate the gap interpretation.
    ordered = d.sort_values(["case_id", "start_time", "end_time"])
    prev_end = ordered.groupby("case_id")["end_time"].shift()
    gap_seconds = (ordered.start_time - prev_end).dt.total_seconds()
    positive_gap = gap_seconds > 0
    overnight_gap = positive_gap & (
        ordered.start_time.dt.normalize() > prev_end.dt.normalize()
    )
    result = {
        "events": int(len(d)),
        "invalid_timestamp_rows": int(len(df) - len(d)),
        "cases": int(d.case_id.nunique()),
        "resources": int(d.resource.nunique()),
        "activities": int(d.activity.nunique()),
        "negative_activity_durations": int((elapsed < 0).sum()),
        "zero_duration_events": int((elapsed == 0).sum()),
        "overnight_activities": int(overnight.sum()),
        "overnight_pct": float(100 * overnight.mean()) if len(d) else float("nan"),
        "mean_activity_hours": float(elapsed.mean() / 3600),
        "p95_activity_hours": float(elapsed.quantile(.95) / 3600),
        "mean_case_hours": float(case_hours.mean()),
        "median_case_hours": float(case_hours.median()),
        "p95_case_hours": float(case_hours.quantile(.95)),
        "positive_adjacent_gaps": int(positive_gap.sum()),
        "adjacent_gaps_crossing_midnight": int(overnight_gap.sum()),
        "adjacent_overlaps": int((gap_seconds < 0).sum()),
        "adjacent_gaps_8h_or_more": int((gap_seconds >= 8 * 3600).sum()),
    }
    return result, by_resource, hours


def confidence_interval_mean(values, rng, n_boot=4000):
    """Percentile bootstrap CI for mean across independent simulation runs."""
    v = np.asarray(list(values), dtype=float)
    v = v[np.isfinite(v)]
    if len(v) < 2:
        return (None, None)
    samples = rng.choice(v, size=(n_boot, len(v)), replace=True)
    low, high = np.quantile(samples.mean(axis=1), [.025, .975])
    return float(low), float(high)


def strip_duration_function(source: str) -> str:
    """Compare AST excluding the one intentionally patched duration function."""
    tree = ast.parse(source)
    targets = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
               and n.name == "_compute_activity_duration_distribution"]
    if len(targets) != 1:
        raise RuntimeError("Duration patch should contain exactly one matching function")
    tree.body = [n for n in tree.body if n is not targets[0]]
    return ast.dump(tree, include_attributes=False)


def copy_code_only(source: Path, target: Path, canonical_log: Path):
    if target.exists():
        raise FileExistsError(f"Refusing to overwrite workspace: {target}")
    if not (source / "simulate.py").is_file() or not (source / "source").is_dir():
        raise FileNotFoundError(f"Missing simulator source in {source}")
    target.mkdir(parents=True)
    shutil.copytree(source / "source", target / "source",
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache"))
    # Copy root-level source/config files without ever copying virtual environments,
    # outputs or tracked experiment data. Other root .py files may be imported.
    for p in source.iterdir():
        if p.is_file() and p.suffix in (".py", ".yaml", ".yml", ".json", ".toml"):
            shutil.copy2(p, target / p.name)
    raw_dir = target / "raw_data"
    raw_dir.mkdir()
    shutil.copy2(canonical_log, raw_dir / "LoanApp.csv.gz")


def snapshot_logs(folder: Path, dst: Path, fallback_test: Path) -> Tuple[Path, List[Path]]:
    logs = simulation_logs(folder)
    if not logs:
        raise FileNotFoundError(f"No simulation CSV files in {folder}")
    dst.mkdir(parents=True, exist_ok=False)
    for p in logs:
        shutil.copy2(p, dst / p.name)
    test = folder / "test_preprocessed.csv"
    if not test.exists():
        if not fallback_test.is_file():
            raise FileNotFoundError(f"Missing test log {test} and fallback {fallback_test}")
        test = fallback_test
        print(f"[INFO] No test log in {folder}; using canonical test log {test}")
    shutil.copy2(test, dst / "test_preprocessed.csv")
    train = folder / "train_preprocessed.csv"
    if train.exists():
        shutil.copy2(train, dst / "train_preprocessed.csv")
    return dst, simulation_logs(dst)


def run_variant(name: str, variant: Variant, options, report_root: Path,
                canonical_log: Path, source_variants: Dict[str, Variant]) -> Path:
    workspace = report_root / "workspaces" / name
    copy_code_only(variant.source, workspace, canonical_log)
    if name == "new_raw":
        main_disc = (source_variants["current"].source / "source/discovery.py").read_text()
        raw_file = source_variants["hybrid_raw"].source / "source/discovery.py"
        raw_disc = raw_file.read_text()
        if strip_duration_function(main_disc) != strip_duration_function(raw_disc):
            raise RuntimeError(
                "Cannot safely build new_raw: hybrid_raw discovery.py differs from "
                "current discovery.py outside the duration function. No run started."
            )
        (workspace / "source/discovery.py").write_text(raw_disc)
        print("[VERIFIED] New scheduler + elapsed durations: only duration function differs")
    if name == "historical":
        old = (workspace / "source/discovery.py").read_text()
        if "discover_delays = False" not in old or \
           "central_orchestration = central_orchestration_parameter" not in old:
            raise RuntimeError("Historical checkout lacks documented manual-config repair")
    command = [str(options.python), "-u", "simulate.py",
               "--log_path", "raw_data/LoanApp.csv.gz",
               "--case_id", "case_id", "--activity_name", "activity",
               "--resource_name", "resource", "--end_timestamp", "end_time",
               "--start_timestamp", "start_time", "--num_simulations", str(options.runs)]
    if variant.is_historical:
        command.extend(["--central_orchestration", "True"])
    else:
        command.append("--central_orchestration")
    log_path = report_root / "console" / f"{name}.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["PYTHONHASHSEED"] = "0"
    t0 = time.perf_counter()
    print(f"\n[RUN] {name}: {options.runs} simulations in isolated workspace")
    with log_path.open("w") as f:
        f.write("COMMAND: " + " ".join(command) + "\n")
        f.flush()
        try:
            completed = subprocess.run(command, cwd=workspace, env=env,
                                       stdout=f, stderr=subprocess.STDOUT,
                                       timeout=options.timeout * 60 if options.timeout else None)
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(f"Timeout for {name}; see {log_path}") from exc
    elapsed = time.perf_counter() - t0
    print(f"[RUN] {name}: exit={completed.returncode}, elapsed={elapsed:.1f}s, log={log_path}")
    if completed.returncode:
        with log_path.open() as f:
            last_lines = f.readlines()[-24:]
        raise RuntimeError(f"Simulation failed for {name}; last lines:\n{''.join(last_lines)}")
    output = workspace / "simulated_data/LoanApp.csv/orchestrated"
    actual = simulation_logs(output)
    if len(actual) != options.runs:
        raise RuntimeError(f"Expected {options.runs} simulated logs for {name}, found {len(actual)}")
    return output


def markdown_table(df: pd.DataFrame, digits=4, maxrows=30) -> str:
    if df.empty:
        return "No data."
    sub = df.head(maxrows)
    heads = list(sub.columns)
    lines = ["| " + " | ".join(map(str, heads)) + " |",
             "| " + " | ".join(["---"] * len(heads)) + " |"]
    for _, row in sub.iterrows():
        cells = []
        for value in row:
            if isinstance(value, (float, np.floating)):
                cells.append(f"{value:.{digits}f}" if np.isfinite(value) else "NA")
            elif value is None or pd.isna(value):
                cells.append("NA")
            else:
                cells.append(str(value).replace("|", "/").replace("\n", " "))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def calculate_factorial(metric_detail: pd.DataFrame) -> pd.DataFrame:
    """2x2 comparisons: old/new scheduler x adjusted/elapsed duration; mean effects."""
    matrix = {
        ("new", "adjusted"): "current",
        ("old", "adjusted"): "hybrid",
        ("old", "elapsed"): "hybrid_raw",
        ("new", "elapsed"): "new_raw",
    }
    variants_found = set(metric_detail["variant"])
    if not set(matrix.values()).issubset(variants_found):
        return pd.DataFrame()
    out = []
    for metric in METRICS:
        means = {
            key: metric_detail.loc[metric_detail.variant == variant, metric].mean()
            for key, variant in matrix.items()
        }
        old_sched_at_adjusted = means[("old", "adjusted")] - means[("new", "adjusted")]
        old_sched_at_elapsed = means[("old", "elapsed")] - means[("new", "elapsed")]
        raw_at_new = means[("new", "elapsed")] - means[("new", "adjusted")]
        raw_at_old = means[("old", "elapsed")] - means[("old", "adjusted")]
        out.extend([
            {"metric": metric, "contrast": "old-minus-new scheduler, adjusted duration",
             "mean_difference": old_sched_at_adjusted},
            {"metric": metric, "contrast": "old-minus-new scheduler, elapsed duration",
             "mean_difference": old_sched_at_elapsed},
            {"metric": metric, "contrast": "elapsed-minus-adjusted duration, new scheduler",
             "mean_difference": raw_at_new},
            {"metric": metric, "contrast": "elapsed-minus-adjusted duration, old scheduler",
             "mean_difference": raw_at_old},
            {"metric": metric, "contrast": "interaction (difference in scheduler effects)",
             "mean_difference": old_sched_at_elapsed - old_sched_at_adjusted},
        ])
    return pd.DataFrame(out)


def python_tree_hashes(source: Path) -> dict:
    root = source / "source"
    if not root.is_dir():
        raise FileNotFoundError(f"Missing source directory: {root}")
    return {str(p.relative_to(root)): sha256(p) for p in root.rglob("*.py")}


def verify_factorial_sources(vmap: Dict[str, Variant]):
    """Reject non-isolated source changes in the 2x2 matrix."""
    main = python_tree_hashes(vmap["current"].source)
    sched = python_tree_hashes(vmap["hybrid"].source)
    raw = python_tree_hashes(vmap["hybrid_raw"].source)
    if set(main) != set(sched) or set(sched) != set(raw):
        raise RuntimeError("The February-2025 variants have different source-file inventories")
    unplanned_main_sched = [name for name in main if name != "agents/resource.py"
                            and main[name] != sched[name]]
    if unplanned_main_sched:
        raise RuntimeError("New scheduler vs old scheduler differ outside resource.py: "
                           + ", ".join(unplanned_main_sched[:10]))
    unplanned_sched_raw = [name for name in sched if name != "discovery.py"
                           and sched[name] != raw[name]]
    if unplanned_sched_raw:
        raise RuntimeError("Adjusted vs elapsed duration variants differ outside discovery.py: "
                           + ", ".join(unplanned_sched_raw[:10]))
    original_discovery = (vmap["current"].source / "source/discovery.py").read_text()
    modified_discovery = (vmap["hybrid_raw"].source / "source/discovery.py").read_text()
    if strip_duration_function(original_discovery) != strip_duration_function(modified_discovery):
        raise RuntimeError("Unexpected differences in discovery.py outside duration calculation")
    if main["agents/resource.py"] == sched["agents/resource.py"]:
        raise RuntimeError("New and old scheduler source files are unexpectedly identical")
    if sched["discovery.py"] == raw["discovery.py"]:
        raise RuntimeError("Adjusted and elapsed-duration source files are unexpectedly identical")
    print("[VERIFIED] Factorial inputs differ only in resource.py and the duration function")


def independent_bootstrap_contrasts(detail: pd.DataFrame, rng, n_boot=4000) -> pd.DataFrame:
    """Bootstrap independent run sets; negative delta is better (lower distance)."""
    if detail.empty:
        return pd.DataFrame()
    contrasts = [("current", "hybrid"), ("hybrid", "hybrid_raw"),
                 ("current", "historical"), ("current", "new_raw"),
                 ("new_raw", "hybrid_raw")]
    rows = []
    for from_variant, to_variant in contrasts:
        if from_variant not in set(detail.variant) or to_variant not in set(detail.variant):
            continue
        for metric in METRICS:
            a = detail.loc[detail.variant == from_variant, metric].to_numpy(dtype=float)
            b = detail.loc[detail.variant == to_variant, metric].to_numpy(dtype=float)
            difference = float(b.mean() - a.mean())
            lower, upper = None, None
            if len(a) >= 2 and len(b) >= 2:
                sample_a = rng.choice(a, size=(n_boot, len(a)), replace=True).mean(axis=1)
                sample_b = rng.choice(b, size=(n_boot, len(b)), replace=True).mean(axis=1)
                lower, upper = [float(x) for x in np.quantile(sample_b - sample_a, [.025, .975])]
            rows.append({"comparison": f"{to_variant} minus {from_variant}",
                         "metric": metric, "n_from": len(a), "n_to": len(b),
                         "mean_difference": difference,
                         "bootstrap_ci95_low": lower, "bootstrap_ci95_high": upper,
                         "caution": "Only one run in a group" if min(len(a), len(b)) < 2 else ""})
    return pd.DataFrame(rows)


def run_calendar_probes(source: Path, interpreter: Path) -> List[dict]:
    """Use actual ResourceAgent methods on a synthetic 07:00–15:00 weekday calendar.

    This is an independently specified boundary invariant check, not a simulator
    metric. It does not construct an agent/model or execute full simulation.
    """
    code = r'''import json
from types import SimpleNamespace
import pandas as pd
from source.agents.resource import ResourceAgent

cal = [{'from':day, 'to':day, 'beginTime':'07:00:00', 'endTime':'15:00:00'}
       for day in ('MONDAY','TUESDAY','WEDNESDAY','THURSDAY','FRIDAY')]
obj = SimpleNamespace(calendar=cal)
def ts(s): return pd.Timestamp(s, tz='UTC')
checks = [
    ('within_shift', 'is_within_calendar', ts('2023-04-20 07:30:00'), 3600, True),
    ('cross_shift_boundary', 'is_within_calendar', ts('2023-04-20 14:50:00'), 1200, False),
    ('cross_midnight_false_acceptance', 'is_within_calendar', ts('2023-04-20 14:50:00'), 64800, False),
    ('after_shift_start', 'is_within_calendar', ts('2023-04-20 16:00:00'), 600, False),
    ('weekend', 'is_within_calendar', ts('2023-04-22 09:00:00'), 600, False),
    ('late_start_in_calendar', 'start_time_in_calendar', ts('2023-04-20 16:00:00'), None, False),
]
rows=[]
for label, method, start, dur, expected in checks:
    fn=getattr(ResourceAgent,method,None)
    if fn is None:
        rows.append({'test':label,'method':method,'expected':expected,
                     'actual':None,'status':'not_present'})
    else:
        try:
            actual=bool(fn(obj,start,dur)) if dur is not None else bool(fn(obj,start))
            rows.append({'test':label,'method':method,'expected':expected,
                         'actual':actual,'status':'PASS' if actual == expected else 'FAIL'})
        except Exception as exc:
            rows.append({'test':label,'method':method,'expected':expected,
                         'actual':None,'status':f'ERROR: {type(exc).__name__}: {exc}'})
fn=getattr(ResourceAgent,'add_off_time_to_end_time',None)
if fn is None:
    rows.append({'test':'resume_next_shift','method':'add_off_time_to_end_time',
                 'expected':'2023-04-21 07:10:00+00:00','actual':None,'status':'not_present'})
else:
    try:
        actual=fn(obj,ts('2023-04-20 14:50:00'),1200)
        expected=ts('2023-04-21 07:10:00')
        rows.append({'test':'resume_next_shift','method':'add_off_time_to_end_time',
                     'expected':str(expected),'actual':str(actual),
                     'status':'PASS' if actual == expected else 'FAIL'})
    except Exception as exc:
        rows.append({'test':'resume_next_shift','method':'add_off_time_to_end_time',
                     'expected':'2023-04-21 07:10:00+00:00', 'actual':None,
                     'status':f'ERROR: {type(exc).__name__}: {exc}'})
print(json.dumps(rows))
'''
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    result = subprocess.run([str(interpreter), "-c", code], cwd=source,
                            capture_output=True, text=True, timeout=90, env=env)
    if result.returncode:
        return [{"test": "calendar_probe_import", "method": "ResourceAgent",
                 "expected": "loadable", "actual": "error",
                 "status": result.stderr.strip()[-900:]}]
    try:
        return json.loads(result.stdout.strip().splitlines()[-1])
    except Exception as exc:
        return [{"test": "calendar_probe_parse", "method": "ResourceAgent",
                 "expected": "json", "actual": result.stdout[-300:], "status": str(exc)}]


def main():
    parser = argparse.ArgumentParser(
        description="Non-destructive AgentSimulator test laboratory for four code variants",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    parser.add_argument("mode", nargs="?", choices=("analyze", "run"), default="analyze",
                        help="Analyze existing results, or run fresh isolated simulations")
    parser.add_argument("--desktop", type=Path, default=Path.home() / "Desktop")
    parser.add_argument("--python", type=Path, default=None,
                        help="Existing AgentSimulator .venv/bin/python; only needed in run mode")
    parser.add_argument("--only", default=None,
                        help="Comma-separated: current,historical,hybrid,hybrid_raw,new_raw,authors")
    parser.add_argument("--runs", type=int, default=10,
                        help="Fresh simulations per runnable variant (run mode)")
    parser.add_argument("--timeout", type=int, default=0,
                        help="Optional per-variant timeout in minutes; 0 means no timeout")
    parser.add_argument("--output", type=Path, default=None,
                        help="Unique report directory; never overwrites existing output")
    parser.add_argument("--no-calendar-probes", action="store_true",
                        help="Skip deterministic synthetic 07:00-15:00 schedule boundary checks")
    parser.add_argument("--no-metrics", action="store_true",
                        help="Only calculate structural/timing diagnostics; skip distance metrics")
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs must be >=1")
    args.desktop = args.desktop.expanduser().resolve()
    args.python = (args.python or args.desktop / "AgentSimulator-main/.venv/bin/python").expanduser().resolve()
    vmap = variants(args.desktop)
    selected = (list(DEFAULT_ANALYZE if args.mode == "analyze" else DEFAULT_RUN)
                if args.only is None else [x.strip() for x in args.only.split(",") if x.strip()])
    if not selected or len(selected) != len(set(selected)) or any(x not in vmap for x in selected):
        parser.error(f"Invalid --only; choose unique keys among {', '.join(ALL)}")
    if args.mode == "analyze" and "new_raw" in selected:
        parser.error("new_raw exists only as a generated fresh-run variant; use 'run'")
    if args.mode == "run" and "authors" in selected:
        parser.error("authors is archived and cannot be executed; use 'analyze'")
    factorial_keys = {"current", "hybrid", "hybrid_raw", "new_raw"}
    if args.mode == "run" and factorial_keys.issubset(selected):
        verify_factorial_sources(vmap)
    if args.mode == "run" and not args.python.is_file():
        parser.error(f"Python interpreter missing: {args.python}")
    canonical_log = args.desktop / "AgentSimulator-main/raw_data/LoanApp.csv.gz"
    canonical_test = (args.desktop / "AgentSimulator-main/our_experiments/"
                      "loan_automatic_10runs/test_preprocessed.csv")
    if args.mode == "run" and not canonical_log.is_file():
        parser.error(f"Missing canonical input log: {canonical_log}")
    if not canonical_test.is_file():
        parser.error(f"Missing canonical test CSV: {canonical_test}")
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    output = (args.output.expanduser().resolve() if args.output else
              args.desktop / f"AgentSimulator-Lab-{args.mode}-{stamp}")
    if output.exists():
        parser.error(f"Output already exists; refusing to overwrite: {output}")
    output.mkdir(parents=True)
    (output / "snapshots").mkdir()
    print(f"\nAgentSimulator Replication Lab | {args.mode.upper()}\nOutput: {output}")
    print("Variants:", ", ".join(selected))

    report_manifest = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "mode": args.mode, "variants": selected, "source_files": {},
        "python_interpreter": str(args.python), "runs_requested": args.runs if args.mode == "run" else None,
        "python_hash_seed": "0 (run mode only; not a full RNG seed)",
        "canonical_input_sha256": sha256(canonical_log) if canonical_log.is_file() else None,
        "canonical_test_sha256": sha256(canonical_test),
        "warning": "Stochastic runs are not paired by a common RNG seed; infer associations cautiously.",
    }

    ev = None if args.no_metrics else load_evaluator(
        args.desktop / "AgentSimulator-main/evaluate_loan.py")
    test = (ev.load_log(canonical_test) if ev is not None else pd.read_csv(canonical_test))
    if ev is None:
        test = test.rename(columns={"activity_name": "activity", "start_timestamp": "start_time",
                                    "end_timestamp": "end_time"})
        for col in ("start_time", "end_time"):
            test[col] = pd.to_datetime(test[col], utc=True, format="mixed")
    test_stats, _, _ = diagnostics(test)
    details, structural, per_resource, per_hour, errors = [], [], [], [], []
    baseline_sha = sha256(canonical_test)
    dataset_hashes = {}

    for name in selected:
        v = vmap[name]
        report_manifest["source_files"][name] = source_fingerprints(v)
        try:
            if args.mode == "run":
                folder = run_variant(name, v, args, output, canonical_log, vmap)
                if name == "new_raw":
                    # Snapshot the freshly constructed variant fingerprints as well.
                    workspace = output / "workspaces" / "new_raw"
                    report_manifest["source_files"][name] = source_fingerprints(
                        Variant(name, workspace, None))
            else:
                folder = v.folder
                if folder is None or not simulation_logs(folder):
                    print(f"[SKIP] {name}: no stored simulations at {folder}")
                    errors.append({"variant": name, "error": f"Missing stored results: {folder}"})
                    continue
            snap, logs = snapshot_logs(folder, output / "snapshots" / name, canonical_test)
            digest = sha256(snap / "test_preprocessed.csv")
            dataset_hashes[name] = digest
            report_manifest["source_files"][name]["test_preprocessed_sha256"] = digest
            report_manifest["source_files"][name]["sample_csv_sha256"] = {
                p.name: sha256(p) for p in logs
            }
            if digest != baseline_sha:
                raise RuntimeError(f"Test data SHA-256 mismatch: {digest} != {baseline_sha}. "
                                   "Comparison invalid; investigate input/splits.")
            print(f"\n[ANALYZE] {name}: {len(logs)} logs | test SHA-256 verified")
            for idx, file in enumerate(logs):
                frame = ev.load_log(file) if ev else pd.read_csv(file)
                if ev is None:
                    frame = frame.rename(columns={"activity_name": "activity",
                                                  "start_timestamp": "start_time", "end_timestamp": "end_time"})
                    for col in ("start_time", "end_time"):
                        frame[col] = pd.to_datetime(frame[col], utc=True, format="mixed")
                m = re.fullmatch(r"simulated_log_(\d+)\.csv", file.name)
                run_index = int(m.group(1))
                stats, resources, hours = diagnostics(frame)
                stats.update({"variant": name, "run": run_index})
                structural.append(stats)
                resources.insert(0, "run", run_index)
                resources.insert(0, "variant", name)
                hours.insert(0, "run", run_index)
                hours.insert(0, "variant", name)
                per_resource.append(resources)
                per_hour.append(hours)
                if ev is not None:
                    scores = five_metrics(ev, test, frame)
                    details.append({"variant": name, "run": run_index, **scores})
                print(f"  {file.name}: events={stats['events']}, "
                      f"overnight={stats['overnight_pct']:.2f}%, "
                      f"case_mean={stats['mean_case_hours']:.2f}h" +
                      (f", CTDD={scores['CTDD']:.4f}" if ev else ""), flush=True)
        except Exception as exc:
            errors.append({"variant": name, "error": str(exc)})
            print(f"[ERROR] {name}: {exc}", file=sys.stderr)
            continue

    structural_df = pd.DataFrame(structural)
    metric_df = pd.DataFrame(details)
    if structural_df.empty:
        raise SystemExit(f"No results analyzed. See errors and workspaces in {output}")
    structural_df.to_csv(output / "per_run_diagnostics.csv", index=False)
    if per_resource:
        pd.concat(per_resource, ignore_index=True).to_csv(
            output / "overnight_by_resource.csv", index=False)
    if per_hour:
        pd.concat(per_hour, ignore_index=True).to_csv(
            output / "start_hour_histogram_utc.csv", index=False)

    summary_columns = ["overnight_pct", "mean_case_hours", "median_case_hours",
                       "p95_case_hours", "events", "negative_activity_durations",
                       "adjacent_gaps_crossing_midnight", "adjacent_overlaps"]
    structural_summary = (structural_df.groupby("variant")[summary_columns]
                          .mean().reset_index())
    structural_summary.insert(1, "runs", structural_df.groupby("variant")["run"].count().values)
    structural_summary.to_csv(output / "timing_summary.csv", index=False)

    metric_summary = pd.DataFrame()
    rng = np.random.default_rng(20261210)
    if not metric_df.empty:
        metric_df.to_csv(output / "per_run_metrics.csv", index=False)
        rows = []
        for name, group in metric_df.groupby("variant", sort=False):
            for key in METRICS:
                lo, hi = confidence_interval_mean(group[key], rng)
                rows.append({"variant": name, "metric": key,
                             "runs": int(len(group)), "mean": float(group[key].mean()),
                             "stddev": float(group[key].std(ddof=1)) if len(group) > 1 else None,
                             "min": float(group[key].min()), "max": float(group[key].max()),
                             "boot_ci95_low": lo, "boot_ci95_high": hi,
                             "paper": PUBLISHED[key],
                             "minus_paper": float(group[key].mean()) - PUBLISHED[key]})
        metric_summary = pd.DataFrame(rows)
        metric_summary.to_csv(output / "metric_summary.csv", index=False)
        contrasts = independent_bootstrap_contrasts(metric_df, rng)
        if not contrasts.empty:
            contrasts.to_csv(output / "metric_contrasts.csv", index=False)
        factorial = calculate_factorial(metric_df)
        if not factorial.empty:
            factorial.to_csv(output / "factorial_component_effects.csv", index=False)

    report_manifest["errors"] = errors
    report_manifest["test_log_statistics"] = test_stats
    report_manifest["test_log_sha256_by_variant"] = dataset_hashes
    (output / "provenance.json").write_text(
        json.dumps(report_manifest, indent=2, default=str) + "\n")

    boundary_rows = []
    if not args.no_calendar_probes:
        for name in selected:
            if name == "authors" or name in {e["variant"] for e in errors}:
                continue
            v = vmap[name]
            source = (output / "workspaces" / name) if args.mode == "run" else v.source
            if not (source / "source/agents/resource.py").is_file():
                continue
            for row in run_calendar_probes(source, args.python):
                boundary_rows.append({"variant": name, **row})
        if boundary_rows:
            pd.DataFrame(boundary_rows).to_csv(output / "calendar_boundary_probes.csv", index=False)
            n_bad = sum(x["status"] == "FAIL" for x in boundary_rows)
            n_unavailable = sum(x["status"] not in ("PASS", "FAIL", "not_present")
                                for x in boundary_rows)
            print(f"\nCalendar boundary probes: {n_bad} failed invariants, "
                  f"{n_unavailable} unavailable/errors; "
                  f"see {output / 'calendar_boundary_probes.csv'}")

    narrative = ["# AgentSimulator replication lab — experiment report", "",
                 f"Generated: {datetime.now().astimezone().isoformat()}", "",
                 f"Mode: **{args.mode}**. Each variant is evaluated with the exact five-metric "
                 "definitions from `AgentSimulator-main/evaluate_loan.py` unless `--no-metrics` was requested.",
                 "", "## Reference test log", "",
                 f"Events: **{test_stats['events']}**; cases: **{test_stats['cases']}**; "
                 f"overnight activities: **{test_stats['overnight_activities']}** "
                 f"(**{test_stats['overnight_pct']:.2f}%**); "
                 f"mean case duration: **{test_stats['mean_case_hours']:.2f} hours**.",
                 "", "## Timing and event integrity", "",
                 markdown_table(structural_summary), ""]
    if not metric_summary.empty:
        wide = metric_summary.pivot(index="metric", columns="variant", values="mean")
        wide.insert(0, "Published", pd.Series(PUBLISHED))
        wide = wide.reset_index()
        narrative += ["## Five published evaluation metrics", "",
                      "Lower is better. All reported values are **means across available runs**.", "",
                      markdown_table(wide), "",
                      "The `metric_summary.csv` file includes sample standard deviations, "
                      "per-metric 95% percentile bootstrap intervals for the mean, "
                      "and deviations from the published table.", ""]
        if "contrasts" in locals() and not contrasts.empty:
            narrative += ["## Comparisons with independent-run bootstrap intervals", "",
                          "A negative difference means the first named variant has a smaller "
                          "distance than the comparison baseline. A confidence interval covering "
                          "zero does **not** establish a clear difference. This is exploratory "
                          "analysis, not a pre-registered significance test.", "",
                          markdown_table(contrasts[contrasts.metric == "CTDD"]), ""]
        if "factorial" in locals() and not factorial.empty:
            narrative += ["## Controlled factorial contrasts", "",
                          "Differences represent **observed mean associations**, not isolated "
                          "proof of causality or statistical significance. Negative values "
                          "indicate lower metric distance under the first named condition.", "",
                          markdown_table(factorial[factorial.metric == "CTDD"]), ""]
    if boundary_rows:
        bd = pd.DataFrame(boundary_rows)
        narrative += ["## Synthetic calendar-boundary probes", "",
                      "These direct method-level probes use an assumed Monday–Friday "
                      "07:00–15:00 UTC shift and check clear boundaries. A failure "
                      "indicates an inconsistency with that specified invariant; it "
                      "does not by itself prove the overall simulator is incorrect.", "",
                      markdown_table(bd[["variant", "test", "expected", "actual", "status"]],
                                     maxrows=60), ""]
    narrative += ["## Interpretation and limitations", "",
                  "- The four February-2025-based variants test the scheduler "
                  "(new/old) and duration discovery (calendar-adjusted/elapsed). "
                  "The complete December 2024 version is a separate historical reference.",
                  "- The original code's stochastic seeds are not controlled. "
                  "`PYTHONHASHSEED=0` stabilizes Python hashing only, not NumPy, "
                  "SciPy or other simulator random-number generators. "
                  "A run-to-run difference should not be attributed to one function "
                  "without repeated evidence and source checks.",
                  "- `overnight_activities` is based on an **event's own start and end "
                  "spanning two UTC calendar dates**. "
                  "`adjacent_gaps_crossing_midnight` instead describes gaps between "
                  "consecutive events sorted by start; it is not the same measure.",
                  "- Zero simulated overnight activities matches authors' archived logs "
                  "but does not necessarily mean greater fidelity: the held-out test "
                  "data also contains overnight activities.",
                  "- Mean calendar case duration is measured from the first event "
                  "start to the last event end for each case. All times are UTC.",
                  "- `calendar_boundary_probes.csv` checks scheduling boundary "
                  "invariants in an explicitly synthetic weekday shift when enabled.",
                  "- Per-resource overnight counts are in `overnight_by_resource.csv`; "
                  "start-hour distributions are in `start_hour_histogram_utc.csv`. "
                  "Work schedules are **not inferred** from those histograms.",
                  "- This is a one-dataset study; findings do not establish that one "
                  "implementation is superior for other process logs.",
                  "- `provenance.json` records SHA-256 checksums of the dataset, "
                  "source modules, test logs and individual simulated CSV files.", ""]
    if errors:
        narrative += ["## Skipped/failed variants", "",
                      markdown_table(pd.DataFrame(errors)), ""]
    (output / "REPORT.md").write_text("\n".join(narrative) + "\n")
    print("\n=== EXPERIMENT SUMMARY ===")
    print(structural_summary[["variant", "runs", "overnight_pct", "mean_case_hours"]]
          .to_string(index=False, float_format=lambda x: f"{x:.4f}"))
    if not metric_summary.empty:
        print("\n=== METRIC MEANS ===")
        print(metric_summary.pivot(index="metric", columns="variant", values="mean")
              .to_string(float_format=lambda x: f"{x:.4f}"))
    print("\nREPORT:", output / "REPORT.md")
    if errors:
        print(f"WARNING: {len(errors)} variants failed/skipped. Check REPORT.md", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
