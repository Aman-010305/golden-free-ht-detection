// PYNQ-Z2 board, Zynq XC7Z020 package and the die floorplan with the project's RTL blocks.
// Positions of the 8 RO sensors and the payload regions A/B/C come from the constraints
// (FINAL_PROJECT_20261209/constraints/ro_sensors.tcl, reports/placement_variants). The placement
// of the controller blocks and the PS outline is schematic (marked as such in the inspector).
import * as THREE from 'three';
import { std, glowMat, box, label, canvasTex, radialTex, Flow, arc, COL, TROJAN_COL, hdrBasic } from './util.js';

const BOARD_W = 22, BOARD_D = 15, BOARD_T = 0.16;
export const DIE = 3.2;
// slice coordinates (XC7Z020 PL, X 0..113, Y 0..149) -> die-local x/z
export const sx = (x) => -0.75 + (x / 113) * 2.25;
export const sz = (y) => 1.45 - (y / 149) * 2.9;

export const MODULE_INFO = {
  ps: { t: 'Processing System (ARM Cortex-A9)', rtl: 'Zynq PS7 hard block · sw/ps_collect.c', d: 'Runs the firmware: AXI4-Lite writes/reads, FIFO workload, arms or forces Trojans with key 0x7A5C, reads the sensor snapshot and sends checksummed D-records over UART0 at 115,200 baud.', p: 'measured' },
  axi: { t: 'AXI4-Lite slave', rtl: 'rtl/axi4_lite_slave.v', d: 'AW/W/B write and AR/R read channels with VALID/READY handshakes. Registers: CTRL 0x00, DIN 0x08, DOUT 0x0C, CFG 0x14, MODE 0x18. GP0 at 100 MHz.', p: 'simulated' },
  reg: { t: 'Register bank', rtl: 'rtl/register_bank.v', d: 'Holds control, configuration and mode registers written by the ARM; DIN writes push into the FIFO, DOUT reads pop from it.', p: 'simulated' },
  fifo: { t: 'Synchronous FIFO 16 × 8', rtl: 'rtl/sync_fifo.v', d: '16-entry, 8-bit FIFO. Push on DIN write, pop on DOUT read; level, full and overflow flags feed the Trojan triggers.', p: 'simulated' },
  tctrl: { t: 'Trojan controller', rtl: 'rtl/trojan_ctrl.v', d: 'One state machine per Trojan: 0 DISARMED → 1 ARMED → 2 TRIGGERED → 3 ACTIVE → 4 EXPIRED. Arming or forcing needs key 0x7A5C in CFG.', p: 'simulated' },
  mon: { t: 'RO scan monitor', rtl: 'rtl/monitor_axi_slave.v · rtl/ro_scan_ctrl.v', d: 'Enables one ring oscillator at a time and counts its edges for 2^16 clocks in a 24-bit counter; the 8 counts form one sample (snapshot + status word).', p: 'measured' },
  t1: { t: 'Trojan T1 · toggle bank', rtl: 'rtl/trojan_toggle_bank.v (4097 FF)', d: 'Trigger: data 0xDE then 0xAD pushed into the FIFO. Payload: 4096 flip-flops toggling every clock → extra current, local voltage drop.', p: 'measured' },
  t2: { t: 'Trojan T2 · toggle bank', rtl: 'rtl/trojan_toggle_bank.v (4097 FF)', d: 'Trigger: 32nd accepted FIFO pop. Payload: a second 4096-FF toggle bank (power).', p: 'measured' },
  t3: { t: 'Trojan T3 · BRAM hammer', rtl: 'rtl/trojan_bram_hammer.v (32 BRAM36, 309 LUT)', d: 'Trigger: 4th FIFO overflow. Payload: continuous reads/writes of 32 block RAMs → power and heat.', p: 'measured' },
  t4: { t: 'Trojan T4 · data corruption', rtl: 'in the FIFO data path (trojan_ctrl.v, t4_hit)', d: 'Trigger: 0x5A pushed while FIFO level ≥ 8. Payload: flips bit 0 of the next 4 pushes. Changes data, not power: caught by the FIFO read-back check.', p: 'measured' },
  pblock: { t: 'Payload region (pblock)', rtl: 'pb_payload', d: 'Where the Trojan payloads are placed. Position A: SLICE X26–65, Y0–74 · B: X70–109, Y84–149 · C: X70–109, Y0–74.', p: 'measured' },
  fabric: { t: 'Programmable logic (PL) fabric', rtl: 'XC7Z020: 53,200 LUT · 106,400 FF · 140 BRAM36', d: 'Tile grid drawn schematically. Used by this design: 1,840 LUT (3.5 %), 10,237 FF (9.6 %), 32 BRAM36 (23 %). Timing met at 100 MHz (WNS +0.920 ns).', p: 'measured' },
};
const RO_SITES = [[36, 30], [36, 50], [54, 30], [54, 50], [80, 100], [100, 130], [80, 20], [100, 60]];
export const POS_RECTS = [
  { x: [26, 65], y: [0, 74] }, { x: [70, 109], y: [84, 149] }, { x: [70, 109], y: [0, 74] },
];

function pcbTexture() {
  return canvasTex(2048, 1400, (g, W, H) => {
    g.fillStyle = '#0a1d1b'; g.fillRect(0, 0, W, H);
    // copper pours / traces under solder mask
    const rnd = mulberry(7);
    g.lineCap = 'round';
    for (let i = 0; i < 520; i++) {
      g.strokeStyle = `rgba(${60 + rnd() * 30},${120 + rnd() * 40},${100 + rnd() * 30},${0.18 + rnd() * 0.18})`;
      g.lineWidth = 1 + rnd() * 3;
      let x = rnd() * W, y = rnd() * H;
      g.beginPath(); g.moveTo(x, y);
      for (let s = 0; s < 4; s++) {
        if (rnd() < 0.5) x += (rnd() - 0.5) * 420; else y += (rnd() - 0.5) * 300;
        g.lineTo(x, y);
      }
      g.stroke();
    }
    // vias
    for (let i = 0; i < 900; i++) {
      g.fillStyle = 'rgba(190,170,110,0.45)';
      g.beginPath(); g.arc(rnd() * W, rnd() * H, 2.2, 0, 7); g.fill();
    }
    // silkscreen
    g.fillStyle = 'rgba(235,240,235,0.85)';
    g.font = 'bold 64px Segoe UI'; g.fillText('PYNQ-Z2', 1480, 1290);
    g.font = '28px Segoe UI';
    g.fillText('ZYNQ XC7Z020-1CLG400C', 1480, 1335);
    g.strokeStyle = 'rgba(235,240,235,0.7)'; g.lineWidth = 3;
    g.strokeRect(830, 520, 390, 390); // Zynq outline
    g.font = '22px Consolas';
    ['J1', 'J2', 'JA', 'JB', 'SW0', 'SW1', 'BTN0-3', 'LD0-3', 'PROG/UART', 'HDMI IN', 'HDMI OUT', 'ETH'].forEach((s, i) => {
      g.fillText(s, 80 + (i * 163) % 1900, 70 + Math.floor(i / 6) * 1230);
    });
  });
}
function mulberry(a) { return () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }

export function createBoard({ name = 'trojan', trojans = true } = {}) {
  const group = new THREE.Group();
  group.name = 'board-' + name;
  const top = BOARD_T;

  // PCB
  const pcbMat = new THREE.MeshStandardMaterial({ map: pcbTexture(), roughness: 0.42, metalness: 0.15 });
  const edge = std(0x0c2420, 0.6, 0.1);
  const pcb = new THREE.Mesh(new THREE.BoxGeometry(BOARD_W, BOARD_T, BOARD_D), [edge, edge, pcbMat, edge, edge, edge]);
  pcb.position.y = BOARD_T / 2; pcb.castShadow = pcb.receiveShadow = true;
  group.add(pcb);

  const metal = std(0xc9ccd2, 0.28, 1.0);
  const black = std(0x101215, 0.55, 0.1);
  const gold = std(0xd8b25a, 0.3, 1.0);
  const add = (m, x, y, z) => { m.position.set(x, top + y, z); group.add(m); return m; };

  // standoffs + mounting holes
  for (const [x, z] of [[-10.3, -6.8], [10.3, -6.8], [-10.3, 6.8], [10.3, 6.8]]) {
    const so = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.22, 0.62, 16), metal);
    so.position.set(x, -0.31, z); so.castShadow = true; group.add(so);
    const ring = new THREE.Mesh(new THREE.TorusGeometry(0.28, 0.06, 8, 24), gold);
    ring.rotation.x = Math.PI / 2; add(ring, x, 0.005, z);
  }
  // connectors
  add(box(2.4, 1.5, 2.6, metal), -9.6, 0.75, -4.6);                 // Ethernet RJ45
  add(box(1.7, 0.65, 1.5, metal), -9.9, 0.33, -0.4);                // HDMI in
  add(box(1.7, 0.65, 1.5, metal), -9.9, 0.33, 1.6);                 // HDMI out
  add(box(1.4, 1.5, 1.5, metal), -9.9, 0.75, 4.6);                  // USB host
  const usb = add(box(0.9, 0.32, 0.75, metal), -6.2, 0.16, -7.1);   // micro-USB PROG/UART
  add(box(1.2, 1.0, 1.6, black), 9.9, 0.5, -5.9);                   // power jack
  for (const x of [6.2, 7.4]) add(new THREE.Mesh(new THREE.CylinderGeometry(0.35, 0.35, 1.0, 20), black), x, 0.35, -7.0).rotation.x = Math.PI / 2; // audio
  // header rows (Arduino + RPi + Pmod)
  const pinGeo = new THREE.BoxGeometry(0.07, 0.55, 0.07);
  const pins = new THREE.InstancedMesh(pinGeo, gold, 220);
  let pi = 0;
  const m4 = new THREE.Matrix4();
  const header = (x0, z0, nx, nz, step = 0.26) => {
    const h = box(nx * step, 0.32, nz * step, black); add(h, x0 + (nx - 1) * step / 2, 0.16, z0 + (nz - 1) * step / 2);
    for (let i = 0; i < nx; i++) for (let j = 0; j < nz; j++) if (pi < 220) {
      m4.makeTranslation(x0 + i * step, top + 0.45, z0 + j * step); pins.setMatrixAt(pi++, m4);
    }
  };
  header(-6.0, 6.4, 10, 1); header(-2.6, 6.4, 8, 1); header(0.6, 6.4, 8, 1); header(3.8, 6.4, 6, 1);
  header(8.9, -3.4, 2, 20); header(2.6, -6.9, 6, 2); header(-1.6, -6.9, 6, 2);
  pins.count = pi; group.add(pins);
  // DDR3, flash, regulators, crystal
  const ddr = add(box(2.2, 0.16, 1.2, std(0x141518, 0.45, 0.2)), 4.4, 0.08, -2.2);
  add(box(0.9, 0.12, 0.7, std(0x141518, 0.45, 0.2)), 4.0, 0.06, 1.2);
  for (const [x, z] of [[-4.5, -4.8], [-3.6, -4.8], [-2.7, -4.8], [6.5, 3.0]]) add(box(0.55, 0.22, 0.55, std(0x1a1a1a, 0.5, 0.3)), x, 0.11, z);
  add(box(0.6, 0.18, 0.35, metal), -3.0, 0.09, 2.6);
  // buttons, switches, LEDs
  for (let i = 0; i < 4; i++) {
    add(box(0.5, 0.18, 0.5, std(0x2b2b2b, 0.6)), 1.5 + i * 0.85, 0.09, 4.9);
    add(new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.16, 0.12, 16), std(0x7a7f88, 0.4, 0.3)), 1.5 + i * 0.85, 0.24, 4.9);
    const led = add(box(0.2, 0.08, 0.12, glowMat(COL.green, 1.6)), 1.5 + i * 0.85, 0.04, 4.2);
    led.userData.led = true;
  }
  for (let i = 0; i < 2; i++) add(box(0.4, 0.3, 0.8, std(0x1c3d7a, 0.5)), -1.2 + i * 0.6, 0.15, 4.8);
  // SMD passives scattered around the SoC
  const pas = new THREE.InstancedMesh(new THREE.BoxGeometry(0.14, 0.06, 0.08), std(0x6b5a3a, 0.5, 0.4), 420);
  const rnd = mulberry(name === 'trojan' ? 3 : 3);
  let pc = 0;
  for (let i = 0; i < 2000 && pc < 420; i++) {
    const x = (rnd() - 0.5) * 18, z = (rnd() - 0.5) * 12;
    if (Math.abs(x) < 2.4 && Math.abs(z) < 2.4) continue;
    if (x > 3.0 && x < 5.8 && z > -3.0 && z < -1.4) continue;
    if (x < -8 || z > 6 || z < -6.4 || x > 8.4) continue;
    const r = rnd() < 0.5 ? 0 : Math.PI / 2;
    m4.makeRotationY(r).setPosition(x, top + 0.03, z);
    pas.setMatrixAt(pc++, m4);
  }
  pas.count = pc; pas.castShadow = true; group.add(pas);

  // Zynq package + die
  const chip = createChip(name, trojans);
  chip.group.position.set(0, top, 0);
  group.add(chip.group);

  const usbWorld = new THREE.Vector3(-6.2, top + 0.16, -7.5);
  return { group, chip, usbLocal: usbWorld, ddr, labelsAnchor: new THREE.Vector3(0, top, 0) };
}

function createChip(name, withTrojans) {
  const g = new THREE.Group();
  // substrate + solder-ball hint
  const sub = box(4.4, 0.14, 4.4, std(0x1d2a22, 0.55, 0.2));
  sub.position.y = 0.07; g.add(sub);
  const subEdge = box(4.46, 0.02, 4.46, std(0xb48a3c, 0.35, 1.0)); subEdge.position.y = 0.01; g.add(subEdge);
  // capacitors on the substrate ring
  const capGeo = new THREE.BoxGeometry(0.12, 0.05, 0.07);
  const caps = new THREE.InstancedMesh(capGeo, std(0x8c7a52, 0.4, 0.6), 48);
  const m4 = new THREE.Matrix4();
  for (let i = 0; i < 48; i++) {
    const side = i % 4, k = Math.floor(i / 4) - 5.5;
    const p = [[k * 0.33, -2.0], [k * 0.33, 2.0], [-2.0, k * 0.33], [2.0, k * 0.33]][side];
    m4.makeTranslation(p[0], 0.165, p[1]); caps.setMatrixAt(i, m4);
  }
  g.add(caps);

  // die
  const die = new THREE.Group();
  die.position.y = 0.17;
  g.add(die);
  const dieBase = box(DIE, 0.05, DIE, std(0x16202c, 0.28, 0.75));
  dieBase.position.y = -0.025; die.add(dieBase);
  const handles = buildDie(die, withTrojans);

  // heat-spreader lid
  const lidTex = canvasTex(1024, 1024, (c, W, H) => {
    const gr = c.createLinearGradient(0, 0, W, H);
    gr.addColorStop(0, '#b9bec6'); gr.addColorStop(0.5, '#dfe3e8'); gr.addColorStop(1, '#a9aeb6');
    c.fillStyle = gr; c.fillRect(0, 0, W, H);
    c.fillStyle = 'rgba(20,24,30,0.85)';
    c.font = 'bold 92px Segoe UI'; c.fillText('ZYNQ', 120, 330);
    c.font = '60px Segoe UI'; c.fillText('XC7Z020', 120, 440);
    c.font = '44px Consolas'; c.fillText('CLG400  -1C', 120, 520);
    c.font = '38px Segoe UI'; c.fillText(name === 'golden' ? 'golden build · no Trojans' : 'HT-detect build · bitstream A', 120, 860);
    c.beginPath(); c.arc(130, 130, 28, 0, 7); c.fill();
  });
  const lidMat = new THREE.MeshStandardMaterial({ map: lidTex, metalness: 0.9, roughness: 0.32, transparent: true });
  const lid = new THREE.Mesh(new THREE.BoxGeometry(4.0, 0.18, 4.0), [std(0xb0b5bc, 0.3, 1), std(0xb0b5bc, 0.3, 1), lidMat, std(0xb0b5bc, 0.3, 1), std(0xb0b5bc, 0.3, 1), std(0xb0b5bc, 0.3, 1)]);
  lid.castShadow = true;
  lid.position.y = 0.26;
  g.add(lid);
  const chipLabel = label('<b>Zynq-7000 XC7Z020</b><span>ARM Cortex-A9 PS + programmable logic</span>', 'lbl big');
  chipLabel.position.set(0, 1.0, -2.3);
  g.add(chipLabel);

  return { group: g, die, lid, lidMats: lid.material, label: chipLabel, ...handles };
}

function moduleBlock(parent, id, x0, x1, z0, z1, color, h = 0.035, extra = {}) {
  const w = x1 - x0, d = z1 - z0;
  const mat = new THREE.MeshStandardMaterial({ color: new THREE.Color(color).multiplyScalar(0.18), emissive: color, emissiveIntensity: 0.25, roughness: 0.45, metalness: 0.3, transparent: true, opacity: 1 });
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
  m.position.set((x0 + x1) / 2, h / 2 + (extra.y || 0), (z0 + z1) / 2);
  m.castShadow = true; m.receiveShadow = true;
  m.userData = { id, info: MODULE_INFO[id] };
  const edges = new THREE.LineSegments(new THREE.EdgesGeometry(m.geometry), new THREE.LineBasicMaterial({ color: new THREE.Color(color).multiplyScalar(1.6), transparent: true, opacity: 0.9 }));
  m.add(edges);
  parent.add(m);
  return { mesh: m, mat, edges, color: new THREE.Color(color), base: 0.25 };
}

function buildDie(die, withTrojans) {
  const modules = {};
  const pickables = [];
  const labels = [];
  const addLabel = (html, x, y, z, cls = 'lbl') => { const l = label(html, cls); l.position.set(x, y, z); die.add(l); labels.push(l); return l; };

  // ---- PL fabric: instanced CLB tiles, BRAM and DSP columns ----
  const cols = 40, rows = 52;
  const tileGeo = new THREE.BoxGeometry(2.25 / cols * 0.82, 0.012, 2.9 / rows * 0.8);
  const tileMat = new THREE.MeshStandardMaterial({ color: 0x1b3550, roughness: 0.5, metalness: 0.5, emissive: 0x0d2a44, emissiveIntensity: 0.4 });
  const tiles = new THREE.InstancedMesh(tileGeo, tileMat, cols * rows);
  const m4 = new THREE.Matrix4();
  const c = new THREE.Color();
  const bramCols = [7, 17, 27, 35], dspCols = [12, 30];
  let n = 0;
  for (let i = 0; i < cols; i++) for (let j = 0; j < rows; j++) {
    const x = -0.75 + (i + 0.5) * 2.25 / cols, z = -1.45 + (j + 0.5) * 2.9 / rows;
    m4.makeTranslation(x, 0.006, z); tiles.setMatrixAt(n, m4);
    if (bramCols.includes(i)) c.setHex(0x5a2a6e); else if (dspCols.includes(i)) c.setHex(0x1f5a5a); else c.setHSL(0.58, 0.45, 0.16 + ((i * 7 + j * 13) % 5) * 0.012);
    tiles.setColorAt(n++, c);
  }
  tiles.receiveShadow = true;
  tiles.userData = { id: 'fabric', info: MODULE_INFO.fabric };
  die.add(tiles); pickables.push(tiles);
  const fabricLabel = addLabel('<b>Programmable logic (PL)</b><span>CLB · BRAM · DSP columns (schematic)</span>', 0.4, 0.25, -1.62);

  // I/O pad ring
  const pads = new THREE.InstancedMesh(new THREE.BoxGeometry(0.05, 0.012, 0.05), std(0xd8b25a, 0.3, 1), 4 * 30);
  let pn = 0;
  for (let s = 0; s < 4; s++) for (let k = 0; k < 30; k++) {
    const u = -1.5 + k * (3.0 / 29);
    const p = [[u, -1.56], [u, 1.56], [-1.56, u], [1.56, u]][s];
    m4.makeTranslation(p[0], 0.006, p[1]); pads.setMatrixAt(pn++, m4);
  }
  die.add(pads);

  // ---- PS (hard block) ----
  modules.ps = moduleBlock(die, 'ps', -1.52, -0.86, -1.5, 0.62, COL.amber, 0.05);
  pickables.push(modules.ps.mesh);
  const core = std(0x3a2c10, 0.4, 0.6, { emissive: COL.amber, emissiveIntensity: 0.35 });
  for (const [x, z, w, d] of [[-1.36, -1.25, 0.26, 0.36], [-1.04, -1.25, 0.26, 0.36], [-1.2, -0.72, 0.54, 0.4], [-1.2, -0.2, 0.54, 0.3], [-1.2, 0.3, 0.54, 0.4]]) {
    const b = box(w, 0.03, d, core); b.position.set(x, 0.065, z); die.add(b);
  }
  const lblPS = addLabel('<b>Processing System</b><span>ARM Cortex-A9 · firmware ps_collect.c</span>', -1.2, 0.32, -1.2, 'lbl gold');

  // ---- controller blocks (placement schematic) ----
  modules.axi = moduleBlock(die, 'axi', -0.74, -0.4, -1.0, -0.55, COL.cyan);
  modules.reg = moduleBlock(die, 'reg', -0.74, -0.4, -0.48, -0.15, COL.cyan);
  modules.fifo = moduleBlock(die, 'fifo', -0.34, -0.02, -1.0, -0.55, COL.blue);
  modules.tctrl = moduleBlock(die, 'tctrl', -0.34, -0.02, -0.48, -0.15, COL.red);
  modules.mon = moduleBlock(die, 'mon', -0.74, -0.4, 0.06, 0.44, COL.green);
  for (const k of ['axi', 'reg', 'fifo', 'tctrl', 'mon']) pickables.push(modules[k].mesh);
  const lblAxi = addLabel('<b>axi4_lite_slave</b>', -0.57, 0.2, -1.08);
  const lblReg = addLabel('register_bank', -0.57, 0.16, -0.31);
  const lblFifo = addLabel('<b>sync_fifo</b><span>16 × 8</span>', -0.18, 0.2, -1.08);
  const lblT = addLabel('trojan_ctrl', -0.18, 0.16, -0.31, 'lbl red');
  const lblMon = addLabel('<b>ro_scan_ctrl</b><span>monitor_axi_slave</span>', -0.57, 0.2, 0.5, 'lbl green');

  // FIFO slots (16 cells) on top of the FIFO block
  const slotMat = new THREE.MeshStandardMaterial({ color: 0x0b1a33, emissive: COL.cyan, emissiveIntensity: 0.05 });
  const slots = [];
  for (let i = 0; i < 16; i++) {
    const s = box(0.028, 0.012, 0.36, slotMat.clone(), false);
    s.position.set(-0.32 + 0.0185 * (i + 0.5), 0.042, -0.775);
    die.add(s); slots.push(s);
  }

  // ---- RO sensors ----
  const ros = [];
  RO_SITES.forEach(([x, y], k) => {
    const gx = sx(x), gz = sz(y);
    const base = box(0.07, 0.03, 0.11, std(0x0f2430, 0.4, 0.5, { emissive: COL.cyan, emissiveIntensity: 0.3 }));
    base.position.set(gx, 0.015, gz);
    base.userData = { id: 'ro' + k, info: { t: `RO${k} · ring oscillator`, rtl: 'rtl/ro_sensor.v · rtl/ro_cell.v', d: `1 NAND + 6 inverter LUTs at SLICE_X${x}Y${y} (constraints/ro_sensors.tcl). Runs at ≈113–126 MHz; counted for 2^16 clocks (≈40,000 counts). ${k < 4 ? 'Inside payload region A.' : 'Outside region A.'}`, p: 'measured' } };
    die.add(base); pickables.push(base);
    const ringMat = hdrBasic(COL.cyan, 2.2, { transparent: true });
    const ring = new THREE.Mesh(new THREE.TorusGeometry(0.055, 0.009, 8, 40), ringMat);
    ring.rotation.x = Math.PI / 2; ring.position.set(gx, 0.075, gz);
    die.add(ring);
    const dot = new THREE.Mesh(new THREE.SphereGeometry(0.014, 10, 8), hdrBasic(0xffffff, 4));
    die.add(dot);
    const l = addLabel(`RO${k}`, gx, 0.16, gz, 'lbl mono');
    ros.push({ base, ring, ringMat, dot, label: l, x: gx, z: gz, phase: k * 0.7 });
  });

  // ---- payload region (pblock) + Trojans ----
  const pblock = new THREE.Group();
  die.add(pblock);
  const pbMat = new THREE.MeshBasicMaterial({ color: COL.red, transparent: true, opacity: 0.08, depthWrite: false });
  const pbPlane = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), pbMat);
  pbPlane.rotation.x = -Math.PI / 2; pbPlane.position.y = 0.016;
  pbPlane.userData = { id: 'pblock', info: MODULE_INFO.pblock };
  pblock.add(pbPlane); pickables.push(pbPlane);
  const pbEdge = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(1, 0.06, 1)), new THREE.LineDashedMaterial({ color: 0xff6070, dashSize: 0.04, gapSize: 0.03, transparent: true }));
  pbEdge.position.y = 0.03; pbEdge.computeLineDistances(); pblock.add(pbEdge);
  const lblPb = label('<b>Payload region</b><span>position A</span>', 'lbl red'); lblPb.position.set(0, 0.32, 0); pblock.add(lblPb); labels.push(lblPb);

  const trojans = [];
  if (withTrojans) {
    // T1/T2 toggle banks (instanced FFs), T3 BRAM hammer (32 BRAMs); laid out in unit coords, scaled with the pblock
    const tb = (id, k, u0, u1, v0, v1, nx, ny, geoH) => {
      const grp = new THREE.Group(); pblock.add(grp);
      const blk = moduleBlock(grp, id, u0, u1, v0, v1, TROJAN_COL[k], 0.02, { y: 0.0 });
      pickables.push(blk.mesh);
      const cells = new THREE.InstancedMesh(new THREE.BoxGeometry((u1 - u0) / nx * 0.6, geoH, (v1 - v0) / ny * 0.6), new THREE.MeshBasicMaterial({ color: 0xffffff }), nx * ny);
      let q = 0;
      for (let i = 0; i < nx; i++) for (let j = 0; j < ny; j++) {
        m4.makeTranslation(u0 + (i + 0.5) * (u1 - u0) / nx, 0.02 + geoH / 2, v0 + (j + 0.5) * (v1 - v0) / ny);
        cells.setMatrixAt(q, m4); cells.setColorAt(q++, new THREE.Color(0x200000));
      }
      grp.add(cells);
      const heat = new THREE.Mesh(new THREE.PlaneGeometry((u1 - u0) * 2.2, (v1 - v0) * 2.2), new THREE.MeshBasicMaterial({ map: radialTex(k === 2 ? '200,100,255' : '255,90,50'), transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false }));
      heat.rotation.x = -Math.PI / 2; heat.position.set((u0 + u1) / 2, 0.05, (v0 + v1) / 2);
      grp.add(heat);
      const lbl = label(`<b>T${k + 1}</b>`, 'lbl red'); lbl.position.set((u0 + u1) / 2, 0.14, (v0 + v1) / 2); grp.add(lbl); labels.push(lbl);
      return { k, id, blk, cells, heat, lbl, n: nx * ny };
    };
    trojans.push(tb('t1', 0, -0.46, -0.04, -0.46, -0.05, 10, 8, 0.012));
    trojans.push(tb('t2', 1, 0.04, 0.46, -0.46, -0.05, 10, 8, 0.012));
    trojans.push(tb('t3', 2, -0.46, 0.46, 0.05, 0.46, 8, 4, 0.04));
    // T4 lives in the FIFO data path
    const t4 = moduleBlock(die, 't4', -0.11, -0.03, -0.53, -0.47, TROJAN_COL[3], 0.03);
    pickables.push(t4.mesh);
    const l4 = addLabel('<b>T4</b><span>in FIFO path</span>', -0.07, 0.15, -0.4, 'lbl green');
    trojans.push({ k: 3, id: 't4', blk: t4, lbl: l4, cells: null, heat: null });
  }

  // IR-drop rings (illustrative)
  const irRings = [];
  for (let i = 0; i < 3; i++) {
    const r = new THREE.Mesh(new THREE.RingGeometry(0.9, 1.0, 64), new THREE.MeshBasicMaterial({ color: new THREE.Color(COL.orange).multiplyScalar(2), transparent: true, opacity: 0, side: THREE.DoubleSide, depthWrite: false, blending: THREE.AdditiveBlending }));
    r.rotation.x = -Math.PI / 2; r.position.y = 0.03;
    pblock.add(r); irRings.push(r);
  }
  const lblIR = label('local supply droop · <i>illustrative</i>', 'lbl gold'); lblIR.position.set(0, 0.05, 0.62); pblock.add(lblIR); labels.push(lblIR);

  // ---- wires / data paths (die-local) ----
  const v = (x, z, y = 0.05) => new THREE.Vector3(x, y, z);
  const flows = {
    psAxi: new Flow(arc(v(-0.86, -0.78), v(-0.74, -0.78), 0.06), { color: COL.cyan, n: 4, radius: 0.006, size: 0.016 }),
    axiReg: new Flow(arc(v(-0.57, -0.55), v(-0.57, -0.48), 0.04), { color: COL.cyan, n: 3, radius: 0.006, size: 0.016 }),
    regFifo: new Flow(arc(v(-0.4, -0.32), v(-0.25, -0.55), 0.08), { color: COL.cyan, n: 6, radius: 0.006, size: 0.016 }),
    regT: new Flow(arc(v(-0.4, -0.3), v(-0.34, -0.3), 0.05), { color: COL.red, n: 3, radius: 0.006, size: 0.016 }),
    monReg: new Flow(arc(v(-0.57, 0.06), v(-0.57, -0.15), 0.07), { color: COL.green, n: 6, radius: 0.006, size: 0.016 }),
    psUart: new Flow(arc(v(-1.3, 0.62), v(-1.55, 1.5), 0.08), { color: COL.green, n: 6, radius: 0.006, size: 0.016 }),
    tPay: new Flow(arc(v(-0.18, -0.15), v(0.15, 0.7), 0.25), { color: COL.red, n: 8, radius: 0.006, size: 0.016 }),
  };
  for (const f of Object.values(flows)) die.add(f.group);
  const roFlows = ros.map((r) => {
    const f = new Flow(arc(v(-0.4, 0.25), v(r.x, r.z), 0.18), { color: COL.green, n: 5, radius: 0.004, size: 0.012, tubeOpacity: 0.25 });
    die.add(f.group); return f;
  });

  return {
    modules, pickables, labels, ros, roFlows, pblock, pbPlane, pbMat, pbEdge, lblPb, trojans, irRings, lblIR, flows, slots, tiles,
    dieLabels: { fabricLabel, lblPS, lblAxi, lblReg, lblFifo, lblT, lblMon },
  };
}

// place the payload region at a blend between positions (0=A,1=B,2=C)
export function placePblock(chip, pos) {
  const a = Math.floor(Math.min(1.999, Math.max(0, pos)));
  const t = pos - a;
  const r0 = POS_RECTS[a], r1 = POS_RECTS[Math.min(2, a + 1)];
  const L = (p, q) => p + (q - p) * t;
  const x0 = sx(L(r0.x[0], r1.x[0])), x1 = sx(L(r0.x[1], r1.x[1]));
  const z0 = sz(L(r0.y[1], r1.y[1])), z1 = sz(L(r0.y[0], r1.y[0]));
  chip.pblock.position.set((x0 + x1) / 2, 0, (z0 + z1) / 2);
  const w = x1 - x0, d = z1 - z0;
  chip.pbPlane.scale.set(w, d, 1);
  chip.pbEdge.scale.set(w, 1, d);
  for (const tr of chip.trojans) if (tr.k < 3) tr.blk.mesh.parent.scale.set(w, 1, d);
  for (const r of chip.irRings) r.scale.set(w * 0.5, d * 0.5, 1);
  // keep labels unscaled: they are children of the pblock group itself
  return { w, d };
}
