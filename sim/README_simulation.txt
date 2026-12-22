HOW TO RUN THE TESTBENCHES IN VIVADO 2025.2
============================================

Project: AXI-4 5th sem EL\AXI-4 5th sem EL.xpr

Two testbenches per design:

  Demo (clean waveforms)            Full verification
  tb_sync_fifo          660 ns      tb_sync_fifo_full        23580 ns
  tb_axi4_lite_slave    170 ns      tb_axi4_lite_slave_full  14340 ns

The demo tests are for showing waveforms. They are NOT complete verification.
Run the full tests after any RTL change. To use them, add the *_full.v files
as simulation sources (leave "Copy sources into project" unchecked).

RUN A DEMO TEST
---------------
1. Close any open simulation. If asked, reload changed files.
2. Sources -> Simulation Sources -> sim_1 -> right-click the testbench
   -> Set as Top.
3. Run Simulation -> Run Behavioral Simulation.
   The test finishes by itself within Vivado's default 1000 ns.
   Do NOT press Run All; it is not needed.
4. In the Tcl Console, type ONE of these (matching the testbench):

source {C:/RVCE/AXI4_Lite_Slave_RTL_Design_and_Simulation/sim/wave_fifo.tcl}
source {C:/RVCE/AXI4_Lite_Slave_RTL_Design_and_Simulation/sim/wave_axi.tcl}

5. Click the new tab (fifo_demo or axi_demo) and press Zoom Fit.

Step 4 adds group headings, readable number formats and a STEP label. The
default "Untitled" tab already shows only the interface signals.

EXPECTED RESULT
---------------
tb_sync_fifo        Checks: 228   Passed: 228   Errors: 0   ends at 660 ns
tb_axi4_lite_slave  Checks: 67    Passed: 67    Errors: 0   ends at 170 ns

SYNC FIFO DEMO (STEP row)
-------------------------
RESET        level 0, empty = 1
WRITE        A1 B2 C3 D4, level 1 2 3 4
READ         A1 B2 C3 D4, level 3 2 1 0
FILL         10..1F (hex), level reaches 16, full = 1
WRITE FULL   EE ignored, level stays 16
DRAIN        10..1F read back, empty = 1
READ EMPTY   ignored, level stays 0
WRITE+READ   5A written; 5A leaves while 6B enters; 6B read

rd_data shows the oldest byte BEFORE rd_en is raised. While empty = 1 its
value has no meaning (red XX at the start, old data later).
FIFO clear and asynchronous reset with stored data are tested in the full
version only.

AXI4-LITE DEMO
--------------
RESET   READY and VALID outputs low in reset
WRITE   AWADDR 08 (DATA_IN), WDATA 000000A5, WSTRB 1111
        AW and W handshake together; BVALID rises and waits 2 clocks for
        BREADY; BRESP 00 (OKAY)
READ    ARADDR 0C (DATA_OUT); AR handshake; RVALID waits 2 clocks for
        RREADY; RDATA 000000A5, RRESP 00 (OKAY)

A handshake is a rising clock edge where VALID and READY are both 1.

WHY EARLIER RUNS REACHED 100 us AND ABOUT 689 ms
------------------------------------------------
Vivado continues past $finish if Run All is pressed again. The old testbench
clock never stopped, so time ran on to the watchdog at 100 us and then
without limit. All four testbenches now stop their clock when done, and the
watchdog counts clocks instead of time.

WHAT HAS BEEN RUN (30 Nov 2026)
-------------------------------
Vivado 2025.2 command-line tools: all four testbenches passed with 0 errors;
repeating "run all" adds at most 5 ns; both wave_*.tcl scripts executed in
batch mode. These versions have NOT been viewed in the Vivado GUI.
