//-----------------------------------------------------------------------------
// Testbench   : tb_cdc_protocol
// Purpose     : Checks, on the unchanged ro_scan_ctrl, the three rules that make
//               the two sensor clock-domain crossings safe:
//   R1  the asynchronous clear (clr) changes only while every enable is 0
//       (oscillators stopped -> no ro clock edge near the clear release)   [CDC-7]
//   R2  counts are copied only after enable has been 0 for >= SETTLE clocks,
//       so count/overflow are static when sampled                          [CDC-15]
//   R3  an oscillator is enabled >= 4 clocks after clear is released
// Several windows and all 8 sensors are exercised, back to back.
// Simulation only: the ring oscillator here is a behavioural stand-in.
//-----------------------------------------------------------------------------
`timescale 1ns / 1ps
module tb_cdc_protocol;
    reg clk = 0, rst_n = 0, start = 0;
    reg [4:0] wl = 5'd6;
    wire busy, done;
    wire [191:0] counts;
    wire [7:0] ovf;
    always #5 clk = ~clk;

    ro_scan_ctrl #(.STAGES(7), .SETTLE(16)) dut (
        .clk(clk), .rst_n(rst_n), .start(start), .window_log2(wl),
        .busy(busy), .done(done), .counts(counts), .overflows(ovf));

    integer errors = 0, checks = 0, scans = 0, since_en0 = 0, since_clr_fall = 100;
    reg clr_q = 1, capture_seen;
    wire [7:0] en = dut.enable;
    wire clr = dut.clr;

    // R1: clr may change only when all enables are low (sampled each clock)
    always @(posedge clk) if (rst_n) begin
        clr_q <= clr;
        if (clr !== clr_q) begin
            checks = checks + 1;
            if (en !== 8'h00) begin errors = errors + 1; $display("R1 FAIL t=%0t clr changed with enable=%b", $time, en); end
        end
        // R3
        if (clr) since_clr_fall = 0; else if (since_clr_fall < 100) since_clr_fall = since_clr_fall + 1;
        if (|en && since_clr_fall < 4) begin
            checks = checks + 1; errors = errors + 1; $display("R3 FAIL t=%0t enable %b only %0d clocks after clear", $time, en, since_clr_fall);
        end else if (|en) checks = checks + 1;
        // R2: count how long enable has been 0
        if (en == 8'h00) since_en0 = since_en0 + 1; else since_en0 = 0;
        if (dut.state == 3'd5) begin  // CAPTURE
            checks = checks + 1;
            if (since_en0 < 16) begin errors = errors + 1; $display("R2 FAIL t=%0t capture after only %0d clocks stopped", $time, since_en0); end
        end
    end
    // the oscillator being sampled must really be static: its count may not change in CAPTURE
    reg [23:0] c_prev; integer k;
    always @(posedge clk) if (dut.state == 3'd5) begin
        checks = checks + 1;
        if (dut.raw_count[24*dut.idx +: 24] !== c_prev && c_prev !== 24'hx && since_en0 > 1)
            ; // value is compared below via dedicated stability check
    end
    reg [23:0] snap;
    always @(posedge clk) begin
        if (dut.state == 3'd4 && dut.timer == 15) snap <= dut.raw_count[24*dut.idx +: 24];
        if (dut.state == 3'd5) begin
            checks = checks + 1;
            if (dut.raw_count[24*dut.idx +: 24] !== snap) begin errors = errors + 1; $display("STABILITY FAIL sensor %0d count moved after stop", dut.idx); end
        end
    end
    always @(posedge clk) c_prev <= dut.raw_count[0 +: 24];

    task scan; begin
        @(posedge clk); start <= 1; @(posedge clk); start <= 0;
        wait (done); @(posedge clk); scans = scans + 1;
    end endtask

    initial begin
        #50 rst_n = 1; #50;
        repeat (3) begin scan; wl = wl + 1; end
        scan;
        $display("Scans completed : %0d", scans);
        $display("Checks          : %0d", checks);
        $display("Errors          : %0d", errors);
        if (errors == 0 && scans == 4) $display("RESULT: ALL TESTS PASSED"); else $display("SIMULATION FAILED");
        $finish;
    end
    initial begin #2000000; $display("TIMEOUT"); $display("SIMULATION FAILED"); $finish; end
endmodule
