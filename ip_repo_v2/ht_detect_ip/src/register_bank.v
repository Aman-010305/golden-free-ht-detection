//-----------------------------------------------------------------------------
// Module      : register_bank
// Description : 32-bit register file and address decode behind the AXI4-Lite
//               slave. STATUS, DATA_OUT and FIFO_LEVEL are read-only values
//               supplied through input ports. The FIFO itself is outside this
//               module; this module only decodes the requests for it.
// Language    : Verilog-2001, synthesizable
//-----------------------------------------------------------------------------
`timescale 1ns / 1ps
`default_nettype none

module register_bank #(
    parameter ADDR_WIDTH = 8                // byte address width, minimum 5
) (
    input  wire                  clk,
    input  wire                  rst_n,     // active-low asynchronous reset

    // Write port. wr_error is valid combinationally for wr_addr.
    input  wire                  wr_en,
    input  wire [ADDR_WIDTH-1:0] wr_addr,
    input  wire [31:0]           wr_data,
    input  wire [3:0]            wr_strb,
    input  wire                  push_reject,   // FIFO cannot take this DATA_IN write
    output reg                   wr_error,      // unmapped or read-only address

    // Read port (combinational)
    input  wire [ADDR_WIDTH-1:0] rd_addr,
    output reg  [31:0]           rd_data,
    output reg                   rd_error,      // unmapped address
    output wire                  rd_is_data_out,

    // FIFO requests, valid in the same clock as wr_en
    output wire                  push_req,      // DATA_IN written with WSTRB[0]
    output wire                  fifo_clear,    // CTRL[1] written with 1

    // Read-only values supplied by hardware
    input  wire [31:0]           hw_status,
    input  wire [31:0]           hw_data_out,
    input  wire [31:0]           hw_fifo_level,

    // Register values towards the rest of the design
    output reg                   ctrl_enable,
    output reg                   ctrl_clear,     // FIFO clear, one-clock pulse
    output reg                   ctrl_cnt_clear, // counters clear, one-clock pulse
    output reg  [31:0]           data_in,
    output reg  [31:0]           trojan_cfg,
    output reg  [31:0]           act_mode,
    output wire                  config_valid
);

    // Word indices (byte address divided by 4)
    localparam IDX_CTRL       = 0;   // 0x00
    localparam IDX_STATUS     = 1;   // 0x04
    localparam IDX_DATA_IN    = 2;   // 0x08
    localparam IDX_DATA_OUT   = 3;   // 0x0C
    localparam IDX_FIFO_LEVEL = 4;   // 0x10
    localparam IDX_TROJAN_CFG = 5;   // 0x14
    localparam IDX_ACT_MODE   = 6;   // 0x18

    // Address bits [1:0] select a byte inside a word; WSTRB handles byte
    // selection, so they are ignored here.
    wire [ADDR_WIDTH-3:0] wr_index = wr_addr[ADDR_WIDTH-1:2];
    wire [ADDR_WIDTH-3:0] rd_index = rd_addr[ADDR_WIDTH-1:2];

    assign push_req       = wr_en & (wr_index == IDX_DATA_IN) & wr_strb[0];
    assign fifo_clear     = wr_en & (wr_index == IDX_CTRL) & wr_strb[0] & wr_data[1];
    assign rd_is_data_out = (rd_index == IDX_DATA_OUT);

    // Merge new write data into an old value, one byte lane at a time
    function [31:0] apply_strb;
        input [31:0] old_value;
        input [31:0] new_value;
        input [3:0]  strb;
        integer i;
        begin
            for (i = 0; i < 4; i = i + 1)
                apply_strb[8*i +: 8] = strb[i] ? new_value[8*i +: 8]
                                               : old_value[8*i +: 8];
        end
    endfunction

    // Write error decode
    always @* begin
        case (wr_index)
            IDX_CTRL,
            IDX_DATA_IN,
            IDX_TROJAN_CFG,
            IDX_ACT_MODE: wr_error = 1'b0;
            default:      wr_error = 1'b1;   // read-only or unmapped
        endcase
    end

    // CONFIG_VALID: TROJAN_CFG and ACT_MODE have both been written since reset
    reg trojan_cfg_written;
    reg act_mode_written;

    assign config_valid = trojan_cfg_written & act_mode_written;

    // Register writes
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            ctrl_enable        <= 1'b0;
            ctrl_clear         <= 1'b0;
            ctrl_cnt_clear     <= 1'b0;
            data_in            <= 32'h0000_0000;
            trojan_cfg         <= 32'h0000_0000;
            act_mode           <= 32'h0000_0000;
            trojan_cfg_written <= 1'b0;
            act_mode_written   <= 1'b0;
        end else begin
            ctrl_clear     <= 1'b0;          // self-clearing
            ctrl_cnt_clear <= 1'b0;          // self-clearing
            if (wr_en) begin
                case (wr_index)
                    IDX_CTRL: begin
                        if (wr_strb[0]) begin
                            ctrl_enable    <= wr_data[0];
                            ctrl_clear     <= wr_data[1];
                            ctrl_cnt_clear <= wr_data[2];
                        end
                    end
                    IDX_DATA_IN: begin
                        // A rejected push changes nothing
                        if (!push_reject)
                            data_in <= apply_strb(data_in, wr_data, wr_strb);
                    end
                    IDX_TROJAN_CFG: begin
                        trojan_cfg <= apply_strb(trojan_cfg, wr_data, wr_strb);
                        if (|wr_strb)
                            trojan_cfg_written <= 1'b1;
                    end
                    IDX_ACT_MODE: begin
                        act_mode <= apply_strb(act_mode, wr_data, wr_strb);
                        if (|wr_strb)
                            act_mode_written <= 1'b1;
                    end
                    default: ;               // no register changes
                endcase
            end
        end
    end

    // Register reads
    always @* begin
        rd_error = 1'b0;
        case (rd_index)
            IDX_CTRL:       rd_data = {31'b0, ctrl_enable};  // clear bits read as 0
            IDX_STATUS:     rd_data = hw_status;
            IDX_DATA_IN:    rd_data = data_in;
            IDX_DATA_OUT:   rd_data = hw_data_out;
            IDX_FIFO_LEVEL: rd_data = hw_fifo_level;
            IDX_TROJAN_CFG: rd_data = trojan_cfg;
            IDX_ACT_MODE:   rd_data = act_mode;
            default: begin
                rd_data  = 32'h0000_0000;
                rd_error = 1'b1;
            end
        endcase
    end

endmodule

`default_nettype wire
