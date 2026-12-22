# Which Trojan? The identity stage and the T4 data check (added 2026-12-04)

## Why
The ring-oscillator detector only says "normal or anomaly". Two additions tell more, without any
change to the FPGA design or bitstream.

## 1. FIFO read-back check (finds T4)
`sw/ps_collect.c` writes 4 or 12 bytes into the FIFO and reads them back. It now compares every
byte and prints, per sample, `fifo_bad` (bytes that differ) and `fifo_checked` (bytes compared)
since the previous printed sample. A Trojan T4 inverts bit 0 of stored bytes, so `fifo_bad > 0`
is a direct data alarm. T4 adds almost no power, so the ring oscillators are not expected to see it.
With no Trojan `fifo_bad` must be 0 (a non-zero value then means a real data fault).

## 2. Identity classifier (`python/identify.py`)
Runs after an anomaly. One yes/no output per Trojan (T1, T2, T3, T4), so combinations work.
- Inputs: the 7 sensor differences (feature set B, scaled on normal data); their mean and standard
  deviation over the last 8 samples of the same block (a steady Trojan gives a steady shift, T2
  gives bursts); the read-back error rate and its trailing mean.
- T4: decided only by the read-back rule (error rate > 0).
- T1..T3: random forest trained on labelled Trojan samples (condition from the collection plan).
- Evaluation: leave one test session out at a time (needs at least two Trojan test sessions).
- Used by `evaluate_hardware.py` (report + `reports/hardware_model/identify.joblib`) and
  `detect_live.py --ident-model ...` (prints "likely: T1 0.93, T3 0.88" and DATA ALARM lines).

## Also added to ps_collect.c in the same change
- Start-up self-check: reads the monitor ID (0x4D4F4E02) and sensor count (8); prints an `E,` line
  and stops if they are wrong.
- Timeout: if no sample arrives for 3 s the program disarms and stops with an `E,` line.
- `stop_and_drain()`: before and after each block it stops scanning, waits for a running scan to
  end and drops any waiting sample, so a block cannot start with a stale sample of the previous
  Trojan configuration.

## What was tested (software only)
- PC build of ps_collect.c with a software model of the FIFO and the monitor: no warnings; normal
  blocks give `fifo_bad = 0`, T4 blocks give `fifo_bad = fifo_checked`.
- Real Python chain on that output through a fake serial port: parser, CSV, GMM, identity.
  On this **modelled** data (effects I put into the model) the identity stage scored F1 0.98-1.00.
  That says the code works, not that the idea works on hardware.
- On the project's **synthetic** generator (assumed 8-sigma effects, T4 read-back assumed): T4
  F1 1.00 by the rule; T1 0.67, T2 0.52, T3 0.65 from the sensors; exact-match of the whole
  Trojan set 0.37. So with weak assumed sensor effects, telling T1/T2/T3 apart is poor. Identity
  from the sensors alone should be expected to be limited until real data show how large the
  effects are.
- `collect.elf` rebuilt in Vitis 2025.2 (245,228 bytes), no warnings from ps_collect.c.

## Limits
- Needs Trojan-labelled data; only the three test sessions of the plan have it (leave-one-session-out).
- Not implemented: where the Trojan is. Exact location is not realistic with eight ring oscillators.
- Nothing here has run on a board.
