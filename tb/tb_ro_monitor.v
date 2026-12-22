//-----------------------------------------------------------------------------
// Testbench   : tb_ro_monitor
// Description : monitor_axi_slave with the BEHAVIOURAL oscillator models.
//               Verifies counting, sequencing, registers and flags. It does
//               not and cannot show anything about real ring oscillators.
//-----------------------------------------------------------------------------
`timescale 1ns / 1ps

module tb_ro_monitor;
    reg         clk, rstn, done;
    reg  [11:0] awaddr, araddr;
    reg  [31:0] wdata;
    reg         awvalid, wvalid, bready, arvalid, rready;
    wire        awready, wready, bvalid, arready, rvalid;
    wire [1:0]  bresp, rresp;
    wire [31:0] rdata;
    reg  [63:0] tstat;

    integer checks, errors, errors_at_start;

    monitor_axi_slave dut (
        .s_axi_aclk (clk), .s_axi_aresetn (rstn),
        .s_axi_awaddr (awaddr), .s_axi_awprot (3'b0), .s_axi_awvalid (awvalid), .s_axi_awready (awready),
        .s_axi_wdata (wdata), .s_axi_wstrb (4'hF), .s_axi_wvalid (wvalid), .s_axi_wready (wready),
        .s_axi_bresp (bresp), .s_axi_bvalid (bvalid), .s_axi_bready (bready),
        .s_axi_araddr (araddr), .s_axi_arprot (3'b0), .s_axi_arvalid (arvalid), .s_axi_arready (arready),
        .s_axi_rdata (rdata), .s_axi_rresp (rresp), .s_axi_rvalid (rvalid), .s_axi_rready (rready),
        .trojan_status (tstat)
    );

    initial begin
        clk = 0; done = 0;
        while (done !== 1'b1) #5 clk = ~clk;
    end

    task check; input cond; input [8*64-1:0] msg; begin
        checks = checks + 1;
        if (cond !== 1'b1) begin
            errors = errors + 1;
            if (errors <= 30) $display("  FAIL: %0s (time %0t)", msg, $time);
        end
    end endtask
    task start_test; input [8*64-1:0] name; begin
        errors_at_start = errors; $display("TEST: %0s", name); end
    endtask
    task end_test; begin
        if (errors == errors_at_start) $display("  PASS");
        else $display("  FAIL: %0d error(s)", errors - errors_at_start); end
    endtask

    reg [1:0] last_resp;
    task wr; input [11:0] a; input [31:0] d; begin
        @(negedge clk);
        awaddr = a; wdata = d; awvalid = 1; wvalid = 1;
        while (!(awready && wready)) @(negedge clk);
        @(negedge clk); awvalid = 0; wvalid = 0;
        while (!bvalid) @(negedge clk);
        last_resp = bresp;
        bready = 1; @(negedge clk); bready = 0;
    end endtask

    reg [31:0] value;
    task rd; input [11:0] a; begin
        @(negedge clk);
        araddr = a; arvalid = 1;
        while (!arready) @(negedge clk);
        @(negedge clk); arvalid = 0;
        while (!rvalid) @(negedge clk);
        value = rdata; last_resp = rresp;
        rready = 1; @(negedge clk); rready = 0;
    end endtask

    task wait_ready; begin
        value = 0;
        while (value[1] !== 1'b1) rd(12'h008);
    end endtask
    task wait_idle; begin
        value = 1;
        while (value[0] !== 1'b0) rd(12'h008);
    end endtask

    // oscillator periods in one window, divided by 2 (prescaler)
    function integer expected_count; input integer s; input integer w; begin
        expected_count = ((1 << w) * 10000) / (4 * (1500 + 80 * s)); end
    endfunction

    task check_counts; input integer w; integer s, e, diff; begin
        for (s = 0; s < 8; s = s + 1) begin
            rd(12'h020 + 4 * s);
            e = expected_count(s, w);
            diff = value - e;
            check(diff >= -2 && diff <= 2, "RO count matches window and model period");
            if (diff < -2 || diff > 2) $display("    sensor %0d: %0d, expected %0d", s, value, e);
        end
    end endtask

    initial begin : watchdog
        repeat (600000) @(posedge clk);
        $display("RESULT: SIMULATION FAILED (watchdog)");
        $finish;
    end

    reg [31:0] first_count;
    initial begin
        checks = 0; errors = 0; tstat = 0;
        awaddr = 0; araddr = 0; wdata = 0; awvalid = 0; wvalid = 0;
        bready = 0; arvalid = 0; rready = 0;
        rstn = 0; repeat (3) @(negedge clk); rstn = 1; repeat (2) @(negedge clk);
        $display("---- RO sensor and monitor test ----");

        start_test("1. Identification and reset values");
        rd(12'h000); check(value === 32'h4D4F4E02, "MON_ID");
        rd(12'h004); check(value === 0, "MON_CTRL reset");
        rd(12'h008); check(value === 0, "MON_STATUS reset");
        rd(12'h00C); check(value === 16, "window reset value");
        rd(12'h018); check(value === 8, "sensor count");
        rd(12'h020); check(value === 0, "count reset");
        end_test;

        start_test("2. Errors for unmapped and read-only addresses");
        rd(12'h01C); check(last_resp === 2'b10, "unmapped read");
        rd(12'h060); check(last_resp === 2'b10, "reserved detection register");
        rd(12'h100); check(last_resp === 2'b10, "no aliasing");
        wr(12'h020, 1); check(last_resp === 2'b10, "write to count");
        wr(12'h00C, 9);  check(last_resp === 2'b10, "window too small");
        wr(12'h00C, 21); check(last_resp === 2'b10, "window too large");
        rd(12'h00C); check(value === 16, "window unchanged");
        wr(12'h00C, 10); check(last_resp === 2'b00, "window 10 accepted");
        end_test;

        start_test("3. Single scan counts");
        wr(12'h004, 32'h1);
        rd(12'h008); check(value[0] === 1'b1, "busy");
        wr(12'h00C, 11); check(last_resp === 2'b10, "window locked while busy");
        wait_ready;
        rd(12'h010); check(value === 1, "sequence 1");
        rd(12'h014); check(value[4:0] === 5'b00010, "flags: only payload off");
        check_counts(10);
        end_test;

        start_test("4. Held sample, overrun and acknowledge");
        rd(12'h020); first_count = value;
        wait_idle;
        wr(12'h00C, 11);
        wr(12'h004, 32'h1); wait_idle;
        rd(12'h008); check(value[2] === 1'b1, "overrun set");
        rd(12'h020); check(value === first_count, "held count unchanged");
        rd(12'h010); check(value === 1, "held sequence unchanged");
        wr(12'h008, 32'h6);
        rd(12'h008); check(value[2:1] === 2'b00, "ready and overrun cleared");
        wr(12'h004, 32'h1); wait_ready;
        rd(12'h010); check(value === 3, "dropped scan used a sequence number");
        check_counts(11);
        wr(12'h008, 32'h2);
        end_test;

        start_test("5. Continuous mode and counter clear");
        wr(12'h00C, 10);
        wr(12'h004, 32'h2);
        wait_ready; wr(12'h008, 32'h2);
        wait_ready; wr(12'h008, 32'h2);
        wait_ready;
        rd(12'h010); check(value >= 5, "sequence advances");
        wr(12'h004, 32'h0); wait_idle;
        wr(12'h004, 32'h4);
        wr(12'h008, 32'h2);
        wr(12'h004, 32'h1); wait_ready;
        rd(12'h010); check(value === 1, "sequence restarted");
        wr(12'h008, 32'h2);
        end_test;

        start_test("6. Trojan flags: payload on for a whole scan");
        tstat[15:12] = 4'b0001; tstat[2:0] = 3'd3; tstat[23:20] = 4'b0001;
        tstat[63:32] = 32'h0004_0002;
        wr(12'h004, 32'h1); wait_ready;
        rd(12'h014);
        check(value[2:0] === 3'b001, "on seen, never off, no change");
        check(value[11:8] === 4'b0001 && value[15:12] === 4'b0001, "channel masks");
        check(value[19:16] === 4'b0001, "armed mask");
        rd(12'h040); check(value === tstat[31:0], "TROJAN_STATUS");
        rd(12'h044); check(value === 32'h0004_0002, "TROJAN_EVENTS");
        wr(12'h008, 32'h2);
        end_test;

        start_test("7. Trojan flags: payload changes during a scan");
        tstat[15:12] = 4'b0000;
        wr(12'h004, 32'h1);
        repeat (2000) @(negedge clk);
        tstat[15:12] = 4'b0100;
        repeat (2000) @(negedge clk);
        tstat[15:12] = 4'b0000;
        wait_ready;
        rd(12'h014);
        check(value[2:0] === 3'b111, "on seen, off seen, changed");
        check(value[11:8] === 4'b0100 && value[15:12] === 4'b0000, "channel masks");
        wr(12'h008, 32'h2);
        tstat = 0;
        end_test;

        start_test("8. Dead sensor raises the fault flags");
        force dut.u_scan.g_s[3].u_sensor.u_ro.enable = 1'b0;
        wr(12'h004, 32'h1); wait_ready;
        rd(12'h02C); check(value === 0, "sensor 3 reads zero");
        rd(12'h014); check(value[3] === 1'b1, "zero-count flag");
        rd(12'h008); check(value[5] === 1'b1, "sticky fault");
        release dut.u_scan.g_s[3].u_sensor.u_ro.enable;
        wr(12'h008, 32'h22);
        rd(12'h008); check(value[5] === 1'b0, "fault cleared");
        end_test;

        start_test("9. Reset during a scan");
        wr(12'h004, 32'h1);
        repeat (3000) @(negedge clk);
        rstn = 0; repeat (3) @(negedge clk);
        check(dut.u_scan.enable === 8'h00, "all oscillators off in reset");
        check(dut.u_scan.clr === 1'b1, "sensor clear asserted in reset");
        check(dut.u_scan.raw_count === 192'd0, "sensor counters cleared by reset");
        rstn = 1; repeat (2) @(negedge clk);
        check(dut.u_scan.clr === 1'b0, "sensor clear released when idle");
        rd(12'h008); check(value === 0, "idle after reset");
        rd(12'h00C); check(value === 16, "window back to default");
        end_test;

        $display("Checks: %0d   Errors: %0d", checks, errors);
        if (errors == 0) $display("RESULT: ALL TESTS PASSED");
        else $display("RESULT: SIMULATION FAILED");
        done = 1;
        $finish;
    end
endmodule
