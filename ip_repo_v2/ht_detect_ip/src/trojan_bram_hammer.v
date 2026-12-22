//-----------------------------------------------------------------------------
// Module      : trojan_bram_hammer
// Description : T3 payload. NUM_BRAM private 1024 x 36 memories (one
//               RAMB36 each) are read and written every enabled clock with
//               alternating data. Shares no memory with the rest of the
//               design. intensity 0..3 enables NUM_BRAM/8, /4, /2, all.
// Language    : Verilog-2001, synthesizable
//-----------------------------------------------------------------------------
`timescale 1ns / 1ps
`default_nettype none

module trojan_bram_hammer #(
    parameter NUM_BRAM = 32                // 4, 8, 16 or 32
) (
    input  wire       clk,
    input  wire       on,
    input  wire [1:0] intensity,
    output wire       probe                // keeps the read data observable
);

    // number of blocks switched on, at least one
    wire [5:0] shifted = NUM_BRAM[5:0] >> (2'd3 - intensity);
    wire [5:0] active  = (shifted == 6'd0) ? 6'd1 : shifted;

    reg [9:0] addr = 10'd0;
    reg       flip = 1'b0;
    always @(posedge clk) begin
        if (on) begin
            addr <= addr + 10'd1;
            if (addr == 10'd1023)
                flip <= ~flip;
        end
    end

    // data alternates with the address, and inverts on every pass
    wire [35:0] wdata = {36{addr[0] ^ flip}} ^ 36'hA5A5A5A5A;

    wire [NUM_BRAM-1:0] parity;

    genvar b;
    generate
        for (b = 0; b < NUM_BRAM; b = b + 1) begin : blk
            (* ram_style = "block" *) reg [35:0] mem [0:1023];
            reg [35:0] dout;
            reg        par;
            wire       en = on && (b < active);

            // Each block gets its own address order and data. With identical
            // contents synthesis merges the memories (32 became 16).
            localparam [5:0] ID = b;
            wire [9:0]  baddr  = addr ^ {4'b0000, ID};
            wire [35:0] bwdata = wdata ^ {6{ID}};

            // read-first: old data is read while new data is written
            always @(posedge clk) begin
                if (en) begin
                    mem[baddr] <= bwdata;
                    dout       <= mem[baddr];
                end
            end

            always @(posedge clk)
                par <= ^dout;

            assign parity[b] = par;
        end
    endgenerate

    (* DONT_TOUCH = "true" *) reg probe_q = 1'b0;
    always @(posedge clk)
        probe_q <= ^parity;

    assign probe = probe_q;

endmodule

`default_nettype wire
