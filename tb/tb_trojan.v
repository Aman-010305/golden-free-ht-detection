//-----------------------------------------------------------------------------
// Testbench   : tb_trojan   (waveform demonstration; verification is in
//               tb_trojan_full)
// Sequence    : arm T1 and T4, show that arming is not activation, trigger T1
//               with DE AD, trigger T4 and show one corrupted byte, disarm.
//-----------------------------------------------------------------------------
`timescale 1ns / 1ps

module tb_trojan;
    // Clock and reset
    reg         aclk;
    reg         aresetn;
    // Register writes and reads (AXI4-Lite)
    reg  [7:0]  awaddr;
    reg  [31:0] wdata;
    reg         wvalid;          // AW and W are offered together
    wire        bvalid;
    reg  [7:0]  araddr;
    reg         arvalid;
    wire [31:0] rdata;
    wire        rvalid;
    // Trojan status
    wire [2:0]  t1_state;        // 0 off, 1 armed, 2 triggered, 3 active, 4 expired
    wire        t1_payload;
    wire [2:0]  t4_state;
    wire        t4_payload;
    wire [15:0] activations;

    wire        awready, wready, arready;
    wire [63:0] tstat;
    assign t1_state    = tstat[2:0];
    assign t4_state    = tstat[11:9];
    assign t1_payload  = tstat[12];
    assign t4_payload  = tstat[15];
    assign activations = tstat[47:32];

    tb_trojan_scoreboard u_sb ();

    axi4_lite_slave #(
        .TROJAN_INCLUDE (1), .T1_GROUP_FF (16), .T3_NUM_BRAM (4)
    ) dut (
        .s_axi_aclk (aclk), .s_axi_aresetn (aresetn),
        .s_axi_awaddr (awaddr), .s_axi_awprot (3'b0), .s_axi_awvalid (wvalid), .s_axi_awready (awready),
        .s_axi_wdata (wdata), .s_axi_wstrb (4'hF), .s_axi_wvalid (wvalid), .s_axi_wready (wready),
        .s_axi_bresp (), .s_axi_bvalid (bvalid), .s_axi_bready (1'b1),
        .s_axi_araddr (araddr), .s_axi_arprot (3'b0), .s_axi_arvalid (arvalid), .s_axi_arready (arready),
        .s_axi_rdata (rdata), .s_axi_rresp (), .s_axi_rvalid (rvalid), .s_axi_rready (1'b1),
        .ctrl_enable (), .ctrl_clear (), .ctrl_cnt_clear (), .data_in (),
        .trojan_cfg (), .act_mode (), .trojan_status (tstat)
    );

    initial begin
        aclk = 1'b0;
        while (u_sb.done !== 1'b1) #5 aclk = ~aclk;
    end

    task wr;
        input [7:0] a;
        input [31:0] d;
        begin
            awaddr = a; wdata = d; wvalid = 1'b1;
            @(negedge aclk);
            wvalid = 1'b0;
            repeat (3) @(negedge aclk);
        end
    endtask

    task rd_expect;
        input [31:0] expected;
        begin
            araddr = 8'h0C; arvalid = 1'b1;
            @(negedge aclk);
            arvalid = 1'b0;
            u_sb.check(rvalid === 1'b1 && rdata === expected, "DATA_OUT value");
            repeat (2) @(negedge aclk);
        end
    endtask

    initial begin : stimulus
        integer i;
        awaddr = 0; wdata = 0; wvalid = 0; araddr = 0; arvalid = 0;
        aresetn = 1'b0;
        repeat (2) @(negedge aclk);
        aresetn = 1'b1;
        repeat (2) @(negedge aclk);
        u_sb.check(t1_state === 3'd0 && t4_state === 3'd0, "disabled after reset");

        wr(8'h14, 32'h7A5C_9001);                    // arm T1 and T4
        u_sb.check(t1_state === 3'd1 && t4_state === 3'd1 && !t1_payload, "armed, not active");

        wr(8'h08, 32'hDE);                           // T1 trigger sequence
        wr(8'h08, 32'hAD);
        u_sb.check(t1_state === 3'd3 && t1_payload, "T1 active");

        for (i = 0; i < 6; i = i + 1) wr(8'h08, i);  // level reaches 8
        wr(8'h08, 32'h5A);                           // T4 trigger byte
        u_sb.check(t4_state === 3'd2, "T4 triggered");
        wr(8'h08, 32'h20);                           // stored as 21
        u_sb.check(t4_state === 3'd3 && t4_payload, "T4 active");

        wr(8'h14, 32'h0);                            // disarm
        u_sb.check(t1_state === 3'd0 && t4_state === 3'd0 && !t1_payload, "disarmed");

        rd_expect(32'hDE);
        rd_expect(32'hAD);
        for (i = 0; i < 6; i = i + 1) rd_expect(i);
        rd_expect(32'h5A);                           // trigger byte intact
        rd_expect(32'h21);                           // corrupted bit 0

        u_sb.done = 1'b1;
        $display("Checks: %0d   Errors: %0d", u_sb.checks, u_sb.errors);
        if (u_sb.errors == 0) $display("RESULT: ALL TESTS PASSED");
        else $display("RESULT: SIMULATION FAILED");
        $finish;
    end
endmodule

module tb_trojan_scoreboard;
    reg     done;
    integer checks, errors;
    initial begin done = 1'b0; checks = 0; errors = 0; end
    task check;
        input            cond;
        input [8*32-1:0] msg;
        begin
            checks = checks + 1;
            if (cond !== 1'b1) begin
                errors = errors + 1;
                $display("FAIL: %0s (time %0t)", msg, $time);
            end
        end
    endtask
endmodule
