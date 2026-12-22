// Entry point: builds the world, runs the master GSAP timeline and drives every visual from it.
import * as THREE from 'three';
import { createWorld } from './world.js';
import { createBoard, placePblock } from './board.js';
import { createAxiBay, createFsmBay, createRoBay, createGmmBay, createPC } from './bays.js';
import { loadData } from './data.js';
import { createDash } from './dash.js';
import { createNarration } from './narration.js';
import { SCENES, STEPS, DURATION, sceneAt, cameraAt, stateAt } from './scenes.js';
import { Flow, showLabel, setLabel, label, COL, TROJAN_COL, clamp, hdrBasic } from './util.js';

const $ = (id) => document.getElementById(id);
const gsap = window.gsap;

async function boot() {
  let data;
  try {
    data = await loadData((m) => { $('load-msg').textContent = m; });
  } catch (e) {
    $('load-msg').innerHTML = `Could not load the data files.<br><small>${e.message}<br>Start a local web server in the animation folder (see README) instead of opening index.html directly.</small>`;
    document.querySelector('.spin').style.display = 'none';
    throw e;
  }
  $('load-msg').textContent = 'Building the 3D scene…';
  await new Promise((r) => setTimeout(r, 30));

  const W = createWorld($('stage'));
  const { scene, camera, controls } = W;

  // ---------------- models ----------------
  const boardT = createBoard({ name: 'trojan', trojans: true });
  const boardG = createBoard({ name: 'golden', trojans: false });
  scene.add(boardT.group, boardG.group);
  boardG.chip.pbMat.opacity = 0; boardG.chip.pbEdge.visible = false;
  const pc = createPC(scene);
  const bays = { axi: createAxiBay(scene), fsm: createFsmBay(scene), ro: createRoBay(scene), gmm: createGmmBay(scene, data) };
  const goldenTag = label('<b>GOLDEN CHIP</b><span>Trojan-free bitstream · same board</span>', 'lbl huge green');
  goldenTag.position.set(0, 3.2, 0); boardG.group.add(goldenTag);
  const trojanTag = label('<b>TROJAN CHIP</b><span>bitstream A · T1–T4 inside</span>', 'lbl huge red');
  trojanTag.position.set(0, 3.2, 0); boardT.group.add(trojanTag);

  // USB cable board -> PC (UART)
  const cableCurve = new THREE.CubicBezierCurve3(new THREE.Vector3(-6.2, 0.32, -7.5), new THREE.Vector3(-6.4, 0.2, -10.5), new THREE.Vector3(-1.5, -0.4, -11.5), new THREE.Vector3(0, -0.35, -13.2));
  const cable = new Flow(cableCurve, { color: COL.green, n: 10, radius: 0.09, size: 0.13, tubeOpacity: 0.85 });
  cable.tubeMat.color.set(0x1a1f26);
  scene.add(cable.group);
  const uartLbl = label('<b>UART 115,200 baud</b><span>checksummed D-records: 8 RO counts + status</span>', 'lbl green');
  uartLbl.position.copy(cableCurve.getPointAt(0.45)).add(new THREE.Vector3(0, 0.9, 0)); scene.add(uartLbl);
  // board-level path from the package edge to the USB connector
  const boardPath = new Flow(new THREE.QuadraticBezierCurve3(new THREE.Vector3(-1.6, 0.36, 1.5), new THREE.Vector3(-6, 0.3, -1), new THREE.Vector3(-6.2, 0.36, -7.0)), { color: COL.green, n: 10, radius: 0.025, size: 0.06 });
  boardT.group.add(boardPath.group);

  // T4 flip annotation
  const t4Lbl = label('', 'lbl big green'); t4Lbl.position.set(-0.18, 0.75, -0.78); boardT.chip.group.add(t4Lbl);
  t4Lbl.position.y = 0.6;
  const T4_FLIPS = [[0x20, 0x21], [0x21, 0x20], [0x22, 0x23], [0x23, 0x22]];

  const dash = createDash(data);
  const narr = await createNarration();
  function setSound(on) {
    narr.setEnabled(on);
    $('b-sound').classList.toggle('on', on); $('b-sound').textContent = on ? '🔊' : '🔇';
  }
  $('b-sound').onclick = () => { narr.unlock(); setSound(!narr.enabled); };
  $('b-subs').onclick = () => { narr.setSubs(!narr.subs); $('b-subs').classList.toggle('on', narr.subs); };
  if (!narr.available) { $('b-sound').disabled = true; $('b-subs').disabled = true; }

  // ---------------- master timeline (GSAP) ----------------
  const clock = { t: 0 };
  const tl = gsap.timeline({ paused: true, onComplete: () => setPlaying(false) });
  tl.to(clock, { t: DURATION, duration: DURATION, ease: 'none' });
  SCENES.forEach((s) => tl.addLabel('scene' + s.n, s.start));

  let playing = false, cine = true, explore = false, showLabels = true;
  let stepTween = null;
  function setPlaying(p) {
    playing = p;
    if (stepTween) { stepTween.kill(); stepTween = null; }
    if (p) { if (tl.progress() >= 1) tl.seek(0); tl.play(); } else tl.pause();
    $('b-play').textContent = p ? '❚❚' : '▶';
  }
  function seek(t, play = playing) {
    if (stepTween) { stepTween.kill(); stepTween = null; }
    tl.seek(Math.max(0, Math.min(DURATION, t)));
    if (play) tl.play(); else tl.pause();
    playing = play; $('b-play').textContent = play ? '❚❚' : '▶';
  }
  function setCine(on) {
    cine = on; $('b-cine').classList.toggle('on', on);
  }
  function step() {
    const t = tl.time();
    const next = STEPS.find((s) => s > t + 0.05);
    if (next === undefined) return;
    if (stepTween) stepTween.kill();
    playing = false; $('b-play').textContent = '▶';
    stepTween = tl.tweenTo(next, { duration: (next - t) / Math.max(0.5, tl.timeScale()), ease: 'none' });
  }

  // scene chips
  const chips = $('scene-chips');
  SCENES.forEach((s) => {
    const b = document.createElement('button');
    b.textContent = `${s.n} ${s.title}`;
    b.title = s.title;
    b.onclick = () => { exitExplore(); setCine(true); seek(s.start + 0.02, true); };
    chips.appendChild(b);
  });

  // ---------------- controls ----------------
  $('b-play').onclick = () => { exitExplore(); setPlaying(!playing); };
  $('b-restart').onclick = () => { exitExplore(); setCine(true); seek(0, true); };
  $('b-prev').onclick = () => { exitExplore(); const s = sceneAt(tl.time() - 0.5); setCine(true); seek(tl.time() - s.start > 1.5 ? s.start + 0.02 : (SCENES[Math.max(0, s.n - 2)].start + 0.02)); };
  $('b-next').onclick = () => { exitExplore(); const s = sceneAt(tl.time()); setCine(true); seek(s.n < SCENES.length ? SCENES[s.n].start + 0.02 : 0); };
  $('b-step').onclick = () => { exitExplore(); setCine(true); step(); };
  $('b-speed').onchange = (e) => tl.timeScale(+e.target.value);
  $('scrub').oninput = (e) => { exitExplore(); setCine(true); seek(+e.target.value / 10, false); };
  $('b-cine').onclick = () => setCine(!cine);
  $('b-labels').onclick = () => { showLabels = !showLabels; $('b-labels').classList.toggle('on', showLabels); };
  $('b-panels').onclick = () => { document.body.classList.toggle('nopanels'); $('b-panels').classList.toggle('on', !document.body.classList.contains('nopanels')); };
  $('b-full').onclick = () => { if (!document.fullscreenElement) document.documentElement.requestFullscreen?.(); else document.exitFullscreen?.(); };
  $('b-explore').onclick = () => (explore ? exitExplore() : enterExplore());
  controls.addEventListener('start', () => { if (cine && !explore) setCine(false); });
  window.addEventListener('keydown', (e) => {
    if (e.target.tagName === 'INPUT' || e.target.tagName === 'SELECT') return;
    const k = e.key.toLowerCase();
    if (k === ' ') { e.preventDefault(); $('b-play').click(); }
    else if (k === 'arrowright') $('b-next').click();
    else if (k === 'arrowleft') $('b-prev').click();
    else if (k === 's') $('b-step').click();
    else if (k === 'c') $('b-cine').click();
    else if (k === 'l') $('b-labels').click();
    else if (k === 'p') $('b-panels').click();
    else if (k === 'f') $('b-full').click();
    else if (k === 'e') $('b-explore').click();
    else if (k === 'home') $('b-restart').click();
    else if (k === 'm') $('b-sound').click();
    else if (k === 't') $('b-subs').click();
  });

  // ---------------- explore mode ----------------
  const EX = { chip: 'trojan', i: 0, pos: 0, play: false };
  function enterExplore() {
    explore = true; setPlaying(false); setCine(false);
    $('explore').classList.add('show'); $('b-explore').classList.add('on');
    exWindow('T1');
    flyTo(new THREE.Vector3(0.6, 3.6, 3.0), new THREE.Vector3(0.2, 0.33, 0.05));
  }
  function exitExplore() {
    if (!explore) return;
    explore = false; EX.play = false; $('ex-play').textContent = '▶ play data';
    $('explore').classList.remove('show'); $('b-explore').classList.remove('on');
    setCine(true);
  }
  function exRun() { return data[EX.chip]; }
  function exWindow(w) {
    const r = exRun();
    const s = r.summary[w];
    EX.i = w === 'normal' ? 1500 : Math.max(0, s.first - 250);
    document.querySelectorAll('#explore [data-win]').forEach((b) => b.classList.toggle('on', b.dataset.win === w));
    syncScrub();
  }
  function syncScrub() { $('ex-scrub').max = exRun().n - 1; $('ex-scrub').value = EX.i; $('ex-i').textContent = Math.floor(EX.i); }
  function flyTo(p, t) {
    gsap.to(camera.position, { x: p.x, y: p.y, z: p.z, duration: 1.4, ease: 'power2.inOut' });
    gsap.to(controls.target, { x: t.x, y: t.y, z: t.z, duration: 1.4, ease: 'power2.inOut' });
  }
  document.querySelectorAll('#explore [data-chip]').forEach((b) => b.onclick = () => {
    EX.chip = b.dataset.chip;
    document.querySelectorAll('#explore [data-chip]').forEach((x) => x.classList.toggle('on', x === b));
    exWindow('T1');
  });
  document.querySelectorAll('#explore [data-win]').forEach((b) => b.onclick = () => exWindow(b.dataset.win));
  document.querySelectorAll('#explore [data-pos]').forEach((b) => b.onclick = () => {
    gsap.to(EX, { pos: +b.dataset.pos, duration: 1.2, ease: 'power2.inOut' });
    document.querySelectorAll('#explore [data-pos]').forEach((x) => x.classList.toggle('on', x === b));
  });
  $('ex-play').onclick = () => { EX.play = !EX.play; $('ex-play').textContent = EX.play ? '❚❚ pause data' : '▶ play data'; };
  $('ex-scrub').oninput = (e) => { EX.i = +e.target.value; $('ex-i').textContent = EX.i; };
  $('ex-close').onclick = exitExplore;

  // ---------------- inspector (hover / click) ----------------
  const ray = new THREE.Raycaster();
  const mouse = new THREE.Vector2();
  let hoverId = null, pinned = null;
  const pick = (e) => {
    const r = W.renderer.domElement.getBoundingClientRect();
    mouse.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(mouse, camera);
    const objs = boardT.chip.pickables.filter((o) => o.visible && isShown(o));
    const hit = ray.intersectObjects(objs, false)[0];
    return hit ? hit.object.userData : null;
  };
  const isShown = (o) => { let p = o; while (p) { if (!p.visible) return false; p = p.parent; } return true; };
  function showInfo(ud) {
    if (!ud || !ud.info) { $('insp-body').innerHTML = 'Hover or click a block on the die.'; dash.highlightHier(null); return; }
    const i = ud.info;
    const badge = { measured: '<span class="badge measured">MEASURED</span>', simulated: '<span class="badge simulated">RTL / SIM</span>' }[i.p] || '';
    const sch = ['axi', 'reg', 'fifo', 'tctrl', 'mon', 'ps'].includes(ud.id) ? '<br><span class="note">block position on the die is schematic</span>' : '';
    $('insp-body').innerHTML = `<b>${i.t}</b> ${badge}<br><code>${i.rtl}</code><br>${i.d}${sch}`;
    dash.highlightHier(ud.id);
  }
  W.renderer.domElement.addEventListener('pointermove', (e) => {
    const ud = pick(e);
    hoverId = ud ? ud.id : null;
    W.renderer.domElement.style.cursor = ud ? 'pointer' : '';
    if (!pinned) showInfo(ud);
  });
  W.renderer.domElement.addEventListener('click', (e) => { const ud = pick(e); pinned = ud; showInfo(ud); });

  // ---------------- per-frame update ----------------
  const camPos = new THREE.Vector3(), camTgt = new THREE.Vector3();
  const tmp = new THREE.Vector3();
  const dieWorld = new THREE.Vector3();
  const c1 = new THREE.Color(), cCyan = new THREE.Color(COL.cyan), cOrange = new THREE.Color(COL.orange), cRed = new THREE.Color(COL.red);
  const roColor = (dev) => { const d = -dev; if (d < 25) return c1.copy(cCyan); if (d < 80) return c1.copy(cCyan).lerp(cOrange, (d - 25) / 55); return c1.copy(cOrange).lerp(cRed, Math.min(1, (d - 80) / 80)); };
  const variants = data.meta.variants;
  const sigFor = (pos) => {
    const keys = ['A', 'B', 'C'];
    const a = Math.floor(Math.min(1.999, pos)), f = pos - a;
    const s0 = variants[keys[a]].signature_counts.T1, s1 = variants[keys[Math.min(2, a + 1)]].signature_counts.T1;
    return s0.map((v, k) => v + (s1[k] - v) * f);
  };
  let frame = 0, lastWall = performance.now();

  function updateChip(board, chip, o) {
    // o: { lid, reveal, payload[4], armed[4], dev[8]|null, hi, flows, wall, ir, near, labelsOn, pos, isTrojan }
    const lidMats = chip.lidMats;
    chip.lid.position.y = 0.26 + o.lid * 2.6;
    chip.lid.rotation.x = -o.lid * 0.35;
    const lo = clamp(1 - (o.lid - 0.55) / 0.4);
    lidMats.forEach((m) => { m.transparent = true; m.opacity = lo; });
    chip.lid.visible = lo > 0.02;
    chip.die.visible = o.lid > 0.05;
    if (o.isTrojan) placePblock(chip, o.pos);
    // module highlight
    for (const [id, m] of Object.entries(chip.modules)) {
      const h = Math.min(1.5, o.hi[id] || 0) + (hoverId === id || (pinned && pinned.id === id) ? 1 : 0);
      m.mat.emissiveIntensity = m.base + h * 0.55;
    }
    // trojans
    chip.pbMat.opacity = o.isTrojan ? 0.08 * o.reveal + 0.1 * Math.max(...o.payload.slice(0, 3)) : 0;
    chip.pbEdge.visible = o.isTrojan && o.reveal > 0.05;
    chip.pbEdge.material.opacity = o.reveal;
    for (const t of chip.trojans) {
      const p = o.payload[t.k], a = o.armed[t.k];
      t.blk.mesh.visible = o.reveal > 0.02;
      t.blk.mat.opacity = 0.35 + 0.65 * o.reveal;
      t.blk.mat.emissive.setHex(p > 0.05 ? TROJAN_COL[t.k] : a > 0.5 ? COL.amber : TROJAN_COL[t.k]);
      t.blk.mat.emissiveIntensity = 0.12 + 0.3 * a + 1.0 * p + (hoverId === t.id ? 1 : 0);
      if (t.cells) {
        t.cells.visible = o.reveal > 0.02;
        for (let q = 0; q < t.n; q++) {
          const on = p > 0.05 && Math.random() < 0.55;
          c1.setHex(on ? (t.k === 2 ? 0xc070ff : 0xff5040) : 0x2a0a0a).multiplyScalar(on ? 0.45 + 0.45 * p : 1);
          t.cells.setColorAt(q, c1);
        }
        t.cells.instanceColor.needsUpdate = true;
      }
      if (t.heat) t.heat.material.opacity = 0.22 * p;
    }
    // IR-drop rings (illustrative)
    const sz = chip.pbPlane.scale;
    chip.irRings.forEach((r, k) => {
      const s = (o.wall * 0.55 + k / 3) % 1;
      r.scale.set(sz.x * (0.25 + s * 0.9), sz.y * (0.25 + s * 0.9), 1);
      r.material.opacity = (1 - s) * 0.3 * o.ir;
      r.visible = o.ir > 0.01;
    });
    // RO sensors
    chip.ros.forEach((r, k) => {
      const dev = o.dev ? o.dev[k] : 0;
      const c = roColor(dev);
      r.ringMat.color.copy(c).multiplyScalar(1.5);
      r.base.material.emissive.copy(c);
      r.base.material.emissiveIntensity = 0.3 + (hoverId === 'ro' + k ? 1.2 : 0);
      const speed = 1.6 * (1 + dev / 300);
      r.phase += 0.016 * speed * 6.28;
      r.dot.position.set(r.x + Math.cos(r.phase) * 0.055, 0.075, r.z + Math.sin(r.phase) * 0.055);
      r.ring.scale.setScalar(1 + Math.min(0.6, Math.max(0, -dev) / 300));
    });
    // flows
    const fl = o.flows;
    const ph = o.wall * 0.45;
    chip.flows.psAxi.update(ph, fl.psAxi || 0);
    chip.flows.axiReg.update(ph, fl.axiReg || 0);
    chip.flows.regFifo.update(ph, fl.regFifo || 0);
    chip.flows.regT.update(ph, fl.regT || 0);
    chip.flows.tPay.update(ph * 0.8, o.isTrojan ? (fl.tPay || 0) * o.reveal : 0);
    chip.flows.monReg.update(ph, fl.monReg || 0, -1);
    chip.flows.psUart.update(ph, fl.psUart || 0);
    chip.roFlows.forEach((f, k) => f.update(ph + k * 0.1, fl.ro || 0, -1));
    // FIFO slots glow (T4 demo)
    chip.slots.forEach((s, i) => { s.material.emissiveIntensity = o.fifoLevel != null && i < o.fifoLevel ? 0.7 : 0.05; });
    // labels on the die
    for (const l of chip.labels) {
      const isTroj = l.parent && (l.parent.parent === chip.pblock || l.parent === chip.pblock || /T4/.test(l.userData.el.textContent));
      let on = o.labelsOn && o.near;
      if (isTroj) on = on && o.isTrojan && o.reveal > 0.5;
      if (l === chip.lblIR) on = o.labelsOn && o.near && o.ir > 0.1;
      if (l === chip.lblPb) { on = on && o.isTrojan; setLabel(l, `<b>Payload region</b><span>position ${'ABC'[Math.round(o.pos)]}</span>`); }
      showLabel(l, on);
    }
    for (const r of chip.ros) showLabel(r.label, o.labelsOn && o.near);
    showLabel(chip.label, o.labelsOn && o.chipLabel);
  }

  function syncBayLabels(group, on) {
    group.traverse((x) => { if (x.isCSS2DObject) { if (!on) x.visible = false; else if (!x.userData.dyn) x.visible = true; } });
  }

  function animate() {
    requestAnimationFrame(animate);
    const now = performance.now();
    const dtWall = Math.min(0.1, (now - lastWall) / 1000); lastWall = now;
    const wall = now / 1000;
    frame++;

    let t = clock.t;
    if (explore && EX.play) { EX.i = Math.min(exRun().n - 1, EX.i + dtWall * 60); if (frame % 4 === 0) syncScrub(); }
    const S = stateAt(t);

    // camera
    if (cine && !explore) {
      cameraAt(t, camPos, camTgt);
      camera.position.copy(camPos); controls.target.copy(camTgt);
      controls.enableDamping = false; controls.update(); controls.enableDamping = true;
    } else controls.update();

    // explore overrides
    let runT = null, iT = 0, runG = null, iG = 0, sig = null, sigKey = '';
    if (explore) {
      const r = exRun();
      if (EX.chip === 'trojan') { runT = r; iT = Math.floor(EX.i); } else { runG = r; iG = Math.floor(EX.i); }
      if (EX.pos > 0.01) { sig = sigFor(EX.pos); sigKey = EX.pos.toFixed(2); }
    } else {
      if (S.dataT) { runT = data.trojan; iT = Math.floor(S.curT); }
      if (S.goldenData) { runG = data.golden; iG = Math.floor(S.curG); }
      if (S.sigMode) { sig = sigFor(S.pos); sigKey = S.pos.toFixed(2); }
    }

    // boards placement
    const split = explore ? 0 : S.split;
    const showG = explore ? EX.chip === 'golden' : split > 0.01;
    const showT = explore ? EX.chip === 'trojan' : true;
    boardT.group.visible = showT;
    boardG.group.visible = showG;
    boardT.group.position.set(-13 * split, -3 * (1 - S.boardIn), 0);
    boardG.group.position.set(explore ? 0 : 13 * split, 0, 0);
    cable.group.visible = uartLbl.visible = split < 0.01 && showT;
    pc.group.visible = split < 0.01;
    boardPath.group.visible = split < 0.01;
    const flowCable = explore ? 1 : S.flow.cable;
    cable.update(wall * 0.35, flowCable);
    boardPath.update(wall * 0.4, explore ? 0.6 : S.flow.psUart);
    showLabel(uartLbl, showLabels && cable.group.visible && flowCable > 0.2);
    showLabel(goldenTag, showG && (explore || split > 0.6));
    showLabel(trojanTag, showT && !explore && split > 0.6);

    dieWorld.set(boardT.group.position.x, 0.33, 0);
    const dCam = camera.position.distanceTo(controls.target);
    const near = dCam < 7.5 && camera.position.distanceTo(dieWorld) < 9;
    const chipLabel = dCam > 6 && dCam < 30 && camera.position.length() < 60 && (S.t < 18 || explore);

    // ---- Trojan chip ----
    let payT = [0, 0, 0, 0], armT = [0, 0, 0, 0], devT = null, revealT = S.trojanReveal, fifoLevel = null;
    if (runT) {
      devT = runT.dev[iT];
      for (let k = 0; k < 4; k++) { payT[k] = runT.payload[iT] >> k & 1; armT[k] = runT.armed[iT] >> k & 1; }
      revealT = 1;
    } else if (sig) { devT = sig; revealT = 1; }
    else if (!explore && S.t >= 40 && S.t < 55) {
      payT = S.pay.slice(); armT = [1, 1, 1, 1];
      if (S.t4Flip >= 0) fifoLevel = 9 + S.t4Flip;
    }
    if (explore || S.t >= 110) revealT = 1;
    const irT = runT ? Math.max(payT[0], payT[1], payT[2]) * 0.8 : S.ir;
    const hiT = explore ? {} : S.hi;
    const flowsT = explore ? { ro: 0.8, monReg: 0.8, psUart: 0.6 } : S.flow;
    updateChip(boardT, boardT.chip, {
      lid: explore ? 1 : S.lid, reveal: revealT, payload: payT, armed: armT, dev: devT, hi: hiT, flows: flowsT, wall, ir: irT,
      near, labelsOn: showLabels, pos: explore ? EX.pos : S.pos, isTrojan: true, fifoLevel, chipLabel,
    });
    // ---- golden chip ----
    if (showG) {
      updateChip(boardG, boardG.chip, {
        lid: explore ? 1 : S.lid, reveal: 0, payload: [0, 0, 0, 0], armed: [0, 0, 0, 0], dev: runG ? runG.dev[iG] : null, hi: {},
        flows: { ro: 0.8, monReg: 0.8 }, wall, ir: 0, near: explore && camera.position.distanceTo(controls.target) < 7.5, labelsOn: showLabels, pos: 0, isTrojan: false, chipLabel: false,
      });
    } else {
      boardG.chip.labels.forEach((l) => showLabel(l, false)); boardG.chip.ros.forEach((r) => showLabel(r.label, false)); showLabel(boardG.chip.label, false);
    }

    // T4 bit-flip annotation
    if (!explore && S.t4Flip >= 0 && near) {
      const [a, b] = T4_FLIPS[S.t4Flip];
      setLabel(t4Lbl, `<b>T4: push 0x${a.toString(16).toUpperCase()} → stored 0x${b.toString(16).toUpperCase()}</b><span>bit 0 flipped · pushes ${S.t4Flip + 1}/4 after 0x5A at level ≥ 8 · RTL behaviour</span>`);
      showLabel(t4Lbl, showLabels);
    } else showLabel(t4Lbl, false);

    // bays
    const axiState = bays.axi.update(S.axiU, !explore && S.axiBay); syncBayLabels(bays.axi.group, !explore && S.axiBay);
    bays.fsm.update(S.fsm, S.keyGlow, !explore && S.fsmBay); syncBayLabels(bays.fsm.group, !explore && S.fsmBay);
    bays.ro.update(wall, !explore && S.roBay, { trojan: S.roTrojan, window01: S.roWindow, base: Math.round(data.trojan.ro_mean[1]), shift: -165 }); syncBayLabels(bays.ro.group, !explore && S.roBay);
    bays.gmm.update(!explore && S.gmmBay, S.gmmCal, S.curT, S.gmmStream); syncBayLabels(bays.gmm.group, !explore && S.gmmBay);
    // PC + labels
    showLabel(pc.label, showLabels && !explore && ((S.t >= 70 && S.t < 80) || S.t >= 120));
    if (frame % 3 === 0) {
      const scrRun = runT || runG;
      dash.screen(pc.tex, scrRun, scrRun ? (runT ? iT : iG) : 0, scrRun ? (scrRun.chip === 'golden' ? 'golden chip · run ' + scrRun.run : 'Trojan chip · run ' + scrRun.run) : 'waiting for D-records…');
    }

    // dashboards
    const dRun = runT || runG;
    dash.update({ run: dRun, i: dRun === runT ? iT : iG, sig, sigKey, posLabel: 'ABC'[Math.round(explore ? EX.pos : S.pos)], fsm: !explore && S.fsmBay ? S.fsm : !explore && S.payDash ? S.pay.map((p) => (p > 0.3 ? 3 : 1)) : null });
    dash.axi(!explore && S.axiBay ? axiState : null);
    const repOn = !explore && S.replay > 0.02;
    $('replay').classList.toggle('show', repOn);
    if (repOn && frame % 2 === 0) dash.waves(Math.floor(S.curT), Math.floor(S.curG), S.shots);
    $('run-badge').textContent = sig && !dRun ? 'MEASURED · mean shift' : 'MEASURED';

    // overlays
    $('fade').style.opacity = explore ? 0 : S.fade;
    $('title-card').style.opacity = explore ? 0 : S.title;
    $('end-card').style.opacity = explore ? 0 : S.end;
    const card = !explore && (S.title > 0.3 || S.end > 0.3);
    document.body.classList.toggle('nocap', explore || card);
    const lblDisp = showLabels && !card ? '' : 'none';
    if (W.labelRenderer.domElement.style.display !== lblDisp) W.labelRenderer.domElement.style.display = lblDisp;
    const sc = S.scene;
    if ($('cap-n').textContent !== String(sc.n)) {
      $('cap-n').textContent = sc.n; $('cap-title').textContent = sc.title; $('cap-text').textContent = sc.text;
      const bb = $('cap-badge');
      bb.className = 'badge ' + (sc.badge === 'mixed' ? 'mixed' : sc.badge === 'measured' ? 'measured' : sc.badge === 'simulated' ? 'simulated' : 'illus');
      bb.textContent = { mixed: 'MEASURED + RTL + ILLUSTRATIVE', measured: 'MEASURED ON BOARD', simulated: 'RTL / VIVADO SIMULATION' }[sc.badge];
      [...chips.children].forEach((b, k) => b.classList.toggle('cur', k === sc.n - 1));
    }
    const advancing = !explore && (playing || (stepTween !== null && stepTween.isActive()));
    narr.update(t, advancing, tl.timeScale(), !explore);
    if (frame % 3 === 0) { $('scrub').value = Math.round(t * 10); $('time').textContent = `${t.toFixed(1)} s / ${DURATION} s · scene ${sc.n}/10${explore ? ' · explore' : ''}`; }

    W.render();
  }

  // start: wait for a click (browsers only allow sound after the user interacts with the page)
  animate();
  const start = (voice) => {
    narr.unlock(); setSound(voice && narr.available);
    $('loading').style.opacity = 0;
    setTimeout(() => $('loading').remove(), 700);
    seek(0, true);
  };
  $('start-voice').onclick = () => start(true);
  $('start-mute').onclick = () => start(false);
  if (!narr.available) $('start-voice').textContent = '▶ Start (no narration file found)';
  $('loading').classList.add('ready');
  window.__ht = { tl, seek, data, W, setPlaying, narr };   // handy for debugging from the console
}

boot();
