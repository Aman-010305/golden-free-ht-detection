// Loads the measured board data exported by python/export_animation_data.py.
export async function loadData(onMsg = () => {}) {
  const get = async (u) => {
    const r = await fetch(u);
    if (!r.ok) throw new Error(`cannot load ${u} (${r.status})`);
    return r.json();
  };
  onMsg('Loading board data…');
  const [meta, trojan, golden] = await Promise.all([get('data/meta.json'), get('data/run_trojan.json'), get('data/run_golden.json')]);
  onMsg('Computing sensor baselines…');
  for (const run of [trojan, golden]) baseline(run);
  const calIdx = [];
  trojan.cond.forEach((c, i) => { if (c === 'normal' && calIdx.length < 250) calIdx.push(i); });
  const data = { meta, trojan, golden, calIdx: calIdx.slice(50) };
  data.pca = pca(trojan);
  return data;
}

// deviation of each RO count from a rolling clean baseline (mean of the last 200 samples
// with no Trojan commanded) — the same idea as the detector's re-learning after a disarm
function baseline(run) {
  const W = 200;
  const buf = [], sum = new Array(8).fill(0);
  run.dev = new Array(run.n);
  let last = run.ro_mean.slice();
  for (let i = 0; i < run.n; i++) {
    const r = run.ro[i];
    run.dev[i] = r.map((v, k) => v - last[k]);
    if (run.cond[i] === 'normal') {
      buf.push(r); r.forEach((v, k) => { sum[k] += v; });
      if (buf.length > W) { const o = buf.shift(); o.forEach((v, k) => { sum[k] -= v; }); }
      if (buf.length >= 50) last = sum.map((s) => s / buf.length);
    }
  }
}

// top-3 principal axes of the deviation vectors (power iteration with deflation)
function pca(run) {
  const X = [];
  for (let i = 0; i < run.n; i += 4) X.push(run.dev[i]);
  const C = Array.from({ length: 8 }, () => new Array(8).fill(0));
  const mean = new Array(8).fill(0);
  X.forEach((x) => x.forEach((v, k) => { mean[k] += v / X.length; }));
  X.forEach((x) => { for (let a = 0; a < 8; a++) for (let b = 0; b < 8; b++) C[a][b] += (x[a] - mean[a]) * (x[b] - mean[b]) / X.length; });
  const vecs = [];
  for (let e = 0; e < 3; e++) {
    let v = Array.from({ length: 8 }, (_, k) => 1 + k * 0.1 * (e + 1));
    let lam = 0;
    for (let it = 0; it < 200; it++) {
      const w = C.map((row) => row.reduce((s, c, k) => s + c * v[k], 0));
      lam = Math.hypot(...w);
      v = w.map((x) => x / (lam || 1));
    }
    vecs.push(v);
    for (let a = 0; a < 8; a++) for (let b = 0; b < 8; b++) C[a][b] -= lam * v[a] * v[b];
  }
  return vecs;
}
