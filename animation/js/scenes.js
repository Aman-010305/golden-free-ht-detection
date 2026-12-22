// Scene list, captions, camera path and state tracks. Everything here is a pure function of
// the timeline time t, so any scene can be replayed, scrubbed or stepped in either direction.
import * as THREE from 'three';
import { track, window01, smooth } from './util.js';
import { BAY } from './bays.js';

export const DURATION = 130;
export const SCENES = [
  { n: 1, start: 0, title: 'Introduction', badge: 'mixed', text: 'A PYNQ-Z2 board with a Zynq-7000 XC7Z020: ARM processor + programmable logic. Inside it: an AXI4-Lite memory controller with four hidden hardware Trojans and eight ring-oscillator sensors.' },
  { n: 2, start: 10, title: 'SoC and AXI4-Lite controller', badge: 'simulated', text: 'The ARM firmware drives the controller over AXI4-Lite (GP0, 100 MHz). A write uses AW + W and returns B; a read uses AR and returns R. DIN writes push into the 16 × 8 FIFO. Register values are the real firmware sequence.' },
  { n: 3, start: 25.2, title: 'Hidden hardware Trojans', badge: 'simulated', text: 'Four Trojans sit in the controller. Each is a state machine in trojan_ctrl.v: dormant until armed with key 0x7A5C, then fired by a rare trigger. Natural triggers verified in simulation (14/14) and on the board (22/22).' },
  { n: 4, start: 40, title: 'Trojan payloads', badge: 'mixed', text: 'T1 and T2 toggle 4096 flip-flops each, T3 hammers 32 block RAMs: extra current and a local supply droop (glow = illustrative). T4 changes data, not power: it flips bit 0 of the next four pushes (RTL behaviour).' },
  { n: 5, start: 55, title: 'Ring-oscillator sensing', badge: 'measured', text: 'Each sensor is a 7-LUT ring (1 NAND + 6 inverters). The scan monitor counts one ring at a time for 2^16 clocks (≈ 40,000 counts). When T1 switches nearby the rings slow down — below: the measured counts of the live run as T1 is turned on.' },
  { n: 6, start: 70, title: 'Samples to the PC', badge: 'measured', text: 'The ARM reads each 8-count snapshot and sends it as a checksummed D-record over UART at 115,200 baud. The PC parses it and scores it with the Gaussian Mixture Model.' },
  { n: 7, start: 80, title: 'Golden-free GMM detection', badge: 'measured', text: 'The GMM is learned from 200 clean samples of this same chip — no golden chip. With T1 on, samples land far outside the clean cluster, the score falls below −15.45 and the 3-of-5 filter raises the alarm. T4 leaves the score unchanged; the FIFO read-back check catches it.' },
  { n: 8, start: 95, title: 'Trojan chip vs. golden chip', badge: 'simulated', text: 'Both live runs replayed in Vivado xsim with the same commands. On the Trojan chip each Trojan arms and the score drops; the golden chip has nothing to arm and its score stays flat. 0 mismatches between board and RTL in both runs.' },
  { n: 9, start: 110, title: 'Moving the Trojans (A, B, C)', badge: 'measured', text: 'The payload region was placed in three regions and each bitstream measured on the board. Detection stays 99.8–100 %, and the most-affected sensor follows the Trojan. Bars: measured mean RO shift with T1 on at that position.' },
  { n: 10, start: 120, title: 'Summary', badge: 'mixed', text: 'ARM → AXI4-Lite → controller → Trojans → RO sensors → UART → PC detector. Limits: one board, Trojans mostly forced on by command, and a Trojan that never activates is not detected.' },
];
SCENES.forEach((s, i) => { s.end = i + 1 < SCENES.length ? SCENES[i + 1].start : DURATION; });
export const STEPS = [0, 6, 10, 14.5, 18, 21, 25.2, 29, 31.5, 34, 36.5, 38.5, 40, 44, 47, 50.5, 55, 58.2, 61, 66, 70, 75, 80, 83, 89, 95, 98, 106.5, 110, 113, 116.5, 120, 125, DURATION];
export const CUTS = [18, 25.2, 29, 40, 55, 61, 80, 95];

export function sceneAt(t) {
  let s = SCENES[0];
  for (const x of SCENES) if (t >= x.start - 1e-6) s = x;
  return s;
}

// ---------------- camera ----------------
const V = (x, y, z) => new THREE.Vector3(x, y, z);
const B = (bay, x, y, z) => bay.clone().add(V(x, y, z));
const DIEY = 0.33;
const CAM = [
  [0, V(34, 24, 44), V(0, 0, 0)],
  [6, V(20, 11, 22), V(0, 0, -2)],
  [9, V(7, 6, 8), V(0, 0.3, 0)],
  [10.5, V(3.0, 4.6, 4.4), V(0, DIEY, 0)],
  [12.5, V(0.5, 4.6, 3.4), V(-0.1, DIEY, 0)],
  [14.5, V(-1.7, 2.3, 0.6), V(-1.0, DIEY, -0.45)],
  [16.6, V(1.0, 3.3, 2.1), V(-0.4, DIEY, -0.6)],
  [17.999, V(0.9, 3.1, 1.9), V(-0.4, DIEY, -0.6)],
  [18, B(BAY.axi, -4, 24, 40), B(BAY.axi, 2, 0.5, 1)],
  [25.199, B(BAY.axi, 6, 20, 36), B(BAY.axi, 3, 1, 1)],
  [25.2, V(0.9, 2.6, 2.7), V(0.0, DIEY, 0.2)],
  [28.999, V(1.3, 2.0, 2.3), V(0.1, DIEY, 0.25)],
  [29, B(BAY.fsm, -3, 34, 46), B(BAY.fsm, 0, 0, 1)],
  [39.999, B(BAY.fsm, 5, 30, 42), B(BAY.fsm, 0, 0, 1)],
  [40, V(0.8, 1.9, 2.4), V(0.15, DIEY, 0.6)],
  [44, V(1.5, 1.6, 1.9), V(0.15, DIEY, 0.6)],
  [47.5, V(-0.5, 1.8, 2.2), V(0.15, DIEY, 0.6)],
  [50.5, V(0.7, 2.1, 0.9), V(-0.2, DIEY, -0.6)],
  [54.999, V(0.5, 1.9, 0.8), V(-0.2, DIEY, -0.6)],
  [55, B(BAY.ro, 0, 20, 27), B(BAY.ro, 0, 1, 0.5)],
  [60.999, B(BAY.ro, -7, 15, 23), B(BAY.ro, 0, 1.5, 0.5)],
  [61, V(0.4, 4.0, 3.1), V(0.2, DIEY, 0)],
  [69.5, V(1.1, 3.0, 2.7), V(0.2, DIEY, 0.1)],
  [72.5, V(-4, 5, 6), V(-1, 0.3, -1.5)],
  [75.5, V(-10, 6, 1), V(-4, 0.5, -7)],
  [78.5, V(3, 7, 7), V(0, 4, -12)],
  [79.999, V(2.5, 6.5, 5.5), V(0, 4.4, -12)],
  [80, B(BAY.gmm, 20, 15, 28), B(BAY.gmm, 0, 2.5, 0)],
  [94.999, B(BAY.gmm, -16, 14, 29), B(BAY.gmm, 0, 2.5, 0)],
  [95, V(0, 40, 52), V(0, 2, 0)],
  [97.5, V(0, 50, 60), V(0, 13, -6)],
  [109.5, V(2, 48, 58), V(0, 13, -6)],
  [112, V(0.3, 4.4, 2.5), V(0.2, DIEY, 0.05)],
  [119.5, V(0.6, 4.2, 2.6), V(0.2, DIEY, 0.05)],
  [122, V(6, 7, 9), V(0, 0.3, 0)],
  [126, V(22, 16, 26), V(0, 1, -3)],
  [130, V(28, 19, 32), V(0, 1, -3)],
];
const ease = (u) => u * u * (3 - 2 * u);
export function cameraAt(t, pos, tgt) {
  let i = 1;
  while (i < CAM.length - 1 && t > CAM[i][0]) i++;
  const a = CAM[i - 1], b = CAM[i];
  const u = t <= a[0] ? 0 : t >= b[0] ? 1 : ease((t - a[0]) / (b[0] - a[0]));
  pos.lerpVectors(a[1], b[1], u);
  tgt.lerpVectors(a[2], b[2], u);
}

// ---------------- state tracks ----------------
const tr = {
  boardIn: track([[0, 0], [3, 1, 'out']]),
  lid: track([[8, 0], [10.2, 1]]),
  trojanReveal: track([[25.6, 0], [27.6, 1]]),
  split: track([[95, 0], [97.5, 1], [110, 1], [111.6, 0]]),
  pos: track([[110, 0], [113, 0], [114.6, 1], [116.5, 1], [118.1, 2], [119.8, 2], [121, 0]]),
  fsm: [
    track([[29, 0], [30.6, 0], [31.6, 1], [32.6, 1], [33.3, 2], [34.0, 3]]),
    track([[29, 0], [30.6, 0], [31.6, 1], [34.6, 1], [35.3, 2], [36.0, 3]]),
    track([[29, 0], [30.6, 0], [31.6, 1], [36.6, 1], [37.3, 2], [38.0, 3]]),
    track([[29, 0], [30.6, 0], [31.6, 1], [38.2, 1], [38.8, 2], [39.4, 3]]),
  ],
  // measured-data cursors (sample index)
  curT: track([[61, 2950], [70, 3650, 'lin'], [80, 4300, 'lin'], [83, 2950], [88.9, 3950, 'lin'], [89, 11500, 'step'], [94.9, 12300, 'lin'], [95, 0], [98, 0], [108, 14143, 'lin']]),
  curG: track([[98, 0], [108, 15482, 'lin']]),
};

export function stateAt(t) {
  const S = {};
  S.t = t;
  S.scene = sceneAt(t);
  S.fade = Math.max(0, ...CUTS.map((c) => 1 - Math.abs(t - c) / 0.5));
  S.boardIn = tr.boardIn(t);
  S.title = window01(t, 0.8, 8.6, 1.0);
  S.end = smooth(124.5, 126, t);
  S.lid = tr.lid(t);
  S.trojanReveal = t >= 25.2 ? tr.trojanReveal(t) : 0;
  S.split = tr.split(t);
  S.pos = tr.pos(t);
  S.hi = {
    ps: window01(t, 12.6, 15.0) + window01(t, 120, 130),
    fabric: window01(t, 11.0, 13.0),
    axi: window01(t, 15.0, 18.0) + window01(t, 70.5, 73.5) + window01(t, 120, 130),
    reg: window01(t, 15.0, 18.0) + window01(t, 120, 130),
    fifo: window01(t, 15.5, 18.0) + window01(t, 50.5, 55) + window01(t, 120, 130),
    tctrl: window01(t, 26, 29) + window01(t, 120, 130),
    mon: window01(t, 61, 72) + window01(t, 120, 130),
  };
  // flows on the die
  S.flow = {
    psAxi: window01(t, 15, 18) + window01(t, 70, 76) + window01(t, 120, 130),
    axiReg: window01(t, 15.3, 18) + window01(t, 70, 76) + window01(t, 120, 130),
    regFifo: window01(t, 15.6, 18) + window01(t, 120, 130),
    regT: window01(t, 26, 29) + window01(t, 120, 130),
    tPay: window01(t, 26.5, 29) + window01(t, 40, 50) + window01(t, 120, 130),
    monReg: window01(t, 64, 76) + window01(t, 120, 130),
    psUart: window01(t, 71, 79) + window01(t, 120, 130),
    ro: window01(t, 61.5, 76) + window01(t, 120, 130),
    cable: window01(t, 72, 80) + window01(t, 120, 130),
  };
  // payload demo on the die (scene 4): per-Trojan payload / armed
  S.pay = [window01(t, 41, 44.4, 0.4), window01(t, 44.2, 47.6, 0.4), window01(t, 47.4, 50.6, 0.4), window01(t, 50.8, 54.8, 0.3)];
  S.armedDemo = t >= 40 && t < 55 ? 1 : 0;
  S.t4Flip = t >= 51 && t < 55 ? Math.min(3, Math.floor((t - 51) / 1.0)) : -1;
  S.ir = t >= 40 && t < 51 ? Math.max(S.pay[0], S.pay[1], S.pay[2]) : 0;
  // bays
  S.axiBay = t >= 18 && t < 25.2;
  S.axiU = t - 18.4;
  S.fsmBay = t >= 29 && t < 40;
  S.fsm = tr.fsm.map((f) => f(t));
  S.keyGlow = window01(t, 30.4, 32.2, 0.3);
  S.roBay = t >= 55 && t < 61;
  S.roTrojan = smooth(58.0, 58.8, t);
  S.roWindow = ((t - 55) % 1.5) / 1.5;
  S.gmmBay = t >= 80 && t < 95;
  S.gmmCal = smooth(80.6, 82.2, t);
  S.gmmStream = t >= 83 ? 1 : 0;
  // data-driven parts
  S.dataT = (t >= 61 && t < 95) || (t >= 95 && t < 110);
  S.curT = tr.curT(t);
  S.curG = tr.curG(t);
  S.goldenData = t >= 95 && t < 110;
  S.sigMode = t >= 110 && t < 120;
  S.replay = window01(t, 97, 110, 0.4);
  S.shots = t >= 106.5 && t < 110;
  S.fsmDash = (t >= 29 && t < 40);
  S.payDash = (t >= 40 && t < 55);
  return S;
}
