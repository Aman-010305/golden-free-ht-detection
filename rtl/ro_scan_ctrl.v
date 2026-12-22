//-----------------------------------------------------------------------------
// Module      : ro_scan_ctrl
// Description : Eight ro_sensor instances measured one at a time.
//               Per sensor: clear, release, enable for 2^window_log2 clocks,
//               disable, wait, copy the static count into the clk domain.
//               "done" pulses for one clock when all counts are valid.
//-----------------------------------------------------------------------------
`timescale 1ns / 1ps
`default_nettype none

module ro_scan_ctrl #(
    parameter STAGES  = 7,
    parameter SETTLE  = 16
) (
    input  wire         clk,
    input  wire         rst_n,
    input  wire         start,
    input  wire [4:0]   window_log2,
    output wire         busy,
    output reg          done,
    output reg  [191:0] counts,        // sensor i in [24*i +: 24]
    output reg  [7:0]   overflows
);

    localparam [2:0] IDLE = 0, CLEAR = 1, RELEASE = 2, RUN = 3, WAIT = 4, CAPTURE = 5;

    reg [2:0]  state;
    reg [2:0]  idx;
    reg [31:0] timer;
    // Shared asynchronous clear of the sensors. It is a flip-flop output, set
    // by reset, so no gate can glitch it (was: clr | ~rst_n in a LUT).
    (* KEEP = "true" *) reg clr;
    reg [7:0]  enable;                 // registered, so no glitches

    wire [191:0] raw_count;
    wire [7:0]   raw_ovf;

    wire [31:0] window_last = (32'd1 << window_log2) - 32'd1;

    assign busy = (state != IDLE);

    genvar s;
    generate
        for (s = 0; s < 8; s = s + 1) begin : g_s
            // simulation half periods differ so each channel can be told apart
            ro_sensor #(.STAGES(STAGES), .SIM_HALF_PS(1500 + 80 * s)) u_sensor (
                .enable   (enable[s]),
                .clear    (clr),
                .count    (raw_count[24*s +: 24]),
                .overflow (raw_ovf[s])
            );
        end
    endgenerate

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state     <= IDLE;
            idx       <= 3'd0;
            timer     <= 32'd0;
            clr       <= 1'b1;
            enable    <= 8'h00;
            done      <= 1'b0;
            counts    <= 192'd0;
            overflows <= 8'h00;
        end else begin
            done <= 1'b0;
            case (state)
                IDLE: if (start) begin
                    idx   <= 3'd0;
                    timer <= 32'd0;
                    clr <= 1'b1;
                    state <= CLEAR;
                end else
                    clr <= 1'b0;
                CLEAR: if (timer == 32'd3) begin
                    clr   <= 1'b0;
                    timer <= 32'd0;
                    state <= RELEASE;
                end else timer <= timer + 32'd1;
                RELEASE: if (timer == 32'd3) begin
                    enable[idx] <= 1'b1;
                    timer       <= 32'd0;
                    state       <= RUN;
                end else timer <= timer + 32'd1;
                RUN: if (timer == window_last) begin
                    enable <= 8'h00;
                    timer  <= 32'd0;
                    state  <= WAIT;
                end else timer <= timer + 32'd1;
                WAIT: if (timer == SETTLE - 1) begin
                    timer <= 32'd0;
                    state <= CAPTURE;
                end else timer <= timer + 32'd1;
                CAPTURE: begin
                    // the oscillator is stopped, so these bits are static
                    counts[24*idx +: 24] <= raw_count[24*idx +: 24];
                    overflows[idx]       <= raw_ovf[idx];
                    if (idx == 3'd7) begin
                        done  <= 1'b1;
                        state <= IDLE;
                    end else begin
                        idx   <= idx + 3'd1;
                        clr <= 1'b1;
                        state <= CLEAR;
                    end
                end
                default: state <= IDLE;
            endcase
        end
    end

endmodule

`default_nettype wire
