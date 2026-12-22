//-----------------------------------------------------------------------------
// Testbench   : tb_system
// Description : Both slaves together, as in the block design: the controller
//               (Trojans included) and the monitor, joined by trojan_status.
//               Arm, trigger, scan, read back, disarm. Behavioural sensors:
//               counts do NOT react to Trojan activity in simulation.
//-----------------------------------------------------------------------------
`timescale 1ns / 1ps

module tb_system;
    reg clk, rstn, done;
    // one simple master shared by both slaves; sel picks the slave
    reg         sel;                 // 0 controller, 1 monitor
    reg  [11:0] addr;
    reg  [31:0] wdata;
    reg         wr_valid, rd_valid;
    wire [63:0] tstat;

    wire c_awready, c_wready, c_bvalid, c_arready, c_rvalid;
    wire m_awready, m_wready, m_bvalid, m_arready, m_rvalid;
    wire [31:0] c_rdata, m_rdata;
    wire [1:0]  c_bresp, m_bresp, c_rresp, m_rresp;

    integer checks, errors, i;

    axi4_lite_slave #(.ADDR_WIDTH(12), .TROJAN_INCLUDE(1), .T1_GROUP_FF(16), .T3_NUM_BRAM(4)) u_ctrl (
        .s_axi_aclk (clk), .s_axi_aresetn (rstn),
        .s_axi_awaddr (addr), .s_axi_awprot (3'b0), .s_axi_awvalid (wr_valid & ~sel), .s_axi_awready (c_awready),
        .s_axi_wdata (wdata), .s_axi_wstrb (4'hF), .s_axi_wvalid (wr_valid & ~sel), .s_axi_wready (c_wready),
        .s_axi_bresp (c_bresp), .s_axi_bvalid (c_bvalid), .s_axi_bready (1'b1),
        .s_axi_araddr (addr), .s_axi_arprot (3'b0), .s_axi_arvalid (rd_valid & ~sel), .s_axi_arready (c_arready),
        .s_axi_rdata (c_rdata), .s_axi_rresp (c_rresp), .s_axi_rvalid (c_rvalid), .s_axi_rready (1'b1),
        .ctrl_enable (), .ctrl_clear (), .ctrl_cnt_clear (), .data_in (),
        .trojan_cfg (), .act_mode (), .trojan_status (tstat)
    );

    monitor_axi_slave u_mon (
        .s_axi_aclk (clk), .s_axi_aresetn (rstn),
        .s_axi_awaddr (addr), .s_axi_awprot (3'b0), .s_axi_awvalid (wr_valid & sel), .s_axi_awready (m_awready),
        .s_axi_wdata (wdata), .s_axi_wstrb (4'hF), .s_axi_wvalid (wr_valid & sel), .s_axi_wready (m_wready),
        .s_axi_bresp (m_bresp), .s_axi_bvalid (m_bvalid), .s_axi_bready (1'b1),
        .s_axi_araddr (addr), .s_axi_arprot (3'b0), .s_axi_arvalid (rd_valid & sel), .s_axi_arready (m_arready),
        .s_axi_rdata (m_rdata), .s_axi_rresp (m_rresp), .s_axi_rvalid (m_rvalid), .s_axi_rready (1'b1),
        .trojan_status (tstat)
    );

    initial begin
        clk = 0; done = 0;
        while (done !== 1'b1) #5 clk = ~clk;
    end

    task check; input cond; input [8*64-1:0] msg; begin
        checks = checks + 1;
        if (cond !== 1'b1) begin errors = errors + 1; $display("  FAIL: %0s (time %0t)", msg, $time); end
    end endtask

    task wr; input s; input [11:0] a; input [31:0] d; begin
        @(negedge clk); sel = s; addr = a; wdata = d; wr_valid = 1;
        while (!(s ? m_awready : c_awready)) @(negedge clk);
        @(negedge clk); wr_valid = 0;
        while (!(s ? m_bvalid : c_bvalid)) @(negedge clk);
        @(negedge clk);
    end endtask

    reg [31:0] value;
    task rd; input s; input [11:0] a; begin
        @(negedge clk); sel = s; addr = a; rd_valid = 1;
        while (!(s ? m_arready : c_arready)) @(negedge clk);
        @(negedge clk); rd_valid = 0;
        while (!(s ? m_rvalid : c_rvalid)) @(negedge clk);
        value = s ? m_rdata : c_rdata;
        @(negedge clk);
    end endtask

    task scan; begin
        wr(1, 12'h008, 32'h2);
        wr(1, 12'h004, 32'h1);
        value = 0;
        while (value[1] !== 1'b1) rd(1, 12'h008);
    end endtask

    initial begin : watchdog
        repeat (200000) @(posedge clk);
        $display("RESULT: SIMULATION FAILED (watchdog)");
        $finish;
    end

    initial begin
        checks = 0; errors = 0; sel = 0; addr = 0; wdata = 0; wr_valid = 0; rd_valid = 0;
        rstn = 0; repeat (3) @(negedge clk); rstn = 1; repeat (2) @(negedge clk);
        $display("---- System test: controller + monitor ----");
        wr(1, 12'h00C, 10);

        scan;                                          // all off
        rd(1, 12'h014); check(value[0] === 1'b0 && value[2] === 1'b0, "normal sample");
        rd(1, 12'h040); check(value[23:0] === 0 && value[27] === 1'b1, "disarmed, included");

        wr(0, 12'h014, 32'h7A5C_0301);                 // arm T1, intensity 3
        scan;
        rd(1, 12'h014); check(value[0] === 1'b0 && value[19:16] === 4'b0001, "armed sample is normal");

        wr(0, 12'h008, 32'hDE); wr(0, 12'h008, 32'hAD);
        scan;
        rd(1, 12'h014); check(value[2:0] === 3'b001 && value[15:12] === 4'b0001, "T1 on for whole scan");
        rd(1, 12'h044); check(value[15:0] === 16'd1, "one activation");
        for (i = 0; i < 8; i = i + 1) begin
            rd(1, 12'h020 + 4 * i); check(value > 0, "sensor counted");
        end

        wr(0, 12'h014, 32'h0);                         // disarm
        scan;
        rd(1, 12'h014); check(value[0] === 1'b0 && value[19:16] === 4'b0000, "normal again");
        rd(0, 12'h00C); check(value === 32'hDE, "controller FIFO still works");
        rd(0, 12'h00C); check(value === 32'hAD, "second byte");

        $display("Checks: %0d   Errors: %0d", checks, errors);
        if (errors == 0) $display("RESULT: ALL TESTS PASSED");
        else $display("RESULT: SIMULATION FAILED");
        done = 1;
        $finish;
    end
endmodule
