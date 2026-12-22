# Trojan Design (research Trojans, off by default)

## Files
| File | Content |
|---|---|
| `rtl/trojan_ctrl.v` | Arming, triggers, state machines, time limit, counters, status |
| `rtl/trojan_toggle_bank.v` | 8 x 512 flip-flop circular shift registers (T1 and T2 each have one) |
| `rtl/trojan_bram_hammer.v` | T3: private RAMB36 blocks |
| `rtl/axi4_lite_slave.v` | Parameters, `trojan_status` output, XOR on FIFO write data, `generate` block |

## Parameters of `axi4_lite_slave`
| Parameter | Default | Meaning |
|---|---|---|
| `TROJAN_INCLUDE` | 0 | 0: no Trojan logic; status output is constant 0 |
| `TROJAN_FORCE_EN` | 0 | 1: allow forced activation |
| `T1_GROUP_FF` | 512 | Flip-flops per group; bank = 8 groups = 4096 |
| `T3_NUM_BRAM` | 32 | 4, 8, 16 or 32 |
| `T2_BIT_LOG2_MIN` | 18 | Smallest T2 bit time; testbenches use 4 |
| `LIMIT_LOG2_DEFAULT` | 28 | Default time limit 2^28 clocks (2.7 s at 100 MHz) |

## Registers (existing offsets; storage and read-back unchanged)
`TROJAN_CFG` 0x14: [0] ARM; [5:4] variant (0=T1 ... 3=T4); [9:8] intensity; [15:12] variant mask
(bit 0 = T1; 0 means use [5:4]); [31:16] key `0x7A5C`.
`ACT_MODE` 0x18: [0] FORCE; [1] REPEAT; [12:8] time limit log2 (0 = default, 10-30);
[20:16] T2 bit time log2 (0 = 22, `T2_BIT_LOG2_MIN`-24).

## Activation rules
States: 0 DISARMED, 1 ARMED, 2 TRIGGERED, 3 ACTIVE, 4 EXPIRED (one state machine per variant).
- Arming happens only when "correct key and ARM=1" changes from false to true.
- Changing mask or intensity while armed disarms; write ARM=0, then 1.
- Disarm or reset stops payloads and clears trigger progress. `CTRL[1]` (FIFO clear) does not.
- The time limit counts from the first trigger, including waiting and repeats, then EXPIRED.
- `CTRL[2]` clears the event counters; they saturate. Events in the arming clock are not counted.

## The four Trojans
| | Trigger (after arming) | Payload |
|---|---|---|
| T1 | Accepted pushes `0xDE`, `0xAD` consecutively (rejected pushes ignored) | Bank toggles every clock; intensity 0-3 = 512/1024/2048/4096 FF |
| T2 | 32nd FIFO pop | Popped byte sent MSB first: bank on for each 1 bit. Forced mode sends `0xA5`. REPEAT resends |
| T3 | 4th rejected (overflow) push | BRAMs read and written every clock; intensity uses 1/8, 1/4, 1/2, all |
| T4 | `0x5A` pushed while 8 or more bytes are stored | Bit 0 of the next 4 pushed bytes inverted (not the `0x5A`). REPEAT returns to ARMED |

How they work: T1/T2 are flip-flops initialised `0101...` that rotate under a clock enable, so every
flip-flop toggles without any logic LUT. T3 writes alternating data while reading the old word.
T4 XORs one bit of the FIFO write data from a registered flag, so it adds no long timing path; the
`DATA_IN` register still shows the original byte, which is why only a data check reveals it.

## Status word `trojan_status`
[11:0] state per variant (T1 in [2:0]) · [15:12] payload on · [19:16] timed out · [23:20] armed ·
[25:24] intensity · [26] forced · [27] included · [47:32] activations · [63:48] events
(T4 bytes corrupted + T2 bits sent). Readable over AXI only through the monitor slave.

## Changes against the earlier plan
- **Variant mask added** so several Trojans can be armed together (requested data set).
- **T2 has its own toggle bank** (the plan shared T1's); otherwise T1+T2 would be indistinct.
- T2's bit timer starts at the trigger.
- Defaults O1, O2 and S1-S9 from the Stage B plan were used without separate approval.

## Issue found by synthesis and fixed
With identical contents in every BRAM, synthesis merged them (32 requested, 16 built; 8 gave 5).
Each block now has its own address order and data. Verified counts: 4, 8, 16, 32.

## Verification
`tb/tb_trojan_full.v` (tops `tb_trojan_full`, `tb_trojan_noforce`, `tb_trojan_off`),
`tb/tb_trojan.v` (waveform demo, `sim/wave_trojan.tcl`), `tb/tb_system.v`. Results:
[Stage_Implementation_Report.md](Stage_Implementation_Report.md).

## Safety
Off by default; key required; fixed payload size; hardware time limit; reset stops everything.
The payloads act only inside this design. Do not reuse them outside this research setup.
