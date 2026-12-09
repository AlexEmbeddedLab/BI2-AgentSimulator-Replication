## Reproduce the results

Use the project environment described in PROJECT_README.md. From the repository root, alongside evaluate_loan.py, run:

```bash
python analyze_loan.py
python analyze_gaps.py
```

Both scripts read saved logs and replace only their own output CSVs in `our_experiments/`. Neither runs the simulator. The input folders are `authors_original_results`, `loan_automatic_10runs` and `loan_autonomous_10runs`. Each contains ten simulated logs with 200 cases each. The same 200-case held-out log serves as the reference.

| Output | Contents |
|---|---|
| loan_audit.csv | 30 simulation runs with five distances, event and case counts, mean, median, 90th percentile and percentage of cases over 24 hours |
| timing_by_run.csv | One test log and 30 simulations with duration components and event counts |
| transition_gaps.csv | Gap hours per case by activity pair and group, including the central minus test difference |

## Replication results

The first script verifies identical train and test files across groups using SHA-256, then calls the project evaluator. Lower distances indicate closer agreement with the test log. The published values come from Kirchdorfer et al., AgentSimulator (2024), [Table II, Loan Application](https://arxiv.org/abs/2408.08571v1). The other columns average ten runs each.

| Metric | Paper | Authors’ archive | Central | Autonomous |
|---|---:|---:|---:|---:|
| NGD | 0.07 | 0.0797 | 0.0671 | 0.0762 |
| AEDD | 2.78 | 2.9714 | 3.4372 | 3.2119 |
| CEDD | 0.21 | 0.2214 | 0.2515 | 0.2321 |
| REDD | 1.34 | 1.3813 | 2.1421 | 2.2096 |
| CTDD | 1.49 | 1.5945 | 3.1890 | 3.1275 |

Automatic selection chose central handovers without extra delays. The central NGD rounds to the published value. All four timing distances are higher. The paper describes a slight autonomous advantage across all five metrics for this log. Our autonomous runs achieved lower means on three.

The script prints two-sided Mann–Whitney U tests on run scores. The following exploratory p-values are unadjusted. They assume independent runs on a fixed split. Published averages alone cannot support a run-level test.

| Comparison | NGD | AEDD | CEDD | REDD | CTDD |
|---|---:|---:|---:|---:|---:|
| Central vs archive | .1041 | .2413 | .2730 | .0046 | .00058 |
| Central vs autonomous | .1859 | .5708 | .5205 | .6232 | .9097 |

The handover comparison detected no difference at the 5% level. Archived results may differ from the runs behind Table II.

## Case duration and overnight gaps

Case duration spans the earliest activity start through the latest finish. Central run medians ranged from 3.34 to 4.15 hours, above the test median of 2.60 hours in all ten runs. The difference extends to typical cases.
| Mean hours per case | Test | Authors’ archive | Central | Autonomous |
|---|---:|---:|---:|---:|
| Covered by recorded activities | 10.62 | 2.50 | 11.35 | 10.59 |
| Same-day gaps | 0.07 | 0.22 | 0.32 | 0.39 |
| Gaps crossing midnight | 0.43 | 9.93 | 2.65 | 3.28 |
| Total | 11.12 | 12.65 | 14.32 | 14.27 |

Values are rounded independently. The difference in mean duration between central and test divides into 0.74 h covered by activities, 0.25 h in same-day gaps and 2.22 h in gaps spanning dates. The last component represents 69.3% of the total increase and 90.0% of the increase in gaps.


## Which transitions contribute most?
Hours per case averaged over all cases, including zero contributions. Central minus test uses unrounded values.

| From → to | Test | Central | Extra minutes per case |
|---|---:|---:|---:|
| Check credit history → Appraise property | 0.183 | 0.944 | 45.6 |
| Check credit history → AML check | 0.011 | 0.643 | 37.9 |
| Check application form completeness → Check credit history | 0 | 0.265 | 15.9 |
| Check application form completeness → AML check | 0 | 0.239 | 14.4 |
| Check application form completeness → Appraise property | 0 | 0.228 | 13.7 |

The first two contribute 1.393 of 2.465 extra gap hours per case (56.5%). The transition and midnight breakdowns overlap. Contributions depend on both frequency and length.