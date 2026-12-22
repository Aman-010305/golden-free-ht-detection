//-----------------------------------------------------------------------------
// Testbench   : tb_axi4_lite_slave
// Description : Demonstration test for axi4_lite_slave: ONE write and ONE
//               read, showing all five channel handshakes.
//                 write 0x000000A5 to DATA_IN  (address 0x08, FIFO push)
//                 read it back from DATA_OUT   (address 0x0C, FIFO pop)
//               Full verification is in tb_axi4_lite_slave_full.
//
// Only the AXI4-Lite signals are declared in tb_axi4_lite_slave, in waveform
// order, so Vivado's default waveform window shows exactly those. Counters and
// the protocol monitor live in tb_axi_checker (instance u_chk).
//
// The master drives on the falling edge, the slave samples on the rising edge.
//-----------------------------------------------------------------------------
`timescale 1ns / 1ps

module tb_axi4_lite_slave;

    // Clock and reset
    reg         aclk;
    reg         aresetn;
    // Write address channel
    reg  [7:0]  awaddr;
    reg         awvalid;
    wire        awready;
    // Write data channel
    reg  [31:0] wdata;
    reg  [3:0]  wstrb;
    reg         wvalid;
    wire        wready;
    // Write response channel
    wire [1:0]  bresp;
    wire        bvalid;
    reg         bready;
    // Read address channel
    reg  [7:0]  araddr;
    reg         arvalid;
    wire        arready;
    // Read data channel
    wire [31:0] rdata;
    wire [1:0]  rresp;
    wire        rvalid;
    reg         rready;

    axi4_lite_slave #(
        .ADDR_WIDTH (8)
    ) dut (
        .s_axi_aclk     (aclk),
        .s_axi_aresetn  (aresetn),
        .s_axi_awaddr   (awaddr),
        .s_axi_awprot   (3'b000),
        .s_axi_awvalid  (awvalid),
        .s_axi_awready  (awready),
        .s_axi_wdata    (wdata),
        .s_axi_wstrb    (wstrb),
        .s_axi_wvalid   (wvalid),
        .s_axi_wready   (wready),
        .s_axi_bresp    (bresp),
        .s_axi_bvalid   (bvalid),
        .s_axi_bready   (bready),
        .s_axi_araddr   (araddr),
        .s_axi_arprot   (3'b000),
        .s_axi_arvalid  (arvalid),
        .s_axi_arready  (arready),
        .s_axi_rdata    (rdata),
        .s_axi_rresp    (rresp),
        .s_axi_rvalid   (rvalid),
        .s_axi_rready   (rready),
        .ctrl_enable    (),
        .ctrl_clear     (),
        .ctrl_cnt_clear (),
        .data_in        (),
        .trojan_cfg     (),
        .act_mode       ()
    );

    tb_axi_checker u_chk (
        .aclk    (aclk),    .aresetn (aresetn),
        .awvalid (awvalid), .awready (awready),
        .wvalid  (wvalid),  .wready  (wready),
        .bvalid  (bvalid),  .bready  (bready),  .bresp (bresp),
        .arvalid (arvalid), .arready (arready),
        .rvalid  (rvalid),  .rready  (rready),  .rresp (rresp), .rdata (rdata)
    );

    // 100 MHz clock. It stops when the test is done, so that pressing
    // "Run All" again cannot extend the simulation.
    initial begin
        aclk = 1'b0;
        while (u_chk.done !== 1'b1) #5 aclk = ~aclk;
    end

    initial begin : watchdog
        // counts clocks rather than time, so no timer is left pending
        repeat (1000) @(posedge aclk);
        $display("RESULT: SIMULATION FAILED (watchdog timeout)");
        $finish;
    end

    initial begin : stimulus
        awaddr = 0; awvalid = 0; wdata = 0; wstrb = 0; wvalid = 0;
        araddr = 0; arvalid = 0; bready = 0; rready = 0;
        $display("---- AXI4-Lite slave test ----");

        //---------------------------------------------------------------------
        // Reset
        u_chk.step("RESET");
        aresetn = 1'b0;
        repeat (2) @(negedge aclk);
        u_chk.check(bvalid === 1'b0 && rvalid === 1'b0, "VALIDs low in reset");
        u_chk.check(awready === 1'b0 && wready === 1'b0 && arready === 1'b0,
                    "READYs low in reset");
        aresetn = 1'b1;
        repeat (2) @(negedge aclk);
        u_chk.check(awready === 1'b1 && wready === 1'b1 && arready === 1'b1,
                    "READYs high after reset");

        //---------------------------------------------------------------------
        // One write: AW and W handshakes, then the B handshake
        u_chk.step("WRITE");
        awaddr  = 8'h08;                  // DATA_IN
        awvalid = 1'b1;
        wdata   = 32'h0000_00A5;
        wstrb   = 4'b1111;
        wvalid  = 1'b1;
        u_chk.check(awready === 1'b1 && wready === 1'b1, "slave ready for AW and W");
        @(negedge aclk);                  // AW and W handshakes
        awvalid = 1'b0;
        wvalid  = 1'b0;

        while (bvalid !== 1'b1) @(negedge aclk);
        repeat (2) @(negedge aclk);       // BVALID must wait for BREADY
        u_chk.check(bvalid === 1'b1 && bresp === 2'b00, "BVALID held, BRESP = OKAY");
        bready = 1'b1;
        @(negedge aclk);                  // B handshake
        bready = 1'b0;
        u_chk.check(bvalid === 1'b0, "BVALID drops after handshake");
        repeat (2) @(negedge aclk);

        //---------------------------------------------------------------------
        // One read: AR handshake, then the R handshake
        u_chk.step("READ");
        araddr  = 8'h0C;                  // DATA_OUT
        arvalid = 1'b1;
        u_chk.check(arready === 1'b1, "slave ready for AR");
        @(negedge aclk);                  // AR handshake
        arvalid = 1'b0;

        while (rvalid !== 1'b1) @(negedge aclk);
        repeat (2) @(negedge aclk);       // RVALID must wait for RREADY
        u_chk.check(rvalid === 1'b1 && rresp === 2'b00, "RVALID held, RRESP = OKAY");
        u_chk.check_data(rdata, 32'h0000_00A5);
        rready = 1'b1;
        @(negedge aclk);                  // R handshake
        rready = 1'b0;
        u_chk.check(rvalid === 1'b0, "RVALID drops after handshake");

        u_chk.step("DONE");
        repeat (2) @(negedge aclk);
        u_chk.report;
        $finish;
    end

endmodule

//-----------------------------------------------------------------------------
// Counters and protocol monitor, kept out of tb_axi4_lite_slave so they do not
// appear in the waveform
//-----------------------------------------------------------------------------
module tb_axi_checker (
    input wire        aclk,    input wire        aresetn,
    input wire        awvalid, input wire        awready,
    input wire        wvalid,  input wire        wready,
    input wire        bvalid,  input wire        bready,  input wire [1:0] bresp,
    input wire        arvalid, input wire        arready,
    input wire        rvalid,  input wire        rready,  input wire [1:0] rresp,
    input wire [31:0] rdata
);

    reg [8*6-1:0] phase;        // test step name, shown by wave_axi.tcl
    reg           done;
    integer       checks, errors, data_checks, clock_edges;
    time          last_edge;

    integer    aw_count, w_count, b_count, ar_count, r_count;
    reg        b_stalled, r_stalled;
    reg [1:0]  bresp_prev, rresp_prev;
    reg [31:0] rdata_prev;

    initial begin
        done = 1'b0;
        checks = 0; errors = 0; data_checks = 0; clock_edges = 0;
    end

    task step;
        input [8*6-1:0] name;
        begin
            phase = name;
        end
    endtask

    task check;
        input            condition;
        input [8*40-1:0] message;
        begin
            checks = checks + 1;
            if (condition !== 1'b1) begin
                errors = errors + 1;
                $display("FAIL: %0s (time %0t)", message, $time);
            end
        end
    endtask

    task check_data;
        input [31:0] actual;
        input [31:0] expected;
        begin
            checks      = checks + 1;
            data_checks = data_checks + 1;
            if (actual !== expected) begin
                errors = errors + 1;
                $display("FAIL: read %08h, expected %08h (time %0t)",
                         actual, expected, $time);
            end else
                $display("read %08h, written %08h : match", actual, expected);
        end
    endtask

    // Clock period
    always @(posedge aclk) begin
        if (clock_edges > 0)
            check($time - last_edge == 10, "clock period is not 10 ns");
        clock_edges = clock_edges + 1;
        last_edge   = $time;
    end

    // Protocol monitor
    always @(posedge aclk or negedge aresetn) begin
        if (!aresetn) begin
            aw_count = 0; w_count = 0; b_count = 0; ar_count = 0; r_count = 0;
            b_stalled = 1'b0; r_stalled = 1'b0;
        end else begin
            check(^{awready, wready, bvalid, arready, rvalid} !== 1'bx,
                  "X on a handshake output");
            if (b_stalled)
                check(bvalid === 1'b1 && bresp === bresp_prev,
                      "B changed before BREADY");
            if (r_stalled)
                check(rvalid === 1'b1 && rresp === rresp_prev && rdata === rdata_prev,
                      "R changed before RREADY");
            if (bvalid)
                check(aw_count > b_count && w_count > b_count,
                      "BVALID before both AW and W");
            if (rvalid)
                check(ar_count > r_count, "RVALID without AR");

            if (awvalid && awready) aw_count = aw_count + 1;
            if (wvalid  && wready)  w_count  = w_count  + 1;
            if (bvalid  && bready)  b_count  = b_count  + 1;
            if (arvalid && arready) ar_count = ar_count + 1;
            if (rvalid  && rready)  r_count  = r_count  + 1;

            check(aw_count - b_count <= 1 && w_count - b_count <= 1 &&
                  ar_count - r_count <= 1, "more than one outstanding");

            b_stalled  = bvalid && !bready;
            r_stalled  = rvalid && !rready;
            bresp_prev = bresp;
            rresp_prev = rresp;
            rdata_prev = rdata;
        end
    end

    task report;
        begin
            done = 1'b1;
            check(aw_count == 1 && w_count == 1 && b_count == 1 &&
                  ar_count == 1 && r_count == 1, "exactly one handshake per channel");
            $display("-------------------------------");
            $display("Handshakes: AW %0d  W %0d  B %0d  AR %0d  R %0d",
                     aw_count, w_count, b_count, ar_count, r_count);
            $display("Clock rising edges: %0d (period 10 ns)", clock_edges);
            $display("Checks: %0d   Passed: %0d   Errors: %0d",
                     checks, checks - errors, errors);
            if (errors == 0)
                $display("RESULT: ALL TESTS PASSED");
            else
                $display("RESULT: SIMULATION FAILED");
        end
    endtask

endmodule
