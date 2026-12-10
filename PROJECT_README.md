# AgentSimulator — BI 2 replication and additional experiment

**Original paper:** Kirchdorfer, L., Blümel, R., Kampik, T., van der Aa, H., and Stuckenschmidt, H. (2024). *AgentSimulator: An Agent-based Approach for Data-driven Business Process Simulation*. International Conference on Process Mining (ICPM 2024). https://arxiv.org/abs/2408.08571
PDF: https://arxiv.org/pdf/2408.08571

**Original implementation:** https://github.com/lukaskirchdorfer/AgentSimulator (MIT license; preserve authors' `LICENSE` and attribution).

## Goal

Replicate part of the paper's Loan Application experiment using the public AgentSimulator implementation, then additionally compare centrally orchestrated and autonomous handovers. The experiment uses the same held-out test log for both configurations. Lower metric values mean closer agreement with the test log.

## Environment

- Ubuntu 24.04.5 LTS (VMware virtual machine)
- Python 3.9.25 in project-local `.venv` (installed using `uv`)
- Dependencies from the original `requirements.txt`, including Mesa 2.1.2, PM4Py 2.7.11.13, pandas 2.2.2, NumPy 1.26.4, SciPy 1.13.1 and TensorFlow 2.17.0
- Original input: `raw_data/LoanApp.csv.gz`

To recreate the Python environment (with `uv` installed):

```bash
uv python install 3.9
uv venv --python 3.9 .venv
source .venv/bin/activate
uv pip install -r requirements.txt
```

## Input data and split

The preprocessed training log contains 5,976 events, 797 cases, 12 activities and 19 resources. The preprocessed held-out test log contains 1,490 events, 200 cases, 12 activities and 19 resources. Both configurations were evaluated against test files with matching SHA-256 hashes. These numbers describe the locally preprocessed files; the paper reports 1,000 cases and 7,492 events for the unsplit Loan Application dataset.

## Commands to reproduce simulations

Run from the repository root with the virtual environment activated. These commands may overwrite the `simulated_data/LoanApp.csv/main_results` and `simulated_data/LoanApp.csv/autonomous` outputs, so **back up existing results before rerunning**.

**Automatic selection, 10 runs:**

```bash
python -u simulate.py \
  --log_path raw_data/LoanApp.csv.gz \
  --case_id case_id --activity_name activity --resource_name resource \
  --end_timestamp end_time --start_timestamp start_time \
  --determine_automatically --num_simulations 10 \
  2>&1 | tee our_experiments/loan_replication_console.log
```

**Autonomous handovers, no extraneous delays, 10 runs:**

```bash
python -u simulate.py \
  --log_path raw_data/LoanApp.csv.gz \
  --case_id case_id --activity_name activity --resource_name resource \
  --end_timestamp end_time --start_timestamp start_time \
  --num_simulations 10 \
  2>&1 | tee our_experiments/loan_autonomous_10runs_console.log
```

The actual `simulate.py` uses Boolean flags (`--determine_automatically`, `--central_orchestration`, `--extr_delays`) rather than `True`/`False` arguments. With none of these flags, the script defaults to autonomous handovers and no extraneous delays. To avoid losing results, the completed output folders were copied to `our_experiments/loan_automatic_10runs/` and `our_experiments/loan_autonomous_10runs/`.

## Automatic configuration selection

Four configuration-selection CTD values were reported in the saved console log:

| Configuration | Selection CTD |
| --- | ---: |
| Central, with extraneous delays | 3.8419 |
| Central, without extraneous delays | **3.5264** |
| Autonomous, with extraneous delays | 4.0936 |
| Autonomous, without extraneous delays | 5.6956 |

Thus, the automatic procedure selected **central orchestration without extraneous delays**. These are validation/selection results, **not** the final test-log scores below.

## Evaluation methodology

For each of 10 generated logs in each configuration, compare against its held-out `test_preprocessed.csv` using the `log_distance_measures` functions:

- NGD: 3-gram distribution distance (`n=3`)
- AEDD: absolute event distribution distance, BOTH timestamps, discretized to one hour
- CEDD: circadian event distribution distance, BOTH timestamps
- REDD: relative event distribution distance, BOTH timestamps, discretized to one hour
- CTDD: cycle-time distribution distance, one-hour bins

Compute arithmetic mean and sample standard deviation (`ddof=1`) over 10 runs. The original implementation also provides `analysis_notebooks/evaluation.ipynb`. For a standalone reproducible evaluation of these two saved result folders, run:

```bash
python evaluate_loan.py
```

## Results

| Metric | Published AgentSim, Loan Application (paper Table II) | Our automatic/central mean ± SD | Our autonomous mean ± SD |
| --- | ---: | ---: | ---: |
| NGD  | 0.07 | 0.0671 ± 0.0115 | 0.0762 ± 0.0158 |
| AEDD | 2.78 | 3.4372 ± 0.8577 | 3.2119 ± 1.1797 |
| CEDD | 0.21 | 0.2515 ± 0.0538 | 0.2321 ± 0.0388 |
| REDD | 1.34 | 2.1421 ± 0.4626 | 2.2096 ± 0.4139 |
| CTDD | 1.49 | 3.1890 ± 0.7299 | 3.1275 ± 0.6191 |

Published values: [paper Table II](https://arxiv.org/html/2408.08571#S4.T2). The paper's published results are not automatically matched by the ten-run samples here; this difference requires interpretation, not silent adjustment.

### Observations (descriptive, not statistical significance claims)

- Central had a lower mean NGD and REDD; autonomous had a lower mean AEDD, CEDD and CTDD.
- The test-set CTDD difference between central and autonomous is **0.0615**, small compared with their between-run standard deviations (0.7299 and 0.6191). Do not claim a statistically meaningful difference without additional testing.
- The configuration selector favored central architecture on its validation sample, while autonomous achieved a slightly lower average CTDD on the held-out test sample. A validation winner does not guarantee a test winner.
- Our ten-run NGD mean for central is close to the paper's Loan Application value, while the time-related scores differ more. Potential causes include stochastic variation, experimental settings, preprocessing details, and code/dependency differences; none is established as the cause yet.

## Repository structure and file ownership

The repository combines the **original AgentSimulator implementation and datasets** with **our group's replication experiments**. The table below distinguishes their origins and purposes.

| File or folder | Origin | Purpose |
| --- | --- | --- |
| `source/` | Original authors | AgentSimulator implementation modules |
| `simulate.py` | Original authors | Main script for training the simulation model and generating event logs |
| `requirements.txt` | Original authors | Pinned Python dependencies used to set up the environment |
| `run_commands.sh` | Original authors | Example commands for running the original experiments |
| `analysis_notebooks/` | Original authors | Analysis and evaluation notebooks supplied with the project |
| `raw_data/` | Original authors | Original input event logs, including `LoanApp.csv.gz`; **not generated by our experiments** |
| `simulated_data/` | Original authors **and** our local runs | Working output location; may contain supplied example logs as well as overwritten/generated logs. Not the authoritative archive of our results |
| `README.md`, `LICENSE`, `AgentSim.png` | Original authors | Original documentation, licensing, and illustration |
| `PROJECT_README.md` | Our group | Replication methodology, findings, instructions, and file descriptions |
| `evaluate_loan.py` | Our group | Recalculates our evaluation metrics and comparison tables |
| `our_experiments/` | Our group (with a labeled copy of authors' reference logs) | Archived simulation outputs, result tables, console logs, and reference material; see details below |
| `presentation_materials/` | Our group | Terminal screenshots supporting the presentation and documenting our results |
| `.venv/` | Local environment; **do not upload** | Installed Python dependencies; recreate from the instructions above |

**Presentation screenshots** (our work):

| File | Contents |
| --- | --- |
| `presentation_materials/01_Central_10_Runs_and_Summary.png` | The ten central-configuration evaluation runs and their summary statistics |
| `presentation_materials/02_Central_vs_Autonomous_Results.png` | Autonomous summary statistics and the central-versus-autonomous comparison |

**Attribution:** The simulator, source datasets, example outputs, and original documentation belong to the original authors. The group's contribution is running and documenting the replication, preserving newly generated logs, evaluating them, and comparing configurations. `our_experiments/authors_original_results/` is explicitly a **copy of the authors' reference files**, not data produced by our runs.

## Results and evidence directories

| Path | Description |
| --- | --- |
| `our_experiments/authors_original_results/` | Backed-up example/reference files from the authors' downloaded repository |
| `our_experiments/our_first_experiment/` | Initial one-run autonomous test |
| `our_experiments/loan_automatic_10runs/` | Ten saved runs from automatic selection (selected central, no delays), plus processed train/test files |
| `our_experiments/loan_autonomous_10runs/` | Ten saved autonomous/no-delay runs, plus processed train/test files |
| `our_experiments/loan_10runs_metrics.csv` | Per-run automatic/central metrics |
| `our_experiments/loan_10runs_summary.csv` | Central averages and standard deviations |
| `our_experiments/loan_autonomous_metrics.csv` | Per-run autonomous metrics |
| `our_experiments/loan_autonomous_summary.csv` | Autonomous averages and standard deviations |
| `our_experiments/loan_configuration_comparison.csv` | Difference of configuration mean metric values |
| `our_experiments/loan_replication_console.log` | Configuration selection and main-run terminal output |
| `our_experiments/loan_autonomous_10runs_console.log` | Autonomous-run terminal output |

`our_experiments/` is approximately 12 MB locally. The `.venv/` environment must **not** be committed to GitHub. Original repository `.gitignore` also ignores `raw_data/` and `simulated_data/`; verify that the needed input dataset is actually included in the shared repository or provide an explicit source/download step. The results are under `our_experiments/` and are not subject to those two directory-specific ignore rules.

## Limitations / tasks for group analysis

1. Explain why reproduced results may differ from paper Table II, without treating guesses as proven explanations.
2. Interpret each metric and the central-vs-autonomous trade-offs. Lower scores are better, but the five metrics have different meanings/scales and must not be added indiscriminately.
3. Examine variability, especially the small CTDD difference relative to run-to-run variation. If comparing statistical significance, specify and justify the statistical test.
4. Describe the choice of a single dataset (Loan Application) and two tested configurations, rather than claiming the paper's entire nine-dataset benchmark has been reproduced.
5. Prepare slides that distinguish the **validation-time configuration selection** from the **test-set final evaluation**.

## Attribution

The original AgentSimulator source code, reference logs, and input dataset come from Kirchdorfer et al.'s public repository and remain credited to the authors. The experimental commands, run outputs, independent evaluation, and comparison are the course group's replication work. Preserve `LICENSE` from the original repository.


## Extended historical-version reproducibility investigation (December 2026)

**Update:** After completing the original automatic-central versus autonomous ten-run replication documented above, we investigated a discrepancy between the published Loan Application timing metrics and the publicly available newer AgentSimulator implementation. We compared a December 2024 upstream revision (with a disclosed three-line manual-configuration repair), the newer downloaded code, and experimental scheduler/duration hybrids. We also screened 22 valid setups and confirmed four finalists with 50 fresh runs each.

**Do not replace the original replication results above:** they remain the baseline result of the group's initial project. The historical experiments are a separate reproducibility investigation. The 2024 historical central/no-delay experiment achieved **NGD 0.0732, AEDD 2.7811, CEDD 0.2126, REDD 1.5059, CTDD 1.6410** in a ten-run controlled comparison; the original newer-code central run had **CTDD 3.1890**. In the 50-run confirmation, the complete historical setup had **8.11%** average absolute percentage deviation across five metrics from the authors' archived-log scores; the best *experimental* hybrid had **7.35%**. The hybrid is **not** an official authors' implementation and these matches do not establish which exact version produced the published results.

See **[EXTENDED_REPLICATION_FINDINGS.md](EXTENDED_REPLICATION_FINDINGS.md)** for methods, evidence, tables, caveats, failures and presentation guidance. The supporting summary CSVs, source fingerprints, scripts and exact sweep report are organized in **[extended_experiments/](extended_experiments/)** and **[tools/](tools/)**.
