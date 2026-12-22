# MASTER PROMPT — Golden-Free Hardware Trojan Detection: 3D Simulation & Animation

Act as a senior hardware-security visualization engineer, FPGA/SoC architect, 3D simulation developer and scientific animation specialist.

I am developing an ECE project titled:

**"Golden-Free Hardware Trojan Detection in an AXI4-Lite Memory Controller Using Ring-Oscillator Sensors and a Gaussian Mixture Model"**, implemented and measured on a **PYNQ-Z2 board (Zynq-7000 XC7Z020: ARM Cortex-A9 processing system + programmable logic)**.

Build a realistic, interactive, cinematic 3D animation of this system that looks like a professional engineering visualization (Vivado device view, Cadence/Synopsys-style layout views, research-grade scientific animation). It must be a working animated application, NOT a static poster, slideshow or set of images.

The project folder is `C:\RVCE\AXI4_Lite_Slave_RTL_Design_and_Simulation`. Inspect it first (rtl/, tb/, sw/, python/, sim/, data/hardware/runs/, reports/) and use the real modules, signal names and measured data from it.

---

## 1. Technical architecture (represent exactly this)

**A. PYNQ-Z2 board and Zynq SoC**
- PYNQ-Z2 board with the XC7Z020 package, USB-UART link to a PC.
- Inside the chip: Processing System (ARM Cortex-A9) and Programmable Logic (PL).
- PS ↔ PL over AXI4-Lite (GP0) at 100 MHz.
- Board ↔ PC over UART at 115,200 baud.

**B. AXI4-Lite slave memory controller (PL)**
- AXI4-Lite slave with register bank: CTRL, DIN, DOUT, CFG, MODE registers.
- Five AXI channels animated: AW, W, B (write) and AR, R (read), with VALID/READY handshakes.
- 16 × 8-bit synchronous FIFO behind the registers; show push (write to DIN), pop (read of DOUT), level, full/overflow.
- The ARM firmware (`sw/ps_collect.c`) runs a FIFO workload: pushes bytes, reads them back.

**C. Four hardware Trojans T1–T4 (inside the controller)**

| Trojan | Natural trigger | Payload | Resources |
|---|---|---|---|
| T1 | Data 0xDE then 0xAD pushed | 4096-FF toggle bank (power) | 4097 FF |
| T2 | 32nd accepted FIFO pop | second toggle bank (power) | 4097 FF |
| T3 | 4th FIFO overflow | BRAM hammer (power + heat) | 32 BRAM36, 309 LUT |
| T4 | 0x5A pushed at FIFO level ≥ 8 | flips bit 0 of the next 4 pushes | in the FIFO data path |

- Each Trojan is a small state machine: OFF → ARMED → TRIGGERED → PAYLOAD (states 0–3 in `trojan_status`).
- Arming/forcing is protected by the key 0x7A5C written to CFG; firmware can also force a Trojan on for controlled tests.
- Show T1–T3 as power-hungry switching activity; show T4 as silently corrupted data bits (no power change).

**D. Ring-oscillator (RO) sensor network**
- 8 ring oscillators placed across the PL fabric (inverter loops built from LUTs), measured at about 113–126 MHz.
- A scan monitor enables one RO at a time; a 24-bit counter counts its edges over a 2^16-clock window.
- When a nearby Trojan switches, the local supply voltage dips and the RO count drops. Animate this physically: current draw → IR drop → slower oscillation → lower count.
- The RO closest to the Trojan reacts most (measured, change in count when T1 is on):
  - Position A (left, X26–65, Y0–74): RO1 −165
  - Position B (top-right, X70–109, Y84–149): RO5 / RO7 −105
  - Position C (bottom-right, X70–109, Y0–74): RO7 −145
- Sensor snapshot + status word are read by the ARM and sent to the PC as checksummed D-records.

**E. Golden-free detection on the PC (Python)**
- Parse + checksum each record (8 RO counts per sample).
- Calibrate on 200 clean samples after 50 settling samples — on the same chip, no golden chip.
- Gaussian Mixture Model scores each sample (log-likelihood). Alarm threshold: **−15.45**.
- Filtering: fast alarm when 3 of the last 5 samples are below threshold; slow alarm 3 of 20.
- Identification: the model names T1–T4 from the sensor pattern; a FIFO read-back check flags T4.
- After each disarm the detector re-learns the clean state.
- Live dashboard shows: TROJAN DETECTED, which Trojan, alarms, GMM score.

**F. Vivado simulation link**
- `tb/tb_live_replay.v` replays a recorded board run on the real RTL; `python/live_to_sim.py` converts the run to memory files.
- Golden mode (`-d GOLDEN`) builds the RTL without Trojan logic.
- Show the board verdict and the simulated RTL Trojan states side by side (0 mismatches).

**Integrity notes for the architecture:**
- This is an FPGA prototype on one PYNQ-Z2 board, not an ASIC.
- Trojans were mostly forced on by command on the board; natural triggers were verified in simulation (14/14 testbench checks) and on the board (22/22 simulation-vs-board checks).
- The golden-free method detects a Trojan only when it activates; a never-activated Trojan is not detected.

---

## 2. Measured results (use exactly these numbers; do not invent others)

Implementation (Vivado 2025.2, XC7Z020):
- 1,840 LUT (3.5 %), 10,237 FF (9.6 %), 32 BRAM36 (23 %, all T3).
- Timing met at 100 MHz: WNS +0.920 ns, WHS +0.018 ns.

Live detection on the board (24,233 samples, bitstream A):

| Condition | Fast alarm (3-of-5) | Any alarm |
|---|---|---|
| No Trojan | 0.01 % | 0.5 % |
| T1 | 99.6 % | 99.6 % |
| T2 | 73.9 % | 99.2 % |
| T3 | 99.8 % | 99.8 % |
| T4 | 0.7 % | 98.6 % (FIFO check) |

Trojan chip vs. golden chip (same commands, replayed in Vivado, 0 mismatches each):

| Window | Trojan chip median GMM score | Trojan chip alarm | Golden chip median score | Golden chip alarm |
|---|---|---|---|---|
| No Trojan | −9.0 | 0.0 % | −9.3 | 0.6 % |
| T1 on | −263 | 99.8 % | −9.6 | 0.2 % |
| T2 on | −540 | 99.8 % | −10.1 | 0.0 % |
| T3 on | −328 | 99.8 % | −9.7 | 0.7 % |
| T4 on | −9.3 | 100 % (FIFO) | −9.2 | 0.3 % |

Positions A/B/C: false alarms 0.03 / 0.01 / 0.00 %; detection 99.8 % for T1–T3 and 100 % for T4 at every position.

Golden-reference comparison: a golden reference from the same session works, but one from 2 days earlier gives 99 % false alarms (sensor drift); clean counts of the real golden bitstream differ by up to ~3,200 counts.

Data sources for synchronization:
- `data/hardware/runs/20261210_121354_board/scores.csv` (Trojan chip, bitstream A)
- `data/hardware/runs/20261210_120623_board/scores.csv` (golden chip)
- Columns: sample_seq, time_ms, condition_commanded, armed_mask, payload_on, temp_c, vccint_v, ro0–ro7, gmm_score, raw_anomaly, alarm_3of5, alarm_3of20, t4_data_alarm, likely_trojan, found_mask, cmd_mode.
- `reports/position_variants_20261210/variant_compare.json`, `reports/figures/`.

---

## 3. Visual quality

- Photorealistic PYNQ-Z2 board and Zynq package; lid lifts to reveal the die.
- Die floorplan view in the style of the Vivado device view: PS block, PL fabric grid of CLB/BRAM columns, the Trojan block region, the 8 RO sensor sites.
- Glowing AXI channels and data packets; FIFO as a 16-slot animated buffer.
- Trojan activity as localized heat/current "hot spots"; RO oscillation as pulse trains whose frequency visibly drops.
- Dark navy/black engineering background; accents: cyan (AXI/data), green (clean/normal), red (Trojan/alarm), orange (power/IR drop), magenta (GMM/model).
- Smooth isometric and perspective camera moves, realistic shadows, depth, crisp technical labels.
- Avoid cartoons, flat PowerPoint diagrams, generic sci-fi decoration.

---

## 4. Animation sequence (~2 minutes, each scene replayable)

**Scene 1 — Introduction (0–10 s):** PYNQ-Z2 board emerges from darkness; project title; camera orbits; zoom to the Zynq chip.

**Scene 2 — SoC and AXI4-Lite controller (10–25 s):** die revealed; PS and PL highlighted; AXI4-Lite write and read transactions animated with VALID/READY; bytes enter and leave the 16×8 FIFO.

**Scene 3 — The threat: hidden Trojans (25–40 s):** reveal T1–T4 inside the controller, dormant (dim). Show each trigger condition (0xDE→0xAD, 32nd pop, 4th overflow, 0x5A at level ≥ 8) and the state machine OFF→ARMED→TRIGGERED→PAYLOAD.

**Scene 4 — Trojan payloads (40–55 s):** T1/T2 toggle banks flash (current surge), T3 hammers BRAM (heat), T4 flips bit 0 of four data bytes (show 0x20 → 0x21 etc. — mark as illustrative unless taken from the CSV).

**Scene 5 — Ring-oscillator sensing (55–70 s):** zoom into one RO loop; pulses circulate; scan monitor steps through RO0–RO7; 24-bit counter fills over 2^16 clocks. Turn T1 on: IR drop wave spreads, nearby RO slows, count drops (RO1 −165 at position A).

**Scene 6 — Data to the PC (70–80 s):** ARM reads snapshot, D-record travels over UART at 115,200 baud to the PC dashboard.

**Scene 7 — Golden-free GMM detection (80–95 s):** 8-D sensor point cloud; GMM clusters learned from 200 clean samples; new samples land inside (normal) or far outside (Trojan); score trace crosses threshold −15.45; 3-of-5 filter lights up; "T1 DETECTED". Then T4: score stays normal but FIFO read-back check catches corrupted data.

**Scene 8 — Trojan chip vs. golden chip (95–110 s):** split screen, same commands sent; Trojan chip score plunges in T1–T3 windows, golden chip stays flat; Vivado-style waveform with analog GMM trace; "0 mismatches board vs. RTL".

**Scene 9 — Positions A, B, C (110–120 s):** Trojan block slides to three PL regions; the strongest-reacting RO moves with it; detection unchanged.

**Scene 10 — Summary (120–130 s):** zoom out to the full board; whole data path lit; results card; end title: *"Golden-Free Hardware Trojan Detection on PYNQ-Z2 — Ring-Oscillator Sensors + GMM."*

---

## 5. Interactive features

- Play/pause, restart, scene selection, step-by-step mode, speed control.
- Orbit, zoom, pan; toggle board view / die floorplan view / module detail view.
- Hover highlighting and click-to-inspect for: AXI slave, FIFO, T1–T4, each RO, scan monitor, ARM, UART, PC detector.
- Trojan control panel: arm/force T1–T4 or "all off" and watch the sensors and detector respond (driven by recorded data, not invented physics).
- Position selector A / B / C and chip selector Trojan / golden.
- **Data replay mode:** load a `scores.csv` and play it sample by sample through the animation and dashboards.

---

## 6. Engineering dashboards

- AXI transaction log (address, data, channel, handshake).
- FIFO level, push/pop counts, overflow count.
- Trojan state table (T1–T4: state 0–3, armed mask, payload mask).
- 8 RO counts as live bars + deviation from calibrated mean.
- GMM score trace with threshold, raw anomaly, fast/slow alarm, FIFO data alarm.
- Verdict: "no Trojan" / "T1 DETECTED" / ...
- Resource utilization and timing (values in section 2).
- RTL module hierarchy from `rtl/`.

**Do not invent measurements.** Only show values from the project's CSV/JSON/Vivado reports. Any current, voltage, IR-drop or temperature visual not taken from data (the CSVs do contain temp_c and vccint_v) must be labelled **"illustrative"**. No fabricated power numbers, transistor data or ASIC claims.

---

## 7. Technology

- Three.js (WebGL) for 3D, GSAP for animation/camera, HTML/CSS dashboards, plain JavaScript modules.
- Load the CSV/JSON data at runtime so the animation is synchronized with the real board and Vivado results.
- Modular folders, clean code, no console errors, no missing assets, smooth at 1920×1080, full-screen presentation mode.
- If a dependency is unavailable, choose an alternative instead of stopping.

---

## 8. Accuracy and integrity

Clearly separate:
1. What was implemented and measured on the PYNQ-Z2 (sections 1–2).
2. What was verified only in Vivado simulation (natural triggers, replay).
3. Conceptual/illustrative visuals (electron flow, IR-drop waves, GMM cluster geometry drawn in 3D).

Keep claims to: one board, mostly forced Trojans, detection requires Trojan activation.

---

## 9. Deliverables

1. Complete working 3D web application.
2. Full source code in organized folders (e.g. `animation/`).
3. All controls, labels and real numerical examples.
4. README with exact launch instructions (e.g. `python -m http.server` then open the URL).
5. Presentation-ready full-screen mode.
6. A short cinematic overview mode of the whole system.

First inspect the project files and write a technically accurate plan. Then build, run, test in a browser and refine until it works.
