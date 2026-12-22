# Ring Oscillator Sensor Architecture

> **No oscillator has run on hardware.** Simulation uses a behavioural clock; implementation shows
> only that the circuit was built as intended.

## Blocks
| File | Content |
|---|---|
| `rtl/ro_cell.v` | 1 NAND (enable) + 6 inverters. `SYNTHESIS`: explicit LUTs with `DONT_TOUCH`; simulation: clock model |
| `rtl/ro_sensor.v` | Oscillator, divide-by-2, 24-bit counter, sticky overflow |
| `rtl/ro_scan_ctrl.v` | 8 sensors one at a time: clear, release, run 2^W clocks, stop, wait 16, capture |
| `rtl/monitor_axi_slave.v` | AXI4-Lite registers, held snapshot, Trojan flags |

Window default 2^16 clocks (655 us), range 2^10-2^20; 8 sensors take about 5.25 ms.
`count` = oscillator periods / 2. At 600 MHz and 2^20 clocks it would reach 3.1 million of the
16.7 million range.

## Clock domains and reset
- Counters run on the oscillator's own clock. Counts are copied only after the oscillator has
  stopped for 16 clocks, so the bits are static.
- Counter clear is asynchronous and applied only while the oscillator is off (also by system reset).
- `report_cdc` lists these deliberately: CDC-7 on the asynchronous clears and CDC-15 on the capture
  registers. They are accepted on the basis above; **hardware must confirm** there are no
  mis-counts from the enable edges.

## Monitor registers (base 0x43C1_0000 in the build; offsets)
| Offset | Name | Access | Fields |
|---|---|---|---|
| 0x000 | MON_ID | RO | 0x4D4F4E02 |
| 0x004 | MON_CTRL | RW | [0] single scan (self-clearing), [1] continuous, [2] clear sequence and flags (self-clearing) |
| 0x008 | MON_STATUS | mixed | [0] busy; [1] sample ready (write 1 to clear); [2] overrun (W1C); [5] fault (W1C) |
| 0x00C | WINDOW_LOG2 | RW | 10-20, reset 16; other values or write while busy: SLVERR |
| 0x010 | SAMPLE_SEQ | RO | Number of the held sample |
| 0x014 | SAMPLE_FLAGS | RO | [0] a payload was on; [1] all off at some time; [2] changed; [3] zero count; [4] overflow; [11:8] channels on at some time; [15:12] on throughout; [19:16] armed |
| 0x018 | SENSOR_COUNT | RO | 8 |
| 0x020-0x03C | RO_COUNT0-7 | RO | [23:0] |
| 0x040 | TROJAN_STATUS | RO | `trojan_status[31:0]` |
| 0x044 | TROJAN_EVENTS | RO | `trojan_status[63:32]` |

Other offsets return SLVERR. A published sample does not change until software clears "sample
ready"; scans finished meanwhile are dropped, set overrun and still use a sequence number.
Detection, parameter and log registers from the earlier specification are not implemented.

## Placement and constraints (`constraints/ro_sensors.tcl`)
- `ALLOW_COMBINATORIAL_LOOPS` on one net of each of the 8 loops (DRC shows LUTLP-2 "allowed").
- Same shape for every sensor: 4 LUTs in one slice, 3 in the slice above, fixed BEL and input pins.
- Sensors 0-3 inside the payload region (X36/X54, Y30/Y50); 4-7 farther away.
- Toggle banks held in a pblock X26-X65, Y0-Y74. T3 BRAMs are placed by the tool.
- Oscillator and divided clocks declared (2 ns assumed period), asynchronous to the AXI clock.
- The sites are for the XC7Z020 die.

Post-route inspection is in `reports/implementation/sensor_inspection.txt`: 7 stages per sensor at
the requested sites, and a rough static estimate of 63-67 MHz. That is **not** a measurement; the
real frequency may differ considerably. A longer-than-expected routing delay probably comes from the
fixed input pins and slice-to-slice hops.

## What affects a reading
| Effect | Consequence | Handling |
|---|---|---|
| Switching activity (the signal sought) | Local supply droop slows nearby loops | Spatial pattern across 8 sensors |
| Die temperature | Slows or speeds all loops, slowly | Remove sensor mean (feature set B); log temperature |
| Supply voltage | Strong effect on all loops | Same; log VCCINT |
| Added Trojan logic | Changes placement and routing of everything | Compare only data from **one** bitstream |
| Build-to-build variation | Different frequencies | Retrain after every new bitstream |
| Sensors' own activity | Self-heating, coupling | One sensor at a time |
| Software workload | Noise | Fixed workload, recorded as `workload_id` |

## Limits
Behavioural simulation cannot show oscillation, frequency, sensitivity, jitter, locking between
loops, or prescaler behaviour at the real frequency. All of these need the board.

## Implementation results (post-route, xc7z020clg400-1)
- Timing met: WNS +0.167 ns, hold +0.009 ns, 0 failing endpoints, 0 unrouted nets. The oscillator
  domains were checked against an assumed 2 ns period.
- 8 intentional loops reported and allowed; 8 gated-clock warnings (a LUT drives each prescaler,
  which is the point of the circuit).
- **Does a sensor respond to a Trojan? Not investigated: it needs the board.** The only available
  indication is the power estimate: T1 +73 mW, T2 +72 mW, T3 +109 mW at full intensity.

## Update: assumed oscillator period
The constraint now assumes 3 ns (333 MHz) instead of 2 ns. The "2 ns" statements above describe the
earlier script build. With 2 ns the block design missed timing by 0.044 ns on one prescaler path;
with 3 ns it meets timing (+0.673 ns). Confirm the real frequency on the board.
