# CDC exception removed and design rebuilt (2026-12-09, approved by the user)

## What was changed
`constraints/ro_sensors.tcl`: the blanket `set_clock_groups -asynchronous` (AXI clock vs. all oscillator clocks) was removed. It is replaced by two `set_max_delay -datapath_only 10.0` constraints, one per real crossing:
1. `u_scan/clr_reg` -> CLR pins of every sensor counter/prescaler/overflow flop (208 endpoints)
2. sensor `count_reg`/`overflow_reg` -> the scan unit's capture registers (200 endpoints)
No RTL change. Original constraint, bitstream and routed checkpoint: `backup_pre_cdc_change/`. Rebuild: synth_1 + impl_1 + write_bitstream in the existing project `bd_pynqz2_v2/ht.xpr`, 3 minutes, status "write_bitstream Complete".

## Result (reports in this folder)
| Item | Before (blanket group) | After |
|---|---|---|
| WNS / WHS | +0.920 / +0.018 ns | +0.820 / +0.015 ns, 0 failing endpoints, "all user specified timing constraints are met" |
| Timed endpoints (setup) | 22675 | 23083 (the crossings are now timed) |
| Clear path (clr_reg -> CLR) | not timed | delay 3.37 ns, slack +6.22 ns against the 10 ns bound |
| Clock-pair exceptions | all AXI<->oscillator pairs excepted | only the two crossings are excepted (clock_interaction.rpt: "Max Delay Datapath Only"); every other pair (clk_fpga_0<->clk_fpga_0, ro<n>_div2<->ro<n>) is Timed and Clean |
| CDC report | 208 critical + 200 warning, no constraint | still 208 CDC-7 + 200 CDC-15, now listed with exception "Max Delay Datapath Only" |
| LUT / FF / BRAM | 1840 / 10237 / 32 | 1840 / 10237 / 32 (identical) |
| Worst hold path | T2 bank shift register | AXI interconnect skid buffer (vendor IP), +0.015 ns |

## What this does NOT claim
The CDC tool still reports the 408 findings: it cannot recognise the scan protocol (oscillators stopped when `clr` changes and for 16 clocks before capture), and no synchroniser exists. The crossings are protected by the protocol (tb/tb_cdc_protocol.v: 7841 checks, 0 errors; mutation with SETTLE=4 gives 64 errors) and now also have a bounded data-path delay instead of being invisible to timing. A report with zero CDC findings would need a handshake or synchroniser redesign, which was not done.

## Board verification of the new bitstream (REAL FPGA DATA, same ELFs and same models)
* Programmed from `bd_pynqz2_v2/ht.runs/impl_1/system_wrapper.bit` (SHA256 CF3E73CA...DAF7; old D7E17148...B277AB543).
* Forced demo `data/hardware/runs/20261209_153011_live/`: normal false alarms 0.000, T1 0.995, T2 0.635 (slow 3-of-20 0.995), T3 0.995, T4 FIFO alarm 1.000.
* Per-sensor mean counts versus the old build: within 0.11 % for all conditions; Trojan effects unchanged.
* Natural firmware run `20261209_153212_live/`: T1 0.995, T2 0.995, T4 0.995 (FIFO 0.993), normal 0.000.
* Register-level natural test: 22 of 22 checks passed (`data/hardware/raw/natural_trigger_test_newbit_20261209.log`).
* New XSA with the new bitstream: `vitis/ht_pynqz2_v2_cdcfix.xsa` (the existing Vitis platform was not changed; address map and firmware are unaffected).
