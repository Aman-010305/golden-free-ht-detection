

## UPDATE 7 (2026-12-09): manual activation, circuit view, simulation next to the board, golden comparison

What was added
- python/board_dashboard.py/.html: manual control (forced F1-F4, natural N1-N4, disarm, re-calibrate), circuit view with a red "TROJAN FOUND" mark per Trojan, floorplan drawn from the real Vivado placement (reports/placement_variants/floorplan_A.json, made by scripts/dump_placement.tcl + python/make_floorplan.py), anomaly statistics (false-alarm and detection rates), Vivado-simulation panel and golden-comparison panel.
- sw/ps_collect.c PILOT_MODE 5 (interactive firmware, UART command polling) -> vitis/ws/collect/build/collect_interactive.elf. scripts/run_interactive.tcl loads any bitstream + ELF.
- tb/tb_trojan_all.v + sim/wave_trojan_all.tcl: xsim run of the natural trigger sequence of T1-T4 and all four forced: 14 checks, 0 errors (reports/simulation/tb_trojan_all.log). python/make_sim_vs_board.py compares it with the board's natural-trigger test (22/22): T1-T4 all match.
- python/golden_compare.py (software only, recorded data): golden-free GMM false alarms 0.000, detection T1 0.995 / T2 0.720 / T3 1.000 / T4 1.000; golden-reference with a same-session golden 0.000 / 0.995 / 0.820 / 1.000 / 1.000 (similar); golden from 2026-12-07 false-alarm 0.990 (golden-free is better). The golden chip is EMULATED by Trojan-free data: no Trojan-free bitstream was run on the board.
- constraints/ro_sensors.tcl: HT_TROJAN_POS presets A (default, unchanged), B, C; scripts/build_variant.tcl builds variants in sibling folders. Variant B, C and a Trojan-free golden bitstream were BUILT (bd_pynqz2_v2_posB/_posC/_golden) but NOT programmed or measured: hardware work was stopped on request, so "change Trojan position" is implemented in the dashboard but only bitstream A has been tested on the board. Placement results of B/C have not been dumped either.

Findings reported honestly
- Why many anomalies: the demo/replay forces a Trojan for 1600 of 1800 samples. With nothing activated the live false-alarm rate was 0 (idle 60 s after calibration: 0 of 8852 samples).
- Interactive board test (bitstream A): commanded mask, armed and payload status follow the buttons within ~1 s; the firmware prints the real mask in each record. Lone UART command bytes were sometimes missed, so the dashboard now sends each command three times (commands are idempotent).
- Limitation found: RO3's level stepped by about +105 counts after the first Trojan activation after boot (41555 -> 41660) and stayed; the calibration done before that makes the detector alarm continuously with no Trojan until "Re-calibrate (Trojans off)" is used (the automatic drift tracker only adapts while not alarming). Fix for a deployment would be a calibration taken after a warm-up activation, or periodic recalibration at known-clean times.
- The controlled F/N activation series through the dashboard was therefore affected by this latch; the per-Trojan identification there was not reliable and is NOT claimed. Detection and identification numbers in this report are those of the recorded pilot (UPDATE 3-6).
- The simulation cannot show the sensor droop; it shows states, triggers and the T4 data corruption bit-for-bit as on the board.

## UPDATE 8 (2026-12-10): live board run in Vivado, Trojan positions B/C and a real golden chip on the board

Live board results shown in the Vivado simulator
- tb/tb_live_replay.v + sim/wave_live_replay.tcl + python/live_to_sim.py: a recorded live run (scores.csv) is replayed in xsim. The waveform shows what was commanded, the monitor's verdict from the board (TROJAN_DETECTED, which_trojan text such as "T1 DETECTED", found_mask, 3-of-5 / slow / FIFO alarms, GMM score), the board's Trojan status bits, and the real RTL driven with the same commands (sim_T1..T4_state). Dashboard button "Open this live run in Vivado simulation" does the same.
  python python\live_to_sim.py data\hardware\runs\<run>\scores.csv --gui
- Run 20261210_112026_board (24233 samples, 15 commands): simulated armed state = board armed state on all samples (0 mismatches). Screenshots: reports/live_vivado_20261210/vivado_live_run_full.jpg, vivado_live_T1_detected.jpg, vivado_live_T4_detected.jpg; log/json live_replay_20261210_112026_board.*
- Fixes: xelab -debug all; the sample count is read from live_n.mem (a generic changed the scope name and broke the wave script).

Live interactive run on bitstream A (20261210_112026_board, re-learn after each disarm)
| condition | samples | alarmed (3-of-5) | named correctly |
| normal | 19192 | 0.000 | - |
| T1 | 1414 | 0.996 | T1 in all alarms |
| T2 | 1923 | 0.739 (0.99 incl. slow alarm) | T2 always included |
| T3 | 1120 | 0.998 | T3 |
| T4 | 584 | 0.985 | T4 |

Trojan positions A, B, C and a Trojan-free golden bitstream, measured on the same board
(scripts/variant_session.ps1 -Variant A|B|C|golden: program, calibrate, idle, F1..F4 forced 10 s each with re-learn; python/variant_compare.py)
Runs: A 20261210_121354_board, B 20261210_121009_board, C 20261210_120236_board, golden 20261210_120623_board.
| position | false alarms (normal) | T1 | T2 | T3 | T4 | detection counts 3-of-5, slow or FIFO alarm |
| A (X26-65, Y0-74) | 0.0003 | 0.998 | 0.998 | 0.998 | 1.000 |
| B (X70-109, Y84-149) | 0.0001 | 0.998 | 0.998 | 0.998 | 1.000 |
| C (X70-109, Y0-74) | 0.0000 | 0.998 | 0.998 | 0.998 | 1.000 |
| golden (no Trojan) | 0.006 | commands have no effect: alarm 0.02-0.11 in those periods, TSTAT armed = 0 |
- Detection does not depend on where the Trojan is placed.
- The sensor pattern follows the position (mean RO change with T2 on): A: RO1 -106, RO0 -82 (left sensors); B: RO4 -188, RO5 -158 (top-right sensors); C: T1 strongest on RO7 -145. The golden chip shows no change (< 6 counts). Plot: reports/position_variants_20261210/variant_signatures.png. Floorplans from the routed designs: reports/placement_variants/floorplan_B.json, floorplan_C.json.
- Naming T1 vs T2 is weaker at B and C (the identification model was trained on position A data); T3 and T4 are named at every position.

Golden chip comparison with REAL golden hardware
- Clean (all Trojans off) sensor means minus the golden chip: A up to -3209 counts (RO1), B -3066 (RO4), C -1551 (RO7); golden noise is about 5-6 counts. A golden-reference detector (any RO outside golden mean +- 4 sigma) therefore flags 100 % of samples of each infected chip, even while the Trojan is dormant.
- Interpretation: the shift appears on the sensors next to the Trojan region, so it comes from the Trojan logic and its effect on placement/routing near the sensors. A golden reference can see this, but only if a trusted golden chip of the same build exists, and it cannot separate this shift from build-to-build or chip-to-chip shifts (earlier: a golden from 2026-12-07 gave 0.99 false alarms on clean data).
- The golden-free GMM needs no golden chip and gives 0.998-1.000 detection with at most 0.0003 false alarms at all three positions: similar detection of activation, no golden needed. It does not detect a dormant (never-activated) Trojan; the golden-reference method does when a golden chip is available.

Problems found and fixed in this round
- Dashboard crashed when the board was reset (UART garbage, Windows code page): raw log now written as ASCII with replacement.
- After reprogramming, the dashboard had calibrated on the previous bitstream's stream and sent the first command during the 60 s warm-up (it was queued and lost). The dashboard now restarts calibration and clears old rows at the firmware's "I,streaming" line; the session script waits for it and resends a command until the board reports it applied. Invalid runs from before the fix (not used): 20261210_113637, 114402, 114814, 115130, 115513.
- Board left on bitstream A with collect_interactive.elf, dashboard running for variant A.
