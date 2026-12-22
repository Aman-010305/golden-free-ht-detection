
`timescale 1ns / 1ps

module tb_live_replay;
    localparam integer MAXN = 60000;  // largest run shown (live_to_sim.py thins longer runs)
    localparam integer TICK = 1000;   // ns of simulation per board sample
    reg [31:0] nmem [0:1];            // [0] number of samples, [1] GMM threshold x10 (signed)
    integer    N;
    localparam [15:0] KEY = 16'h7A5C;
    localparam A_CTRL = 8'h00, A_DIN = 8'h08, A_DOUT = 8'h0C, A_CFG = 8'h14, A_MODE = 8'h18;

    // ---------------- board record memories ----------------
    reg [63:0]       stim [0:MAXN-1];   // fields, see live_to_sim.py
    reg [8*24-1:0]   dtxt [0:MAXN-1];   // detection text
    reg [8*24-1:0]   ctxt [0:MAXN-1];   // commanded text

    // ---------------- signals shown in the waveform ----------------
    integer          board_sample;
    reg  [3:0]       board_cmd_mask;
    reg              board_cmd_natural;
    reg  [3:0]       board_armed, board_payload, board_found;
    reg              board_raw_anomaly, board_alarm_3of5, board_alarm_slow, board_fifo_alarm;
    reg signed [31:0] board_gmm_score_x10;
    reg  [31:0]      board_sample_no;           // shown in the waveform (copy of the loop counter)
    reg signed [31:0] gmm_score_view_x10;       // score clipped to -60.0 so the clean band stays readable
    reg signed [31:0] gmm_threshold_x10;        // alarm threshold of the GMM (from the trained model)
    reg              gmm_below_threshold;       // raw GMM decision for this sample
    reg  [8*24-1:0]  board_detected_text, board_commanded_text;
    reg              board_trojan_detected;
    reg              board_armed_match;
    integer          mismatches;

    // ---------------- DUT ----------------
    reg         aclk, aresetn, done;
    reg  [7:0]  awaddr, araddr;
    reg  [31:0] wdata;
    reg         awvalid, wvalid, bready, arvalid, rready;
    wire        awready, wready, bvalid, arready, rvalid;
    wire [31:0] rdata;
    wire [63:0] tstat;
    wire [2:0]  sim_t1_state = tstat[2:0], sim_t2_state = tstat[5:3],
                sim_t3_state = tstat[8:6], sim_t4_state = tstat[11:9];
    wire [3:0]  sim_payload_on = tstat[15:12];
    wire [3:0]  sim_armed      = tstat[23:20];

`ifdef GOLDEN
    localparam integer TROJ = 0;      // golden chip: no Trojan logic at all
`else
    localparam integer TROJ = 1;
`endif
    axi4_lite_slave #(.TROJAN_INCLUDE (TROJ), .TROJAN_FORCE_EN (1), .T1_GROUP_FF (16), .T3_NUM_BRAM (4), .T2_BIT_LOG2_MIN (4)) dut (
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
        rready = 1; @(negedge aclk); rready = 0;
    end endtask
    task push; input [7:0] b; begin wr(A_DIN, {24'b0, b}); end endtask

    // same register sequence as the interactive firmware (sw/ps_collect.c, im_apply + natural_trigger)
    task apply; input [3:0] m; input natural; integer k; begin
        wr(A_CFG, 32'h0);
        wr(A_MODE, natural ? (32'h2 | (32'd30 << 8)) : (32'h3 | (32'd30 << 8)));
        if (m != 4'd0) wr(A_CFG, {KEY, m, 4'b0011, 7'b0000000, 1'b1});
        if (m != 4'd0) begin
            wr(A_CTRL, 32'h2);
            if (natural) begin
                if (m[0]) begin push(8'hDE); push(8'hAD); end
                if (m[1]) for (k = 0; k < 32; k = k + 1) begin push(k + 1); rd(A_DOUT); end
                if (m[3]) begin
                    for (k = 0; k < 8; k = k + 1) push(8'h10);
                    push(8'h5A);
                    for (k = 0; k < 4; k = k + 1) push(8'h20 + k);
                end
            end else if (m[3]) begin
                for (k = 0; k < 5; k = k + 1) push(8'h30);        // forced T4 acts on the next pushes
            end
            wr(A_CTRL, 32'h2);
        end
    end endtask

    // ---------------- board record player ----------------
    initial begin : player
        $readmemh("live_n.mem", nmem);
        N = nmem[0];
        gmm_threshold_x10 = nmem[1];
        $readmemh("live_stim.mem", stim);
        $readmemh("live_det.mem", dtxt);
        $readmemh("live_cmd.mem", ctxt);
        mismatches = 0;
        board_armed_match = 1'b1;
        for (board_sample = 0; board_sample < N; board_sample = board_sample + 1) begin
            board_sample_no      = board_sample;
            board_gmm_score_x10  = stim[board_sample][63:32];
            gmm_score_view_x10   = (board_gmm_score_x10 < -600) ? -600 : board_gmm_score_x10;
            gmm_below_threshold  = (board_gmm_score_x10 < gmm_threshold_x10);
            board_cmd_mask       = stim[board_sample][3:0];
            board_cmd_natural    = stim[board_sample][4];
            board_armed          = stim[board_sample][8:5];
            board_payload        = stim[board_sample][12:9];
            board_raw_anomaly    = stim[board_sample][13];
            board_alarm_3of5     = stim[board_sample][14];
            board_alarm_slow     = stim[board_sample][15];
            board_fifo_alarm     = stim[board_sample][16];
            board_found          = stim[board_sample][20:17];
            board_detected_text  = dtxt[board_sample];
            board_commanded_text = ctxt[board_sample];
            board_trojan_detected = board_alarm_3of5 | board_fifo_alarm;
            #(TICK / 2);
            board_armed_match = (sim_armed === board_armed);
            if (!board_armed_match) mismatches = mismatches + 1;
            #(TICK - TICK / 2);
        end
        $display("LIVE,samples,%0d", N);
        $display("LIVE,armed_mask_mismatch_samples,%0d", mismatches);
        done = 1'b1;
        $finish;
    end

    // ---------------- stimulus driver: follows the commanded mask ----------------
    reg [3:0] applied_mask;
    reg       applied_nat;
    initial begin : driver
        awaddr = 0; wdata = 0; awvalid = 0; wvalid = 0; araddr = 0; arvalid = 0; bready = 0; rready = 0;
        applied_mask = 4'd0; applied_nat = 1'b0;
        aresetn = 1'b0;
        repeat (3) @(negedge aclk);
        aresetn = 1'b1;
        forever begin
            @(negedge aclk);
            if (board_cmd_mask !== applied_mask || (board_cmd_mask != 0 && board_cmd_natural !== applied_nat)) begin
                applied_mask = board_cmd_mask;
                applied_nat  = board_cmd_natural;
                $display("LIVE,apply,%0t,sample %0d,mask %0d,%0s", $time, board_sample, applied_mask, applied_nat ? "natural" : "forced");
                apply(applied_mask, applied_nat);
            end
        end
    end
endmodule


