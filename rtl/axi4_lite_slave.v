//-----------------------------------------------------------------------------
// Module      : axi4_lite_slave
// Description : 32-bit AXI4-Lite slave with one outstanding write and one
//               outstanding read. AW and W are accepted independently, in
//               either order. Registers live in register_bank. Writing
//               DATA_IN pushes a byte into a 16-entry FIFO; reading DATA_OUT
//               returns the oldest byte and pops it on the R handshake.
//               TROJAN_INCLUDE = 1 adds the research Trojans (see
//               docs/Trojan_Design.md); the default 0 leaves them out.
// Language    : Verilog-2001, synthesizable
//-----------------------------------------------------------------------------
`timescale 1ns / 1ps
`default_nettype none

module axi4_lite_slave #(
    parameter ADDR_WIDTH = 8,               // byte address width, minimum 5
    parameter TROJAN_INCLUDE  = 0,          // 1 = build the Trojan logic
    parameter TROJAN_FORCE_EN = 0,          // 1 = allow forced activation
    parameter T1_GROUP_FF     = 512,        // toggle banks: 8 groups of this
    parameter T3_NUM_BRAM     = 32,         // 4, 8, 16 or 32
    parameter T2_BIT_LOG2_MIN = 18,         // testbenches lower this
    parameter LIMIT_LOG2_DEFAULT = 28
) (
    input  wire                  s_axi_aclk,
    input  wire                  s_axi_aresetn,   // active-low asynchronous reset

    // Write address channel
    input  wire [ADDR_WIDTH-1:0] s_axi_awaddr,
    input  wire [2:0]            s_axi_awprot,    // accepted but not used
    input  wire                  s_axi_awvalid,
    output wire                  s_axi_awready,

    // Write data channel
    input  wire [31:0]           s_axi_wdata,
    input  wire [3:0]            s_axi_wstrb,
    input  wire                  s_axi_wvalid,
    output wire                  s_axi_wready,

    // Write response channel
    output reg  [1:0]            s_axi_bresp,
    output reg                   s_axi_bvalid,
    input  wire                  s_axi_bready,

    // Read address channel
    input  wire [ADDR_WIDTH-1:0] s_axi_araddr,
    input  wire [2:0]            s_axi_arprot,    // accepted but not used
    input  wire                  s_axi_arvalid,
    output wire                  s_axi_arready,

    // Read data channel
    output reg  [31:0]           s_axi_rdata,
    output reg  [1:0]            s_axi_rresp,
    output reg                   s_axi_rvalid,
    input  wire                  s_axi_rready,

    // Register values for later project phases
    output wire                  ctrl_enable,
    output wire                  ctrl_clear,      // FIFO clear pulse
    output wire                  ctrl_cnt_clear,  // counters clear pulse
    output wire [31:0]           data_in,
    output wire [31:0]           trojan_cfg,
    output wire [31:0]           act_mode,

    // Trojan status (layout in trojan_ctrl.v); all 0 when not included
    output wire [63:0]           trojan_status
);

    localparam RESP_OKAY   = 2'b00;
    localparam RESP_SLVERR = 2'b10;

    // Keeps every READY low during reset; goes high on the first clock after
    reg ready_en;

    always @(posedge s_axi_aclk or negedge s_axi_aresetn) begin
        if (!s_axi_aresetn)
            ready_en <= 1'b0;
        else
            ready_en <= 1'b1;
    end

    //-------------------------------------------------------------------------
    // Write path
    //-------------------------------------------------------------------------
    reg                  aw_held;     // address captured, waiting to commit
    reg                  w_held;      // data captured, waiting to commit
    reg [ADDR_WIDTH-1:0] awaddr_q;
    reg [31:0]           wdata_q;
    reg [3:0]            wstrb_q;

    // READY depends only on internal state, never on VALID
    assign s_axi_awready = ready_en & ~aw_held & ~s_axi_bvalid;
    assign s_axi_wready  = ready_en & ~w_held  & ~s_axi_bvalid;

    wire aw_handshake = s_axi_awvalid & s_axi_awready;
    wire w_handshake  = s_axi_wvalid  & s_axi_wready;

    // Both halves have arrived: perform the write and raise the response.
    // write_commit is high for exactly one clock per write transaction.
    wire write_commit = aw_held & w_held;
    wire wr_error;

    // FIFO control (see the FIFO section below)
    wire push_req;
    wire push_reject;

    always @(posedge s_axi_aclk or negedge s_axi_aresetn) begin
        if (!s_axi_aresetn) begin
            aw_held      <= 1'b0;
            w_held       <= 1'b0;
            awaddr_q     <= {ADDR_WIDTH{1'b0}};
            wdata_q      <= 32'h0000_0000;
            wstrb_q      <= 4'b0000;
            s_axi_bvalid <= 1'b0;
            s_axi_bresp  <= RESP_OKAY;
        end else begin
            if (aw_handshake) begin
                aw_held  <= 1'b1;
                awaddr_q <= s_axi_awaddr;
            end
            if (w_handshake) begin
                w_held  <= 1'b1;
                wdata_q <= s_axi_wdata;
                wstrb_q <= s_axi_wstrb;
            end

            if (write_commit) begin
                aw_held      <= 1'b0;
                w_held       <= 1'b0;
                s_axi_bvalid <= 1'b1;
                s_axi_bresp  <= (wr_error | push_reject) ? RESP_SLVERR : RESP_OKAY;
            end else if (s_axi_bvalid && s_axi_bready) begin
                s_axi_bvalid <= 1'b0;
            end
        end
    end

    //-------------------------------------------------------------------------
    // Read path
    //-------------------------------------------------------------------------
    wire [31:0] rd_data;
    wire        rd_error;
    wire        rd_is_data_out;
    wire        fifo_empty;

    assign s_axi_arready = ready_en & ~s_axi_rvalid;

    wire ar_handshake = s_axi_arvalid & s_axi_arready;
    wire r_handshake  = s_axi_rvalid  & s_axi_rready;

    // DATA_OUT read of an empty FIFO
    wire rd_empty_error = rd_is_data_out & fifo_empty;

    always @(posedge s_axi_aclk or negedge s_axi_aresetn) begin
        if (!s_axi_aresetn) begin
            s_axi_rvalid <= 1'b0;
            s_axi_rdata  <= 32'h0000_0000;
            s_axi_rresp  <= RESP_OKAY;
        end else if (ar_handshake) begin
            s_axi_rvalid <= 1'b1;
            s_axi_rdata  <= rd_data;
            s_axi_rresp  <= (rd_error | rd_empty_error) ? RESP_SLVERR : RESP_OKAY;
        end else if (r_handshake) begin
            s_axi_rvalid <= 1'b0;
        end
    end

    //-------------------------------------------------------------------------
    // FIFO
    //-------------------------------------------------------------------------
    wire       fifo_clear;
    wire       t4_flip;                      // Trojan T4; constant 0 if absent
    wire       fifo_full;
    wire [7:0] fifo_head;
    wire [4:0] fifo_level;

    // The byte returned by a DATA_OUT read stays in the FIFO until the R
    // handshake. pop_pending remembers that this read owes one pop. A FIFO
    // clear cancels it, so a byte pushed after the clear is never removed.
    reg pop_pending;

    wire fifo_pop = pop_pending & r_handshake;

    // A full FIFO can still take a byte if one is popped in the same clock
    assign push_reject = push_req & fifo_full & ~fifo_pop;
    wire   fifo_push   = push_req & ~push_reject;

    always @(posedge s_axi_aclk or negedge s_axi_aresetn) begin
        if (!s_axi_aresetn)
            pop_pending <= 1'b0;
        else if (fifo_clear)
            pop_pending <= 1'b0;
        else if (ar_handshake)
            pop_pending <= rd_is_data_out & ~fifo_empty;
        else if (r_handshake)
            pop_pending <= 1'b0;
    end

    // Sticky error flags, cleared by reset or FIFO clear
    reg overflow_flag;
    reg underflow_flag;

    always @(posedge s_axi_aclk or negedge s_axi_aresetn) begin
        if (!s_axi_aresetn) begin
            overflow_flag  <= 1'b0;
            underflow_flag <= 1'b0;
        end else if (fifo_clear) begin
            overflow_flag  <= 1'b0;
            underflow_flag <= 1'b0;
        end else begin
            if (push_reject)
                overflow_flag <= 1'b1;
            if (ar_handshake && rd_empty_error)
                underflow_flag <= 1'b1;
        end
    end

    sync_fifo #(
        .DATA_WIDTH (8),
        .ADDR_WIDTH (4)
    ) u_sync_fifo (
        .clk     (s_axi_aclk),
        .rst_n   (s_axi_aresetn),
        .clear   (fifo_clear),
        .wr_en   (fifo_push),
        .wr_data (wdata_q[7:0] ^ {7'b0000000, t4_flip}),
        .rd_en   (fifo_pop),
        .rd_data (fifo_head),
        .full    (fifo_full),
        .empty   (fifo_empty),
        .level   (fifo_level)
    );

    //-------------------------------------------------------------------------
    // Research Trojans (left out unless TROJAN_INCLUDE = 1)
    //-------------------------------------------------------------------------
    generate
        if (TROJAN_INCLUDE != 0) begin : g_trojan
            wire       t1_on, t2_on, t3_on;
            wire [1:0] t_int;
            wire       t1_probe, t2_probe, t3_probe;

            trojan_ctrl #(
                .FORCE_EN           (TROJAN_FORCE_EN),
                .LIMIT_LOG2_DEFAULT (LIMIT_LOG2_DEFAULT),
                .T2_BIT_LOG2_MIN    (T2_BIT_LOG2_MIN)
            ) u_ctrl (
                .clk       (s_axi_aclk),
                .rst_n     (s_axi_aresetn),
                .cfg       (trojan_cfg),
                .act_mode  (act_mode),
                .cnt_clear (ctrl_cnt_clear),
                .push      (fifo_push),
                .push_data (wdata_q[7:0]),
                .pop       (fifo_pop & ~fifo_empty & ~fifo_clear),
                .pop_data  (fifo_head),
                .overflow  (push_reject),
                .level     (fifo_level),
                .t1_on     (t1_on),
                .t2_on     (t2_on),
                .t3_on     (t3_on),
                .t4_flip   (t4_flip),
                .intensity (t_int),
                .status    (trojan_status)
            );

            trojan_toggle_bank #(.GROUP_FF (T1_GROUP_FF)) u_t1_bank (
                .clk (s_axi_aclk), .on (t1_on), .intensity (t_int), .probe (t1_probe));

            trojan_toggle_bank #(.GROUP_FF (T1_GROUP_FF)) u_t2_bank (
                .clk (s_axi_aclk), .on (t2_on), .intensity (t_int), .probe (t2_probe));

            trojan_bram_hammer #(.NUM_BRAM (T3_NUM_BRAM)) u_t3_hammer (
                .clk (s_axi_aclk), .on (t3_on), .intensity (t_int), .probe (t3_probe));
        end else begin : g_no_trojan
            assign t4_flip       = 1'b0;
            assign trojan_status = 64'd0;
        end
    endgenerate

    //-------------------------------------------------------------------------
    // Registers
    //-------------------------------------------------------------------------
    // STATUS bits: [0] BUSY, [1] FIFO_FULL, [2] FIFO_EMPTY, [3] OVERFLOW,
    //              [4] UNDERFLOW, [5] CONFIG_VALID
    wire busy = aw_held | w_held | s_axi_bvalid;   // write transaction in progress
    wire config_valid;

    wire [31:0] hw_status     = {26'b0, config_valid, underflow_flag, overflow_flag,
                                 fifo_empty, fifo_full, busy};
    wire [31:0] hw_data_out   = fifo_empty ? 32'h0000_0000 : {24'b0, fifo_head};
    wire [31:0] hw_fifo_level = {27'b0, fifo_level};

    register_bank #(
        .ADDR_WIDTH (ADDR_WIDTH)
    ) u_register_bank (
        .clk            (s_axi_aclk),
        .rst_n          (s_axi_aresetn),
        .wr_en          (write_commit),
        .wr_addr        (awaddr_q),
        .wr_data        (wdata_q),
        .wr_strb        (wstrb_q),
        .push_reject    (push_reject),
        .wr_error       (wr_error),
        .rd_addr        (s_axi_araddr),
        .rd_data        (rd_data),
        .rd_error       (rd_error),
        .rd_is_data_out (rd_is_data_out),
        .push_req       (push_req),
        .fifo_clear     (fifo_clear),
        .hw_status      (hw_status),
        .hw_data_out    (hw_data_out),
        .hw_fifo_level  (hw_fifo_level),
        .ctrl_enable    (ctrl_enable),
        .ctrl_clear     (ctrl_clear),
        .ctrl_cnt_clear (ctrl_cnt_clear),
        .data_in        (data_in),
        .trojan_cfg     (trojan_cfg),
        .act_mode       (act_mode),
        .config_valid   (config_valid)
    );

endmodule

`default_nettype wire
