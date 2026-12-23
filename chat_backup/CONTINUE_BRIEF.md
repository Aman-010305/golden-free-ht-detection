# Continue brief: Golden-Free Hardware Trojan Detection (paste this into any AI)

You are helping a student team finish a hardware-security project. Read this page, then ask what to do next.
Facts below come from the project's own files and the chat history. Anything marked (check) was not re-verified.

## 1. The project in one paragraph
Golden-free, run-time hardware Trojan detection on a PYNQ-Z2 (Zynq-7000, 100 MHz). An AXI4-Lite slave
memory controller with a 16x8 FIFO is instrumented with 8 ring-oscillator (RO) sensors. Four research
Trojans (T1-T4) can be forced on. A Gaussian mixture model (GMM) trained only on clean data from the same
chip scores each sample; a fast 3-of-5 alarm and a slow 3-of-20 alarm decide. T4 changes data but not
power, so a FIFO read-back check covers it. Key 0x7A5C protects the Trojan control.

## 2. Team and context
RV College of Engineering, Bengaluru, Dept. of ECE, Experiential Learning (PBL), ACY 2026-27.
Team: Nikhil Kumar, Aman Soni, Mohammad Asif, Annem Ganith Reddy, Aditya Narayan Tiwari.
Mentor: Dr. S. Praveen. Tools: Vivado/Vitis 2025.2, Python 3, board on COM6 at 115200.
GitHub: private repo `Aman-010305/golden-free-ht-detection`.

## 3. What exists (all done unless noted)
- RTL, testbenches and simulation: `rtl/`, `tb/`, `sim/` (AXI4-Lite, FIFO, CDC, RO monitor, Trojans, live replay).
- Board work: bitstream positions A, B, C and a Trojan-free golden chip, all measured on the board.
  Live run of 24,233 samples. Replays of board data in Vivado xsim: Trojan chip 14,144 samples and
  golden chip 15,483 samples, both with 0 mismatches against the board.
- Results from the paper abstract: T1, T2, T3 detected in 99.6%, 99.2%, 99.8% of live samples; T4 in about 98%
  (the abstract is cut off here; check the paper). Detection 0.998-1.0 at every position, false alarms <= 0.0003.
- Deliverables: 6-page IEEE paper, project report PDF, poster (A4 version), 20-slide presentation,
  3D browser animation with narration (`animation/`), dashboard and live detector in `python/`.

## 4. Known caveats (do not overclaim)
- One board, Trojans are forced on, so claims are limited to that setup.
- Raw RO counts drift between days and inside sessions; a model trained on one day fails on another.
  Recalibration (per block, or rolling `--recal-tau 10000`) is needed. Normal false-positive rate was
  0.61 before calibration and about 1.1% after per-block calibration.
- Trojan-chip T2: 61.4% with the fast 3-of-5 alarm; 99.8% only with the slow 3-of-20 alarm. Slide 15 states this.
- The test set was viewed twice (disclosed in `docs/First_Hardware_Results.md`, section 8).
- Real "golden chip" data was measured; earlier synthetic-data figures are labelled SYNTHETIC.

## 5. Files that matter
`README.md`, `CHANGELOG.md`, `ACCEPTANCE_AND_INVENTORY.md`, `docs/First_Hardware_Results.md`,
`python/detect_live.py`, `python/gmm_model.py`, `scripts/run_demo.tcl`, `paper/` (the IEEE paper).
Not on GitHub (too large): Vivado projects, backups, `FINAL_PROJECT` folder, trained `*.joblib` models, demo video.

## 6. Open items and likely next steps
- Poster QR "Scan to view" boxes are still empty; the user will say when to fill them.
- The 3D animation is a claude.ai artifact, owner-only; test while logged out before calling it public.
- Submit the paper to the institution's DrillBit for the real similarity and AI reports (never fabricate them).
  Local self-check reports (not DrillBit) are in `selfcheck/`.
- Optional: list `paper/` in the README, and decide whether to keep the chat backup in the repo.

## 7. Working rules from the user
Do not redesign the approved Vivado demo waveforms; reuse the demo + `_full` testbench pattern.
Do not change anything in Vivado unless asked. Keep results honest and limited to what was measured.
Never invent emails, team numbers, DrillBit-style scores or references.
