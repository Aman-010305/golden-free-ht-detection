
## 2026-12-10
- Live run replayed in Vivado xsim (tb_live_replay, live_to_sim.py): which Trojan detected, alarms and RTL states in one waveform; 0 sim/board mismatches.
- Positions B, C and Trojan-free golden programmed and measured on the board (variant_session.ps1, variant_compare.py): detection 0.998-1.0 at every position, false alarms <= 0.0003; real golden chip comparison added.
- Dashboard fixes: encoding crash on board reset, recalibration on firmware start, /api/save.

## 2026-12-09 (later)
- Dashboard: manual activation, circuit view with Trojan marks, real floorplan, simulation and golden panels; interactive firmware; tb_trojan_all; golden_compare.py; position variants B/C and golden built, not programmed.


## 2026-12-10 - Trojan vs golden replay in Vivado, GMM output in the waveform
- tb/tb_live_replay.v: `-d GOLDEN` builds the RTL without Trojans; new signals gmm_score_view_x10, gmm_threshold_x10, gmm_below_threshold (threshold read from live_n.mem line 2).
- python/live_to_sim.py: `--golden`, `--threshold` (default from models/gmm.joblib).
- sim/wave_live_replay.tcl: GMM section; sim/live_compare.wcfg: compact view with the GMM score as an analog trace (hold, -620..0, threshold line -154).
- Replays: Trojan chip 20261210_121354 (14,144 samples, 0 mismatches), golden chip 20261210_120623 (15,483 samples, 0 mismatches).
- python/plot_gmm_trojan_vs_golden.py -> reports/figures/gmm_trojan_vs_golden.png; Vivado captures in reports/figures/vivado_live_{trojan,golden}_chip_gmm.jpg.
- Presentation: 20 slides; refined problem statement, "PYNQ board" wording, two new results slides.


## 2026-12-11 - 3D simulation (animation/)
- animation/: interactive Three.js + GSAP 3D animation of the project, 10 scenes (~130 s), built from docs/Simulation_Animation_Master_Prompt.md. Scrubbable timeline, step mode, explore mode with the recorded board samples, module inspector.
- python/export_animation_data.py -> animation/data/{run_trojan,run_golden,meta}.json from the 20261210 board runs and reports.
- .claude/launch.json: static server on port 8123. Start: python -m http.server 8123 --directory animation.
- Presentation slide 15: Trojan-chip T2 alarm corrected from 99.8 % to 61.4 % (fast 3-of-5 alarm, same definition as the other rows); 99.8 % holds only with the slow 3-of-20 alarm, now stated on the slide and in the notes.
- animation: spoken narration with subtitles (19 lines, offline Windows voice Zira) synced to the timeline; python/make_narration.py generates animation/audio/*.wav and data/narration.json and checks every clip fits its slot. Start screen (sound needs a click), M / T keys. Fixed the control bar pushing its right-hand buttons off-screen.
