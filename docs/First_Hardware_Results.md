# First hardware results (PYNQ-Z2, 2026-12-07)

One board, JTAG (xsdb), UART0 on COM6 at 115200. All numbers below are **measured**, from
`data/hardware/pilot/` and `data/hardware/raw/`. This is a short pilot, not the full plan.

## 1. First power-on (`scripts/first_power_on.tcl`) - passed
Monitor ID 0x4D4F4E02, 8 sensors, FIFO write/read-back OK, Trojan logic idle. All 8 ring
oscillators run: 113 - 126 MHz (counts 37,137 - 41,238 per 2^16-clock window). The static
estimate in the implementation report was about 66 MHz, so that estimate was wrong by almost 2x.
Repeated scans of one sensor differ by only a few counts (about 0.014 %).

## 2. ARM program on hardware
- **Bug found on the board:** the Cortex-A9 global timer is not started by the SDT start-up code,
  so `now_ms()` stayed 0 and the 60 s warm-up never ended. Fix in `sw/ps_collect.c`: enable the timer
  (0xF8F00208 bit 0) at start of `main`. Old file: `backup_pre_hwtimer/`.
- New compile-time switch `PILOT_MODE` (default 0): one warm-up, then normal + T1..T4 forced at
  intensity 3, 400 samples each. The full plan build is the default.

## 3. Pilot, normal only (800 samples, two workloads)
800 / 800 lines valid (0 bad checksum), 0 faults, die 45.2 - 46.1 C, VCCINT 1.018 - 1.023 V,
sensor std 5.3 - 6.0 counts, no drift over the run, FIFO read-back 0 errors in 2,967,440 bytes.

## 4. Pilot, Trojans forced on (intensity 3, 400 samples each, die about 46-47 C)
Shift of the mean count against the normal block, in standard deviations of normal:

| Condition | ro0 | ro1 | ro2 | ro3 | ro4 | ro5 | ro6 | ro7 | FIFO read-back errors |
|---|---|---|---|---|---|---|---|---|---|
| T1 | -26 | -31 | -22 | -27 | -17 | -9 | -17 | -13 | 0 |
| T2 | -14 | -19 | -11 | -12 | -7 | -4 | -8 | -5 | 0 |
| T3 | -33 | -35 | -31 | -36 | -27 | -16 | -28 | -24 | 0 |
| T4 | +1.5 | +1 | +1 | +2 | +1 | +1 | 0 | 0 | 1,364,804 of 1,364,804 |

T1-T3 clearly slow the oscillators (about 0.2 - 0.6 %), nearest sensors most. T4 does not move the
sensors, as modelled, but every read-back byte is wrong, so the FIFO check catches it.

## Open points
- All T4 samples get `label = -1` (payload on for some sensors but not the whole scan, because the
  T4 payload only acts during FIFO pushes) and are therefore dropped by the loader. The labelling
  for T4 needs a decision before the full run.
- T2 has 42 of 400 samples with `label = -1` (bursty payload); expected, dropped by design.
- One board, one short run, Trojans forced; no claim yet about detection on the full plan, other
  boards, temperature or voltage changes, or unforced triggering. CDC items are still unresolved.

## 5. T4 label fix and full collection (2026-12-07, later)
- `python/common.py: label_from_flags` now takes the armed mask. With T4 armed it ignores the
  global `changed` flag and T4's own bit (T4 only acts during FIFO pushes) and requires every armed
  T1..T3 payload to be on for the whole scan. Old files: `backup_pre_t4label/`. Re-parsing the
  pilot log: T4 400/400 samples label 1 (before: 0/400).
- Full 12-session plan run on the board: 103,200 valid lines, 0 bad checksum, 0 faults, die 46.3 -
  50.1 C. train 4,800, validation 2,400, test 96,000 samples (`data/hardware/*.csv`, raw logs in
  `data/hardware/raw/`).

## 6. Result of `evaluate_hardware.py` on the real data (features B, K=2, threshold -18.995)
- **False-positive rate on normal test samples: 0.612 (3-of-5 filtered: 0.597). This is far too
  high; the recall values in `reports/hardware_evaluation/` (T1 at intensity 3: 1.00, etc.) are
  therefore not a usable detection result yet.** Train 0 % and validation 1 % of samples fall below
  the threshold, so the model fits what it was trained on.
- Cause located, not yet explained: normal test blocks fall into two groups. Most score like the
  training data; two stretches (s9 workload 1 -> s10 workload 0, about 5.6 minutes, 3,200 normal
  samples, 100 % flagged) have sensor ro1 about -10 sigma and ro3 +3 to +9 sigma away from
  training, with no Trojan armed. ro3 is also +2 to +8 sigma in many other normal test blocks,
  most at intensity levels 2-3, which follow a block with all four Trojans on.
  Possible causes (untested): slow thermal or supply wander, an after-effect of the previous
  Trojan block, something external. The 6 training sessions (about 2 minutes each, one
  temperature) did not contain this variation.
- Identity stage (leave-one-session-out): T1 F1 0.952, T2 0.913, T3 0.972, T4 1.000 (read-back,
  0 of 16,800 normal samples had a mismatch); exact-match of the whole set 0.892. It is trained and
  tested on the same three sessions of one board, so treat it as optimistic.

## 7. Long normal-only run (2026-12-08) and start-up trouble
- Firmware mode `PILOT_MODE 2` (new, `sw/ps_collect.c`): 60 s warm-up, then 300 normal blocks of 400
  samples. Result: 120,000 valid lines in 18.2 min (0 bad checksum, 0 faults), die 42.1 - 43.9 C.
  Data: `data/hardware/normal_long/normal_long_20261208.csv`, raw log `data/hardware/raw/normal_long.log`.
- **Within the run the sensors are stable:** feature-B means drift by at most about 2 sigma in 18 min
  (ro0 slowly up, ro7 down); no -10 sigma step like the one seen in the 12-07 test sessions. A GMM
  trained on minutes 0-8 and thresholded on minutes 8-11 gives a false-positive rate of 2.2 % and 3.1 %
  on the next 3 and 4.5 minutes (target 1 %).
- **Across days the baseline moved a lot:** raw counts are about 10 % higher than on 12-07 (e.g. ro0
  43,573 vs 39,472), VCCINT 1.0244 V vs 1.0199 V, die 43 C vs 47 C. The PS clock registers match
  ps7_init (FPGA0 clock = 100 MHz), so this is not a different PL clock. Feature-B means moved by
  7 - 60 counts (sigma is about 4), so the 12-07 GMM flags 100 % of today's normal samples.
  Temperature and voltage alone should explain only about 1 %; the rest is **not explained**.
- Consequence: a model trained on one day / temperature does not transfer to another. The 61 % false
  positives of section 6 are the same problem in smaller form (baseline shifts between blocks).
  Training must cover the operating conditions, or the model must be re-trained each time
  (calibrate on a few minutes of normal data at session start).
- **Start-up trouble on 12-08 (board side):** after the interrupted run `ps7_init` / `dow` often failed
  with "AP transaction timeout" or "Cannot halt processor core" and left the ARM in DAP error until the
  USB was replugged. A session that worked: ps7_init with its timer-based delays replaced by plain
  waits, `rst -processor` and `stop` before `dow`, and the serial logger started only after the
  firmware was running. Cause not established; memory test (OCM and DDR read-back) passed.

## 8. Calibration against known-normal samples (2026-12-08, `python/evaluate_calibrated.py`)
Each group of samples is shifted so that the mean of its first known-normal samples equals a common
reference (mean of the training groups). Same GMM, features B, threshold rule and identity stage as
`evaluate_hardware.py`; calibration samples of validation/test are not scored. Outputs go to separate
folders (`reports/hardware_evaluation_calibrated*`, `reports/hardware_model_calibrated*`).

| Variant | Group | Normal false-positive rate (raw / 3-of-5) | T1 recall | T3 recall | T1+T3 recall | T4 recall (sensors) |
|---|---|---|---|---|---|---|
| none (section 6) | - | 0.612 / 0.597 | 0.782 | 0.939 | 0.998 | 0.712 (but FPR 0.61) |
| per session (400 samples) | session | 0.688 / 0.691 | 0.976 | 0.997 | 1.000 | 0.616 (FPR 0.69) |
| **per block (200 samples)** | session x workload x level | **0.011 / 0.000** | **0.966** | **0.996** | **1.000** | 0.438 |

- Per-session calibration removes only a constant offset per session (median 28 counts in the test
  sessions) and does not help: the baseline changes **inside** a session (section 6).
- Per-block calibration, using the normal block that opens every level in the plan, brings the
  false-positive rate to 1.1 % (0 % after the 3-of-5 rule). T1 at intensity 0 (lowest): recall 0.867;
  T1..T3 at intensity 1-3: 1.00. Identity: T1 F1 0.942, T2 0.897, T3 0.952, T4 1.000; exact match 0.875.
- T2 shows a 0.21 rate on its own "payload off" samples (they sit between bursts, not truly idle).
- T4 is mostly invisible to the sensors (recall 0.44 at a 1 % false-positive rate); its detection is
  the FIFO read-back (23,553 of 23,553 samples, 0 of 14,400 normal samples wrong).

Read with care:
- It assumes a known-normal stretch at the start of every group, with no Trojan active. In use that
  means a recalibration step on a trusted clean state; a Trojan already on during calibration would be
  absorbed into the baseline.
- Two calibration variants were run on the same test sessions (per-session first, then per-block), so
  the test data was looked at twice. One board, forced Trojans, one day of test sessions.

## 9. Calibration in the live detector (2026-12-08)
`python/detect_live.py --calibration reports/hardware_model_calibrated_block/calibration.json` (model
`reports/hardware_model_calibrated_block/gmm.joblib`, made by `CAL_MODE=block python python/evaluate_calibrated.py`).
For every group (session, workload, intensity) the first 200 samples are shown as "calibrating" and not
scored; they define an offset that is subtracted from the rest of the group. `--tally` prints alarm
rates per true condition for log replays. Old files: `backup_pre_calib_live/`.

Replay results (3-of-5 filtered alarm rate):
- 12-07 collection log (the test sessions already used in section 8, so no new evidence): normal 0.000,
  T1 0.964, T1+T2 0.988, T1+T3 0.995, T3 0.994, T2 0.747, T4 0.438 (sensors; every T4 sample also raises
  the FIFO DATA ALARM). Matches the batch evaluation.
- 12-08 normal-only run (never used for training or threshold choice; calibrated once on the first 200
  samples of each workload, 18 minutes long): **alarm rate 0.069 on normal data**, above the 1 %
  threshold target. The sensors drift slowly (up to about 2 sigma in 18 min), so one calibration at the
  start is not enough for long runs; periodic re-calibration on a trusted clean state would be needed.

### 9.1 Rolling re-calibration (`--recal-tau`, 2026-12-09)
After the first calibration, the group offset keeps following the drift: every sample the detector itself
judges normal (no raw anomaly, no alarm, no FIFO data error) updates an exponential average of the raw
counts with time constant tau samples (about 110 samples/s, so tau 10000 is about 90 s). Off by default.
Old file: `backup_pre_recal/python/detect_live.py`. Stress script (not in the project):
`absorb_test.py` in the session scratchpad.

| tau (samples) | 12-08 normal-only alarm rate | T2 on 12-07 log | T2 after 40 looped passes |
|---|---|---|---|
| off (calibrate once) | 0.069 | 0.747 | 0.752 |
| 400 | 0.000 | 0.727 | 0.60 (8 passes) |
| 3000 | 0.000 | 0.745 | 0.638 |
| 10000 | 0.000 | 0.746 | 0.712 |
| 30000 | 0.001 | 0.747 | 0.738 |

Recommended: tau about 10000. At that setting the 12-07 log gives T1+T2 0.988, T1+T3 0.995, T3 0.994, T4 0.438,
normal 0.000 (same as without re-calibration).

Limits (be explicit about these):
- It is self-referencing: a weak change that stays below the threshold is absorbed into the baseline. In the
  stress test (the same recorded T2 block replayed repeatedly, a synthetic extension of real data) T2 recall
  falls from 0.746 to 0.712 after 40 passes at tau 10000, and faster at smaller tau. Strong Trojans (T1+T3)
  are not absorbed. It tracks drift; it does not catch a weak Trojan that stays on for a long time.
- The tau was chosen by looking at the same 12-08 run and the 12-07 log used for the results, so the 0.000
  is tuned on that data, not independent evidence. One board, Trojans forced on, one 18-minute normal run.

## 10. First live demo run (2026-12-09)
Start-up: `python\detect_live.py --port COM6 --board pynqz2_1 --auto-start --tally --model reports\hardware_model_calibrated_block\gmm.joblib --calibration ...\calibration.json --recal-tau 10000 --ident-model ...\identify.joblib`, then `scripts\run_demo.tcl` (loads `bd_pynqz2_v2\ht.runs\impl_1\system_wrapper.bit` and `vitis\ws\collect\build\collect_pilot.elf`, built with `PILOT_MODE 1`; the full-plan source and `collect.elf` were restored byte-identical, backups in `backup_pre_demo_build\`).
Run: 60 s warm-up, then normal (200 calibration + 200 scored), T1, T2, T3, T4 forced on, 400 samples each, about 120 s in all. Console log: `data\hardware\raw\demo_live_20261209.log`.

Live result (3-of-5 filtered alarm rate, 1800 scored, 0 skipped, 0 bad checksum): normal 0.000, T1 0.995, T2 0.610, T3 0.995, T4 0.110 from the sensors; every T4 sample also raised the FIFO DATA ALARM (likely: T4 1.00). The same raw stream recorded with a plain logger and replayed gave T2 0.715 and T4 0.010 sensor rates, so T2 and T4 sensor rates vary by a few tens of percent between runs; T1 and T3 are stable.

Problem found and fixed: the first three live attempts lost most lines (seq gaps, output stopped at about 650 scored rows) because `detect_live.py` read the serial port in the same loop that scored samples, and the driver's receive buffer overflowed. A raw logger and an offline replay of the same stream were fine. Fix: the serial read now runs in its own thread with a queue (backup of the old file: `backup_pre_threadread\python\detect_live.py`). The fourth live run was complete.
Limits: one board, Trojans forced by the firmware on a schedule, the same 12-07 training data as before, calibration on the first 200 normal samples of this run, so not independent test evidence.
Identification in this live run (the "likely:" text, counted over all alarm lines): T3 block mostly "T3", T4 block "T4" (400 of 400, from the FIFO check), but the T1 block was mostly labelled "T2, T3" (559 lines over the T1 and T2 blocks), so T1 was detected but not named correctly. The offline identity F1 of 0.942 for T1 was measured on other sessions; do not quote it for this run.
