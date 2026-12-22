# Detection run report

- Source: **REAL FPGA DATA (live UART COM6, board pynqz2_1)**
- Port: COM6   Board label: pynqz2_1
- Model: `C:\RVCE\AXI4_Lite_Slave_RTL_Design_and_Simulation\reports\hardware_model_calibrated_block\gmm.joblib`  threshold -15.447, filter 3 of 5
- Calibration: `C:\RVCE\AXI4_Lite_Slave_RTL_Design_and_Simulation\reports\hardware_model_calibrated_block\calibration.json` (first calibration samples are not scored), re-calibration tau 10000
- Trojan activation method: NATURAL trigger sequence (FORCE bit 0), performed by the ARM firmware
- Calibration samples (not scored): 200; scored: 1400; fault/count skipped: 0; bad checksum: 0; bad field count: 0; non-numeric: 0

| scheduled condition | scored | alarm rate (3 of 5) | slow alarm rate (3 of 20) | raw anomaly rate | T4 FIFO data alarm rate | most common 'likely' text |
|---|---|---|---|---|---|---|
| normal | 200 | 0.000 | 0.000 | 0.000 | 0.000 | - |
| T1 | 400 | 0.000 | 0.000 | 0.005 | 0.000 | none of T1-T4 (unknown cause) (2) |
| T2 | 400 | 0.000 | 0.000 | 0.010 | 0.000 | none of T1-T4 (unknown cause) (4) |
| T4 | 400 | 0.000 | 0.000 | 0.003 | 0.000 | none of T1-T4 (unknown cause) (1) |

Read with care: an anomaly is not an identification. 'likely' comes from the identification model (T1-T3) and the FIFO read-back rule (T4). The scheduled condition is the firmware's ground truth.
Files: raw.log, scores.csv, dashboard.png, results.png in this folder.