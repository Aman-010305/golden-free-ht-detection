# CDC and hold-margin analysis (2026-12-09), from the routed design opened in the Vivado 2025.2 GUI

Evidence: `cdc_details.rpt`, `hold_worst10.rpt`, `drc.rpt`, `../../rtl/ro_sensor.v`, `ro_scan_ctrl.v`, `ro_cell.v`, `../../constraints/ro_sensors.tcl`, `../simulation/tb_cdc_protocol.log`.

## The crossings (all 408 findings are two signal groups)
| Rule | Count | Launch -> capture | What it is |
|---|---|---|---|
| CDC-7 critical | 208 | `u_scan/clr_reg/C` (clk_fpga_0) -> `count_reg/CLR`, `prescale_reg/CLR`, `overflow_reg/CLR` of the 8 sensors (8x24 + 8 + 8 = 208) | one shared asynchronous clear driven from the 100 MHz domain into eight ring-oscillator domains |
| CDC-15 warning | 200 | `g_s[n].u_sensor/count_reg[k]/C` (ro n, divided) -> `u_scan/counts_reg[k]/D` (clk_fpga_0) (8x24 + 8 overflow) | multi-bit counter sampled by the 100 MHz clock, enable-controlled (the capture register only loads in state CAPTURE) |

## Does the scan protocol really protect them?
Read from the RTL (not from an old report):
* **Clear (CDC-7):** `clr` is a registered output and changes only in IDLE, CAPTURE and CLEAR states. In all of these `enable` is `8'h00`: it is set to 0 when RUN ends and is raised for one sensor only after RELEASE (4 clocks after `clr` falls). With `enable = 0` the NAND of `ro_cell` holds the loop static (output 1), so no oscillator edge exists near the clear release: no recovery/removal violation and no metastability on the sensor flip-flops.
* **Capture (CDC-15):** the counters are read only in CAPTURE, after RUN ends and WAIT lasts `SETTLE = 16` clocks (160 ns) with `enable = 0`. The loop period is about 8 ns, so the counter is static for about 20 oscillator periods before it is sampled.
* **Simulation proof:** `tb/tb_cdc_protocol.v` checks three rules on the unchanged RTL over 4 full scans, all 8 sensors, 4 window lengths: R1 `clr` changes only while all enables are 0; R2 capture happens only after >= 16 stopped clocks and the count does not move during capture; R3 an oscillator starts >= 4 clocks after clear release. Result 7841 checks, 0 errors, ALL TESTS PASSED. Mutation check: with `SETTLE = 4` the same testbench reports 64 errors, so the checker can fail.
* The constraint file declares the ring-oscillator clocks asynchronous to the AXI clock (`set_clock_groups -asynchronous`) for these sensor groups only. That removes the paths from timing, so the protocol above, not STA, is what makes them safe. It is a deliberate, documented exception, not a hidden one, and it is not applied to the AXI/PS paths.

Verdict: **both crossings are protected by construction and by the simulation check; the CDC tool cannot see the protocol, so the 408 findings remain in the report and are not suppressed.** No RTL change was made. Remaining honest limits: the protection relies on the oscillator really stopping (true for this NAND-gated loop) and on `SETTLE` staying >= 16; a synchronizer cannot be inserted on a multi-bit counter without a handshake, and the protocol already is that handshake. A formal waiver document for a reviewer would still be needed if the course/project requires a clean CDC report.

## Hold margin 18 ps
* Worst hold path: `u_controller/g_trojan.u_t2_bank/grp[0].ring_reg[75] -> ring_reg[76]` (a plain shift register in the T2 Trojan bank, same clock, data delay 0.368 ns, clock skew 0.274 ns). Ten worst hold slacks: +0.018 ... +0.032 ns, all MET, all the same kind of FF-to-FF shift path.
* It is **not** in the sensor path, the AXI path or the CDC paths. The router places hold-critical paths just above 0 slack by design; the setup slack of the design is +0.920 ns and no endpoint fails (0 of 22675). DRC shows 0 errors; warnings only (LUTLP-2 and PDRC-153 x8 intentional ring-oscillator loops and gated clocks, PLHOLDVIO-2 x8, REQP-1839 x20 BRAM, RTSTAT-10, CHECK-3).
* Decision: no physical change. Hold slack is positive in the sign-off analysis; the bitstream has run on the board for thousands of scans with no fault. If a re-implementation were ever done, the T2 shift register would be the place to look.
