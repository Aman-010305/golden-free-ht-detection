//-----------------------------------------------------------------------------
// Module      : trojan_toggle_bank
// Description : Switching-activity payload: 8 groups of circular shift
//               registers loaded with 0101..., so every flip-flop toggles on
//               each enabled clock. No logic LUTs are needed in the ring.
//               intensity 0..3 enables 1, 2, 4 or 8 groups.
//               Not reset on purpose: the alternating pattern must survive.
// Language    : Verilog-2001, synthesizable
//-----------------------------------------------------------------------------
`timescale 1ns / 1ps
`default_nettype none

module trojan_toggle_bank #(
    parameter GROUP_FF = 512               // even; total = 8 * GROUP_FF
) (
    input  wire       clk,
    input  wire       on,
    input  wire [1:0] intensity,
    output wire       probe                // keeps the bank observable
);

    wire [7:0] group_en = !on                  ? 8'h00 :
                          (intensity == 2'd0)  ? 8'h01 :
                          (intensity == 2'd1)  ? 8'h03 :
                          (intensity == 2'd2)  ? 8'h0F : 8'hFF;
    wire [7:0] tail;

    genvar g;
    generate
        for (g = 0; g < 8; g = g + 1) begin : grp
            (* DONT_TOUCH = "true", SHREG_EXTRACT = "no" *)
            reg [GROUP_FF-1:0] ring = {(GROUP_FF/2){2'b01}};

            always @(posedge clk) begin
                if (group_en[g])
                    ring <= {ring[GROUP_FF-2:0], ring[GROUP_FF-1]};
            end

            assign tail[g] = ring[GROUP_FF-1];
        end
    endgenerate

    (* DONT_TOUCH = "true" *) reg probe_q = 1'b0;
    always @(posedge clk)
        probe_q <= ^tail;

    assign probe = probe_q;

endmodule

`default_nettype wire
