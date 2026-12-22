//-----------------------------------------------------------------------------
// Testbench   : tb_sync_fifo
// Description : Demonstration test for sync_fifo (8 bits x 16 entries).
//               The long version is tb_sync_fifo_full.
//
// Only the FIFO interface signals are declared in tb_sync_fifo, in waveform
// order, so Vivado's default waveform window shows exactly those. Counters and
// helpers live in the separate module tb_fifo_scoreboard (instance u_sb).
//
// Inputs change on the falling edge, the FIFO acts on the rising edge.
//-----------------------------------------------------------------------------
`timescale 1ns / 1ps

module tb_sync_fifo;

    // Clock and reset
    reg        clk;
    reg        rst_n;
    // Write interface
    reg        wr_en;
    reg  [7:0] wr_data;
    // Read interface
    reg        rd_en;
    wire [7:0] rd_data;
    // FIFO status
    wire [4:0] level;
    wire       empty;
    wire       full;

    tb_fifo_scoreboard u_sb ();

    sync_fifo #(
        .DATA_WIDTH (8),
        .ADDR_WIDTH (4)
    ) dut (
        .clk     (clk),
        .rst_n   (rst_n),
        .clear   (1'b0),        // FIFO clear is tested in tb_sync_fifo_full
        .wr_en   (wr_en),
        .wr_data (wr_data),
        .rd_en   (rd_en),
        .rd_data (rd_data),
        .full    (full),
        .empty   (empty),
        .level   (level)
    );

    // 100 MHz clock. It stops when the test is done, so that pressing
    // "Run All" again cannot extend the simulation.
    initial begin
        clk = 1'b0;
        while (u_sb.done !== 1'b1) #5 clk = ~clk;
    end

    // Every rising edge must be 10 ns after the previous one
    always @(posedge clk)
        u_sb.clock_edge($time);

    // Occupancy and both flags must match the expected number of entries
    task check_status;
        input integer expected;
        begin
            u_sb.check(level === expected,         "occupancy (level)");
            u_sb.check(empty === (expected == 0),  "empty flag");
            u_sb.check(full  === (expected == 16), "full flag");
        end
    endtask

    // One write clock
    task write_byte;
        input [7:0]   data;
        input integer level_after;
        begin
            wr_en   = 1'b1;
            wr_data = data;
            @(negedge clk);
            wr_en = 1'b0;
            check_status(level_after);
        end
    endtask

    // rd_data already shows the oldest byte: compare it, then pop it
    task read_byte;
        input [7:0]   expected;
        input integer level_after;
        begin
            rd_en = 1'b1;
            u_sb.check_data(rd_data, expected);
            @(negedge clk);
            rd_en = 1'b0;
            check_status(level_after);
        end
    endtask

    initial begin : watchdog
        // counts clocks rather than time, so no timer is left pending
        repeat (1000) @(posedge clk);
        $display("RESULT: SIMULATION FAILED (watchdog timeout)");
        $finish;
    end

    initial begin : stimulus
        integer i;

        wr_en = 0; wr_data = 0; rd_en = 0;
        $display("---- Synchronous FIFO test ----");

        // 1. Reset
        u_sb.step("RESET");
        rst_n = 1'b0;
        repeat (2) @(negedge clk);
        check_status(0);
        rst_n = 1'b1;
        @(negedge clk);
        check_status(0);

        // 2. Four writes, one idle clock after each
        u_sb.step("WRITE");
        write_byte(8'hA1, 1);  @(negedge clk);
        write_byte(8'hB2, 2);  @(negedge clk);
        write_byte(8'hC3, 3);  @(negedge clk);
        write_byte(8'hD4, 4);  @(negedge clk);
        @(negedge clk);

        // 3. Four reads in the same order
        u_sb.step("READ");
        read_byte(8'hA1, 3);  @(negedge clk);
        read_byte(8'hB2, 2);  @(negedge clk);
        read_byte(8'hC3, 1);  @(negedge clk);
        read_byte(8'hD4, 0);  @(negedge clk);
        @(negedge clk);

        // 4. Fill all 16 entries with 10..1F
        u_sb.step("FILL");
        for (i = 0; i < 16; i = i + 1)
            write_byte(8'h10 + i, i + 1);
        @(negedge clk);

        // 5. A write while full must be ignored
        u_sb.step("WRITE FULL");
        write_byte(8'hEE, 16);
        @(negedge clk);

        // 6. Drain: 10..1F must come out, EE must not
        u_sb.step("DRAIN");
        for (i = 0; i < 16; i = i + 1)
            read_byte(8'h10 + i, 15 - i);
        @(negedge clk);

        // 7. A read while empty must be ignored
        u_sb.step("READ EMPTY");
        rd_en = 1'b1;
        @(negedge clk);
        rd_en = 1'b0;
        check_status(0);
        @(negedge clk);

        // 8. Write and read on the same clock: level does not change
        u_sb.step("WRITE+READ");
        write_byte(8'h5A, 1);
        @(negedge clk);
        wr_en   = 1'b1;
        wr_data = 8'h6B;
        read_byte(8'h5A, 1);
        wr_en = 1'b0;
        @(negedge clk);
        read_byte(8'h6B, 0);

        u_sb.step("DONE");
        repeat (2) @(negedge clk);
        u_sb.report;
        $finish;
    end

endmodule

//-----------------------------------------------------------------------------
// Bookkeeping, kept out of tb_sync_fifo so it does not appear in the waveform
//-----------------------------------------------------------------------------
module tb_fifo_scoreboard;

    reg [8*10-1:0] phase;       // test step name, shown by wave_fifo.tcl
    reg            done;
    integer        checks;
    integer        errors;
    integer        data_checks;
    integer        clock_edges;
    time           last_edge;

    initial begin
        done = 1'b0;
        checks = 0; errors = 0; data_checks = 0; clock_edges = 0;
    end

    task step;
        input [8*10-1:0] name;
        begin
            phase = name;
        end
    endtask

    task check;
        input            condition;
        input [8*40-1:0] message;
        begin
            checks = checks + 1;
            if (condition !== 1'b1) begin
                errors = errors + 1;
                $display("FAIL: %0s in step %0s (time %0t)", message, phase, $time);
            end
        end
    endtask

    task check_data;
        input [7:0] actual;
        input [7:0] expected;
        begin
            checks      = checks + 1;
            data_checks = data_checks + 1;
            if (actual !== expected) begin
                errors = errors + 1;
                $display("FAIL: read %02h, expected %02h (time %0t)",
                         actual, expected, $time);
            end else
                $display("read %02h, expected %02h : match", actual, expected);
        end
    endtask

    task clock_edge;
        input time now;
        begin
            if (clock_edges > 0)
                check(now - last_edge == 10000 || now - last_edge == 10,
                      "clock period is not 10 ns");
            clock_edges = clock_edges + 1;
            last_edge   = now;
        end
    endtask

    task report;
        begin
            done = 1'b1;
            $display("-------------------------------");
            $display("Clock rising edges: %0d (period 10 ns)", clock_edges);
            $display("Data comparisons  : %0d", data_checks);
            $display("Checks: %0d   Passed: %0d   Errors: %0d",
                     checks, checks - errors, errors);
            if (errors == 0)
                $display("RESULT: ALL TESTS PASSED");
            else
                $display("RESULT: SIMULATION FAILED");
        end
    endtask

endmodule
