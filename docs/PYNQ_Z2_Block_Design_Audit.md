# PYNQ-Z2 Block Design Verification

Project audited: `bd_pynqz2/ht.xpr` (Vivado 2025.2). Date: 2 December 2026.
**Read-only audit.** All tools ran on a temporary copy; 581 project files were checked unchanged.
This report is the only file added. **Nothing has been tested on a physical board.**

Board note: the PYNQ-Z2 is made by **TUL**, not Digilent (board definition vendor `tul.com.tw`;
USB bridge is FTDI). Primary specification: PYNQ-Z2 Reference Manual v1.0.

Status: **VERIFIED** (from settings, netlist or reports) · **INCORRECT** · **MISSING** ·
**WARNING** · **NOT VERIFIED** (needs the board).

## 1. Summary

The block design is correct for the PYNQ-Z2. It validates, meets timing and has a bitstream.
No incorrect setting was found. The open items are warnings on the ring-oscillator constraints and
one reset gate, missing detection logic and software, and everything that needs the board.

## 2. Device, PS7 and board

| Item | Expected | Actual | Status | Evidence |
|---|---|---|---|---|
| Device / package / speed | XC7Z020 CLG400 -1 | `xc7z020clg400-1` | VERIFIED | Project and routed checkpoint |
| Board preset | PYNQ-Z2 | `tul.com.tw:pynq-z2:part0:1.0`, applied | VERIFIED | Project property |
| Preset values | Match board file | 756 of 771 `PCW_` values identical | VERIFIED | Compared with `board_files/.../preset.xml` |
| 15 differing values | - | Unused FCLK1-3 (6) and their divisors (3); FCLK0 divisors 5x2 instead of 10x1, same 100 MHz (2); a pin label (1); DDR timing (3) | VERIFIED except DDR | Same comparison |
| DDR timing | Preset: tRCD/tRP 13.125, tRC 50.625 | 7, 7, 48.91 | WARNING | The first two are probably cycles versus ns (my reading); confirm DDR with a memory test |
| DDR | 512 MB, 16-bit DDR3 | MT41J256M16 RE-125, 16 bit, 525 MHz, top address 0x1FFFFFFF | VERIFIED | PS7 properties |
| PS clock / ARM | 50 MHz / 650 MHz | 50 / 650 | VERIFIED | PS7 properties |
| UART0 | MIO 14-15 | Enabled, MIO 14..15, 115200; UART1 off | VERIFIED | PS7; manual section 12 |
| USB-UART (FT2232HL) link | Works | Settings match | NOT VERIFIED | Needs board |
| Ethernet | MIO 16-27, MDIO 52-53 | Same, enabled | VERIFIED | Manual section 11 |
| SD | SDIO0 MIO 40-45, CD 47 | Same, enabled | VERIFIED | Manual section 10 |
| USB host | USB0 MIO 28-39 | Same, enabled | VERIFIED | Manual section 8 |
| QSPI | MIO 1-6 | Same, enabled | VERIFIED | Manual section 7 |
| Unused peripherals | Off unless needed | Ethernet, SD, USB, QSPI on; I2C, SPI, CAN, TTC off | WARNING | Preset default; harmless for this project |
| Bank voltages | 3.3 V / 1.8 V | LVCMOS 3.3 / 1.8 | VERIFIED | PS7 |
| Fabric interface | GP0 only | GP0 on; GP1, HP0, interrupts off | VERIFIED | PS7 |
| DDR, FIXED_IO external | Yes | Both, as the only external interfaces | VERIFIED | Block design |
| `USBIND_0` | Unconnected | Unconnected (appears because USB is on) | VERIFIED | Synthesis warning 8-7071 |

## 3. Clocks and resets

| Item | Expected | Actual | Status | Evidence |
|---|---|---|---|---|
| FCLK_CLK0 | 100 MHz | 100.000 MHz | VERIFIED | PS7, timing report |
| Clock net | All AXI logic on one clock | `M_AXI_GP0_ACLK`, interconnect `ACLK`, `S00/M00/M01_ACLK`, `proc_reset/slowest_sync_clk`, `ht_detect/aclk` | VERIFIED | Net `ps7_FCLK_CLK0` |
| FCLK1-3 | Unused | Disabled | VERIFIED | PS7 |
| 125 MHz PL clock, H16 | Optional | **Intentionally unused** | VERIFIED | No PL ports; H16 unassigned |
| Reset source | FCLK_RESET0_N, active low | to `ext_reset_in`; `C_EXT_RESET_HIGH`=0 | VERIFIED | Block design |
| `interconnect_aresetn` | to interconnect `ARESETN` | Connected | VERIFIED | Net list |
| `peripheral_aresetn` | to port resets and IP | `S00/M00/M01_ARESETN`, `ht_detect/aresetn` | VERIFIED | Net list |
| Unused reset inputs | Inactive | `aux_reset_in`=1, `dcm_locked`=1, `mb_debug_sys_rst`=0 | VERIFIED | `system.v` |
| Unused reset outputs | May be open | `mb_reset`, `bus_struct_reset`, `peripheral_reset` open | VERIFIED | Synthesis log |
| Reset synchronisation | Released on FCLK0 | By `proc_sys_reset` | VERIFIED | Block design |
| Oscillator clocks | Not feeding 100 MHz logic directly | Each clocks only its prescaler and counter; count copied after the oscillator stops | VERIFIED (structure) / WARNING (see W2) | Netlist, clock interaction |

## 4. AXI

| Item | Expected | Actual | Status | Evidence |
|---|---|---|---|---|
| PS port | AXI3, 32 bit | AXI3, 32-bit data and address | VERIFIED | Interface properties |
| Conversion to AXI4-Lite | Present | `auto_pc` converter and crossbar | VERIFIED | Generated IP |
| `s00_axi`, `s01_axi` | AXI4-Lite, 32-bit data | AXI4-Lite, 32 data, 12 address, 100 MHz | VERIFIED | Interface properties |
| Interconnect routes | M00 to s00, M01 to s01 | As expected; 2 slots decoded | VERIFIED | Crossbar base addresses |
| Addresses | No overlap | `0x43C0_0000`-`0x43C0_0FFF`, `0x43C1_0000`-`0x43C1_0FFF` | VERIFIED | Address Editor, hardware handoff |
| Unused offsets in each 4 KB | Defined response | SLVERR, no aliasing (12-bit decode) | VERIFIED | Simulation of the packaged IP |
| Both interfaces implemented | Yes | 16 checks, 0 errors through the packaged wrapper | VERIFIED (simulation) | New audit testbench, not kept in the project |
| Processor access | Works | - | NOT VERIFIED | Needs board |
| AXI Interconnect 2.1 | Supported | Up to date, marked **discontinued** | WARNING | `report_ip_status` |
| Validate Design | Passes | Passes; no locked IP | VERIFIED | Run on the copy |

The `get_bd_addr_segs -excluded` query also lists the two slave register blocks themselves; the
processor segments are mapped and the crossbar decodes both, so this is not a missing mapping.

**What the two interfaces do (from the RTL):**
- `s00_axi` -> `axi4_lite_slave`: CTRL, STATUS, DATA_IN, DATA_OUT, FIFO_LEVEL, TROJAN_CFG, ACT_MODE.
  Contains the FIFO and the Trojans.
- `s01_axi` -> `monitor_axi_slave`: ID, scan control, status, window, sequence, flags, 8 oscillator
  counts, Trojan status and events. Contains the sensors.

## 5. Inside `ht_detect`
Packaged sources and build copies are byte-identical to `rtl/`. Parameters in this build:
`TROJAN_INCLUDE`=1, **`TROJAN_FORCE_EN`=1**, `T3_NUM_BRAM`=32.

| Component | File : module | Found in routed netlist | Status |
|---|---|---|---|
| Wrapper | `block_design_draft/ht_detect_ip.v` : `ht_detect_ip` | Yes | VERIFIED |
| Controller | `rtl/axi4_lite_slave.v` : `axi4_lite_slave` | Yes | VERIFIED |
| Registers | `rtl/register_bank.v` : `register_bank` | 100 FF | VERIFIED |
| FIFO | `rtl/sync_fifo.v` : `sync_fifo` | 13 FF + LUT RAM | VERIFIED |
| Trojan controller (T4 flag too) | `rtl/trojan_ctrl.v` : `trojan_ctrl` | 237 FF | VERIFIED |
| T1 | `rtl/trojan_toggle_bank.v` : `trojan_toggle_bank` (`u_t1_bank`) | 4097 FF | VERIFIED |
| T2 | same module (`u_t2_bank`) | 4097 FF | VERIFIED |
| T3 | `rtl/trojan_bram_hammer.v` : `trojan_bram_hammer` | 32 BRAM | VERIFIED |
| T4 | XOR on FIFO write data in `axi4_lite_slave.v`, flag from `trojan_ctrl` | Behaviour verified in simulation | VERIFIED (simulation) |
| Oscillator | `rtl/ro_cell.v` : `ro_cell` | 8 loops | VERIFIED |
| Sensor, counters | `rtl/ro_sensor.v` : `ro_sensor` | 8 x (prescaler + 24-bit counter) | VERIFIED |
| Window, scan, capture | `rtl/ro_scan_ctrl.v` : `ro_scan_ctrl` | Yes | VERIFIED |
| Monitor, snapshot, registers | `rtl/monitor_axi_slave.v` : `monitor_axi_slave` | Yes | VERIFIED |
| GMM inference, detection result | None | Absent | **MISSING** |
| Processor program | `sw/ps_collect.c` | Never built | **MISSING** |

## 6. Ring oscillators

| Item | Actual | Status |
|---|---|---|
| Eight distinct oscillators | 8, at 8 different sites | VERIFIED |
| Loop preserved | 7 LUTs each; all 56 links connected; NAND `4'h7`, six inverters `2'h1` | VERIFIED |
| Protection | `DONT_TOUCH`; LOC and BEL fixed | VERIFIED |
| Enable | NAND input from a flip-flop | VERIFIED |
| Loop permission | `ALLOW_COMBINATORIAL_LOOPS` on all 8; DRC LUTLP-2 x8 | VERIFIED |
| Sites | X36Y30, X36Y50, X54Y30, X54Y50, X80Y100, X100Y130, X80Y20, X100Y60 | VERIFIED |
| Frequency | Static estimate 63-67 MHz only | NOT VERIFIED |
| Oscillation, repeatability, sensitivity | - | NOT VERIFIED |

Nothing structural prevents measurable frequencies; only the board can show them.

## 7. Constraints

| Item | Actual | Status |
|---|---|---|
| User constraint files | Only `constraints/ro_sensors.tcl` (implementation only) | VERIFIED |
| PL pin assignments | None needed: no PL ports | VERIFIED |
| PS pins | Set by PS7 IP (DDR, FIXED_IO) | VERIFIED |
| Other-board (Arty, ZedBoard) pins | None | VERIFIED |
| Conflicts / unconstrained | None; 0 unclocked pins, 0 unconstrained endpoints | VERIFIED |
| Oscillator clock definitions | Cause methodology critical warnings | WARNING (W1) |

## 8. Vivado results

| Report | Result | Status |
|---|---|---|
| Synthesis | 0 errors, 0 critical, 126 warnings | VERIFIED; categories below |
| Implementation | 0 errors, 0 critical, 9 warnings; 13305 nets routed, 0 errors | VERIFIED |
| Timing | Setup +0.673 ns, hold +0.007 ns, 0 failing | VERIFIED |
| Latches / latch loops | 0 | VERIFIED |
| Utilization | 3.4 % LUT, 9.6 % FF, 32 of 140 BRAM, 0 DSP | VERIFIED |
| Power (estimate) | 1.42 W total, junction 41 C | NOT VERIFIED on board |
| Methodology | **24 critical warnings**, 10 warnings | WARNING |
| DRC | 0 errors; warnings only | WARNING |
| CDC | 208 CDC-7 critical, 200 CDC-15 | WARNING |

Synthesis warnings: 100 unused ports (8-7129), 16 "keep on clock pin" (8-5396, prescalers),
7 open PS and reset outputs (8-7071/7023), 3 removed sequential elements (8-3332).

### Every warning group

| ID | What and where | Why it matters | Recommendation | Fix in |
|---|---|---|---|---|
| **W1** TIMING-2, TIMING-4, TIMING-14 (critical, 8 each) | `ro_sensors.tcl` defines a clock on each oscillator's last LUT; a LUT drives a clock; the 100 MHz clock also propagates into the loop | Timing analysis of the oscillator domains is less trustworthy. The 100 MHz logic is unaffected | TIMING-14 is inherent: waive with a written reason. Try `set_disable_timing` on the NAND enable arc for TIMING-4; waive TIMING-2 if it remains. **Untested** | Vivado (constraints) |
| **W2** LUTAR-1; CDC-7 (208) | `clear_all = clr \| ~rst_n` in `ro_scan_ctrl.v` is a LUT driving the asynchronous clears of all sensors | A glitch on that gate could clear a counter unexpectedly. Low risk: both inputs change rarely and clear is used while oscillators are stopped | Drive the clear from one flip-flop that reset presets | **RTL** |
| TIMING-9, CDC-15 (200) | Counts cross domains with no synchronizer | Intentional: bits are static when copied | Keep; confirm on board; document a waiver | Vivado |
| TIMING-23, LUTLP-2 (8) | The oscillator loops | Intentional | Keep | - |
| PDRC-153, PLHOLDVIO-2, Place 30-568 (8 each) | LUT-driven prescaler clocks | Inherent in a ring oscillator | Keep; confirm counting on board | - |
| REQP-1839 (20, report limit) | T3 BRAM enables from flip-flops with asynchronous reset | A reset during activity could corrupt those memories; they hold only dummy data | Accept | - |
| CHECK-3, RTSTAT-10, Power 33-332 | Report limit; unloaded net; estimate note | No functional effect | None | - |

## 9. Other issues (not block design errors)

| Issue | Where | Why it matters | Fix |
|---|---|---|---|
| Collection order is fixed, normal first | `sw/ps_collect.c` | Temperature drift would look like Trojan effect | C code |
| No script computes metrics on real data | `python/` | Stage 10 cannot be done on hardware | Python |
| 9 of 10 extra planted faults undetected | `tb/` | Intensity levels, saturation, monitor backpressure unproven; the monitor now sits behind a real interconnect | Testbenches |
| Forced activation enabled | `ht_detect` parameter | Needed for data collection; arming still needs the key | Vivado parameter, rebuild if unwanted |
| `first_power_on.tcl` never run | `scripts/` | May need adjustment | After first attempt |
| Old build with wrong settings | `bd/` | Could be programmed by mistake | Never use; `bd/DO_NOT_USE.txt` |

## 10. Answers

1. **Block design correct for PYNQ-Z2?** Yes. No wrong or missing connection found.
2. **PS7 per datasheet?** Yes for clock, UART, DDR size and width, and enabled MIO. Three DDR timing
   values differ from the board file and need a memory test.
3. **DDR, clocks, UART, MIO?** Configured correctly; function not verified.
4. **Both AXI interfaces connected?** Yes, and both respond in simulation.
5. **`ht_detect` complete?** Complete for Trojans and sensing. **Not** for detection: no GMM engine.
6. **Eight oscillators implemented and preserved?** Yes, structurally. Oscillation unproven.
7. **T1-T4 integrated?** Yes.
8. **Ready for bitstream generation?** Yes; already generated, and suitable for a first bring-up test.
9. **What must be corrected before programming?** Nothing in the design. Use only `bd_pynqz2`,
   set JP1 to JTAG, and do not arm a Trojan in the first test.
10. **Only verifiable on the board:** power-up and PS initialisation, DDR, UART, AXI access,
    oscillation and frequency, count stability and drift, enable-edge mis-counts, payload effect on
    the sensors, temperature, power, and any detection result.

## 11. Checklist

### MUST FIX
Before programming: nothing. Before collecting data:
- [ ] Interleave and randomize the collection order in `ps_collect.c`; build it in Vitis
      (stdout `ps7_uart_0`).
- [ ] Add a script that evaluates real data.
Before calling the project complete:
- [ ] FPGA GMM inference and detection output (your stated design decision).

### SHOULD FIX
- [ ] Registered sensor clear (W2, RTL).
- [ ] Oscillator constraint critical warnings: try the change, then waive with reasons (W1).
- [ ] Close the test gaps.
- [ ] Waive the intentional CDC and DRC items with written reasons.
- [ ] Optionally replace AXI Interconnect with SmartConnect, and disable unused PS peripherals.
Any RTL or constraint change needs a new bitstream, and data from different bitstreams must not be
mixed, so make these **before** data collection.

### HARDWARE TEST REQUIRED
- [ ] `scripts/first_power_on.tcl`: PS init, ID registers, FIFO, five sensor scans.
- [ ] DDR memory test; UART output.
- [ ] Oscillator frequencies, repeatability, drift with temperature.
- [ ] T1 off/on pilot at each intensity.
- [ ] Temperature and power during payloads (12 V supply recommended).

## 12. Fixes applied (2 December 2026, approved)
Sections 1-11 describe the earlier build `bd_pynqz2`. The current build is **`bd_pynqz2_v2`**
(IP in `ip_repo_v2`, reports in `reports/block_design_pynqz2_v2/`). Originals of the edited files:
`backup_pre_sensor_fix/`.

| Change | File |
|---|---|
| Sensor clear is now one flip-flop output, set by reset (was `clr \| ~rst_n` in a LUT) | `rtl/ro_scan_ctrl.v` |
| 3 checks added for that behaviour | `tb/tb_ro_monitor.v` |
| Timing through each NAND enable arc disabled; 16 waivers (TIMING-2 and TIMING-14, one each per oscillator) | `constraints/ro_sensors.tcl` |
| Writes methodology and clock-interaction reports | `block_design_draft/create_bd.tcl` |
| Points to the new build | `scripts/first_power_on.tcl` |

| Result | Before | After |
|---|---|---|
| Methodology critical warnings | 24 | **0** (8 removed by the disabled arc, 16 **waived**, not removed) |
| LUTAR-1 | 1 | **0** (removed) |
| Methodology warnings left | TIMING-9, TIMING-23 | Same (intentional CDC and loops) |
| Setup / hold slack | +0.673 / +0.007 ns | +0.920 / +0.018 ns |
| LUT / FF / BRAM | 1813 / 10237 / 32 | 1840 / 10237 / 32 |
| Sensors, payloads | 8 loops, 8192 FF, 32 BRAM | Unchanged; all 56 loop links verified; clears driven by a flip-flop |
| Simulation | all pass | 12 runs pass (sensor test now 58 checks); 21 of 21 planted faults caught |
| CDC-7 (208), CDC-15 (200), DRC warnings | present | Unchanged |

What the waivers mean: the tool still cannot analyse a LUT-generated clock properly. The waivers
record why that is accepted; they do not prove the sensor counters run correctly. Only the board can.
The disabled arc also means the enable input is not timed; it only starts and stops the oscillator.
