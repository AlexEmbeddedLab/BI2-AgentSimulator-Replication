# Extended experiment evidence and execution

This folder contains the extended replication's **summary tables** and, after transferring them from the Ubuntu VM, the **actual raw evidence and hashes** behind the systematic sweep. No original authors' code or output is overwritten here.

## Included summary tables

- `controlled_factorial_10runs.csv` — five-code-variant comparison, one batch of ten logs per variant; central/no-delay across all.
- `confirmed_finalists_50runs.csv` — 50-run confirmation summary for each of the four selected configurations. Best is determined against the **archived authors' ten-log metrics**, not directly against the paper's rounded values.
- `original_replication_comparison.csv` — published, archived-author, original newer-code, and separately controlled 2024 historical 10-run means.

## Transfer evidence from the VM

From `~/Desktop/AgentSimulator-Sweep-20261210-222050/` copy these files without modifying their contents:

```text
SEARCH_REPORT.md
manifest.json
reference.json
screen_rankings.csv
confirm_rankings.csv
confirm_score_uncertainty.csv
per_run_metrics.csv
failures/ (JSON failure records, optional but recommended)
```

`manifest.json` includes source/input fingerprints, and `per_run_metrics.csv` retains the run-level results. The actual generated `workspaces/` directories are intentionally **not included** (they can become large). Transfer the `calendar_boundary_probes.csv` from `~/Desktop/AgentSimulator-Lab-run-20261210-220354/` as supporting diagnostic evidence, but avoid asserting the synthetic probes establish real-world failure without examining the invariants.

Export the exact minimal historical manual-configuration repair from the VM:

```bash
git -C ~/Desktop/AgentSimulator-dec2024-controlled \
    diff -- source/discovery.py \
    > extended_experiments/dec2024_manual_config_fix.diff
```

The repaired December 2024 checkout was based on upstream commit `47aa5b2`; its experimental three-line repair must always be disclosed.

## Running the tools again

From Ubuntu with Python 3.9.25 and the original dependencies installed, place both scripts in a location reachable together (the sweep imports the Lab module). The scripts currently expect the local source workspaces under `~/Desktop/AgentSimulator-main`, `~/Desktop/AgentSimulator-dec2024-controlled`, `~/Desktop/AgentSimulator-2025-old-scheduler`, and `~/Desktop/AgentSimulator-hybrid-raw-duration`.

```bash
~/Desktop/AgentSimulator-main/.venv/bin/python -m py_compile \
    tools/agentsimulator_lab.py tools/agentsimulator_sweep.py
~/Desktop/AgentSimulator-main/.venv/bin/python tools/agentsimulator_sweep.py --dry-run
~/Desktop/AgentSimulator-main/.venv/bin/python -u tools/agentsimulator_sweep.py \
    --screen-batches 2 --screen-runs 10 \
    --confirm-batches 5 --confirm-runs 10 --top 4
```

The sweep is a **non-destructive automated experiment harness**, not a stand-alone deployment. It expects source workspaces and a working `evaluate_loan.py`; it must not be used to replace the authors' source code. For full setup and resume options, see `tools/AgentSimulator_Sweep_README.md`. If you want one-click reproducibility on a clean machine, packaging the exact source workspaces/patch application into a reproducible environment is still future work.

**Statistical note:** The best 50-run score is an average over repeated stochastic logs on a single fixed held-out test log. New confirmation logs do not eliminate the selection bias from ranking configurations against that same test set.
