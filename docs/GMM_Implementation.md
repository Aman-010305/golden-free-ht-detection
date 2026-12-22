# GMM Implementation (Python, scikit-learn)

## Flow
1. `common.load_csv` - schema check; rows with missing values, zero or out-of-range counts, sensor
   faults, mixed labels or duplicates are dropped and counted. Sensor values are never imputed.
2. `preprocess.check_no_leakage` - no session in two sets; training and validation normal only.
3. `preprocess.raw_features` + `Scaler` - fitted on training data only.
4. `gmm_model.train_model` - full-covariance `GaussianMixture`, K = 1-4, `reg_covar` 1e-4, three
   starts. **K is chosen by the log-likelihood of held-out normal sessions.** BIC is reported; it
   preferred more components while those fitted new sessions worse.
5. Threshold = 1 % quantile of validation-normal log-likelihood.
6. Anomaly if log-likelihood < threshold. Optional 3-of-5 filter within a block.
7. Save/load with `joblib` (load only files you created); parameters also exported as JSON.

```powershell
python python\evaluate.py
python python\gmm_model.py train --train data\hardware\train.csv --val data\hardware\validation.csv
python python\gmm_model.py predict --model reports\model\gmm.joblib --data data\hardware\test.csv
```

## Features and why
| Set | Features | Reason | Drawback |
|---|---|---|---|
| A | 8 standardized counts | All information kept | Temperature or voltage drift moves every sensor and looks like an anomaly |
| B (main) | count - mean of 8 sensors, first 7 | Removes common drift; keeps the spatial pattern | A change equal on all sensors is lost; 8 differences would be singular, hence 7 |
| C | B averaged over 8 samples | Less noise | Delay; samples more correlated |

Mean, variance, standard deviation, minimum, maximum and the sensor correlation matrix are computed
for the report (`training_statistics.csv`, `correlation.png`). They are not used as extra features:
the cross-sensor mean and deviations are linear combinations of the counts (singular covariance),
and block statistics would delay detection. B was chosen before looking at test results.

## Three different things
| Term | Uses Trojan labels in training? | In this project |
|---|---|---|
| Unsupervised anomaly detection | No | The GMM: "is this unlike normal?" It does not name the Trojan |
| Supervised classification | Yes | A quadratic discriminant used only as a comparison for naming the type |
| Golden-free detection | No trusted reference chip | **Not established** (below) |

## Is it golden-free?
Using a GMM does not make a method golden-free. Here the model learns "normal" from the same chip
while the Trojans are disarmed. That needs a **trusted enrollment period**, and the dormant Trojan
logic is part of what is learned as normal. A Trojan that is active during enrollment, or one that
only exists (never switches), would not be detected. The accurate description is "no golden chip,
self-referenced anomaly detection with trusted enrollment". Claiming more needs a different
reference (for example simulation-derived or cross-sensor invariants) and experiments to support it.

## Architecture decision
GMM inference runs on the PC in Python (decision of the project owner, see
[System_Architecture.md](System_Architecture.md)). Fixed-point GMM inference in Verilog (the old
Stage F) is **dropped**, not postponed; the monitor has no detection or parameter registers. The
max-component approximation that was meant for it is still in `gmm_model.py` and was compared
with the exact likelihood in `reports/evaluation/summary.txt`; the PC flow does not use it.
Real-data training and scoring: `python/evaluate_hardware.py`, `python/detect_live.py`.
