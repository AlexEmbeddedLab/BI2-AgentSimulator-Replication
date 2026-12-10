# Presentation additions — extended AgentSimulator replication

Keep the original central-versus-autonomous slides. Add or update **two to three slides** rather than replacing the original experiment.

## Slide: Why did the published results differ from ours?

**Title:** Version-dependent timing discrepancy

- Baseline 10-run CTDD: **3.189** using the newer code; paper **1.49**; authors' archived outputs re-evaluated by us **1.595**.
- Original held-out log: **75/1,490 = 5.03%** activities cross midnight.
- Archived authors' simulations: **0%** cross-midnight activity intervals; newer simulator: about **4%**.
- Git history: `source/agents/resource.py` changed between **Dec 12, 2024 (`47aa5b2`)** and **Feb 3, 2025 (`2d39745`)**. Historical scheduler uses different working-calendar behavior; duration modeling also changed.

**Speaker note:** Cross-midnight *activity intervals* and cross-midnight *gaps between activities* are different measurements. Do not say that zero overnight events makes a simulator inherently more realistic.

## Slide: Controlled implementation comparison

**Title:** The historical implementation closely matches archived outputs

Recommended compact table:

| 10-run comparison | NGD | AEDD | CEDD | REDD | CTDD |
|---|---:|---:|---:|---:|---:|
| Published | .070 | 2.780 | .210 | 1.340 | 1.490 |
| Authors' archived logs | .0797 | 2.9714 | .2214 | 1.3813 | 1.5945 |
| Newer original central | .0671 | 3.4372 | .2515 | 2.1421 | 3.1890 |
| Dec. 2024 central/no delays | .0732 | 2.7811 | .2126 | 1.5059 | 1.6410 |

**Speaker note:** The historical revision required a documented three-line repair to enable manually selected central/no-delay mode. It is not proof this was the original paper's exact release.

## Slide: Systematic confirmation (optional if space)

**Title:** 22 configurations screened; 4 finalists confirmed

- Screened 22 supported settings; finalists received 5 fresh batches × 10 logs = **50 logs** each.
- Best experimental hybrid (old scheduler + raw durations, central/no delays): **7.35% mean absolute percentage deviation** from authors' archived metric means.
- Complete historical Dec. 2024 central/no-delay: **8.11% deviation**.
- Confirmed CTDD: hybrid raw **1.795**; historical **1.866**; authors' archived **1.595**.
- Six failed batch attempts were recorded; one experimental hybrid/autonomous output contained 3 negative activity durations.

**Speaker note:** The hybrid is a manually constructed diagnostic variant, not the authors' official implementation. The ranking criterion used archived logs, while paper Table II is a different target; no claim of statistically significant top-two difference.

## Conclusion to say aloud

> Our initial replication using the available newer implementation did not closely reproduce several timing metrics. Comparing upstream historical revisions and running controlled component experiments showed that scheduling and duration extraction substantially change the simulation's timing behavior. The historical 2024 code reproduced the authors' archived results much more closely. We confirmed the best tested configurations with 50 fresh simulations each, but cannot prove the exact environment used for the paper.

**Team responsibilities:** Alex — technical provenance, code, experiments, evidence; Vladyslava — integrate the new findings into analytical interpretation; Stefan and Oleksii — presentation updates; Anastasiia — independent verification. Adjust roles as the team agrees.
