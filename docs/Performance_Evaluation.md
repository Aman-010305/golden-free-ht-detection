# Performance Evaluation

> **Every number on this page comes from SYNTHETIC data produced by an assumed model.
> None of it is an FPGA measurement, and none shows that these Trojans can be detected.**
> It shows that the processing, training and scoring code works, and how results would depend on
> the effect size.

Reproduce with `python python\evaluate.py` (seed 2026). Files: `reports/evaluation/`.

## Setup
- Train: 4800 normal samples (6 sessions). Validation: 2400 normal (3 sessions). Test: 10400
  samples (3 sessions plus 1 warmer session). No session is shared.
- Features B, one-class GMM, K = 1 selected (so the model is a single Gaussian).
- Positive label = a Trojan is active, including T4.
- Main run: assumed effect 8 sigma (the count drop of a full T1 on its nearest sensor, in units of
  independent sensor noise).

## Overall (main run, all Trojan conditions and all intensities pooled)
| Accuracy | Precision | Recall | F1 | FPR | FNR | AUC |
|---|---|---|---|---|---|---|
| 0.267 | 0.997 | 0.187 | 0.314 | 0.0048 | 0.813 | 0.711 |

Confusion matrix: TP 1746, FP 5, TN 1035, FN 7614.
The pooled figure is dominated by low intensities and T4, and 89 % of test samples are
Trojan-active, so do not quote accuracy alone.

## By condition (full intensity, temperatures like training; against the same normal samples)
| Condition | Recall | AUC | Recall after 3-of-5 |
|---|---|---|---|
| T1 | 0.863 | 0.998 | 0.904 |
| T2 | 0.079 | 0.854 | 0.017 |
| T3 | 0.017 | 0.671 | 0.000 |
| T4 | 0.000 | 0.462 | 0.000 |
| T1+T2 | 1.000 | 1.000 | 0.950 |
| T1+T3 | 0.850 | 0.997 | 0.896 |
| T1+T3+T4 | 0.763 | 0.996 | 0.813 |
| T2+T3 | 0.058 | 0.835 | 0.000 |
| All four | 1.000 | 1.000 | 0.950 |

Normal operation: false-positive rate 0.005 (0 after 3-of-5).
Every intensity is in `metrics_by_condition.csv`.

## Dependence on the assumed effect (full intensity, AUC)
| Assumed effect (sigma) | T1 | T2 | T3 | T4 |
|---|---|---|---|---|
| 0 | 0.47 | 0.46 | 0.52 | 0.47 |
| 2 | 0.46 | 0.43 | 0.57 | 0.47 |
| 4 | 0.71 | 0.49 | 0.62 | 0.47 |
| 8 | 0.99 | 0.75 | 0.72 | 0.47 |
| 16 | 1.00 | 1.00 | 0.90 | 0.47 |

This sweep uses a different seed from the main run, which is why T2 at 8 sigma is 0.75 here and
0.85 above. With zero effect the AUC still ranges from about 0.42 to 0.58: that is the noise floor of
a test with so few sessions, and smaller differences mean nothing.

## Which Trojans are easier or harder, and why
The ordering below follows **from the assumptions** and the circuit sizes, not from measurement.

| Trojan | Expectation | Reason | Assumed in the model |
|---|---|---|---|
| T1 | Easiest | 4096 flip-flops toggle every clock, close to sensors 0-3 | strength 1.0 |
| T2 | Harder | Same circuit but on only for the 1 bits of one byte | strength 0.5, constant |
| T3 | Hardest of the three active ones | BRAM power is concentrated in memory columns; unknown how strongly an RO sees it | strength 0.45, different spatial pattern |
| T4 | Not detectable | Changes data, adds no switching | strength 0 |

T2 is simplified: in hardware its payload follows the bit pattern, giving two levels rather than a
constant half.

## Different measurement conditions
- Two workloads and four intensities are included.
- **Unseen warmer session (about 62 C):** with raw counts (set A) the false-positive rate was
  **0.675**; with mean-removed counts (B) it was 0.000, and set C 0.013. This depends on the modelled
  temperature term being identical for all sensors; real sensors differ, so expect less benefit.
- Only one warm session exists, so its recall values are not a reliable comparison.

## Unsupervised detection versus supervised classification
The supervised comparison (trained on labelled Trojan samples from two test sessions, tested on a
third) names the type with accuracy **0.593**: T1 and T2 mostly right, T3, T4 and normal confused
(`supervised_confusion_matrix.csv`). It needs Trojan labels and is not golden-free detection.

## Max-component approximation
Decisions matched the exact log-likelihood on all test samples here (K = 1 makes them identical).

## What real evaluation needs
Hardware data; several boards if possible; many sessions per condition; a pilot to measure the true
effect size; temperature logged and varied; results reported with confidence intervals.

## A check on the assumptions (added after implementation)
Vivado's power estimate on the routed design (`reports/implementation/power_by_condition.txt`) gives
extra dynamic power of about **T1 73 mW, T2 72 mW (while a bit is 1), T3 109 mW**.
So the synthetic model's assumption that T3 is only 0.45 times as strong as T1 is **not supported**
by this estimate: T3 may excite more total power than T1. How strongly each is seen by an RO depends
on distance and the supply network, which neither the estimate nor the model captures. Treat the
T1/T3 ordering above as unknown until measured. T1 and T2 being similar in size is expected, because
they use identical banks.
