# System architecture (final)

Decision of the project owner: **GMM anomaly detection runs on the PC in Python.**

```
 PYNQ-Z2 programmable logic                ARM Cortex-A9                 PC (Python)
 +--------------------------------+   AXI  +-----------------------+ UART0  +---------------------------+
 | T1-T4 research Trojans         | -----> | ps_collect.c          | -----> | collect_uart.py  (check,  |
 | 8 ring-oscillator sensors      |  GP0   | - runs conditions     | 115200 |   store CSV + raw log)    |
 | counters, held snapshot,       | 0x43C1 | - FIFO workload       |        | preprocess.py (features)  |
 | flags, Trojan status (monitor) | 0000   | - reads XADC temp/VCC |        | gmm_model.py (train)      |
 +--------------------------------+        | - prints D,... lines  |        | evaluate_hardware.py      |
                                           +-----------------------+        | detect_live.py (scoring)  |
                                                                            +---------------------------+
```

| Item | Where | File |
|---|---|---|
| Trojans, sensors, counters, monitor registers | PL | `rtl/`, built into `bd_pynqz2_v2` |
| Experiment control, XADC, UART output | ARM | `sw/ps_collect.c` |
| Parsing, checksum, CSV | PC | `python/collect_uart.py` |
| Features, GMM, threshold, 3-of-5 filter | PC | `python/preprocess.py`, `python/gmm_model.py` |
| Training and report on real data | PC | `python/evaluate_hardware.py` |
| Scoring a stream | PC | `python/detect_live.py` |
| FIFO read-back check (T4 data alarm) | ARM + PC | `sw/ps_collect.c` (fifo_bad, fifo_checked), `python/identify.py` |
| Which Trojan is present (T1..T4) | PC | `python/identify.py` (needs labelled Trojan data) |

Not present and not planned: any GMM or detection logic in Verilog. The monitor has no detection
or parameter registers. The max-component score in `gmm_model.py` (written for a hardware version)
is unused by the PC flow.

The earlier Stage A specification and audit text that mention FPGA-side GMM are superseded by
this document.
