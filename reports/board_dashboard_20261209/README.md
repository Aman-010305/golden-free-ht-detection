# Board status dashboard (2026-12-09)

`python/board_dashboard.py` + `python/board_dashboard.html`: a separate, local web dashboard (http://127.0.0.1:47654, no internet needed). It does not replace `dashboard_live.py` (the matplotlib window that also writes the report and graphs); both use the same scoring pipeline. Only one program can own COM6.

Start (live):
```
cd python
python board_dashboard.py --port COM6 --board pynqz2_1 --auto-start
D:\Xilinx_Vivado\2025.2\Vivado\bin\xsdb.bat scripts\run_demo.tcl        (second terminal, from the project root)
```
Replay of a recorded stream (clearly labelled REPLAYED DATA on the page): `python board_dashboard.py --from-log ..\data\hardware\raw\demo_raw_pilot_20261209.log --board pynqz2_1`. Options: `--activation natural` (label for the natural-trigger firmware), `--no-browser`, `--http-port`.

What it shows
* Source badge (REAL FPGA DATA live UART / REPLAYED DATA), link state and age of the last record, port, samples, invalid records.
* The PYNQ-Z2 with the data path PL sensors, AXI, ARM, UART0, PC; die temperature and VCCINT (XADC).
* FPGA floorplan: the 8 RO sensors at their slice sites (constraints/ro_sensors.tcl), the Trojan payload region (pblock pb_payload), each sensor coloured by its deviation in sigma from its own normal baseline (learned only from samples the detector calls normal; needs 30 normal samples).
* Trojans T1-T4: DISARMED / ARMED / PAYLOAD ACTIVE from the hardware status bits in each UART record.
* Detector: GMM status, 3-of-5 alarm, slow 3-of-20 alarm, likely Trojan (identification model), T4 FIFO data check; banner NORMAL / ANOMALY / ALARM; RO0-RO7 traces, score vs threshold with alarm periods, event log, alarm rates per scheduled condition.
* Each run saves `raw.log` and `scores.csv` in `data/hardware/runs/<time>_board/`.

Measured versus inferred (stated on the page)
* Measured: RO counts, temperature, VCCINT, the hardware armed / payload-active flags, the FIFO read-back check.
* Inferred: GMM anomaly, identification ("likely"), sensor deviation in sigma.
* Not claimed: the dashboard does not locate a Trojan from the sensors. The Trojan region shown is where the design was placed. Sensors RO1-RO3 and RO0 inside it and RO4-RO7 outside it all move when T1 or T3 is active (a global effect on the shared supply), so the sensor pattern alone does not point to a place.

Evidence: `live_T1_active.jpg` (real board, T1 payload active, 83 s into a run, forced), `live_T4_fifo_alarm_end_of_run.jpg` (real board: T4 payload active, sensors normal, FIFO check raises the alarm), `REPLAY_T2_example.jpg` (replay, labelled). Test: replay of the recorded stream, then two live runs on the board with the rebuilt bitstream; 1800 samples scored, 0 invalid records in the first full live run.
Limitations: forced activation unless `--activation natural` with the natural firmware; one board; the baseline sigma is not a calibrated statistic.
