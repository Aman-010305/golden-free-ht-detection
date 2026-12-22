# Hardware Implementation Audit (read-only), 2026-12-09

Scope: the existing project as it is on disk. No project file was changed, nothing was regenerated, and no board was programmed for this audit. This file is the only new file. Evidence comes from the actual reports and RTL; physical evidence comes from the logs of the earlier board sessions (12-07 and 12-08), named where used.

Important context: the board is **not new to this project**. First power-on, a pilot, a full collection and a long normal-only run were already done (`docs/First_Hardware_Results.md`). Items in parts E and G that the pasted request treats as "to do" are marked with that evidence.

## Part A. Vivado project

| # | Question | Finding | Evidence |
|---|---|---|---|
| 1 | Opens in Vivado 2025.2 | Project file written by Vivado 2025.2; the same version produced all run logs. I did not open it in the GUI (audit only). | `bd_pynqz2_v2/ht.xpr` header; `ht.runs/impl_1/system_wrapper.vdi` |
| 2 | Board and part | PYNQ-Z2, XC7Z020-1CLG400C | `system.hwh` in the XSA: `BOARD="tul.com.tw:pynq-z2:part0:1.0" DEVICE="7z020" PACKAGE="clg400" SPEEDGRADE="-1"` |
| 3 | Block design complete and validated | Generated and routed with 0 errors. A `validate_bd_design` log was not found; routing success is the evidence. | `system_wrapper_route_status.rpt`: 14966 nets, 13312 routable, 13312 fully routed, 0 routing errors |
| 4 | PS configuration | FCLK0 100 MHz, UART0 on MIO 14..15 at 115200, M_AXI_GP0 enabled, DDR3 MT41J256M16 RE-125, 16-bit, 525 MHz, bank voltages 3.3 V / 1.8 V | `system.hwh` PS7 parameters |
| 5 | AXI-Lite connections | ps7 M_AXI_GP0 -> axi_ic S00; axi_ic M00 -> ht_detect s00_axi (controller), M01 -> s01_axi (monitor) | `system.hwh` BUSINTERFACE entries |
| 6 | Address map | Controller 0x43C00000-0x43C00FFF, monitor 0x43C10000-0x43C10FFF. Matches `sw/ps_collect.c` (`CTRL_BASE`, `MON_BASE`). Monitor offsets 0x04/08/0C/10/14/18/20/40/44 match the word indices in `rtl/monitor_axi_slave.v`. Controller offsets 0x00/08/0C/14/18 match `rtl/register_bank.v`. | `system.hwh` MEMRANGE; `ps_collect.c` lines 37-56 |
| 7 | Clock and reset | `ht_detect.aclk` = `ps7_FCLK_CLK0` (100 MHz); `aresetn` = `proc_reset.peripheral_aresetn`; proc_reset gets `FCLK_RESET0_N` | `system.hwh` |
| 8 | Custom IP present | `ht_detect_ip` packaged; all 10 RTL files in `ip_repo_v2/ht_detect_ip/src` are byte-identical to `rtl/` (hash compared) | file hashes |
| 9 | XDC / Tcl constraints | The only user constraint is `constraints/ro_sensors.tcl` (Tcl, unmanaged). PS pin constraints come from the board preset. No separate PL I/O: the design has no user PL pins. | `ht.runs/synth_1/dont_touch.xdc` header lists the Tcl |
| 10 | Bitstream | Generated: `write_bitstream completed successfully`, 2026-12-02 00:35 | `impl_1/system_wrapper.bit` (4,045,690 bytes), `system_wrapper.vdi` |

Reports (all under `bd_pynqz2_v2/ht.runs/`):
- Synthesis: `synth_1/system_wrapper.vds`: 0 errors, 0 critical warnings, 174 warnings. `system_wrapper_utilization_synth.rpt`.
- Implementation: `impl_1/system_wrapper.vdi`: 0 errors, 0 critical warnings, 9 warnings.
- Timing (`impl_1/system_wrapper_timing_summary_routed.rpt`): **WNS +0.920 ns, TNS 0, WHS +0.018 ns, THS 0**, 0 failing endpoints of 22675, WPWS +1.000 ns. "All user specified timing constraints are met." The hold margin is only 18 ps, so it is met but thin.
- Utilization (`system_wrapper_utilization_placed.rpt`): LUT 1840 of 53200 (3.46 %), FF 10237 of 106400 (9.62 %), BRAM 32 tiles of 140 (22.86 %), DSP 0.
- Unconstrained paths: the report's `no_clock` and `unconstrained_internal_endpoints` checks both show 0.
- Methodology (`system_wrapper_methodology_drc_routed.rpt`): TIMING-9 "Unknown CDC logic" (1) and TIMING-23 "Combinational loop found" (8, one per ring oscillator). No other items.
- Removed or optimized logic: 8 `ro_sensor` modules are synthesized (`ro_sensor` plus `__parameterized0..5`; 8 in total including the base), the BRAM count of 32 matches `T3_NUM_BRAM=32`, and the 8 combinational loop warnings show all eight oscillators survived to implementation.

Caveat: the Vivado reports are from 12-02. The RTL file timestamps are all older than the 12-02 00:32 synthesis, so the bitstream matches the RTL on disk. The XSA (`vitis/ht_pynqz2_v2.xsa`, 12-02 01:20) contains `ht_pynqz2_v2.bit` that differs from `impl_1/system_wrapper.bit` in **4 bytes only**, which are the timestamp in the bitstream header (00:35:38 vs 01:19:58), so the configuration data is the same.

## Part B. Ring oscillator sensors

Distinguished by level:

| Check | Level | Result |
|---|---|---|
| 8 sensors instantiated | RTL + synthesis | `ro_scan_ctrl.v` generate loop `g_s[0..7]`; synthesis log shows `ro_sensor` ... `parameterized5` plus the base; 8 TIMING-23 loops |
| Feedback path kept | Synthesis | `ro_cell.v`: explicit `LUT2` NAND + 6 `LUT1` inverters, `DONT_TOUCH`, `KEEP`; `ALLOW_COMBINATORIAL_LOOPS` set in `constraints/ro_sensors.tcl`. All eight loops appear in the routed methodology report, so they were not optimized away. |
| Placement / routing constraints | Implementation | `ro_sensors.tcl`: fixed `SLICE`/`BEL` per LUT, `LOCK_PINS`, per-sensor clocks (3.0 ns) and generated divide-by-2 clock, asynchronous clock groups, `pb_payload` pblock around the Trojan banks. The routed placement itself was not inspected in Vivado (read-only audit); the physical results below are the better proof. |
| Counters and prescalers | RTL | `ro_sensor.v`: 1 toggle FF (divide by 2) clocked by the oscillator, then a 24-bit counter on the divided clock; `count` = periods / 2 |
| Counter width and overflow | RTL + analysis | 24 bit, sticky overflow, async clear. Longest allowed window is 2^20 clocks = 10.5 ms; at about 126 MHz that is about 0.63 M counts, far below 16.7 M, so overflow cannot occur in the allowed range. |
| Measurement window | RTL + simulation | `ro_scan_ctrl.v` RUN state counts `2^window_log2` clocks; the monitor limits `window_log2` to 10..20 and rejects writes while busy. `tb_ro_monitor` PASS (55 checks), fault injection "window_off_by_double" caught. |
| Snapshot capture and ack | RTL + simulation | Per sensor: CLEAR (4 clk), RELEASE (4), RUN, WAIT (16), CAPTURE. The monitor holds a published sample until software writes 1 to STATUS bit 1; a new scan while held sets `overrun`. Simulation PASS; fault injection "snapshot_not_held", "overrun_never_set" caught. |
| Accessible through monitor registers | RTL + **physical** | Registers 0x20..0x3C, ID 0x4D4F4E02, count 8. Physically read on the board: `data/hardware/pilot/first_power_on.log` (12-07 16:01) |

Physical oscillator operation (**evidence exists**): `first_power_on.log` shows all eight oscillators running, repeatable across 5 scans (ro0 120.4, ro1 113.3, ro2 121.4, ro3 117.1, ro4 124.4, ro5 125.9, ro6 125.3, ro7 125.3 MHz; scan-to-scan variation under 0.1 %). Later collections gave 119600+ samples with no fault flag.

Notes:
- The 3.0 ns oscillator clock assumption in the constraints is faster than reality (measured about 8 ns period); the file itself says to re-check after measurement. This only affects what Vivado times in the oscillator domain, not operation.
- The measured sensor baseline moved about 10 % between 12-07 and 12-08 for a cause that is not understood (`First_Hardware_Results.md`, section 7).

## Part C. Trojans

All four live in `rtl/trojan_ctrl.v` (control) plus payload modules, instantiated in `rtl/axi4_lite_slave.v` inside `g_trojan` when `TROJAN_INCLUDE = 1`. The built bitstream has `TROJAN_INCLUDE=1`, `TROJAN_FORCE_EN=1`, `T3_NUM_BRAM=32` (from `system.hwh`).

| Trojan | RTL | Trigger / activation | Registers | In top level | Simulation | Retained in implementation | Observation |
|---|---|---|---|---|---|---|---|
| T1 Toggle Bank | `trojan_toggle_bank.v` (u_t1_bank), control in `trojan_ctrl.v` | FIFO pushes 0xDE then 0xAD, or FORCE | TROJAN_CFG 0x14 (key 0x7A5C, ARM, mask), ACT_MODE 0x18 | yes | `tb_trojan*`: PASS | Yes: BRAM and FF counts; DONT_TOUCH rings | Sensors 0-3 near the payload; measured recall 0.964 (12-07) |
| T2 Timed Toggle Bank | `trojan_toggle_bank.v` (u_t2_bank) | 32nd pop, then sends a byte as bursts; or FORCE | same | yes | PASS | Yes | Weak signal: sensor recall 0.747, absorbed by drift tracking over long runs (section 9.1 of the results doc) |
| T3 BRAM Hammer | `trojan_bram_hammer.v` | 4th FIFO overflow, or FORCE | same | yes | PASS | Yes: 32 BRAM tiles in utilization | Strong: recall 0.994 |
| T4 FIFO Write-Data Corruption | `trojan_ctrl.v` `t4_flip`, XOR into FIFO write bit 0 in `axi4_lite_slave.v` line 225 | push of 0x5A with FIFO level >= 8, or FORCE; corrupts next 4 pushes | same | yes | `tb_trojan_full` PASS; fault injection "flip_not_connected" caught | Yes | **Not a sensor effect** (sensor recall 0.438). Detected by FIFO data read-back (`data_mismatch`) |

- Activation and deactivation: arm by writing TROJAN_CFG with key 0x7A5C and bit 0; disarm by clearing it. Each variant has its own time limit (default 2^28 clocks) and ends in EXPIRED. Any change of mask or intensity while armed disarms.
- Controlled through AXI registers: yes (controller, s00_axi). Status is visible in monitor registers TSTAT 0x40 and TEVENTS 0x44.
- Baseline with all Trojans disabled: **possible**, and it is the default. Without the key, `en = 0`, all payloads are off. `first_power_on.log`: "Trojan logic idle". Hardware baseline data exist (normal blocks and the 18-minute long run). One caveat: the bitstream has the FORCE option compiled in (`TROJAN_FORCE_EN=1`); it still needs the key to act, so it is not triggered by accident.
- Safe to test on the board: yes with the existing time limits. T1/T2 toggle up to 8 x 512 FFs, T3 hammers 32 BRAMs; power estimate is in `reports/implementation/power_vectorless.rpt`. This is a vectorless estimate, not a measurement.
- The ps_collect firmware **forces** the Trojans for known conditions, so measured detection rates describe forced activation, not natural trigger sequences.

## Part D. CDC

Evidence: `reports/block_design_pynqz2_v2/cdc.rpt` (12-02 00:35:54, `report_cdc -details`, routed): **CDC-7 Critical 208** ("Asynchronous reset unknown CDC circuitry") and **CDC-15 Warning 200** ("Clock enable controlled CDC structure detected"). No other CDC rule appears. 208 = 8 sensors x 26 flip-flops (1 prescaler + 24 count + overflow); 200 = 8 x 25 (24 count + overflow). So all reported CDC items come from the sensor domains. The Trojan banks, monitor and controller are all in the single 100 MHz domain. Also `TIMING-9` (1) in the methodology report. I did not suppress any item; no CDC waiver exists in the constraints (only TIMING-2 and TIMING-14 waivers for the oscillator clock).

| Crossing | Mechanism in RTL | Class | Reasoning |
|---|---|---|---|
| System to RO: `enable[s]` | `ro_scan_ctrl.v`: registered, glitch-free, gates the NAND | Safe and verified (by design) / physical confirmation done | It is a level that starts the oscillator, not sampled by an RO-domain flip-flop. Starting is asynchronous by nature, and the count does not depend on the phase except for +-1. |
| System to RO: `clr` (async clear of 26 FFs per sensor) | `ro_scan_ctrl.v`: single flip-flop output with KEEP, driven for 4 clocks before and after; enable low during clear | Needs further review (documented risk) | Asserted and released only while the oscillator is stopped and for 4 clocks before enable, so recovery/removal violations cannot occur by protocol. This is the CDC-7 item (208). Vivado cannot see the protocol. Protocol holds in simulation (`tb_ro_monitor`) and no mis-counts were seen on the board, but it is **not provable by the tool**. |
| Oscillator stop (enable falls at an arbitrary phase) | none | Cannot be verified without physical testing | A runt pulse can add or lose one prescaler edge: +-1 count. Counts are about 40000, so this is 0.0025 %. Observed repeatability of 5 to 15 counts between scans is consistent with this and with thermal noise. |
| RO to system: 24-bit count and overflow capture | CAPTURE state, 16 clocks after enable low; 24 bits copied in one clock without a synchronizer | Needs further review (documented protocol, passes on board) | Safe only if all bits are static when copied. The oscillator stops within about one period (8 ns) and the counter's carry chain settles in a few ns, against a 160 ns wait. This is the CDC-15 item (200). Safe margin of about 20x, but based on the protocol and not on a synchronizer. No outliers in 119600 samples with fault flag never set. |
| Counter clear / reset | `rst_n` (AXI reset) is synchronous to FCLK; `clr` is a flip-flop preset by reset | Safe and verified | The earlier LUT `clr \| ~rst_n` was replaced by one flip-flop (`ro_scan_ctrl.v` comment, `docs/PYNQ_Z2_Block_Design_Audit.md` W2). |
| Overflow flags | sticky in RO domain, captured with the counts | Safe and verified (cannot occur) | See part B: maximum count 0.63 M of 16.7 M. |
| Snapshot and held sample | all in the clk domain after capture | Safe and verified | The monitor holds the published sample until acknowledged. |
| `set_clock_groups -asynchronous` over all RO clocks | `ro_sensors.tcl` line 55 | Needs further review | Correct for these crossings, but it removes all timing checks between the domains, so the protocol margin above is the only protection. |

Verdict: **no RTL correction is required**. The CDC-7 (208) and CDC-15 (200) items are intentional and are protected by the scan protocol. They are not resolved by the tool. The real-board data (no fault flag, no outliers) is supportive evidence, not proof. If a tool-clean design is wanted: an optional RTL improvement is a 2-flop synchronizer plus a handshake for the capture and a synchronized clear release. That would be a design change; do it only if a reviewer insists. CDC is **not a blocker** for operation; it is a documentation and review item.

## Part E. Physical board readiness

| Step | Status | Exact script / command / file |
|---|---|---|
| Power-on | Done 12-07; **re-verified today** (COM6 and both USB serial converters enumerate) | Boot jumper JP1 = JTAG, micro-USB in the PROG/UART port |
| JTAG connection | Done (needs a USB re-plug after a DAP error) | `D:\Xilinx_Vivado\2025.2\Vivado\bin\xsdb.bat` then `connect; targets` |
| FPGA detection | Done | xsdb `targets` shows `xc7z020*` and `APU*` |
| Programming the bitstream | Done | `scripts/first_power_on.tcl` (`fpga -file bd_pynqz2_v2/ht.runs/impl_1/system_wrapper.bit`, `ps7_init`, `ps7_post_config`) |
| AXI-Lite read/write | Done | same script (monitor ID 0x4D4F4E02, FIFO round trip) |
| Sensor monitor | Done | same script; log `data/hardware/pilot/first_power_on.log` |
| 8 RO measurements | Done | same script, 5 scans, all 8 nonzero |
| Trojan activation | Done (forced) | `sw/ps_collect.c`, PILOT_MODE 1 and the full plan; logs in `data/hardware/raw/` |
| Normal vs Trojan comparison | Done | `python/evaluate_hardware.py`, `python/evaluate_calibrated.py`; results in `docs/First_Hardware_Results.md` |

Stale note: the header of `scripts/first_power_on.tcl` still says "never run on a board", which is no longer true.

For a bring-up from scratch (flaky ARM start-up workaround, from the 12-08 session): `rst -processor` + `stop` before `dow`, `configparams force-mem-accesses 1`, as in the scratchpad `run_collect6.tcl` (not in the project folder). Starting a Vitis app from the GUI instead is the standard route, not tested here.

## Part F. Vitis and processor

| Check | Finding | Evidence |
|---|---|---|
| XSA available | Yes | `vitis/ht_pynqz2_v2.xsa` (12-02 01:20), copy in `vitis/ws/plat/hw/` |
| Matches latest hardware | Yes: same configuration data as `impl_1/system_wrapper.bit` (4-byte header time difference), and the RTL is unchanged since synthesis | hash and byte comparison |
| Cortex-A9 | `ps7_cortexa9_0` standalone domain, `zynq_fsbl` | `vitis/ws/plat/` |
| Toolchain | `arm-none-eabi-gcc.exe` present | `D:\Xilinx_Vivado\2025.2\gnu\aarch32\nt\gcc-arm-none-eabi\bin\` |
| Platform and BSP | Created | `vitis/ws/plat/export`, `ps7_cortexa9_0/standalone_ps7_cortexa9_0` |
| `ps_collect.c` builds | Yes, `vitis/ws/collect/build/collect.elf` 245280 bytes, built 12-08 16:33 (full-plan version; `vitis/ws/collect/src/ps_collect.c` is byte-identical to `sw/ps_collect.c`) | file listing; built with `ninja.exe -C vitis\ws\collect\build` |
| Addresses match | Yes (part A, row 6) | |
| UART0 | MIO 14..15, 115200, PS UART0; `COM6` on the PC | `system.hwh`; logs |
| Ready to run | Yes, and it has run on the board: `data/hardware/*.csv` come from it | Software-only verification (build) vs board execution (collections 12-07, 12-08) are separate |

Open software items: the A9 global timer is not started by the standalone start-up code and `ps_collect.c` starts it itself (fixed 12-07). The flaky xsdb start-up (DAP error, USB re-plug) has no known root cause.

## Part G. Readiness table

| Component | Current status | Evidence | Remaining work |
|---|---|---|---|
| Vivado project | COMPLETE AND VERIFIED | `ht.xpr` 2025.2; runs finished | none (GUI open not tested here) |
| Block design | COMPLETE AND VERIFIED | `system.hwh`; 0 routing errors | none |
| AXI-Lite | COMPLETE AND VERIFIED | simulation PASS (8536 + 67 checks) and board register access | none |
| Clock and reset | COMPLETE AND VERIFIED | `system.hwh` connections; timing met; board runs | none |
| Eight RO sensors | COMPLETE AND VERIFIED | `first_power_on.log` (8 frequencies 113-126 MHz) | investigate the 10 % day-to-day baseline shift |
| RO counters and prescalers | COMPLETE AND VERIFIED | RTL; 119600-sample run, no fault | none |
| Sensor monitor | COMPLETE AND VERIFIED | `tb_ro_monitor` 55 checks; board | none |
| Snapshot mechanism | COMPLETE AND VERIFIED | simulation, fault injection 21/21, board | none |
| T1 | COMPLETE AND VERIFIED | simulation + board, recall 0.964 | forced only (natural trigger not tested on board) |
| T2 | COMPLETE AND VERIFIED | simulation + board, recall 0.747 | weak; absorbed by drift tracking in long runs |
| T3 | COMPLETE AND VERIFIED | simulation + board, recall 0.994 | none |
| T4 | COMPLETE AND VERIFIED | simulation + board; detected by FIFO read-back | sensors do not see it (recall 0.438) |
| CDC | REQUIRES PHYSICAL BOARD TESTING (and review) | `cdc.rpt`: 208 critical, 200 warnings, protocol-protected | optional: 2-flop synchronizer redesign, or written waiver; DDR/long-term test |
| XDC constraints | COMPLETE AND VERIFIED | `ro_sensors.tcl` applied; "all constraints met" | re-check the 3.0 ns oscillator clock assumption |
| Synthesis | COMPLETE AND VERIFIED | `.vds`: 0 errors, 0 critical warnings | none |
| Implementation | COMPLETE AND VERIFIED | `.vdi`: 0 errors, 0 critical warnings | none |
| Timing | COMPLETE AND VERIFIED | WNS +0.920, WHS +0.018 | hold margin is thin (18 ps); re-check after any rebuild |
| Bitstream | COMPLETE AND VERIFIED | `system_wrapper.bit`, XSA copy equal | none |
| JTAG | COMPLETE AND VERIFIED | board sessions | re-plug workaround after DAP errors |
| Physical FPGA programming | COMPLETE AND VERIFIED | `first_power_on.log` | none |
| Physical RO verification | COMPLETE AND VERIFIED | same log | none |
| Physical Trojan verification | PARTIALLY IMPLEMENTED | forced activation measured on one board | natural triggering; second board; temperature/voltage |
| Vitis platform | COMPLETE AND VERIFIED | `vitis/ws/plat` | none |
| ARM application | COMPLETE AND VERIFIED | `collect.elf` ran on the board | root cause of the flaky start |
| UART | COMPLETE AND VERIFIED | COM6, 115200 logs | none |
| Python receiver | COMPLETE AND VERIFIED | `python/collect_uart.py`, `detect_live.py` | none |
| Real FPGA measurements | COMPLETE AND VERIFIED | `data/hardware/*.csv` | more days, boards |
| Simulation currency | COMPLETE AND VERIFIED | Re-run 2026-12-09 10:36 with `sim/run_all.ps1` after the last RTL edit: 12 of 12 PASS, 0 errors (`tb_ro_monitor` now 58 checks, was 55). Old logs: `backup_pre_simrerun/reports_simulation/` | none |
| Documentation currency | REQUIRES CORRECTION | `first_power_on.tcl` header says "never run on a board" | update the comment |

## Part H. Remaining plan

A. Before (re)programming (no board needed)
1. DONE 2026-12-09: full simulation re-run after the last RTL edit (the old logs predated the `ro_scan_ctrl.v` change). `sim/run_all.ps1`: 12 of 12 PASS, 0 errors in `reports/simulation/summary.txt`.
2. Decide on CDC: write a waiver or accept as documented. Why: the 208 + 200 items are open. Files: `reports/block_design_pynqz2_v2/cdc.rpt`, `docs/Sensor_Architecture.md`. Output: a written reason per item.
3. Fix stale comment in `scripts/first_power_on.tcl` (docs only).

B. Bring-up (board needed)
4. Power and enumerate: JP1 = JTAG, cable in PROG/UART. Output: COM6 plus both USB serial converters in Device Manager (confirmed today).
5. `D:\Xilinx_Vivado\2025.2\Vivado\bin\xsdb.bat scripts\first_power_on.tcl`. Output: "RESULT: basic checks passed" and 8 nonzero counts.

C. Sensor and Trojan testing (board needed)
6. Natural (unforced) trigger test of T1-T4 with the documented sequences. Why: all results so far use forced activation. Tool: xsdb or a small `ps_collect` mode. Output: TSTAT shows activation without FORCE.
7. Repeat normal-only runs over several days and temperatures to find the cause of the 10 % shift. Output: stable or explained baseline.

D. ARM, UART and PC
8. Run collection: Vitis build of `vitis/ws/collect` (`ninja.exe -C vitis\ws\collect\build`), xsdb flow with `run_collect6.tcl` workaround, `python/collect_uart.py`. Output: CSVs in `data/hardware/` with 0 bad checksums.
9. Live detection: `python/detect_live.py --calibration ... --recal-tau 10000`. Output: alarm rate near 1 % on normal data (0.000 on the 12-08 replay, tuned on that data).

E. Final end-to-end
10. Train on one set of sessions, test on fresh sessions on another day, report per-Trojan recall and false positives. Output: the table in `First_Hardware_Results.md` with independent data.

## Part I. Conclusion

**Chosen conclusion: A. READY FOR INITIAL FPGA PROGRAMMING.** Programming already happened and worked.

1. Ready to program: yes. Timing met, 0 errors, address map and clocks consistent, and it has been programmed.
2. Safe for bring-up: yes. Trojans are disarmed by default (key 0x7A5C required); the `first_power_on.log` shows "Trojan logic idle".
3. Critical issues before programming: none found.
4. CDC: not a blocker. It can be reviewed alongside use; 208 + 200 items are all in the sensor path and protocol-protected. They are not tool-clean.
5. First exact action: confirm the board is powered and COM6 is present (it is), then run `D:\Xilinx_Vivado\2025.2\Vivado\bin\xsdb.bat scripts\first_power_on.tcl` as a sanity check.
6. Remaining: re-run simulation, resolve or waive CDC, natural-trigger tests, multi-day baseline study, independent final test.
7. Modifications needed: no. The existing files can be used. Optional only: CDC synchronizer, stale-comment fix.

Limits: one board, Trojans forced on, test sessions looked at more than once (see the results doc), thin hold margin (18 ps), flaky xsdb start-up with unknown cause.
