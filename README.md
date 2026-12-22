# Golden-Free Hardware Trojan Detection in an AXI4-Lite Memory Controller

Run-time, golden-free hardware Trojan detection on a PYNQ-Z2 (Zynq-7000, 100 MHz).
An AXI4-Lite slave with a 16-entry FIFO is instrumented with eight ring-oscillator (RO)
sensors. Four research Trojans (T1-T4) can be switched on. A Gaussian mixture model (GMM)
trained only on clean data from the same chip scores every sample, and a FIFO read-back
check covers the Trojan that changes data but not power.

RV College of Engineering, Bengaluru, Department of ECE (Experiential Learning).
Team: Nikhil Kumar, Aman Soni, Mohammad Asif, Annem Ganith Reddy, Aditya Narayan Tiwari.
Mentor: Dr. S. Praveen.

## Repository layout

| Folder | Contents |
|--------|----------|
| `rtl/` | Verilog: AXI4-Lite slave, register bank, sync FIFO, RO sensors and scan control, Trojans, monitor |
| `tb/` | Testbenches: AXI4-Lite, FIFO, CDC protocol, RO monitor, system, Trojans, live replay |
| `sim/` | Waveform configs and PowerShell scripts for regression and fault injection |
| `constraints/` | RO sensor placement constraints (Tcl) |
| `scripts/` | Vivado Tcl: build, variants, XSA export, power estimate, schematics, first power-on |
| `sw/` | Processing-system collection firmware (`ps_collect.c`) |
| `python/` | UART collection, GMM model, evaluation, live detection, dashboards |
| `ip_repo_v2/` | Packaged IP |
| `reports/` | Synthesis, implementation, simulation, model and evaluation outputs |
| `data/` | Simulated and hardware sample data (files over 20 MB are omitted) |
| `docs/` | Architecture notes and register map |
| `report/`, `poster/`, `presentation/` | Project report, poster and slides, with their build scripts |
| `animation/` | Browser animation of the system |

## Tools

Vivado 2025.2 (Vitis for the PS firmware), Python 3 (numpy, scikit-learn, matplotlib, pyserial), PYNQ-Z2 board.

## Reproducing

1. Simulate: see `sim/README_simulation.txt` or run `sim/run_all.ps1`.
2. Build the bitstream with the Tcl in `scripts/` (for example `build_system.tcl`).
3. Collect samples over UART with `python/collect_uart.py`, then train and evaluate with `python/gmm_model.py` and `python/evaluate_hardware.py`.
4. Run live detection with `python/detect_live.py` and `python/dashboard_live.py`.

## Not included

Vivado project databases, build caches, backup folders, trained model binaries (`*.joblib`),
the demo video and raw logs over 20 MB. They are too large for a normal GitHub repo.
