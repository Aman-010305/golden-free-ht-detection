# Stage A Specification, version 2 (for approval)

Project: FPGA-Based Hardware Trojan Detection Using Ring Oscillator Sensors and GMM.
Date: 1 December 2026. Supersedes `Stage_A_Specification.md` (v0.1, kept unchanged).
**No RTL, testbench, constraint or Vivado file was changed to produce this document.**

Labels: **CONFIRMED** (checked in the files or by running it) · **PROPOSED** (design choice) ·
**ESTIMATED** (calculation or judgement, to be measured) · **OPEN** (needs your decision).

---

## 0. What changed from v0.1 after technical review

| # | Problem found in v0.1 | Correction |
|---|---|---|
| 1 | Reading 8 counts over AXI could mix two scans | Snapshot held until software acknowledges (F) |
| 2 | T2 samples were labelled anomalous even while the payload was off | Separate `payload_on` status and per-scan flags (C) |
| 3 | T4 is active for only 4 bytes, so almost no T4 data could be collected | Optional repeat mode (C) |
| 4 | Mean-removed 8 features are linearly dependent (rank 7), giving a singular covariance | Use 7 of them (G) |
| 5 | Training target of 5000 samples is only about 26 s of data | Targets by session and duration (G) |
| 6 | Pilot needed hardware readout that was scheduled later | Minimal readout moved into Stage C (J) |
| 7 | Toggle bank as inverters would use one LUT per flip-flop | Circular shift register, almost no LUTs (C) |
| 8 | Address repetition was only noted | Confirmed by simulation; fix without code change (F) |
| 9 | Hardware sample log assumed necessary | Not required for the first version (E) |
| 10 | Saturated features could look closer to normal | Any saturation forces an anomaly flag (G) |

---

## A. Existing project verification

**CONFIRMED by re-running on 1 December 2026 (Vivado 2025.2 command line):**

| Item | Result |
|---|---|
| RTL | `axi4_lite_slave.v` (top), `register_bank.v`, `sync_fifo.v`; top instantiates the other two |
| Registers | 7, at 0x00-0x18 |
| `tb_sync_fifo` | 228 checks, 0 errors |
| `tb_axi4_lite_slave` | 67 checks, 0 errors |
| `tb_sync_fifo_full` | 12183 checks, 0 errors |
| `tb_axi4_lite_slave_full` | 8536 checks, 0 errors |
| Synthesis, top, out of context, `clg400` | 0 errors, 0 critical warnings, 18 unused-port warnings, 0 latches |
| Utilization | 123 LUTs (8 as memory), 198 FFs, 0 BRAM, 0 DSP |
| Top-level port bits | 205 |
| Vivado project | Part `xc7z020clg400-1`; contains 3 RTL files and the 2 demo testbenches |
| Waveform scripts and PDF report | Present |
| `constraints/` | Empty |

All reported figures match the files. No discrepancy found.

**Not re-checked today:** your Vivado GUI runs, and the content of the PDF report.

**Toolchain:** Vitis folder present. The part `clg484` is installed, but **no ZedBoard board
definition** was found (needed for the processor DDR and MIO preset). Python **scikit-learn is not
installed** (needed in Stage E).

**Not implemented:** Trojan RTL, RO sensors, counters, constraints, monitor interface, sample
storage, Python pipeline, GMM engine, processor software, UART, PS/PL integration, hardware tests.

### Board, part and pins

- **CONFIRMED:** the project stays at `xc7z020clg400-1`. The ZedBoard user's guide lists
  `XC7Z020-1CLG484C`.
- **Check the marking on the chip** before implementation. If it reads CLG484, change the part in
  *Settings > General > Project device* to `xc7z020clg484-1`, install the board definition, and
  re-run synthesis. If it reads CLG400, the board is not a standard ZedBoard: its model, UART pins
  and preset must be identified first.
- RTL simulation does not depend on the package. Pin assignments, implementation and bitstream do;
  a bitstream for one package cannot be used on the other.
- **The 205 port bits are not 205 physical pins.** In the planned block design the AXI signals are
  wires inside the chip between processor (PS) and fabric (PL). UART uses dedicated PS pins and the
  clock comes from the PS, so the design may need **no PL pins at all** (optional status LEDs only).
  Synthesizing the slave alone "out of context" is therefore correct; placing it alone on pins is
  not possible (125 I/O available on `clg400`).

---

## B. System architecture (PROPOSED)

```
  PC  <==== USB-UART ====  ARM PS: UART1 (MIO 48-49), XADC access, DDR
                                 |  M_AXI_GP0 (AXI3)         FCLK_CLK0 = 100 MHz
                                 v                           Processor System Reset
                          AXI SmartConnect
             +-------------------+------------------------------+
             | 0x43C0_0000                                      | 0x43C1_0000
             v                                                  v
  axi4_lite_slave  (existing)                       monitor_axi_slave  (new)
    register_bank                                     scan controller ---> RO0..RO7 + counters
    sync_fifo                                         snapshot registers <---'
    [TROJAN_INCLUDE]                                  GMM engine <--- parameter RAM
      trojan_ctrl      --- state, payload_on --->     detection status
      toggle bank (T1, T2)                            (sample log: reserved, not built)
      BRAM hammer (T3)
      write-data XOR (T4)
             \________ shared supply network and die temperature ________/
                                 (what the ROs sense)
```

| Path | Flow |
|---|---|
| Control | PC > UART > PS software > AXI > registers of either slave |
| Workload | PS software > AXI > existing slave > FIFO |
| Measurement | RO > counter (RO clock) > stop > stable capture (100 MHz) > snapshot |
| Detection | Snapshot > scaling > GMM engine > score, threshold, M-of-N filter |
| Parameters | Python > header file > PS > `PARAM_DATA` > parameter RAM |
| Report | Detection registers > PS > UART > PC (CSV) |
| Storage | PS reads each snapshot and buffers it in processor memory |

**Why a second slave (retained):** no change to the existing register map or its tests, no address
conflict, and the detector is separate from the logic under suspicion. Cost: a second AXI handshake
module and the interconnect.

**Connections:** both slaves use `FCLK_CLK0`; `peripheral_aresetn` from Processor System Reset gives
the synchronous reset release the existing slave expects. The slaves are added to the block design
as module references (the `s_axi_` port names should be recognized as AXI; verify in Stage C).
Addresses are **PROPOSED**; the Vivado Address Editor assigns them.

---

## C. Trojan specification

### Activation states (PROPOSED)

| State | Code | Meaning | Leaves when |
|---|---|---|---|
| DISARMED | 0 | Nothing can happen; reset state | Armed with key |
| ARMED | 1 | Trigger logic watching | Trigger occurs, or disarm |
| TRIGGERED | 2 | Condition met and latched; payload not yet switching | Payload start point |
| ACTIVE | 3 | Payload operating | Payload completes, time limit, or disarm |
| EXPIRED | 4 | Finished or timed out; payload off | Disarm only |

- Arming: `TROJAN_CFG[31:16] = 0x7A5C` and bit 0 = 1. Arming is not activation.
- Disarm (bit 0 = 0, wrong key, or reset): payload off on the next clock, trigger progress cleared.
  Changing variant or intensity while armed also returns to DISARMED first.
- Forced mode (`ACT_MODE[0]`, parameter `TROJAN_FORCE_EN`): skips the trigger; still needs arming.
- Time limit: 2^`ACT_MODE[12:8]` clocks; 0 means 2^28 (2.7 s); accepted range 10-30 (30 = 10.7 s).
- FIFO clear (`CTRL[1]`) does not disarm.
- One variant at a time.

### Compatibility with the existing registers

`TROJAN_CFG` and `ACT_MODE` keep their storage and read-back behaviour exactly. Their bits gain a
meaning only when `TROJAN_INCLUDE = 1` (default 0). Existing testbenches never write the key, so
they cannot arm a Trojan. `CONFIG_VALID` is unaffected.

`TROJAN_CFG`: [0] ARM; [5:4] variant (0 = T1 ... 3 = T4); [9:8] intensity; [31:16] key.
`ACT_MODE`: [0] FORCE; [1] REPEAT; [12:8] time limit; [20:16] T2 bit period (0 = 22, range 18-24).

### Variants

| | T1 toggle bank | T2 modulated leaker | T3 BRAM hammer | T4 data corruptor |
|---|---|---|---|---|
| Trigger source | Accepted pushes | Accepted FIFO pops | Rejected pushes | Accepted pushes and level |
| Trigger | `0xDE` then `0xAD` as consecutive pushes | 32nd pop after arming | 4th overflow after arming | `0x5A` pushed while 8 or more already stored |
| TRIGGERED until | Next clock | Next bit boundary | Next clock | Next accepted push |
| Payload | Bank toggles every clock | Byte popped at the trigger is sent MSB first: bit 1 = bank on | Spare BRAMs read and write every clock | Bit 0 inverted on next 4 pushed bytes (not the trigger byte) |
| Intensity 0-3 | 512, 1024, 2048, 4096 FF | same bank | 4, 8, 16, 32 BRAM36 | unused |
| Completes | Time limit only | After 8 bits | Time limit only | After 4 bytes |
| With REPEAT = 1 | - | Resend byte until limit | - | Return to ARMED and fire again |
| Event counter | Activations | Activations, bits sent | Activations | Activations, bytes corrupted |
| Expected RO response (ESTIMATED) | Count drop near the bank; clearest | Steps between two levels | Drop with a different spatial pattern; may be weak | None expected (negative control) |
| Simulation check | State order; bank toggles | Transmitted bits equal captured byte | BRAM enables and data activity | Scoreboard finds exactly 4 changed bytes |
| Cost (ESTIMATED) | Up to 4096 FF (3.8 %), few LUTs | Controller only (shares bank) | Up to 32 BRAM36 (23 %) | Few LUTs; one XOR on write data |
| Timing risk | High fan-out enable | Same as T1 | BRAM placement | Adds a gate on FIFO write data |

### Implementation notes and practicality review

- **Toggle bank:** a circular shift register initialized `0101...` with a clock enable. Every
  flip-flop toggles while enabled. Do not reset it. Protect with `DONT_TOUCH` and
  `shreg_extract = "no"`, or synthesis removes or compresses it.
- **BRAM hammer:** feed the read data into a kept register so the memories are not optimized away.
  Whether 4 BRAMs are visible to an RO is unknown; sizes are parameters and the pilot decides.
- **T2 timing:** 2^22 clocks = 41.9 ms, about 8 scans per bit, 335 ms for a byte. Reasonable for the
  first test; configurable. A byte of `0x00` produces no activity, so test with `0xA5`.
- **T4:** four bytes corrupt in microseconds. Use REPEAT with a matching workload to collect a T4
  data set, and record the number of corrupted bytes per sample. (**OPEN O1**)
- **Dormant or armed but inactive Trojans are not expected to be detectable.**
- The normal workload must not depend on the Trojan being disarmed to stay trigger-free; record the
  Trojan state with every sample.

---

## D. RO sensor specification

| Item | PROPOSED | Review |
|---|---|---|
| Number | 8, parameter | 4 near payload area, 4 farther; enough for a first spatial pattern; pilot may change it |
| Structure | 1 NAND (enable) + 6 inverters, parameter `STAGES` | 7 inversions (odd), so it oscillates |
| Enable | NAND input; 0 at reset | Loop is static when disabled |
| Frequency | 100-600 MHz (ESTIMATED) | Depends on placement; if too fast for the first flip-flop, lengthen the loop |
| Prescaler | Toggle flip-flop (divide by 2) clocked by the RO | Halves the counter clock |
| Counter | 24 bit on the prescaled clock | Range 16,777,215 |
| Window | 2^16 clocks of 100 MHz = 655.36 us; selectable 2^10 to 2^20 | Resolution about 30 ppm at 100 MHz and 2^16 |
| Scan | One RO at a time | Less coupling and self-heating |

**Overflow:** worst case 600 MHz and 2^20 clocks (10.5 ms) gives 3,145,728 counts, 19 % of range.
Also provide a sticky overflow bit and a "count is zero" fault bit.

**Sequence and clock-domain crossing**

1. RO disabled: assert asynchronous clear of prescaler and counter, then release.
2. Enable the RO. The enable is also the measurement window.
3. After the window, disable the RO.
4. Wait 16 clocks (parameter) for the loop and counter to stop.
5. Copy the now-static count into a 100 MHz register.
6. Move to the next sensor. After sensor 7, publish the snapshot with its sequence number.

The count is read only after the RO is stopped, so no multi-bit synchronizer is needed; the capture
path is constrained as a false path or with a max delay. Risks: a short pulse when disabling could
mis-clock the prescaler (error of a few counts), and a dead loop reads zero. The pilot must show
the repeat-to-repeat spread.

**Scan time (ESTIMATED):** 5.243 ms plus a few clocks, about 190 snapshots per second.

**Calibration:** per-sensor mean and scale from normal training data (each placed loop has its own
frequency); a reference run at the start of each session; temperature and VCCINT logged.

### Physical constraints

| Constraint | Need | Note |
|---|---|---|
| `DONT_TOUCH` on loop LUTs | Required | Or synthesis simplifies the inverter chain |
| `ALLOW_COMBINATORIAL_LOOPS TRUE` on one net of each loop | Required | Avoids DRC LUTLP-1 at bitstream; do not downgrade the check globally |
| `LOC`, `BEL` | Strongly recommended | Same relative shape for every sensor, repeatable between builds |
| `LOCK_PINS` | Recommended | Keeps LUT input choice, hence delay, fixed |
| Pblocks | Recommended | Separate sensors; keep payload placement known |
| Timing exceptions or a clock definition on the RO net | Required, exact form tool-dependent | Verify in the timing report that RO paths are handled deliberately |

**Verify experimentally:** all stages exist in the implemented netlist, each sensor counts, counts
are repeatable, and neighbours do not lock to each other.

**One bitstream** must produce all normal and Trojan data; a rebuild changes routing and frequency.

**Simulation versus hardware:** simulation uses a behavioural clock model (seeded period, jitter and
an activity term). It verifies sequencing, counting and registers only. It cannot show that a loop
oscillates, what its frequency is, or that a Trojan is detectable.

**Environment:** XADC gives die temperature (code x 503.975 / 4096 - 273.15) and VCCINT
(code / 4096 x 3 V), read by the PS. Metadata only at first, not GMM features.

---

## E. FIFO, BRAM and resource budget

**The existing 16 x 8 FIFO is kept unchanged.** It is the controller's data buffer (LUT RAM, no
BRAM). It is not used for measurements: one record is about 64 bytes, four times its capacity.

**Record:** 16 words x 32 bits = 64 bytes (sequence, flags, 8 counts, score, decision, 4 spare).

| Rate | Value |
|---|---|
| Records per second | about 190 |
| Binary data | about 12.2 kB/s |
| Text lines (about 100 bytes) | about 19 kB/s |
| UART at 115200 baud | about 11.5 kB/s |

**Decision (PROPOSED, OPEN O3): hardware BRAM sample logging is NOT required in the first version.**
The PS can read a snapshot every 5.2 ms and buffer it in its own memory, which is far larger. It
sends every second sample as text over UART (95 lines/s). All samples are still scored in PL, and
lost samples show as gaps in `SAMPLE_SEQ`. Add a log only if gaps are measured: 256 records =
16 KB = **4 BRAM36**.

**BRAM is required for T3.** T3 uses **its own BRAMs**, never shared with a log or parameters:
the hammer overwrites data, would contend for ports, and Trojan logic must not reach detector
memory.

| Use | BRAM36 | Stage |
|---|---|---|
| Existing FIFO | 0 | done |
| GMM parameters (198 words) | 0.5 (one BRAM18) | F |
| T3 payload | 4 to 32 | B |
| Sample log (reserved, optional) | 0 (4 if added) | D |
| PS buffering | 0 (processor memory) | D |
| **Maximum total** | **32.5 of 140 (23 %), 36.5 with log** | |

### Resource budget

| Block | LUT | FF | BRAM36 | DSP |
|---|---|---|---|---|
| Existing slave (CONFIRMED) | 123 | 198 | 0 | 0 |
| Trojan control and T1/T2 bank | 200 | 4300 | 0 | 0 |
| T3 | 100 | 100 | up to 32 | 0 |
| 8 sensors and scan | 500 | 400 | 0 | 0 |
| Monitor slave | 500 | 700 | 0 | 0 |
| GMM engine | 800 | 600 | 0.5 | 2-4 |
| Interconnect and reset | 2000 | 2000 | 0 | 0 |
| **Total (ESTIMATED except first row)** | about 4200 (8 %) | about 8300 (8 %) | 32.5 (23 %) | 4 (2 %) |

Device: 53,200 LUT, 106,400 FF, 140 BRAM36, 220 DSP.

---

## F. AXI4-Lite register map

All registers are 32 bits, word aligned. Access: RO, RW, W1C (write 1 clears), W1S (write 1 sets
until reset), SC (write 1, self-clearing). Reserved bits read 0.

### Address decode (CONFIRMED by simulation)

With `ADDR_WIDTH = 8` and only the low 8 address bits connected, a write to offset `0x100`
returned OKAY and set `CTRL.ENABLE`: registers repeat every 256 bytes inside a 4 KB window. It
matters because a stray access could push, clear or arm. With the existing parameter set to
`ADDR_WIDTH = 12`, the same write returned SLVERR. **PROPOSED:** set `ADDR_WIDTH = 12` for both
slaves in the block design. No RTL edit; existing testbenches keep 8.

### Existing slave, base 0x43C0_0000 (unchanged offsets and access)

| Offset | Name | Access | Reset | Fields and function |
|---|---|---|---|---|
| 0x00 | CTRL | RW | 0x0 | [0] ENABLE (stored, gates nothing); [1] FIFO clear SC; [2] counter-clear pulse SC |
| 0x04 | STATUS | RO | 0x4 | [0] BUSY; [1] FULL; [2] EMPTY; [3] OVERFLOW; [4] UNDERFLOW; [5] CONFIG_VALID |
| 0x08 | DATA_IN | RW | 0x0 | Write with WSTRB[0] pushes [7:0]; reads last accepted word |
| 0x0C | DATA_OUT | RO | 0x0 | [7:0] oldest byte, popped on read; empty gives SLVERR |
| 0x10 | FIFO_LEVEL | RO | 0x0 | [4:0] 0-16 |
| 0x14 | TROJAN_CFG | RW | 0x0 | Storage as today; fields in section C when included |
| 0x18 | ACT_MODE | RW | 0x0 | Storage as today; fields in section C when included |

### Monitor slave, base 0x43C1_0000 (PROPOSED)

| Offset | Name | Access | Reset | Fields and function |
|---|---|---|---|---|
| 0x000 | MON_ID | RO | 0x4D4F4E02 | Identification and version |
| 0x004 | MON_CTRL | mixed | 0x0 | [0] single scan SC; [1] continuous RW; [2] clear counters SC |
| 0x008 | MON_STATUS | mixed | 0x0 | [0] busy RO; [1] sample ready W1C; [2] overrun W1C; [3] parameters valid RO; [4] locked RO; [5] sensor fault W1C |
| 0x00C | WINDOW_LOG2 | RW | 16 | [4:0] 10-20; other values SLVERR; write while busy SLVERR |
| 0x010 | SAMPLE_SEQ | RO | 0x0 | Number of the held snapshot |
| 0x014 | SAMPLE_FLAGS | RO | 0x0 | [0] payload on seen; [1] payload off seen; [2] state changed; [3] zero count; [4] count overflow; [9:8] variant; [10] forced |
| 0x018 | SENSOR_COUNT | RO | 8 | Number of sensors |
| 0x020-0x03C | RO_COUNT0-7 | RO | 0x0 | [23:0] prescaled count, sensor n at 0x020 + 4n |
| 0x040 | TROJAN_STATUS | RO | 0x0 | [2:0] state; [3] payload_on; [4] timed out; [5] forced; [7:6] variant; [9:8] intensity; [31] Trojan logic included |
| 0x044 | TROJAN_EVENTS | RO | 0x0 | [15:0] activations; [31:16] T4 bytes corrupted or T2 bits sent |
| 0x060 | DET_CTRL | RW | 0x5300 | [0] enable; [11:8] M (3); [15:12] N (5); needs 1 <= M <= N |
| 0x064 | DET_STATUS | mixed | 0x0 | [0] valid RO; [1] raw anomaly RO; [2] filtered alarm RO; [3] sticky alarm W1C; [4] saturation RO |
| 0x068 | DET_SCORE | RO | 0x0 | Signed Q24.8 score of the held snapshot |
| 0x06C | DET_ANOM_COUNT | RO | 0x0 | Anomalous samples since counter clear |
| 0x070 | DET_CYCLES | RO | 0x0 | Clocks used by the last inference |
| 0x080 | PARAM_ADDR | RW | 0x0 | [8:0] parameter index |
| 0x084 | PARAM_DATA | RW | 0x0 | Write or read at PARAM_ADDR, then address + 1 on write; locked gives SLVERR |
| 0x088 | PARAM_CTRL | mixed | 0x0 | [0] commit SC; [1] lock W1S |
| 0x08C | PARAM_CHECKSUM | RO | 0x0 | Sum of parameter words modulo 2^32 |
| 0x0C0 | LOG_CTRL | reserved | - | Reserved for optional log: SLVERR in this version |
| 0x0C4 | LOG_STATUS | reserved | - | same |
| 0x0C8 | LOG_ADDR | reserved | - | same |
| 0x0CC | LOG_DATA | reserved | - | same |

Unmapped offsets return SLVERR. All offsets are multiples of 4 and none overlap; the two slaves
have separate 4 KB windows.

**Snapshot rule:** sequence, flags, counts, score and decision are published together and set
"sample ready". They do not change until software writes 1 to that bit. A scan that completes while
one is held is dropped and sets "overrun"; its sequence number is still consumed.

**Parameter rule:** detection is disabled until commit; writing is refused after lock until reset.

---

## G. GMM specification

### Model and score

One-class GMM trained on normal data only. For D features and component k with weight w_k, mean
mu_k and precision factor U_k (upper triangular, precision = U_k U_k^T, scikit-learn's
`precisions_cholesky_`):

```
y   = (x - mu_k) U_k                    y_j = sum over i <= j of (x_i - mu_i) U_ij
c_k = ln w_k + sum_i ln U_ii - (D/2) ln(2 pi)
s_k = c_k - 0.5 * sum_j y_j^2           = ln( w_k * N(x | mu_k, Sigma_k) )
exact score  = ln sum_k exp(s_k)
FPGA score   = max_k s_k
anomaly      = (score < threshold)  OR  any saturation
```

**CONFIRMED numerically:** the `c_k - 0.5 sum y^2` form matched a direct Gaussian density to within
4 x 10^-12 over 2000 random cases (NumPy, not yet scikit-learn).

**Effect of max instead of log-sum-exp:** `max <= exact <= max + ln K`, so at most 1.39 for K = 4
(largest seen in the random test 0.69). The max score is never higher than exact. Therefore the
**threshold is chosen using the max score**, and Python reports how often exact and max decisions
differ on validation and test data. If that exceeds 0.5 %, add a small correction table.

### Features

Mode A: 8 standardized counts. Mode B: counts minus the 8-sensor mean, **using 7 of them** (all 8
are linearly dependent, rank 7). Mode B cancels common drift but may also cancel a chip-wide Trojan
effect; compare both. Engine supports D up to 8.

### Training procedure

1. Load hardware CSV; drop mixed samples (state changed), faults and overflows.
2. Split by session. Fit offsets and scales on training sessions only.
3. Fit full-covariance GMMs, K = 1 to 4, several random starts, `reg_covar` about 1e-4 (bounds the
   precision entries). K = 1 is the Mahalanobis baseline.
4. Choose K by BIC, and confirm with log-likelihood on validation sessions (neighbouring samples are
   correlated, so BIC alone can favour too many components).
5. Threshold = 1st percentile of validation-normal max scores (**OPEN O4**), then M-of-N filter.
6. Test once on unseen sessions.

### CSV format

```
source,board_id,session_id,sample_seq,time_ms,workload_id,operating_note,window_log2,
temp_c,vccint_v,ro0,ro1,ro2,ro3,ro4,ro5,ro6,ro7,
variant,intensity,state,forced,payload_on_seen,payload_off_seen,state_changed,events,
fault,label
```

`source` is `sim` or `hw`; the two are never mixed. `label`: 1 if payload on for the whole scan,
0 if off for the whole scan; otherwise dropped. For T4, "on" means the corruptor was active and
`events` records bytes changed.

### Data amounts (PROPOSED starting point)

| Set | Content |
|---|---|
| Train | Normal; at least 6 sessions of 10 minutes, different power-ups and days |
| Validation | Normal; at least 2 further sessions |
| Test | At least 2 normal sessions, plus T1-T4 at each intensity, repeated activations, unseen sessions |

Interleave normal and Trojan periods so temperature drift does not line up with labels.

### Report

False-positive rate, false-negative rate per variant and intensity, ROC, detection delay, and
results with and without the M-of-N filter. T4 is expected to be missed.

**Golden-free scope (OPEN O5):** training uses the same chip with the Trojan inactive. This assumes
a trusted enrollment period, and the dormant Trojan logic is part of that baseline.

### Fixed point (PROPOSED, to be confirmed with real data)

| Quantity | Format | Rule |
|---|---|---|
| Raw count, offset | 24-bit unsigned | |
| delta = count - offset | 25-bit signed | exact |
| Scale and shift | 18-bit signed positive, 5-bit shift per feature | `x = round(delta * scale / 2^shift)` |
| x, mean | 16-bit signed Q6.10 | saturate, set flag |
| x - mean | 17-bit signed | exact |
| U entries | 25-bit signed Q13.12 | exporter fails if out of range |
| y accumulator | 48-bit signed, 22 fraction bits | exact |
| y | 18-bit signed Q10.8 | round, saturate, set flag |
| Distance | 40-bit unsigned Q24.16 | maximum 8 x 512^2 = 2^21, fits |
| c_k, score, threshold | 32-bit signed Q24.8 | `0.5 * distance` rounded to Q24.8 |

Rounding everywhere: add half of the discarded unit, then arithmetic shift. Saturation clamps to the
most positive or negative value. The strict comparison is `score < threshold`.

**Precision risks:** strongly correlated sensors give large U entries, which amplify the 2^-10 input
step; a clamped x or y changes the distance, hence the forced anomaly flag; training data may show
that the formats need changing.

**Cost (ESTIMATED):** about 36 multiply-accumulates and 8 squares per component; with K = 4 a few
hundred clocks and 2-4 DSPs. Report actual values from simulation (`DET_CYCLES`) and synthesis.

**Parameters:** 8 offsets, 8 scale/shift words, 32 means, 144 U entries, 4 constants, 1 threshold,
1 configuration word = 198 words.

### Verification

1. Python floating point with exact log-sum-exp (reference).
2. Python floating point with max.
3. Python integer model (the definition of correct hardware behaviour).
4. Verilog engine: **bit-exact** against 3 on every vector, including score and flags.
5. Vectors: normal, anomalous, score exactly at threshold and one step either side, each saturation,
   zero and maximum counts, K = 1 to 4, D = 7 and 8, random vectors.
6. On hardware: compare PL scores with Python on logged samples.

---

## H. PS, PL and UART integration

| Where | Block | Status |
|---|---|---|
| PS | Zynq processing system with board preset: UART1 on MIO 48-49 (confirm for your board), GP0, FCLK 100 MHz, XADC | to configure |
| PL | SmartConnect, Processor System Reset | Vivado IP |
| PL | Existing slave, monitor slave, sensors, GMM | existing / new |
| PS software (Vitis, C) | Register access, workload loop, parameter loader with checksum, snapshot polling, XADC read, CSV over UART, command menu (arm, disarm, scan, threshold) | does not exist |
| PC | Terminal or Python script to save CSV | does not exist |

**Run-time flow:** load parameters, commit, lock > start continuous scan > run workload > on sample
ready, copy the snapshot, acknowledge > print > on filtered alarm, print an ALARM line.

**UART:** PS UART, 115200 baud, every second sample as one CSV line. No PL UART.

**Workload (PROPOSED):** a fixed repeating PS loop of pushes and pops, identified by `workload_id`,
in the same code for every run. Add a PL traffic generator only if measured noise requires it.

---

## Physical feasibility pilot (before scaling up)

1. Preconditions: board marking checked, board preset installed, PS UART prints, counts readable.
2. 8 sensors, one bitstream containing the T1 bank. Record 30 minutes of normal data; plot drift
   against temperature and VCCINT.
3. A/B experiment: alternate bank off and on in blocks of about 2 s, at least 30 pairs per intensity,
   smallest first. Run off/off pairs as a control.
4. Per sensor: mean paired difference, 95 % confidence interval, and effect size = difference /
   normal standard deviation.
5. Screening: continue if the interval excludes zero **and** some sensor has effect size above 3
   (single samples separable). If the interval excludes zero but the effect is smaller, evaluate
   averaging or multi-sensor combination before deciding.
6. If it fails, check in order: bank really toggling, sensor placement distance, window length,
   workload noise, temperature drift, regulator smoothing; then change one factor and repeat.

---

## Safety, timing, power

- Sensors and payloads are off at reset; each needs explicit commands; payloads have a time limit.
- Before programming: timing met (non-negative slack), `report_power`, DRC reviewed.
- Standard board supply only; no voltage modification.
- Software reads XADC temperature continuously. **PROPOSED (OPEN O6):** warn and disarm at 70 C,
  15 C below the 85 C commercial junction rating; confirm your part's grade from its marking.
- AXI load is small (about 15 reads per 5 ms). UART is the only tight link (see E).

---

## I. Open decisions

| ID | Decision | Recommendation and reason |
|---|---|---|
| O1 | Add REPEAT mode for T4 (keeps "4 bytes then stop" as default) | Yes: otherwise there is almost no T4 data |
| O2 | T3 sizes 4/8/16/32 BRAM36 | Yes: small sizes may be invisible; all are parameters |
| O3 | Defer the hardware sample log | Yes: PS memory is enough; add it only if gaps appear |
| O4 | False-positive target | 1 % per sample, then 3-of-5 filtering |
| O5 | "Golden-free" definition in G | Confirm with your guide before data collection |
| O6 | Temperature disarm level | 70 C |
| O7 | Move a minimal monitor slave and PS bring-up into Stage C | Yes: the pilot cannot run without readout |

**Action, not a decision:** read the marking on the FPGA before Stage C hardware work.

---

## J. Stage B preparation

**New files**

| File | Content |
|---|---|
| `rtl/trojan_ctrl.v` | Arm key, triggers, state machine, time limit, event counters |
| `rtl/trojan_toggle_bank.v` | Parameterized bank (T1, T2) |
| `rtl/trojan_bram_hammer.v` | Parameterized BRAM payload (T3) |
| `tb/tb_trojan.v` | Short demo for waveforms |
| `tb/tb_trojan_full.v` | Unit and integration verification |
| `sim/wave_trojan.tcl` | Waveform configuration |
| `docs/Trojan_Design.md` | Design and results |

**One existing file modified: `rtl/axi4_lite_slave.v`** (line numbers as of today)

| Place | Change |
|---|---|
| Parameter list, lines 13-15 | Add `TROJAN_INCLUDE = 0`, `TROJAN_FORCE_EN = 0`, size parameters |
| Port list, after line 54 | Add outputs: state, payload_on, variant, intensity, flags, event counts. **Outputs only** (a new input would float in existing testbenches) |
| FIFO instance, line 213 | `wr_data` becomes `wdata_q[7:0] ^ {7'b0, t4_flip}` |
| Before `endmodule` | `generate` block: instantiate Trojan modules, or tie `t4_flip` and outputs to 0 |

Signals used: `fifo_push`, `wdata_q`, `fifo_pop`, `fifo_head`, `push_reject`, `fifo_level`,
`trojan_cfg`, `act_mode`. Leaving the new outputs unconnected may add warnings in the existing
testbenches; check this.

**Must remain untouched:** `rtl/register_bank.v`, `rtl/sync_fifo.v`, the four testbenches, both
wave scripts, the existing reports. `docs/register_map.md` gets only an added section.
Back up the project folder first (it is not under Git).

**Stage B pass criteria**

1. Four existing testbenches give the same check counts with 0 errors (`TROJAN_INCLUDE = 0`).
2. They also pass with `TROJAN_INCLUDE = 1`, never armed.
3. With `TROJAN_INCLUDE = 0`, synthesis gives 123 LUTs and 198 FFs (or the difference is explained).
4. Each variant verified: disarmed with trigger pattern does nothing; wrong key; arm; trigger;
   state order; payload; forced; disarm; reset; time limit; repeat; counters.
5. Synthesis with Trojans: no latches, payload logic still present, resources reported, timing
   estimate at 10 ns.

### Roadmap (one adjustment: O7)

A specification > B Trojan RTL > C sensors, scan, **minimal monitor slave and PS readout, pilot** >
D full monitor slave and storage > E Python > F GMM engine > G integration and demonstration.

---

## K. Approval checklist

- [ ] Architecture: PS master, SmartConnect, existing slave plus monitor slave (B)
- [ ] Trojan states, registers, key, triggers and payloads (C)
- [ ] O1 T4 repeat mode; O2 T3 sizes
- [ ] Sensor structure, window, scan and constraints as proposals for the pilot (D)
- [ ] O3: no hardware sample log yet; T3 has separate BRAM (E)
- [ ] Register maps and `ADDR_WIDTH = 12` on hardware (F)
- [ ] GMM scoring, formats and verification (G); O4 false-positive target
- [ ] O6 temperature level; O7 roadmap adjustment
- [ ] O5 raised with guide (may follow later)
- [ ] Stage B file list and pass criteria (J)

## L. Next action

1. Read this document, mainly sections 0, C, E and I.
2. Back up the project folder.
3. Reply "Approve Stage A" with any changes to O1-O7 (or "accept the recommendations").
4. Check the FPGA chip marking when you have the board in hand and tell me what it reads.
5. Stage B starts only after your approval.
