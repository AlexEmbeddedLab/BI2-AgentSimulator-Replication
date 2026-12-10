# AgentSimulator Configuration Sweep

A non-destructive Python search harness for the University of Vienna Loan Application AgentSimulator replication investigation.

This tool searches **22 supported setups** and then reruns the most promising candidates in separate, freshly fitted simulation batches. It does **not** invent or optimize arbitrary internal parameters. Instead, it searches the source-code variants and public simulation switches already present in the user's project.

## What the tool searches

The four 2025-based code variants are:

| Variant | Scheduler | Activity duration extraction |
| --- | --- | --- |
| `current` | February 2025 | Calendar-adjusted |
| `hybrid` | December 2024 | Calendar-adjusted |
| `hybrid_raw` | December 2024 | Elapsed/raw |
| `new_raw` | February 2025 | Elapsed/raw |

For **each** of these four variants it tests five setup modes:

- Central orchestration, no extraneous delays
- Central orchestration, extraneous delays enabled
- Autonomous handover, no extraneous delays
- Autonomous handover, extraneous delays enabled
- Original automatic configuration selection

It also tests the full historical December 2024 revision in its **patched central/no-delay** and **original automatic-selection** modes. Other manual settings in that historical revision are intentionally excluded: the historical CLI uses an ambiguous `type=bool` argument and its manually selected configuration path is incomplete. Automatically selecting them by modifying code would be a different experiment.

**Total candidates: 4 × 5 + 2 = 22.**

## Installation

You need the existing working `~/Desktop/agentsimulator_lab.py` and `~/Desktop/AgentSimulator-main/.venv/bin/python`, plus the four source checkout directories previously used by the Lab:

- `~/Desktop/AgentSimulator-main`
- `~/Desktop/AgentSimulator-dec2024-controlled`
- `~/Desktop/AgentSimulator-2025-old-scheduler`
- `~/Desktop/AgentSimulator-hybrid-raw-duration`

Save `agentsimulator_sweep.py` to `~/Desktop`, **beside** `agentsimulator_lab.py`. The sweep imports tested metric definitions and workspace-safety helpers from that Lab script, so both files must be present. No new Python packages should be necessary if your previous Lab successfully ran.

Verify the script before starting:

```bash
~/Desktop/AgentSimulator-main/.venv/bin/python -m py_compile \
  ~/Desktop/agentsimulator_sweep.py
```

## Preview the experiment matrix (no simulations)

```bash
~/Desktop/AgentSimulator-main/.venv/bin/python \
  ~/Desktop/agentsimulator_sweep.py --dry-run
```

## Run the systematic search

```bash
~/Desktop/AgentSimulator-main/.venv/bin/python -u \
  ~/Desktop/agentsimulator_sweep.py \
  --screen-batches 2 --screen-runs 10 \
  --confirm-batches 5 --confirm-runs 10 \
  --top 4
```

This creates up to 440 screening logs plus up to 250 new confirmation logs. Each batch executes the actual simulator once in a **separate workspace**. A batch's generated simulations share fitted model parameters; separate batches redo parameter discovery. Both authors' archived metrics and the paper's five published metrics are reported.

You can change the number of batches and simulated logs. For a smaller initial search, use `--screen-batches 1 --screen-runs 5 --confirm-batches 2 --confirm-runs 10`. For stronger evidence, increase the batch and run counts.

## What does "closest" mean?

The main search objective is the **average absolute logarithmic ratio** of five metric means (NGD, AEDD, CEDD, REDD, CTDD) to the independently recomputed **authors' archived simulated-log means**. This treats all five metrics on comparable relative scales, rather than choosing an unusually low CTDD run. The report also includes a secondary score relative to the published five-metric table and an intuitive **mean absolute percentage deviation** for each candidate.

The screen ranks candidate *means across replicated logs*. Confirmation uses **newly generated** simulation batches and separately reports the finalist scores, bootstrap uncertainty, overnight events and case-duration statistics. A source/checksum manifest and console logs are saved for auditability.

## Where are results written?

The script prints an output folder such as:

`~/Desktop/AgentSimulator-Sweep-20261210-223000/`

Important files:

- `SEARCH_REPORT.md`: human-readable report and interpretation caveats
- `screen_rankings.csv`: all screened candidate rankings, all five metrics
- `confirm_rankings.csv`: independently rerun finalists
- `per_run_metrics.csv`: individual simulation scores and log fingerprints
- `confirm_score_uncertainty.csv`: exploratory percentile-bootstrap score uncertainty
- `reference.json`: exact archived-author and published targets
- `manifest.json`: input/source hashes, tested candidate plan, Python interpreter
- `batch_results/`: individual batch details, hashes and success records
- `console/`: captured simulator output
- `failures/`: errors per failed attempt, if any
- `workspaces/`: the generated code and CSV output for **every** independent batch

**Existing project directories are never modified.** The script refuses to reuse an output folder when starting a new search and refuses to resume if the base code or canonical input/test hashes have changed.

## Resume after interruption or failure

```bash
~/Desktop/AgentSimulator-main/.venv/bin/python -u \
  ~/Desktop/agentsimulator_sweep.py --resume \
  ~/Desktop/AgentSimulator-Sweep-YYYYMMDD-HHMMSS
```

Replace the sample folder with the actual one printed in your terminal. Completed batches are skipped, failed or interrupted batches are retried in *new* folders without deleting previous attempts.

For screening only (e.g., decide the budget before confirmation):

```bash
~/Desktop/AgentSimulator-main/.venv/bin/python -u \
  ~/Desktop/agentsimulator_sweep.py --no-confirm
```

And later:

```bash
~/Desktop/AgentSimulator-main/.venv/bin/python -u \
  ~/Desktop/agentsimulator_sweep.py --resume OUTPUT_FOLDER --confirm-now
```

## Optional settings

```bash
# Only historical and 2025-original variants, all compatible modes
python agentsimulator_sweep.py --variants current,historical

# Only central / no delay across all code variants
python agentsimulator_sweep.py --settings central_no_delay

# Put a cap on each batch, and continue searching if one fails
python agentsimulator_sweep.py --timeout-minutes 45
```

## Scientific limitations

1. **Numerical agreement is not source/version identification.** Multiple candidate configurations can match archived metrics. A good fit doesn't prove which code the authors actually executed.
2. **The evaluation uses the same fixed Loan Application held-out test log throughout.** Selecting settings against those numbers is a *descriptive reproducibility search*, not an unbiased evaluation of how well a newly tuned model generalizes. Confirmation with more Monte Carlo simulations estimates reproducibility of scores under the same test log; it isn't a new independent test dataset.
3. **Random seeds aren't fully controlled or paired.** `PYTHONHASHSEED=0` affects hashing only, not the NumPy / Python random number generators used inside the simulator. The design reduces stochastic noise with repeated, independent simulator starts rather than pretending they are identical realizations.
4. **Only explicitly enumerated source modules and public flags are searched.** This is systematic over that defined space, not an exhaustive exploration of every possible internal model hyperparameter, dependency version, or OS configuration.
5. The historical December 2024 manual-config path includes the separately documented minimal three-line repair. The two hybrid source combinations are *experimental research variants*, not official author releases.
6. Synthetic calendar boundary-probe failures found by the prior Lab should be analyzed separately; they are not silently optimized away by this search.

## Testing performed

The script's syntax was checked with Python and its experiment matrix, fresh isolated subprocess simulation runs, evaluation/CSV-report pipeline, SHA-256 integrity guards, finalist selection, failure handling and resume logic were exercised with synthetic simulator fixtures. It has **not** been run against the user's actual Ubuntu/VMware source tree; use `--dry-run` first and inspect `console/` / `failures/` if the integration exposes incompatibilities.
