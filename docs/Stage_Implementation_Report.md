# Stage Implementation Report: Stages 3-10

1 December 2026. Vivado 2025.2, part `xc7z020clg400-1`, 100 MHz.

**No FPGA board was connected. Nothing was measured on hardware. All detection results are from
synthetic data.**

## Status by level

| Stage | Implemented | Simulation verified | Synthesis verified | Placed and routed | Measured on hardware |
|---|---|---|---|---|---|
| 3 Trojans | Yes | Yes | Yes | Yes | **No** |
| 4 Verification | Yes | Yes | - | - | - |
| 5 RO sensors, monitor | Yes | Logic only (model oscillator) | Yes | Yes | **No** |
| 6 Integration | Yes | `tb_system` | Yes | Yes, timing met | **No** |
| 7 Data collection | Scripts | Parser tested with test lines | - | - | **No data** |
| 8 Preprocessing | Yes | Run on synthetic data | - | - | - |
| 9 GMM | Yes | Run on synthetic data | - | - | - |
| 10 Evaluation | Yes | Synthetic only | - | - | **No** |

## Inspection and decisions
- Existing design: AXI4-Lite slave (top) with register bank and 16 x 8 FIFO; baseline 123 LUT,
  198 FF. Sources before this work are saved in `backup_pre_stage3/`.
- Specification used: `Stage_A_Specification_v2.md`. It and the Stage B defaults (O1, O2, S1-S9)
  were never separately approved; they were applied as the documented defaults.
- Deviations: Trojan variant mask and a separate T2 bank (to allow combinations); per-variant status
  layout; GMM component count chosen on validation sessions, not BIC.
- Unresolved: **which chip is on the board** (`clg400` or ZedBoard `clg484`); no board definition
  installed; meaning of "golden-free" for your guide.

## Simulation results (`reports/simulation/`, logs and `.wdb` waveforms)

| Testbench | Checks | Errors | Result |
|---|---|---|---|
| tb_sync_fifo (existing) | 228 | 0 | PASS |
| tb_axi4_lite_slave (existing) | 67 | 0 | PASS |
| tb_sync_fifo_full (existing) | 12183 | 0 | PASS |
| tb_axi4_lite_slave_full (existing) | 8536 | 0 | PASS |
| AXI demo, Trojans built in, not armed | 67 | 0 | PASS |
| AXI full, Trojans built in, not armed | 8536 | 0 | PASS |
| tb_trojan (demo) | 16 | 0 | PASS |
| tb_trojan_full | 114 | 0 | PASS |
| tb_trojan_noforce | 108 | 0 | PASS |
| tb_trojan_off | 19 | 0 | PASS |
| tb_ro_monitor | 55 | 0 | PASS |
| tb_system | 16 | 0 | PASS |

The existing AXI testbenches show one tool warning each: the new `trojan_status` output is
unconnected in them. The testbench files were not edited.

**Fault injection** (`reports/fault_injection.txt`): 21 faults planted one at a time in copies of the
RTL; all 21 made a testbench fail. The first run missed two Trojan faults, and tests were added.

## Synthesis (out of context)

| Configuration | LUT | FF | RAMB36 | Latches | WNS at 10 ns |
|---|---|---|---|---|---|
| Slave, Trojans off | 123 | 198 | 0 | 0 | 5.774 |
| Slave, Trojans, T3 = 4 | 535 | 8645 | 4 | 0 | 2.258 |
| T3 = 8 | 586 | 8649 | 8 | 0 | 2.258 |
| T3 = 16 | 687 | 8657 | 16 | 0 | 2.258 |
| T3 = 32 | 873 | 8673 | 32 | 0 | 2.258 |
| Monitor with sensors | 496 | 847 | 0 | 0 | 2.698 |

0 errors, 0 critical warnings. Warnings are unused ports and, with Trojans off, constant status
bits. With Trojans off the slave is the same size as before.

## Full system, post-route (`reports/implementation/`)
PS7 + SmartConnect + reset + controller (Trojans, T3 = 32, force allowed) + monitor.

| Item | Result |
|---|---|
| Slice LUTs | 1880 (3.5 %) |
| Slice registers | 10280 (9.7 %) |
| Block RAM | 32 of 140 (22.9 %) |
| DSP / PL I/O pins | 0 / 0 |
| Setup / hold slack | +0.167 / +0.009 ns; all constraints met |
| Unrouted nets, latches | 0, 0 |
| Toggle flip-flops, T3 BRAMs | 8192, 32 present |
| Sensors | 8, each 7 LUT stages at the requested sites |
| Bitstream | Generated (not loaded; **no board preset**) |
| Power (tool estimate) | 1.7 W total; T1 +73, T2 +72, T3 +109 mW |

DRC: warnings only (8 allowed loops, 8 gated clocks, 8 hold-related notes, 20 RAMB36
async-control checks on the Trojan memories, 1 rule-limit and 1 no-load note).
CDC: 208 "critical" CDC-7 items are the asynchronous clears of the stopped sensor counters, and 200
CDC-15 items are the capture of stopped counts. They are intentional and **not waived in the tool**.

## Problems found and fixed
| Found by | Problem | Fix |
|---|---|---|
| Synthesis | T3 requested 32 BRAMs, built 16 (identical contents merged) | Unique data per block |
| Timing report | WNS -3.05 ns: AXI clock missing from the asynchronous clock groups | Added |
| Report review | Sensor inspection reported 0 stages (bad cell filter) | New `inspect_sensors.tcl` |
| Fault injection | Two behaviours untested | Tests added |
| Evaluation | BIC chose a model that fitted new sessions worse | Select on validation sessions |

## Detection results (synthetic only)
See [Performance_Evaluation.md](Performance_Evaluation.md). Depending only on the assumed effect
size, T1 ranges from undetectable to fully detected; T4 is never detected by construction. The
power estimate does not support the assumed T1/T3 ordering.

## Commands
```powershell
powershell -ExecutionPolicy Bypass -File sim\run_all.ps1
powershell -ExecutionPolicy Bypass -File sim\run_fault_injection.ps1
D:\Xilinx_Vivado\2025.2\Vivado\bin\vivado.bat -mode batch -source scripts\synth_reports.tcl
D:\Xilinx_Vivado\2025.2\Vivado\bin\vivado.bat -mode batch -source scripts\build_system.tcl
python python\evaluate.py
```
The Vivado commands write journals and logs in the current folder.

## Files
**Created**
- `rtl/`: trojan_ctrl, trojan_toggle_bank, trojan_bram_hammer, ro_cell, ro_sensor, ro_scan_ctrl,
  monitor_axi_slave
- `tb/`: tb_trojan, tb_trojan_full, tb_ro_monitor, tb_system
- `sim/`: run_all.ps1, run_fault_injection.ps1, wave_trojan.tcl
- `constraints/`: ro_sensors.tcl
- `scripts/`: synth_reports.tcl, build_system.tcl, inspect_sensors.tcl, power_estimate.tcl
- `python/`: common, generate_synthetic_data, preprocess, gmm_model, evaluate, collect_uart,
  requirements.txt
- `sw/`: ps_collect.c
- `data/`: simulated/ (synthetic), hardware/ (empty, with note)
- `reports/`: simulation, synthesis, implementation, evaluation, model, fault_injection.txt
- `docs/`: this report, Trojan_Design, Sensor_Architecture, Data_Collection_Guide,
  GMM_Implementation, Performance_Evaluation

**Modified:** `rtl/axi4_lite_slave.v`, `docs/register_map.md` (section appended), `README.md`.

**Untouched:** `rtl/register_bank.v`, `rtl/sync_fifo.v`, the four existing testbenches, both existing
wave scripts, `sim/README_simulation.txt`, the other existing documents and PDF, the Vivado project.

## Remaining tasks needing hardware or manual work
1. Read the chip marking; fix the part if it is `clg484`; install the board definition.
2. Rebuild with the board preset; load the bitstream.
3. Build `sw/ps_collect.c` in Vitis (syntax-checked only, with stand-in headers); `pip install pyserial`.
4. Check that each oscillator runs; measure its frequency, repeatability and temperature drift.
5. Run the pilot (T1 off/on) before the full collection.
6. Collect real data; retrain and re-evaluate.
7. Add the new files to your Vivado project if you want to run them from the GUI.
8. Not in scope here: fixed-point GMM inference in Verilog, UART detection output from the FPGA
   result, hardware sample logging.
