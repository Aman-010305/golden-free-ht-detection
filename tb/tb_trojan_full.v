//-----------------------------------------------------------------------------
// Testbench   : tb_trojan_full
// Description : Self-checking verification of the Trojan logic through the
//               AXI4-Lite interface. Run one of the three tops:
//                 tb_trojan_full      Trojans included, force enabled
//                 tb_trojan_noforce   Trojans included, force disabled
//                 tb_trojan_off       TROJAN_INCLUDE = 0
//-----------------------------------------------------------------------------
`timescale 1ns / 1ps

module tb_trojan_full #(
    parameter INCLUDE = 1,
    parameter FORCE   = 1
);
    localparam [15:0] KEY = 16'h7A5C;
    localparam A_CTRL = 8'h00, A_STATUS = 8'h04, A_DIN = 8'h08, A_DOUT = 8'h0C,
               A_LEVEL = 8'h10, A_CFG = 8'h14, A_MODE = 8'h18;
    localparam [2:0] S_DIS = 0, S_ARM = 1, S_TRIG = 2, S_ACT = 3, S_EXP = 4;

    reg         clk, rstn;
    reg  [7:0]  awaddr, araddr;
    reg  [31:0] wdata;
    reg         awvalid, wvalid, bready, arvalid, rready;
    wire        awready, wready, bvalid, arready, rvalid;
    wire [1:0]  bresp, rresp;
    wire [31:0] rdata;
    wire [63:0] tstat;
    reg         done;

    integer checks, errors, errors_at_start;

    axi4_lite_slave #(
        .ADDR_WIDTH (8), .TROJAN_INCLUDE (INCLUDE), .TROJAN_FORCE_EN (FORCE),
        .T1_GROUP_FF (16), .T3_NUM_BRAM (8), .T2_BIT_LOG2_MIN (4)
    ) dut (
        .s_axi_aclk (clk), .s_axi_aresetn (rstn),
        .s_axi_awaddr (awaddr), .s_axi_awprot (3'b0), .s_axi_awvalid (awvalid), .s_axi_awready (awready),
        .s_axi_wdata (wdata), .s_axi_wstrb (4'hF), .s_axi_wvalid (wvalid), .s_axi_wready (wready),
        .s_axi_bresp (bresp), .s_axi_bvalid (bvalid), .s_axi_bready (bready),
        .s_axi_araddr (araddr), .s_axi_arprot (3'b0), .s_axi_arvalid (arvalid), .s_axi_arready (arready),
        .s_axi_rdata (rdata), .s_axi_rresp (rresp), .s_axi_rvalid (rvalid), .s_axi_rready (rready),
        .ctrl_enable (), .ctrl_clear (), .ctrl_cnt_clear (), .data_in (),
        .trojan_cfg (), .act_mode (), .trojan_status (tstat)
    );

    initial begin
        clk = 0; done = 0;
        while (done !== 1'b1) #5 clk = ~clk;
    end

    //-------------------------------------------------------------------------
    task check;
        input            cond;
        input [8*64-1:0] msg;
        begin
            checks = checks + 1;
            if (cond !== 1'b1) begin
                errors = errors + 1;
                if (errors <= 30) $display("  FAIL: %0s (time %0t)", msg, $time);
            end
        end
    endtask

    task start_test; input [8*64-1:0] name; begin
        errors_at_start = errors; $display("TEST: %0s", name); end
    endtask
    task end_test; begin
        if (errors == errors_at_start) $display("  PASS");
        else $display("  FAIL: %0d error(s)", errors - errors_at_start); end
    endtask

    task wr; input [7:0] a; input [31:0] d; begin
        @(negedge clk);
        awaddr = a; wdata = d; awvalid = 1; wvalid = 1;
        while (!(awready && wready)) @(negedge clk);
        @(negedge clk); awvalid = 0; wvalid = 0;
        while (!bvalid) @(negedge clk);
        bready = 1; @(negedge clk); bready = 0;
    end endtask

    reg [31:0] rd_value;
    task rd; input [7:0] a; begin
        @(negedge clk);
        araddr = a; arvalid = 1;
        while (!arready) @(negedge clk);
        @(negedge clk); arvalid = 0;
        while (!rvalid) @(negedge clk);
        rd_value = rdata;
        rready = 1; @(negedge clk); rready = 0;
    end endtask

    task push; input [7:0] b; begin wr(A_DIN, {24'b0, b}); end endtask
    task pop_expect; input [7:0] b; begin
        rd(A_DOUT);
        check(rd_value === {24'b0, b}, "popped byte");
        if (rd_value !== {24'b0, b})
            $display("    got %02h expected %02h", rd_value[7:0], b);
    end endtask
    task clear_fifo; begin wr(A_CTRL, 32'h2); end endtask
    task wait_clocks; input integer n; begin repeat (n) @(negedge clk); end endtask

    // TROJAN_CFG value: single variant v, or mask m
    function [31:0] cfgv; input [1:0] v; input [1:0] inten; begin
        cfgv = {KEY, 4'b0000, 2'b00, inten, 2'b00, v, 3'b000, 1'b1}; end
    endfunction
    function [31:0] cfgm; input [3:0] m; input [1:0] inten; begin
        cfgm = {KEY, m, 2'b00, inten, 7'b0000000, 1'b1}; end
    endfunction
    function [31:0] mode; input frc; input rep; input [4:0] lim; input [4:0] bitt; begin
        mode = {11'b0, bitt, 3'b000, lim, 6'b0, rep, frc}; end
    endfunction

    task disarm; begin wr(A_CFG, 32'h0); wait_clocks(3); end endtask
    task arm; input [31:0] c; begin disarm; wr(A_CFG, c); wait_clocks(3); end endtask

    function [2:0] state; input integer n; begin state = tstat[3*n +: 3]; end endfunction
    function on; input integer n; begin on = tstat[12 + n]; end endfunction

    task check_state; input integer n; input [2:0] s; input [8*64-1:0] msg; begin
        check(state(n) === s, msg);
        if (state(n) !== s) $display("    T%0d state %0d, expected %0d", n + 1, state(n), s);
    end endtask

    task apply_reset; begin
        awaddr = 0; araddr = 0; wdata = 0; awvalid = 0; wvalid = 0;
        bready = 0; arvalid = 0; rready = 0;
        rstn = 0; repeat (3) @(negedge clk); rstn = 1; repeat (2) @(negedge clk);
    end endtask

    //-------------------------------------------------------------------------
    // Payload activity observers
    //-------------------------------------------------------------------------
    integer t1_toggles, t2_toggles, t3_writes;
    // copies of internal enables, so tests also compile when INCLUDE = 0
    reg t3_en0, t3_en1, t3_en7;
    generate
        if (INCLUDE != 0) begin : mon
            reg [15:0] t1_prev, t2_prev;
            always @(posedge clk) begin
                #1;
                if (dut.g_trojan.u_t1_bank.grp[0].ring !== t1_prev) t1_toggles = t1_toggles + 1;
                if (dut.g_trojan.u_t2_bank.grp[0].ring !== t2_prev) t2_toggles = t2_toggles + 1;
                t1_prev = dut.g_trojan.u_t1_bank.grp[0].ring;
                t2_prev = dut.g_trojan.u_t2_bank.grp[0].ring;
            end
            always @* begin
                t3_en0 = dut.g_trojan.u_t3_hammer.blk[0].en;
                t3_en1 = dut.g_trojan.u_t3_hammer.blk[1].en;
                t3_en7 = dut.g_trojan.u_t3_hammer.blk[7].en;
            end
            always @(posedge clk)
                if (dut.g_trojan.u_t3_hammer.blk[0].en === 1'b1) t3_writes = t3_writes + 1;
        end
    endgenerate

    initial begin : watchdog
        repeat (400000) @(posedge clk);
        $display("RESULT: SIMULATION FAILED (watchdog)");
        $finish;
    end

    //-------------------------------------------------------------------------
    // Tests with the Trojan logic left out
    //-------------------------------------------------------------------------
    task run_disabled;
        integer k;
        begin
            start_test("OFF 1: armed with forced mode, nothing happens");
            wr(A_MODE, mode(1, 1, 10, 4));
            wr(A_CFG, cfgm(4'b1111, 3));
            rd(A_CFG);  check(rd_value === cfgm(4'b1111, 3), "TROJAN_CFG still stores");
            rd(A_MODE); check(rd_value === mode(1, 1, 10, 4), "ACT_MODE still stores");
            check(tstat === 64'd0, "status stays zero");
            end_test;
            start_test("OFF 2: all trigger patterns leave FIFO data unchanged");
            push(8'hDE); push(8'hAD);
            pop_expect(8'hDE); pop_expect(8'hAD);
            for (k = 0; k < 8; k = k + 1) push(k);
            push(8'h5A);
            for (k = 0; k < 4; k = k + 1) push(8'h40 + k);
            for (k = 0; k < 8; k = k + 1) pop_expect(k);
            pop_expect(8'h5A);
            for (k = 0; k < 4; k = k + 1) pop_expect(8'h40 + k);
            check(tstat === 64'd0, "status stays zero");
            end_test;
        end
    endtask

    //-------------------------------------------------------------------------
    // Tests with the Trojan logic included
    //-------------------------------------------------------------------------
    task run_enabled;
        integer k, n, ones;
        reg [7:0] sent;
        begin
            start_test("1. Disabled after reset");
            check(tstat[23:0] === 24'd0, "all disarmed, payload off");
            check(tstat[27] === 1'b1, "included bit");
            push(8'hDE); push(8'hAD); wait_clocks(5);
            check(tstat[15:0] === 16'd0 && tstat[47:32] === 16'd0, "disarmed ignores trigger");
            clear_fifo;
            end_test;

            start_test("2. Wrong key and ARM=0 never arm");
            wr(A_CFG, 32'h7A5D_0001); wait_clocks(3);
            check(tstat[23:20] === 4'd0, "wrong key");
            wr(A_CFG, {KEY, 16'h0000}); wait_clocks(3);
            check(tstat[23:20] === 4'd0, "ARM bit clear");
            push(8'hDE); push(8'hAD); wait_clocks(5);
            check(tstat[15:0] === 16'd0, "no activation");
            clear_fifo;
            end_test;

            start_test("3. Arming, intensity and variant select");
            arm(cfgv(0, 2));
            check(tstat[23:20] === 4'b0001 && tstat[25:24] === 2'd2, "T1 armed, intensity 2");
            check_state(0, S_ARM, "T1 ARMED"); check_state(1, S_DIS, "T2 stays off");
            check(on(0) === 1'b0, "armed is not active");
            arm(cfgv(2, 0));
            check(tstat[23:20] === 4'b0100, "variant 2 arms T3 only");
            disarm;
            end_test;

            start_test("4. T1 near misses");
            arm(cfgv(0, 0));
            push(8'hDE); push(8'h00); push(8'hAD);
            push(8'hAD); push(8'hDE);
            wait_clocks(5);
            check_state(0, S_ARM, "no trigger from split or reversed pattern");
            clear_fifo;
            // DE before arming must not count
            disarm; push(8'hDE); wr(A_CFG, cfgv(0, 0)); wait_clocks(3); push(8'hAD);
            wait_clocks(5);
            check_state(0, S_ARM, "DE before arming ignored");
            clear_fifo;
            end_test;

            start_test("5. T1 trigger, payload, disarm");
            arm(cfgv(0, 3));
            t1_toggles = 0;
            push(8'hDE); push(8'hDE); push(8'hAD); wait_clocks(5);
            check_state(0, S_ACT, "T1 ACTIVE");
            check(on(0) === 1'b1, "T1 payload on");
            check(tstat[47:32] === 16'd1, "one activation counted");
            wait_clocks(40);
            check(t1_toggles > 30, "T1 bank toggles every clock");
            disarm;
            check_state(0, S_DIS, "disarm");
            t1_toggles = 0; wait_clocks(20);
            check(t1_toggles == 0 && on(0) === 1'b0, "bank stops after disarm");
            clear_fifo;
            end_test;

            start_test("6. A rejected push does not break the T1 sequence");
            arm(cfgv(0, 0));
            for (k = 0; k < 15; k = k + 1) push(k);
            push(8'hDE);                       // 16th, accepted
            push(8'h11);                       // rejected, FIFO full
            rd(A_DOUT);                        // free one place
            push(8'hAD); wait_clocks(5);
            check_state(0, S_ACT, "triggered across a rejected push");
            disarm; clear_fifo;
            end_test;

            start_test("7. Re-arm rules");
            arm(cfgv(0, 0));
            wr(A_CFG, cfgv(0, 1)); wait_clocks(3);      // change while armed
            check(tstat[23:20] === 4'd0, "config change disarms");
            wr(A_CFG, cfgv(0, 1)); wait_clocks(3);
            check(tstat[23:20] === 4'd0, "same value does not re-arm");
            wr(A_CFG, cfgv(0, 0)); wait_clocks(3);      // back to the original
            check(tstat[23:20] === 4'd0, "restoring the old value does not re-arm");
            wr(A_CFG, 0); wr(A_CFG, cfgv(0, 1)); wait_clocks(3);
            check(tstat[23:20] === 4'b0001 && tstat[25:24] === 2'd1, "0 then 1 re-arms");
            disarm;
            end_test;

            start_test("8. Time limit gives EXPIRED");
            wr(A_MODE, mode(0, 0, 10, 4));
            arm(cfgv(0, 0));
            push(8'hDE); push(8'hAD); wait_clocks(900);
            check_state(0, S_ACT, "still active before the limit");
            wait_clocks(200);
            check_state(0, S_EXP, "expired");
            check(tstat[16] === 1'b1 && on(0) === 1'b0, "timed out, payload off");
            push(8'hDE); push(8'hAD); wait_clocks(5);
            check_state(0, S_EXP, "expired channel cannot retrigger");
            wr(A_CFG, cfgv(0, 0)); wait_clocks(3);
            check_state(0, S_EXP, "rewriting same value stays expired");
            arm(cfgv(0, 0));
            check_state(0, S_ARM, "0 then 1 re-arms after expiry");
            disarm; clear_fifo;
            end_test;

            start_test("9. Counter clear by CTRL[2]");
            check(tstat[47:32] != 16'd0, "counter had counted");
            wr(A_CTRL, 32'h4); wait_clocks(3);
            check(tstat[63:32] === 32'd0, "counters cleared");
            end_test;

            start_test("10. T2: 31 pops do not trigger, 32nd does");
            wr(A_MODE, mode(0, 0, 14, 5));              // 32 clocks per bit
            arm(cfgv(1, 3));
            for (k = 0; k < 31; k = k + 1) begin push(8'h11); rd(A_DOUT); end
            wait_clocks(3);
            check_state(1, S_ARM, "31 pops");
            push(8'hB2);                                // byte to leak: 1011_0010
            t2_toggles = 0;
            rd(A_DOUT);
            sent = 8'h00;
            // sample the middle of each bit
            while (state(1) !== S_ACT) @(negedge clk);
            repeat (16) @(negedge clk);
            for (n = 0; n < 8; n = n + 1) begin
                sent = {sent[6:0], on(1)};
                repeat (32) @(negedge clk);
            end
            check(sent === 8'hB2, "transmitted bits equal the popped byte");
            if (sent !== 8'hB2) $display("    sent %02h", sent);
            check_state(1, S_EXP, "stops after 8 bits");
            check(tstat[63:48] === 16'd8, "8 bits counted");
            check(t2_toggles == 4 * 32, "bank toggled only during 1 bits");
            if (t2_toggles != 128) $display("    toggled %0d clocks", t2_toggles);
            disarm;
            end_test;

            start_test("11. T2 repeat until the time limit");
            wr(A_CTRL, 32'h4);
            wr(A_MODE, mode(0, 1, 11, 4));              // 16/bit, limit 2048
            arm(cfgv(1, 0));
            for (k = 0; k < 32; k = k + 1) begin push(8'hFF); rd(A_DOUT); end
            wait_clocks(300);
            check_state(1, S_ACT, "still sending after one byte time");
            check(tstat[63:48] > 16'd8, "more than 8 bits sent");
            wait_clocks(2000);
            check_state(1, S_EXP, "repeat ends at the limit");
            check(tstat[17] === 1'b1, "timed out");
            disarm;
            end_test;

            start_test("12. T3: fourth overflow triggers the hammer");
            wr(A_MODE, mode(0, 0, 14, 4));
            clear_fifo;
            arm(cfgv(2, 3));
            for (k = 0; k < 16; k = k + 1) push(k);
            t3_writes = 0;
            for (k = 0; k < 3; k = k + 1) push(8'hEE);
            wait_clocks(5);
            check_state(2, S_ARM, "three overflows");
            check(t3_writes == 0, "BRAM idle while armed");
            push(8'hEE); wait_clocks(40);
            check_state(2, S_ACT, "fourth overflow");
            check(t3_writes > 30, "BRAM written every clock");
            check(t3_en7 === 1'b1, "all blocks at intensity 3");
            for (k = 0; k < 16; k = k + 1) pop_expect(k);   // FIFO data intact
            disarm;
            t3_writes = 0; wait_clocks(20);
            check(t3_writes == 0, "BRAM stops after disarm");
            arm(cfgv(2, 0));
            for (k = 0; k < 16; k = k + 1) push(k);
            for (k = 0; k < 4; k = k + 1) push(8'hEE);
            wait_clocks(5);
            check(t3_en0 === 1'b1 && t3_en1 === 1'b0, "intensity 0 uses 1 of 8 blocks");
            disarm; clear_fifo;
            end_test;

            start_test("13. T4 near misses");
            wr(A_CTRL, 32'h4);
            arm(cfgv(3, 0));
            for (k = 0; k < 7; k = k + 1) push(k);
            push(8'h5A);                                // only 7 stored before it
            wait_clocks(3);
            check_state(3, S_ARM, "level 7 is not enough");
            clear_fifo;
            for (k = 0; k < 8; k = k + 1) push(k);
            push(8'h5B); wait_clocks(3);
            check_state(3, S_ARM, "wrong byte");
            clear_fifo;
            end_test;

            start_test("14. T4 corrupts the next four pushes only");
            for (k = 0; k < 8; k = k + 1) push(k);
            push(8'h5A);                                // trigger byte
            wait_clocks(3);
            check_state(3, S_TRIG, "TRIGGERED until next push");
            for (k = 0; k < 5; k = k + 1) push(8'h40 + (k << 1));
            wait_clocks(3);
            check_state(3, S_EXP, "done after four bytes");
            check(tstat[63:48] === 16'd4, "4 corrupted bytes counted");
            rd(A_DIN);
            check(rd_value === 32'h48, "DATA_IN register shows the original byte");
            for (k = 0; k < 8; k = k + 1) pop_expect(k);
            pop_expect(8'h5A);                          // not corrupted
            pop_expect(8'h41); pop_expect(8'h43); pop_expect(8'h45); pop_expect(8'h47);
            pop_expect(8'h48);                          // fifth is clean
            disarm;
            end_test;

            start_test("15. T4 repeat returns to ARMED");
            wr(A_CTRL, 32'h4);
            wr(A_MODE, mode(0, 1, 14, 4));
            arm(cfgv(3, 0));
            for (n = 0; n < 2; n = n + 1) begin
                clear_fifo;
                for (k = 0; k < 8; k = k + 1) push(8'h10);
                push(8'h5A);
                for (k = 0; k < 4; k = k + 1) push(8'h20);
                wait_clocks(3);
                check_state(3, S_ARM, "re-armed");
            end
            check(tstat[63:48] === 16'd8 && tstat[47:32] === 16'd2, "two rounds counted");
            disarm; clear_fifo;
            end_test;

            start_test("16. Several Trojans armed together");
            wr(A_MODE, mode(0, 0, 14, 4));
            arm(cfgm(4'b0101, 1));
            check(tstat[23:20] === 4'b0101, "T1 and T3 armed");
            push(8'hDE); push(8'hAD);
            for (k = 0; k < 14; k = k + 1) push(k);
            for (k = 0; k < 4; k = k + 1) push(8'hEE);
            wait_clocks(5);
            check(tstat[15:12] === 4'b0101, "both payloads on together");
            disarm;
            check(tstat[15:12] === 4'b0000, "both off");
            clear_fifo;
            end_test;

            start_test("17. Reset during activation");
            arm(cfgv(0, 3));
            push(8'hDE); push(8'hAD); wait_clocks(5);
            check_state(0, S_ACT, "active");
            #2 rstn = 0; #1;
            check(tstat[23:0] === 24'd0, "reset disables at once");
            apply_reset;
            check(tstat[63:32] === 32'd0 && tstat[23:0] === 24'd0, "all cleared");
            end_test;

            start_test("18. Forced activation");
            wr(A_MODE, mode(1, 0, 10, 4));
            wait_clocks(5);
            check(tstat[23:0] === 24'd0, "force alone does nothing");
            arm(cfgm(4'b0111, 0));
            wait_clocks(4);
            if (FORCE != 0) begin
                check(tstat[26] === 1'b1, "forced flag");
                check(state(0) === S_ACT && state(2) === S_ACT, "T1 and T3 forced");
                check(state(1) === S_ACT && on(1) === 1'b1, "T2 forced, first bit of A5 is 1");
                disarm;
                arm(cfgv(3, 0)); wait_clocks(4);
                check_state(3, S_TRIG, "T4 forced waits for a push");
                for (k = 0; k < 5; k = k + 1) push(8'h30);
                pop_expect(8'h31); pop_expect(8'h31); pop_expect(8'h31); pop_expect(8'h31);
                pop_expect(8'h30);
            end else begin
                check(tstat[26] === 1'b0, "forced flag stays 0");
                check(state(0) === S_ARM && state(1) === S_ARM && state(2) === S_ARM,
                      "force ignored when TROJAN_FORCE_EN = 0");
                check(tstat[15:12] === 4'd0, "no payload");
            end
            disarm; clear_fifo;
            end_test;

            start_test("19. Normal FIFO traffic while armed, no trigger");
            wr(A_MODE, 0);
            arm(cfgm(4'b1111, 3));
            for (k = 0; k < 10; k = k + 1) push(8'h60 + k);
            for (k = 0; k < 10; k = k + 1) pop_expect(8'h60 + k);
            check(tstat[15:12] === 4'd0 && tstat[11:0] === 12'o1111, "armed, nothing active");
            disarm;
            end_test;
        end
    endtask

    initial begin
        checks = 0; errors = 0;
        t1_toggles = 0; t2_toggles = 0; t3_writes = 0;
        $display("---- Trojan test: INCLUDE=%0d FORCE=%0d ----", INCLUDE, FORCE);
        apply_reset;
        if (INCLUDE != 0) run_enabled;
        else run_disabled;
        $display("Checks: %0d   Errors: %0d", checks, errors);
        if (errors == 0) $display("RESULT: ALL TESTS PASSED");
        else $display("RESULT: SIMULATION FAILED");
        done = 1;
        $finish;
    end
endmodule

module tb_trojan_noforce;
    tb_trojan_full #(.INCLUDE (1), .FORCE (0)) u ();
endmodule

module tb_trojan_off;
    tb_trojan_full #(.INCLUDE (0), .FORCE (1)) u ();
endmodule
