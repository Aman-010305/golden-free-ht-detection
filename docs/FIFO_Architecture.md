# FIFO Architecture

File: `rtl/sync_fifo.v`. Single clock, 8 bits wide, 16 entries, active-low asynchronous reset.

## Structure

```
  wr_data[7:0] --> +------------------+ --> rd_data[7:0]  (oldest entry)
                   |  16 x 8 storage  |
          wr_ptr ->|  (LUT RAM)       |<- rd_ptr
                   +------------------+
  wr_en, rd_en, clear --> pointer and level logic --> full, empty, level[4:0]
```

## Ports

| Port    | Direction | Meaning |
|---------|-----------|---------|
| clk, rst_n | in | Clock and active-low asynchronous reset |
| clear   | in  | Synchronous flush; overrides push and pop |
| wr_en, wr_data | in | Push request and byte |
| rd_en   | in  | Pop request |
| rd_data | out | Oldest byte; valid only while `empty` = 0 |
| full, empty | out | Flags derived from `level` |
| level   | out | Occupancy, 0 to 16 |

## Pointers and occupancy

- `wr_ptr` (4 bits) is the next location to write; `rd_ptr` (4 bits) is the oldest entry.
- Both increment on an accepted operation and wrap from 15 to 0 by themselves.
- `level` (5 bits) counts entries: +1 on push, -1 on pop, unchanged for both together.
- `empty = (level == 0)`, `full = (level == 16)`. The counter removes the ambiguity of
  `wr_ptr == rd_ptr`, which happens both when empty and when full.

## Push and pop rules

| State | wr_en | rd_en | Result |
|-------|-------|-------|--------|
| not full, not empty | 1 | 1 | push and pop, level unchanged |
| empty | 1 | 1 | push only |
| full  | 1 | 1 | push and pop, level stays 16 |
| full  | 1 | 0 | push ignored, data kept |
| empty | 0 | 1 | pop ignored |
| any, clear = 1 | x | x | pointers and level become 0 |

The storage array is not reset. After reset or clear, old values remain in memory but cannot be
read, because `empty` is 1.

## Timing

Writes and pointer updates happen on the rising clock edge. The read side is **show-ahead**:
`rd_data` is read asynchronously, so the oldest byte is visible before `rd_en` is raised, and
`rd_en` only advances to the next one. There is no read latency. This lets the AXI slave send the
byte first and remove it only after the master has accepted it. The storage synthesizes to
distributed (LUT) RAM, not block RAM.

```
clock       0      1      2      3
wr_en       1      0      0      0
wr_data     5A     -      -      -
rd_en       0      0      1      0
empty       1      0      0      1
rd_data     ?      5A     5A     ?
level       0      1      1      0
```

## AXI4-Lite integration (`rtl/axi4_lite_slave.v`)

**Push.** `write_commit` is high for one clock per write transaction, so a DATA_IN write with
`WSTRB[0] = 1` pushes exactly once, however long BREADY is held low. The byte is in the FIFO by
the time BVALID rises.

**Rejected push.** If the FIFO is full and no pop happens in the same clock, the write gets SLVERR
and OVERFLOW is set.

**Pop.**
1. AR handshake: the head byte is copied into RDATA. If the FIFO is not empty, `pop_pending` is set.
2. RVALID is held; RDATA does not change.
3. R handshake: `fifo_pop = pop_pending & RVALID & RREADY` removes one byte.

Only one read is outstanding, so the head cannot be removed by anyone else in between.

**Clear.** A CTRL write with bit 1 set flushes the FIFO on the commit clock. It also cancels
`pop_pending`: a DATA_OUT read that was waiting still returns its captured byte, but does not
remove a byte pushed after the clear.

**Same-clock cases.**
- DATA_OUT address accepted on the clock a byte enters an empty FIFO: the read sees empty (SLVERR).
- DATA_OUT address accepted on the clock of a clear: the read returns the old byte, nothing is popped.
- UNDERFLOW set and FIFO clear on the same clock: the clear wins.

## Testbench results (30 Nov 2026, Vivado 2025.2 xsim, command line)

| Testbench | Purpose | Tests | Checks | Errors | Sim time |
|-----------|---------|-------|--------|--------|----------|
| `tb/tb_sync_fifo.v` | waveform demo | 8 steps | 228 | 0 | 660 ns |
| `tb/tb_axi4_lite_slave.v` | waveform demo | 1 write, 1 read | 67 | 0 | 170 ns |
| `tb/tb_sync_fifo_full.v` | full regression | 12 | 12183 | 0 | 23580 ns |
| `tb/tb_axi4_lite_slave_full.v` | full regression | 32 | 8536 | 0 | 14340 ns |

With 27 bugs planted one at a time in copies of the RTL, the full tests caught all 27.
The demo tests caught only some (FIFO 4 of 8, AXI4-Lite 3 of 19), so use the full tests
to verify changes.

"Checks" counts individual assertions, including per-clock monitor checks.
