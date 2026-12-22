# Complete Project Explanation: 0 % to 100 %

**Golden-Free Hardware Trojan Detection in an AXI4-Lite Memory Controller using Ring-Oscillator Sensors and a GMM, on the PYNQ-Z2 (Zynq XC7Z020)**

Every number in this document comes from the project's own files: `docs/Complete_Project_Audit.md`, `docs/First_Hardware_Results.md`, `docs/Acceptance_and_Inventory_20261209.md`, the reports in `reports/` and the presentation script.

---

## The whole project in one paragraph

We designed a small memory controller: an AXI4-Lite slave with a 16 × 8-bit FIFO. Inside it we hid four hardware Trojans (T1–T4). Each one is sleeping until a secret trigger arrives, then does something bad: it burns power or corrupts data. Next to the controller we placed eight tiny ring-oscillator "thermometers for power" (RO sensors). Their speed drops slightly when nearby logic draws current. The ARM processor on the Zynq reads the eight sensor counts about 110 times per second and sends them over USB-UART to a PC. On the PC, a Gaussian Mixture Model (GMM) has learned what "clean" looks like **on this same chip**. When a sample does not fit "clean", an alarm goes off and a second model names which Trojan it is. No Trojan-free "golden" chip is needed, which is what *golden-free* means.

```
 PC (Python)  <== UART 115200 ==  ARM (PS)  == AXI4-Lite ==>  PL (FPGA fabric)
 GMM, alarms,                     firmware                    AXI slave + FIFO + T1..T4
 dashboard                        ps_collect.c                monitor + 8 RO sensors
```

---

## Stage map (0 → 100 %)

| % | Stage | Where | Result |
|---|---|---|---|
| 0–10 | Base design: AXI4-Lite slave, register bank, FIFO | `rtl/`, `tb/` | 12/12 simulations pass, 0 errors |
| 10–25 | Four Trojans designed and inserted | `rtl/trojan_*.v` | Each one verified in simulation |
| 25–35 | Eight RO sensors + monitor slave | `rtl/ro_*.v`, `monitor_axi_slave.v` | Verified in simulation |
| 35–50 | Vivado block design, synthesis, place & route, bitstream | `bd_pynqz2_v2/ht.xpr` | Timing met, 1840 LUT, 10,237 FF, 32 BRAM |
| 50–60 | ARM firmware (Vitis), UART link | `sw/ps_collect.c`, `vitis/` | 0 bad checksums |
| 60–75 | Board bring-up and data collection | `data/hardware/` | 113–126 MHz sensors; 103,200 + 120,000 samples |
| 75–90 | ML: features, GMM, threshold, calibration, identification | `python/` | K = 3, threshold −15.447 |
| 90–100 | Live detection, dashboard, Vivado replay, positions, golden chip | `python/dashboard_live.py`, `tb_live_replay.v` | 0.01 % false alarms, > 99 % detection |

---

# PART A: Software / Vivado side (0 → 50 %)

## A1. The base design: AXI4-Lite slave + FIFO (0 → 10 %)

### What AXI4-Lite is
AXI4-Lite is the ARM bus protocol the processor uses to read and write registers in the FPGA. It has **five channels**, and every transfer is a **VALID/READY handshake**: the sender raises VALID, the receiver raises READY, and data moves on the clock edge where both are 1.

| Channel | Direction | Carries |
|---|---|---|
| AW (write address) | master → slave | `AWADDR` |
| W (write data) | master → slave | `WDATA`, `WSTRB` (which bytes) |
| B (write response) | slave → master | `BRESP` (OKAY / SLVERR) |
| AR (read address) | master → slave | `ARADDR` |
| R (read data) | slave → master | `RDATA`, `RRESP` |

### Register map (base 0x43C0_0000)
| Offset | Register | What it does |
|---|---|---|
| 0x00 | CTRL | [0] enable, [1] FIFO clear, [2] counter clear |
| 0x04 | STATUS | busy, full, empty, overflow, underflow, config-valid |
| 0x08 | DATA_IN | **Writing pushes one byte into the FIFO** (SLVERR if full, sets OVERFLOW) |
| 0x0C | DATA_OUT | **Reading pops the oldest byte** (SLVERR if empty, sets UNDERFLOW) |
| 0x10 | FIFO_LEVEL | 0–16 bytes stored |
| 0x14 | TROJAN_CFG | Trojan arm bit, variant, intensity, mask, **key 0x7A5C** |
| 0x18 | ACT_MODE | FORCE, REPEAT, time limit, T2 bit time |

The FIFO (`sync_fifo.v`) is 16 entries × 8 bits, with full/empty flags and sticky overflow/underflow.

### Verification
- Demo testbenches (short, for waveforms): `tb_sync_fifo`, `tb_axi4_lite_slave`.
- Full testbenches (evidence): `tb_sync_fifo_full`, `tb_axi4_lite_slave_full`. The FIFO testbenches run 228 + 12,183 checks and the AXI testbenches 67 + 8,536 checks, all with 0 errors.
- 12 of 12 simulation runs pass (`sim/run_all.ps1`, `reports/simulation/summary.txt`).
- **Fault injection:** 21 deliberate bugs were planted and all 21 were caught; a later set of 15 was also 15/15 caught.

### Waveform 1: FIFO demo (`sim/wave_fifo.tcl`)
Signals in order: clock/reset → write interface (`wr_en`, `din`) → read interface (`rd_en`, `dout`) → status (`full`, `empty`, `count`).
**How to read it:** inputs change on the *falling* edge, and the FIFO acts on the *rising* edge.
- Each write pulse makes `count` go up by one.
- When `count` reaches 16, `full` goes high and a further write is refused.
- Reads return bytes in the same order they were written (first in, first out).
- At 0, `empty` goes high.

### Waveform 2: AXI4-Lite demo (`sim/wave_axi.tcl`)
One write and one read, showing all five handshakes:
1. **Write 0x000000A5 to DATA_IN (0x08):** `AWVALID`+`AWREADY`, then `WVALID`+`WREADY`, then `BVALID`+`BREADY` with `BRESP = 00` (OKAY). The byte A5 is now in the FIFO.
2. **Read DATA_OUT (0x0C):** `ARVALID`+`ARREADY`, then `RVALID`+`RREADY` with `RDATA = 0xA5`, `RRESP = 00`. The byte is popped.

Point to show in the viva: **the transfer happens exactly on the clock edge where VALID and READY are both 1.**

---

## A2. The four hardware Trojans (10 → 25 %)

A hardware Trojan has two parts: a **trigger** (a rare condition that wakes it) and a **payload** (the harm). Ours are research Trojans: off by default, armed only with key `0x7A5C`, limited by a hardware time limit, and stopped by reset.

Each Trojan has a state machine: **DISARMED → ARMED → TRIGGERED → ACTIVE → EXPIRED**.

| Trojan | Trigger (after arming) | Payload | Size | What it changes |
|---|---|---|---|---|
| **T1** | Bytes `0xDE` then `0xAD` pushed in a row | 4096-flip-flop bank toggling every clock | 4097 FF | **Power** (strong) |
| **T2** | The 32nd FIFO pop | Second 4096-FF bank, switched on/off by the bits of the popped byte (MSB first) | 4097 FF | **Power** (bursty, weaker) |
| **T3** | The 4th rejected push to a full FIFO | 32 BRAM blocks read and written every clock ("BRAM hammer") | 32 BRAM36, 309 LUT | **Power + heat** (strongest) |
| **T4** | `0x5A` pushed while 8 or more bytes are stored | Inverts bit 0 of the next 4 pushed bytes | in the FIFO data path | **Data only**: almost no extra power |

**How the payloads work:**
- **T1 and T2** are shift registers loaded with 0101… that rotate, so every flip-flop toggles each clock, without needing any logic.
- **T3** keeps BRAMs busy writing alternating data. Each BRAM was given its own data and address pattern, because otherwise synthesis merged identical copies (32 requested → 16 built). After that fix it is verified at 4, 8, 16 and 32 blocks.
- **T4** XORs one bit of the FIFO write data. The DATA_IN register still shows the original byte, so only reading the data back reveals it.

**Two ways to turn a Trojan on:**
- **Natural:** send the real trigger sequence.
- **Forced:** set ACT_MODE.FORCE with the key. This is used for controlled experiments, because forcing gives an exact on/off schedule.

### Waveform 3: Trojan demo (`tb_trojan`, `sim/wave_trojan.tcl`)
1. Arm T1 and T4. The state goes to ARMED, but **arming is not activation**: no payload yet.
2. Push DE, AD. T1 goes to ACTIVE and its `payload_on` bit rises.
3. Trigger T4. One corrupted byte comes out (e.g. pushed 0xC3, read back 0xC2).
4. Disarm. Everything stops.

### Waveform 4: all four Trojans (`tb_trojan_all`, `sim/wave_trojan_all.tcl`)
This testbench uses the **same natural trigger sequences the board test uses** (`scripts/natural_trigger_test.tcl`), one Trojan after another, then all four forced together. Each phase prints an "EVT" line that `python/make_sim_vs_board.py` compares with the board. Results: **14/14 testbench checks pass and 22/22 simulation-vs-board checks match.**

---

## A3. The ring-oscillator sensors (25 → 35 %)

### What a ring oscillator is
It is a loop with an odd number of inverting gates. Ours has 1 NAND (the enable) + 6 inverters = 7 stages, so it can never settle and oscillates. Its frequency depends on the gate delay, and **gate delay rises when the local supply voltage drops**. When a Trojan switches thousands of flip-flops nearby, it pulls current, the supply droops a little, and the oscillator slows down. Counting its cycles in a fixed time window therefore measures local power activity.

### Our sensor system
- **8 sensors** (`ro_cell.v`, `ro_sensor.v`). Each is built from 7 LUTs with `DONT_TOUCH`, placed at fixed sites. Sensors 0–3 are inside the payload region and 4–7 farther away.
- **Measurement:** divide-by-2 then a 24-bit counter. The window is 2^16 clocks = 655 µs at 100 MHz.
- **Scan controller** (`ro_scan_ctrl.v`): measures **one sensor at a time** in five steps: clear → run 2^16 clocks → stop → wait 16 clocks → capture. Doing one at a time keeps the sensors from disturbing each other. A full scan of all 8 takes about 5.25 ms.
- **Monitor slave** (`monitor_axi_slave.v`, base 0x43C1_0000): a second AXI4-Lite slave that holds a frozen snapshot of the 8 counts plus the Trojan status flags, so the processor reads one consistent sample.

**Measured on the board:** all 8 oscillators run at **113–126 MHz**, which is 37,137–41,238 counts per window. Check: 120 MHz ÷ 2 × 655 µs ≈ 39,300 counts. Repeated scans differ by only about 0.014 %, so the sensors are very stable.

**Why there are CDC warnings:** each counter runs on its own oscillator clock, not the 100 MHz system clock. The design copies the count only after the oscillator has been stopped for 16 clocks, so the bits are frozen and safe. `tb_cdc_protocol.v` (7,841 checks) proves this protocol. Vivado still lists 408 CDC items, which are explained and constrained, not hidden.

---

## A4. Vivado: block design to bitstream (35 → 50 %)

### Block design (`bd_pynqz2_v2/ht.xpr`)
```
Zynq PS7 (ARM) --M_AXI_GP0--> AXI Interconnect --+--> s00_axi  controller  0x43C0_0000 (4K)
  FCLK_CLK0 100 MHz                              +--> s01_axi  monitor     0x43C1_0000 (4K)
  FCLK_RESET0_N --> Processor System Reset          (both inside one packaged IP: ht_detect)
  DDR, FIXED_IO external; UART0 on MIO 14-15 at 115200
```
- All the RTL is packaged as one custom IP, **ht_detect**, with two AXI4-Lite interfaces.
- The **PYNQ-Z2 board preset** sets a 50 MHz PS input clock, the DDR3 part MT41J256M16 and UART0 on MIO 14–15. An early build used tool defaults, which would have run the clocks 1.5× too fast, so it was never loaded.

### Constraints (`constraints/ro_sensors.tcl`)
- Each oscillator loop is marked `ALLOW_COMBINATORIAL_LOOPS`.
- All 8 sensors have identical fixed placement.
- The Trojan banks are kept in a pblock, with region A at X26–65, Y0–74.

### Results (routed design, xc7z020clg400-1)

| Item | Value |
|---|---|
| LUT | 1840 (3.5 % of 53,200) |
| Flip-flops | 10,237 (9.6 %); the Trojans are about half of them |
| BRAM36 | 32 (22.9 %), all used by T3 |
| Timing at 100 MHz | WNS **+0.920 ns**, WHS +0.018 ns, 0 failing endpoints |
| DRC | Warnings only (intentional oscillator loops) |
| Bitstream | `system_wrapper.bit`, programmed on the board |

Three more bitstreams were built to move the Trojan block to positions **A (left), B (top-right) and C (bottom-right)**, plus a **golden bitstream with no Trojan logic** (`TROJAN_INCLUDE = 0`).

---

# PART B: PYNQ-Z2 hardware side (50 → 75 %)

## B1. ARM firmware (`sw/ps_collect.c`, built in Vitis)
The ARM runs bare-metal C. In a loop it:
1. Runs a **FIFO workload**: it pushes and pops bytes and **reads every byte back**, which is the check that catches T4.
2. Arms, forces or disarms Trojans according to a schedule. In interactive mode the dashboard sends commands: `F1..F4` force, `N1..N4` natural trigger, `D1..D4` disarm, `X` disarm all.
3. Starts a sensor scan, waits for "sample ready", and reads the 8 counts, the Trojan flags, die temperature and VCCINT.
4. Sends one **text line per sample with a checksum** over UART0 (COM6, 115200 baud). The line includes the commanded Trojan mask, which is the ground truth for the PC.

A bug found on the real board: the ARM global timer was not started, so the 60 s warm-up never ended. The fix enables it at the start of `main`.

## B2. Bring-up (`scripts/first_power_on.tcl`)
- Program the bitstream over JTAG (xsdb).
- Read the monitor ID `0x4D4F4E02`.
- Check the FIFO write/read-back.
- Confirm all 8 oscillators run (113–126 MHz).

## B3. First Trojan effect (pilot, 2026-12-07)
Shift of each sensor's mean when a Trojan is forced on, in standard deviations of normal:

| | ro0 | ro1 | ro2 | ro3 | ro4 | ro5 | ro6 | ro7 | FIFO read-back errors |
|---|---|---|---|---|---|---|---|---|---|
| T1 | −26 | −31 | −22 | −27 | −17 | −9 | −17 | −13 | 0 |
| T2 | −14 | −19 | −11 | −12 | −7 | −4 | −8 | −5 | 0 |
| T3 | −33 | −35 | −31 | −36 | −27 | −16 | −28 | −24 | 0 |
| T4 | +1.5 | +1 | +1 | +2 | +1 | +1 | 0 | 0 | **every byte wrong** |

**Reading the table:**
- T1–T3 slow the oscillators by about 0.2–0.6 %, which is a huge effect statistically.
- The **nearest sensors (ro0–ro3) react most**, which shows the effect is local.
- T4 is invisible to the sensors, but the data check catches 100 % of its samples.

## B4. Data collected

| Dataset | Rows | Content |
|---|---|---|
| train.csv | 4,800 | normal only, sessions s0–s5 |
| validation.csv | 2,400 | normal only, s6–s8 |
| test.csv | 96,000 | normal + 9 Trojan combinations, s9–s11 |
| normal_long (12-08) | 120,000 | 18 min of normal data |

There is no session overlap between the sets and no duplicates, and the data had 0 bad checksums. Natural triggers were checked separately: **22/22 checks passed**. Each Trojan stays ARMED without its sequence, stays ARMED after a wrong sequence, and activates only after the exact sequence.

---

# PART C: The ML model (75 → 90 %)

## C1. The problem the model solves
We have 8 numbers per sample, and we want to answer "is this sample unlike clean behaviour?" without ever training on Trojan data. That is **unsupervised anomaly detection**.

## C2. Features (feature set B)
The raw counts move together with temperature and voltage. To remove that, each sample is converted as follows:

> feature_i = count_i − mean(count_0 … count_7), using the first 7 of these values

Subtracting the 8-sensor mean removes changes that affect all sensors equally (drift) and keeps the **spatial pattern**, i.e. which sensors slowed more. Only 7 are kept because the 8 differences always sum to 0. A scaler is fitted on training data only.

## C3. Gaussian Mixture Model
- A GMM describes "normal" as a sum of K Gaussian blobs in 7-D space: p(x) = Σₖ πₖ · N(x | μₖ, Σₖ).
- For each new sample we compute the **log-likelihood**, log p(x). A high value means it fits normal; a very low value means an anomaly.
- **Training** (`python/gmm_model.py`, scikit-learn) uses full covariance, K = 1..4, regularisation 1e-4 and 3 random starts. **K is chosen by the likelihood on held-out validation sessions**, and the result is **K = 3**.
- **Threshold = the 1 % quantile of validation log-likelihoods = −15.447.** By design, about 1 % of clean samples fall below it.
- Saved as `gmm.joblib` / `gmm.json` in `reports/hardware_model_calibrated_block/`.

## C4. Alarms (turning scores into decisions)
| Rule | Meaning | Why |
|---|---|---|
| Raw anomaly | score < −15.447 | one sample |
| **Fast alarm, 3-of-5** | 3 of the last 5 samples are anomalous | removes single-sample noise: false alarms drop from 1.1 % to 0 % |
| **Slow alarm, 3-of-20** | 3 of the last 20 | catches T2, whose payload is only on during some samples (fast 61 %, slow 99.8 %) |
| **FIFO data alarm** | read-back byte ≠ written byte | catches T4, which does not change power |

## C5. Calibration (the most important practical lesson)
The first model gave **61 % false alarms** on the test days, because the sensor baseline shifts between sessions and between days. On another day raw counts were about 10 % higher, which temperature and voltage explain only in part. Two fixes were made:
1. **Block calibration:** the first 200 known-clean samples of each run (after 50 settling samples) are used to compute an offset that aligns the run with the training reference. This brought false alarms from 61 % to **1.1 % raw and 0 % with 3-of-5**.
2. **Rolling re-calibration** (`--recal-tau 10000`, about 90 s): samples judged normal slowly update the offset to follow drift. On the 18-minute run, false alarms went from 6.9 % to **0.0 %**.

The honest limit: calibration assumes the chip is clean when calibration starts. A Trojan that is already on would be absorbed into "normal".

## C6. Identification (which Trojan?)
A second, **supervised** model (`identify.joblib`) is trained on labelled Trojan samples and names T1/T2/T3. T4 is named by the FIFO rule.
- **Offline** (leave-one-session-out): F1 scores were T1 0.942, T2 0.897, T3 0.952 and T4 1.000.
- **Live, on another day:** T1 was often named "T2, T3". T1's own signature changed between days (−13.8σ on one day, about −2σ on another), so this is a day-shift problem, not a coding bug. Fixing it needs labelled T1 data from several days.

## C7. Golden-free: what it means here
There is no Trojan-free reference chip. The model learns "normal" from **the same chip** while the Trojans are disarmed (trusted enrollment). This means it detects **active** Trojans. A Trojan that never switches on cannot be seen this way; a golden chip could see that.

---

# PART D: Live system and final results (90 → 100 %)

## D1. Live detection flow
```
board sample (UART) -> checksum check -> calibrate (first 200 clean) -> features B
  -> GMM score -> raw anomaly -> 3-of-5 / 3-of-20 alarms + FIFO alarm
  -> "TROJAN DETECTED" + which Trojan -> dashboard, CSV, report, graphs
```
Programs: `python/detect_live.py` (the serial reader runs in its own thread, which fixed lost lines), `python/dashboard_live.py` and `python/board_dashboard.py`.

## D2. Live results on the PYNQ-Z2 (24,233 samples)

| | Fast alarm (3-of-5) | Any alarm (incl. slow + FIFO) |
|---|---|---|
| No Trojan (false alarms) | **0.01 %** | 0.5 % |
| T1 | 99.6 % | 99.6 % |
| T2 | 73.9 % | **99.2 %** |
| T3 | 99.8 % | 99.8 % |
| T4 | 0.7 % (power) | **98.6 %** (FIFO check) |

## D3. Trojan chip vs golden chip (same commands, same board)

| Window | Trojan chip median score | Trojan chip alarm | Golden chip median score | Golden chip alarm |
|---|---|---|---|---|
| No Trojan | −9.0 | 0.0 % | −9.3 | 0.6 % |
| T1 on | **−263** | 99.8 % | −9.6 | 0.2 % |
| T2 on | **−540** | 61.4 % (99.8 % slow) | −10.1 | 0.0 % |
| T3 on | **−328** | 99.8 % | −9.7 | 0.7 % |
| T4 on | −9.3 | 100 % (FIFO) | −9.2 | 0.3 % |

Only the chip that contains Trojans moves the score. On the golden chip the same commands change nothing.

## D4. Positions A, B, C
Detection is the same at every position: T1–T4 99.8–100 %, false alarms 0.00–0.03 %. The sensor reacting most moves with the Trojan: **RO1 at A, RO5/RO7 at B, RO7 at C**. The sensor pattern therefore hints *where* on the die the Trojan sits.

## D5. Golden-free vs classic golden-reference
| Method | Golden needed? | False alarms | Detection |
|---|---|---|---|
| **This project (calibrated GMM)** | **No** | 0.00–0.03 % | 99.8–100 % |
| Golden from the same session (best case) | Yes | 0 % | T1 99.5 %, T2 82 %, T3 100 %, T4 100 % |
| Golden from 2 days earlier (realistic) | Yes | **99 %** | 100 % |

A golden reference from another day fails because the sensors drift. The golden-free method needs no reference chip and matches the best case.

## D6. Waveform 5: live board run replayed in Vivado (`tb_live_replay`, `sim/wave_live_replay.tcl`)
`python/live_to_sim.py` converts a live board run into memory files. The testbench then:
1. Replays the **same Trojan commands** on the real RTL, so the simulated Trojan states come from the design itself.
2. Shows, sample by sample, **what the board measured and decided**. The signals are: `board_armed` vs `sim_armed`, the GMM score as an analog trace (×10, so the threshold line is −154), the raw anomaly, the 3-of-5 / slow / FIFO alarms, `found_mask` and the text "T1 DETECTED".

Results:
- **0 mismatches** between board and RTL: 14,144 samples on the Trojan chip and 15,483 on the golden chip.
- Compiled with `-d GOLDEN`, the RTL has no Trojans and the score trace stays flat.

**What to point at in the viva:** the GMM trace drops far below the threshold line in the T1, T2 and T3 windows. In the T4 window it stays flat, but the FIFO alarm fires.

---

## Honest limits (say these before an examiner asks)
1. **One board only.** There is no chip-to-chip or temperature/voltage sweep.
2. **Trojans must switch on to be seen.** A dormant Trojan is invisible to this method.
3. **Calibration assumes a clean start.**
4. **Cross-day naming of T1 fails** (live F1 0.00). Detection of T1 still works (99.6 %).
5. **Natural T3 can't run from firmware.** Its trigger, rejected writes, causes an AXI SLVERR abort on the bare-metal ARM. It was verified through xsdb instead.
6. **CDC report not tool-clean.** It has 408 items, all explained, constrained and simulated.
7. **GMM runs on the PC, not the FPGA.** That was a design decision; running it on the ARM is future work.

## Future scope
- Detect dormant Trojans by combining with a golden snapshot when one exists.
- Train identification at every position and on several days.
- Run the GMM on the ARM so no PC is needed.
- Test more boards.

---

## One-minute viva answer
> "We built an AXI4-Lite memory controller with a FIFO on a PYNQ-Z2 and hid four key-protected hardware Trojans in it: two flip-flop toggle banks, a BRAM hammer, and a data-corrupting Trojan. Eight ring-oscillator sensors placed around them slow down when the Trojans draw power. The ARM reads the sensors about 110 times per second and streams them to a PC. A GMM trained only on clean data from the same chip scores each sample. With per-run calibration and a 3-of-5 filter we reach 0.01 % false alarms and over 99 % detection for T1 and T3, 99 % for T2 using a slow alarm, and 98.6 % for T4 using a FIFO read-back check. This holds at three Trojan positions. A Trojan-free golden bitstream shows no alarms, and replaying the live run in Vivado matches the board with zero mismatches. No golden chip is needed. The limit is that a Trojan has to switch on to be detected."
