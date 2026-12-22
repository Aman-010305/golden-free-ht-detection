# Completed-work inventory and acceptance report (2026-12-09)

Every status below comes from a file or a run that exists. Paths are relative to this folder (it mirrors the original project layout, so the scripts run from here). Nothing here is a synthetic or replayed result presented as a physical test.

## 1. Completed-work inventory

| Component | Status | Evidence path | Test performed | Result | Remaining |
|---|---|---|---|---|---|
| AXI4-Lite slave / register bank / FIFO | COMPLETED AND VERIFIED | `rtl/axi4_lite_slave.v`, `register_bank.v`, `sync_fifo.v`; `reports/simulation/summary.txt` | xsim regression re-run 2026-12-09 10:36 (`sim/run_all.ps1`) | 12 of 12 PASS, 0 errors (FIFO 228 + 12183 checks, AXI 67 + 8536) | none |
| Eight RO sensors, counters, prescalers | COMPLETED AND VERIFIED | `rtl/ro_cell.v`, `ro_sensor.v`, `ro_scan_ctrl.v`; `data/hardware/pilot/first_power_on.log` | simulation (`tb_ro_monitor` 58 checks) and physical scans | all 8 run, 113-126 MHz, repeatable | cause of the 10 % day-to-day baseline shift is unexplained |
| Sensor monitor and snapshot | COMPLETED AND VERIFIED | `rtl/monitor_axi_slave.v`; `reports/fault_injection*.txt` | simulation, fault injection, board | 21 of 21 and 15 of 15 injected faults caught; 119600-sample run, no fault flag | none |
| T1, T2, T3, T4 RTL and behaviour | COMPLETED AND VERIFIED (forced activation) | `rtl/trojan_*.v`, `trojan_ctrl.v`; `reports/simulation/tb_trojan*.log` | simulation and board with firmware-forced activation | see section 3 | natural trigger sequences were not tested on the board |
| T3 BRAM configurations | COMPLETED AND VERIFIED (synthesis) | `reports/synthesis/ctrl_trojan_t3_{4,8,16,32}_utilization.rpt` | synthesis | 4, 8, 16, 32 BRAM tiles, timing met in each; shipped bitstream uses 32 | only the 32 configuration was run on the board |
| Vivado project / block design / bitstream | COMPLETED AND VERIFIED | `bd_pynqz2_v2/ht.xpr`, `approved_bitstream/system_wrapper.bit` | run logs, `system.hwh`, board programming | PYNQ-Z2, XC7Z020-1CLG400C, 0 errors, 0 critical warnings, bitstream loads and runs | none |
| Timing and utilization | COMPLETED AND VERIFIED | `reports/recheck_20261209/timing_summary.rpt` | re-generated today from the routed checkpoint | WNS +0.920 ns, WHS +0.018 ns, 0 failing endpoints, LUT 3.46 %, FF 9.62 %, BRAM 22.86 % | hold margin is thin (18 ps) |
| CDC | PARTIALLY COMPLETED | `reports/recheck_20261209/cdc.rpt`, `docs/Hardware_Implementation_Audit.md` | `report_cdc` re-run today | unchanged: CDC-7 208 critical, CDC-15 200 warnings, all in the sensor path, protected by the scan protocol (oscillator stopped, 16-clock wait); no mis-count seen on the board | not tool-clean; needs a written waiver or a synchronizer redesign |
| Vitis platform, ARM firmware, UART0 | COMPLETED AND VERIFIED | `vitis/ws/plat`, `sw/ps_collect.c`, `vitis/ws/collect/build/collect_pilot.elf`, `collect.elf` | build and board execution | UART0 on MIO 14-15 at 115200; records parse with 0 bad checksums | flaky xsdb start-up on some power-ups, cause unknown (USB replug workaround) |
| Real hardware datasets | COMPLETED AND VERIFIED | `data/hardware/{train,validation,test}.csv`, `normal_long/`, `pilot/`, `raw/` | audit script (section 2) | 4800 / 2400 / 96000 rows, one board, no leakage, no duplicates | one board only |
| Synthetic datasets | COMPLETED AND VERIFIED (labelled) | `data/simulated/` (`source = synthetic`) | audit | kept separate, never mixed with hardware | not for hardware claims |
| GMM (features B, K 3, full covariance) | COMPLETED AND VERIFIED | `reports/hardware_model_calibrated_block/gmm.joblib`, `gmm.json`; `python/gmm_model.py` | trained on 4800 normal training rows, K chosen from 1..4 on validation, threshold = 1 % quantile of validation | K = 3 (not 4), threshold -15.447; normal FPR 0.011 raw, 0.000 filtered | see limits in section 3 |
| Calibration | COMPLETED AND VERIFIED | `calibration.json`, `python/evaluate_calibrated.py`, `docs/First_Hardware_Results.md` sections 8, 9, 9.1 | block calibration, rolling re-calibration | 12-08 normal run alarm rate 0.069 once-calibrated, 0.000 with tau 10000 | tau tuned on the same data |
| Trojan identification | COMPLETED AND VERIFIED (offline), PARTIAL (live) | `identify.joblib`, `reports/hardware_evaluation_calibrated_block/summary.txt` | leave-one-session-out, 3 sessions | F1 T1 0.942, T2 0.897, T3 0.952, T4 1.000 | live demo named the T1 block "T2, T3" |
| UART receiver and live detector | COMPLETED AND VERIFIED | `python/collect_uart.py`, `python/detect_live.py` | live board run 2026-12-09 | 1800 scored, 0 skipped, 0 bad checksum (`data/hardware/raw/demo_live_20261209.log`) | none |
| Live dashboard | COMPLETED AND VERIFIED | `python/dashboard_live.py`, `data/hardware/runs/20261209_112424_live/` | live run on the board 2026-12-09 11:24 (bitstream and `collect_pilot.elf` loaded with `scripts/run_demo.tcl`), plus replay tests; second instance refused | 2000 lines, 1800 scored, 0 invalid; window, files, graphs and report produced; report and graph opened automatically | none |
| Natural (unforced) Trojan triggers | NOT IMPLEMENTED (as a test) | - | - | - | needs the documented trigger sequences on the board |

## 2. Dataset audit (script output, real files)

| file | rows | source | sessions | conditions | duplicates | fault | bad counts | label -1 |
|---|---|---|---|---|---|---|---|---|
| hardware/train.csv | 4800 | hardware | s0-s5 | normal | 0 | 0 | 0 | 0 |
| hardware/validation.csv | 2400 | hardware | s6-s8 | normal | 0 | 0 | 0 | 0 |
| hardware/test.csv | 96000 | hardware | s9-s11 | normal and 9 Trojan combinations, 9600 each | 0 | 0 | 0 | 7937 |
| hardware/pilot/pilot_normal_train.csv | 800 | hardware | s0 (12-07 pilot) | normal | 0 | 0 | 0 | 0 |
| hardware/pilot/pilot_trojans_test.csv | 2000 | hardware | s0 | normal, T1, T2, T3, T4 (400 each) | 0 | 0 | 0 | 442 |
| hardware/normal_long/normal_long_20261208.csv | 120000 | hardware | s0 (12-08) | normal | 0 | 0 | 0 | 0 |
| simulated/*.csv | 4800 / 2400 / 10400 | **synthetic** | train0-5, val0-2, test0-2 + hot | - | 0 | 0 | 0 | 0 |

- No shared sessions or records between train, validation and test (checked). The pilot and long-run files reuse session label `s0` but share no record with the main splits.
- "label -1" rows are samples whose Trojan state changed during the scan; they are dropped from scoring, not errors.
- Training uses normal rows only. Test holds the Trojan rows. Class balance in test is exactly equal per condition.
- `data/hardware/README.txt` in the original still says the folder is empty; it is out of date (left unchanged; this copy has the corrected text).

## 3. Evaluation facts (from `reports/hardware_evaluation_calibrated_block/summary.txt`)

Detection (GMM anomaly, 3-of-5 filter, test sessions s9-s11, forced activation): normal 0.000; T1 0.964; T2 0.789 (with FPR 0.323 on its own idle samples); T3 0.994; T1+T3 0.995; T4 from sensors 0.438. T4 is decided by the FIFO read-back rule (23553 of 23553 armed samples had a mismatch, 0 of 10800 normal). Identification F1: T1 0.942, T2 0.897, T3 0.952, T4 1.000; exact set match 0.875.
Live demo 2026-12-09 (`data/hardware/raw/demo_live_20261209.log`, 1800 samples): normal 0.000, T1 0.995, T2 0.610, T3 0.995, T4 0.110 from sensors, T4 FIFO data alarm 1.000. Second live run with the dashboard (`data/hardware/runs/20261209_112424_live/report.md`): normal 0.000, T1 0.995, T2 0.657, T3 0.995, T4 0.048 from sensors, T4 FIFO data alarm 1.000; T1 was again named "T2, T3" (326 of 400) and T3 and T4 were named correctly.
Limits: one board; Trojans forced by firmware on a schedule; the test sessions were looked at twice (per-session, then per-block calibration); the tau of the re-calibration was tuned on the same data; no independent Trojan sessions on another day.

## 4. Software acceptance

| Item | Result | Evidence |
|---|---|---|
| Dataset audit | PASS | section 2 |
| Dataset preparation | PASS | `data/hardware/{train,validation,test}.csv`, leakage checked |
| Feature extraction | PASS | `python/preprocess.py`; used by every run below |
| GMM training | PASS | `reports/hardware_model_calibrated_block/gmm.json` |
| Threshold calibration | PASS | threshold -15.447, normal FPR 0.011 |
| Trojan identification | PASS (offline), live naming of T1 FAIL | `summary.txt`; `demo_live_20261209.log` |
| UART receiver | PASS | live run, 0 bad checksum |
| Live detector | PASS | live run |
| Dashboard | PASS (live on the board and on replay) | `data/hardware/runs/20261209_112424_live/` |
| Software acceptance overall | PASS with the limits in section 3 | |

## 5. Final acceptance conditions

| # | Condition | Result | Evidence | Note |
|---|---|---|---|---|
| 1 | RTL and simulation verified | PASS | `reports/simulation/summary.txt` | 12 of 12 |
| 2 | Eight RO sensors give readings | PASS | `first_power_on.log` | |
| 3 | Four Trojans tested | PASS (forced only) | test.csv, demo log | natural triggers not tested |
| 4 | GMM training and evaluation verified | PASS | section 3 | K = 3, not 4 |
| 5 | Python detection works | PASS | live run | |
| 6 | UART communication works | PASS | live run | |
| 7 | Dashboard displays actual measurements | PASS | `data/hardware/runs/20261209_112424_live/` | live UART, REAL FPGA DATA label |
| 8 | Anomaly and alarm visible | PASS | `dashboard.png`, `results.png` in the same folder | |
| 9 | Identification performance documented | PASS | section 3 | live T1 naming was wrong |
| 10 | CDC and timing reviewed | PASS (reviewed), CDC not resolved | `reports/recheck_20261209/` | 208 / 200 unchanged, hold 18 ps |
| 11 | Reports and graphs saved | PASS | `data/hardware/runs/*`, `reports/` | |
| 12 | One organized folder | PASS | this folder | |


---
# UPDATE 2 (2026-12-09, afternoon): Vivado GUI verification, natural triggers, ML study

## Vivado 2025.2 (existing project `bd_pynqz2_v2/ht.xpr`, opened in the GUI; nothing modified; backups in `backup_pre_vivado_gui/`)
| Item | Result | Evidence |
|---|---|---|
| Block design shown and validated | PASS | `reports/vivado_gui_20261209/screenshot_01_block_design.jpg`, `block_design.svg/.pdf`, `bd_verification.txt` (validate_bd_design OK): ps7, proc_reset, axi_ic, ht_detect; FCLK_CLK0 100 MHz to all clocks; peripheral_aresetn to all resets; DDR and FIXED_IO external; UART0 MIO 14-15 115200 |
| Address editor | PASS | `screenshot_02_address_editor.jpg`: controller 0x43C00000 4K, monitor 0x43C10000 4K, matches firmware |
| Synthesis / implementation status | PASS | synth_1 and impl_1 "write_bitstream Complete" (project run status), bitstream 12-02 00:35 used for all hardware data |
| RTL hierarchy and resources | PASS | `utilization_hierarchical.rpt`: ht_detect 1295 LUT, 9523 FF, 32 RAMB36 (controller 801 LUT / 8676 FF / 32 BRAM, monitor 493 LUT / 847 FF); total 1840 LUT, 10237 FF, 32 BRAM, 0 DSP |
| Timing | PASS | `timing_summary_gui.rpt`: WNS +0.920 ns, WHS +0.018 ns, 0 failing endpoints of 22675, "all user specified timing constraints are met" |
| DRC | PASS (warnings only) | `drc.rpt`: LUTLP-2 x8, PDRC-153 x8 (intentional oscillator loops), PLHOLDVIO-2 x8, REQP-1839 x20, RTSTAT-10, CHECK-3 |
| CDC | PASS for protocol, NOT CLEAN in the tool | `CDC_AND_HOLD_ANALYSIS.md`: the 408 findings are two signal groups (shared async clear, counter capture); protocol verified by new `tb/tb_cdc_protocol.v` (7841 checks, 0 errors; mutation SETTLE=4 gives 64 errors). Not suppressed |
| Hold margin 18 ps | PASS, no change | worst path is a T2-bank shift register FF-to-FF; ten worst slacks +0.018..+0.032 ns |
| T3 BRAM 4/8/16/32 | PASS (synthesis) | existing `reports/synthesis/`, not re-run: no evidence of a problem; only 32 run on the board |
| Timing summary window in the GUI | NOT CAPTURED | the GUI report window did not finish; the same numbers come from the saved report files |

## Board
| Item | Result | Evidence |
|---|---|---|
| Programming, UART, RO readings, live dashboard (forced) | PASS | `data/hardware/runs/20261209_112424_live/` (earlier in this report) |
| NATURAL trigger T1-T4 (ACT_MODE.FORCE = 0, same bitstream, xsdb only) | PASS, 22 of 22 checks | `data/hardware/raw/natural_trigger_test_20261209.log`, `scripts/natural_trigger_test.tcl`. Each Trojan stayed ARMED with no sequence, stayed ARMED after a wrong sequence (negative control), and reached ACTIVE (T4: TRIGGERED, then corrupted pushes 0xC3 -> 0xC2) after exactly the specified sequence: T1 0xDE,0xAD; T2 32nd pop; T3 4th overflow; T4 0x5A at level >= 8. RO counts changed by -33..-172 (T1), -77..-217 (T3), about 0 to +10 (T2), about 0 (T4) |
| Natural trigger with the ARM firmware and dashboard running | NOT TESTED | the natural test used register access, not the firmware loop |
| Independent second board, temperature/voltage sweep | NOT TESTED | one board only |

## ML (anomaly GMM K=3, threshold -15.447 unchanged; identification model unchanged)
* **Why T1 is named "T2, T3" live:** T1's effect on RO3 was -13.8 sigma on 12-07 and -1.7 to -2.4 sigma on 12-09 (live A and B); other sensors agree. The classifier learned the 12-07 pattern, so a 12-09 T1 looks like T2 (`reports/final_graphs_20261209/06_t1_t2_effect_size.png`, `reports/identification_study_20261209/study.txt`). This is a day-to-day change of the Trojan's own signature, not a coding error. Anomaly detection of T1 is unaffected (0.995).
* **Tried:** amplitude-augmented training (M1). LOSO on 12-07: no gain overall (T1 exact match 0.90 to 0.84); live runs A (selection) and B (final test, looked at once): T1 still never named T1 (M1 names it T2 in 399 of 400), T3 precision improved 0.40 to 0.71. **Not adopted**: it does not fix T1 and trades T1 accuracy. Shipped model kept.
* **Result to report honestly:** identification generalises across days for T3 (recall 1.00, but T1/T2 samples are sometimes named T3) and T4 (FIFO rule, F1 1.00); T1 live F1 0.00; T2 live F1 0.61-0.63. Fixing T1 needs labelled T1 data from several days, not threshold tuning.
* **Why T2 looks weak:** T2 sends a byte bit by bit, so the payload is on only in some sample windows; the per-sample anomaly rate is capped near 0.6-0.7 (12-07 raw 0.70, live 0.58-0.64). **Adopted (validation-supported):** an additional slow 3-of-20 alarm. T2 3-of-20 = 0.994 on 8707 12-07 samples and 0.994 on both live runs; false alarms 0.000 on validation and 12-09 normal blocks, 0.0007 over 119800 normal samples of the 12-08 run with rolling re-calibration (`slow_alarm_normal_long.txt`); WITHOUT re-calibration the 3-of-20 alarm gives 0.344 on that long run, so it must be used with `--recal-tau`. The re-calibration constant was tuned on that same run, so 0.0007 is not an independent number. Added to `python/dashboard_live.py` (column `alarm_3of20`, text panel line "SLOW"); the 3-of-5 alarm and everything else are unchanged.
* **Graphs (each titled with its data source):** `reports/final_graphs_20261209/01..06_*.png`: score distributions with threshold, RO0-RO7, anomaly timeline, detection rates and T4 sensor vs FIFO alarm, confusion matrix with precision/recall/F1, T1/T2 effect sizes. Script `python/make_final_graphs.py`.

## Updated acceptance (three areas)
| Area | Result |
|---|---|
| Vivado: block design, RTL integration, synthesis, implementation, timing, CDC reports | PASS (CDC findings remain, explained and simulated, not suppressed; GUI timing window not captured) |
| PYNQ-Z2: programming, RO readings, UART, normal and T1-T4 tests | PASS forced (live dashboard) and PASS natural (register-level, 22 of 22); NOT TESTED: natural trigger through firmware, second board |
| Python/ML: GMM, anomaly detection, dashboard, graphs | PASS; identification: T3 and T4 PASS, T2 PARTIAL, **T1 FAIL across days (live F1 0.00)** |
The project is demonstrable, but it is not "complete" in the sense of every item passing: T1 identification, a clean CDC report and a second board remain open.

---
# UPDATE 3 (2026-12-09, 15:00): items closed after the previous update

| Item | Result | Evidence |
|---|---|---|
| Vivado GUI timing summary screenshot | PASS | `reports/vivado_gui_20261209/screenshot_03_timing_summary.jpg` (project reopened, impl_1 opened, WNS +0.920, WHS +0.018, WPWS +1.000, 0 failing endpoints, "All user specified timing constraints are met") |
| Natural triggers through the ARM firmware + live dashboard (FORCE bit 0) | PASS for T1, T2, T4 trigger; T3 NOT run in firmware | `data/hardware/runs/20261209_150226_live/` (raw.log, scores.csv, report.md, dashboard.png, results.png). New firmware option `PILOT_MODE 3` (`sw/ps_collect.c`, ELF `vitis/ws/collect/build/collect_natural.elf`); backup `backup_pre_natural_fw/`; dashboard `--activation natural` only changes the label. Firmware log: `TSTAT` after the sequence shows T1 ACTIVE (0x...3), T2 ACTIVE (0x18 field), T4 TRIGGERED (0x...400) |
| T3 natural in firmware | NOT TESTED (blocked) | T3's trigger is 4 rejected writes to a full FIFO. On the bare-metal A9 the first rejected write gave an AXI SLVERR abort and hung the program (seen in the first natural run, 1147 samples then no more). The firmware skips the T3 block and says so. T3 natural trigger remains verified through xsdb (22 of 22, earlier log) |
| Same-day identification (train on 12-07 + live A, test on live run B) | T1 identification works once the model has seen that day's T1 | `reports/identification_study_20261209/sameday_signature_test.txt`: 12-07 + live A: T1 F1 0.99, T2 F1 0.98 (precision) but exact-set match T2 only 0.16, T3 precision 0.59, T4 1.00. Live A only: T1 1.00, T3 1.00, T4 1.00, T2 recall 0.10. Runs A and B are the same day, same board, same schedule, so this is NOT an independent test of cross-day generalisation; it proves the T1 failure is the day shift, not the features |

## Natural run, result by Trojan (REAL FPGA DATA, natural activation, firmware-driven)
| scheduled | 3-of-5 alarm | slow 3-of-20 | raw anomaly | note |
|---|---|---|---|---|
| normal | 0.000 | 0.000 | 0.000 | 200 scored |
| T1 (0xDE,0xAD) | 0.995 | 0.995 | 1.000 | named "T2, T3" (same day-shift as in the forced run) |
| T2 (32 pops) | 0.165 | 0.605 | 0.175 | much weaker than the forced run (0.58-0.64 raw). Natural T2 is active only after the 32nd pop and the firmware's later workload does not repeat the 32-pop sequence, so the payload is on only part of the block |
| T4 (0x5A, level >= 8) | 0.005 | 0.043 | 0.015 | the natural T4 corrupts only the next 4 pushes after the trigger, then goes idle; the sensors do not see it and the firmware workload's read-back check rarely hits a corrupted byte (FIFO data alarm 0.003). The forced T4 (corrupts every push) is detectable by the FIFO rule; the natural one-shot is not caught by this workload |

Honest reading: natural activation is a harder, different problem from forced activation. Detection of natural T1 is as good as forced; natural T2 and T4 are poorly detected by this monitor, which was designed and calibrated with forced activation. To catch a natural T4 the firmware would have to run its read-back check on the 4 bytes pushed right after the 0x5A push; that is a firmware change not made today.

## Final status (replaces the table in UPDATE 2 where different)
| Area | Result |
|---|---|
| Vivado | PASS (GUI timing screenshot now captured). CDC: protocol verified, tool findings remain (documented, not suppressed) |
| PYNQ-Z2 | PASS: programming, UART, RO0-RO7, forced T1-T4, natural T1/T2/T4 through firmware, natural T1-T4 through xsdb (22/22). NOT TESTED: natural T3 through firmware (SLVERR abort), second board |
| Python/ML | PASS: anomaly detection of forced T1/T2/T3, T4 by FIFO rule. FAIL: cross-day T1 identification. PARTIAL: natural T2 and natural T4 detection |
The project is not complete in the sense of "everything passes".

---
# UPDATE 4 (2026-12-09, 15:20): natural triggers made recurring, with a disarmed control

Change (firmware only, same bitstream, separate ELFs, backups in `backup_pre_natural_fw/`): in natural mode the documented trigger sequence is repeated every 20 workload iterations during the block, and the T4 sequence also pushes the 4 bytes after `0x5A` and reads all 13 bytes back. `PILOT_MODE 3` = armed natural, `PILOT_MODE 4` = control (same sequences, Trojans NOT armed). ELFs: `vitis/ws/collect/build/collect_natural2.elf`, `collect_natural_control.elf`.

| Run (REAL FPGA DATA, UART COM6) | folder |
|---|---|
| natural, armed, recurring | `data/hardware/runs/20261209_151352_live/` |
| control, sequences with Trojans disarmed | `data/hardware/runs/20261209_151615_live/` |
| earlier single-shot natural | `data/hardware/runs/20261209_150226_live/` |

| condition | single-shot (3-of-5) | recurring, armed (3-of-5 / FIFO alarm) | control, disarmed (3-of-5) |
|---|---|---|---|
| normal | 0.000 | 0.000 | 0.000 |
| T1 | 0.995 | 0.995 | 0.000 |
| T2 | 0.165 | 0.995 | 0.000 |
| T4 | 0.005 | 0.995 sensor, FIFO data alarm 0.988 | 0.000 |

Reading: with the sequence repeated, natural T2 and T4 are detected as well as forced ones, and the control shows that the repeated sequences alone cause no alarm (raw anomaly 0.003-0.010), so the detection comes from the armed Trojans. T4 is also caught by the firmware read-back (0.988). Identification of T1 is still "T2, T3" (day shift). T3 is still not run in firmware (SLVERR abort). Caveat: the repeat interval (20 iterations) was chosen once and not tuned; this is one board, one run per condition, same day as calibration.

## Final status
| Area | Result |
|---|---|
| Vivado | PASS (block design, address map, synthesis/implementation, timing incl. screenshot, DRC, utilization). CDC: protocol verified in simulation, tool findings remain and are documented, not suppressed |
| PYNQ-Z2 | PASS: programming, UART, RO0-RO7, forced T1-T4, natural T1, T2, T4 through firmware (armed vs control), natural T1-T4 through xsdb (22/22). NOT TESTED: natural T3 through firmware (AXI SLVERR abort on bare metal), second board, temperature sweep |
| Python/ML | PASS: anomaly detection, T4 FIFO rule, dashboard, graphs. FAIL: cross-day T1 identification (needs labelled T1 data from other days). T2 sensor detection needs the slow 3-of-20 alarm for forced runs |
Not claimed complete: a clean CDC tool report, cross-day T1 identification, natural T3 in firmware, second board.

---
# UPDATE 5 (2026-12-09, 15:40): CDC exception removed, design rebuilt and verified on the board

Details: `reports/cdc_rebuild_20261209/README.md`. Summary: blanket `set_clock_groups -asynchronous` removed; two `set_max_delay -datapath_only 10 ns` constraints on the two real crossings; timing met (WNS +0.820, WHS +0.015); only those crossings excepted; new bitstream programmed (user-approved), forced demo, natural demo and the 22-check natural test all pass, sensor means within 0.11 % of the old build. The old bitstream/constraints/checkpoint are in `backup_pre_cdc_change/`.

| Item | Result |
|---|---|
| CDC constraint hygiene | PASS: no blanket exception; crossings bounded and timed |
| CDC tool report | NOT CLEAN: 408 findings remain (still listed, now with a constraint). Needs a synchroniser/handshake redesign to reach zero; protocol verified in simulation instead |
| Rebuild + hardware re-verification | PASS |
Open items now: zero-finding CDC report, cross-day T1 identification, natural T3 in firmware (SLVERR), second board.

---
# UPDATE 6 (2026-12-09, 16:00): separate board status dashboard

New `python/board_dashboard.py` and `board_dashboard.html` (web, live): board data path, FPGA floorplan with the 8 sensors and the Trojan payload region, T1-T4 hardware flags (disarmed / armed / payload active), anomaly and alarms, likely Trojan, T4 FIFO alarm, temperature, VCCINT, RO0-RO7 traces, event log. Details and limits: `reports/board_dashboard_20261209/README.md`.

| Item | Result |
|---|---|
| Live board status dashboard (separate) | PASS: tested with a replay (labelled) and two live runs on the board; T1 and T4 payload flags and alarms shown correctly in the screenshots |
| Locating the Trojan from the sensors | NOT CLAIMED: the dashboard shows where the payload banks were placed; sensor deviations are global |
