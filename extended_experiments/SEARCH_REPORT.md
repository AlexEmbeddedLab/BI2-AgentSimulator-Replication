# AgentSimulator systematic configuration search

Generated: 2026-12-10T22:05:26.232624+00:00

Original input SHA-256: `dfb1af51262c8218fe79fb7d19ee3e2d66f20f218215b263bb4a8d9ef5ebaa7a`
Test CSV SHA-256: `2916a2067a316757affbb997d0a61ce2f7b7a397f7e52bd2e7b2f680c61b8d84`

Authors archived runs: **10**.
Primary objective: minimize the average absolute **log ratio** of the five mean metrics to the authors' archived mean metrics. This treats NGD, AEDD, CEDD, REDD, and CTDD symmetrically despite different units.
Published table results are a separate secondary target; both scores are recorded. Lower scores mean closer numerical matches.

## Targets

| Metric | Authors archived | Paper table |
| --- | ---: | ---: |
| NGD | 0.0797 | 0.0700 |
| AEDD | 2.9714 | 2.7800 |
| CEDD | 0.2214 | 0.2100 |
| REDD | 1.3813 | 1.3400 |
| CTDD | 1.5945 | 1.4900 |

## Screen ranking

| Rank | Variant | Setting | Runs | Score vs authors | Avg. absolute % difference | CTDD | Overnight % |
| ---: | --- | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | hybrid_raw | central_no_delay | 20 | 0.0660 | 6.6% | 1.7795 | 0.00 |
| 2 | historical | automatic | 20 | 0.0688 | 7.3% | 1.7923 | 0.00 |
| 3 | historical | central_no_delay | 20 | 0.1037 | 10.7% | 1.9845 | 0.00 |
| 4 | new_raw | central_with_delay | 20 | 0.1108 | 11.4% | 2.0550 | 4.00 |
| 5 | hybrid_raw | central_with_delay | 10 | 0.1297 | 13.7% | 2.0710 | 0.00 |
| 6 | hybrid_raw | automatic | 20 | 0.1313 | 14.0% | 2.0295 | 0.00 |
| 7 | new_raw | central_no_delay | 20 | 0.1388 | 14.4% | 2.1750 | 3.99 |
| 8 | new_raw | automatic | 20 | 0.1435 | 15.6% | 2.2905 | 4.05 |
| 9 | current | central_no_delay | 20 | 0.1965 | 22.0% | 2.4180 | 4.08 |
| 10 | hybrid | central_no_delay | 20 | 0.2004 | 23.4% | 2.3640 | 0.00 |
| 11 | hybrid | central_with_delay | 20 | 0.2228 | 28.0% | 2.8198 | 0.00 |
| 12 | hybrid_raw | autonomous_with_delay | 20 | 0.2312 | 26.9% | 2.4298 | 0.00 |
| 13 | current | automatic | 20 | 0.2489 | 31.1% | 2.9508 | 4.05 |
| 14 | new_raw | autonomous_with_delay | 20 | 0.2641 | 32.2% | 3.0098 | 4.04 |
| 15 | hybrid_raw | autonomous_no_delay | 20 | 0.2720 | 32.1% | 2.6428 | 0.00 |
| 16 | new_raw | autonomous_no_delay | 10 | 0.2855 | 33.6% | 2.9675 | 3.94 |
| 17 | hybrid | autonomous_no_delay | 10 | 0.3070 | 39.9% | 3.1780 | 0.00 |
| 18 | current | central_with_delay | 10 | 0.3094 | 39.7% | 3.2320 | 4.22 |
| 19 | current | autonomous_no_delay | 10 | 0.3364 | 45.6% | 3.5000 | 4.00 |
| 20 | hybrid | automatic | 10 | 0.3411 | 44.7% | 3.2685 | 0.00 |
| 21 | current | autonomous_with_delay | 20 | 0.3456 | 44.6% | 3.3768 | 4.01 |
| 22 | hybrid | autonomous_with_delay | 20 | 0.4284 | 60.6% | 3.7323 | 0.00 |

## Independent confirmation ranking

| Rank | Variant | Setting | Runs | Score vs authors | Avg. absolute % difference | CTDD | Overnight % |
| ---: | --- | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | hybrid_raw | central_no_delay | 50 | 0.0724 | 7.4% | 1.7951 | 0.00 |
| 2 | historical | central_no_delay | 50 | 0.0792 | 8.1% | 1.8655 | 0.00 |
| 3 | historical | automatic | 50 | 0.0939 | 9.8% | 1.9019 | 0.00 |
| 4 | new_raw | central_with_delay | 50 | 0.1136 | 11.3% | 1.9040 | 4.00 |

The file `confirm_score_uncertainty.csv` contains exploratory bootstrap intervals for the composite score. These intervals describe run-to-run uncertainty, not uncertainty in the historical publication or causal effects.

## Reproducibility and interpretation

- Each batch runs in a newly copied **isolated workspace**. Existing projects and simulation CSV files are never modified.
- The 2025-based variants cover new/old resource scheduler × adjusted/raw duration calculation × central/autonomous × delays on/off, plus the simulator's automatic-selection mode.
- The 2024 historical implementation is included only for **central orchestration without delays** and **automatic selection** because its manual configuration branch and `type=bool` flags do not safely support the other combinations without additional code changes.
- Simulation batches use a constant Python hash seed, but NumPy/other random seeds are **not fixed or paired**. Different batches redo discovery and generate new stochastic replications; runs inside a batch share that batch's fitted model.
- The top candidates are selected on the same Loan Application test log used for metric evaluation. Confirmation with more simulation runs assesses stochastic stability **but does not create an independent held-out test dataset**.
- A close match to the paper or archived means does **not** prove the authors used that exact version or configuration. Many settings may produce similar mean distances, and the original software environment may differ.
- Comparisons are deliberately based on all five metrics instead of choosing the single most favorable CTDD run.
- Inspect the `failures` directory and batch console logs for errors; failed batches are excluded from rankings and can be retried with `--resume`.
- The synthetic calendar-boundary probe failures from the earlier lab are a separate correctness analysis. This search does not treat them as an optimization target.

## Generated artifacts

- `screen_rankings.csv`, `confirm_rankings.csv`
- `per_run_metrics.csv` and `confirm_score_uncertainty.csv`
- `batch_results/` with exact source and generated-log hashes
- `console/`, `workspaces/`, `failures/`
- `manifest.json`, `reference.json`, `selected_for_confirmation.json`

