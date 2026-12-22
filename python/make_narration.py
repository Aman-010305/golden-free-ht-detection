"""Generate the spoken narration for the 3D animation (animation/).

Each line has a start time on the animation timeline (seconds), the subtitle text, and the text actually
spoken (with pronunciation fixes). The voice is the offline Windows voice (System.Speech, default
"Microsoft Zira Desktop"), so nothing is sent anywhere. Output:
  animation/audio/nNN.wav        one clip per line (22.05 kHz, 16-bit mono)
  animation/data/narration.json  [{t, end, dur, file, text}], checked so no clip overruns the next line

Usage:  python python/make_narration.py [--voice "Microsoft David Desktop"] [--rate 1]
"""
import argparse
import json
import os
import subprocess
import tempfile
import wave

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ANIM = os.path.join(ROOT, "animation")
DURATION = 130.0

# (start time, subtitle, spoken text or None = same as subtitle)
LINES = [
    (0.9, "This is golden-free hardware Trojan detection on a PYNQ-Z2 board. Its Zynq chip has an ARM processor plus programmable logic.",
     "This is golden-free hardware Trojan detection, on a pink Z2 board. Its zink chip has an ARM processor, plus programmable logic."),
    (10.4, "Inside the chip, the ARM firmware drives our AXI4-Lite memory controller, with a register bank and a FIFO.",
     "Inside the chip, the ARM firmware drives our AXI four light memory controller, with a register bank and a FIFO buffer."),
    (18.4, "A write sends an address and data, and gets a response. Writing DIN pushes a byte into the FIFO.",
     "A write sends an address and data, and gets a response. Writing D-in pushes a byte into the FIFO."),
    (25.5, "Four hardware Trojans are hidden in this controller.", None),
    (29.4, "Each Trojan is a small state machine. It needs a secret key to arm, then waits for a rare trigger before its payload turns on.",
     "Each Trojan is a small state machine. It needs a secret key to arm, then waits for a rare trigger, before its payload turns on."),
    (40.4, "Trojans one and two toggle four thousand flip-flops each, drawing extra current.", None),
    (47.3, "Trojan three hammers 32 block RAMs.", "Trojan three hammers thirty-two block RAMs."),
    (50.7, "Trojan four flips data bits instead, using no extra power.", None),
    (55.2, "Each sensor is a ring of seven logic gates.", None),
    (58.4, "With Trojan one on, the ring slows down.", None),
    (61.6, "These are real board measurements. With Trojan one on, the nearest sensors drop by up to 165 counts.",
     "These are real board measurements. With Trojan one on, the nearest sensors drop by up to a hundred and sixty five counts."),
    (70.4, "Each set of eight counts goes over UART to the PC, where a Gaussian mixture model scores it.",
     "Each set of eight counts goes over the serial link to the PC, where a Gaussian mixture model scores it."),
    (80.4, "The model learns only from clean samples of this same chip.", None),
    (84.0, "With Trojan one on, samples land far from the clean cluster, raising the alarm.", None),
    (89.6, "Trojan four does not change the sensors, but the FIFO read-back check catches it.", None),
    (95.5, "Both live runs replayed in Vivado: the Trojan chip on the left, a golden chip on the right. Only the Trojan chip's score drops.",
     "Here both live runs are replayed in Vivado simulation: the Trojan chip on the left, and a golden chip on the right. Only the Trojan chip's score drops."),
    (106.7, "Board and simulation agreed on every sample.", None),
    (110.4, "We also moved the Trojans to three regions of the chip. Detection stayed above 99 percent, and the strongest sensor followed the Trojan.",
     "We also moved the Trojans to three regions of the chip. Detection stayed above ninety nine percent, and the strongest sensor followed the Trojan."),
    (120.4, "In summary: on-chip sensors and a model learned on the same chip detect active Trojans, with no golden chip needed.", None),
]

PS = r"""
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$s.SelectVoice($env:NAR_VOICE)
$s.Rate = [int]$env:NAR_RATE
$fmt = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(22050, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)
$jobs = Get-Content -Raw -Encoding UTF8 $env:NAR_JOBS | ConvertFrom-Json
foreach ($j in $jobs) {
  $s.SetOutputToWaveFile($j.out, $fmt)
  $s.Speak($j.say)
}
$s.SetOutputToNull()
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--voice", default="Microsoft Zira Desktop")
    ap.add_argument("--rate", type=int, default=1, help="System.Speech rate, -10..10")
    a = ap.parse_args()
    os.makedirs(os.path.join(ANIM, "audio"), exist_ok=True)
    jobs = [{"out": os.path.join(ANIM, "audio", f"n{i:02d}.wav"), "say": say or text} for i, (t, text, say) in enumerate(LINES)]
    with tempfile.TemporaryDirectory() as tmp:
        jf, pf = os.path.join(tmp, "jobs.json"), os.path.join(tmp, "say.ps1")
        json.dump(jobs, open(jf, "w", encoding="utf-8"))
        open(pf, "w", encoding="utf-8-sig").write(PS)
        env = dict(os.environ, NAR_VOICE=a.voice, NAR_RATE=str(a.rate), NAR_JOBS=jf)
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", pf], check=True, env=env)

    out, bad = [], []
    for i, (t, text, _) in enumerate(LINES):
        with wave.open(jobs[i]["out"]) as w:
            dur = w.getnframes() / w.getframerate()
        nxt = LINES[i + 1][0] if i + 1 < len(LINES) else DURATION
        if t + dur > nxt + 0.05:
            bad.append(f"line {i} at {t}s lasts {dur:.2f}s, overruns next line at {nxt}s by {t + dur - nxt:.2f}s")
        out.append({"t": t, "end": round(t + dur, 3), "dur": round(dur, 3), "file": f"audio/n{i:02d}.wav", "text": text})
        print(f"n{i:02d}  {t:6.1f}s  {dur:5.2f}s  free {nxt - t - dur:5.2f}s  {text[:60]}")
    json.dump({"voice": a.voice, "rate": a.rate, "lines": out}, open(os.path.join(ANIM, "data", "narration.json"), "w", encoding="utf-8"), indent=1)
    if bad:
        print("\n".join(["OVERRUN:"] + bad))
        raise SystemExit(1)
    print("narration.json written, all clips fit")


if __name__ == "__main__":
    main()
