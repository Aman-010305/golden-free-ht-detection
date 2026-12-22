//-----------------------------------------------------------------------------
// Testbench   : tb_sync_fifo_full   (full regression version)
// Description : Self-checking unit test for sync_fifo (8 bits x 16 entries).
//               Inputs change on the falling edge. A reference queue in the
//               testbench predicts data, occupancy and flags after every clock.
//-----------------------------------------------------------------------------
`timescale 1ns / 1ps

module tb_sync_fifo_full;

    localparam DEPTH = 16;

    reg        clk;
    reg        rst_n;
    reg        clear;
    reg        wr_en;
    reg  [7:0] wr_data;
    reg        rd_en;
    wire [7:0] rd_data;
    wire       full;
    wire       empty;
    wire [4:0] level;

    integer checks;
    integer errors;
    integer errors_at_test_start;
    integer i;
    integer seed;

    // Reference model: a simple shifting queue
    reg [7:0] model [0:DEPTH-1];
    integer   count;

    sync_fifo #(
        .DATA_WIDTH (8),
        .ADDR_WIDTH (4)
    ) dut (
        .clk     (clk),
        .rst_n   (rst_n),
        .clear   (clear),
        .wr_en   (wr_en),
        .wr_data (wr_data),
        .rd_en   (rd_en),
        .rd_data (rd_data),
        .full    (full),
        .empty   (empty),
        .level   (level)
    );

    reg sim_done;
    initial begin
        sim_done = 1'b0;
        clk = 1'b0;
        while (sim_done !== 1'b1) #5 clk = ~clk;
    end

    task check;
        input            condition;
        input [8*64-1:0] message;
        begin
            checks = checks + 1;
            if (condition !== 1'b1) begin
                errors = errors + 1;
                $display("  FAIL: %0s (time %0t)", message, $time);
            end
        end
    endtask

    task start_test;
        input [8*64-1:0] name;
        begin
            errors_at_test_start = errors;
            $display("TEST: %0s", name);
        end
    endtask

    task end_test;
        begin
            if (errors == errors_at_test_start)
                $display("  PASS");
            else
                $display("  FAIL: %0d error(s) in this test",
                         errors - errors_at_test_start);
        end
    endtask

    // Compare the FIFO outputs with the reference model
    task check_state;
        begin
            check(level === count,                 "occupancy matches model");
            check(empty === (count == 0),          "empty flag");
            check(full  === (count == DEPTH),      "full flag");
            check(level <= DEPTH,                  "occupancy within 0..16");
            if (count > 0)
                check(rd_data === model[0],        "oldest byte on rd_data");
        end
    endtask

    // Apply one clock cycle of stimulus and update the model
    task cycle;
        input       push;
        input [7:0] data;
        input       pop;
        input       flush;
        integer     k;
        reg         accept_wr;
        reg         accept_rd;
        begin
            wr_en   = push;
            wr_data = data;
            rd_en   = pop;
            clear   = flush;
            accept_rd = pop && (count > 0) && !flush;
            accept_wr = push && (count < DEPTH || pop) && !flush;
            if (accept_rd)
                check(rd_data === model[0], "popped byte is the oldest");
            @(negedge clk);
            if (flush)
                count = 0;
            else begin
                if (accept_rd) begin
                    for (k = 0; k < DEPTH-1; k = k + 1)
                        model[k] = model[k+1];
                    count = count - 1;
                end
                if (accept_wr) begin
                    model[count] = data;
                    count = count + 1;
                end
            end
            wr_en = 1'b0;
            rd_en = 1'b0;
            clear = 1'b0;
            check_state;
        end
    endtask

    task push;      input [7:0] d; begin cycle(1'b1, d,     1'b0, 1'b0); end endtask
    task pop;                      begin cycle(1'b0, 8'h00, 1'b1, 1'b0); end endtask
    task push_pop;  input [7:0] d; begin cycle(1'b1, d,     1'b1, 1'b0); end endtask
    task flush_fifo;               begin cycle(1'b0, 8'h00, 1'b0, 1'b1); end endtask
    task idle;                     begin cycle(1'b0, 8'h00, 1'b0, 1'b0); end endtask

    initial begin : watchdog
        // counts clocks rather than time, so no timer is left pending
        repeat (10000) @(posedge clk);
        $display("FAIL: watchdog timeout");
        $display("RESULT: SIMULATION FAILED");
        $finish;
    end

    initial begin
        checks = 0;
        errors = 0;
        count  = 0;
        seed   = 32'h1234_5678;
        clear = 0; wr_en = 0; wr_data = 0; rd_en = 0;

        $display("==============================================");
        $display(" Synchronous FIFO testbench");
        $display("==============================================");

        start_test("1. Reset");
        rst_n = 1'b0;
        repeat (3) @(negedge clk);
        check_state;
        rst_n = 1'b1;
        idle;
        end_test;

        start_test("2. Single push");
        push(8'hA5);
        check(level === 1 && rd_data === 8'hA5 && !empty, "one entry stored");
        end_test;

        start_test("3. Single pop");
        pop;
        check(level === 0 && empty, "FIFO empty again");
        end_test;

        start_test("4. Multiple pushes and pops");
        for (i = 0; i < 5; i = i + 1) push(8'h10 + i);
        for (i = 0; i < 3; i = i + 1) pop;
        for (i = 0; i < 4; i = i + 1) push(8'h20 + i);
        for (i = 0; i < 6; i = i + 1) pop;
        check(empty === 1'b1, "drained");
        end_test;

        start_test("5. FIFO empty condition");
        idle;
        idle;
        check(empty === 1'b1 && full === 1'b0 && level === 0, "empty state");
        end_test;

        start_test("6. FIFO full condition");
        for (i = 0; i < DEPTH; i = i + 1) begin
            check(full === 1'b0, "not full before the 16th push");
            push(8'h40 + i);
        end
        check(full === 1'b1 && level === DEPTH, "full after 16 pushes");
        end_test;

        start_test("7. Push while full");
        push(8'hEE);
        push(8'hFF);
        check(level === DEPTH && rd_data === 8'h40, "nothing overwritten");
        for (i = 0; i < DEPTH; i = i + 1) begin
            check(rd_data === 8'h40 + i, "original data intact");
            pop;
        end
        end_test;

        start_test("8. Pop while empty");
        pop;
        pop;
        check(level === 0 && empty, "level did not underflow");
        push(8'h5A);
        check(rd_data === 8'h5A && level === 1, "pointers not disturbed");
        pop;
        end_test;

        start_test("9. Simultaneous push and pop");
        push_pop(8'h61);                        // empty: only the push happens
        check(level === 1 && rd_data === 8'h61, "push+pop when empty");
        for (i = 0; i < 3; i = i + 1) push(8'h70 + i);
        for (i = 0; i < 10; i = i + 1) push_pop(8'h80 + i);
        check(level === 4, "level unchanged by push+pop");
        while (count < DEPTH) push(8'h90 + count);
        for (i = 0; i < 20; i = i + 1) push_pop(8'hB0 + i);   // full: both happen
        check(full === 1'b1, "still full");
        while (count > 0) pop;
        end_test;

        start_test("10. FIFO clear");
        for (i = 0; i < 7; i = i + 1) push(8'hC0 + i);
        flush_fifo;
        check(empty === 1'b1 && level === 0, "cleared");
        for (i = 0; i < DEPTH; i = i + 1) push(i);
        flush_fifo;
        check(empty === 1'b1 && full === 1'b0, "cleared from full");
        cycle(1'b1, 8'hDD, 1'b1, 1'b1);         // clear wins over push and pop
        check(empty === 1'b1, "clear has priority");
        push(8'hD1);
        check(rd_data === 8'hD1 && level === 1, "usable after clear");
        pop;
        push(8'hD2);                            // reset must have data to discard
        push(8'hD3);
        rst_n = 1'b0;                           // asynchronous reset with data
        count = 0;
        #1;
        check(empty === 1'b1 && level === 0, "reset without a clock edge");
        @(negedge clk);
        rst_n = 1'b1;
        idle;
        end_test;

        start_test("11. Data ordering across pointer wraparound");
        for (i = 0; i < 6; i = i + 1) push(i);
        for (i = 6; i < 100; i = i + 1) begin
            push(i);
            check(rd_data === ((i - 6) & 8'hFF), "FIFO order");
            pop;
        end
        while (count > 0) pop;
        end_test;

        start_test("12. Occupancy counter, random traffic");
        for (i = 0; i < 2000; i = i + 1) begin
            // Alternate push-heavy and pop-heavy phases to reach both limits
            if ((i / 100) % 2 == 0)
                cycle(($random(seed) & 3) != 0, $random(seed), ($random(seed) & 3) == 0,
                      ($random(seed) & 127) == 0);
            else
                cycle(($random(seed) & 3) == 0, $random(seed), ($random(seed) & 3) != 0,
                      ($random(seed) & 127) == 0);
        end
        while (count > 0) pop;
        check(empty === 1'b1, "drained after random traffic");
        end_test;

        $display("==============================================");
        $display(" Checks run : %0d", checks);
        $display(" Errors     : %0d", errors);
        if (errors == 0)
            $display("RESULT: ALL TESTS PASSED");
        else
            $display("RESULT: SIMULATION FAILED");
        $display("==============================================");
        sim_done = 1'b1;
        $finish;
    end

endmodule
