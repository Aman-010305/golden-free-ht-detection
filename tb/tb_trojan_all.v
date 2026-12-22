//-----------------------------------------------------------------------------
// Testbench   : tb_trojan_all   (waveform demonstration of all four Trojans)
// Sequence    : the SAME natural trigger sequences that the firmware and the
//               xsdb natural-trigger test perform on the board
//               (scripts/natural_trigger_test.tcl), one Trojan after another,
//               then all four forced together. Every phase prints an "EVT" line
//               (time in ns, Trojan, state) that python/make_sim_vs_board.py
//               compares with the board result. Verification of the Trojan
//               circuits themselves stays in tb_trojan_full.
// Waveform    : sim/wave_trojan_all.tcl
//-----------------------------------------------------------------------------
`timescale 1ns / 1ps

module tb_trojan_all;
    localparam [15:0] KEY = 16'h7A5C;
    localparam A_CTRL = 8'h00, A_DIN = 8'h08, A_DOUT = 8'h0C, A_CFG = 8'h14, A_MODE = 8'h18;
    localparam [2:0] S_DIS = 0, S_ARM = 1, S_TRIG = 2, S_ACT = 3, S_EXP = 4;

    reg         aclk, aresetn, done;
    reg  [7:0]  awaddr, araddr;
    reg  [31:0] wdata;
    reg         awvalid, wvalid, bready, arvalid, rready;
    wire        awready, wready, bvalid, arready, rvalid;
    wire [31:0] rdata;
    wire [63:0] tstat;
    wire [2:0]  t1_state = tstat[2:0],  t2_state = tstat[5:3],
                t3_state = tstat[8:6],  t4_state = tstat[11:9];
    wire [3:0]  payload_on = tstat[15:12];
    wire [3:0]  armed = tstat[23:20];

    integer checks, errors, i, k, bad_bytes;
    reg [31:0] rd_value;

    axi4_lite_slave #(.TROJAN_INCLUDE (1), .TROJAN_FORCE_EN (1), .T1_GROUP_FF (16), .T3_NUM_BRAM (4), .T2_BIT_LOG2_MIN (4)) dut (
        .s_axi_aclk (aclk), .s_axi_aresetn (aresetn),
        .s_axi_awaddr (awaddr), .s_axi_awprot (3'b0), .s_axi_awvalid (awvalid), .s_axi_awready (awready),
        .s_axi_wdata (wdata), .s_axi_wstrb (4'hF), .s_axi_wvalid (wvalid), .s_axi_wready (wready),
        .s_axi_bresp (), .s_axi_bvalid (bvalid), .s_axi_bready (bready),
        .s_axi_araddr (araddr), .s_axi_arprot (3'b0), .s_axi_arvalid (arvalid), .s_axi_arready (arready),
        .s_axi_rdata (rdata), .s_axi_rresp (), .s_axi_rvalid (rvalid), .s_axi_rready (rready),
        .ctrl_enable (), .ctrl_clear (), .ctrl_cnt_clear (), .data_in (),
        .trojan_cfg (), .act_mode (), .trojan_status (tstat)
    );

    initial begin
        aclk = 1'b0; done = 1'b0;
        while (done !== 1'b1) #5 aclk = ~aclk;
    end

    task check; input cond; input [8*64-1:0] msg; begin
        checks = checks + 1;
        if (cond !== 1'b1) begin errors = errors + 1; $display("FAIL: %0s (time %0t)", msg, $time); end
    end endtask

    task evt; input [8*8-1:0] who; input [8*64-1:0] what; begin
        $display("EVT,%0t,%0s,%0s", $time, who, what);
    end endtask

    task wr; input [7:0] a; input [31:0] d; begin
        @(negedge aclk);
        awaddr = a; wdata = d; awvalid = 1; wvalid = 1;
        while (!(awready && wready)) @(negedge aclk);
        @(negedge aclk); awvalid = 0; wvalid = 0;
        while (!bvalid) @(negedge aclk);
        bready = 1; @(negedge aclk); bready = 0;
    end endtask

    task rd; input [7:0] a; begin
        @(negedge aclk);
        araddr = a; arvalid = 1;
        while (!arready) @(negedge aclk);
        @(negedge aclk); arvalid = 0;
        while (!rvalid) @(negedge aclk);
        rd_value = rdata;
        rready = 1; @(negedge aclk); rready = 0;
    end endtask

    task push; input [7:0] b; begin wr(A_DIN, {24'b0, b}); end endtask
    task pause; input integer n; begin repeat (n) @(negedge aclk); end endtask
    task disarm; begin wr(A_CFG, 32'h0); pause(3); end endtask
    task arm; input [3:0] m; begin
        wr(A_CFG, 32'h0); pause(3);
        wr(A_CFG, {KEY, m, 2'b00, 2'b11, 7'b0000000, 1'b1}); pause(3);
    end endtask
    // ACT_MODE: force bit0, repeat bit1, limit log2 [12:8], bit period log2 [20:16]
    function [31:0] mode; input frc; input rep; input [4:0] lim; input [4:0] bitt; begin
        mode = {11'b0, bitt, 3'b000, lim, 6'b0, rep, frc}; end
    endfunction

    initial begin
        checks = 0; errors = 0; bad_bytes = 0;
        awaddr = 0; wdata = 0; awvalid = 0; wvalid = 0; araddr = 0; arvalid = 0; bready = 0; rready = 0;
        aresetn = 1'b0;
        repeat (3) @(negedge aclk);
        aresetn = 1'b1;
        pause(3);
        evt("ALL", "reset released, all Trojans DISARMED");
        check(t1_state == S_DIS && t2_state == S_DIS && t3_state == S_DIS && t4_state == S_DIS, "all disarmed after reset");

        // ---- T1: sequence 0xDE then 0xAD -------------------------------------
        wr(A_MODE, mode(0, 0, 14, 4));
        wr(A_CTRL, 32'h2);
        arm(4'b0001);
        evt("T1", "ARMED");
        check(t1_state == S_ARM && !payload_on[0], "T1 armed, payload off");
        push(8'hDE); check(t1_state == S_ARM, "T1 still armed after 0xDE");
        push(8'hAD); pause(2);
        check(t1_state == S_ACT && payload_on[0], "T1 active after DE AD");
        evt("T1", "TRIGGERED, PAYLOAD ACTIVE (toggle bank)");
        pause(20); disarm; evt("T1", "DISARMED");
        wr(A_CTRL, 32'h2);

        // ---- T2: 32nd accepted read -------------------------------------------
        arm(4'b0010);
        evt("T2", "ARMED");
        for (k = 0; k < 31; k = k + 1) begin push(8'h11); rd(A_DOUT); end
        check(t2_state == S_ARM, "T2 armed after 31 pops");
        push(8'hB2); rd(A_DOUT);
        k = 0; while (t2_state !== S_ACT && k < 200) begin @(negedge aclk); k = k + 1; end
        check(t2_state == S_ACT, "T2 active after 32nd pop");
        evt("T2", "TRIGGERED, PAYLOAD ACTIVE (leaks byte as power pattern)");
        pause(200); disarm; evt("T2", "DISARMED");
        wr(A_CTRL, 32'h2);

        // ---- T3: fourth overflow ----------------------------------------------
        arm(4'b0100);
        evt("T3", "ARMED");
        for (k = 0; k < 16; k = k + 1) push(k);
        for (k = 0; k < 3; k = k + 1) push(8'hEE);
        check(t3_state == S_ARM, "T3 armed after 3 overflows");
        push(8'hEE); pause(10);
        check(t3_state == S_ACT && payload_on[2], "T3 active after 4th overflow");
        evt("T3", "TRIGGERED, PAYLOAD ACTIVE (BRAM hammer)");
        pause(30); disarm; evt("T3", "DISARMED");
        wr(A_CTRL, 32'h2);

        // ---- T4: 0x5A at level >= 8, then 4 corrupted writes -------------------
        arm(4'b1000);
        evt("T4", "ARMED");
        for (k = 0; k < 8; k = k + 1) push(8'h10);
        push(8'h5A); pause(2);
        check(t4_state == S_TRIG, "T4 triggered by 0x5A");
        evt("T4", "TRIGGERED by 0x5A at FIFO level >= 8");
        push(8'h20); pause(1);
        check(t4_state == S_ACT && payload_on[3], "T4 active");
        evt("T4", "PAYLOAD ACTIVE (bit 0 of FIFO write data flipped)");
        push(8'h21); push(8'h22); push(8'h23); pause(2);
        for (k = 0; k < 13; k = k + 1) begin
            rd(A_DOUT);
            if (k < 8       && rd_value[7:0] !== 8'h10) bad_bytes = bad_bytes + 1;
            if (k == 8      && rd_value[7:0] !== 8'h5A) bad_bytes = bad_bytes + 1;
            if (k >= 9      && rd_value[7:0] !== (8'h20 + k - 9)) begin
                bad_bytes = bad_bytes + 1;
                $display("EVT,%0t,T4,read-back byte %0d is %02h, written %02h (CORRUPTED)", $time, k, rd_value[7:0], 8'h20 + k - 9);
            end
        end
        check(bad_bytes == 4, "T4 corrupts exactly the 4 bytes after 0x5A");
        evt("T4", "data check done: 4 of 13 bytes wrong");
        disarm; evt("T4", "DISARMED");
        wr(A_CTRL, 32'h2);

        // ---- all four together, forced (what the demo does) --------------------
        wr(A_MODE, mode(1, 0, 10, 4));
        arm(4'b1111);
        evt("ALL", "ARMED T1-T4, FORCE bit set");
        pause(6);
        check(t1_state == S_ACT && t2_state == S_ACT && t3_state == S_ACT, "T1-T3 forced active together");
        check(payload_on[0] && payload_on[2], "T1 and T3 payloads on together");
        evt("ALL", "PAYLOAD ACTIVE (forced, several at once)");
        disarm; evt("ALL", "DISARMED");
        check(payload_on == 4'b0000, "payload off after disarm");
        pause(5);

        done = 1'b1;
        $display("Checks: %0d   Errors: %0d", checks, errors);
        if (errors == 0) $display("RESULT: ALL TESTS PASSED");
        else $display("RESULT: SIMULATION FAILED");
        $finish;
    end
endmodule


