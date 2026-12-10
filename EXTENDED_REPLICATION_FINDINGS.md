# AgentSimulator — extended reproducibility investigation (Loan Application)

**Group 12 | Additional experiment, December 10, 2026**

> **Scope and provenance.** This is an extension of the group's original replication described in [`PROJECT_README.md`](PROJECT_README.md) and its independent analysis in [`ANALYSIS.md`](ANALYSIS.md). It does not replace the original ten-run results or the authors' simulator with an experimentally tuned implementation. The results here were obtained from the team's local Ubuntu experiments. The exact sweep results and hashes should be copied from the VM into [`extended_experiments/`](extended_experiments/), as explained in its README.

## Executive summary

We initially reproduced the Loan Application experiment using the available newer AgentSimulator source, but several timing distances were higher than the 2024 paper's values. Examination of the upstream Git history identified major changes to `source/agents/resource.py` between commits `47aa5b2` (December 12, 2024) and `2d39745` (February 3, 2025). The latter added explicit handling of work-calendar interruptions and related scheduling checks. The code revisions also differ in activity-duration discovery.

A controlled historical run using the December 2024 implementation, **central orchestration with extraneous delays disabled**, produced timing distances much closer to the published values. A four-way component comparison showed that the scheduler and the raw-vs-calendar-adjusted duration calculation both affect results. A systematic search over **22 eligible configurations**, with fresh 50-run confirmation of the four strongest finalists, found a 2025-based **experimental hybrid** closest to the authors' archived metrics overall among the confirmed candidates. This numerical match does **not** establish that the authors used that hybrid or that it is the most accurate simulation model.

## Dataset, evaluation and original baseline

- Input: `raw_data/LoanApp.csv.gz`; locally preprocessed training log: **797 cases, 5,976 events**; held-out test log: **200 cases, 1,490 events**.
- The same held-out test data (verified by SHA-256 in the experiment harness) is used for all comparisons. Metrics: **NGD (3-gram), AEDD, CEDD, REDD, CTDD**; lower is closer to the test log. Exact definitions are those in the group's [`evaluate_loan.py`](evaluate_loan.py).
- The group's **original 10-run automatic-selection experiment** chose central orchestration **without extraneous delays**. A separate ten-run autonomous/no-delay experiment was also completed; both remain in `our_experiments/` and are the primary original replication.
- Simulations are stochastic. For the sweep, confirmation uses **5 fresh batches × 10 simulated logs = 50 logs per finalist**; batches refit simulation parameters. Random seeds were not paired or fully controlled.

### Original replication versus historical reproduction (10-run experiment)

| Metric | Published Table II | Authors' archived logs (our evaluator, 10) | Original newer-code central (10) | Historical 2024 central/no delays (10) |
|:--|--:|--:|--:|--:|
| NGD | 0.0700 | 0.0797 | 0.0671 | 0.0732 |
| AEDD | 2.7800 | 2.9714 | 3.4372 | 2.7811 |
| CEDD | 0.2100 | 0.2214 | 0.2515 | 0.2126 |
| REDD | 1.3400 | 1.3813 | 2.1421 | 1.5059 |
| CTDD | 1.4900 | 1.5945 | 3.1890 | 1.6410 |

**Important:** The archived authors' files are an independent reference, and their independently recomputed scores are not identical to the published, rounded Table II results. Do not equate the two. The historical 2024 manual-config path required a **documented three-line initialization repair** in `source/discovery.py`; it is not an unmodified official execution.

## Code revisions and controlled experiments

Historical upstream changes were identified with:

```bash
git log --date=short --format='%h %ad %s' -- source/agents/resource.py
git log -S 'add_off_time_to_end_time' -- source/agents/resource.py
git log -S 'start_time_in_calendar' -- source/agents/resource.py
```

The comparison is based on the `47aa5b2` historical checkout and the group's downloaded 2025-based source snapshot. Source file SHA-256 fingerprints, and Git commit IDs where applicable, should be preserved from the sweep's `manifest.json` to identify the exact tested code. **The 2024 commit date alone does not prove which revision generated the authors' archived logs.**

Four 2025-based variants were constructed for a factorial component test; only the indicated components were swapped:

| Code variant | Resource scheduling | Activity-duration discovery | Status |
|:--|:--|:--|:--|
| `current` | Newer scheduler | Calendar-adjusted | Downloaded newer source |
| `hybrid` | Dec. 2024 scheduler | Calendar-adjusted | Experimental mixed-source variant |
| `hybrid_raw` | Dec. 2024 scheduler | Raw elapsed duration | Experimental mixed-source variant |
| `new_raw` | Newer scheduler | Raw elapsed duration | Experimental mixed-source variant |
| `historical` | Dec. 2024 scheduler | Original Dec. 2024 code | Historical commit with documented manual-config repair |

### Fresh 10-run factorial comparison

All four factorial combinations ran with **central orchestration, no extraneous delays**. The fifth row is a separately controlled historical run.

| Variant | NGD | AEDD | CEDD | REDD | CTDD | Cross-midnight activities | Mean case hours |
|:--|--:|--:|--:|--:|--:|--:|--:|
| `current` | 0.0636 | 3.1507 | 0.2443 | 2.0550 | 3.3900 | 4.3162% | 14.5216 |
| `hybrid` | 0.0650 | 2.9615 | 0.2228 | 2.1246 | 2.8130 | 0% | 13.9232 |
| `hybrid_raw` | 0.0846 | 3.1251 | 0.2252 | 1.4885 | 1.5740 | 0% | 12.5849 |
| `new_raw` | 0.0657 | 2.9795 | 0.2349 | 1.4526 | 2.1280 | 3.9695% | 13.2693 |
| `historical` | 0.0799 | 2.5853 | 0.2217 | 1.5096 | 2.0565 | 0% | 13.1688 |

For CTDD, the measured effect of replacing the newer scheduler with the old scheduler is **−0.577** using calendar-adjusted durations and **−0.554** using raw durations. Replacing calendar-adjusted with raw durations is **−1.262** using the newer scheduler and **−1.239** using the older scheduler. These are exploratory differences in unpaired stochastic sample means, **not identified causal effects of individual source lines**. Across these four sample means, the interaction contrast on CTDD is approximately **0.023**, small relative to run-to-run variation.

**Overnight-event interpretation.** The actual held-out test log has **75/1,490 (5.03%)** activities crossing midnight. The authors' archived simulations and tested historical-scheduler configurations showed **0%**; the newer scheduler produced approximately **4%**. Thus, matching the authors' zero-overnight output is a reproducibility observation, **not automatically an improvement in realism**. The 2025 scheduler can represent off-shift waiting within an activity's recorded start/end interval, whereas the older implementation often places waiting between activities. Measured event gaps also differ, but that behavior alone does not prove the entire CTDD gap is caused by one function.

## Systematic configuration search and 50-run confirmation

The sweep script examined **22 supported combinations**: four 2025-based scheduler/duration variants × five supported orchestration/delay choices, plus two executable historical configurations. It screened configurations using two independent simulation batches of ten logs where valid, ranked candidates against the independently evaluated **authors' archived logs** using the mean absolute log ratio across all five metrics, then independently confirmed four finalists with **five batches of ten fresh simulations each**.

### Four confirmed finalists (50 fresh runs each)

| Configuration | NGD | AEDD | CEDD | REDD | CTDD | Mean abs. % deviation from archived metrics | Overnight events |
|:--|--:|--:|--:|--:|--:|--:|--:|
| `hybrid_raw__central_no_delay` | 0.0708 | 2.9830 | 0.2278 | 1.5154 | 1.7951 | **7.3502%** | 0% |
| `historical__central_no_delay` | 0.0725 | 2.8681 | 0.2126 | 1.4793 | 1.8655 | 8.1120% | 0% |
| `historical__automatic` | 0.0743 | 3.0357 | 0.2052 | 1.5664 | 1.9019 | 9.7816% | 0% |
| `new_raw__central_with_delay` | 0.0643 | 3.0033 | 0.2403 | 1.2698 | 1.9040 | 11.2697% | 3.9974% |

The authors' archived ten-run targets, measured independently with the same evaluator, are **NGD 0.0797, AEDD 2.9714, CEDD 0.2214, REDD 1.3813, CTDD 1.5945**. The published paper's rounded Loan Application values are **0.07, 2.78, 0.21, 1.34, 1.49**, respectively. The **7.35%** value describes average absolute percentage difference from the **archived** metrics, **not the paper**, and is different from the ranking's mean absolute log-ratio score. The tiny 7.35-vs-8.11 percentage-point separation is not established as statistically significant.

**Why the historical implementation remains a central finding:** It is much closer to the published 2024 timing results than our original newer-code experiment, and its behavior matches the authors' archived event representation. The hybrid is an exploratory code combination built during the investigation and should **not** be presented as an official authors' release or as the historically recovered original configuration.

### Failed and incomplete configurations

The sweep reported **six failed batch attempts**, which need not represent six distinct configurations. One recorded `hybrid__autonomous_no_delay` batch failed the harness's integrity check because **3 of 1,520 generated events had negative activity durations**; it also reported two adjacent overlaps, which are not inherently invalid in a parallel process. Other failures should be classified from the preserved JSON and console logs before claiming complete coverage. This example does **not** establish an equivalent defect in the unmodified authors' code. The Lab's synthetic calendar-boundary probes found failed method-level invariants; their precise expectations/results must be read before inferring effects on real simulations.

## Reproduction and evidence

The group repository's original reproduction steps remain in [`PROJECT_README.md`](PROJECT_README.md). The extended tools are in [`tools/`](tools/), with operational instructions in [`extended_experiments/README.md`](extended_experiments/README.md):

- `tools/agentsimulator_lab.py` performs metric and calendar-gap diagnostics and source-safe factorial execution.
- `tools/agentsimulator_sweep.py` screens supported settings and independently confirms finalists, leaving original experiment folders untouched.
- Copy the original sweep's `manifest.json`, `reference.json`, `screen_rankings.csv`, `confirm_rankings.csv`, `per_run_metrics.csv`, `confirm_score_uncertainty.csv` and `SEARCH_REPORT.md` into `extended_experiments/`. Keep the actual `manifest.json` and code checksums **unchanged**.
- Record the actual 2024 manual-selection repair with `git diff -- source/discovery.py`, save it under `extended_experiments/`, and clearly distinguish it from original authors' source.
- Preserve the original experiment outputs and the authors' archived logs separately; do not overwrite source directories or silently replace `source/agents/resource.py` in the main repository.

## Interpretive limits

1. **Numerical similarity ≠ recovery of original historical configuration.** We cannot prove the published experiment used `47aa5b2` or any hybrid without contemporaneous provenance or authors' confirmation.
2. **The 50-run search repeatedly used the same held-out test log for selection.** Confirmation batches test Monte Carlo stability against that reference; they are not an independent external validation sample. Selecting by test-log performance can overfit the target.
3. **Results are stochastic, and seed control was incomplete.** Runs are independent simulator invocations/batches but not paired identically seeded trials.
4. **Only one dataset of the paper's nine was investigated.** The conclusions may not generalize to other event logs.
5. **The raw-duration hybrid is a manually constructed comparison, not a fully restored historic `discovery.py`.** Other module changes remain.
6. **Statistical significance of the ranking between the top two confirmed configurations has not been established.** Detailed uncertainty is in the actual sweep's `confirm_score_uncertainty.csv`.

## Recommended presentation structure

1. Paper, dataset, architecture (brief recap).
2. Original newer-code replication versus published/archived scores (retain original result table).
3. Discrepancy discovery: case duration, calendars, and event representation (activity crossing midnight **versus** gaps crossing midnight).
4. Git history and controlled old/new scheduler and duration comparison.
5. 22-configuration sweep; four 50-run confirmations; leading historical versus experimental hybrid results.
6. Limitations, failed batches, final conclusion: **source-version and model choices materially affect quantitative reproducibility**.

## Sources and attribution

- Kirchdorfer, L., Blümel, R., Kampik, T., van der Aa, H., and Stuckenschmidt, H. (2024). *AgentSimulator: An Agent-based Approach for Data-driven Business Process Simulation*. https://arxiv.org/abs/2408.08571
- Original author repository and Git history: https://github.com/lukaskirchdorfer/AgentSimulator (`47aa5b2`, `2d39745`). Original `LICENSE` and authorship are preserved in our project's upstream source.
- Group replication repository: https://github.com/AlexEmbeddedLab/BI2-AgentSimulator-Replication
