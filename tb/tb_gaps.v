//-----------------------------------------------------------------------------
// Testbench   : tb_gaps   (added 2026-12-04; closes gaps found by fault injection)
// Description : Self-checking tests for behaviour that the earlier testbenches
//               did not check. Two tops share this file:
//                 tb_gaps_trojan   toggle-bank and BRAM intensity levels, the time
//                                  limit (default and minimum clamp), the T2 bit
//                                  time clamp, saturation of the event and
//                                  activation counters
//                 tb_gaps_monitor  BVALID / RVALID hold rules and one-outstanding
//                                  rule of the monitor slave, sensor overflow
//                                  and its reporting (flag and fault bit)
//               Hierarchical references and force/release are used to reach
//               states that would take too long to reach by traffic.
//-----------------------------------------------------------------------------
`timescale 1ns / 1ps

module tb_gaps_trojan;
    localparam [15:0] KEY = 16'h7A5C;
    localparam A_CTRL = 8'h00, A_DIN = 8'h08, A_CFG = 8'h14, A_MODE = 8'h18;
    localparam [2:0] S_ACT = 3, S_EXP = 4;

    reg         clk, rstn, done;
    reg  [7:0]  awaddr, araddr;
    reg  [31:0] wdata;
    reg         awvalid, wvalid, bready, arvalid, rready;
    wire        awready, wready, bvalid, arready, rvalid;
    wire [63:0] tstat;
    integer checks, errors, errors_at_start;
    integer v, n;

    axi4_lite_slave #(
        .ADDR_WIDTH (8), .TROJAN_INCLUDE (1), .TROJAN_FORCE_EN (1),
        .T1_GROUP_FF (16), .T3_NUM_BRAM (8), .T2_BIT_LOG2_MIN (4), .LIMIT_LOG2_DEFAULT (12)
    ) dut (
        .s_axi_aclk (clk), .s_axi_aresetn (rstn),
        .s_axi_awaddr (awaddr), .s_axi_awprot (3'b0), .s_axi_awvalid (awvalid), .s_axi_awready (awready),
        .s_axi_wdata (wdata), .s_axi_wstrb (4'hF), .s_axi_wvalid (wvalid), .s_axi_wready (wready),
        .s_axi_bresp (), .s_axi_bvalid (bvalid), .s_axi_bready (bready),
        .s_axi_araddr (araddr), .s_axi_arprot (3'b0), .s_axi_arvalid (arvalid), .s_axi_arready (arready),
        .s_axi_rdata (), .s_axi_rresp (), .s_axi_rvalid (rvalid), .s_axi_rready (rready),
        .ctrl_enable (), .ctrl_clear (), .ctrl_cnt_clear (), .data_in (),
        .trojan_cfg (), .act_mode (), .trojan_status (tstat)
    );

    initial begin clk = 0; done = 0; while (done !== 1'b1) #5 clk = ~clk; end

    task check; input cond; input [8*64-1:0] msg; begin
        checks = checks + 1;
        if (cond !== 1'b1) begin
            errors = errors + 1;
            if (errors <= 30) $display("  FAIL: %0s (time %0t)", msg, $time);
        end
    end endtask
    task start_test; input [8*64-1:0] name; begin errors_at_start = errors; $display("TEST: %0s", name); end endtask
    task end_test; begin
        if (errors == errors_at_start) $display("  PASS");
        else $display("  FAIL: %0d error(s)", errors - errors_at_start);
    end endtask

    task wr; input [7:0] a; input [31:0] d; begin
        @(negedge clk);
        awaddr = a; wdata = d; awvalid = 1; wvalid = 1;
        while (!(awready && wready)) @(negedge clk);
        @(negedge clk); awvalid = 0; wvalid = 0;
        while (!bvalid) @(negedge clk);
        bready = 1; @(negedge clk); bready = 0;
    end endtask
    task wait_clocks; input integer k; begin repeat (k) @(negedge clk); end endtask
    task disarm; begin wr(A_CFG, 32'h0); wait_clocks(3); end endtask
    task arm; input [3:0] mask; input [1:0] inten; begin
        disarm; wr(A_CFG, {KEY, mask, 2'b00, inten, 7'b0000000, 1'b1}); wait_clocks(6); end endtask
    function [31:0] mode; input frc; input rep; input [4:0] lim; input [4:0] bitt; begin
        mode = {11'b0, bitt, 3'b000, lim, 6'b0, rep, frc}; end endfunction
    function [2:0] state; input integer k; begin state = tstat[3*k +: 3]; end endfunction

    function [7:0] exp_groups; input integer lvl; begin
        exp_groups = (lvl == 0) ? 8'h01 : (lvl == 1) ? 8'h03 : (lvl == 2) ? 8'h0F : 8'hFF; end endfunction
    function [5:0] exp_brams; input integer lvl; begin
        exp_brams = (lvl == 0) ? 6'd1 : (lvl == 1) ? 6'd2 : (lvl == 2) ? 6'd4 : 6'd8; end endfunction

    initial begin : watchdog
        repeat (400000) @(posedge clk);
        $display("RESULT: SIMULATION FAILED (watchdog)");
        $finish;
    end

    initial begin
        checks = 0; errors = 0; awaddr = 0; araddr = 0; wdata = 0;
        awvalid = 0; wvalid = 0; bready = 0; arvalid = 0; rready = 0;
        rstn = 0; repeat (3) @(negedge clk); rstn = 1; repeat (3) @(negedge clk);
        $display("---- Gap tests: Trojan intensity, limits and counters ----");

        start_test("1. T1 and T2 toggle bank: groups on at intensity 0..3");
        wr(A_MODE, mode(1, 0, 5'd30, 5'd0));
        for (v = 0; v < 4; v = v + 1) begin
            arm(4'b0001, v);
            check(state(0) === S_ACT, "T1 active");
            check(dut.g_trojan.u_t1_bank.group_en === exp_groups(v), "T1 groups on");
            arm(4'b0010, v);
            check(state(1) === S_ACT, "T2 active");
            check(dut.g_trojan.u_t2_bank.group_en === exp_groups(v), "T2 groups on");
        end
        disarm;
        end_test;

        start_test("2. T3 BRAM hammer: blocks on at intensity 0..3");
        for (v = 0; v < 4; v = v + 1) begin
            arm(4'b0100, v);
            check(state(2) === S_ACT, "T3 active");
            check(dut.g_trojan.u_t3_hammer.active === exp_brams(v), "T3 blocks on");
        end
        disarm;
        end_test;

        start_test("3. Time limit below the minimum is raised to 2^10 clocks");
        wr(A_MODE, mode(1, 0, 5'd3, 5'd0));
        arm(4'b0001, 0);
        wait_clocks(500);
        check(state(0) === S_ACT, "still active after 500 clocks");
        wait_clocks(600);
        check(state(0) === S_EXP, "expired after about 1030 clocks");
        disarm;
        end_test;

        start_test("4. Time limit 0 uses the default (2^12 clocks here)");
        wr(A_MODE, mode(1, 0, 5'd0, 5'd0));
        arm(4'b0001, 0);
        wait_clocks(3000);
        check(state(0) === S_ACT, "still active after 3000 clocks");
        wait_clocks(1300);
        check(state(0) === S_EXP, "expired after about 4100 clocks");
        disarm;
        end_test;

        start_test("5. T2 bit time below the minimum is raised to 2^4 clocks");
        wr(A_MODE, mode(1, 0, 5'd30, 5'd1));
        disarm;
        wr(A_CFG, {KEY, 4'b0010, 2'b00, 2'd3, 7'b0000000, 1'b1});
        n = 0;
        while (tstat[13] !== 1'b1 && n < 200) begin @(negedge clk); n = n + 1; end
        check(tstat[13] === 1'b1, "T2 payload starts");
        n = 0;
        while (tstat[13] === 1'b1 && n < 200) begin @(negedge clk); n = n + 1; end
        check(n >= 15 && n <= 17, "first bit lasts 16 clocks");
        if (n < 15 || n > 17) $display("    first bit lasted %0d clocks", n);
        disarm;
        end_test;

        start_test("6. Event and activation counters saturate at 0xFFFF");
        wr(A_CTRL, 32'h4);                                   // clear the counters
        wr(A_MODE, mode(1, 1, 5'd30, 5'd0));
        disarm;
        force dut.g_trojan.u_ctrl.events = 16'hFFFD;
        @(negedge clk);
        release dut.g_trojan.u_ctrl.events;
        wr(A_CFG, {KEY, 4'b1000, 2'b00, 2'd0, 7'b0000000, 1'b1});   // T4 forced, repeat
        wait_clocks(3);
        for (v = 0; v < 8; v = v + 1) wr(A_DIN, 32'h10 + v);
        check(tstat[63:48] === 16'hFFFF, "events saturate");
        disarm;
        force dut.g_trojan.u_ctrl.activations = 16'hFFFF;
        @(negedge clk);
        release dut.g_trojan.u_ctrl.activations;
        arm(4'b0001, 0);
        check(tstat[47:32] === 16'hFFFF, "activations saturate");
        wr(A_CTRL, 32'h4);
        wait_clocks(3);
        check(tstat[63:32] === 32'd0, "counters cleared again");
        disarm;
        end_test;

        $display("Checks: %0d   Errors: %0d", checks, errors);
        if (errors == 0) $display("RESULT: ALL TESTS PASSED");
        else $display("RESULT: SIMULATION FAILED");
        done = 1;
        $finish;
    end
endmodule

//=============================================================================
module tb_gaps_monitor;
    reg         clk, rstn, done;
    reg  [11:0] awaddr, araddr;
    reg  [31:0] wdata;
    reg         awvalid, wvalid, bready, arvalid, rready;
    wire        awready, wready, bvalid, arready, rvalid;
    wire [1:0]  bresp, rresp;
    wire [31:0] rdata;
    integer checks, errors, errors_at_start, k;
    reg [31:0] value;

    monitor_axi_slave dut (
        .s_axi_aclk (clk), .s_axi_aresetn (rstn),
        .s_axi_awaddr (awaddr), .s_axi_awprot (3'b0), .s_axi_awvalid (awvalid), .s_axi_awready (awready),
        .s_axi_wdata (wdata), .s_axi_wstrb (4'hF), .s_axi_wvalid (wvalid), .s_axi_wready (wready),
        .s_axi_bresp (bresp), .s_axi_bvalid (bvalid), .s_axi_bready (bready),
        .s_axi_araddr (araddr), .s_axi_arprot (3'b0), .s_axi_arvalid (arvalid), .s_axi_arready (arready),
        .s_axi_rdata (rdata), .s_axi_rresp (rresp), .s_axi_rvalid (rvalid), .s_axi_rready (rready),
        .trojan_status (64'd0)
    );

    initial begin clk = 0; done = 0; while (done !== 1'b1) #5 clk = ~clk; end

    task check; input cond; input [8*64-1:0] msg; begin
        checks = checks + 1;
        if (cond !== 1'b1) begin
            errors = errors + 1;
            if (errors <= 30) $display("  FAIL: %0s (time %0t)", msg, $time);
        end
    end endtask
    task start_test; input [8*64-1:0] name; begin errors_at_start = errors; $display("TEST: %0s", name); end endtask
    task end_test; begin
        if (errors == errors_at_start) $display("  PASS");
        else $display("  FAIL: %0d error(s)", errors - errors_at_start);
    end endtask

    // complete read with the response accepted at once
    task rd; input [11:0] a; begin
        @(negedge clk);
        araddr = a; arvalid = 1; rready = 1;
        while (!arready) @(negedge clk);
        @(negedge clk); arvalid = 0;
        while (!rvalid) @(negedge clk);
        value = rdata;
        @(negedge clk); rready = 0;
    end endtask
    task wr; input [11:0] a; input [31:0] d; begin
        @(negedge clk);
        awaddr = a; wdata = d; awvalid = 1; wvalid = 1; bready = 1;
        while (!(awready && wready)) @(negedge clk);
        @(negedge clk); awvalid = 0; wvalid = 0;
        while (!bvalid) @(negedge clk);
        @(negedge clk); bready = 0;
    end endtask

    initial begin : watchdog
        repeat (300000) @(posedge clk);
        $display("RESULT: SIMULATION FAILED (watchdog)");
        $finish;
    end

    initial begin
        checks = 0; errors = 0; awaddr = 0; araddr = 0; wdata = 0;
        awvalid = 0; wvalid = 0; bready = 0; arvalid = 0; rready = 0;
        rstn = 0; repeat (3) @(negedge clk); rstn = 1; repeat (3) @(negedge clk);
        $display("---- Gap tests: monitor handshake rules and sensor overflow ----");

        start_test("1. BVALID and BRESP are held until BREADY");
        @(negedge clk);
        awaddr = 12'h00C; wdata = 32'd10; awvalid = 1; wvalid = 1; bready = 0;
        while (!(awready && wready)) @(negedge clk);
        @(negedge clk); awvalid = 0; wvalid = 0;
        k = 0;
        while (!bvalid && k < 20) begin @(negedge clk); k = k + 1; end
        check(bvalid === 1'b1, "BVALID raised");
        for (k = 0; k < 10; k = k + 1) begin
            check(bvalid === 1'b1 && bresp === 2'b00, "BVALID and BRESP held");
            @(negedge clk);
        end
        bready = 1; @(negedge clk); bready = 0; @(negedge clk);
        check(bvalid === 1'b0, "BVALID drops after the handshake");
        end_test;

        start_test("2. No second write is accepted while a response is pending");
        @(negedge clk);
        awaddr = 12'h00C; wdata = 32'd11; awvalid = 1; wvalid = 1; bready = 0;
        while (!(awready && wready)) @(negedge clk);
        @(negedge clk);                                  // first write accepted
        k = 0;
        while (!bvalid && k < 20) begin @(negedge clk); k = k + 1; end
        check(bvalid === 1'b1, "first response pending");
        awaddr = 12'h00C; wdata = 32'd12; awvalid = 1; wvalid = 1;   // second write offered
        for (k = 0; k < 5; k = k + 1) begin
            @(negedge clk);
            check(awready === 1'b0 && wready === 1'b0, "READY low while B pending");
        end
        awvalid = 0; wvalid = 0;
        bready = 1; @(negedge clk); bready = 0; @(negedge clk);
        rd(12'h00C);
        check(value === 32'd11, "only the first write took effect");
        end_test;

        start_test("3. RVALID and RDATA are held until RREADY");
        @(negedge clk);
        araddr = 12'h000; arvalid = 1; rready = 0;
        while (!arready) @(negedge clk);
        @(negedge clk); arvalid = 0;
        k = 0;
        while (!rvalid && k < 20) begin @(negedge clk); k = k + 1; end
        check(rvalid === 1'b1, "RVALID raised");
        for (k = 0; k < 10; k = k + 1) begin
            check(rvalid === 1'b1 && rdata === 32'h4D4F4E02 && rresp === 2'b00, "RVALID and RDATA held");
            @(negedge clk);
        end
        rready = 1; @(negedge clk); rready = 0; @(negedge clk);
        check(rvalid === 1'b0, "RVALID drops after the handshake");
        end_test;

        start_test("4. No second read is accepted while a response is pending");
        @(negedge clk);
        araddr = 12'h000; arvalid = 1; rready = 0;
        while (!arready) @(negedge clk);
        @(negedge clk);
        k = 0;
        while (!rvalid && k < 20) begin @(negedge clk); k = k + 1; end
        araddr = 12'h010; arvalid = 1;                    // second read offered
        for (k = 0; k < 5; k = k + 1) begin
            @(negedge clk);
            check(arready === 1'b0, "ARREADY low while R pending");
            check(rdata === 32'h4D4F4E02, "RDATA unchanged");
        end
        arvalid = 0; rready = 1; @(negedge clk); rready = 0; @(negedge clk);
        end_test;

        start_test("5. A normal scan reports no overflow");
        wr(12'h00C, 32'd10);
        wr(12'h008, 32'h26);
        wr(12'h004, 32'h1);
        value = 0;
        while (value[1] !== 1'b1) rd(12'h008);
        rd(12'h014); check(value[4] === 1'b0, "overflow flag clear");
        rd(12'h008); check(value[5] === 1'b0, "fault bit clear");
        wr(12'h008, 32'h22);
        end_test;

        start_test("6. Sensor counter overflow is flagged and sets FAULT");
        wr(12'h004, 32'h1);
        while (!(dut.u_scan.state === 3'd3 && dut.u_scan.idx === 3'd0)) @(negedge clk);
        force dut.u_scan.g_s[0].u_sensor.count = 24'hFFFFF0;
        @(negedge clk);
        release dut.u_scan.g_s[0].u_sensor.count;
        value = 0;
        while (value[1] !== 1'b1) rd(12'h008);
        check(value[5] === 1'b1, "FAULT bit set");
        rd(12'h014); check(value[4] === 1'b1, "overflow flag in FLAGS");
        wr(12'h008, 32'h22);
        rd(12'h008); check(value[5] === 1'b0, "FAULT cleared by write");
        end_test;

        $display("Checks: %0d   Errors: %0d", checks, errors);
        if (errors == 0) $display("RESULT: ALL TESTS PASSED");
        else $display("RESULT: SIMULATION FAILED");
        done = 1;
        $finish;
    end
endmodule
