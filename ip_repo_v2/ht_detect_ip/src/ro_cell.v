//-----------------------------------------------------------------------------
// Module      : ro_cell
// Description : One ring oscillator: a 2-input NAND (enable) followed by
//               STAGES-1 inverters. STAGES must be odd.
//
//   SYNTHESIS : explicit LUT primitives, protected with DONT_TOUCH. The loop
//               also needs ALLOW_COMBINATORIAL_LOOPS (see
//               constraints/ro_sensors.tcl).
//   Simulation: a behavioural clock with a fixed half period. It is only a
//               stand-in for testing the counting logic; it says nothing about
//               real oscillation or frequency.
//-----------------------------------------------------------------------------
`timescale 1ns / 1ps
`default_nettype none

module ro_cell #(
    parameter STAGES      = 7,
    parameter SIM_HALF_PS = 1750              // simulation only
) (
    input  wire enable,
    output wire ro_out
);

`ifdef SYNTHESIS
    (* DONT_TOUCH = "true", KEEP = "true", CLOCK_BUFFER_TYPE = "NONE" *)
    wire [STAGES-1:0] loop;

    // NAND: output 0 only when both inputs are 1
    (* DONT_TOUCH = "true" *)
    LUT2 #(.INIT(4'h7)) u_nand (.I0(enable), .I1(loop[STAGES-1]), .O(loop[0]));

    genvar i;
    generate
        for (i = 1; i < STAGES; i = i + 1) begin : g_inv
            (* DONT_TOUCH = "true" *)
            LUT1 #(.INIT(2'h1)) u_inv (.I0(loop[i-1]), .O(loop[i]));
        end
    endgenerate

    assign ro_out = loop[STAGES-1];
`else
    reg osc = 1'b1;

    always begin
        if (enable !== 1'b1) begin
            osc = 1'b1;
            @(posedge enable);
        end
        #(SIM_HALF_PS / 1000.0);
        osc = (enable === 1'b1) ? ~osc : 1'b1;
    end

    assign ro_out = osc;
`endif

endmodule

`default_nettype wire
