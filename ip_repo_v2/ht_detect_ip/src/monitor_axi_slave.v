//-----------------------------------------------------------------------------
// Module      : monitor_axi_slave
// Description : AXI4-Lite slave for the ring oscillator sensors and the
//               Trojan status. Register map: docs/Sensor_Architecture.md.
//               A published sample is held until software writes 1 to
//               SAMPLE_READY, so a read-out never mixes two scans.
//-----------------------------------------------------------------------------
`timescale 1ns / 1ps
`default_nettype none

module monitor_axi_slave #(
    parameter ADDR_WIDTH      = 12,
    parameter WINDOW_LOG2_MIN = 10,
    parameter WINDOW_LOG2_DEF = 16,
    parameter RO_STAGES       = 7
) (
    input  wire                  s_axi_aclk,
    input  wire                  s_axi_aresetn,

    input  wire [ADDR_WIDTH-1:0] s_axi_awaddr,
    input  wire [2:0]            s_axi_awprot,
    input  wire                  s_axi_awvalid,
    output wire                  s_axi_awready,
    input  wire [31:0]           s_axi_wdata,
    input  wire [3:0]            s_axi_wstrb,
    input  wire                  s_axi_wvalid,
    output wire                  s_axi_wready,
    output reg  [1:0]            s_axi_bresp,
    output reg                   s_axi_bvalid,
    input  wire                  s_axi_bready,
    input  wire [ADDR_WIDTH-1:0] s_axi_araddr,
    input  wire [2:0]            s_axi_arprot,
    input  wire                  s_axi_arvalid,
    output wire                  s_axi_arready,
    output reg  [31:0]           s_axi_rdata,
    output reg  [1:0]            s_axi_rresp,
    output reg                   s_axi_rvalid,
    input  wire                  s_axi_rready,

    input  wire [63:0]           trojan_status
);

    localparam OKAY = 2'b00, SLVERR = 2'b10;
    localparam [31:0] MON_ID = 32'h4D4F4E02;

    // word indices
    localparam [ADDR_WIDTH-3:0] R_ID = 0, R_CTRL = 1, R_STAT = 2, R_WIN = 3,
        R_SEQ = 4, R_FLAGS = 5, R_NSENS = 6, R_RO0 = 8, R_RO7 = 15,
        R_TSTAT = 16, R_TEVT = 17;

    reg ready_en;
    reg                  aw_held, w_held;
    reg [ADDR_WIDTH-1:0] awaddr_q;
    reg [31:0]           wdata_q;
    reg [3:0]            wstrb_q;

    assign s_axi_awready = ready_en & ~aw_held & ~s_axi_bvalid;
    assign s_axi_wready  = ready_en & ~w_held  & ~s_axi_bvalid;
    assign s_axi_arready = ready_en & ~s_axi_rvalid;

    wire commit = aw_held & w_held;
    wire [ADDR_WIDTH-3:0] widx = awaddr_q[ADDR_WIDTH-1:2];
    wire [ADDR_WIDTH-3:0] ridx = s_axi_araddr[ADDR_WIDTH-1:2];

    //-------------------------------------------------------------------------
    // Registers
    //-------------------------------------------------------------------------
    reg        continuous, single_req;
    reg        sample_ready, overrun, fault;
    reg [4:0]  window_log2;
    reg [31:0] seq_count, sample_seq, sample_flags;
    reg [191:0] held_counts;

    wire         scan_busy, scan_done;
    wire [191:0] scan_counts;
    wire [7:0]   scan_ovf;
    wire         scan_start = (continuous | single_req) & ~scan_busy & ~scan_done;

    wire wr_window_ok = (wdata_q >= WINDOW_LOG2_MIN) && (wdata_q <= 32'd20) && !scan_busy;

    wire wr_ctrl = commit && widx == R_CTRL && wstrb_q[0];
    wire wr_stat = commit && widx == R_STAT && wstrb_q[0];
    wire wr_win  = commit && widx == R_WIN  && wstrb_q[0];
    wire wr_bad  = !(widx == R_CTRL || widx == R_STAT || widx == R_WIN) ||
                   (widx == R_WIN && !wr_window_ok);

    ro_scan_ctrl #(.STAGES(RO_STAGES)) u_scan (
        .clk         (s_axi_aclk),
        .rst_n       (s_axi_aresetn),
        .start       (scan_start),
        .window_log2 (window_log2),
        .busy        (scan_busy),
        .done        (scan_done),
        .counts      (scan_counts),
        .overflows   (scan_ovf)
    );

    // Trojan activity observed over one scan
    wire [3:0]  pay_now = trojan_status[15:12];
    wire [11:0] st_now  = trojan_status[11:0];
    reg  [3:0]  on_any, on_all, pay_start;
    reg  [11:0] st_start;
    reg         off_seen, changed;

    always @(posedge s_axi_aclk or negedge s_axi_aresetn) begin
        if (!s_axi_aresetn) begin
            on_any <= 4'd0; on_all <= 4'd0; pay_start <= 4'd0; st_start <= 12'd0;
            off_seen <= 1'b0; changed <= 1'b0;
        end else if (scan_start) begin
            on_any    <= pay_now;
            on_all    <= pay_now;
            pay_start <= pay_now;
            st_start  <= st_now;
            off_seen  <= (pay_now == 4'd0);
            changed   <= 1'b0;
        end else if (scan_busy) begin
            on_any  <= on_any | pay_now;
            on_all  <= on_all & pay_now;
            if (pay_now == 4'd0) off_seen <= 1'b1;
            if (pay_now != pay_start || st_now != st_start) changed <= 1'b1;
        end
    end

    integer k;
    reg any_zero;
    always @* begin
        any_zero = 1'b0;
        for (k = 0; k < 8; k = k + 1)
            if (scan_counts[24*k +: 24] == 24'd0) any_zero = 1'b1;
    end

    wire [31:0] flags_now = {12'd0, trojan_status[23:20], on_all, on_any,
                             3'd0, |scan_ovf, any_zero, changed, off_seen, |on_any};

    always @(posedge s_axi_aclk or negedge s_axi_aresetn) begin
        if (!s_axi_aresetn) begin
            continuous   <= 1'b0;
            single_req   <= 1'b0;
            sample_ready <= 1'b0;
            overrun      <= 1'b0;
            fault        <= 1'b0;
            window_log2  <= WINDOW_LOG2_DEF[4:0];
            seq_count    <= 32'd0;
            sample_seq   <= 32'd0;
            sample_flags <= 32'd0;
            held_counts  <= 192'd0;
        end else begin
            if (scan_start) single_req <= 1'b0;

            if (wr_ctrl) begin
                continuous <= wdata_q[1];
                if (wdata_q[0]) single_req <= 1'b1;
            end
            if (wr_stat) begin
                if (wdata_q[1]) sample_ready <= 1'b0;
                if (wdata_q[2]) overrun      <= 1'b0;
                if (wdata_q[5]) fault        <= 1'b0;
            end
            if (wr_win && wr_window_ok)
                window_log2 <= wdata_q[4:0];

            if (scan_done) seq_count <= seq_count + 32'd1;
            if (scan_done && !sample_ready) begin
                sample_ready <= 1'b1;
                sample_seq   <= seq_count + 32'd1;
                sample_flags <= flags_now;
                held_counts  <= scan_counts;
                if (any_zero || |scan_ovf) fault <= 1'b1;
            end
            if (scan_done && sample_ready)
                overrun <= 1'b1;

            if (wr_ctrl && wdata_q[2]) begin      // clear counters
                seq_count <= 32'd0;
                overrun   <= 1'b0;
                fault     <= 1'b0;
            end
        end
    end

    //-------------------------------------------------------------------------
    // AXI write and read channels
    //-------------------------------------------------------------------------
    reg [31:0] rd_data;
    reg        rd_err;

    always @* begin
        rd_err  = 1'b0;
        rd_data = 32'd0;
        if (ridx >= R_RO0 && ridx <= R_RO7)
            rd_data = {8'd0, held_counts[24*(ridx[2:0]) +: 24]};
        else case (ridx)
            R_ID:    rd_data = MON_ID;
            R_CTRL:  rd_data = {30'd0, continuous, 1'b0};
            R_STAT:  rd_data = {26'd0, fault, 2'd0, overrun, sample_ready,
                                scan_busy | single_req};
            R_WIN:   rd_data = {27'd0, window_log2};
            R_SEQ:   rd_data = sample_seq;
            R_FLAGS: rd_data = sample_flags;
            R_NSENS: rd_data = 32'd8;
            R_TSTAT: rd_data = trojan_status[31:0];
            R_TEVT:  rd_data = trojan_status[63:32];
            default: rd_err  = 1'b1;
        endcase
    end

    always @(posedge s_axi_aclk or negedge s_axi_aresetn) begin
        if (!s_axi_aresetn) begin
            ready_en <= 1'b0;
            aw_held <= 1'b0; w_held <= 1'b0;
            awaddr_q <= {ADDR_WIDTH{1'b0}}; wdata_q <= 32'd0; wstrb_q <= 4'd0;
            s_axi_bvalid <= 1'b0; s_axi_bresp <= OKAY;
            s_axi_rvalid <= 1'b0; s_axi_rresp <= OKAY; s_axi_rdata <= 32'd0;
        end else begin
            ready_en <= 1'b1;
            if (s_axi_awvalid && s_axi_awready) begin
                aw_held <= 1'b1; awaddr_q <= s_axi_awaddr;
            end
            if (s_axi_wvalid && s_axi_wready) begin
                w_held <= 1'b1; wdata_q <= s_axi_wdata; wstrb_q <= s_axi_wstrb;
            end
            if (commit) begin
                aw_held <= 1'b0; w_held <= 1'b0;
                s_axi_bvalid <= 1'b1;
                s_axi_bresp  <= wr_bad ? SLVERR : OKAY;
            end else if (s_axi_bvalid && s_axi_bready)
                s_axi_bvalid <= 1'b0;

            if (s_axi_arvalid && s_axi_arready) begin
                s_axi_rvalid <= 1'b1;
                s_axi_rdata  <= rd_data;
                s_axi_rresp  <= rd_err ? SLVERR : OKAY;
            end else if (s_axi_rvalid && s_axi_rready)
                s_axi_rvalid <= 1'b0;
        end
    end

endmodule

`default_nettype wire
