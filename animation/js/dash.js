// HTML dashboards and 2-D canvases (RO bars, GMM trace, Vivado-style waveforms, PC screen).
import { AXI_TXNS } from './bays.js';
import { hex2, hex8 } from './util.js';

const $ = (id) => document.getElementById(id);
const TCOL = ['#ff4d5e', '#ff9b3d', '#b76bff', '#3ee38a'];

export function createDash(data) {
  const m = data.meta;
  // implementation panel
  const u = m.utilization;
  $('util').innerHTML = ['LUT', 'FF', 'BRAM36'].map((k) => {
    const [a, b] = u[k]; const p = (a / b * 100);
    return `<div class="util-row">${k}: <b>${a.toLocaleString('en-US')}</b> / ${b.toLocaleString('en-US')} (${p.toFixed(1)} %)<div class="bar"><i style="width:${Math.max(2, p)}%"></i></div></div>`;
  }).join('') + `<div class="util-row">Timing at ${u.clock_MHz} MHz: WNS <b>+${u.WNS_ns.toFixed(3)} ns</b>, WHS <b>+${u.WHS_ns.toFixed(3)} ns</b></div>
  <div class="util-row">Simulation: testbench <b>${m.sim_checks.testbench}</b>, sim vs board <b>${m.sim_checks.sim_vs_board}</b></div>`;
  // hierarchy
  $('hier').innerHTML = [
    ['system (Zynq PS7 + PL)', ''],
    ['└ ht_detect IP', ''],
    ['  ├ axi4_lite_slave', 'axi'],
    ['  │ ├ register_bank', 'reg'],
    ['  │ ├ sync_fifo  16×8', 'fifo'],
    ['  │ └ <span class="t">trojan_ctrl</span>', 'tctrl'],
    ['  │   ├ <span class="t">trojan_toggle_bank</span> ×2 (T1, T2)', 't1'],
    ['  │   ├ <span class="t">trojan_bram_hammer</span> (T3)', 't3'],
    ['  │   └ <span class="t">T4 in FIFO data path</span>', 't4'],
    ['  └ monitor_axi_slave', 'mon'],
    ['    ├ ro_scan_ctrl', 'mon'],
    ['    └ <span class="s">ro_sensor</span> ×8 → ro_cell (7 LUT)', 'ro'],
  ].map(([t, id]) => `<div data-id="${id}">${t}</div>`).join('');
  // end card
  $('results-grid').innerHTML = [
    ['0.01 %', 'false alarms, no Trojan (live, fast alarm)'],
    ['> 99 %', 'T1, T3 samples alarmed · T2 99 % incl. slow alarm'],
    ['98.6 %', 'T4 caught by the FIFO read-back check'],
    ['0', 'board-vs-RTL mismatches in both Vivado replays'],
    ['99.8–100 %', 'detection at positions A, B and C'],
    ['22 / 22', 'simulation matches the board'],
    ['+0.92 ns', 'setup slack at 100 MHz'],
    ['No golden chip', 'needed for detection'],
  ].map(([a, b]) => `<div><b>${a}</b><span>${b}</span></div>`).join('');

  const roC = $('c-ro').getContext('2d');
  const scC = $('c-score').getContext('2d');
  const wT = $('w-trojan').getContext('2d');
  const wG = $('w-golden').getContext('2d');
  let lastKey = '';

  function drawRo(dev, sig) {
    const g = roC, W = 600, H = 230;
    g.clearRect(0, 0, W, H);
    const mid = 92, sc = 0.32;   // pixels per count
    g.strokeStyle = 'rgba(120,180,230,.25)'; g.beginPath(); g.moveTo(30, mid); g.lineTo(W, mid); g.stroke();
    g.fillStyle = '#8aa0b8'; g.font = '16px Consolas';
    g.fillText('+50', 0, mid - 50 * sc * 1 + 5); g.fillText('−200', 0, mid + 200 * sc + 5);
    g.strokeStyle = 'rgba(120,180,230,.1)';
    [-200, -100, 50].forEach((v) => { g.beginPath(); g.moveTo(30, mid - v * sc); g.lineTo(W, mid - v * sc); g.stroke(); });
    for (let k = 0; k < 8; k++) {
      const v = dev ? dev[k] : 0;
      const x = 52 + k * 68, bw = 44;
      const h = Math.max(-60, Math.min(220, -v)) * sc;
      const c = v < -60 ? '#ff4d5e' : v < -25 ? '#ff9b3d' : '#38d6ff';
      g.fillStyle = c; g.fillRect(x, mid, bw, h || 1);
      if (sig) { g.strokeStyle = '#ffc63d'; g.setLineDash([4, 3]); g.strokeRect(x - 2, mid, bw + 4, Math.max(-60, Math.min(220, -sig[k])) * sc); g.setLineDash([]); }
      g.fillStyle = '#dbe7f3'; g.font = 'bold 16px Consolas'; g.fillText('RO' + k, x + 4, H - 8);
      g.fillStyle = '#8aa0b8'; g.font = '14px Consolas'; g.fillText((v >= 0 ? '+' : '') + Math.round(v), x + 2, H - 30);
    }
  }
  function drawScore(run, i, span = 700) {
    const g = scC, W = 600, H = 200;
    g.clearRect(0, 0, W, H);
    const y = (s) => 16 + (Math.min(0, Math.max(-60, s)) / -60) * (H - 36);
    g.strokeStyle = 'rgba(120,180,230,.12)';
    [0, -20, -40, -60].forEach((v) => { g.beginPath(); g.moveTo(34, y(v)); g.lineTo(W, y(v)); g.stroke(); g.fillStyle = '#8aa0b8'; g.font = '14px Consolas'; g.fillText(String(v), 0, y(v) + 5); });
    if (!run) return;
    const a = Math.max(0, i - span);
    // shade commanded Trojan windows
    for (let j = a; j <= i; j++) {
      const c = run.cond[j];
      if (c !== 'normal') { g.fillStyle = TCOL[+c[1] - 1] + '26'; g.fillRect(34 + (j - a) / span * (W - 34), 10, (W - 34) / span + 1, H - 26); }
    }
    g.strokeStyle = '#ff4d5e'; g.setLineDash([6, 4]); g.beginPath(); g.moveTo(34, y(run.threshold)); g.lineTo(W, y(run.threshold)); g.stroke(); g.setLineDash([]);
    g.strokeStyle = '#7fd2ff'; g.lineWidth = 1.4; g.beginPath();
    for (let j = a; j <= i; j++) { const x = 34 + (j - a) / span * (W - 34); j === a ? g.moveTo(x, y(run.score[j])) : g.lineTo(x, y(run.score[j])); }
    g.stroke(); g.lineWidth = 1;
    g.fillStyle = '#fff'; g.font = 'bold 15px Consolas';
    g.fillText(`score ${run.score[i].toFixed(1)}${run.score[i] < -60 ? ' (off scale)' : ''}`, W - 230, 14);
  }
  function verdictOf(run, i) {
    const f = run.found[i], alarm = run.fast[i] || run.slow[i] || run.fifo[i];
    // found_mask = the board dashboard's Trojan identifier (its guess of which Trojan), shown separately
    const names = [0, 1, 2, 3].filter((k) => f >> k & 1).map((k) => 'T' + (k + 1));
    const guess = names.length ? `identifier guess: ${names.join(' + ')}` : '';
    if (run.fifo[i]) return { txt: 'TROJAN DETECTED', sub: 'FIFO read-back mismatch' + (guess ? ' · ' + guess : ''), alarm: true };
    if (run.fast[i]) return { txt: 'TROJAN DETECTED', sub: '3-of-5 GMM alarm' + (guess ? ' · ' + guess : ''), alarm: true };
    if (run.slow[i]) return { txt: 'TROJAN DETECTED', sub: 'slow 3-of-20 alarm' + (guess ? ' · ' + guess : ''), alarm: true };
    return { txt: 'no Trojan', sub: 'score above threshold', alarm: false };
  }

  function waveform(g, run, i, title) {
    const W = 1100, H = 170, x0 = 110;
    g.fillStyle = '#000'; g.fillRect(0, 0, W, H);
    const rows = ['commanded', 'armed', 'DETECTED', 'GMM score'];
    g.font = '13px Consolas';
    rows.forEach((r, k) => { g.fillStyle = '#9fe870'; g.fillText(r, 6, 26 + k * 36 + (k === 3 ? 14 : 0)); });
    const n = run.n, xs = (j) => x0 + (j / n) * (W - x0 - 6);
    g.strokeStyle = 'rgba(90,120,90,.35)';
    for (let k = 0; k < 4; k++) { g.beginPath(); g.moveTo(x0, 36 + k * 36); g.lineTo(W, 36 + k * 36); g.stroke(); }
    const step = Math.max(1, Math.floor(n / 900));
    for (let j = 0; j <= i; j += step) {
      const x = xs(j), w = Math.max(1, xs(step) - xs(0) + 0.5);
      const c = run.cond[j];
      if (c !== 'normal') { g.fillStyle = TCOL[+c[1] - 1]; g.fillRect(x, 14, w, 16); }
      if (run.armed[j]) { g.fillStyle = '#ffc63d'; g.fillRect(x, 50, w, 16); }
      const alarm = run.fast[j] || run.fifo[j];
      if (alarm) { g.fillStyle = '#ff4d5e'; g.fillRect(x, 86, w, 16); }
    }
    // analog GMM trace (clipped at -60)
    const ya = (s) => 112 + (Math.min(0, Math.max(-60, s)) / -60) * 52;
    g.strokeStyle = '#00ff6a'; g.beginPath();
    for (let j = 0; j <= i; j += step) { const x = xs(j); j === 0 ? g.moveTo(x, ya(run.score[j])) : g.lineTo(x, ya(run.score[j])); }
    g.stroke();
    g.strokeStyle = '#ff4d5e'; g.setLineDash([5, 4]); g.beginPath(); g.moveTo(x0, ya(run.threshold)); g.lineTo(W, ya(run.threshold)); g.stroke(); g.setLineDash([]);
    g.strokeStyle = '#ffff00'; g.beginPath(); g.moveTo(xs(i), 8); g.lineTo(xs(i), H); g.stroke();
    g.fillStyle = '#ffff00'; g.fillText(`sample ${i.toLocaleString('en-US')}`, Math.min(W - 120, xs(i) + 4), H - 4);
  }

  function screen(tex, run, i, title) {
    const g = tex.userData.ctx, W = 1280, H = 720;
    g.fillStyle = '#02060c'; g.fillRect(0, 0, W, H);
    g.fillStyle = '#38d6ff'; g.font = 'bold 34px Segoe UI'; g.fillText('HT detector · live', 40, 60);
    g.fillStyle = '#8aa0b8'; g.font = '24px Segoe UI'; g.fillText(title, 40, 98);
    if (!run) { tex.needsUpdate = true; return; }
    const v = verdictOf(run, i);
    g.fillStyle = v.alarm ? '#ff4d5e' : '#3ee38a'; g.font = 'bold 58px Segoe UI'; g.fillText(v.txt, 40, 180);
    g.fillStyle = '#8aa0b8'; g.font = '26px Segoe UI'; g.fillText(v.sub, 40, 222);
    // trace
    const span = 900, a = Math.max(0, i - span), y = (s) => 250 + (Math.min(0, Math.max(-60, s)) / -60) * 400;
    g.strokeStyle = 'rgba(120,180,230,.2)'; g.strokeRect(40, 240, W - 80, 420);
    g.strokeStyle = '#ff4d5e'; g.setLineDash([10, 8]); g.beginPath(); g.moveTo(40, y(run.threshold)); g.lineTo(W - 40, y(run.threshold)); g.stroke(); g.setLineDash([]);
    g.strokeStyle = '#7fd2ff'; g.lineWidth = 2; g.beginPath();
    for (let j = a; j <= i; j++) { const x = 40 + (j - a) / span * (W - 80); j === a ? g.moveTo(x, y(run.score[j])) : g.lineTo(x, y(run.score[j])); }
    g.stroke(); g.lineWidth = 1;
    g.fillStyle = '#fff'; g.font = '26px Consolas'; g.fillText(`sample ${i}  score ${run.score[i].toFixed(1)}  cmd ${run.cond[i]}`, 40, 700);
    tex.needsUpdate = true;
  }

  return {
    update(st) {
      // st: { run, i, chipName, sig, axi, posLabel }
      const run = st.run;
      const key = `${run ? run.chip : '-'}:${st.i}:${st.sigKey || ''}`;
      if (key !== lastKey) {
        lastKey = key;
        if (run) {
          const i = st.i;
          $('d-chip').textContent = run.chip === 'golden' ? 'golden (no Trojan logic)' : 'Trojan chip · bitstream A';
          $('d-run').textContent = run.run.replace('_board', '');
          $('d-sample').textContent = `${i.toLocaleString('en-US')} / ${run.n.toLocaleString('en-US')}`;
          $('d-cmd').textContent = run.cond[i] === 'normal' ? 'all disarmed' : run.cond[i] + ' forced on';
          $('d-env').textContent = run.temp[i] != null ? `${run.temp[i].toFixed(1)} °C / ${run.vcc[i].toFixed(3)} V` : '—';
          drawRo(run.dev[i], st.sig);
          drawScore(run, i);
          const v = verdictOf(run, i);
          const vd = $('verdict'); vd.innerHTML = `${v.txt}<small>${v.sub}</small>`; vd.className = 'verdict' + (v.alarm ? ' alarm' : '');
          [['l-raw', run.score[i] < run.threshold], ['l-fast', run.fast[i]], ['l-slow', run.slow[i]], ['l-fifo', run.fifo[i]]].forEach(([id, on]) => $(id).classList.toggle('on', !!on));
          for (let k = 0; k < 4; k++) {
            const a = run.armed[i] >> k & 1, p = run.payload[i] >> k & 1;
            const ea = $('a' + (k + 1)), ep = $('p' + (k + 1)), es = $('s' + (k + 1));
            ea.textContent = a; ea.className = a ? 'arm' : '';
            ep.textContent = p; ep.className = p ? 'on' : '';
            es.textContent = p ? '3' : a ? '1–2' : '0'; es.className = '';
          }
          $('tstat-note').textContent = 'board status bits (armed / payload) · state inferred: 0 DISARMED, 1–2 ARMED/TRIGGERED, 3 ACTIVE';
        } else {
          ['d-chip', 'd-run', 'd-sample', 'd-cmd', 'd-env'].forEach((id) => { $(id).textContent = '—'; });
          drawRo(st.sig ? st.sig : null, st.sig);
          drawScore(null, 0);
          const vd = $('verdict'); vd.textContent = st.sig ? `position ${st.posLabel}: mean shift, T1 on` : 'waiting for samples'; vd.className = 'verdict idle';
          ['l-raw', 'l-fast', 'l-slow', 'l-fifo'].forEach((id) => $(id).classList.remove('on'));
          if (st.fsm) {
            for (let k = 0; k < 4; k++) {
              const s = Math.round(st.fsm[k]);
              const ea = $('a' + (k + 1)), ep = $('p' + (k + 1)), es = $('s' + (k + 1));
              ea.textContent = s >= 1 && s <= 3 ? 1 : 0; ea.className = s >= 1 && s <= 3 ? 'arm' : '';
              ep.textContent = s === 3 ? 1 : 0; ep.className = s === 3 ? 'on' : '';
              es.textContent = s; es.className = '';
            }
            $('tstat-note').textContent = 'trojan_ctrl.v states (RTL): 0 DISARMED · 1 ARMED · 2 TRIGGERED · 3 ACTIVE · 4 EXPIRED';
          }
        }
      }
    },
    axi(state) {
      const log = $('axi-log');
      if (!state || !state.started) { if (log.dataset.k !== '-1') { log.innerHTML = '<div style="color:#8aa0b8">idle</div>'; log.dataset.k = '-1'; $('fifo-fill').style.width = '0%'; $('fifo-lvl').textContent = '0 / 16'; } return; }
      if (log.dataset.k === String(state.k)) return;
      log.dataset.k = String(state.k);
      log.innerHTML = AXI_TXNS.slice(0, state.k + 1).slice(-7).map((t, j, arr) =>
        `<div class="${j === arr.length - 1 ? 'new' : ''}"><span class="${t.rw === 'W' ? 'w' : 'r'}">${t.rw === 'W' ? 'WR' : 'RD'}</span> ${hex2(t.addr)} ${t.reg.padEnd(4)} ${hex8(t.data)}  <span style="color:#8aa0b8">${t.note}</span></div>`).join('');
      $('fifo-fill').style.width = `${state.level / 16 * 100}%`;
      $('fifo-lvl').textContent = `${state.level} / 16`;
    },
    waves(it, ig, shots) {
      waveform(wT, data.trojan, it, 'Trojan chip');
      waveform(wG, data.golden, ig, 'Golden chip');
      $('replay').classList.toggle('shots', !!shots);
    },
    screen,
    verdictOf,
    highlightHier(id) {
      document.querySelectorAll('#hier div').forEach((d) => d.classList.toggle('hl', !!id && (d.dataset.id === id || (id.startsWith('ro') && d.dataset.id === 'ro') || (id === 't2' && d.dataset.id === 't1'))));
    },
  };
}
