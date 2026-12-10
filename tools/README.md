# Group's extended experiment scripts

- `agentsimulator_lab.py`: analyzes saved outputs, probes calendar methods, and runs verified code combinations.
- `agentsimulator_sweep.py`: screens 22 supported simulator setups and performs fresh 50-run confirmation for selected finalists.
- `AgentSimulator_Sweep_README.md`: detailed VM installation, operation and resumption instructions.

These scripts are **the group's experimental tools**, not files supplied by the AgentSimulator authors. They currently assume the specific checkout directories created on Alex's Ubuntu VM and access the group's original `evaluate_loan.py` to compute the five metrics. They are **not a self-contained replacement for the upstream simulator**.

Commands and source fingerprint details are documented in `extended_experiments/README.md` and the transferred `extended_experiments/manifest.json`.
