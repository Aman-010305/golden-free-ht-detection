# 3D simulation: Golden-Free Hardware Trojan Detection on PYNQ-Z2

An interactive 3D browser animation of the whole project. It runs about 130 seconds and has 10 scenes:

1. PYNQ-Z2 board
2. AXI4-Lite controller
3. Hidden Trojans T1–T4
4. Trojan payloads
5. Ring-oscillator sensing
6. UART link to the PC
7. GMM detection
8. Trojan chip vs. golden chip in Vivado
9. Payload positions A/B/C
10. Summary

The animation is built with Three.js 0.170 and GSAP 3.12. Both libraries are in `vendor/`, so it works offline.

## Run it

The page loads JSON data, so it must be served over HTTP. Opening `index.html` directly from disk does not work.

```powershell
python -m http.server 8123 --bind 127.0.0.1 --directory animation
```

Run this from the project folder, then open <http://127.0.0.1:8123/>. Use a recent Chrome or Edge with WebGL2.

Choose **▶ Start with narration** or **Start without sound**. Browsers only allow sound after a click, so the animation waits on this screen.

## Narration

A spoken explanation with subtitles runs alongside the scenes: 19 lines, about 2 minutes.

- **Sync:** the voice follows the timeline. Pause, seek, step, scene jumps and the speed menu all keep it in sync, and step mode speaks the part it plays.
- **Keys:** M turns the voice on/off and T turns subtitles on/off. Explore mode is silent.
- **Voice:** the offline Windows voice Microsoft Zira. The clips are in `audio/`, with their timings in `data/narration.json`.
- **Editing or re-recording:** change `LINES` in `python/make_narration.py` and run it again. The script refuses to write a clip that would run into the next line.

```powershell
python python/make_narration.py
```

```powershell
python python/make_narration.py --voice "Microsoft David Desktop" --rate 1
```

The first command uses the default voice. The second picks a different installed voice; the rate goes from −10 to 10.

## Controls

| Key / button | Action |
|---|---|
| Space, ▶ / ❚❚ | play / pause |
| M, 🔊 / T, CC | narration voice / subtitles on or off |
| S, *step* | play to the next step, then pause |
| ← / → | previous / next scene (scene chips jump directly) |
| Home, ⟲ | restart |
| speed menu | 0.25× – 2× |
| slider | scrub to any moment (every scene can be replayed) |
| C | cinematic camera on/off (dragging the view also turns it off) |
| E | **explore mode**: pick chip, Trojan window and position, then play or scrub the recorded samples |
| L / P / F | labels / side panels / full screen |
| mouse | orbit, zoom, pan; hover or click a block on the die to see its RTL file and role |

## Where the numbers come from

Every element carries a badge saying how it was made. All values come from this repository; none are invented.

| Badge | Content | Source |
|---|---|---|
| **MEASURED** | RO counts, GMM score, alarms, armed/payload bits, temperature, VCCINT (every sample) | `data/hardware/runs/20261210_121354_board` (Trojan chip, bitstream A) and the golden run, exported by `python/export_animation_data.py` into `animation/data/*.json` |
| **MEASURED** | position A/B/C signatures, detection rates, utilization, timing | `reports/placement_variants`, Vivado reports (via `data/meta.json`) |
| **RTL / SIM** | AXI register sequence, Trojan state machines, T4 bit flips | `rtl/*.v`, `tb/tb_live_replay.v`; Vivado xsim replay: 0 mismatches in both runs |
| **ILLUSTRATIVE** | supply-droop rings, heat glow, ring-oscillator speed in the close-up, block placement of the controller on the die | drawn for explanation only; labelled on screen |

RO sensor sites and the payload regions use the real SLICE coordinates from the constraints.

### Limits shown in the animation

- One board.
- In these runs the Trojans were mostly forced on by command.
- A Trojan that never activates is not detected.
- The board dashboard's Trojan identifier is not always right. In the Trojan run it labelled the T1 window "T2, T3". The animation shows its guess as a separate line ("identifier guess") under the alarm.

## Regenerate the data

```powershell
python python/export_animation_data.py
```

## Files

| Path | Content |
|---|---|
| `index.html`, `css/style.css` | page, panels, captions, controls |
| `js/main.js` | master GSAP timeline, per-frame update, controls, explore mode, inspector |
| `js/scenes.js` | scene list, captions, camera path, state tracks (all a function of time, so seeking is exact) |
| `js/board.js` | PYNQ-Z2 board, Zynq package, die floorplan, RO sensors, Trojans, payload region |
| `js/bays.js` | close-ups (AXI channels, Trojan state machines, ring oscillator, GMM space) and the PC |
| `js/dash.js` | side panels, RO bar chart, GMM trace, Vivado-style waveforms, PC screen |
| `js/data.js` | data loading, rolling clean baseline, PCA for the GMM view |
| `js/narration.js` | voice clips synced to the timeline, subtitles |
| `audio/`, `data/narration.json` | narration clips and their start times (from `python/make_narration.py`) |
| `js/world.js`, `js/util.js` | renderer, lights, bloom, helpers |
| `assets/` | Vivado xsim captures shown in scene 8 |
| `data/` | exported board data |
