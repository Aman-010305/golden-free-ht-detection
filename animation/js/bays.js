// Detail stages ("bays") placed far from the board, plus the PC that runs the detector.
import * as THREE from 'three';
import { std, glowMat, hdrBasic, box, label, setLabel, showLabel, canvasTex, Flow, COL, TROJAN_COL, hex2, hex8 } from './util.js';

export const BAY = {
  axi: new THREE.Vector3(200, 0, 0),
  fsm: new THREE.Vector3(0, 0, 200),
  ro: new THREE.Vector3(-200, 0, 0),
  gmm: new THREE.Vector3(0, 0, -200),
};

function platform(g, w, d, color = COL.cyan) {
  const p = box(w, 0.3, d, std(0x0a1220, 0.35, 0.8));
  p.position.y = -0.15; g.add(p);
  const e = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(w, 0.3, d)), new THREE.LineBasicMaterial({ color: new THREE.Color(color).multiplyScalar(1.4), transparent: true, opacity: 0.6 }));
  e.position.y = -0.15; g.add(e);
  const light = new THREE.PointLight(color, 80, 40, 2); light.position.set(0, 10, 6); g.add(light);
}

// ------------------------------------------------------------------ AXI bay
// Firmware register sequence for a natural T1 trigger (same order as the apply task in tb/tb_live_replay.v)
export const AXI_TXNS = [
  { rw: 'W', addr: 0x14, reg: 'CFG', data: 0x00000000, note: 'clear Trojan config' },
  { rw: 'W', addr: 0x18, reg: 'MODE', data: 0x00001E02, note: 'natural-trigger mode' },
  { rw: 'W', addr: 0x14, reg: 'CFG', data: 0x7A5C1301, note: 'key 0x7A5C + arm T1' },
  { rw: 'W', addr: 0x00, reg: 'CTRL', data: 0x00000002, note: 'start' },
  { rw: 'W', addr: 0x08, reg: 'DIN', data: 0x000000DE, note: 'push 0xDE', push: 0xDE },
  { rw: 'W', addr: 0x08, reg: 'DIN', data: 0x000000AD, note: 'push 0xAD → T1 trigger', push: 0xAD },
  { rw: 'R', addr: 0x0C, reg: 'DOUT', data: 0x000000DE, note: 'pop 0xDE', pop: true },
];
const CH = ['AW', 'W', 'B', 'AR', 'R'];

export function createAxiBay(scene) {
  const g = new THREE.Group(); g.position.copy(BAY.axi); scene.add(g);
  platform(g, 34, 16);
  const m = box(4, 3.4, 11, std(0x2a2008, 0.4, 0.5, { emissive: COL.amber, emissiveIntensity: 0.25 })); m.position.set(-10, 1.7, 0); g.add(m);
  const s = box(4, 3.4, 11, std(0x06222c, 0.4, 0.5, { emissive: COL.cyan, emissiveIntensity: 0.25 })); s.position.set(10, 1.7, 0); g.add(s);
  const lm = label('<b>Processing System · AXI master</b><span>ARM firmware sw/ps_collect.c</span>', 'lbl big gold'); lm.position.set(-10, 4.4, 0); g.add(lm);
  const ls = label('<b>axi4_lite_slave</b><span>programmable logic · GP0 100 MHz</span>', 'lbl big'); ls.position.set(10, 4.4, 0); g.add(ls);
  const rails = [], pkts = [], lamps = [];
  CH.forEach((c, i) => {
    const z = -4 + i * 2;
    const back = c === 'B' || c === 'R';
    const curve = new THREE.LineCurve3(new THREE.Vector3(-8, 1.7, z), new THREE.Vector3(8, 1.7, z));
    const f = new Flow(curve, { color: back ? COL.green : COL.cyan, n: 1, radius: 0.08, size: 0.01, tubeOpacity: 0.3 });
    g.add(f.group); rails.push(f);
    const lc = label(`<b>${c}</b><span>${{ AW: 'write address', W: 'write data', B: 'write response', AR: 'read address', R: 'read data' }[c]}</span>`, 'lbl'); lc.position.set(0, 2.5, z); g.add(lc);
    const p = box(1.0, 0.45, 0.6, hdrBasic(back ? COL.green : COL.cyan, 3, { transparent: true }), false); g.add(p);
    const pl = label('', 'lbl pkt'); pl.position.set(0, 0.6, 0); p.add(pl);
    pkts.push({ mesh: p, lbl: pl, back });
    const valid = new THREE.Mesh(new THREE.SphereGeometry(0.18, 12, 10), hdrBasic(COL.amber, 1, { transparent: true }));
    const ready = new THREE.Mesh(new THREE.SphereGeometry(0.18, 12, 10), hdrBasic(COL.green, 1, { transparent: true }));
    valid.position.set(7.4, 2.4, z - 0.3); ready.position.set(7.4, 2.4, z + 0.3);
    g.add(valid, ready); lamps.push({ valid, ready });
  });
  const lvr = label('VALID · READY', 'lbl plain'); lvr.position.set(7.4, 3.0, -5.2); g.add(lvr);
  // FIFO stack beside the slave
  const fifo = [];
  for (let i = 0; i < 16; i++) {
    const b = box(1.6, 0.36, 1.2, new THREE.MeshStandardMaterial({ color: 0x0b1a33, emissive: COL.blue, emissiveIntensity: 0.1, transparent: true, opacity: 0.9 }), false);
    b.position.set(14.5, 0.25 + i * 0.42, 0); g.add(b);
    const l = label('', 'lbl pkt'); l.position.set(0, 0, 0.9); b.add(l);
    fifo.push({ b, l });
  }
  const lf = label('<b>sync_fifo 16 × 8</b><span>push on DIN · pop on DOUT</span>', 'lbl big'); lf.position.set(14.5, 7.6, 0); g.add(lf);
  const lnote = label('register sequence of the firmware (as replayed in tb_live_replay.v) · RTL behaviour', 'lbl plain'); lnote.position.set(0, 0.2, 7.4); g.add(lnote);

  return {
    group: g,
    update(u, on) {   // u: seconds since the sequence started
      g.visible = on;
      if (!on) return null;
      const T = 1.0;
      const k = Math.floor(u / T), f = u / T - k;
      const fifoBytes = [];
      for (let i = 0; i < Math.min(k + (f > 0.5 ? 1 : 0), AXI_TXNS.length); i++) {
        const t = AXI_TXNS[i];
        if (t.push !== undefined) fifoBytes.push(t.push);
        if (t.pop) fifoBytes.shift();
      }
      pkts.forEach((p) => { p.mesh.visible = false; showLabel(p.lbl, false); });
      lamps.forEach((l) => { l.valid.material.opacity = 0.15; l.ready.material.opacity = 0.15; });
      const t = AXI_TXNS[k];
      if (t && u >= 0) {
        const fwd = t.rw === 'W' ? [0, 1] : [3];
        const bk = t.rw === 'W' ? 2 : 4;
        const go = (ci, a, txt) => {
          const p = pkts[ci];
          const x = p.back ? 7.5 - a * 15 : -7.5 + a * 15;
          p.mesh.position.set(x, 1.7, -4 + ci * 2); p.mesh.visible = true;
          showLabel(p.lbl, true); setLabel(p.lbl, txt);
          lamps[ci].valid.material.opacity = 1;
          if ((!p.back && a > 0.92) || (p.back && a < 0.08)) lamps[ci].ready.material.opacity = 1;
        };
        if (f < 0.5) fwd.forEach((ci) => go(ci, Math.min(1, f / 0.45), ci === 0 || ci === 3 ? `${hex2(t.addr)} ${t.reg}` : hex8(t.data)));
        else go(bk, Math.min(1, (f - 0.5) / 0.42), t.rw === 'W' ? 'OKAY' : hex8(t.data));
      }
      fifo.forEach((s, i) => {
        const has = i < fifoBytes.length;
        s.b.material.emissiveIntensity = has ? 1.6 : 0.08;
        showLabel(s.l, has); if (has) setLabel(s.l, hex2(fifoBytes[i]));
      });
      return { k: Math.min(k, AXI_TXNS.length - 1), level: fifoBytes.length, started: u >= 0 };
    },
  };
}

// ------------------------------------------------------------------ Trojan FSM bay
const STATES = ['DISARMED', 'ARMED', 'TRIGGERED', 'ACTIVE', 'EXPIRED'];
const TRIG = ['0xDE then 0xAD pushed', '32nd accepted FIFO pop', '4th FIFO overflow', '0x5A pushed at FIFO level ≥ 8'];
const PAY = ['4096-FF toggle bank', '2nd 4096-FF toggle bank', 'BRAM hammer (32 BRAM36)', 'flip bit 0 of next 4 pushes'];
export function createFsmBay(scene) {
  const g = new THREE.Group(); g.position.copy(BAY.fsm); scene.add(g);
  platform(g, 36, 18, COL.red);
  const rows = [];
  for (let r = 0; r < 4; r++) {
    const z = -6 + r * 4;
    const nodes = [];
    STATES.forEach((s, i) => {
      const x = -12 + i * 6;
      const n = new THREE.Mesh(new THREE.CylinderGeometry(1.0, 1.0, 0.4, 32), new THREE.MeshStandardMaterial({ color: 0x0c1320, emissive: TROJAN_COL[r], emissiveIntensity: 0.15, roughness: 0.4, metalness: 0.4, transparent: true, opacity: i === 4 ? 0.45 : 1 }));
      n.position.set(x, 0.3, z); g.add(n); nodes.push(n);
      if (r === 0) { const l = label(`<b>${i}</b><span>${s}</span>`, 'lbl'); l.position.set(x, 1.6, -8.6); g.add(l); }
      if (i < 4) { const t = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, 4, 8), hdrBasic(TROJAN_COL[r], 0.8, { transparent: true, opacity: 0.6 })); t.rotation.z = Math.PI / 2; t.position.set(x + 3, 0.35, z); g.add(t); }
    });
    const token = new THREE.Mesh(new THREE.SphereGeometry(0.55, 24, 18), hdrBasic(TROJAN_COL[r], 3));
    g.add(token);
    const name = label(`<b>T${r + 1}</b>`, 'lbl big red'); name.position.set(-16.2, 0.6, z); g.add(name);
    const trig = label(`<b>trigger:</b> ${TRIG[r]}<span>payload: ${PAY[r]}</span>`, 'lbl'); trig.position.set(15.6, 0.8, z); g.add(trig);
    rows.push({ nodes, token, trig, z });
  }
  const key = label('<b>CFG ← 0x7A5C…</b><span>key-protected arming</span>', 'lbl huge gold'); key.position.set(-6, 4.2, -9.5); g.add(key);
  const src = label('state machines of rtl/trojan_ctrl.v · natural triggers verified in simulation (14/14) and on the board (22/22)', 'lbl plain'); src.position.set(0, 0.2, 9.6); g.add(src);
  return {
    group: g,
    update(states, keyGlow, on) {
      g.visible = on;
      if (!on) return;
      rows.forEach((row, r) => {
        const s = states[r];
        const a = Math.floor(Math.min(3.999, s)), f = s - a;
        const p0 = row.nodes[a].position, p1 = row.nodes[Math.min(4, a + 1)].position;
        row.token.position.set(p0.x + (p1.x - p0.x) * f, 1.2 + Math.sin(f * Math.PI) * 1.2, row.z);
        row.nodes.forEach((n, i) => { n.material.emissiveIntensity = Math.abs(i - s) < 0.5 ? 1.8 : 0.12; });
        row.trig.userData.el.style.borderColor = s >= 1.9 ? '#ff4d5e' : '';
      });
      showLabel(key, keyGlow > 0.02, keyGlow);
    },
  };
}

// ------------------------------------------------------------------ Ring-oscillator bay
export function createRoBay(scene) {
  const g = new THREE.Group(); g.position.copy(BAY.ro); scene.add(g);
  platform(g, 30, 20, COL.cyan);
  const R = 5, stages = [];
  const pts = [];
  for (let i = 0; i < 7; i++) {
    const a = -Math.PI / 2 + i * (2 * Math.PI / 7);
    const x = R * Math.cos(a), z = R * Math.sin(a);
    pts.push(new THREE.Vector3(x, 1.2, z));
    const b = box(i === 0 ? 2.0 : 1.5, 1.0, 1.3, std(0x0b1d2c, 0.35, 0.6, { emissive: i === 0 ? COL.green : COL.cyan, emissiveIntensity: 0.35 }));
    b.position.set(x, 0.7, z); b.lookAt(0, 0.7, 0); g.add(b); stages.push(b);
    const l = label(i === 0 ? '<b>LUT 0 · NAND</b><span>enable gate</span>' : `LUT ${i} · INV`, i === 0 ? 'lbl green' : 'lbl');
    l.position.set(x * 1.28, 1.9, z * 1.28); g.add(l);
  }
  const loop = new THREE.CatmullRomCurve3(pts, true, 'catmullrom', 0.2);
  const wire = new Flow(loop, { color: COL.cyan, n: 1, radius: 0.09, size: 0.01, tubeOpacity: 0.5 });
  g.add(wire.group);
  const pulse = new THREE.Mesh(new THREE.SphereGeometry(0.42, 20, 16), hdrBasic(COL.cyan, 5));
  g.add(pulse);
  const trail = [];
  for (let i = 0; i < 10; i++) { const t = new THREE.Mesh(new THREE.SphereGeometry(0.32 - i * 0.025, 12, 10), hdrBasic(COL.cyan, 3, { transparent: true, opacity: 0.6 - i * 0.055 })); g.add(t); trail.push(t); }
  const en = new Flow(new THREE.LineCurve3(new THREE.Vector3(0, 1.2, -11), pts[0].clone().add(new THREE.Vector3(0, 0, -0.8))), { color: COL.green, n: 4, radius: 0.06, size: 0.14 });
  g.add(en.group);
  const lEn = label('<b>EN</b> from ro_scan_ctrl (one RO at a time)', 'lbl green'); lEn.position.set(0, 1.8, -11); g.add(lEn);
  // supply rail (illustrative)
  const rail = box(22, 0.3, 0.5, new THREE.MeshStandardMaterial({ color: 0x111111, emissive: COL.amber, emissiveIntensity: 1.2 }));
  rail.position.set(0, 4.2, 0); g.add(rail);
  const lRail = label('<b>local VCCINT</b><span>illustrative</span>', 'lbl gold'); lRail.position.set(-12.5, 4.6, 0); g.add(lRail);
  const counter = label('', 'lbl huge mono'); counter.position.set(0, 2.6, 0); g.add(counter);
  const meter = label('', 'lbl'); meter.position.set(0, 0.6, 7.6); g.add(meter);
  const trojanLbl = label('<b>T1 ON</b><span>4096 flip-flops toggling nearby</span>', 'lbl huge red'); trojanLbl.position.set(9.5, 3.2, -6); g.add(trojanLbl);
  const note = label('ring speed exaggerated for visibility · measured drop on RO1 with T1: −165 counts of ≈39,600 (−0.4 %)', 'lbl plain'); note.position.set(0, 0.2, 9.4); g.add(note);
  let ang = 0, last = 0;
  return {
    group: g,
    update(t, on, { trojan = 0, window01 = 0, base = 39632, shift = -165 } = {}) {
      g.visible = on;
      if (!on) { last = t; return; }
      const dt = Math.max(0, Math.min(0.1, t - last)); last = t;
      const speed = 0.55 * (1 - 0.18 * trojan);
      ang = (ang + dt * speed) % 1;
      const p = loop.getPointAt(ang); pulse.position.copy(p);
      trail.forEach((m, i) => m.position.copy(loop.getPointAt((ang - (i + 1) * 0.012 + 1) % 1)));
      en.update(t * 0.6, 1);
      rail.material.emissive.setHex(trojan > 0.5 ? COL.orange : COL.amber);
      rail.material.emissiveIntensity = 1.2 - 0.7 * trojan;
      rail.position.y = 4.2 - 0.35 * trojan;
      const target = base + shift * trojan;
      const cnt = Math.round(target * window01);
      setLabel(counter, `24-bit count: ${cnt.toLocaleString('en-US')}`);
      setLabel(meter, `count window: ${(window01 * 100).toFixed(0)} % of 2<sup>16</sup> clocks (655 µs @ 100 MHz)`);
      showLabel(trojanLbl, trojan > 0.05, trojan);
    },
  };
}

// ------------------------------------------------------------------ GMM bay (PCA view of the 8-D sensor space)
export function createGmmBay(scene, data) {
  const g = new THREE.Group(); g.position.copy(BAY.gmm); scene.add(g);
  platform(g, 30, 30, COL.magenta);
  const run = data.trojan;
  const S = 2.2;
  const axes = [[1, 0, 0], [0, 1, 0], [0, 0, 1]];
  const axisCols = [COL.cyan, COL.magenta, COL.amber];
  axes.forEach((a, i) => {
    const dir = new THREE.Vector3(...a);
    const ar = new THREE.ArrowHelper(dir, new THREE.Vector3(0, 0.2, 0).addScaledVector(dir, -9), 18, axisCols[i], 0.6, 0.3);
    g.add(ar);
    const l = label(`PC${i + 1}`, 'lbl mono'); l.position.copy(new THREE.Vector3(0, 0.2, 0).addScaledVector(dir, 9.6)); g.add(l);
  });
  const proj = (dev) => {   // signed-log scaling of the PCA projection
    const p = data.pca.map((e) => e.reduce((s, v, k) => s + v * dev[k], 0));
    const f = (v) => Math.sign(v) * Math.log1p(Math.abs(v) / 4) * S;
    return new THREE.Vector3(f(p[0]), f(p[1]) + 3, f(p[2]));
  };
  // calibration cloud (clean samples)
  const cal = data.calIdx;
  const calGeo = new THREE.BufferGeometry();
  const calPos = new Float32Array(cal.length * 3);
  cal.forEach((i, k) => { const v = proj(run.dev[i]); calPos.set([v.x, v.y, v.z], k * 3); });
  calGeo.setAttribute('position', new THREE.BufferAttribute(calPos, 3));
  const calMat = new THREE.PointsMaterial({ color: new THREE.Color(COL.green).multiplyScalar(1.6), size: 0.16, transparent: true, opacity: 0 });
  g.add(new THREE.Points(calGeo, calMat));
  // cluster ellipsoid
  const c = new THREE.Vector3(); for (let k = 0; k < cal.length; k++) c.add(new THREE.Vector3(calPos[k * 3], calPos[k * 3 + 1], calPos[k * 3 + 2]));
  c.divideScalar(cal.length);
  const sd = new THREE.Vector3();
  for (let k = 0; k < cal.length; k++) { sd.x += (calPos[k * 3] - c.x) ** 2; sd.y += (calPos[k * 3 + 1] - c.y) ** 2; sd.z += (calPos[k * 3 + 2] - c.z) ** 2; }
  sd.divideScalar(cal.length); sd.set(Math.sqrt(sd.x), Math.sqrt(sd.y), Math.sqrt(sd.z));
  const ell = new THREE.Mesh(new THREE.SphereGeometry(1, 32, 20), new THREE.MeshBasicMaterial({ color: new THREE.Color(COL.green).multiplyScalar(1.2), wireframe: true, transparent: true, opacity: 0 }));
  ell.position.copy(c); ell.scale.set(sd.x * 2.5, sd.y * 2.5, sd.z * 2.5); g.add(ell);
  const lCal = label('<b>clean cluster</b><span>learned from 200 clean samples on this chip</span>', 'lbl green'); lCal.position.copy(c).add(new THREE.Vector3(0, sd.y * 2.5 + 0.8, 0)); g.add(lCal);
  // streaming points
  const N = 500;
  const sGeo = new THREE.BufferGeometry();
  const sPos = new Float32Array(N * 3), sCol = new Float32Array(N * 3);
  sGeo.setAttribute('position', new THREE.BufferAttribute(sPos, 3));
  sGeo.setAttribute('color', new THREE.BufferAttribute(sCol, 3));
  const sMat = new THREE.PointsMaterial({ size: 0.22, vertexColors: true, transparent: true, opacity: 1 });
  const stream = new THREE.Points(sGeo, sMat); stream.frustumCulled = false; g.add(stream);
  const cur = new THREE.Mesh(new THREE.SphereGeometry(0.35, 20, 16), hdrBasic(0xffffff, 3)); g.add(cur);
  const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints([c, c]), new THREE.LineBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.7 }));
  g.add(line);
  const lCur = label('', 'lbl big'); cur.add(lCur); lCur.position.set(0, 1.0, 0);
  const cols = { normal: new THREE.Color(COL.cyan), T1: new THREE.Color(TROJAN_COL[0]), T2: new THREE.Color(TROJAN_COL[1]), T3: new THREE.Color(TROJAN_COL[2]), T4: new THREE.Color(TROJAN_COL[3]) };
  const note = label('3-D PCA projection (log-scaled) of the 8 RO deviations · the GMM itself scores all 8 dimensions', 'lbl plain'); note.position.set(0, 0.2, 13.5); g.add(note);
  let lastI = -1;
  return {
    group: g,
    update(on, calShow, i, streamShow) {
      g.visible = on;
      if (!on) return;
      calMat.opacity = calShow; ell.material.opacity = 0.14 * calShow;
      showLabel(lCal, calShow > 0.3, calShow);
      stream.visible = cur.visible = line.visible = streamShow > 0.02;
      showLabel(lCur, streamShow > 0.02);
      if (streamShow <= 0.02) return;
      i = Math.max(0, Math.min(run.n - 1, Math.floor(i)));
      if (i !== lastI) {
        lastI = i;
        let q = 0;
        for (let j = Math.max(0, i - N + 1); j <= i; j++) {
          const v = proj(run.dev[j]);
          sPos.set([v.x, v.y, v.z], q * 3);
          const cc = cols[run.cond[j]] || cols.normal;
          const fade = 0.25 + 0.75 * (q / N);
          sCol.set([cc.r * fade * 1.6, cc.g * fade * 1.6, cc.b * fade * 1.6], q * 3);
          q++;
        }
        sGeo.setDrawRange(0, q);
        sGeo.attributes.position.needsUpdate = true; sGeo.attributes.color.needsUpdate = true;
        const v = proj(run.dev[i]);
        cur.position.copy(v);
        line.geometry.setFromPoints([c, v]);
        const sc = run.score[i];
        const alarm = run.fast[i] || run.fifo[i];
        cur.material.color.set(sc < run.threshold ? COL.red : COL.green).multiplyScalar(3);
        setLabel(lCur, `<b>score ${sc.toFixed(1)}</b><span>${run.cond[i] === 'normal' ? 'no Trojan commanded' : run.cond[i] + ' on'}${alarm ? ' · ALARM' : ''}</span>`);
      }
    },
  };
}

// ------------------------------------------------------------------ PC running the detector
export function createPC(scene) {
  const g = new THREE.Group(); g.position.set(0, -0.62, -13); scene.add(g);
  const desk = box(16, 0.2, 6, std(0x10151d, 0.6, 0.3)); desk.position.set(0, 0.1, 0); g.add(desk);
  const stand = box(0.5, 2.4, 0.4, std(0x22262c, 0.3, 0.9)); stand.position.set(0, 1.4, -0.6); g.add(stand);
  const foot = box(3, 0.1, 1.6, std(0x22262c, 0.3, 0.9)); foot.position.set(0, 0.25, -0.6); g.add(foot);
  const bezel = box(10.4, 6.1, 0.3, std(0x0b0d10, 0.35, 0.6)); bezel.position.set(0, 5.4, -0.5); g.add(bezel);
  const tex = canvasTex(1280, 720, (c, W, H) => { c.fillStyle = '#02060c'; c.fillRect(0, 0, W, H); });
  const screen = new THREE.Mesh(new THREE.PlaneGeometry(10, 5.625), new THREE.MeshBasicMaterial({ map: tex, toneMapped: false }));
  screen.position.set(0, 5.4, -0.33); g.add(screen);
  const l = label('<b>PC · python/board_dashboard.py</b><span>parse + checksum · calibrate · GMM score · 3-of-5 alarm · name T1–T4</span>', 'lbl big green');
  l.position.set(0, 9.0, -0.5); g.add(l);
  return { group: g, tex, label: l, screen };
}
