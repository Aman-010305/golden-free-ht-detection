"""Builds the in-depth project report (RVCE EL/PBL template) as a PDF.

    python report/build_report.py
Output: report/HT_Detection_Project_Report.pdf
Every number is taken from the project's own reports (paths given in the text).
"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from rvce_pdf import Report

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = lambda *p: os.path.join(ROOT, *p)
FIG = lambda n: os.path.join(ROOT, "report", "figures", n)

COVER = {
    "dept": "Electronics & Communication Engineering",
    "dept_caps": ["DEPARTMENT OF ELECTRONICS & COMMUNICATION", "ENGINEERING"],
    "course": "Digital VLSI Design (EC352IA)",
    "acy": "2026-27",
    "title": ["Golden-Free Hardware Trojan Detection in an", "AXI4-Lite Memory Controller Using",
              "Ring-Oscillator Sensors and GMM"],
    "team": [("1.", "[USN 1]", "[Student Name 1]"), ("2.", "[USN 2]", "[Student Name 2]"),
             ("3.", "[USN 3]", "[Student Name 3]")],
    "mentor": ["[Mentor Name]", "[Designation]", "Department of Electronics and Communication"],
}


def body(r):
    # =====================================================================
    r.h1("Introduction")
    r.p("Modern integrated circuits are designed by one company, built from third-party IP blocks and "
        "manufactured and tested by others. Any party in this chain can insert a <b>hardware Trojan</b>: "
        "a small, deliberately hidden modification that stays dormant during normal testing and, when a rare "
        "condition occurs, leaks information, corrupts data or wastes power. Because the Trojan is silent "
        "until it is triggered, functional tests that check the specification almost never find it.")
    r.p("A well-known way to expose a Trojan is through its <b>side channel</b>. When the Trojan's payload "
        "switches, it draws extra current, and this slightly lowers the local supply voltage and raises the "
        "temperature. On an FPGA these effects can be measured from inside the chip with "
        "<b>ring-oscillator (RO) sensors</b>: small loops of inverters whose frequency drops when the supply "
        "droops. Most published methods then compare the measurements with a trusted, Trojan-free "
        "<i>golden chip</i>. In practice a golden chip is often unavailable, and sensor readings drift "
        "with temperature and from day to day, which makes a stored golden reference unreliable.")
    r.p("This project designs, implements and validates on real hardware a complete <b>golden-free</b> "
        "detection system. An AXI4-Lite memory-mapped controller with a 16-entry FIFO was designed in "
        "Verilog; four research Trojans (T1-T4) with different triggers and payloads were inserted into it; "
        "eight RO sensors and a scan monitor were placed around them; and the whole design was implemented "
        "with Vivado 2025.2 on a PYNQ-Z2 board (Zynq-7000 XC7Z020). The ARM processor on the board "
        "streams the sensor readings to a PC, where a <b>Gaussian Mixture Model (GMM)</b>, trained only on "
        "clean data from the same chip, scores every sample and raises an alarm when the chip stops "
        "behaving like itself.")
    r.p("The report follows the work from the very beginning (RTL design and testbenches) to the final "
        "hardware result: Vivado simulation waveforms, synthesis and implementation reports, firmware, the "
        "data collected on the board, every stage of the machine-learning model with its results and graphs, "
        "the live detection runs, the replay of a live board run in the Vivado simulator, and a comparison "
        "with a real Trojan-free (golden) bitstream. All numbers are measured values taken from the project's "
        "own reports; the source file of each is named in the text.")

    # =====================================================================
    r.h1("Problem Definition")
    r.h2("Problem Statement")
    r.quote("“Design and validate, on a PYNQ-Z2 board, a run-time monitor that detects when a hardware "
            "Trojan inside an AXI4-Lite memory controller becomes active, names the Trojan (T1-T4) and keeps "
            "false alarms below 0.1 %, using only on-chip ring-oscillator sensors and a model learned on the "
            "same chip, with no Trojan-free golden chip.”")
    r.p("Three practical difficulties shape the problem. First, the Trojan effects are small: a fully "
        "active Trojan slows the oscillators by only about 0.2-0.6 % (Section 7.2). Second, the sensor "
        "baseline itself moves with temperature, supply voltage and time; on this board the raw counts moved "
        "by about 10 % between two days, far more than the Trojan effect. Third, one of the Trojans (T4) only "
        "changes data and draws almost no extra power, so it cannot be seen through the power side channel "
        "at all and needs a different check.")
    r.h2("Literature Review")
    r.p("The review covers IEEE publications from 2020 to 2025 on side-channel hardware Trojan detection, "
        "with emphasis on ring-oscillator (RO) sensors on FPGAs and on methods that do not need a golden "
        "(Trojan-free) chip. Table 2.2.1 summarises the six works and their findings.")
    r.p("Xiao and Feng [1] built a ring-oscillator network that monitors the power supply of the whole FPGA. "
        "They used the RO frequency as the sensitive factor, so that a Trojan can be detected and located "
        "without damaging the device. Pyrgas, Panagiotarou and Kitsos [2] noted that most run-time Trojan "
        "sensors are classical ring oscillators whose frequency changes when a Trojan is present, and studied "
        "statistically whether newer oscillators without a combinational loop can replace them. Both works "
        "confirm the RO as a practical on-chip power sensor, which is the sensor type used in this project "
        "(7-stage cells: one LUT2 NAND and six LUT1 inverters).")
    r.p("Pearce et al. [3] detected Trojans in printed circuit boards at run time from several side channels "
        "(timing, magnetic signals, power and hardware performance counters), using I/O loopback tests and "
        "baselines taken from design documents. Their method works without golden boards, but it operates at "
        "board level and needs external sensing such as a magnetometer.")
    r.p("Ghimire et al. [4] combined unsupervised machine learning with features from on-chip RO networks "
        "and detected Trojans on FPGA chips without a golden chip, reporting 99 % accuracy; centroid-based "
        "clustering performed best. In a follow-up, Ghimire, Alkurdi and Amsaad [5] combined centroid-based "
        "and hierarchical clustering into a reference-free method with a lower false-positive rate. These are "
        "the closest works to this project: they share the golden-free idea and the on-chip RO features, "
        "but the evaluation is a classification of collected data.")
    r.p("Saraf, Kulkarni and Niamat [6] implemented a Trojan-infected RO physical unclonable function on an "
        "Artix-7 FPGA in Vivado, collected power, voltage and current traces with DC power analysers in "
        "Trojan-active and Trojan-inactive states, and trained CNN, RNN, LSTM and deep-clustering models; the "
        "LSTM reached 87 % accuracy on the combined data. The approach needs labelled Trojan-active data and "
        "external measurement equipment.")
    r.table("Literature summary (IEEE, 2020-2025)", [
        ["Ref.", "Work, venue, year", "Method", "Key finding"],
        ["[1]", "Xiao and Feng, IEEE AEMCSE, 2020", "RO network over the whole FPGA",
         "RO frequency detects and locates Trojans non-destructively"],
        ["[2]", "Pyrgas, Panagiotarou and Kitsos, Euromicro DSD, 2020", "Oscillators without a combinational loop",
         "Statistical comparison of new oscillators with classical RO sensors"],
        ["[3]", "Pearce et al., IEEE Trans. VLSI Systems, 2022", "Multi-modal side channels, loopback tests",
         "Golden-free run-time detection, at PCB level with external sensors"],
        ["[4]", "Ghimire et al., IEEE NAECON, 2023", "Unsupervised clustering of RO-network features",
         "Golden-free detection on FPGAs, 99 % accuracy"],
        ["[5]", "Ghimire, Alkurdi and Amsaad, IEEE VLSID, 2024", "Centroid + hierarchical clustering",
         "Reference-free, lower false-positive rate"],
        ["[6]", "Saraf, Kulkarni and Niamat, IEEE SATC, 2025", "CNN/RNN/LSTM on RO-PUF and power traces",
         "LSTM 87 % accuracy; needs Trojan-active training data"],
    ])
    r.p("The detector of this project uses a Gaussian Mixture Model [8], which can describe a multi-modal "
        "normal distribution, and the bus interface follows the ARM AMBA AXI4-Lite specification [7].")

    r.h2("Research Gap")
    r.p("The surveyed works show that on-chip ring oscillators sense Trojan activity [1], [2] and that "
        "golden-free models can separate Trojan and Trojan-free data [3]-[5]. Comparing them with the needs of "
        "a deployed monitor leaves the following gaps:")
    r.bullets([
        "<b>Offline evaluation:</b> the golden-free FPGA methods [4], [5] classify collected data; a live "
        "alarm running on the board, with a controlled false-alarm rate, is not reported.",
        "<b>Sensor drift:</b> none of the works reports how the model behaves when the sensor baseline moves "
        "between days; on this board raw counts moved by about 10 %, far more than a Trojan effect.",
        "<b>External equipment and labelled data:</b> [3] and [6] need external sensors or power analysers, "
        "and [6] needs Trojan-active training data, which a defender does not have in advance.",
        "<b>Data-path Trojans:</b> power-based methods cannot see a Trojan that only changes data and draws "
        "almost no extra power (T4 in this project).",
        "<b>Identification and cross-checking:</b> the works report detection accuracy, but do not name which "
        "Trojan is active or check the hardware result against the RTL in simulation.",
    ])

    r.h2("Novelty of the Project")
    r.p("Relative to the surveyed 2020-2025 works, the individual parts exist separately; what is new in this "
        "project is their combination on one real board with live validation:")
    r.bullets([
        "<b>Golden-free and live on the board:</b> a GMM learned on the chip's own clean samples detects T1-T3 "
        "at run time on the PYNQ-Z2 with about 0.01 % false alarms.",
        "<b>Drift-robust features and calibration:</b> each count minus the eight-sensor mean removes common "
        "temperature and voltage drift; per-run calibration avoids the 99 % false alarms of a golden "
        "reference recorded two days earlier.",
        "<b>Power and data integrity in one detector:</b> the power side channel covers T1-T3 and a FIFO "
        "read-back check covers T4.",
        "<b>Names and locates the Trojan:</b> a classifier names T1-T4, and the sensor pattern shows the "
        "Trojan region at placements A, B and C.",
        "<b>Board run replayed on the RTL:</b> two live runs (14,144 Trojan-chip and 15,483 golden-chip samples) were replayed in Vivado xsim with 0 "
        "mismatches, and the method was compared against a real Trojan-free golden bitstream.",
    ])

    # =====================================================================
    r.h1("Objectives")
    r.h2("Primary Objectives")
    r.bullets([
        "<b>To design and verify an AXI4-Lite memory controller:</b> a slave with a register bank and a "
        "16 x 8-bit FIFO, verified by self-checking testbenches and fault injection.",
        "<b>To insert four hardware Trojans (T1-T4):</b> with different triggers and payloads, protected by "
        "a key (0x7A5C) so that they can be armed, forced and disarmed safely for experiments.",
        "<b>To build eight on-chip ring-oscillator sensors and a scan monitor:</b> that measure local power "
        "activity and deliver consistent snapshots to the ARM processor over a second AXI4-Lite slave.",
        "<b>To train a golden-free Gaussian Mixture Model:</b> on clean samples of the same chip, and to raise "
        "filtered alarms that detect an active Trojan and name it.",
        "<b>To validate the system live on the PYNQ-Z2 board:</b> with forced and natural activation, three "
        "Trojan positions and a real Trojan-free golden bitstream.",
    ])
    r.h2("Secondary Objectives")
    r.bullets([
        "<b>To reproduce the board result in Vivado simulation:</b> by replaying a recorded live run on the "
        "real RTL and checking that the simulated Trojan states match the board sample by sample.",
        "<b>To keep false alarms below 0.1 %:</b> despite sensor drift, using calibration on a trusted "
        "clean state and an m-of-n alarm filter.",
        "<b>To compare the golden-free method with a golden-reference method:</b> under realistic conditions "
        "(golden from the same session and from another day).",
        "<b>To provide live visualisation:</b> a dashboard that shows sensor traces, GMM score, alarms and the "
        "named Trojan while the board runs, and saves every run with its report and graphs.",
    ])

    # =====================================================================
    r.h1("Methodology")
    r.h2("Approach")
    r.p("The system has four parts that are connected by two links: the AXI4-Lite bus between the ARM "
        "processor (Processing System, PS) and the programmable logic (PL), and a UART link between the "
        "board and the PC. Table 4.1.1 summarises the role of each part.")
    r.table("System partitioning", [
        ["Part", "Runs on", "Function"],
        ["ARM processor (PS)", "Cortex-A9, bare-metal C (ps_collect.c)",
         "Runs a FIFO workload with read-back check; arms, forces or disarms Trojans; starts sensor scans; "
         "sends one checksummed text record per sample over UART0 at 115200 baud"],
        ["Controller + Trojans (PL)", "AXI4-Lite slave at 0x43C0_0000",
         "Register bank, 16 x 8 FIFO, Trojan controller and payloads T1-T4 (key 0x7A5C)"],
        ["Sensors + monitor (PL)", "AXI4-Lite slave at 0x43C1_0000",
         "8 ring oscillators (7 LUTs each), scanned one at a time over 2^16 clocks; snapshot registers with "
         "the 8 counts and the Trojan status flags"],
        ["PC (Python)", "detect_live.py, dashboard_live.py",
         "Checksum and parse, calibrate on clean samples, GMM score, 3-of-5 and 3-of-20 alarms, FIFO data "
         "alarm, Trojan identification, dashboard, run report; replay in Vivado xsim"],
    ], widths=[1.4, 1.6, 4.0])
    r.p("The work was organised in stages that each end in a verifiable result: (1) RTL of the base "
        "controller with testbenches; (2) Trojan specification and RTL; (3) sensors and monitor; (4) block "
        "design, synthesis, place and route, bitstream; (5) firmware and UART link; (6) board bring-up and "
        "data collection; (7) feature extraction, GMM training and threshold selection on real data; "
        "(8) calibration and alarm filtering; (9) live detection, dashboard and identification; "
        "(10) validation: Trojan positions, golden bitstream and replay in the Vivado simulator.")
    r.p("The detection principle is anomaly detection. During a trusted enrollment period, while all "
        "Trojans are disarmed, the model learns the joint distribution of the eight sensor readings of this "
        "chip. In operation, every new sample is scored by its log-likelihood under that model; a sample that "
        "the model finds very unlikely is anomalous. Because the model never sees Trojan data during "
        "training, it is not limited to the four Trojans used here. A separate supervised classifier is used "
        "only to <i>name</i> the Trojan after an alarm.")
    r.h2("Flowchart")
    r.p("<b>Step 1: Design.</b> The AXI4-Lite slave, FIFO, Trojans and sensors are written in Verilog and "
        "verified with self-checking testbenches in Vivado xsim.")
    r.p("<b>Step 2: Implement.</b> The RTL is packaged as the custom IP <i>ht_detect</i>, connected to the Zynq PS "
        "through an AXI interconnect, constrained (fixed oscillator placement) and implemented to a bitstream.")
    r.p("<b>Step 3: Collect.</b> The bitstream and the ARM firmware are loaded over JTAG. The firmware runs the "
        "workload, schedules Trojan activity and streams one record per sensor scan to the PC.")
    r.p("<b>Step 4: Learn.</b> Clean (Trojan-disarmed) sessions are used to fit the GMM and to choose the "
        "threshold on held-out clean sessions.")
    r.p("<b>Step 5: Detect.</b> In a live run, the PC calibrates on the first clean samples, scores every "
        "sample, filters the alarms, checks the FIFO data, names the Trojan and shows the result on the "
        "dashboard.")
    r.p("<b>Step 6: Validate.</b> The live run is replayed on the RTL in Vivado, repeated at three Trojan "
        "positions and repeated on a Trojan-free golden bitstream.")
    r.figure(R("docs", "System_Flowchart.png"), "Methodology flowchart of the complete system", width=0.92, max_h=6.6 * 72)

    # =====================================================================
    r.h1("Project Execution")
    r.h2("Planning and Design Sources")
    r.p("All design sources are synthesizable Verilog-2001 in <i>rtl/</i>; all testbenches are in "
        "<i>tb/</i>; the PC software is in <i>python/</i>; the firmware is <i>sw/ps_collect.c</i>. Table 5.1.1 "
        "lists the RTL files that make up the design, and Table 5.1.2 the testbenches. The Trojans are "
        "included only when the parameter TROJAN_INCLUDE is 1; with 0 the controller is the plain base design "
        "(this is how the golden bitstream was built).")
    r.table("RTL design sources", [
        ["File", "Lines", "Content"],
        ["axi4_lite_slave.v", "324", "AXI4-Lite slave: five channels, address decode, responses, FIFO push/pop, Trojan generate block, T4 XOR on write data"],
        ["register_bank.v", "163", "CTRL, STATUS, DATA_IN, DATA_OUT, FIFO_LEVEL, TROJAN_CFG, ACT_MODE registers with byte strobes"],
        ["sync_fifo.v", "78", "16 x 8-bit synchronous FIFO, full/empty, level, sticky overflow/underflow"],
        ["trojan_ctrl.v", "277", "Key check, arming, triggers of T1-T4, per-Trojan state machines, time limit, counters, status word"],
        ["trojan_toggle_bank.v", "51", "8 x 512 flip-flop circular shift registers (payload of T1 and of T2)"],
        ["trojan_bram_hammer.v", "77", "T3 payload: up to 32 private RAMB36 blocks read and written every clock"],
        ["ro_cell.v", "58", "Ring oscillator: 1 NAND (enable) + 6 inverters, explicit LUTs with DONT_TOUCH"],
        ["ro_sensor.v", "49", "Oscillator, divide-by-2, 24-bit counter, sticky overflow"],
        ["ro_scan_ctrl.v", "114", "Scans the 8 sensors one at a time: clear, run 2^W clocks, stop, wait 16, capture"],
        ["monitor_axi_slave.v", "240", "Second AXI4-Lite slave: control, status, window, held snapshot of the counts and Trojan flags"],
    ], widths=[1.6, 0.6, 4.8])
    r.table("Testbenches", [
        ["Testbench", "Lines", "Purpose"],
        ["tb_sync_fifo / tb_sync_fifo_full", "255 / 293", "FIFO demonstration (waveform) and full random + corner-case verification"],
        ["tb_axi4_lite_slave / _full", "292 / 1023", "One write and one read on all five channels (waveform); full protocol verification with a protocol checker"],
        ["tb_trojan / tb_trojan_full", "133 / 496", "Trojan demonstration; full verification of arming, triggers, payloads, time limit (also no-force and Trojan-off builds)"],
        ["tb_trojan_all", "182", "All four Trojans with the same natural trigger sequences that the board test uses"],
        ["tb_ro_monitor", "230", "Sensor scan, snapshot, overrun, continuous mode, fault flags, reset during a scan"],
        ["tb_system", "122", "Controller and monitor together; Trojan flags seen by the monitor"],
        ["tb_cdc_protocol", "83", "Clock-domain-crossing protocol of the sensor capture (7,841 checks)"],
        ["tb_gaps", "346", "Additional faults planted to close the gaps found in the audit"],
        ["tb_live_replay", "185", "Replays a recorded live board run on the RTL (Trojan chip or golden build)"],
    ], widths=[2.0, 0.9, 4.1])

    # ------------------------------------------------------------------
    r.h2("AXI4-Lite Slave, Register Bank and FIFO")
    r.p("AXI4-Lite [7] is the register-access subset of the AMBA AXI bus. It has five independent channels: "
        "write address (AW), write data (W), write response (B), read address (AR) and read data (R). Every "
        "transfer uses a VALID/READY handshake: the source holds VALID high with stable data, the destination "
        "raises READY, and the transfer takes place on the rising clock edge at which both are 1. The slave "
        "accepts the write address and data independently, answers with a response of OKAY (00) or SLVERR "
        "(10), and allows only one outstanding transaction per direction.")
    r.table("Controller register map (base 0x43C0_0000)", [
        ["Offset", "Register", "Access", "Function"],
        ["0x00", "CTRL", "RW", "[0] ENABLE, [1] FIFO_CLEAR (write 1), [2] CNT_CLEAR (write 1)"],
        ["0x04", "STATUS", "RO", "[0] BUSY, [1] FIFO_FULL, [2] FIFO_EMPTY, [3] OVERFLOW (sticky), [4] UNDERFLOW (sticky), [5] CONFIG_VALID"],
        ["0x08", "DATA_IN", "RW", "Write pushes WDATA[7:0] into the FIFO; FIFO full gives SLVERR and sets OVERFLOW"],
        ["0x0C", "DATA_OUT", "RO", "Read pops the oldest byte; FIFO empty gives SLVERR, RDATA 0 and sets UNDERFLOW"],
        ["0x10", "FIFO_LEVEL", "RO", "[4:0] bytes stored, 0 to 16"],
        ["0x14", "TROJAN_CFG", "RW", "[0] ARM, [5:4] variant, [9:8] intensity, [15:12] variant mask, [31:16] key 0x7A5C"],
        ["0x18", "ACT_MODE", "RW", "[0] FORCE, [1] REPEAT, [12:8] time limit log2, [20:16] T2 bit time log2"],
        ["0x1C+", "-", "-", "Unmapped: read and write answer SLVERR"],
    ], widths=[0.7, 1.1, 0.7, 4.5])
    r.p("The FIFO (sync_fifo.v) stores 16 bytes in a circular buffer with separate read and write pointers "
        "and an occupancy counter. A push to a full FIFO and a pop from an empty FIFO are refused and leave "
        "the contents unchanged; the slave reports them as SLVERR and sets the sticky OVERFLOW or UNDERFLOW "
        "flag. A byte is removed from DATA_OUT only when its read data is accepted (RVALID and RREADY), so a "
        "stalled read never loses data. Out-of-context synthesis of the base controller (no Trojans) uses "
        "123 LUTs and 198 flip-flops (Table 5.5.1).")

    # ------------------------------------------------------------------
    r.h2("Hardware Trojans T1-T4")
    r.p("Each Trojan consists of a <b>trigger</b>, a rare condition that wakes it, and a <b>payload</b>, the "
        "harmful action. Each has its own state machine with the states DISARMED (0), ARMED (1), TRIGGERED (2), "
        "ACTIVE (3) and EXPIRED (4). For safety the research Trojans are off by default: arming requires the "
        "key 0x7A5C in TROJAN_CFG together with ARM = 1, a hardware time limit (default 2^28 clocks = 2.7 s) "
        "ends the payload, and reset or disarm stops everything. Table 5.3.1 lists the four Trojans.")
    r.table("The four research Trojans", [
        ["Trojan", "Natural trigger (after arming)", "Payload", "Resources", "Side effect"],
        ["T1", "Bytes 0xDE then 0xAD pushed consecutively", "4096-flip-flop bank toggling every clock (intensity 0-3 = 512-4096 FF)", "4097 FF", "Power (strong)"],
        ["T2", "The 32nd accepted FIFO pop", "Second 4096-FF bank, switched by the bits of the popped byte, MSB first (leaks the byte as a power pattern)", "4097 FF", "Power (bursty)"],
        ["T3", "The 4th rejected push to a full FIFO", "32 BRAM36 blocks read and written every clock (BRAM hammer)", "32 BRAM36, 309 LUT", "Power and heat (strongest)"],
        ["T4", "0x5A pushed while 8 or more bytes are stored", "Bit 0 of the next 4 pushed bytes inverted", "In the FIFO write path", "Data only"],
    ], widths=[0.6, 1.8, 2.6, 1.1, 1.0], font=9.5)
    r.p("<b>Payload circuits.</b> The toggle banks of T1 and T2 are shift registers initialised to the pattern "
        "0101... and rotated under a clock enable, so every flip-flop changes state on every clock without any "
        "combinational logic. T3 writes alternating data to each BRAM while reading the old word. Synthesis "
        "first merged BRAMs with identical contents (32 requested, 16 built); each block was therefore given "
        "its own address order and data, after which the counts 4, 8, 16 and 32 were verified. T4 XORs bit 0 "
        "of the FIFO write data from a registered flag, so it adds no long timing path. The DATA_IN register "
        "still shows the original byte; only a read-back of the stored data reveals the corruption.")
    r.p("<b>Forced and natural activation.</b> In natural mode a Trojan becomes active only after its "
        "trigger sequence. In forced mode (ACT_MODE.FORCE with the key) an armed Trojan becomes active at once. "
        "Forced activation gives an exact on/off schedule and was used to build the labelled data sets; "
        "natural activation was tested separately on the board (Section 9.3). A variant mask allows several "
        "Trojans to be armed together. The 64-bit status word (state per Trojan, payload-on, armed, timed-out, "
        "intensity, activation and event counters) is visible only through the monitor slave.")

    # ------------------------------------------------------------------
    r.h2("Ring-Oscillator Sensors and Monitor")
    r.p("A ring oscillator is a closed loop of an odd number of inverting stages; it has no stable state and "
        "oscillates with a period equal to twice the loop delay. Gate delay increases when the local supply "
        "voltage drops or the temperature rises. When a Trojan payload switches thousands of flip-flops "
        "nearby, the current it draws lowers the local supply slightly, and the oscillators near it slow down. "
        "Counting oscillator cycles in a fixed window therefore measures local power activity.")
    r.p("Each sensor (ro_cell.v) is 1 NAND gate, used as enable, plus 6 inverters, all implemented as explicit "
        "LUT primitives with DONT_TOUCH so that synthesis cannot optimise the loop away. The constraints file "
        "constraints/ro_sensors.tcl marks each loop with ALLOW_COMBINATORIAL_LOOPS, gives all eight sensors "
        "the same fixed shape (4 LUTs in one slice, 3 in the slice above) and places sensors 0-3 inside the "
        "Trojan payload region and sensors 4-7 farther away. The oscillator output is divided by 2 and drives "
        "a 24-bit counter running on the oscillator's own clock (ro_sensor.v).")
    r.p("The scan controller (ro_scan_ctrl.v) measures one sensor at a time, so that the sensors do not "
        "disturb each other: clear the counter, enable the oscillator for 2^W system clocks (default W = 16, "
        "655 us at 100 MHz), stop it, wait 16 clocks so the counter bits are static, then capture. A full scan "
        "of the eight sensors takes about 5.25 ms. The counters run in the oscillator clock domain; copying "
        "them only after the oscillator has stopped for 16 clocks is what makes the clock-domain crossing "
        "safe. This protocol is proven by tb_cdc_protocol (7,841 checks; a mutation with a 4-clock wait gives "
        "64 errors).")
    r.table("Monitor register map (base 0x43C1_0000)", [
        ["Offset", "Register", "Function"],
        ["0x000", "MON_ID", "0x4D4F4E02"],
        ["0x004", "MON_CTRL", "[0] single scan, [1] continuous, [2] clear sequence and flags"],
        ["0x008", "MON_STATUS", "[0] busy, [1] sample ready (write 1 to clear), [2] overrun, [5] fault"],
        ["0x00C", "WINDOW_LOG2", "Measurement window 2^10 to 2^20 clocks (reset 16)"],
        ["0x010", "SAMPLE_SEQ", "Sequence number of the held sample"],
        ["0x014", "SAMPLE_FLAGS", "Payload on / changed during the scan, zero count, overflow, channels on, armed"],
        ["0x020-0x03C", "RO_COUNT0-7", "The eight 24-bit counts of the held sample"],
        ["0x040 / 0x044", "TROJAN_STATUS / EVENTS", "trojan_status[31:0] and [63:32]"],
    ], widths=[1.1, 1.8, 4.1])
    r.p("A published sample stays frozen until software clears <i>sample ready</i>, so the processor always "
        "reads eight counts from the same scan together with the Trojan flags that were valid during that "
        "scan. These flags are the ground truth used to label every training and test sample.")

    # ------------------------------------------------------------------
    r.h2("Vivado Block Design and Implementation")
    r.p("The two slaves were wrapped in one custom IP, <i>ht_detect</i>, with two AXI4-Lite interfaces (s00_axi "
        "for the controller, s01_axi for the monitor). The block design (project bd_pynqz2_v2/ht.xpr, Vivado "
        "2025.2) contains the Zynq-7000 Processing System (PS7), an AXI Interconnect with one master and two "
        "slaves, a Processor System Reset block and the ht_detect IP. FCLK_CLK0 (100 MHz) clocks every AXI "
        "interface; FCLK_RESET0_N drives the reset block. The PYNQ-Z2 board preset sets the 50 MHz PS input "
        "clock, the DDR3 part MT41J256M16 and UART0 on MIO 14-15; an early build that used the tool "
        "defaults (33.33 MHz input clock) would have run every clock 1.5 times too fast and was never loaded.")
    r.figure(R("reports", "vivado_gui_20261209", "screenshot_01_block_design.jpg"),
             "Vivado block design: Zynq PS7, AXI Interconnect, reset block and the ht_detect IP", rotate=True)
    r.figure(R("reports", "vivado_gui_20261209", "screenshot_02_address_editor.jpg"),
             "Vivado Address Editor: controller at 0x43C0_0000 (4K), monitor at 0x43C1_0000 (4K)", width=1.0)
    r.table("Out-of-context synthesis of the controller and monitor (xc7z020clg400-1)", [
        ["Configuration", "LUT", "FF", "BRAM36", "WNS at 10 ns"],
        ["Controller, Trojans off", "123", "198", "0", "+5.774 ns"],
        ["Controller, T3 with 4 BRAM", "535", "8,645", "4", "+2.258 ns"],
        ["Controller, T3 with 8 BRAM", "586", "8,649", "8", "+2.258 ns"],
        ["Controller, T3 with 16 BRAM", "687", "8,657", "16", "+2.258 ns"],
        ["Controller, T3 with 32 BRAM (shipped)", "873", "8,673", "32", "+2.258 ns"],
        ["Monitor (8 sensors)", "496", "847", "0", "+2.698 ns"],
    ], widths=[3.0, 1, 1, 1, 1.3])
    r.p("The first implementation assumed a 2 ns oscillator period in the timing constraints and failed by "
        "0.044 ns on one prescaler path; the assumed period was relaxed to 3 ns, after which timing was met. "
        "The board later showed the real frequency to be 113-126 MHz (Section 7.2), well inside the "
        "assumption. Table 5.5.2 gives the routed results of the design that produced the board data.")
    r.table("Routed design results (Vivado 2025.2, PYNQ-Z2)", [
        ["Item", "Result"],
        ["LUT", "1,840 of 53,200 (3.46 %); ht_detect 1,295 (controller 801, monitor 493)"],
        ["Flip-flops", "10,237 of 106,400 (9.62 %); the Trojan payloads are about half of all flip-flops"],
        ["BRAM36", "32 of 140 (22.86 %), all used by T3"],
        ["DSP / PL I/O", "0 / 0 (all I/O through the PS)"],
        ["Setup / hold slack at 100 MHz", "WNS +0.920 ns, WHS +0.018 ns, 0 failing endpoints of 22,675"],
        ["After the CDC-constraint rebuild", "WNS +0.820 ns, WHS +0.015 ns; sensor means within 0.11 % of the earlier build"],
        ["DRC", "Warnings only: 8 intentional combinational loops (LUTLP-2) and related gated-clock warnings"],
        ["CDC", "Two signal groups in the sensor path (408 findings), bounded with set_max_delay -datapath_only 10 ns; protocol proven in simulation"],
    ], widths=[2.0, 5.0])
    r.figure(R("reports", "vivado_gui_20261209", "screenshot_03_timing_summary.jpg"),
             "Vivado timing summary of the implemented design: all user-specified timing constraints met", rotate=True)
    r.p("In addition to the main bitstream (Trojan region A, left side of the die), three more bitstreams were "
        "built: Trojan region B (top-right), region C (bottom-right), and a <b>golden</b> bitstream with "
        "TROJAN_INCLUDE = 0, i.e. the same controller and sensors with no Trojan logic at all.")
    r.p("<b>RTL and synthesized schematics.</b> The schematics of the top module <i>ht_detect_ip</i> were "
        "exported from Vivado with scripts/gen_schematics.tcl, using the same parameters as the Trojan "
        "bitstream (TROJAN_INCLUDE = 1, T3_NUM_BRAM = 32). The full set of eleven PDFs is in reports/schematics; "
        "the four most useful are shown here. At the top level (Figure 5.5.4) the design is two AXI4-Lite "
        "slaves on a common clock and reset, joined only by the 64-bit <i>trojan_status</i> bus that the "
        "monitor stores with every sensor scan as the ground-truth label.")
    r.figure(R("report", "figures", "schem_01a.png"),
             "RTL schematic of the top module ht_detect_ip: controller (axi4_lite_slave) and monitor "
             "(monitor_axi_slave) joined by trojan_status[63:0]", width=0.95, max_h=5.2 * 72)
    r.p("Inside the controller (Figure 5.5.5) the register bank decodes the AXI accesses and drives the 16-entry "
        "sync_fifo and the Trojan controller trojan_ctrl. trojan_ctrl watches the FIFO push and pop traffic for "
        "the trigger conditions and drives the payloads: two flip-flop toggle banks (T1, T2) and the BRAM "
        "hammer (T3); T4 is the bit-flip on the FIFO write data, so it has no separate block.")
    r.figure(R("report", "figures", "schem_01b.png"),
             "RTL schematic of the controller: register bank, sync FIFO, Trojan controller, T1/T2 toggle banks "
             "and T3 BRAM hammer", rotate=True)
    r.figure(R("report", "figures", "schem_01f.png"),
             "RTL schematic of the ring-oscillator scan controller: eight ro_sensor instances, the sensor "
             "select multiplexers, window counter and capture registers", rotate=True)
    r.p("After synthesis each oscillator is exactly the intended structure (Figure 5.5.7): one LUT2 configured "
        "as a NAND (INIT = 4'h7) whose second input closes the loop, followed by six LUT1 inverters. The "
        "DONT_TOUCH attribute keeps synthesis from removing the combinational loop, and the eight cells are "
        "identical, which is what makes their counts comparable.")
    r.figure(R("report", "figures", "schem_02e.png"),
             "Synthesized schematic of one ring-oscillator cell: LUT2 NAND enable gate and six LUT1 inverters "
             "in a closed loop", width=1.0)

    # ------------------------------------------------------------------
    r.h2("ARM Firmware and UART Link")
    r.p("The firmware (sw/ps_collect.c, built in Vitis as a standalone application) runs bare-metal on the "
        "Cortex-A9. After a 60 s warm-up it repeats the following loop: (1) a FIFO workload that pushes and "
        "pops bytes and checks every byte read back against the byte written; (2) Trojan control according to "
        "a schedule or, in interactive mode, to commands from the dashboard (F1-F4 force, N1-N4 natural "
        "trigger, D1-D4 disarm, X disarm all); (3) a sensor scan, waiting for <i>sample ready</i>; (4) reading "
        "the eight counts, the Trojan status, die temperature and VCCINT; (5) sending one text record with a "
        "checksum over UART0 at 115200 baud. Each record carries the commanded Trojan mask so that the PC "
        "always has the ground truth. About 110 samples are sent per second.")
    r.p("A bug was found only on the real board: the Cortex-A9 global timer is not started by the start-up "
        "code, so the millisecond clock stayed at 0 and the warm-up never ended. The fix enables the timer "
        "(register 0xF8F00208, bit 0) at the start of main. On the PC side, the first live attempts lost lines "
        "because the serial port was read in the same loop that scored samples and the driver buffer "
        "overflowed; the serial reader was moved to its own thread with a queue, after which live runs had "
        "0 lost and 0 bad-checksum records.")

    # ------------------------------------------------------------------
    r.h2("Machine-Learning Pipeline")
    r.h3("Data loading and labelling")
    r.p("common.load_csv checks the schema and drops rows with missing values, zero or out-of-range counts, "
        "sensor faults, duplicates or a Trojan state that changed during the scan (label -1). Sensor values "
        "are never imputed. A sample is labelled with the set of Trojans whose payload was on for the whole "
        "scan; for T4, whose payload acts only during FIFO pushes, the label uses the armed mask. Training and "
        "validation use only clean sessions, and no session appears in two sets.")
    r.h3("Features")
    r.p("Temperature and supply voltage move all eight oscillators together, while a Trojan slows the "
        "nearby sensors more than the distant ones. The main feature set (B) therefore subtracts the mean of "
        "the eight counts from each count and keeps the first seven differences (the eighth is redundant "
        "because the differences sum to zero):")
    r.code("x_i = c_i - (c_0 + c_1 + ... + c_7) / 8 ,  i = 0..6        (then standardised on training data)")
    r.p("This removes common-mode drift and keeps the spatial pattern of the Trojan effect. Feature set A "
        "(eight standardised counts) and C (B averaged over 8 samples) were evaluated for comparison; B was "
        "chosen before any test result was looked at.")
    r.h3("Gaussian Mixture Model and threshold")
    r.p("The GMM represents the density of clean feature vectors as a weighted sum of K Gaussian components:")
    r.code("p(x) = sum_k  pi_k * N(x | mu_k, Sigma_k) ,      score(x) = log p(x)")
    r.p("It was fitted with scikit-learn (full covariance, regularisation 1e-4, three random starts) for "
        "K = 1 to 4. K was chosen by the log-likelihood of held-out clean validation sessions, not by the "
        "training fit; BIC preferred more components that fitted new sessions worse. The selected model has "
        "<b>K = 3</b>. The threshold is the 1 % quantile of the validation scores, <b>-15.447</b>: by "
        "construction about 1 % of clean samples fall below it. A sample with a score below the threshold is "
        "a raw anomaly.")
    r.h3("Alarm filtering, FIFO check and identification")
    r.table("Decision rules of the live detector", [
        ["Rule", "Definition", "Purpose"],
        ["Raw anomaly", "GMM score < -15.447", "Single-sample decision (about 1 % false positives by design)"],
        ["Fast alarm", "3 of the last 5 samples anomalous", "Removes isolated false positives; reacts within about 30 ms"],
        ["Slow alarm", "3 of the last 20 samples anomalous", "Catches T2, whose payload is on only during some samples"],
        ["FIFO data alarm", "A byte read back differs from the byte written", "Catches T4, which changes data but not power"],
        ["Identification", "Random-forest classifier on the features; T4 from the FIFO rule", "Names the Trojan(s) after an alarm"],
    ], widths=[1.3, 2.6, 3.1])
    r.h3("Calibration")
    r.p("Because the sensor baseline shifts between runs (Section 7.3), the live detector first collects 200 "
        "known-clean samples (after 50 settling samples) and computes an offset that aligns this run with the "
        "training reference; these samples are shown as 'calibrating' and are not scored. Optionally, a "
        "rolling re-calibration (time constant tau = 10,000 samples, about 90 s) lets the offset follow slow "
        "drift, updated only by samples that the detector itself judges clean. The method is therefore "
        "<i>self-referenced anomaly detection with trusted enrollment</i>: it needs a clean state at the "
        "start of a run, but no golden chip.")

    # =====================================================================
    r.h1("Tools and Techniques Used")
    r.h2("Tools")
    r.table("Tools and components used", [
        ["Tool / Component", "Purpose"],
        ["PYNQ-Z2 board (Zynq-7000 XC7Z020-1CLG400C)", "Target hardware: dual Cortex-A9 PS and Artix-7-class PL; USB-JTAG and USB-UART"],
        ["Vivado 2025.2", "RTL entry, xsim simulation, IP packaging, block design, synthesis, implementation, timing/CDC/DRC reports, bitstream"],
        ["Vivado xsim (command line, sim/run_all.ps1)", "Regression of all testbenches with pass/fail summary and waveform databases"],
        ["Vitis 2025.2", "Platform from the exported hardware, standalone BSP, firmware build"],
        ["xsdb (JTAG)", "Board programming, processor download, register-level tests (first_power_on.tcl, natural_trigger_test.tcl)"],
        ["Python 3: numpy, pandas, scikit-learn, joblib, matplotlib, pyserial", "Data loading, features, GMM, random forest, evaluation, live detector, dashboard, graphs"],
        ["Verilog-2001", "Design and testbench language"],
        ["Tcl", "Build, packaging, block design and board scripts"],
    ], widths=[2.6, 4.4])
    r.h2("Techniques")
    r.p("<b>Self-checking testbenches and fault injection.</b> Every testbench compares the design against a "
        "reference model and counts checks and errors; a run passes only with 0 errors. To test the tests, "
        "deliberate bugs were planted in the RTL: all 21 of the first set and all 15 of a second set were "
        "caught.")
    r.p("<b>On-chip ring-oscillator sensing.</b> Fixed-placement 7-stage oscillators, scanned one at a time, "
        "with a CDC-safe capture protocol, used as distributed power sensors.")
    r.p("<b>Common-mode removal.</b> Subtracting the cross-sensor mean removes temperature and voltage drift "
        "while preserving the spatial Trojan pattern.")
    r.p("<b>Unsupervised density modelling.</b> A GMM with K selected on held-out clean sessions; a quantile "
        "threshold that fixes the expected raw false-positive rate.")
    r.p("<b>Calibration and m-of-n filtering.</b> Per-run calibration on a trusted clean state, optional rolling "
        "re-calibration, and 3-of-5 / 3-of-20 alarm rules.")
    r.p("<b>Hardware-in-the-loop co-verification.</b> A recorded live board run is converted to memory files and "
        "replayed on the real RTL in xsim, so that the board result and the design's own Trojan states can be "
        "compared in one waveform.")

    # =====================================================================
    r.h1("Partial Results")
    r.h2("Simulation and Verification Results")
    r.p("All testbenches were run in Vivado xsim with sim/run_all.ps1. Table 7.1.1 is the regression summary "
        "(reports/simulation/summary.txt). The demonstration testbenches and tb_trojan_all were run again "
        "while preparing this report, with the same check counts and 0 errors.")
    r.table("Simulation regression (Vivado xsim, behavioural)", [
        ["Testbench", "Result", "Checks", "Errors"],
        ["tb_sync_fifo", "PASS", "228", "0"],
        ["tb_axi4_lite_slave", "PASS", "67", "0"],
        ["tb_sync_fifo_full", "PASS", "12,183", "0"],
        ["tb_axi4_lite_slave_full", "PASS", "8,536", "0"],
        ["axi_demo_trojan_built_in (Trojans compiled in, disarmed)", "PASS", "67", "0"],
        ["axi_full_trojan_built_in (Trojans compiled in, disarmed)", "PASS", "8,536", "0"],
        ["tb_trojan", "PASS", "16", "0"],
        ["tb_trojan_full", "PASS", "114", "0"],
        ["tb_trojan_noforce", "PASS", "108", "0"],
        ["tb_trojan_off", "PASS", "19", "0"],
        ["tb_ro_monitor", "PASS", "58", "0"],
        ["tb_system", "PASS", "16", "0"],
        ["tb_trojan_all (natural triggers)", "PASS", "14", "0"],
        ["tb_cdc_protocol", "PASS", "7,841", "0"],
    ], widths=[4.2, 0.9, 1.0, 0.9])
    r.p("The two 'trojan_built_in' runs repeat the base AXI tests with all Trojan logic compiled in but "
        "disarmed; they pass unchanged, which shows that a dormant Trojan does not alter the functional "
        "behaviour seen by the user. This is exactly why functional testing cannot find these Trojans.")
    r.h3("FIFO waveform")
    r.figure(FIG("wave_fifo.png"), "tb_sync_fifo waveform (xsim): the FIFO is filled to 16 entries and emptied", rotate=True)
    r.p("Inputs change on the falling clock edge and the FIFO acts on the rising edge. First the bytes A1, B2, "
        "C3 and D4 are written (<i>level</i> 0 to 4, <i>empty</i> falls) and read back in the same order "
        "(first in, first out) until <i>level</i> is 0 and <i>empty</i> rises again. Then the bytes 0x10 to 0x1F "
        "are written: at 16 entries <i>full</i> rises, and the extra write of 0xEE is refused, so <i>level</i> "
        "stays at 16. The sixteen bytes are then read back from 0x10 upward while <i>level</i> counts down to 0. "
        "The last part writes and reads in the same cycles, so the level stays constant.")
    r.h3("AXI4-Lite waveform")
    r.figure(FIG("wave_axi.png"), "tb_axi4_lite_slave waveform (xsim): write 0xA5 to DATA_IN, read it back from DATA_OUT", width=0.95)
    r.p("The master writes 0x000000A5 to address 0x08 (DATA_IN): AWVALID and WVALID are high from 40 to 50 ns "
        "and are accepted together with AWREADY and WREADY at the 45 ns rising edge, with WSTRB = 1111. The "
        "slave then raises BVALID with BRESP = 00 (OKAY), and the response completes when BREADY is high at "
        "85 ns. The byte A5 is now in the FIFO. The master then reads address 0x0C (DATA_OUT): ARVALID is "
        "accepted at 115 ns, the slave returns RDATA = 0xA5 with RRESP = 00 and holds RVALID until RREADY is "
        "high at 145 ns; this handshake pops the byte. In every channel the transfer takes place exactly on "
        "the clock edge where VALID and READY are both 1.")
    r.h3("Trojan waveforms")
    r.figure(FIG("wave_trojan.png"), "tb_trojan waveform (xsim): arming is not activation; T1 triggered by DE AD; T4 corrupts one byte", rotate=True)
    r.p("T1 and T4 are first armed through TROJAN_CFG (address 0x14) with the key: their state goes to 1 "
        "(ARMED) but neither payload turns on, which shows that arming alone has no effect. Pushing 0xDE and "
        "then 0xAD to DATA_IN moves T1 to ACTIVE (3) and raises t1_payload. Pushing 0x5A with 8 or more bytes "
        "stored (after 0, 1, 2, 3, 4, 5) triggers T4 (TRIG, then ACTIVE); the next pushed byte 0x20 is stored with "
        "bit 0 inverted, and the read-back on DATA_OUT returns DE, AD, 0-5, 5A and then <b>21</b> instead of 20. "
        "The activation counter goes 0, 1, 2, and the final write to TROJAN_CFG disarms both Trojans.")
    r.figure(FIG("wave_trojan_all.png"), "tb_trojan_all waveform (xsim): natural trigger of T1, T2, T3 and T4 in turn, then all four forced", rotate=True)
    r.p("This testbench issues the same register sequences that the board test and the firmware use. "
        "T1: armed, then 0xDE, 0xAD pushed, payload_on = 0001. T2: armed (armed = 0010), then bytes are pushed "
        "and popped repeatedly; on the 32nd pop T2 becomes ACTIVE and its payload bit switches with the bits "
        "of the popped byte; with the short time limit used in the testbench it then goes to EXPIRED. "
        "T3: armed (0100), the FIFO is filled and four more pushes are rejected; on the fourth rejected push "
        "T3 becomes ACTIVE (payload_on = 0100). T4: armed (1000), then 0x5A is pushed at level 8 or more. "
        "Finally all four are armed with FORCE and their payloads run together. The event log of this run "
        "is: T1 active at 380 ns, T2 at 3,080 ns, T3 at 6,230 ns, T4 triggered at 7,160 ns.")
    r.figure(FIG("wave_trojan_t4_zoom.png"), "Zoom of the T4 phase of tb_trojan_all (7.10-7.80 us)", rotate=True)
    r.p("The zoom shows T4's data corruption: after the trigger, the bytes 0x20, 0x21, 0x22, 0x23 are "
        "written, but the read-back returns 0x21, 0x20, 0x23, 0x22: bit 0 of each of the four bytes is "
        "inverted, and the testbench reports '4 of 13 bytes wrong'. Exactly the same corruption was observed "
        "on the board (pushed 0xC3 read back as 0xC2). The simulation and board results of all trigger "
        "sequences were compared by python/make_sim_vs_board.py: <b>22 of 22 checks match</b>.")
    r.figure(R("reports", "board_dashboard_20261209", "assets", "sim_timeline.png"),
             "Timeline of the four Trojan state machines in xsim: off, armed, triggered and payload active", width=0.85)
    r.p("tb_ro_monitor verified the monitor in nine test groups (identification and reset values, SLVERR for "
        "unmapped and read-only addresses, single-scan counts, held sample with overrun and acknowledge, "
        "continuous mode, Trojan flags for a payload on during a whole scan and for one changing during a "
        "scan, dead-sensor fault flags, reset during a scan): 58 checks, 0 errors. In behavioural simulation "
        "the oscillator is a clock model, so frequency and sensitivity could only be measured on the board.")

    # ------------------------------------------------------------------
    r.h2("Initial Hardware Findings")
    r.p("<b>First power-on</b> (scripts/first_power_on.tcl, 2026-12-07): the monitor ID read 0x4D4F4E02, the "
        "sensor count read 8, a FIFO write/read-back test passed and all Trojans were idle. All eight ring "
        "oscillators ran at <b>113-126 MHz</b> (37,137-41,238 counts per 2^16-clock window; for example "
        "120 MHz / 2 x 655.36 us = 39,322 counts). The static timing estimate had been about 66 MHz, wrong by "
        "almost a factor of two, which shows why the sensors must be measured. Repeated scans of one sensor "
        "differed by only about 0.014 %.")
    r.p("<b>Clean pilot</b> (800 samples, two workloads): 800 of 800 records valid, 0 bad checksums, 0 faults, "
        "die temperature 45.2-46.1 C, VCCINT 1.018-1.023 V, sensor standard deviation 5.3-6.0 counts, and 0 "
        "FIFO read-back errors in 2,967,440 bytes.")
    r.table("Pilot: shift of the mean count with each Trojan forced on (intensity 3), in standard deviations of the clean data", [
        ["Trojan", "ro0", "ro1", "ro2", "ro3", "ro4", "ro5", "ro6", "ro7", "FIFO read-back errors"],
        ["T1", "-26", "-31", "-22", "-27", "-17", "-9", "-17", "-13", "0"],
        ["T2", "-14", "-19", "-11", "-12", "-7", "-4", "-8", "-5", "0"],
        ["T3", "-33", "-35", "-31", "-36", "-27", "-16", "-28", "-24", "0"],
        ["T4", "+1.5", "+1", "+1", "+2", "+1", "+1", "0", "0", "1,364,804 of 1,364,804"],
    ], widths=[0.7, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 1.9], font=9.5)
    r.p("T1, T2 and T3 slow every oscillator by about 0.2-0.6 %, an effect of 4 to 36 standard deviations; "
        "the sensors inside the payload region (ro0-ro3) react most and the distant ro5 least, which "
        "confirms that the effect is a local supply droop. T3 (BRAM hammer) is the strongest and T2 the "
        "weakest, because T2 switches its bank only on the 1-bits of a byte. T4 does not move the sensors, "
        "as expected for a data-only Trojan, but every byte read back while it is active is wrong, so the "
        "FIFO read-back check detects it completely.")
    r.p("<b>Full data collection.</b> A 12-session plan was then run on the board: 103,200 valid records, "
        "0 bad checksums, 0 faults, die 46.3-50.1 C. An 18-minute clean run was recorded on 2026-12-08 for "
        "drift studies. Table 7.2.2 shows the resulting data sets (audited: no shared sessions, no duplicate "
        "records).")
    r.table("Real hardware data sets", [
        ["File", "Rows", "Sessions", "Content"],
        ["train.csv", "4,800", "s0-s5", "Clean only"],
        ["validation.csv", "2,400", "s6-s8", "Clean only (model and threshold selection)"],
        ["test.csv", "96,000", "s9-s11", "Clean and 9 Trojan combinations, 9,600 each, intensities 0-3"],
        ["pilot_trojans_test.csv", "2,000", "s0 (12-07)", "Clean, T1, T2, T3, T4: 400 each"],
        ["normal_long_20261208.csv", "120,000", "s0 (12-08)", "18 minutes clean (drift study)"],
    ], widths=[2.0, 0.9, 1.1, 3.0])
    r.p("Before the hardware data existed, the complete Python pipeline (loading, features, GMM, evaluation) "
        "had been exercised on clearly labelled synthetic data (data/simulated, source = synthetic). Those "
        "results only showed that the code worked; they were never mixed with hardware data or used for any "
        "claim in this report.")

    # ------------------------------------------------------------------
    r.h2("Iterative Improvements")
    r.h3("Problem: sensor baseline drift (61 % false alarms)")
    r.p("The first GMM trained on the real data (features B, K = 2, threshold -18.995) fitted its own "
        "training and validation sessions well but flagged <b>61.2 %</b> of the clean test samples. Two "
        "stretches of the test sessions had sensor ro1 about -10 sigma and ro3 +3 to +9 sigma away from the "
        "training data with no Trojan armed. The 18-minute clean run on the next day showed that within one "
        "run the sensors are stable (feature-B means drift by at most about 2 sigma), but across days the raw "
        "counts were about 10 % higher (for example ro0 43,573 against 39,472), with VCCINT 1.0244 V against "
        "1.0199 V and die 43 C against 47 C. Temperature and voltage explain only about 1 % of this; the rest "
        "is not explained. A model trained on one day therefore does not transfer to another.")
    r.figure(R("reports", "hardware_evaluation", "scores.png"),
             "GMM scores before calibration: clean test sessions overlap the Trojan scores (61 % false alarms)", width=0.95)
    r.h3("Fix 1: block calibration")
    r.table("Effect of calibration on the test sessions (3-of-5 filtered alarm where given)", [
        ["Calibration", "Clean false-positive rate (raw / 3-of-5)", "T1 recall", "T3 recall", "T1+T3 recall", "T4 recall (sensors)"],
        ["None", "0.612 / 0.597", "0.782", "0.939", "0.998", "0.712 (with FPR 0.61)"],
        ["Per session (400 samples)", "0.688 / 0.691", "0.976", "0.997", "1.000", "0.616 (with FPR 0.69)"],
        ["Per block (200 samples)", "<b>0.011 / 0.000</b>", "<b>0.966</b>", "<b>0.996</b>", "<b>1.000</b>", "0.438"],
    ], widths=[1.6, 1.8, 0.8, 0.8, 0.9, 1.2], font=9.5)
    r.p("A constant offset per session did not help, because the baseline also changes inside a session. "
        "Calibrating every block on the clean samples that open it brought the raw false-positive rate to "
        "1.1 %, as designed by the threshold, and the 3-of-5 rule removed the remaining isolated false "
        "positives completely. The refitted model selected K = 3 and the threshold -15.447 used in all later "
        "results.")
    r.figure(R("reports", "hardware_evaluation_calibrated_block", "scores.png"),
             "GMM scores after block calibration: clean samples above the threshold, Trojan samples far below", width=0.95)
    r.h3("Fix 2: rolling re-calibration")
    r.p("A single calibration at the start still gave 6.9 % alarms over the 18-minute clean run, because the "
        "sensors drift slowly. The rolling re-calibration updates the offset with samples that the detector "
        "judges clean (time constant tau samples).")
    r.table("Rolling re-calibration: effect of the time constant tau", [
        ["tau (samples)", "12-08 clean run alarm rate", "T2 alarm rate (12-07 log)", "T2 after 40 looped passes"],
        ["off (calibrate once)", "0.069", "0.747", "0.752"],
        ["400", "0.000", "0.727", "0.60 (8 passes)"],
        ["3,000", "0.000", "0.745", "0.638"],
        ["10,000 (chosen)", "<b>0.000</b>", "0.746", "0.712"],
        ["30,000", "0.001", "0.747", "0.738"],
    ], widths=[1.5, 1.8, 1.8, 1.9])
    r.p("tau = 10,000 (about 90 s) removes the drift alarms and keeps strong Trojans detected. Its limit is "
        "visible in the last column: a weak Trojan that stays on for a long time is slowly absorbed into the "
        "baseline, so re-calibration tracks drift but is not a substitute for a clean enrollment.")
    r.h3("Fix 3: slow alarm for T2")
    r.p("T2 sends a byte bit by bit, so its payload is on only during some sample windows and the per-sample "
        "anomaly rate is capped near 0.6-0.7. An additional slow 3-of-20 alarm raised T2 detection to 0.994 "
        "on both the 12-07 data and the live runs, with 0.000 false alarms on validation and 0.0007 over "
        "119,800 clean samples of the long run (with re-calibration).")
    r.h3("Other fixes found on hardware")
    r.bullets([
        "Global timer not started by the start-up code: enabled at the start of main (firmware).",
        "T4 samples all labelled -1 because the payload acts only during pushes: labelling now uses the armed mask for T4 (400 of 400 pilot samples labelled correctly).",
        "Lost UART lines in the live detector: serial reading moved to its own thread with a queue.",
        "Oscillator timing assumption 2 ns failed by 0.044 ns: relaxed to 3 ns; measured 113-126 MHz confirms it.",
        "Blanket asynchronous clock-group constraint replaced by two set_max_delay -datapath_only constraints on the two real crossings; rebuilt and re-verified on the board.",
    ])

    # =====================================================================
    r.h1("Results and Discussion")
    r.h2("Machine-Learning Model Results")
    r.p("Table 8.1.1 is the evaluation of the final model (features B, K = 3, threshold -15.447, block "
        "calibration) on the test sessions s9-s11, which were never used for training or threshold "
        "selection (reports/hardware_evaluation_calibrated_block/summary.txt). Recall is the fraction of "
        "Trojan samples detected; FPR is the false-positive rate on clean samples of the same blocks; AUC is "
        "the area under the ROC curve of the GMM score.")
    r.table("Detection on the test sessions (forced Trojans, all intensities)", [
        ["Condition", "Samples", "Recall (raw)", "FPR (raw)", "AUC", "Recall 3-of-5", "FPR 3-of-5"],
        ["Clean", "-", "-", "0.011", "-", "-", "0.000"],
        ["T1", "9,600", "0.966", "0.011", "0.995", "0.964", "0.000"],
        ["T2", "4,335", "0.974", "0.209", "0.976", "0.789", "0.323"],
        ["T3", "9,600", "0.996", "0.011", "1.000", "0.994", "0.000"],
        ["T4 (sensors only)", "9,600", "0.438", "0.011", "0.797", "0.438", "0.000"],
        ["T1+T2", "8,701", "0.983", "0.011", "0.998", "0.988", "0.000"],
        ["T1+T3", "9,600", "1.000", "0.011", "1.000", "0.995", "0.000"],
        ["T2+T3", "8,702", "0.997", "0.011", "1.000", "0.994", "0.000"],
        ["T1+T3+T4", "9,600", "1.000", "0.011", "1.000", "0.995", "0.000"],
        ["T1+T2+T3+T4", "4,353", "1.000", "0.011", "1.000", "0.989", "0.000"],
    ], widths=[1.6, 0.8, 0.9, 0.8, 0.7, 1.0, 0.9])
    r.p("T1 and T3, alone or combined, are detected in 96-100 % of samples with no filtered false alarm. "
        "T1 at the lowest intensity (512 flip-flops) is the hardest power case, with recall 0.867 (raw), "
        "rising to 0.998-1.000 at intensities 1-3. T2's FPR of 0.209 is measured on its own 'payload off' "
        "samples between bursts, which are not truly idle. T4 is weakly visible to the sensors (AUC 0.797) "
        "but is decided by the FIFO rule: 23,553 of 23,553 samples with T4 armed had a read-back mismatch, "
        "and 0 of 10,800 clean samples did.")
    r.figure(R("reports", "final_graphs_20261209", "01_score_distributions.png"),
             "Distribution of the GMM score for clean validation data and for each Trojan, with the threshold -15.45", width=1.0)
    r.p("Figure 8.1.1 shows why the detector works: the clean scores form a narrow peak around -10, just above "
        "the threshold, while T1, T2 and T3 spread far to the left (many below -100, clipped at -120). T2 "
        "has a second group near the clean peak: those are the samples taken while its bank was off between "
        "bits. T4 overlaps the clean distribution, as expected for a data-only Trojan.")
    r.figure(R("reports", "final_graphs_20261209", "02_ro0_ro7_live.png"),
             "Live sensor counts RO0-RO7 during a board run, with the Trojan windows marked", width=1.0)
    r.figure(R("reports", "final_graphs_20261209", "03_anomaly_timeline.png"),
             "Anomaly timeline of a live run: GMM score, raw anomalies and alarms against the scheduled Trojan", width=1.0)
    r.figure(R("reports", "final_graphs_20261209", "04_detection_rates_t4.png"),
             "Detection rates per Trojan, and T4 detected by the sensors compared with the FIFO data alarm", width=0.9)
    r.p("<b>Identification.</b> The random-forest identifier was evaluated leave-one-session-out over the three "
        "test sessions (78,891 samples).")
    r.table("Trojan identification, leave-one-session-out (12-07 sessions)", [
        ["Trojan", "Precision", "Recall", "F1", "Support"],
        ["T1", "0.927", "0.958", "0.942", "41,854"],
        ["T2", "0.892", "0.902", "0.897", "26,091"],
        ["T3", "0.981", "0.925", "0.952", "41,855"],
        ["T4 (FIFO rule)", "1.000", "1.000", "1.000", "23,553"],
    ], widths=[1.6, 1.2, 1.2, 1.2, 1.2])
    r.p("The exact match of the whole Trojan set was 0.875 over all samples. In live runs on a later day, "
        "however, T1 was usually named 'T2, T3' (Figure 8.1.5). The cause was measured: T1's effect on RO3 was "
        "-13.8 sigma on 12-07 but only -1.7 to -2.4 sigma on 12-09, so a 12-09 T1 looks like the learned T2 "
        "pattern (Figure 8.1.6). This is a day-to-day change of the Trojan's own signature, not a coding error; "
        "detection of T1 is unaffected (0.995). When the identifier is trained with data from the same day, T1 "
        "is named correctly (F1 0.99), which confirms that the features are adequate and that multi-day "
        "labelled data is the remedy.")
    r.figure(R("reports", "final_graphs_20261209", "05_confusion_prf1.png"),
             "Confusion matrix of the identifier on live run B, and precision / recall / F1 per Trojan", width=1.0)
    r.figure(R("reports", "final_graphs_20261209", "06_t1_t2_effect_size.png"),
             "Effect size of T1 and T2 on each sensor on different days: the day-to-day change of T1's signature", width=0.9)

    # ------------------------------------------------------------------
    r.h2("Live Detection on the PYNQ-Z2")
    r.p("In the live system the bitstream and firmware are loaded with scripts/run_demo.tcl, and "
        "python/detect_live.py (or the dashboard) reads COM6, calibrates on the first clean samples, scores, "
        "filters and names the Trojan in real time. The first scheduled live run (2026-12-09, 1,800 scored "
        "samples, 0 skipped, 0 bad checksums) gave: clean 0.000, T1 0.995, T2 0.610, T3 0.995, T4 0.110 by the "
        "sensors and 1.000 by the FIFO data alarm.")
    r.figure(R("data", "hardware", "runs", "20261209_112424_live", "results.png"),
             "Live run on the board: GMM score per sample by scheduled condition, and alarm rate per condition", width=1.0)
    r.p("Figure 8.2.1 shows the live GMM score on a logarithmic scale. Clean samples sit just above the "
        "threshold; T1 and T3 drop by more than an order of magnitude (to about -300); T2 alternates between "
        "about -600 (bank on) and the clean level (bank off between bits), which is why its fast-alarm rate is "
        "about 0.66; T4 stays at the clean level, but the FIFO data alarm is 1.0.")
    r.figure(R("data", "hardware", "runs", "20261209_112424_live", "dashboard.png"),
             "Live dashboard during a board run: sensor traces, GMM score, alarms and the named Trojan", rotate=True)
    r.p("The final live validation used the interactive firmware: Trojans were switched on and off from the "
        "dashboard, and the detector re-learned the clean state after each disarm. Over 24,233 samples the "
        "results were as in Table 8.2.1.")
    r.table("Final live run on the PYNQ-Z2 (24,233 samples)", [
        ["Condition", "Fast alarm (3-of-5)", "Any alarm (slow 3-of-20 and FIFO check included)"],
        ["No Trojan (false alarms)", "<b>0.01 %</b>", "0.5 %"],
        ["T1", "99.6 %", "99.6 %"],
        ["T2", "73.9 %", "<b>99.2 %</b>"],
        ["T3", "99.8 %", "99.8 %"],
        ["T4", "0.7 % (power)", "<b>98.6 %</b> (FIFO check)"],
    ], widths=[2.2, 2.0, 2.8])
    r.figure(R("reports", "board_dashboard_20261209", "live_T1_active.jpg"),
             "Board status dashboard while T1 is active: payload flag, alarm and sensor deviations", width=0.9)

    # ------------------------------------------------------------------
    r.h2("Live Board Run Replayed in Vivado: Trojan Chip and Golden Chip")
    r.p("To connect the hardware result with the design, python/live_to_sim.py converts a recorded live run "
        "into memory files and tb_live_replay replays it in xsim. The testbench drives the real RTL with the "
        "same Trojan commands that the board received, so the simulated Trojan states are produced by the "
        "design itself, and shows next to them, sample by sample, what the board measured and decided: armed "
        "and payload flags, the GMM score as an analog trace (multiplied by 10, threshold line at -154), raw "
        "anomaly, the three alarms, the detected-Trojan mask and the verdict as text. Compiled with -d GOLDEN, "
        "the RTL contains no Trojan logic, matching the golden bitstream.")
    r.figure(R("reports", "live_vivado_20261210", "vivado_live_T1_detected.jpg"),
             "xsim replay of the live run at the T1 window: board verdict and simulated RTL state side by side", rotate=True)
    r.figure(R("reports", "live_vivado_20261210", "vivado_live_T4_detected.jpg"),
             "xsim replay at the T4 window: GMM score flat, FIFO data alarm raised, T4 named", rotate=True)
    r.figure(R("reports", "figures", "vivado_live_trojan_chip_gmm.jpg"),
             "xsim replay of the Trojan-chip run: T1, T2, T3, T4 forced in turn; the GMM trace falls far below the threshold for T1-T3", rotate=True)
    r.figure(R("reports", "figures", "vivado_live_golden_chip_gmm.jpg"),
             "xsim replay of the golden-chip run: the same commands; armed bits and Trojan states stay 0 and the GMM trace stays flat", rotate=True)
    r.table("Replay comparison: Trojan chip and golden chip", [
        ["Waveform signal", "Trojan chip (bitstream A)", "Golden chip (no Trojan logic)"],
        ["board_armed / sim_armed", "0001, 0010, 0100, 1000 as commanded", "0000 always: nothing to arm"],
        ["GMM score (analog trace)", "Falls far below the threshold for T1-T3", "Stays near -9 for the whole run"],
        ["TROJAN_DETECTED, which Trojan", "T1, T2, T3 by power; T4 by the FIFO check", "Only short false blips (0.5 % fast alarm)"],
        ["Simulated RTL against board", "<b>0 mismatches / 14,144 samples</b>", "<b>0 mismatches / 15,483 samples</b>"],
    ], widths=[2.0, 2.6, 2.4])
    r.figure(R("reports", "figures", "gmm_trojan_vs_golden.png"),
             "GMM score per board sample for the Trojan chip and the golden chip, with the threshold and the T1-T4 command windows", width=1.0)
    r.table("GMM output by command window: Trojan chip and golden chip", [
        ["Window", "Trojan chip: median score", "Trojan chip: alarm", "Golden chip: median score", "Golden chip: alarm"],
        ["No Trojan", "-9.0", "0.0 %", "-9.3", "0.6 %"],
        ["T1 on", "<b>-263</b>", "99.8 %", "-9.6", "0.2 %"],
        ["T2 on", "<b>-540</b>", "61.4 % (99.8 % slow)", "-10.1", "0.0 %"],
        ["T3 on", "<b>-328</b>", "99.8 %", "-9.7", "0.7 %"],
        ["T4 on", "-9.3", "100 % (FIFO)", "-9.2", "0.3 %"],
    ], widths=[1.1, 1.5, 1.5, 1.5, 1.4])
    r.p("With the same commands on the same board, only the chip that contains Trojan logic moves the score: "
        "the golden chip stays at its clean level in every window. This rules out the possibility that the "
        "workload or the commands themselves cause the alarms.")

    # ------------------------------------------------------------------
    r.h2("Robustness to Trojan Position")
    r.p("Three bitstreams were built with the Trojan block in different regions of the die and each was "
        "programmed and measured on the same board.")
    r.figure(R("reports", "position_variants_20261210", "variant_signatures.png"),
             "Change of each ring-oscillator count when T1-T4 are on, for positions A, B, C and the golden chip", width=1.0)
    r.table("Detection at three Trojan positions", [
        ["Position (die region)", "False alarms", "T1", "T2", "T3", "T4", "Sensor reacting most to T1"],
        ["A left (X26-65, Y0-74)", "0.03 %", "99.8 %", "99.8 %", "99.8 %", "100 %", "RO1 (-165 counts)"],
        ["B top-right (X70-109, Y84-149)", "0.01 %", "99.8 %", "99.8 %", "99.8 %", "100 %", "RO5, RO7 (-105)"],
        ["C bottom-right (X70-109, Y0-74)", "0.00 %", "99.8 %", "99.8 %", "99.8 %", "100 %", "RO7 (-145)"],
    ], widths=[2.1, 0.9, 0.7, 0.7, 0.7, 0.7, 1.6], font=9.5)
    r.p("Detection is the same at every position, while the sensor that reacts most moves with the Trojan. "
        "The spatial pattern therefore also indicates where on the die the Trojan sits, although the "
        "identifier was trained only at position A.")

    # ------------------------------------------------------------------
    r.h2("Golden-Free Compared with a Golden Reference")
    r.table("Golden-free method compared with golden-reference detection", [
        ["Method", "Needs a golden chip", "False alarms", "Detects active T1-T4", "Detects a dormant Trojan"],
        ["This project: calibrated GMM (golden-free)", "<b>No</b>", "0.00-0.03 %", "99.8-100 %", "No"],
        ["Golden reference from the same session (best case)", "Yes", "0.0 %", "99.5 % / 82 % / 100 % / 100 %", "-"],
        ["Golden reference from 2 days earlier (realistic)", "Yes", "<b>99 %</b>", "100 %", "-"],
        ["Comparison with the real golden bitstream on the board", "Yes", "-", "-", "Yes: clean counts shift by up to 3,200"],
    ], widths=[2.4, 1.0, 1.0, 1.6, 1.4], font=9.5)
    r.p("With a golden reference measured in the same session, the classic method performs similarly "
        "(T2 slightly better, 0.82 against 0.72 on the pilot, both with 0 false alarms) but needs a "
        "Trojan-free chip. With a golden reference from another day it false-alarms on almost every clean "
        "sample, because the sensors drift between sessions. The golden-free calibrated GMM needs no "
        "reference chip and stays at 0 false alarms. A golden chip has one real advantage: comparing the "
        "clean counts of the Trojan bitstream with those of the golden bitstream reveals the presence of "
        "dormant Trojan logic (its placement changes the routing and the counts by up to 3,200), which a "
        "self-referenced method cannot see.")

    # ------------------------------------------------------------------
    r.h2("Discussion")
    r.p("The results meet the main objective for active Trojans: power-type Trojans are detected live in more "
        "than 99 % of samples (T2 with the slow alarm), the data-type Trojan T4 in 98.6 % by the FIFO check, "
        "and the false-alarm rate of the fast alarm is 0.01 %, below the 0.1 % target. The key enabling step "
        "was not the choice of classifier but the treatment of drift: without calibration the same model "
        "produced 61 % false alarms. The replay in Vivado ties the board result to the RTL with 0 mismatches, "
        "and the golden bitstream shows that the alarms come from the Trojan logic itself.")
    r.p("The limitations are stated explicitly:")
    r.bullets([
        "One board only; no chip-to-chip, temperature or voltage sweep.",
        "The method detects Trojans that switch on; a dormant Trojan is invisible to a self-referenced model.",
        "Calibration assumes a clean state at the start of a run; a Trojan already active during calibration would be absorbed.",
        "Cross-day identification of T1 fails (named 'T2, T3'); detection of T1 is unaffected. Multi-day labelled data is needed.",
        "Natural T3 cannot be triggered from the firmware: its trigger (rejected writes) raises an AXI SLVERR abort on the bare-metal A9. It was verified through xsdb instead.",
        "The CDC report is not tool-clean (408 findings in two signal groups, constrained and proven in simulation, not suppressed).",
        "The rolling re-calibration constant was tuned on the same runs used to report it.",
    ])

    # =====================================================================
    r.h1("Prototype (Hardware/Software)")
    r.h2("Prototype Description")
    r.table("Prototype specification", [
        ["Parameter", "Specification"],
        ["Board / device", "PYNQ-Z2, Zynq-7000 XC7Z020-1CLG400C"],
        ["Clocks", "PS input 50 MHz, ARM 650 MHz, PL FCLK0 100 MHz"],
        ["Bus", "AXI4-Lite through M_AXI_GP0 and an AXI Interconnect; controller 0x43C0_0000, monitor 0x43C1_0000"],
        ["Controller", "Register bank (7 registers), 16 x 8 FIFO, SLVERR on full/empty/unmapped"],
        ["Trojans", "T1 4,096-FF bank, T2 4,096-FF bank, T3 32 BRAM36, T4 data XOR; key 0x7A5C; forced or natural"],
        ["Sensors", "8 ring oscillators (1 NAND + 6 INV), 113-126 MHz measured, 24-bit counters, window 2^16 clocks"],
        ["Sample rate", "About 110 samples/s over UART0, 115200 baud, checksummed records"],
        ["Resources / timing", "1,840 LUT, 10,237 FF, 32 BRAM36; WNS +0.920 ns at 100 MHz"],
        ["Detector", "GMM K = 3 on 7 features, threshold -15.447; 3-of-5 and 3-of-20 alarms; FIFO data alarm; random-forest identifier"],
        ["Software", "Bare-metal firmware (Vitis); Python live detector, dashboards, evaluation and replay scripts"],
    ], widths=[1.6, 5.4])
    r.p("<b>Features:</b>")
    r.bullets([
        "Live detection with a dashboard (sensor traces, GMM score, alarms, named Trojan, temperature, VCCINT).",
        "Interactive firmware: Trojans can be forced, triggered naturally or disarmed from the PC.",
        "Every run saved with raw log, scores, report and graphs; replayable in Vivado xsim.",
        "Safe research Trojans: off by default, key-protected, time-limited, stopped by reset.",
    ])
    r.h2("Development Process")
    r.p("Development followed the stage order of Section 4.1, each stage ending in a checked result. The RTL "
        "was written and verified first (demonstration and full testbenches, regression script, fault "
        "injection). The Trojans and sensors were added as parameterised blocks so that the base design stayed "
        "unchanged and the golden build needs only a parameter. The block design was built first with tool "
        "defaults, then rebuilt with the PYNQ-Z2 board files after the board was identified. Bring-up proceeded "
        "from register access to the sensors, then a short pilot with each Trojan forced, and only after a clear "
        "sensor response was seen were the full data sets collected. The model was developed on the training "
        "and validation sessions only; the test sessions were scored after the design choices were fixed. Each "
        "problem found on the board (timer, labelling, drift, lost UART lines) was fixed with a backup of the "
        "previous files, and the affected measurements were repeated.")
    r.h2("Testing and Validation")
    r.p("<b>Natural triggers on the board.</b> With FORCE = 0 and the same bitstream, each Trojan was checked by "
        "register access through xsdb: it stayed ARMED without its sequence, stayed ARMED after a wrong "
        "sequence (negative control) and reached ACTIVE only after exactly its documented sequence "
        "(T1 0xDE, 0xAD; T2 32nd pop; T3 4th overflow; T4 0x5A at level 8 or more, corrupting 0xC3 to 0xC2): "
        "<b>22 of 22 checks passed</b>. The same sequences were then run by the firmware with the dashboard.")
    r.table("Natural activation through the firmware (fast 3-of-5 alarm; T4 also FIFO data alarm)", [
        ["Condition", "Single-shot trigger", "Recurring trigger, Trojans armed", "Same sequences, Trojans disarmed (control)"],
        ["Clean", "0.000", "0.000", "0.000"],
        ["T1", "0.995", "0.995", "0.000"],
        ["T2", "0.165", "0.995", "0.000"],
        ["T4", "0.005", "0.995 sensor, FIFO alarm 0.988", "0.000"],
    ], widths=[1.2, 1.6, 2.2, 2.0])
    r.p("A single natural T2 or T4 activation is short (T4 corrupts only four bytes), so it was rarely seen. "
        "When the trigger sequence recurs, natural T2 and T4 are detected as well as forced ones, and the "
        "control run shows that the sequences alone cause no alarm: the detection comes from the armed Trojans.")
    r.table("Final acceptance checklist", [
        ["#", "Condition", "Result"],
        ["1", "RTL and simulation verified", "PASS: all testbenches, 0 errors; fault injection 21/21 and 15/15"],
        ["2", "Eight RO sensors give readings", "PASS: 113-126 MHz, repeatable to 0.014 %"],
        ["3", "Four Trojans tested on the board", "PASS: forced T1-T4; natural T1-T4 by xsdb (22/22); natural T1, T2, T4 by firmware"],
        ["4", "GMM training and evaluation", "PASS: K = 3, threshold -15.447, test sessions scored once"],
        ["5", "Live detection over UART", "PASS: 0 bad checksums, 0 lost records"],
        ["6", "False alarms below 0.1 %", "PASS: 0.01 % (fast alarm, live)"],
        ["7", "Trojan identification", "PASS for T3, T4; PARTIAL for T2; FAIL across days for T1"],
        ["8", "Board result reproduced in Vivado", "PASS: 0 mismatches over the replayed live runs"],
        ["9", "Position robustness and golden comparison", "PASS: positions A, B, C; golden bitstream gives no alarms"],
        ["10", "Timing and CDC reviewed", "PASS for timing; CDC constrained and proven in simulation, report not tool-clean"],
    ], widths=[0.4, 2.6, 4.0])

    # =====================================================================
    r.h1("Conclusion")
    r.h2("Summary")
    r.p("An AXI4-Lite memory controller with a 16-entry FIFO was designed in Verilog, four key-protected "
        "hardware Trojans with different triggers and payloads were inserted into it, and eight ring-oscillator "
        "sensors with a scan monitor were placed around them. The design was verified in Vivado simulation "
        "(all testbenches pass with 0 errors), implemented on the PYNQ-Z2 (1,840 LUT, 10,237 FF, 32 BRAM; timing "
        "met with +0.92 ns slack) and brought up on the board, where the sensors run at 113-126 MHz and active "
        "Trojans slow them by up to 36 standard deviations.")
    r.p("A golden-free detector was built from a Gaussian Mixture Model trained only on clean data of the same "
        "chip. After calibration on a trusted clean state and with m-of-n alarm filtering, it detects active "
        "Trojans live with 0.01 % false alarms: T1 and T3 in more than 99 % of samples, T2 in 99 % with the slow "
        "alarm, and T4 in 98.6 % through the FIFO read-back check. The result holds at three Trojan positions; "
        "a Trojan-free golden bitstream given the same commands raises no alarm; the live board run replayed in "
        "Vivado matches the RTL with 0 mismatches; and without any golden chip the method matches a same-day "
        "golden reference while avoiding the 99 % false alarms of a golden reference from another day.")
    r.h2("Future Scope")
    r.bullets([
        "Detect dormant Trojans by combining the self-referenced model with a golden snapshot when one exists.",
        "Train the identifier with labelled data from several days and at every Trojan position.",
        "Run the GMM inference on the ARM processor (or in the PL) so that no PC is needed.",
        "Measure more boards and a temperature and voltage range to cover chip-to-chip variation.",
        "Redesign the sensor capture with a handshake synchroniser to obtain a tool-clean CDC report.",
        "Let the firmware trigger T3 naturally by handling the AXI SLVERR response instead of aborting.",
    ])

    # =====================================================================
    r.h1("References", numbered=False)
    refs = [
        "Y. Xiao and S. Feng, “Detecting hardware Trojans by monitoring power-supply noise based on ring oscillator network in FPGA,” in <i>Proc. 3rd Int. Conf. on Advanced Electronic Materials, Computers and Software Engineering (AEMCSE)</i>, IEEE, 2020, pp. 410-413, doi: 10.1109/AEMCSE50948.2020.00095.",
        "L. Pyrgas, A. Panagiotarou and P. Kitsos, “Are ring oscillators without a combinatorial loop good enough for hardware Trojan detection?,” in <i>Proc. 23rd Euromicro Conf. on Digital System Design (DSD)</i>, IEEE, 2020, pp. 218-221, doi: 10.1109/DSD51259.2020.00044.",
        "H. Pearce, V. R. Surabhi, P. Krishnamurthy, J. Trujillo, R. Karri and F. Khorrami, “Detecting hardware Trojans in PCBs using side channel loopbacks,” <i>IEEE Trans. Very Large Scale Integration (VLSI) Systems</i>, vol. 30, no. 7, pp. 926-937, Jul. 2022, doi: 10.1109/TVLSI.2022.3171174.",
        "A. Ghimire, F. Amsaad, T. Hossain, T. Hoque and A. Sherif, “FPGA hardware Trojan detection: golden-free machine learning approach,” in <i>Proc. IEEE National Aerospace and Electronics Conf. (NAECON)</i>, 2023, pp. 181-186, doi: 10.1109/NAECON58068.2023.10365812.",
        "A. Ghimire, M. Alkurdi and F. Amsaad, “Enhancing hardware Trojan security through reference-free clustering using representatives,” in <i>Proc. 37th Int. Conf. on VLSI Design (VLSID)</i>, IEEE, 2024, pp. 467-473, doi: 10.1109/VLSID60093.2024.00084.",
        "M. Saraf, A. R. Kulkarni and M. Niamat, “Detecting hardware Trojans: deep learning solutions combining PUF metrics and side-channel observations,” in <i>Proc. 1st Int. Conf. on Secure IoT, Assured and Trusted Computing (SATC)</i>, IEEE, 2025, pp. 1-5, doi: 10.1109/SATC65530.2025.11137155.",
        "ARM Ltd., <i>AMBA AXI and ACE Protocol Specification</i>, IHI 0022E, 2013.",
        "D. Reynolds, “Gaussian mixture models,” in <i>Encyclopedia of Biometrics</i>, Springer, 2009.",
    ]
    for i, t in enumerate(refs, 1):
        r.p(f"[{i}]&nbsp;&nbsp;{t}")


if __name__ == "__main__":
    with open(os.path.join(os.path.dirname(__file__), "rvce_logo.b64")) as f:
        b64 = f.read().strip()
    rep = Report(b64, COVER)
    out = os.path.join(os.path.dirname(__file__), "HT_Detection_Project_Report.pdf")
    rep.build(out, body)
    print("wrote", out)
