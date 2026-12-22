# Complete Project Audit

FPGA-Based Hardware Trojan Detection Using Ring Oscillator Sensors and GMM.
Audit date: 1 December 2026. Vivado 2025.2. Device `xc7z020clg400-1`.
No existing file was changed by this audit. New: this document and `block_design_draft/`.

## 1. Verdict

**Stages 1-10 are not all complete.** The hardware is built and passes its tests in simulation, and
the integrated design routes and meets timing. Nothing has run on a board, there is no measured
data, the detection results are synthetic, the tests have real gaps, and FPGA-side GMM inference (a
project decision) does not exist.

## 2. What was independently re-checked

| Check | How | Result |
|---|---|---|
| 12 simulation runs | Re-run on a copy | All PASS, same check counts, 0 errors |
| 21 planted faults | Re-run on a copy | 21 caught, each by failing checks (none by timeout) |
| 10 further faults | New, chosen to probe weak spots | **Only 1 caught** (section 4) |
| Original resource use | Synthesis of the backed-up original sources | 123 LUT, 198 FF |
| Synthesis table | Re-run on a copy | Identical |
| Timing, utilization | Re-reported from the saved routed checkpoint | WNS +0.167 ns, WHS +0.009 ns, 0 failing; 1880 LUT, 10280 FF, 32 BRAM; 0 unrouted |
| Oscillators | Netlist query | 8 x 7 stages, loops closed, NAND/inverter functions correct, enable driven by a flip-flop |
| Trojan payloads | Netlist query | 4096 + 4096 flip-flops with non-constant enables; 32 BRAM with non-constant enables |
| Python results and synthetic data | Re-run on a copy | Byte-identical |

Not re-checked: your Vivado GUI runs, the content of the PDF report, and place-and-route itself
(the saved checkpoint was inspected; it is newer than every RTL file).

## 3. Stage table

Categories: 1 complete and verified · 2 implemented, simulation verified only · 3 implemented, not
physically verified · 4 partially completed · 5 not implemented.

| Stage | Required work | Actual implementation evidence | Status | Remaining work |
|---|---|---|---|---|
| 1 Existing design analysis | Understand AXI slave, register bank, FIFO, clock, reset, tests, resources | `rtl/{axi4_lite_slave,register_bank,sync_fifo}.v`; 4 testbenches (228, 67, 12183, 8536 checks, 0 errors); 123 LUT / 198 FF reproduced | **1** | Update stale `docs/AXI4_Lite_Architecture.md` |
| 2 Trojan specification | T1-T4, activation, disarm, timeout, repeat, counters, interfaces | `docs/Stage_A_Specification_v2.md`, `docs/Trojan_Design.md` | **4** | Formal approval; open decisions (below) |
| 3 Trojan implementation | Four Trojans, controller, mask, banks, BRAM, corruption, integration | `rtl/trojan_*.v`, changes in `axi4_lite_slave.v`; synthesized and routed | **3** | Hardware behaviour and power |
| 4 Simulation and verification | All tests, fault injection, logs | `tb/`, `sim/run_all.ps1`, `reports/simulation/`, `reports/fault_injection.txt` | **4** | Close the 9 gaps in section 4 |
| 5 RO sensor design | 8 oscillators, counters, windows, synchronization, interface | `rtl/ro_*.v`, `rtl/monitor_axi_slave.v`, `tb_ro_monitor`, `tb_system` (model oscillator) | **3** | Show real oscillation, frequency, stability |
| 6 Placement and implementation | Synthesis, P&R, timing, resources, CDC, constraints, bitstream, sensor response | `scripts/`, `constraints/ro_sensors.tcl`, `reports/implementation/` | **4** | Board settings; sensor response never investigated |
| 7 Data collection | Scripts, processor software, CSV, ON/OFF experiments, measurements | `sw/ps_collect.c`, `python/collect_uart.py`; `data/hardware/` holds only a note | **4** | Build the C program; fix its order; collect data. **No measurements exist** |
| 8 Preprocessing | Loading, validation, features, scaling, split, leakage | `python/common.py`, `preprocess.py`; run on synthetic data | **2** | Run on real data |
| 9 GMM | Training, selection, regularization, threshold, save/load, predict | `python/gmm_model.py`, `reports/model/` | **2** | Real data; see single-Gaussian note |
| 10 Evaluation | Accuracy to ROC/AUC | `python/evaluate.py`, `reports/evaluation/`: synthetic only | **4** | Hardware evaluation script and results |
| (extra) FPGA GMM inference and detection output over UART | Your earlier project decision | None | **5** | Whole item |

### Stage 2: were the decisions approved?
**No formal approval exists.** Stage A v2 asked for approval of O1-O7; the Stage B plan asked for
O1, O2, S1-S9. Neither was answered. The later instruction to implement Stages 3-10 caused the
recommended defaults to be applied. Treat all of these as assumptions:
O1 T4 repeat; O2 BRAM sizes; O3 no sample log; O4 1 % false positives, 3-of-5; O5 golden-free
wording; O6 70 C limit; O7 roadmap; S1-S9 (arming rules, time limit, counter clear, forced T2 byte,
T2 timer, rejected pushes, status bus). Two changes were also made without approval: a variant mask
and a separate T2 toggle bank. "T2 timed toggle" is implemented as: after 32 pops, send the popped
byte as on/off switching, one bit period per bit.

## 4. Findings

### 4.1 Test gaps (new)
These faults were planted and **not** detected:

| Fault | So this is unverified |
|---|---|
| Toggle bank intensity 1 enables the wrong number of groups | T1/T2 intensity levels |
| Toggle bank intensity 3 enables only one group | Full 4096 flip-flop operation in simulation |
| BRAM count wrong at intensity 1 and 2 | T3 intensity levels |
| Time limit not clamped to the minimum | Out-of-range settings |
| Event counter wraps instead of saturating | Saturation |
| Monitor drops BVALID without BREADY | Monitor write handshake under backpressure |
| Monitor drops RVALID without RREADY | Monitor read handshake under backpressure |
| Monitor accepts a write while a response is pending | One-outstanding rule of the monitor |
| Sensor overflow flag never set | Overflow detection |

(A wrong default time limit was caught.) The RTL appears correct on reading, but these behaviours are
**not proven**. The implemented netlist does contain all 4096 flip-flops with working enables. The
monitor's handshake matters on hardware, because it sits behind a real interconnect.

### 4.2 Other problems
1. **FPGA GMM inference is missing**, although it was a stated project decision.
2. **The collection program runs conditions in a fixed order** (`sw/ps_collect.c`, lines 140-148),
   with normal first. Temperature drift would line up with the labels. Interleave and randomize
   before collecting anything.
3. **No script evaluates real data.** `evaluate.py` always regenerates synthetic data (and
   overwrites `data/simulated`). `gmm_model.py predict` only counts anomalies; it computes no metrics.
4. **The GMM is a single Gaussian.** K = 1 was selected for all three feature sets, so no mixture is
   being used. Real data may differ.
5. **Component selection was not blind.** The rule changed from BIC to validation likelihood after a
   first run had already printed test results. The rule uses only normal validation data, but say so.
6. **Detection results are circular.** They follow from the assumed effect model. The power estimate
   (T1 73 mW, T3 109 mW) contradicts the model's assumption that T3 is much weaker.
7. **Processor settings are generic:** no board preset; DDR part and PS input clock (33.33 MHz) are
   tool defaults; UART on MIO 48-49 is assumed. A wrong input clock also makes FCLK0 wrong.
8. **The bitstream and routed checkpoint are only in a temporary folder**, not in the project.
   Re-run `scripts/build_system.tcl` to get them.
9. `sw/ps_collect.c` was only syntax-checked with stand-in headers; `pyserial` is not installed, so
   serial capture has never run.
10. 208 CDC-7 "critical" items are explained but not waived; confirm no mis-counts on hardware.
11. Stale text: `docs/AXI4_Lite_Architecture.md` still lists Trojans and sensors as not implemented;
    `Stage_Implementation_Report.md` still calls the chip unresolved.
12. Hardware collection uses **forced** activation, so triggers would never be exercised on hardware.

## 5. Vivado block design

### Questions
| # | Question | Answer |
|---|---|---|
| 1 | Does the project have a block design? | **No.** Your `.xpr` has RTL and testbenches only. `scripts/build_system.tcl` creates one in a separate new project; I built it once in a temporary folder |
| 2 | Standalone RTL or processor system? | Your project: standalone RTL. The script: Zynq system |
| 3 | Real AXI master? | In your project only testbenches. In the script build, PS `M_AXI_GP0` drives both slaves; it has never run on hardware |
| 4 | Need PS7? | **Yes**: it provides the AXI master, 100 MHz clock, reset, UART and temperature access |
| 5 | Interconnect or SmartConnect? | One of them is needed (PS GP0 is AXI3; two slaves). Either works. AXI Interconnect matches your example |
| 6 | Package as custom IP? | **Recommended, not required.** The script already works with module references. Packaging gives a clean one-block diagram |
| 7 | Trojan controller connection | Inside the controller slave, as now. Reached only through its registers |
| 8 | Sensor monitor connection | Inside the same IP, second AXI4-Lite interface; Trojan status is an internal wire |
| 9 | How does the processor read data? | AXI-Lite reads: poll "sample ready", read flags and 8 counts, write 1 to acknowledge |
| 10 | How does it reach Python? | PS UART to the PC, CSV lines, `collect_uart.py`, then offline training. Nothing returns to the board |

The example screenshot you mention did not arrive; this relies on your text description (PS7, AXI
Interconnect, AXI GPIO, clock, reset, DDR, FIXED_IO). **AXI GPIO is not needed**: all control goes
through our registers.

### Recommended architecture
```
 PC <== UART ==  Zynq PS7 (ARM)  ---- DDR, FIXED_IO (external)
                   | M_AXI_GP0            FCLK_CLK0 100 MHz
                   |                      FCLK_RESET0_N --> Processor System Reset
             AXI Interconnect (1 master, 2 slaves)
              | M00 0x43C0_0000            | M01 0x43C1_0000
 +------------v----------------------------v----------- ht_detect_ip ------------+
 | axi4_lite_slave                        monitor_axi_slave                      |
 |   register_bank, sync_fifo               ro_scan_ctrl, 8 x ro_sensor          |
 |   trojan_ctrl, T1 and T2 banks,   --- trojan_status --->  snapshot registers  |
 |   T3 BRAM, T4 XOR                                                             |
 +--------------------------------------------------------------------------------+
```
Your proposed diagram is essentially right, with one change: **two AXI4-Lite slave interfaces, not
one.** A single interface would need a new address decoder and re-verification, for no benefit.

Inside the IP: all existing RTL. Outside, in the block design: PS7, interconnect, reset block.
A future GMM engine would sit inside the IP, behind the monitor registers.

### Draft (new folder `block_design_draft/`, your project untouched)
| File | Purpose |
|---|---|
| `ht_detect_ip.v` | Wrapper that only connects the two existing slaves |
| `package_ip.tcl` | Packages the IP (interfaces `s00_axi`, `s01_axi`, `aclk`, `aresetn`) |
| `create_bd.tcl` | New project with PS7, AXI Interconnect, reset, the IP and addresses |

Test status (Vivado 2025.2): see section 8.

### Plan for Vivado 2019.1
**2019.1 is not installed on this computer, so nothing here has been tested with it.** Also:
a 2025.2 project cannot be opened in 2019.1 (create a new one from the sources); 2019.1 uses the
**Xilinx SDK** and `.hdf` export, not Vitis and `.xsa`. Use 2019.1 only if your lab requires it.

1. New RTL project for `xc7z020clg400-1` (or your board definition).
2. Tools > Create and Package New IP: add the `rtl` files and `ht_detect_ip.v`; check the two
   AXI interfaces are inferred and associated with `aclk`. (Or run `package_ip.tcl`.)
3. Settings > IP > Repository: add the IP folder.
4. Create Block Design; add **ZYNQ7 Processing System** (`processing_system7:5.5`); Run Block
   Automation (DDR and FIXED_IO external), applying the board preset.
5. PS configuration: M_AXI_GP0 on; FCLK_CLK0 100 MHz; FCLK_RESET0_N on; PS input clock, DDR part and
   UART pins as your board's manual states. XADC is read through the PS; no XADC IP.
6. Add **AXI Interconnect** (1 slave, 2 master interfaces), **Processor System Reset**, and the IP
   (`TROJAN_INCLUDE` = 1; `TROJAN_FORCE_EN` = 1 only for data collection).
7. Clocks: every `ACLK` pin, `M_AXI_GP0_ACLK` and the IP's `aclk` to `FCLK_CLK0`.
8. Reset: `FCLK_RESET0_N` to `ext_reset_in`; `interconnect_aresetn` to the interconnect `ARESETN`;
   `peripheral_aresetn` to the interconnect port resets and `aresetn`.
9. Connections: `M_AXI_GP0` to `S00_AXI`; `M00_AXI` to `s00_axi`; `M01_AXI` to `s01_axi`.
10. Address Editor: `0x43C0_0000` 4K (controller), `0x43C1_0000` 4K (monitor).
11. External ports: only `DDR` and `FIXED_IO`. No PL pins, so no pin constraints.
12. Validate, Create HDL Wrapper, synthesize; **apply `constraints/ro_sensors.tcl` before
    placement** (source it on the synthesized design, or add it as an unmanaged Tcl constraint
    used in implementation), then implement and write the bitstream.
13. Export hardware with bitstream; in SDK create a standalone BSP (stdin/stdout on your UART) and
    an application from `sw/ps_collect.c` (after fixing finding 2).

## 6. Board and device

| Item | Value | Source |
|---|---|---|
| Family / device | Zynq-7000, XC7Z020 | Project setting and your chip marking |
| Package | CLG400 | You confirmed the marking |
| Speed grade | -1 | **Project setting only; check the chip** |
| Board model | **Unknown** | Please give the name printed on the board |
| Clock | PS FCLK0 100 MHz configured; board PS and PL oscillators unknown | `create_bd` settings |
| Resources | 53,200 LUT; 106,400 FF; 140 RAMB36; 220 DSP; 125 I/O | Vivado part data |
| Used | 3.5 % LUT, 9.7 % FF, 22.9 % BRAM, 0 DSP, 0 PL I/O | Routed design |

The design fits and the sensor sites exist on this die. The `clg400` setting is correct for your
chip. It is not a standard ZedBoard.

## 7. Answers and next steps

1. **Are Stages 1-10 complete?** No. Only Stage 1 is complete in the strict sense.
2. **Simulation only:** 8 and 9 (synthetic data). Stages 4 and 10 are partial and simulation based.
3. **Need the board:** 3, 5, 6, 7, and real results for 8-10.
4. **Is the architecture sufficient?** For collecting data: yes, once board settings are right. For
   the stated goal (detection in the FPGA, reported over UART): no.
5. **Block design needed?** Yes, for any hardware work.
6. **Package as custom IP?** Recommended.
7. **Next steps, in order:**
   a. Give the board name; decide the Vivado version (2025.2 recommended).
   b. Approve or change the block design draft and the assumed decisions.
   c. Close the test gaps (testbenches only).
   d. Fix the collection order; add a hardware evaluation script.
   e. Build with the board preset; check UART, registers, then each oscillator.
   f. Pilot: T1 off and on. Continue only if a sensor clearly responds.
   g. Collect, train, evaluate; then build FPGA GMM inference.
8. **Before claiming experimental validation:** working oscillators with measured repeatability and
   drift; a demonstrated sensor response; real normal and Trojan data from independent sessions,
   interleaved; model and threshold fixed before testing; false-positive and false-negative rates
   with uncertainty, per Trojan and intensity, including misses; results labelled forced or
   triggered; FPGA inference matched bit-for-bit to Python; and "golden-free" worded as what was done.

## 8. Block design draft test result (Vivado 2025.2, in a temporary folder)
| Step | Result |
|---|---|
| Package IP | Succeeded; interfaces `s00_axi`, `s01_axi`, `aclk`, `aresetn` |
| Create and validate block design | Validated |
| Addresses | controller `0x43C0_0000` 4K, monitor `0x43C1_0000` 4K |
| Synthesis of the whole design | 0 errors, 0 critical warnings, 174 warnings (not individually reviewed) |
| Cell counts after synthesis | 2324 LUT, 10237 FF, 32 RAMB36; all 8 sensors present |

These counts are primitive cells after synthesis, so they are not directly comparable with the
routed utilization in section 2.

**Not tested:** placement and routing of the draft, whether `constraints/ro_sensors.tcl` still
applies inside the packaged IP, timing, bitstream, the IP simulated as a whole, and Vivado 2019.1.
AXI Interconnect is hidden from the default catalog in 2025.2; the script looks it up explicitly.

## 9. Approved block design: implemented (1 December 2026)
Approved with Vivado 2025.2. Project `bd/ht.xpr` (new; the original project was not touched),
packaged IP in `ip_repo/`, reports in `reports/block_design/`. This supersedes the "not tested"
note in section 8 for placement, routing, constraints, timing and bitstream.

| Item | Result |
|---|---|
| First build (oscillator assumed 2 ns) | **Timing failed**: -0.044 ns on one path, sensor 7 prescaler feedback |
| Change | Assumed period in `constraints/ro_sensors.tcl` relaxed from 2 ns to 3 ns (333 MHz) |
| After re-running placement and routing | **Timing met**: setup +0.673 ns, hold +0.007 ns, 0 failing endpoints; 100 MHz clock +1.455 ns |
| Resources | 1813 LUT (3.4 %), 10237 FF (9.6 %), 32 BRAM (22.9 %), 0 DSP, 0 PL I/O |
| Sensors | 8 x 7 stages at the requested sites; static estimate 63-67 MHz |
| Payloads | 8192 toggle flip-flops, 32 RAMB36 |
| DRC / CDC | Warnings only in DRC; the same 208 CDC-7 and 200 CDC-15 items as before |
| Bitstream | `bd/ht.runs/impl_1/system_wrapper.bit` (**no board preset; do not load**) |

The 3 ns figure is an assumption, still more than four times faster than the static estimate. It must
be confirmed by measuring the oscillators. The reports in `reports/implementation/` belong to the
earlier script build, made with 2 ns. Not done: simulation of the packaged IP as a whole, Vivado
2019.1, board settings, hardware.

## 10. Board identified: PYNQ-Z2 (2 December 2026)
Source: PYNQ-Z2 Reference Manual v1.0 (17 May 2018), supplied by the user.

| Item | PYNQ-Z2 (manual) | Current block design | Status |
|---|---|---|---|
| Device | XC7Z020-1CLG400C | xc7z020clg400-1 | Correct |
| PS input clock | 50 MHz | 33.33 MHz (default) | **Wrong** |
| USB-UART | PS UART0, MIO 14-15 | UART1, MIO 48-49 | **Wrong** |
| DDR | 512 MB, 16-bit DDR3 | tool default MT41J128M8 | **Wrong** |
| PL clock | 125 MHz on H16 | not used (PS FCLK0) | Fine |

**Do not load the existing bitstream or run its processor setup.** With a 50 MHz input and settings
computed for 33.33 MHz, every processor clock would run 1.5 times fast: FCLK0 about 150 MHz instead
of 100 MHz (beyond the timing that was checked) and the ARM near 1000 MHz instead of 667 MHz.

The manual's DRAM section contradicts itself ("256Mx16" and part MT41K512M16), so DDR settings should
come from the board files (manual section 2), not be typed from the text. They are not on this
computer. After installing them: apply the preset in `create_bd.tcl`, set the processor program's
stdout to `ps7_uart_0`, rebuild and re-check timing. Board setup: boot jumper JP1 to JTAG; power
jumper J9 to USB or, preferably for payload experiments, an external 12 V supply (REG).

## 11. PYNQ-Z2 build (2 December 2026)
Board definition from AMD's board store (`board_files/`, see `board_files/SOURCE.txt`).
Project `bd_pynqz2/ht.xpr`; reports in `reports/block_design_pynqz2/`. **This replaces `bd/`.**

| Setting or result | Value |
|---|---|
| PS input clock / ARM / FCLK0 | 50 MHz / 650 MHz / 100 MHz |
| UART | PS UART0, MIO 14-15 |
| DDR | MT41J256M16 RE-125, 16-bit |
| Timing | Met: setup +0.673 ns, hold +0.007 ns |
| Resources | 1813 LUT, 10237 FF, 32 BRAM |
| Bitstream | `bd_pynqz2/ht.runs/impl_1/system_wrapper.bit` |
| First test | `scripts/first_power_on.tcl` (**not yet run on a board**) |

`bd/` (and its bitstream) uses wrong processor settings for this board: do not load it.
`sw/ps_collect.c` is still not built; its stdout must use `ps7_uart_0`.
