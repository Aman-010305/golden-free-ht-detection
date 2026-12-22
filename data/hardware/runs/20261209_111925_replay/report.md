# Detection run report

- Source: **REPLAYED DATA (recorded real FPGA stream: demo_raw.log)**
- Port: none (replay)   Board label: pynqz2_1
- Model: `C:\RVCE\AXI4_Lite_Slave_RTL_Design_and_Simulation\reports\hardware_model_calibrated_block\gmm.joblib`  threshold -15.447, filter 3 of 5
- Calibration: `C:\RVCE\AXI4_Lite_Slave_RTL_Design_and_Simulation\reports\hardware_model_calibrated_block\calibration.json` (first calibration samples are not scored), re-calibration tau 10000
- Trojan activation method: FORCED by the ARM firmware on a schedule (not natural triggers)
- Calibration samples (not scored): 200; scored: 1800; fault/count skipped: 0; bad checksum: 0; bad field count: 0; non-numeric: 0

| scheduled condition | scored | alarm rate (3 of 5) | raw anomaly rate | T4 FIFO data alarm rate | most common 'likely' text |
|---|---|---|---|---|---|
| normal | 200 | 0.000 | 0.000 | 0.000 | - |
| T1 | 400 | 0.995 | 1.000 | 0.000 | T2, T3 (376); T2 (24) |
| T2 | 400 | 0.715 | 0.677 | 0.000 | T2, T3 (201); T2 (67); none of T1-T4 (unknown cause) (2) |
| T3 | 400 | 0.995 | 1.000 | 0.000 | T3 (400) |
| T4 | 400 | 0.010 | 0.040 | 1.000 | T4 (400) |

Read with care: an anomaly is not an identification. 'likely' comes from the identification model (T1-T3) and the FIFO read-back rule (T4). The scheduled condition is the firmware's ground truth.
Files: raw.log, scores.csv, dashboard.png, results.png in this folder.