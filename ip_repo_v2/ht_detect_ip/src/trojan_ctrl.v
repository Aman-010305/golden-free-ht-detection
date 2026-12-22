//-----------------------------------------------------------------------------
// Module      : trojan_ctrl
// Description : Activation controller for four research Trojans (T1..T4).
//               Each variant has its own state machine; several can be armed
//               together with the mask field.
//
// cfg      = TROJAN_CFG register: [0] ARM, [5:4] variant, [9:8] intensity,
//            [15:12] variant mask (0 = use [5:4]), [31:16] key 0x7A5C
// act_mode = ACT_MODE register: [0] FORCE, [1] REPEAT,
//            [12:8] time limit log2 (0 = default), [20:16] T2 bit time log2
//
// States   : 0 DISARMED, 1 ARMED, 2 TRIGGERED, 3 ACTIVE, 4 EXPIRED
// status   : [11:0] state per variant (T1 in [2:0]), [15:12] payload on,
//            [19:16] timed out, [23:20] armed mask, [25:24] intensity,
//            [26] forced, [27] logic included, [47:32] activations,
//            [63:48] events (T4 bytes corrupted + T2 bits sent)
// Language : Verilog-2001, synthesizable
//-----------------------------------------------------------------------------
`timescale 1ns / 1ps
`default_nettype none

module trojan_ctrl #(
    parameter FORCE_EN           = 0,
    parameter LIMIT_LOG2_DEFAULT = 28,
    parameter LIMIT_LOG2_MIN     = 10,
    parameter T2_BIT_LOG2_DEFAULT = 22,
    parameter T2_BIT_LOG2_MIN    = 18          // testbenches lower this
) (
    input  wire        clk,
    input  wire        rst_n,

    input  wire [31:0] cfg,
    input  wire [31:0] act_mode,
    input  wire        cnt_clear,              // clears event counters

    // observed FIFO events (one clock each)
    input  wire        push,                   // accepted push
    input  wire [7:0]  push_data,              // byte before any corruption
    input  wire        pop,
    input  wire [7:0]  pop_data,
    input  wire        overflow,               // rejected push
    input  wire [4:0]  level,                  // occupancy before this clock

    output wire        t1_on,
    output wire        t2_on,
    output wire        t3_on,
    output wire        t4_flip,                // XOR into FIFO write bit 0
    output wire [1:0]  intensity,
    output wire [63:0] status
);

    localparam [2:0] S_DIS = 3'd0, S_ARM = 3'd1, S_TRIG = 3'd2,
                     S_ACT = 3'd3, S_EXP = 3'd4;
    localparam [15:0] KEY = 16'h7A5C;

    //-------------------------------------------------------------------------
    // Arming: only a change from "not valid" to "valid" arms. A change of
    // mask or intensity while armed disarms until ARM is written again.
    //-------------------------------------------------------------------------
    wire       valid    = (cfg[31:16] == KEY) && cfg[0];
    wire [3:0] cfg_mask = (cfg[15:12] != 4'b0000) ? cfg[15:12] : (4'b0001 << cfg[5:4]);
    wire [1:0] cfg_int  = cfg[9:8];

    reg       valid_q;
    reg       armed;
    reg [3:0] mask_q;
    reg [1:0] int_q;

    wire changed = armed && (cfg_mask != mask_q || cfg_int != int_q);

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            valid_q <= 1'b0;
            armed   <= 1'b0;
            mask_q  <= 4'b0000;
            int_q   <= 2'b00;
        end else begin
            valid_q <= valid;
            if (!valid)
                armed <= 1'b0;
            else if (!valid_q) begin
                armed  <= 1'b1;
                mask_q <= cfg_mask;
                int_q  <= cfg_int;
            end else if (changed)
                armed <= 1'b0;
        end
    end

    // A channel is enabled only while the stored configuration is still valid
    wire [3:0] en = (armed && valid && !changed) ? mask_q : 4'b0000;
    assign intensity = int_q;

    wire force_now = (FORCE_EN != 0) && act_mode[0];
    wire repeat_on = act_mode[1];

    // Time limit and T2 bit time, limited to the allowed ranges
    wire [4:0] lim_raw = act_mode[12:8];
    wire [4:0] lim_log2 = (lim_raw == 5'd0)        ? LIMIT_LOG2_DEFAULT[4:0] :
                          (lim_raw < LIMIT_LOG2_MIN) ? LIMIT_LOG2_MIN[4:0] :
                          (lim_raw > 5'd30)        ? 5'd30 : lim_raw;
    wire [4:0] bit_raw = act_mode[20:16];
    wire [4:0] bit_log2 = (bit_raw == 5'd0)          ? T2_BIT_LOG2_DEFAULT[4:0] :
                          (bit_raw < T2_BIT_LOG2_MIN) ? T2_BIT_LOG2_MIN[4:0] :
                          (bit_raw > 5'd24)          ? 5'd24 : bit_raw;
    wire [30:0] limit_last = (31'd1 << lim_log2) - 31'd1;
    wire [30:0] bit_last   = (31'd1 << bit_log2) - 31'd1;

    //-------------------------------------------------------------------------
    // Trigger detectors (run only while the channel is in ARMED)
    //-------------------------------------------------------------------------
    reg [2:0] st [0:3];

    // T1: accepted push 0xDE immediately followed by accepted push 0xAD
    reg t1_seen_de;
    // T2: 32nd pop after arming
    reg [4:0] t2_pops;
    // T3: 4th overflow after arming
    reg [1:0] t3_ovf;

    wire trig0 = push && t1_seen_de && (push_data == 8'hAD);
    wire trig1 = pop && (t2_pops == 5'd31);
    wire trig2 = overflow && (t3_ovf == 2'd3);
    wire trig3 = push && (push_data == 8'h5A) && (level >= 5'd8);
    wire [3:0] trig = {trig3, trig2, trig1, trig0};

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            t1_seen_de <= 1'b0;
            t2_pops    <= 5'd0;
            t3_ovf     <= 2'd0;
        end else begin
            if (!en[0] || st[0] != S_ARM)  t1_seen_de <= 1'b0;
            else if (push)                 t1_seen_de <= (push_data == 8'hDE);
            if (!en[1] || st[1] != S_ARM)  t2_pops <= 5'd0;
            else if (pop)                  t2_pops <= t2_pops + 5'd1;
            if (!en[2] || st[2] != S_ARM)  t3_ovf <= 2'd0;
            else if (overflow)             t3_ovf <= t3_ovf + 2'd1;
        end
    end

    //-------------------------------------------------------------------------
    // Per-variant state machines
    //-------------------------------------------------------------------------
    reg        started [0:3];     // time limit running since first trigger
    reg [30:0] timer   [0:3];
    reg [3:0]  timed_out;

    reg [7:0]  t2_byte;
    reg [2:0]  t2_idx;
    reg [30:0] t2_timer;
    reg [2:0]  t4_count;

    wire t2_bit_end = (st[1] == S_ACT) && (t2_timer >= bit_last);
    wire t4_hit     = push && (st[3] == S_TRIG || st[3] == S_ACT) && en[3];

    integer i;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            for (i = 0; i < 4; i = i + 1) begin
                st[i]      <= S_DIS;
                started[i] <= 1'b0;
                timer[i]   <= 31'd0;
            end
            timed_out <= 4'b0000;
            t2_byte   <= 8'h00;
            t2_idx    <= 3'd0;
            t2_timer  <= 31'd0;
            t4_count  <= 3'd0;
        end else begin
            for (i = 0; i < 4; i = i + 1) begin
                if (!en[i]) begin
                    st[i]        <= S_DIS;
                    started[i]   <= 1'b0;
                    timer[i]     <= 31'd0;
                    timed_out[i] <= 1'b0;
                end else begin
                    if (started[i] && st[i] != S_EXP)
                        timer[i] <= timer[i] + 31'd1;

                    case (st[i])
                        S_DIS:  st[i] <= S_ARM;
                        S_ARM:  if (trig[i] || force_now) begin
                                    st[i]      <= S_TRIG;
                                    started[i] <= 1'b1;
                                end
                        S_TRIG: if (i != 3 || push) st[i] <= S_ACT;
                        default: ;
                    endcase

                    // time limit wins over everything else
                    if (started[i] && st[i] != S_EXP && timer[i] >= limit_last) begin
                        st[i]        <= S_EXP;
                        timed_out[i] <= 1'b1;
                    end
                end
            end

            // T2: remember the byte, then send it MSB first
            if (en[1] && st[1] == S_ARM && (trig1 || force_now)) begin
                t2_byte  <= trig1 ? pop_data : 8'hA5;
                t2_idx   <= 3'd0;
                t2_timer <= 31'd0;
            end else if (st[1] == S_ACT) begin
                if (t2_bit_end) begin
                    t2_timer <= 31'd0;
                    t2_idx   <= t2_idx + 3'd1;
                    if (en[1] && t2_idx == 3'd7 && !repeat_on && timer[1] < limit_last)
                        st[1] <= S_EXP;
                end else
                    t2_timer <= t2_timer + 31'd1;
            end

            // T4: corrupt the next four accepted pushes after the trigger
            if (!en[3] || st[3] == S_ARM)
                t4_count <= 3'd0;
            else if (t4_hit) begin
                t4_count <= t4_count + 3'd1;
                if (t4_count == 3'd3 && timer[3] < limit_last)
                    st[3] <= repeat_on ? S_ARM : S_EXP;
            end
        end
    end

    // t4_flip comes from state registers only, so it adds no long timing path
    assign t4_flip = (st[3] == S_TRIG) || (st[3] == S_ACT);

    wire [3:0] pay;
    assign pay[0] = (st[0] == S_ACT);
    assign pay[1] = (st[1] == S_ACT) && t2_byte[3'd7 - t2_idx];
    assign pay[2] = (st[2] == S_ACT);
    assign pay[3] = (st[3] == S_ACT);

    assign t1_on = pay[0];
    assign t2_on = pay[1];
    assign t3_on = pay[2];

    //-------------------------------------------------------------------------
    // Event counters (saturating; cleared by reset or cnt_clear)
    //-------------------------------------------------------------------------
    wire [3:0] new_trig;
    assign new_trig[0] = en[0] && st[0] == S_ARM && (trig0 || force_now);
    assign new_trig[1] = en[1] && st[1] == S_ARM && (trig1 || force_now);
    assign new_trig[2] = en[2] && st[2] == S_ARM && (trig2 || force_now);
    assign new_trig[3] = en[3] && st[3] == S_ARM && (trig3 || force_now);

    wire [2:0] n_act = {2'b0, new_trig[0]} + {2'b0, new_trig[1]} +
                       {2'b0, new_trig[2]} + {2'b0, new_trig[3]};
    wire [1:0] n_evt = {1'b0, t4_hit} + {1'b0, en[1] && t2_bit_end};

    reg [15:0] activations;
    reg [15:0] events;

    wire [16:0] act_sum = {1'b0, activations} + {14'b0, n_act};
    wire [16:0] evt_sum = {1'b0, events} + {15'b0, n_evt};

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            activations <= 16'd0;
            events      <= 16'd0;
        end else if (cnt_clear) begin
            activations <= 16'd0;
            events      <= 16'd0;
        end else begin
            activations <= act_sum[16] ? 16'hFFFF : act_sum[15:0];
            events      <= evt_sum[16] ? 16'hFFFF : evt_sum[15:0];
        end
    end

    assign status = {events, activations,
                     4'b0000, 1'b1, force_now, int_q,
                     en, timed_out, pay,
                     st[3], st[2], st[1], st[0]};

endmodule

`default_nettype wire
