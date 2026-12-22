# Register Map

All registers are 32 bits wide. The default `ADDR_WIDTH` is 8, giving a 256-byte address window.

| Address | Name       | Access | Reset value  | Purpose                              |
|---------|------------|--------|--------------|--------------------------------------|
| 0x00    | CTRL       | RW     | 0x0000_0000  | Enable and clear controls            |
| 0x04    | STATUS     | RO     | 0x0000_0004  | Controller and FIFO status           |
| 0x08    | DATA_IN    | RW     | 0x0000_0000  | Writing pushes one byte into the FIFO |
| 0x0C    | DATA_OUT   | RO     | (empty)      | Reading pops the oldest byte         |
| 0x10    | FIFO_LEVEL | RO     | 0x0000_0000  | FIFO occupancy, 0 to 16              |
| 0x14    | TROJAN_CFG | RW     | 0x0000_0000  | Trojan configuration                 |
| 0x18    | ACT_MODE   | RW     | 0x0000_0000  | Trojan activation mode               |

## Bit fields

### 0x00 CTRL

| Bits | Name       | Access | Description |
|------|------------|--------|-------------|
| 0    | ENABLE     | RW     | Controller enable. Drives the `ctrl_enable` output. Does **not** gate the FIFO. |
| 1    | FIFO_CLEAR | W1     | Empties the FIFO and clears OVERFLOW and UNDERFLOW. Pulses `ctrl_clear`. Reads 0. |
| 2    | CNT_CLEAR  | W1     | One-clock pulse on `ctrl_cnt_clear`. No counters exist yet. Reads 0. |
| 31:3 | Reserved   | -      | Reads 0, writes ignored. |

All fields are in byte 0, so they change only when `WSTRB[0]` is 1.
Every such write also updates ENABLE: to clear the FIFO and stay enabled, write `0x3`.

### 0x04 STATUS

| Bits | Name         | Description |
|------|--------------|-------------|
| 0    | BUSY         | A write transaction is in progress (address or data received, or response not yet accepted). |
| 1    | FIFO_FULL    | FIFO holds 16 bytes. |
| 2    | FIFO_EMPTY   | FIFO holds no bytes. |
| 3    | OVERFLOW     | Sticky. A push was rejected because the FIFO was full. |
| 4    | UNDERFLOW    | Sticky. DATA_OUT was read while the FIFO was empty. |
| 5    | CONFIG_VALID | TROJAN_CFG and ACT_MODE have both been written (any WSTRB bit set) since reset. |
| 31:6 | Reserved     | 0 |

OVERFLOW and UNDERFLOW are cleared by reset or CTRL.FIFO_CLEAR. CONFIG_VALID is cleared only by reset.

**Changed from Step 1:** bit 0 was ENABLED, bit 1 BUSY, bit 2 FIFO_EMPTY, bit 3 FIFO_FULL.
ENABLED is no longer in STATUS; read CTRL bit 0 instead.

### 0x08 DATA_IN

- A write with `WSTRB[0] = 1` pushes `WDATA[7:0]` into the FIFO.
- A write with `WSTRB[0] = 0` pushes nothing.
- If the FIFO is full, the write gets SLVERR, nothing changes, and OVERFLOW is set.
- The register itself stays readable and returns the last accepted write (byte strobes apply).
  Reading it does not touch the FIFO. FIFO_CLEAR does not clear it.
- Drives the `data_in` output.

### 0x0C DATA_OUT

- Returns the oldest byte in bits 7:0; bits 31:8 are 0.
- The byte is removed when the read data is accepted (`RVALID && RREADY`), once per read.
- If the FIFO is empty when the address is accepted, the read returns 0 with SLVERR,
  sets UNDERFLOW and removes nothing.

### 0x10 FIFO_LEVEL

Bits 4:0 give the number of bytes stored (0 to 16). A byte being read from DATA_OUT is still
counted until its R handshake.

### 0x14 TROJAN_CFG

Plain read/write storage, byte-writable. Drives `trojan_cfg`. No bit fields are defined yet.

### 0x18 ACT_MODE

Plain read/write storage, byte-writable. Drives `act_mode`. No mode encodings are defined yet.

## Access rules

| Access                                | Response | Effect |
|---------------------------------------|----------|--------|
| Read of a mapped register             | OKAY     | Returns the register (DATA_OUT also pops) |
| Read of DATA_OUT, FIFO empty          | SLVERR   | RDATA = 0, UNDERFLOW set |
| Write to a RW register                | OKAY     | Updates the bytes selected by WSTRB |
| Write to DATA_IN, FIFO full           | SLVERR   | Nothing changes, OVERFLOW set |
| Write with WSTRB = 0000               | OKAY     | Nothing changes |
| Write to a RO register                | SLVERR   | Nothing changes |
| Write to 0x1C or above                | SLVERR   | Nothing changes |
| Read of 0x1C or above                 | SLVERR   | RDATA = 0 |

Address bits [1:0] are ignored. All `ADDR_WIDTH` bits are decoded.

## Addition (1 December 2026): Trojan fields and monitor

The offsets, access types and read-back values above are unchanged. When the slave is built with
`TROJAN_INCLUDE = 1`, bits of `TROJAN_CFG` (0x14) and `ACT_MODE` (0x18) also control the research
Trojans; see [Trojan_Design.md](Trojan_Design.md). With the default 0 they remain plain storage.
The sensor registers are in a second slave; see [Sensor_Architecture.md](Sensor_Architecture.md).
