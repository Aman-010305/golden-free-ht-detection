//-----------------------------------------------------------------------------
// Module      : sync_fifo
// Description : Single-clock FIFO, default 8 bits x 16 entries.
//               "Show-ahead" read: rd_data always presents the oldest entry
//               while empty = 0, and rd_en removes it on the clock edge.
//               The storage has an asynchronous read port, so on 7-series
//               FPGAs it maps to distributed (LUT) RAM.
// Language    : Verilog-2001, synthesizable
//-----------------------------------------------------------------------------
`timescale 1ns / 1ps
`default_nettype none

module sync_fifo #(
    parameter DATA_WIDTH = 8,
    parameter ADDR_WIDTH = 4                    // depth = 2**ADDR_WIDTH
) (
    input  wire                  clk,
    input  wire                  rst_n,         // active-low asynchronous reset
    input  wire                  clear,         // synchronous flush, highest priority

    input  wire                  wr_en,         // push request
    input  wire [DATA_WIDTH-1:0] wr_data,
    input  wire                  rd_en,         // pop request

    output wire [DATA_WIDTH-1:0] rd_data,       // oldest entry; invalid when empty
    output wire                  full,
    output wire                  empty,
    output reg  [ADDR_WIDTH:0]   level          // occupancy, 0 .. 2**ADDR_WIDTH
);

    localparam DEPTH = 1 << ADDR_WIDTH;

    reg [DATA_WIDTH-1:0] mem [0:DEPTH-1];
    reg [ADDR_WIDTH-1:0] wr_ptr;                // next location to write
    reg [ADDR_WIDTH-1:0] rd_ptr;                // oldest entry

    assign empty = (level == 0);
    assign full  = (level == DEPTH);

    // Accepted operations. A pop needs data. A push needs a free entry, which
    // a pop in the same clock also provides.
    wire do_rd = rd_en & ~empty & ~clear;
    wire do_wr = wr_en & (~full | rd_en) & ~clear;

    assign rd_data = mem[rd_ptr];

    // Storage is not reset: entries are only visible after being written
    always @(posedge clk) begin
        if (do_wr)
            mem[wr_ptr] <= wr_data;
    end

    // Pointers wrap naturally because the depth is a power of two
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wr_ptr <= {ADDR_WIDTH{1'b0}};
            rd_ptr <= {ADDR_WIDTH{1'b0}};
            level  <= {(ADDR_WIDTH+1){1'b0}};
        end else if (clear) begin
            wr_ptr <= {ADDR_WIDTH{1'b0}};
            rd_ptr <= {ADDR_WIDTH{1'b0}};
            level  <= {(ADDR_WIDTH+1){1'b0}};
        end else begin
            if (do_wr)
                wr_ptr <= wr_ptr + 1'b1;
            if (do_rd)
                rd_ptr <= rd_ptr + 1'b1;
            case ({do_wr, do_rd})
                2'b10:   level <= level + 1'b1;
                2'b01:   level <= level - 1'b1;
                default: level <= level;        // idle, or push and pop together
            endcase
        end
    end

endmodule

`default_nettype wire
