# Stage A Specification: Hardware Trojans, RO Sensors and GMM Detection

Project: Golden-Free Hardware Trojan Detection in an AXI4-Lite Memory Controller Using Ring
Oscillator Sensors and GMM-Based Anomaly Detection.
Version 0.1, 1 December 2026. **Draft for approval. No RTL has been written or changed.**

Labels used throughout:
**[FACT]** checked in the project files or vendor documentation.
**[PROPOSED]** a design recommendation, not built.
**[ESTIMATE]** a calculated or assumed number that must be measured.
**[OPEN]** needs your decision (collected in section 11).

---

## 0. Read first: two corrections to the assumptions

1. **[FACT] Wrong package in the project.** The ZedBoard carries `XC7Z020-1CLG484C`
   (Vivado part `xc7z020clg484-1`). The Vivado project is set to `xc7z020clg400-1`, a different
   package used on other boards. A bitstream built for `clg400` is not for a ZedBoard. Check the
   marking on your board, then change the project part before any implementation. The logic
   resources are the same, so simulation results are unaffected. **[OPEN D1]**
2. **[FACT] The ZedBoard USB-UART is connected to the processor (PS), MIO 48-49, not to the FPGA
   fabric (PL).** "UART to a computer" therefore needs either the ARM processor to forward results,
   or an extra USB-UART adapter on a PL Pmod header. **[OPEN D2]**

## 1. Current design (preserved)

**[FACT]** from the project files:

- `axi4_lite_slave` is the top module and instantiates `register_bank` and `sync_fifo` (8 x 16).
- Registers occupy 0x00-0x18. 0x1C and above return SLVERR.
- `TROJAN_CFG` (0x14) and `ACT_MODE` (0x18) are plain storage with no effect.
- Outputs `data_in`, `trojan_cfg`, `act_mode`, `ctrl_enable`, `ctrl_clear`, `ctrl_cnt_clear` exist.
- One clock; active-low asynchronous reset; no reset synchronizer.
- The four testbenches pass. The top has 205 port bits, more than the 125 I/O of the part now
  selected, so it cannot be pinned out directly.

## 2. Proposed architecture

**[PROPOSED]**

```
                     Zynq PS (ARM)  ---- UART1 (MIO 48-49) ----> PC (logging)
                          | M_AXI_GP0, FCLK_CLK0 100 MHz
                          v
                    AXI SmartConnect
              +-----------+--------------------------------+
              v                                            v
   axi4_lite_slave  (existing)                 monitor_axi_slave  (new)
     register_bank, sync_fifo                    RO scan controller + counters
     trojan_ctrl (new, parameter)  -- status --> GMM inference + parameter RAM
              |                                   sample log (BRAM)
              | trojan_active                          ^
              v                                        |
     trojan payloads T1-T3 (new)                 8 RO sensors (new)
              \------- shared power network and die temperature -------/
```

| Decision | Reason |
|---|---|
| Monitor is a **second AXI4-Lite slave** | The existing register map and tests stay valid; no address conflict is possible; the detector is separate from the logic it watches. |
| Processor (PS) is the AXI master | Gives register access, UART and XADC without new PL logic for them. |
| Detection runs in **PL Verilog** | As you decided. The PS only loads parameters and prints results. |
| Trojans behind parameter `TROJAN_INCLUDE` (default 0) | The default build and all current tests behave exactly as today. |
| **One bitstream** for all hardware data, normal and Trojan | Rebuilding changes placement and routing, which changes RO frequency and would be mistaken for a Trojan. |

Changes to existing files (Stage B onward): `axi4_lite_slave.v` gains the parameter, the
`trojan_ctrl` instance, status outputs, and one multiplexer on FIFO write data (used only by T4).
`register_bank.v` and `sync_fifo.v` need **no** change.

## 3. Trojan variants

### 3.1 Activation model

**[PROPOSED]** Four distinct conditions:

| State | Meaning | Entered when |
|---|---|---|
| DISARMED | Nothing can happen. Reset state. | Reset, disarm, or wrong key |
| ARMED (enabled) | Trigger logic is watching | `TROJAN_CFG` written with the key and ARM = 1 |
| TRIGGERED | Trigger condition has occurred (latched) | Variant's condition, while armed |
| ACTIVE | Payload is switching | Immediately after TRIGGERED |
| EXPIRED | Stopped by the time limit | Active longer than the limit |

`TROJAN_CFG` (0x14), **existing register, new meaning only when `TROJAN_INCLUDE = 1`:**

| Bits | Field |
|---|---|
| 0 | ARM |
| 5:4 | Variant: 0 = T1, 1 = T2, 2 = T3, 3 = T4 |
| 9:8 | Intensity level 0-3 |
| 31:16 | Key, must be `0x7A5C`, otherwise treated as disarmed |

`ACT_MODE` (0x18): bit 0 = FORCE (test only). Other bits reserved.

- **Forced activation:** `ARM` and `FORCE` together activate the selected payload without its
  trigger. It exists only if parameter `TROJAN_FORCE_EN = 1`. It gives repeatable simulation and
  labelled hardware data. Results must state whether data was forced or trigger-activated.
- **Stopping:** write ARM = 0, or reset. Both stop the payload on the next clock and clear the
  trigger latch. A hardware time limit (**[PROPOSED]** 2^28 clocks, about 2.7 s at 100 MHz)
  applies even if software hangs.
- Only one variant can be selected at a time.
- The existing test values written to 0x14 do not contain the key, so they cannot arm anything.

### 3.2 The four variants

| | T1: Toggle bank | T2: Modulated leaker | T3: BRAM hammer | T4: Data corruptor |
|---|---|---|---|---|
| Category | Power drain / availability | Information leakage | Resource abuse | Integrity (functional) |
| Trigger | Accepted pushes `0xDE` then `0xAD`, consecutively | 32 FIFO pops after arming | 4 rejected pushes (overflows) after arming | `0x5A` pushed while level is 8 or more |
| Automatic after arming | Yes | Yes | Yes | Yes |
| Payload | N flip-flops toggle every clock | Switches a toggle bank on and off to send one captured byte, bit by bit | K spare block RAMs read and write every clock | Inverts bit 0 of the next 4 pushed bytes, then stops |
| Intensity 0-3 | 512 / 1024 / 2048 / 4096 FF | same sizes | 1 / 2 / 4 / 8 BRAM36 | not used |
| Ends | Disarm or time limit | After 8 bits | Disarm or time limit | After 4 bytes |
| Expected RO effect **[ESTIMATE]** | Nearby counts drop; clearest case | Counts step between two levels | Drop with a different spatial pattern (BRAM columns) | **None expected** |
| GMM view | Sample lies outside the normal cluster | Intermittent outliers | Outliers in a different direction from T1 | Should score as normal |
| Simulation test | Trigger sequence; check state and toggle activity | Check the 8 transmitted bits | Check BRAM activity | Scoreboard detects the changed bytes |
| ZedBoard suitability | Yes, at most about 4 % of FFs | Yes | Yes, at most about 6 % of BRAM | Yes |

Why this set: T1 is the easiest to measure and calibrates the sensors; T2 tests time-varying
activity; T3 tests a different location and resource; T4 is a **negative control** that shows the
limit of side-channel detection. **[OPEN D3]**

T2 bit time: 2^22 clocks (about 42 ms), long enough for about 8 complete sensor scans. It leaks only
lab test data and only through on-chip switching.

### 3.3 Limitations (state these in the report)

- RO sensors respond to **supply voltage drop and temperature**, not to logic function. A Trojan
  with little switching (T4, most functional Trojans) will not be seen.
- A **dormant** Trojan draws almost no extra dynamic power. Do not claim detection of dormant,
  armed or merely inserted Trojans.
- Whether T1-T3 are measurable at these sizes is **unproven** on this board. See the pilot in 10.2.
- The payloads are deliberately larger than a realistic stealthy Trojan. Report the smallest
  intensity that is detected.
- **Golden-free scope:** no second "golden" chip is used. The model is trained on the same device
  while the Trojan is inactive. This assumes a **trusted enrollment period**, and the dormant
  Trojan logic is present in the baseline. Confirm this definition with your guide. **[OPEN D4]**

## 4. Ring oscillator sensors and counters

**[PROPOSED]**

| Item | Value | Reason |
|---|---|---|
| Sensors | 8 | Spatial pattern at low cost; 4 near the payloads, 4 farther away |
| Oscillator | 7 LUT stages: 1 NAND (enable) + 6 inverters | Odd inversion count; enable stops it completely |
| Frequency | 100-300 MHz **[ESTIMATE]** | Must be measured after placement |
| Counter | Divide-by-2 flip-flop, then 24-bit counter | Eases timing in the RO clock domain; ample range |
| Window | 2^16 clocks = 655 us (selectable 2^10 to 2^20) | At 100-300 MHz about 33,000-98,000 counts after dividing |
| Scan | **One oscillator at a time**, in sequence | Reduces mutual coupling and self-heating |
| Scan time | About 5.3 ms for 8 sensors **[ESTIMATE]** | About 190 feature vectors per second |

**Measurement sequence per sensor:** clear counter, enable RO, wait one window, disable RO, wait
settle cycles, copy the now-stable count into the 100 MHz domain. Reading only after the oscillator
stops avoids a multi-bit clock-domain crossing. The enable edge can create a short pulse, giving an
error of a few counts; the pilot must confirm this is below normal noise.

**Resources [ESTIMATE]:** under 500 LUTs and 400 FFs for 8 sensors and the scan logic.

**Implementation constraints:**
- `set_property ALLOW_COMBINATORIAL_LOOPS TRUE [get_nets ...]` on one net of **each** loop
  (avoids DRC LUTLP-1). Do not downgrade the check globally.
- `DONT_TOUCH` on RO stages; fixed `LOC`/`BEL` or one pblock per sensor, identical for all sensors.
- Declare RO clocks or false paths so timing analysis is meaningful.

**Environment data:** the PS also reads the on-chip XADC (die temperature, VCCINT) for each sample.

**Workload:** RO counts depend on what else is switching, so each sample must record a defined
workload. **[PROPOSED]** start with a fixed PS software loop of FIFO writes and reads; add a PL
traffic generator only if software timing makes the noise too high. **[OPEN D5]**

### Simulation stand-in versus real sensor

| | Simulation | ZedBoard |
|---|---|---|
| Oscillator | Behavioural clock model under `ifdef SIM` | Real LUT loop |
| Counts | Set by assumed period, activity term and seeded noise | Set by silicon, voltage, temperature, placement |
| Use | Verify counting, registers, GMM arithmetic | Train and evaluate detection |

**Simulation data is synthetic.** It cannot show that a Trojan is detectable, and it is never mixed
with hardware data in training or testing.

## 5. Memory: FIFO and BRAM

| Memory | Holds | Size |
|---|---|---|
| Existing FIFO (keep) | Controller user data | 16 bytes |
| Parameter RAM (new) | GMM parameters, about 200 words | LUT RAM or 1 BRAM18 |
| Sample log (new) | 256 records x 16 words x 32 bits | 16 KB = **4 BRAM36** (2.9 % of 140) |
| T3 payload | Dummy data for the Trojan | up to 8 BRAM36 |

**The 16-entry FIFO is not suitable for sensor logging:** one record (about 64 bytes) is four times
its size, and it belongs to the design being monitored.

**Is the sample log needed?** At 190 vectors per second and about 100 text bytes each, output needs
about 19 kB/s, while 115200 baud carries about 11.5 kB/s. **[PROPOSED]** a 256-record ring buffer
holds about 1.3 s without loss. It can be left out of the first hardware version by sending every
second sample. Add it in Stage D.

Record layout (32-bit words): 0 sequence number; 1 status (window, Trojan state); 2-9 `RO0`-`RO7`;
10 score; 11 decision; 12-15 reserved. Temperature and voltage are read by the PS and added at
logging time.

## 6. AXI register map

### 6.1 Existing slave (suggested base `0x43C0_0000`)

**No address or access change.** Only 0x14 and 0x18 gain field meanings (section 3.1).

Note: the slave decodes 8 address bits, while a Zynq address segment is at least 4 KB, so on
hardware the registers repeat every 0x100 within that segment.

### 6.2 New monitor slave (suggested base `0x43C1_0000`) **[PROPOSED]**

| Offset | Register | Access | Content |
|---|---|---|---|
| 0x00 | MON_ID | RO | Identification and version |
| 0x04 | MON_CTRL | RW | [0] single scan, [1] continuous, [2] clear counters |
| 0x08 | MON_STATUS | RO | [0] busy, [1] sample ready, [2] overrun, [3] parameters valid, [4] locked |
| 0x0C | WINDOW_LOG2 | RW | 10 to 20, default 16 |
| 0x10 | SAMPLE_SEQ | RO | Sample number |
| 0x20-0x3C | RO_COUNT0-7 | RO | Latest complete sample |
| 0x40 | TROJAN_STATUS | RO | [0] included, [1] armed, [2] triggered, [3] active, [4] expired, [9:8] variant |
| 0x44 | TROJAN_EVENTS | RO | Number of activations |
| 0x60 | DET_CTRL | RW | [0] enable, [11:8] M, [15:12] N (M-of-N filter) |
| 0x64 | DET_STATUS | RO | [0] result valid, [1] raw anomaly, [2] filtered alarm, [3] sticky alarm |
| 0x68 | DET_SCORE | RO | Signed score |
| 0x6C | DET_ANOM_COUNT | RO | Anomalous samples since clear |
| 0x80 | PARAM_ADDR | RW | Parameter index |
| 0x84 | PARAM_DATA | RW | Parameter value |
| 0x88 | PARAM_CTRL | RW | [0] commit, [1] lock until reset |
| 0x8C | PARAM_CHECKSUM | RO | Sum of loaded words |
| 0xC0 | LOG_CTRL | RW | [0] enable, [1] clear |
| 0xC4 | LOG_STATUS | RO | Record count, overflow |
| 0xC8 | LOG_ADDR | RW | Word address |
| 0xCC | LOG_DATA | RO | Word read |

RO counts update together at the end of a scan, so software never sees a half-updated sample.

**Conflict check [FACT]:** the existing slave and its tests are untouched; the full AXI test's
invalid addresses (0x1C, 0x20, 0x88, 0xFC) stay invalid there.

## 7. Dataset

**Features [PROPOSED]:** 8 (the RO counts). Temperature and VCCINT are recorded for analysis and
possible compensation, not used as features at first.

CSV, one row per scan:

```
source,board_id,session_id,sample_id,time_ms,window_log2,workload_id,temp_raw,vccint_raw,
ro0,ro1,ro2,ro3,ro4,ro5,ro6,ro7,variant,intensity,armed,triggered,active,forced,label
```

- `source`: `sim` or `hw`. `variant`: 0 = none, 1-4.
- `label`: 0 = normal (payload inactive, including armed-but-not-triggered), 1 = payload active.
- Discard samples during which `active` changed.

**Collection [PROPOSED, starting targets]:**

| Set | Content | Samples | Use |
|---|---|---|---|
| Train | Normal only, several sessions | 5000 | Fit scaler and GMM |
| Validation | Normal only, other sessions | 2000 | Choose component count and threshold |
| Test | Normal, plus each variant and intensity, unseen sessions | 2000 normal + 500 per setting | Final results only |

Split **by session**, never by random rows: neighbouring samples are nearly identical and would
leak into the test set. Vary power-up, warm-up and time of day, and interleave normal and Trojan
runs so that temperature drift does not line up with the labels.

## 8. Python training and FPGA inference

### 8.1 GMM strategy

**[PROPOSED]** one-class GMM trained on normal data only (as you suggested), because it needs no
Trojan examples and can flag unseen behaviour.

- **Full covariance**, 1 to 4 components chosen by BIC. RO counts are strongly correlated (shared
  voltage and temperature), which a diagonal model ignores.
- Compare two feature modes: (a) standardized counts; (b) counts minus the 8-sensor mean, which
  removes common drift but may also remove a chip-wide Trojan effect.
- Report a one-component (Mahalanobis distance) result as the baseline.

### 8.2 Workflow

1. Load `hw` rows; fit mean and scale on training data only.
2. `GaussianMixture(covariance_type="full")`; select the component count.
3. Score: for each component k, `y = (x - mean_k) @ U_k`, where `U_k` is scikit-learn's
   `precisions_cholesky_`; `s_k = c_k - 0.5 * sum(y^2)`;
   `c_k = log(w_k) + sum(log(diag(U_k))) - (8/2) log(2 pi)`.
4. Use **score = max over k of s_k** (hardware-friendly approximation of log-sum-exp; error at most
   ln 4 = 1.39). Choose the threshold **with the same approximation**.
5. Threshold: initial target 1 % false positives on validation data. **[OPEN D6]**
6. Quantize; run a bit-exact integer model in Python; compare against floating point.
7. Export: `gmm_params.h` (PS loads it), `gmm_params.mem` (simulation), and test vectors with the
   expected integer score and decision.
8. The Verilog testbench must match the integer model **exactly** on all vectors.

### 8.3 Fixed point **[PROPOSED, confirm with real data]**

| Quantity | Format |
|---|---|
| Raw count, offset | 24-bit unsigned |
| Scaling | `x = (count - offset) * scale >> shift`, 18-bit scale, per-sensor shift |
| x, component means | 16-bit signed Q6.10, saturating |
| U entries | 25-bit signed Q13.12 |
| y | saturate to 18-bit signed Q10.8 |
| Distance accumulator | 40-bit unsigned Q24.16 |
| c_k, score, threshold | 32-bit signed Q24.8 |

Widths suit the DSP48E1 25 x 18 multiplier. Python must log every saturation.

### 8.4 Parameters and cost

For 4 components and 8 features: 8 offsets, 8 scales/shifts, 32 means, 144 triangular U entries,
4 constants, 1 threshold and 1 control word, about 200 words.

**Transfer [PROPOSED]:** PS writes them through `PARAM_ADDR`/`PARAM_DATA`, checks the checksum,
then commits and locks. Retraining then needs no new bitstream (which would disturb the RO
baseline).

**Compute [ESTIMATE]:** under 300 clocks (3 us) with one or two DSP slices, far below the 5 ms
sample period. One shared sequential engine is enough.

### 8.5 UART output

CSV text, one line per sample: sequence, 8 counts, temperature, voltage, Trojan state, score,
decision. A separate `ALARM` line when the filtered alarm changes. **[PROPOSED]** 115200 baud.

## 9. Safety on the ZedBoard

| Risk | Measure |
|---|---|
| Uncontrolled oscillation | Every RO has an enable, off at reset, on only during its window |
| Runaway payload | Disarmed by default, key to arm, fixed maximum size, hardware time limit |
| Overheating | PS reads XADC; disarm and stop scanning above 70 C (commercial limit 85 C junction) |
| Power | Run `report_power` before programming; standard board supply only; **no voltage modification** |
| Timing | Require non-negative slack; payload logic is timed like normal logic |
| Wrong board files | Correct the part (D1) before generating any bitstream |
| Misuse of Trojan code | Research parameter off by default; payloads act only inside this design |

Resource budget **[ESTIMATE]**: whole system well under 25 % of LUTs, FFs, BRAM and DSP.

## 10. Verification plan

### 10.1 Simulation

| Test | Pass criterion |
|---|---|
| Existing four testbenches, `TROJAN_INCLUDE = 0` | Same results as today |
| Existing tests, `TROJAN_INCLUDE = 1`, never armed | All pass |
| Each variant: disarmed, armed, trigger, force, disarm, reset, time limit | State and payload as specified; no activation when disarmed, even with the trigger pattern |
| Wrong key | Never arms |
| RO scan with behavioural oscillators | Counts match the model; atomic update |
| Monitor register access | All offsets, errors for unmapped |
| GMM engine | Bit-exact with the Python integer model |
| System | Workload, arm, trigger, scan, score, alarm, disarm |

### 10.2 Hardware, in order

1. Board bring-up: PS, UART, register access, existing slave behaves as in simulation.
2. **Feasibility pilot (do this early):** 8 ROs and the T1 toggle bank. Measure normal noise over
   30 minutes, then the count change at each intensity. Proceed only if at least one sensor shifts
   by more than 3 standard deviations. If not, revise payload size, window or placement.
3. All four variants in the single final bitstream.
4. Data collection (section 7) and training.
5. Load parameters; compare PL scores with Python on the same samples.
6. Live test on new sessions.

**Report:** false positive rate; detection rate per variant and intensity; ROC curve; detection
latency; resource, timing and power cost. T4 is expected to be missed. No accuracy figure can be
promised before measurement.

### 10.3 Stage order

B: Trojan RTL and tests. C: RO sensors and scan, **with the pilot of 10.2**. D: monitor slave,
logging, system block design. E: data and Python. F: GMM engine and live detection.

Because the pilot can change payload sizes, Stage B should keep sizes as parameters.

## 11. Open decisions

| ID | Question | Recommendation |
|---|---|---|
| D1 | Is your board really a ZedBoard (`clg484`)? May the project part be changed? | Check the chip marking, then change to `xc7z020clg484-1` |
| D2 | UART through the PS, or a PL UART with an external adapter? | PS: no extra hardware; needs a small C program in Vitis |
| D3 | Accept T4 as a negative control that RO sensing is not expected to detect? | Yes |
| D4 | Does your guide accept "golden-free" as in 3.3 (trusted enrollment on the same chip)? | Confirm before data collection |
| D5 | Workload from PS software or a PL traffic generator? | PS first |
| D6 | Acceptable false positive rate? | Start at 1 %, then apply 3-of-5 filtering |

D1, D2, D3 should be settled before Stage B starts; D4 before data collection.

## References

- ZedBoard Hardware User's Guide v2.2 (device, UART wiring, 100 MHz PL clock on Y9):
  https://files.digilent.com/resources/programmable-logic/zedboard/ZedBoard_HW_UG_v2_2.pdf
- AMD support thread on `ALLOW_COMBINATORIAL_LOOPS` and DRC LUTLP-1:
  https://adaptivesupport.amd.com/s/question/0D52E00006lLh4gSAC/drc-lutlp1-combinatorial-loop-error-must-be-overridden
