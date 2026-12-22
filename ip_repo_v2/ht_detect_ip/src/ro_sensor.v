//-----------------------------------------------------------------------------
// Module      : ro_sensor
// Description : Ring oscillator, divide-by-2 prescaler and 24-bit counter.
//               The counter runs in the oscillator's own clock domain. Read
//               "count" only after enable has been low for several clocks,
//               when it is static.
//               count = number of oscillator periods / 2
//-----------------------------------------------------------------------------
`timescale 1ns / 1ps
`default_nettype none

module ro_sensor #(
    parameter STAGES      = 7,
    parameter SIM_HALF_PS = 1750
) (
    input  wire        enable,      // oscillator runs while 1
    input  wire        clear,       // asynchronous; use while enable = 0
    output reg  [23:0] count,
    output reg         overflow     // sticky until clear
);

    wire ro_clk;

    ro_cell #(.STAGES(STAGES), .SIM_HALF_PS(SIM_HALF_PS)) u_ro (
        .enable (enable),
        .ro_out (ro_clk)
    );

    (* DONT_TOUCH = "true", CLOCK_BUFFER_TYPE = "NONE" *) reg prescale;

    always @(posedge ro_clk or posedge clear) begin
        if (clear) prescale <= 1'b0;
        else       prescale <= ~prescale;
    end

    always @(posedge prescale or posedge clear) begin
        if (clear) begin
            count    <= 24'd0;
            overflow <= 1'b0;
        end else begin
            count <= count + 24'd1;
            if (count == 24'hFFFFFF)
                overflow <= 1'b1;
        end
    end

endmodule

`default_nettype wire
