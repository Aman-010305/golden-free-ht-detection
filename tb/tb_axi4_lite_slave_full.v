//-----------------------------------------------------------------------------
// Testbench   : tb_axi4_lite_slave_full   (full regression version)
// Description : Self-checking testbench for axi4_lite_slave.
//               The master drives inputs on the falling clock edge; the DUT
//               samples on the rising edge.
//               Tests 1-14: AXI4-Lite protocol and registers.
//               Tests 15-30: FIFO integration. Tests 31-32: status and
//               control bits, same-clock corner cases.
//-----------------------------------------------------------------------------
`timescale 1ns / 1ps

module tb_axi4_lite_slave_full;

    localparam ADDR_WIDTH = 8;
    localparam CLK_PERIOD = 10;

    localparam OKAY   = 2'b00;
    localparam SLVERR = 2'b10;

    localparam A_CTRL       = 8'h00;
    localparam A_STATUS     = 8'h04;
    localparam A_DATA_IN    = 8'h08;
    localparam A_DATA_OUT   = 8'h0C;
    localparam A_FIFO_LEVEL = 8'h10;
    localparam A_TROJAN_CFG = 8'h14;
    localparam A_ACT_MODE   = 8'h18;

    reg                   aclk;
    reg                   aresetn;
    reg  [ADDR_WIDTH-1:0] awaddr;
    reg  [2:0]            awprot;
    reg                   awvalid;
    wire                  awready;
    reg  [31:0]           wdata;
    reg  [3:0]            wstrb;
    reg                   wvalid;
    wire                  wready;
    wire [1:0]            bresp;
    wire                  bvalid;
    reg                   bready;
    reg  [ADDR_WIDTH-1:0] araddr;
    reg  [2:0]            arprot;
    reg                   arvalid;
    wire                  arready;
    wire [31:0]           rdata;
    wire [1:0]            rresp;
    wire                  rvalid;
    reg                   rready;
    wire                  ctrl_enable;
    wire                  ctrl_clear;
    wire                  ctrl_cnt_clear;
    wire [31:0]           data_in;
    wire [31:0]           trojan_cfg;
    wire [31:0]           act_mode;

    integer checks;
    integer errors;
    integer errors_at_test_start;
    integer clear_cycles;
    integer cnt_clear_cycles;
    integer fifo_pushes;
    integer fifo_pops;
    integer i;
    integer j;
    integer k;

    axi4_lite_slave #(
        .ADDR_WIDTH (ADDR_WIDTH)
    ) dut (
        .s_axi_aclk    (aclk),
        .s_axi_aresetn (aresetn),
        .s_axi_awaddr  (awaddr),
        .s_axi_awprot  (awprot),
        .s_axi_awvalid (awvalid),
        .s_axi_awready (awready),
        .s_axi_wdata   (wdata),
        .s_axi_wstrb   (wstrb),
        .s_axi_wvalid  (wvalid),
        .s_axi_wready  (wready),
        .s_axi_bresp   (bresp),
        .s_axi_bvalid  (bvalid),
        .s_axi_bready  (bready),
        .s_axi_araddr  (araddr),
        .s_axi_arprot  (arprot),
        .s_axi_arvalid (arvalid),
        .s_axi_arready (arready),
        .s_axi_rdata   (rdata),
        .s_axi_rresp   (rresp),
        .s_axi_rvalid  (rvalid),
        .s_axi_rready  (rready),
        .ctrl_enable   (ctrl_enable),
        .ctrl_clear    (ctrl_clear),
        .ctrl_cnt_clear(ctrl_cnt_clear),
        .data_in       (data_in),
        .trojan_cfg    (trojan_cfg),
        .act_mode      (act_mode)
    );

    reg sim_done;
    initial begin
        sim_done = 1'b0;
        aclk = 1'b0;
        while (sim_done !== 1'b1) #(CLK_PERIOD/2) aclk = ~aclk;
    end

    //-------------------------------------------------------------------------
    // Checking helpers
    //-------------------------------------------------------------------------
    task check;
        input            condition;
        input [8*64-1:0] message;
        begin
            checks = checks + 1;
            if (condition !== 1'b1) begin
                errors = errors + 1;
                $display("  FAIL: %0s (time %0t)", message, $time);
            end
        end
    endtask

    task check_eq;
        input [31:0]     actual;
        input [31:0]     expected;
        input [8*64-1:0] message;
        begin
            checks = checks + 1;
            if (actual !== expected) begin
                errors = errors + 1;
                $display("  FAIL: %0s - expected 0x%08h, got 0x%08h (time %0t)",
                         message, expected, actual, $time);
            end
        end
    endtask

    task start_test;
        input [8*64-1:0] name;
        begin
            errors_at_test_start = errors;
            $display("TEST: %0s", name);
        end
    endtask

    task end_test;
        begin
            if (errors == errors_at_test_start)
                $display("  PASS");
            else
                $display("  FAIL: %0d error(s) in this test",
                         errors - errors_at_test_start);
        end
    endtask

    //-------------------------------------------------------------------------
    // AXI4-Lite master channel tasks
    // Each starts and ends on a falling clock edge.
    //-------------------------------------------------------------------------
    task send_aw;
        input [ADDR_WIDTH-1:0] addr;
        input integer          delay;
        begin
            repeat (delay) @(negedge aclk);
            awaddr  = addr;
            awvalid = 1'b1;
            while (awready !== 1'b1) @(negedge aclk);
            @(negedge aclk);            // handshake happened on the rising edge
            awvalid = 1'b0;
        end
    endtask

    task send_w;
        input [31:0]  data;
        input [3:0]   strb;
        input integer delay;
        begin
            repeat (delay) @(negedge aclk);
            wdata  = data;
            wstrb  = strb;
            wvalid = 1'b1;
            while (wready !== 1'b1) @(negedge aclk);
            @(negedge aclk);
            wvalid = 1'b0;
        end
    endtask

    // Wait for B, hold BREADY low for 'stall' clocks, then accept
    task recv_b;
        input [1:0]   exp_resp;
        input integer stall;
        integer n;
        begin
            bready = 1'b0;
            while (bvalid !== 1'b1) @(negedge aclk);
            for (n = 0; n < stall; n = n + 1) begin
                @(negedge aclk);
                check(bvalid === 1'b1,     "BVALID held during backpressure");
                check(bresp === exp_resp,  "BRESP stable during backpressure");
                check(awready === 1'b0,    "AWREADY low while response pending");
                check(wready === 1'b0,     "WREADY low while response pending");
            end
            check_eq({30'b0, bresp}, {30'b0, exp_resp}, "write response BRESP");
            bready = 1'b1;
            @(negedge aclk);
            bready = 1'b0;
            check(bvalid === 1'b0, "BVALID drops after handshake");
        end
    endtask

    task send_ar;
        input [ADDR_WIDTH-1:0] addr;
        begin
            araddr  = addr;
            arvalid = 1'b1;
            while (arready !== 1'b1) @(negedge aclk);
            @(negedge aclk);
            arvalid = 1'b0;
        end
    endtask

    task recv_r;
        input [31:0]  exp_data;
        input [1:0]   exp_resp;
        input integer stall;
        integer n;
        begin
            rready = 1'b0;
            while (rvalid !== 1'b1) @(negedge aclk);
            for (n = 0; n < stall; n = n + 1) begin
                @(negedge aclk);
                check(rvalid === 1'b1,    "RVALID held during backpressure");
                check(rdata === exp_data, "RDATA stable during backpressure");
                check(rresp === exp_resp, "RRESP stable during backpressure");
                check(arready === 1'b0,   "ARREADY low while read data pending");
            end
            check_eq(rdata, exp_data, "read data RDATA");
            check_eq({30'b0, rresp}, {30'b0, exp_resp}, "read response RRESP");
            rready = 1'b1;
            @(negedge aclk);
            rready = 1'b0;
            check(rvalid === 1'b0, "RVALID drops after handshake");
        end
    endtask

    // Complete write with AW and W presented together
    task axi_write;
        input [ADDR_WIDTH-1:0] addr;
        input [31:0]           data;
        input [3:0]            strb;
        input [1:0]            exp_resp;
        begin
            fork
                send_aw(addr, 0);
                send_w(data, strb, 0);
            join
            recv_b(exp_resp, 0);
        end
    endtask

    task axi_read;
        input [ADDR_WIDTH-1:0] addr;
        input [31:0]           exp_data;
        input [1:0]            exp_resp;
        begin
            send_ar(addr);
            recv_r(exp_data, exp_resp, 0);
        end
    endtask

    //-------------------------------------------------------------------------
    // FIFO helpers
    //-------------------------------------------------------------------------
    // Flush the FIFO through CTRL, keeping the ENABLE bit as it is
    task clear_fifo;
        begin
            axi_write(A_CTRL, {30'b0, 1'b1, ctrl_enable}, 4'hF, OKAY);
        end
    endtask

    task push_byte;
        input [7:0] value;
        input [1:0] exp_resp;
        begin
            axi_write(A_DATA_IN, {24'h00_0000, value}, 4'hF, exp_resp);
        end
    endtask

    task pop_byte;
        input [7:0] exp_value;
        input [1:0] exp_resp;
        begin
            axi_read(A_DATA_OUT, {24'h00_0000, exp_value}, exp_resp);
        end
    endtask

    task check_level;
        input [31:0] exp_level;
        begin
            axi_read(A_FIFO_LEVEL, exp_level, OKAY);
        end
    endtask

    task check_status;
        input [31:0] exp_status;
        begin
            axi_read(A_STATUS, exp_status, OKAY);
        end
    endtask

    task apply_reset;
        begin
            awaddr = 0; awprot = 0; awvalid = 0;
            wdata  = 0; wstrb  = 0; wvalid  = 0;
            araddr = 0; arprot = 0; arvalid = 0;
            bready = 0; rready = 0;
            aresetn = 1'b0;
            repeat (4) @(negedge aclk);
            aresetn = 1'b1;
            @(negedge aclk);
        end
    endtask

    task check_reset_values;
        begin
            axi_read(A_CTRL,       32'h0000_0000, OKAY);
            axi_read(A_STATUS,     32'h0000_0004, OKAY);
            axi_read(A_DATA_IN,    32'h0000_0000, OKAY);
            axi_read(A_FIFO_LEVEL, 32'h0000_0000, OKAY);
            axi_read(A_TROJAN_CFG, 32'h0000_0000, OKAY);
            axi_read(A_ACT_MODE,   32'h0000_0000, OKAY);
            axi_read(A_DATA_OUT,   32'h0000_0000, SLVERR);   // empty FIFO
            clear_fifo;                                      // drop UNDERFLOW
        end
    endtask

    //-------------------------------------------------------------------------
    // Protocol monitor: runs for the whole simulation
    //-------------------------------------------------------------------------
    integer    aw_count, w_count, b_count, ar_count, r_count;
    reg        b_stalled, r_stalled;
    reg [1:0]  bresp_prev, rresp_prev;
    reg [31:0] rdata_prev;

    always @(posedge aclk or negedge aresetn) begin
        if (!aresetn) begin
            aw_count = 0; w_count = 0; b_count = 0;
            ar_count = 0; r_count = 0;
            b_stalled = 1'b0; r_stalled = 1'b0;
        end else begin
            check(^{awready, wready, bvalid, arready, rvalid} !== 1'bx,
                  "monitor: no X on slave handshake outputs");
            if (b_stalled)
                check(bvalid === 1'b1 && bresp === bresp_prev,
                      "monitor: B channel held until BREADY");
            if (r_stalled)
                check(rvalid === 1'b1 && rresp === rresp_prev && rdata === rdata_prev,
                      "monitor: R channel held until RREADY");
            if (bvalid)
                check(aw_count > b_count && w_count > b_count,
                      "monitor: BVALID only after both AW and W");
            if (rvalid)
                check(ar_count > r_count, "monitor: RVALID only after AR");

            if (awvalid && awready) aw_count = aw_count + 1;
            if (wvalid  && wready)  w_count  = w_count  + 1;
            if (bvalid  && bready)  b_count  = b_count  + 1;
            if (arvalid && arready) ar_count = ar_count + 1;
            if (rvalid  && rready)  r_count  = r_count  + 1;

            check(aw_count - b_count <= 1 && w_count - b_count <= 1,
                  "monitor: at most one outstanding write");
            check(ar_count - r_count <= 1,
                  "monitor: at most one outstanding read");

            b_stalled  = bvalid && !bready;
            r_stalled  = rvalid && !rready;
            bresp_prev = bresp;
            rresp_prev = rresp;
            rdata_prev = rdata;
        end
    end

    always @(posedge aclk) begin
        if (ctrl_clear === 1'b1)     clear_cycles     = clear_cycles + 1;
        if (ctrl_cnt_clear === 1'b1) cnt_clear_cycles = cnt_clear_cycles + 1;
    end

    // FIFO monitor: occupancy limits, and a pop only on an R handshake.
    // Also counts accepted pushes and pops.
    always @(posedge aclk) begin
        if (aresetn === 1'b1) begin
            check(dut.fifo_level <= 5'd16, "monitor: FIFO level within 0..16");
            if (dut.u_sync_fifo.do_rd) begin
                check(rvalid === 1'b1 && rready === 1'b1,
                      "monitor: FIFO pop only on an R handshake");
                fifo_pops = fifo_pops + 1;
            end
            if (dut.u_sync_fifo.do_wr) begin
                check(dut.write_commit === 1'b1,
                      "monitor: FIFO push only on a write commit");
                fifo_pushes = fifo_pushes + 1;
            end
        end
    end

    // Watchdog: a hung handshake must not run forever
    initial begin : watchdog
        // counts clocks rather than time, so no timer is left pending
        repeat (50000) @(posedge aclk);
        $display("FAIL: watchdog timeout - a handshake never completed");
        $display("RESULT: SIMULATION FAILED");
        $finish;
    end

    //-------------------------------------------------------------------------
    // Test sequence
    //-------------------------------------------------------------------------
    initial begin
        checks = 0;
        errors = 0;
        clear_cycles = 0;
        cnt_clear_cycles = 0;
        fifo_pushes = 0;
        fifo_pops = 0;

        $display("==============================================");
        $display(" AXI4-Lite slave testbench");
        $display("==============================================");

        //---------------------------------------------------------------------
        start_test("1. Reset operation");
        awaddr = 0; awprot = 0; awvalid = 0;
        wdata  = 0; wstrb  = 0; wvalid  = 0;
        araddr = 0; arprot = 0; arvalid = 0;
        bready = 0; rready = 0;
        aresetn = 1'b0;
        repeat (3) @(negedge aclk);
        check(bvalid === 1'b0,  "BVALID low in reset");
        check(rvalid === 1'b0,  "RVALID low in reset");
        check(awready === 1'b0, "AWREADY low in reset");
        check(wready === 1'b0,  "WREADY low in reset");
        check(arready === 1'b0, "ARREADY low in reset");
        aresetn = 1'b1;
        @(negedge aclk);
        check(awready === 1'b1 && wready === 1'b1 && arready === 1'b1,
              "READY signals high after reset");
        check_reset_values;
        end_test;

        //---------------------------------------------------------------------
        start_test("2. Basic register write and read");
        axi_write(A_DATA_IN, 32'hDEAD_BEEF, 4'hF, OKAY);
        axi_read (A_DATA_IN, 32'hDEAD_BEEF, OKAY);
        check_eq(data_in, 32'hDEAD_BEEF, "data_in output port");
        axi_write(A_CTRL, 32'h0000_0001, 4'hF, OKAY);
        axi_read (A_CTRL, 32'h0000_0001, OKAY);
        axi_read (A_STATUS, 32'h0000_0000, OKAY);       // one byte in the FIFO
        check(ctrl_enable === 1'b1, "ctrl_enable output port");
        clear_cycles = 0;
        axi_write(A_CTRL, 32'h0000_0003, 4'hF, OKAY);   // enable + clear
        axi_read (A_CTRL, 32'h0000_0001, OKAY);         // CLEAR reads as 0
        check_eq(clear_cycles, 1, "CLEAR gives exactly one pulse");
        axi_write(A_CTRL, 32'hFFFF_FFFC, 4'hF, OKAY);   // reserved bits ignored
        axi_read (A_CTRL, 32'h0000_0000, OKAY);
        axi_read (A_STATUS, 32'h0000_0004, OKAY);
        end_test;

        //---------------------------------------------------------------------
        start_test("3. AW before W");
        send_aw(A_DATA_IN, 0);
        repeat (4) begin
            check(awready === 1'b0, "second address not accepted");
            check(wready === 1'b1,  "data channel still open");
            check(bvalid === 1'b0,  "no response before data");
            @(negedge aclk);
        end
        check_eq(data_in, 32'hDEAD_BEEF, "no write before data arrives");
        awaddr = A_ACT_MODE;                 // bus changes must not matter
        send_w(32'h1111_2222, 4'hF, 0);
        recv_b(OKAY, 0);
        axi_read(A_DATA_IN,  32'h1111_2222, OKAY);
        axi_read(A_ACT_MODE, 32'h0000_0000, OKAY);
        end_test;

        //---------------------------------------------------------------------
        start_test("4. W before AW");
        send_w(32'h3333_4444, 4'hF, 0);
        repeat (4) begin
            check(wready === 1'b0,  "second data not accepted");
            check(awready === 1'b1, "address channel still open");
            check(bvalid === 1'b0,  "no response before address");
            @(negedge aclk);
        end
        check_eq(data_in, 32'h1111_2222, "no write before address arrives");
        wdata = 32'hFFFF_FFFF;               // bus changes must not matter
        wstrb = 4'h0;
        send_aw(A_DATA_IN, 0);
        recv_b(OKAY, 0);
        axi_read(A_DATA_IN, 32'h3333_4444, OKAY);
        end_test;

        //---------------------------------------------------------------------
        start_test("5. Partial writes using WSTRB");
        axi_write(A_DATA_IN, 32'hAABB_CCDD, 4'hF, OKAY);
        axi_write(A_DATA_IN, 32'h0000_0011, 4'b0001, OKAY);
        axi_read (A_DATA_IN, 32'hAABB_CC11, OKAY);
        axi_write(A_DATA_IN, 32'h0000_2200, 4'b0010, OKAY);
        axi_read (A_DATA_IN, 32'hAABB_2211, OKAY);
        axi_write(A_DATA_IN, 32'h0033_0000, 4'b0100, OKAY);
        axi_read (A_DATA_IN, 32'hAA33_2211, OKAY);
        axi_write(A_DATA_IN, 32'h4400_0000, 4'b1000, OKAY);
        axi_read (A_DATA_IN, 32'h4433_2211, OKAY);
        axi_write(A_DATA_IN, 32'h9999_8888, 4'b1100, OKAY);
        axi_read (A_DATA_IN, 32'h9999_2211, OKAY);
        axi_write(A_DATA_IN, 32'hFFFF_FFFF, 4'b0000, OKAY);
        axi_read (A_DATA_IN, 32'h9999_2211, OKAY);
        axi_write(A_CTRL, 32'h0000_0001, 4'b1110, OKAY);   // byte 0 disabled
        axi_read (A_CTRL, 32'h0000_0000, OKAY);
        end_test;

        //---------------------------------------------------------------------
        start_test("6. Write response backpressure");
        clear_fifo;
        fork
            send_aw(A_DATA_IN, 0);
            send_w(32'h5555_6666, 4'hF, 0);
        join
        while (bvalid !== 1'b1) @(negedge aclk);
        // Offer a second write while the first response is still pending
        awaddr = A_ACT_MODE;  awvalid = 1'b1;
        wdata  = 32'h0000_00A5; wstrb = 4'hF; wvalid = 1'b1;
        recv_b(OKAY, 8);
        // recv_b has accepted the response; the second write now proceeds
        while (!(awready === 1'b1 && wready === 1'b1)) @(negedge aclk);
        @(negedge aclk);
        awvalid = 1'b0;
        wvalid  = 1'b0;
        recv_b(OKAY, 3);
        axi_read(A_DATA_IN,  32'h5555_6666, OKAY);
        axi_read(A_ACT_MODE, 32'h0000_00A5, OKAY);
        end_test;

        //---------------------------------------------------------------------
        start_test("7. Read response backpressure");
        send_ar(A_DATA_IN);
        // Offer a second read while the first data is still pending
        araddr  = A_ACT_MODE;
        arvalid = 1'b1;
        recv_r(32'h5555_6666, OKAY, 8);
        while (arready !== 1'b1) @(negedge aclk);
        @(negedge aclk);
        arvalid = 1'b0;
        recv_r(32'h0000_00A5, OKAY, 3);
        end_test;

        //---------------------------------------------------------------------
        start_test("8. Invalid address access");
        axi_write(8'h1C, 32'hFFFF_FFFF, 4'hF, SLVERR);
        axi_write(8'h20, 32'hFFFF_FFFF, 4'hF, SLVERR);
        axi_write(8'h88, 32'hFFFF_FFFF, 4'hF, SLVERR);   // aliases 0x08 if decode is partial
        axi_write(8'hFC, 32'hFFFF_FFFF, 4'hF, SLVERR);
        axi_read (8'h1C, 32'h0000_0000, SLVERR);
        axi_read (8'h20, 32'h0000_0000, SLVERR);
        axi_read (8'h88, 32'h0000_0000, SLVERR);
        axi_read (8'hFC, 32'h0000_0000, SLVERR);
        axi_read (A_CTRL,       32'h0000_0000, OKAY);
        axi_read (A_DATA_IN,    32'h5555_6666, OKAY);
        axi_read (A_TROJAN_CFG, 32'h0000_0000, OKAY);
        axi_read (A_ACT_MODE,   32'h0000_00A5, OKAY);
        end_test;

        //---------------------------------------------------------------------
        start_test("9. Read-only register write behavior");
        axi_write(A_STATUS,     32'hFFFF_FFFF, 4'hF, SLVERR);
        axi_write(A_DATA_OUT,   32'hFFFF_FFFF, 4'hF, SLVERR);
        axi_write(A_FIFO_LEVEL, 32'hFFFF_FFFF, 4'hF, SLVERR);
        clear_fifo;
        axi_read (A_STATUS,     32'h0000_0004, OKAY);
        axi_read (A_FIFO_LEVEL, 32'h0000_0000, OKAY);
        axi_read (A_DATA_OUT,   32'h0000_0000, SLVERR);   // empty FIFO
        clear_fifo;
        end_test;

        //---------------------------------------------------------------------
        start_test("10. Trojan configuration register access");
        axi_write(A_TROJAN_CFG, 32'hCAFE_F00D, 4'hF, OKAY);
        axi_read (A_TROJAN_CFG, 32'hCAFE_F00D, OKAY);
        check_eq(trojan_cfg, 32'hCAFE_F00D, "trojan_cfg output port");
        axi_write(A_TROJAN_CFG, 32'h1234_5678, 4'b0101, OKAY);
        axi_read (A_TROJAN_CFG, 32'hCA34_F078, OKAY);
        end_test;

        //---------------------------------------------------------------------
        start_test("11. Activation mode register access");
        axi_write(A_ACT_MODE, 32'h0000_0003, 4'hF, OKAY);
        axi_read (A_ACT_MODE, 32'h0000_0003, OKAY);
        check_eq(act_mode, 32'h0000_0003, "act_mode output port");
        axi_write(A_ACT_MODE, 32'hABCD_0000, 4'b1100, OKAY);
        axi_read (A_ACT_MODE, 32'hABCD_0003, OKAY);
        axi_read (A_TROJAN_CFG, 32'hCA34_F078, OKAY);
        end_test;

        //---------------------------------------------------------------------
        start_test("12. Back-to-back transactions");
        clear_fifo;                          // room for the 16 pushes below
        for (i = 0; i < 16; i = i + 1) begin
            axi_write(A_DATA_IN,    32'h1000_0000 + i, 4'hF, OKAY);
            axi_write(A_TROJAN_CFG, 32'h2000_0000 + i, 4'hF, OKAY);
            axi_read (A_DATA_IN,    32'h1000_0000 + i, OKAY);
            axi_read (A_TROJAN_CFG, 32'h2000_0000 + i, OKAY);
        end
        clear_fifo;
        // READY permanently high on the response side
        bready = 1'b1;
        for (i = 0; i < 8; i = i + 1) begin
            fork
                send_aw(A_DATA_IN, 0);
                send_w(32'h3000_0000 + i, 4'hF, 0);
            join
        end
        while (b_count != aw_count) @(negedge aclk);
        bready = 1'b0;
        axi_read(A_DATA_IN, 32'h3000_0007, OKAY);
        rready = 1'b1;
        for (i = 0; i < 8; i = i + 1) begin
            send_ar(A_DATA_IN);
            check(rvalid === 1'b1,          "back-to-back RVALID");
            check_eq(rdata, 32'h3000_0007,  "back-to-back RDATA");
        end
        while (r_count != ar_count) @(negedge aclk);
        rready = 1'b0;
        end_test;

        //---------------------------------------------------------------------
        start_test("13. Independent read and write transactions");
        // Concurrent, different registers
        fork
            axi_write(A_ACT_MODE, 32'h0000_0055, 4'hF, OKAY);
            axi_read (A_TROJAN_CFG, 32'h2000_000F, OKAY);
        join
        axi_read(A_ACT_MODE, 32'h0000_0055, OKAY);
        // A stalled write response must not block reads
        fork
            send_aw(A_DATA_IN, 0);
            send_w(32'h7777_7777, 4'hF, 0);
        join
        while (bvalid !== 1'b1) @(negedge aclk);
        axi_read(A_DATA_IN, 32'h7777_7777, OKAY);
        axi_read(A_ACT_MODE, 32'h0000_0055, OKAY);
        check(bvalid === 1'b1, "write response still pending");
        recv_b(OKAY, 0);
        // A stalled read response must not block writes, and keeps old data
        send_ar(A_DATA_IN);
        axi_write(A_DATA_IN, 32'h8888_8888, 4'hF, OKAY);
        check(rvalid === 1'b1, "read data still pending");
        recv_r(32'h7777_7777, OKAY, 0);
        axi_read(A_DATA_IN, 32'h8888_8888, OKAY);
        end_test;

        //---------------------------------------------------------------------
        start_test("14. Asynchronous reset during pending responses");
        axi_write(A_CTRL, 32'h0000_0001, 4'hF, OKAY);
        send_ar(A_DATA_IN);
        fork
            send_aw(A_DATA_IN, 0);
            send_w(32'h1234_1234, 4'hF, 0);
        join
        while (bvalid !== 1'b1) @(negedge aclk);
        check(rvalid === 1'b1, "read pending before reset");
        #2 aresetn = 1'b0;                  // between clock edges
        #1;
        check(bvalid === 1'b0, "BVALID cleared without a clock edge");
        check(rvalid === 1'b0, "RVALID cleared without a clock edge");
        check(ctrl_enable === 1'b0 && data_in === 32'h0 &&
              trojan_cfg === 32'h0 && act_mode === 32'h0,
              "registers cleared without a clock edge");
        check(dut.fifo_level === 5'd0 && dut.fifo_empty === 1'b1,
              "FIFO emptied without a clock edge");
        apply_reset;
        check_reset_values;
        // Reset after only the address phase must discard that address
        send_aw(A_ACT_MODE, 0);
        apply_reset;
        send_w(32'h0000_0099, 4'hF, 0);
        repeat (4) @(negedge aclk);
        check(bvalid === 1'b0, "stale address discarded by reset");
        send_aw(A_DATA_IN, 0);
        recv_b(OKAY, 0);
        axi_read(A_DATA_IN,  32'h0000_0099, OKAY);
        axi_read(A_ACT_MODE, 32'h0000_0000, OKAY);
        end_test;

        //=====================================================================
        // FIFO integration
        //=====================================================================
        apply_reset;

        //---------------------------------------------------------------------
        start_test("15. Write bytes to DATA_IN");
        check_status(32'h0000_0004);
        axi_write(A_DATA_IN, 32'hFFFF_FF11, 4'hF, OKAY);   // only [7:0] stored
        axi_write(A_DATA_IN, 32'h0000_0022, 4'b0001, OKAY);
        push_byte(8'h33, OKAY);
        check_level(3);
        check_status(32'h0000_0000);
        // WSTRB[0] = 0 must not push
        axi_write(A_DATA_IN, 32'hAABB_CC99, 4'b1110, OKAY);
        axi_write(A_DATA_IN, 32'h0000_0099, 4'b0000, OKAY);
        check_level(3);
        end_test;

        //---------------------------------------------------------------------
        start_test("16. Read bytes from DATA_OUT");
        pop_byte(8'h11, OKAY);
        pop_byte(8'h22, OKAY);
        pop_byte(8'h33, OKAY);
        check_level(0);
        end_test;

        //---------------------------------------------------------------------
        start_test("17. FIFO data ordering");
        for (i = 0; i < 10; i = i + 1) push_byte(8'hA0 + i, OKAY);
        for (i = 0; i < 6;  i = i + 1) pop_byte(8'hA0 + i, OKAY);
        for (i = 10; i < 20; i = i + 1) push_byte(8'hA0 + i, OKAY);  // wraps
        for (i = 6; i < 20; i = i + 1) pop_byte(8'hA0 + i, OKAY);
        check_level(0);
        end_test;

        //---------------------------------------------------------------------
        start_test("18. Fill all 16 entries");
        clear_fifo;
        for (i = 0; i < 16; i = i + 1) push_byte(8'h40 + i, OKAY);
        check_level(16);
        end_test;

        //---------------------------------------------------------------------
        start_test("19. FIFO_FULL flag");
        check_status(32'h0000_0002);
        end_test;

        //---------------------------------------------------------------------
        start_test("20. Write while full");
        push_byte(8'hEE, SLVERR);
        axi_read(A_DATA_IN, 32'h0000_004F, OKAY);          // register unchanged
        check_level(16);
        axi_write(A_DATA_IN, 32'h0000_0077, 4'b0000, OKAY);  // no push, no error
        check_level(16);
        end_test;

        //---------------------------------------------------------------------
        start_test("21. Overflow sticky flag");
        check_status(32'h0000_000A);
        check_status(32'h0000_000A);                       // stays set
        end_test;

        //---------------------------------------------------------------------
        start_test("22. Drain all 16 entries");
        for (i = 0; i < 16; i = i + 1) pop_byte(8'h40 + i, OKAY);
        check_level(0);
        end_test;

        //---------------------------------------------------------------------
        start_test("23. FIFO_EMPTY flag");
        check_status(32'h0000_000C);                       // empty + overflow
        clear_fifo;
        check_status(32'h0000_0004);
        end_test;

        //---------------------------------------------------------------------
        start_test("24. Read while empty");
        pop_byte(8'h00, SLVERR);
        check_level(0);
        end_test;

        //---------------------------------------------------------------------
        start_test("25. Underflow sticky flag");
        check_status(32'h0000_0014);
        push_byte(8'h5C, OKAY);
        check_status(32'h0000_0010);                       // stays set
        pop_byte(8'h5C, OKAY);
        clear_fifo;
        check_status(32'h0000_0004);
        end_test;

        //---------------------------------------------------------------------
        start_test("26. FIFO_LEVEL after every push and pop");
        for (i = 0; i < 16; i = i + 1) begin
            push_byte(i, OKAY);
            check_level(i + 1);
        end
        for (i = 0; i < 16; i = i + 1) begin
            pop_byte(i, OKAY);
            check_level(15 - i);
        end
        end_test;

        //---------------------------------------------------------------------
        start_test("27. Clear the FIFO using CTRL");
        axi_write(A_CTRL, 32'h0000_0001, 4'hF, OKAY);
        for (i = 0; i < 16; i = i + 1) push_byte(8'h80 + i, OKAY);
        push_byte(8'hEE, SLVERR);
        axi_write(A_CTRL, 32'h0000_0003, 4'b1110, OKAY);   // byte 0 disabled
        check_level(16);
        clear_cycles = 0;
        axi_write(A_CTRL, 32'h0000_0003, 4'hF, OKAY);
        check_level(0);
        check_status(32'h0000_0004);
        axi_read(A_CTRL, 32'h0000_0001, OKAY);
        check_eq(clear_cycles, 1, "one FIFO clear pulse");
        push_byte(8'hD1, OKAY);
        pop_byte(8'hD1, OKAY);
        end_test;

        //---------------------------------------------------------------------
        start_test("28. Stalled R channel pops only once");
        clear_fifo;
        push_byte(8'h11, OKAY);
        push_byte(8'h22, OKAY);
        push_byte(8'h33, OKAY);
        fifo_pops = 0;
        send_ar(A_DATA_OUT);
        repeat (10) begin
            check(dut.fifo_level === 5'd3, "no pop before RREADY");
            @(negedge aclk);
        end
        push_byte(8'h44, OKAY);              // push while the read is stalled
        recv_r(32'h0000_0011, OKAY, 10);
        check_eq(fifo_pops, 1, "exactly one pop");
        check_level(3);
        // ARVALID waiting behind another read must not pop either
        send_ar(A_FIFO_LEVEL);
        araddr  = A_DATA_OUT;
        arvalid = 1'b1;
        repeat (6) @(negedge aclk);
        check(dut.fifo_level === 5'd3, "ARVALID alone does not pop");
        recv_r(32'h0000_0003, OKAY, 0);
        while (arready !== 1'b1) @(negedge aclk);
        @(negedge aclk);
        arvalid = 1'b0;
        recv_r(32'h0000_0022, OKAY, 4);
        check_level(2);
        // FIFO clear while a read is stalled cancels its pop
        send_ar(A_DATA_OUT);
        clear_fifo;
        push_byte(8'h99, OKAY);
        recv_r(32'h0000_0033, OKAY, 3);      // data captured before the clear
        check_level(1);
        pop_byte(8'h99, OKAY);
        // A read that found the FIFO empty never pops later data
        send_ar(A_DATA_OUT);
        push_byte(8'h66, OKAY);
        recv_r(32'h0000_0000, SLVERR, 3);
        check_level(1);
        pop_byte(8'h66, OKAY);
        // Full FIFO, read stalled: nothing has been freed yet
        clear_fifo;
        for (i = 0; i < 16; i = i + 1) push_byte(i, OKAY);
        send_ar(A_DATA_OUT);
        push_byte(8'hEE, SLVERR);
        recv_r(32'h0000_0000, OKAY, 2);
        check_level(15);
        end_test;

        //---------------------------------------------------------------------
        start_test("29. Stalled B channel does not duplicate writes");
        clear_fifo;
        fifo_pushes = 0;
        fork
            send_aw(A_DATA_IN, 0);
            send_w(32'h0000_00B1, 4'hF, 0);
        join
        recv_b(OKAY, 12);
        check_eq(fifo_pushes, 1, "exactly one push");
        check_level(1);
        // Second write waiting while the first response is stalled
        fork
            send_aw(A_DATA_IN, 0);
            send_w(32'h0000_00B2, 4'hF, 0);
        join
        while (bvalid !== 1'b1) @(negedge aclk);
        awaddr = A_DATA_IN;  awvalid = 1'b1;
        wdata  = 32'h0000_00B3; wstrb = 4'hF; wvalid = 1'b1;
        recv_b(OKAY, 8);
        while (!(awready === 1'b1 && wready === 1'b1)) @(negedge aclk);
        @(negedge aclk);
        awvalid = 1'b0;
        wvalid  = 1'b0;
        recv_b(OKAY, 5);
        check_eq(fifo_pushes, 3, "one push per write");
        check_level(3);
        pop_byte(8'hB1, OKAY);
        pop_byte(8'hB2, OKAY);
        pop_byte(8'hB3, OKAY);
        end_test;

        //---------------------------------------------------------------------
        start_test("30. Simultaneous read and write activity");
        // Push and pop on the same clock edge, partly filled FIFO
        clear_fifo;
        push_byte(8'h01, OKAY);
        push_byte(8'h02, OKAY);
        send_ar(A_DATA_OUT);
        fork
            send_aw(A_DATA_IN, 0);
            send_w(32'h0000_0003, 4'hF, 0);
        join
        check_eq(rdata, 32'h0000_0001, "head before simultaneous push/pop");
        rready = 1'b1;
        #1 check(dut.fifo_push === 1'b1 && dut.fifo_pop === 1'b1,
                 "push and pop in the same clock");
        @(negedge aclk);
        rready = 1'b0;
        recv_b(OKAY, 0);
        check_level(2);
        pop_byte(8'h02, OKAY);
        pop_byte(8'h03, OKAY);
        // Same on a full FIFO: the pop makes room for the push
        for (i = 0; i < 16; i = i + 1) push_byte(8'h10 + i, OKAY);
        send_ar(A_DATA_OUT);
        fork
            send_aw(A_DATA_IN, 0);
            send_w(32'h0000_00F0, 4'hF, 0);
        join
        check_eq(rdata, 32'h0000_0010, "head of full FIFO");
        rready = 1'b1;
        #1 check(dut.fifo_full === 1'b1 && dut.fifo_push === 1'b1 &&
                 dut.fifo_pop === 1'b1, "push and pop while full");
        @(negedge aclk);
        rready = 1'b0;
        recv_b(OKAY, 0);
        check_level(16);
        check_status(32'h0000_0002);         // no overflow
        for (i = 1; i < 16; i = i + 1) pop_byte(8'h10 + i, OKAY);
        pop_byte(8'hF0, OKAY);
        // Independent writer and reader streams with varying gaps
        for (i = 0; i < 4; i = i + 1) push_byte(8'h60 + i, OKAY);
        fork
            begin
                for (j = 4; j < 16; j = j + 1) begin
                    fork
                        send_aw(A_DATA_IN, j % 3);
                        send_w(32'h0000_0060 + j, 4'hF, (j * 2) % 5);
                    join
                    recv_b(OKAY, j % 4);
                end
            end
            begin
                for (k = 0; k < 16; k = k + 1) begin
                    while (dut.fifo_empty !== 1'b0) @(negedge aclk);
                    send_ar(A_DATA_OUT);
                    recv_r(32'h0000_0060 + k, OKAY, k % 3);
                end
            end
        join
        check_level(0);
        check_status(32'h0000_0004);
        end_test;

        //---------------------------------------------------------------------
        start_test("31. BUSY, CONFIG_VALID and counters clear");
        apply_reset;
        send_aw(A_DATA_IN, 0);               // write half done
        check_status(32'h0000_0005);         // BUSY + EMPTY
        send_w(32'h0000_0042, 4'hF, 0);
        while (bvalid !== 1'b1) @(negedge aclk);
        check_status(32'h0000_0001);         // BUSY until B is accepted
        recv_b(OKAY, 0);
        check_status(32'h0000_0000);
        axi_write(A_TROJAN_CFG, 32'h0000_0000, 4'b0000, OKAY);
        axi_write(A_ACT_MODE,   32'h0000_0001, 4'hF, OKAY);
        check_status(32'h0000_0000);         // only one register written
        axi_write(A_TROJAN_CFG, 32'h0000_0001, 4'hF, OKAY);
        check_status(32'h0000_0020);
        clear_fifo;
        check_status(32'h0000_0024);         // FIFO clear keeps CONFIG_VALID
        push_byte(8'h21, OKAY);
        cnt_clear_cycles = 0;
        clear_cycles = 0;
        axi_write(A_CTRL, 32'h0000_0004, 4'hF, OKAY);
        check_level(1);                      // counters clear leaves the FIFO
        check_eq(cnt_clear_cycles, 1, "one counters clear pulse");
        check_eq(clear_cycles, 0, "no FIFO clear pulse");
        axi_read(A_CTRL, 32'h0000_0000, OKAY);
        apply_reset;
        check_status(32'h0000_0004);
        end_test;

        //---------------------------------------------------------------------
        start_test("32. Same-clock corner cases");
        // DATA_OUT read accepted on the clock that pushes into an empty FIFO
        fork
            send_aw(A_DATA_IN, 0);
            send_w(32'h0000_0071, 4'hF, 0);
        join
        send_ar(A_DATA_OUT);
        recv_r(32'h0000_0000, SLVERR, 0);
        recv_b(OKAY, 0);
        check_level(1);
        check_status(32'h0000_0010);
        // DATA_OUT read accepted on the clock that clears the FIFO
        fork
            send_aw(A_CTRL, 0);
            send_w(32'h0000_0002, 4'hF, 0);
        join
        send_ar(A_DATA_OUT);
        recv_r(32'h0000_0071, OKAY, 2);
        recv_b(OKAY, 0);
        check_level(0);
        check_status(32'h0000_0004);
        end_test;

        //---------------------------------------------------------------------
        $display("==============================================");
        $display(" Checks run : %0d", checks);
        $display(" Errors     : %0d", errors);
        if (errors == 0)
            $display("RESULT: ALL TESTS PASSED");
        else
            $display("RESULT: SIMULATION FAILED");
        $display("==============================================");
        sim_done = 1'b1;
        $finish;
    end

endmodule
