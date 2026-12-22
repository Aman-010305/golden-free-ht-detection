# AXI4-Lite Slave Architecture (Phase 1)

## Block diagram

```
                 +------------------ axi4_lite_slave ------------------+
  AW channel --->| address holding reg --+                             |
  W  channel --->| data/strobe holding --+--> write --> register_bank  --> register outputs
  B  channel <---| response logic <-------- error          |  push_req, fifo_clear
                 |                                         v           |
  AR channel --->| address decode ----------------> sync_fifo (16 x 8) |
  R  channel <---| RDATA/RRESP regs <----------------- head, level     |
                 |      R handshake --> pop                            |
                 +-----------------------------------------------------+
```

| File | Role |
|------|------|
| `rtl/axi4_lite_slave.v` | AXI4-Lite handshakes, responses, FIFO control, STATUS |
| `rtl/register_bank.v`   | Register storage, byte strobes, address decode |
| `rtl/sync_fifo.v`       | 16-entry byte FIFO, see [FIFO_Architecture.md](FIFO_Architecture.md) |

## Parameters and signals

- `ADDR_WIDTH` (default 8, minimum 5). Data width is fixed at 32 bits. FIFO size is fixed at 16 x 8.
- Clock `s_axi_aclk`, rising edge.
- Reset `s_axi_aresetn`, active low, asynchronous assertion. Release it synchronously to the clock
  (in a block design, Processor System Reset does this). The slave does not contain a reset synchronizer.
- `s_axi_awprot` and `s_axi_arprot` are present for interface completeness and ignored.
- Extra outputs: `ctrl_enable`, `ctrl_clear`, `ctrl_cnt_clear`, `data_in`, `trojan_cfg`, `act_mode`.

## The VALID / READY handshake

A transfer happens on a rising clock edge where both VALID and READY are 1.

- The sender raises VALID with its information and holds both until the transfer happens.
- VALID must not wait for READY.
- In this slave, READY never depends combinationally on VALID.

## Write transaction

1. AWREADY and WREADY are high while the slave is idle.
2. The address (AW) and data (W) are accepted independently: same cycle, AW first, or W first.
3. On the clock after both are stored, the write is performed and BVALID is raised with BRESP.
4. BVALID and BRESP are held until BREADY is 1.
5. AWREADY and WREADY stay low until the response has been accepted.

```
cycle      0     1     2     3     4
AW/W   handshake  -     -     -     -
write     -    commit   -     -     -
BVALID    0     0       1     1     0
BREADY    0     0       0     1     0
```

## Read transaction

1. ARREADY is high while no read data is pending.
2. On the AR handshake the register value and response are captured.
3. RVALID rises on the next clock; RDATA and RRESP are held until RREADY is 1.
4. ARREADY stays low until then.
5. For DATA_OUT, the FIFO byte is removed on the R handshake, not before.

## Outstanding transactions and ordering

- At most one write and one read are in progress at a time.
- The read and write paths are separate: a stalled B channel does not block reads, and the reverse.
- If a read is accepted on the same clock that a write commits, the read sees the old state.
  Wait for BVALID before reading back.
- Held read data does not change if registers or the FIFO are written afterwards.

## Responses

| Code | Name   | Used when |
|------|--------|-----------|
| 00   | OKAY   | Successful access |
| 10   | SLVERR | Unmapped address, write to a read-only register, push when full, read of empty DATA_OUT |

## Behaviour in reset

BVALID, RVALID, AWREADY, WREADY and ARREADY are 0, writable registers and flags are 0, the FIFO is
empty, and any half-received transaction is discarded. READY signals rise on the first clock after
reset release.

## Not implemented yet

Hardware Trojans, Ring Oscillator sensors, performance monitoring and GMM detection.
