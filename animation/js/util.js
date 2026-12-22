// Shared helpers: materials, labels, canvas textures, flow particles, keyframe tracks.
import * as THREE from 'three';
import { CSS2DObject } from 'three/addons/renderers/CSS2DRenderer.js';

export const COL = {
  cyan: 0x38d6ff, blue: 0x2a7fff, green: 0x3ee38a, red: 0xff4d5e, orange: 0xff9b3d,
  magenta: 0xe05cff, amber: 0xffc63d, white: 0xffffff,
};
export const TROJAN_COL = [0xff4d5e, 0xff9b3d, 0xb76bff, 0x3ee38a];

export function std(color, rough = 0.5, metal = 0, extra = {}) {
  return new THREE.MeshStandardMaterial({ color, roughness: rough, metalness: metal, ...extra });
}
export function glowMat(color, intensity = 2) {
  return new THREE.MeshStandardMaterial({ color: 0x050505, emissive: color, emissiveIntensity: intensity, roughness: 0.4 });
}
export function hdrBasic(color, k = 3, extra = {}) {
  return new THREE.MeshBasicMaterial({ color: new THREE.Color(color).multiplyScalar(k), ...extra });
}

export function box(w, h, d, mat, shadow = true) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
  m.castShadow = shadow; m.receiveShadow = true;
  return m;
}

export function label(html, cls = 'lbl') {
  const d = document.createElement('div');
  d.className = cls;
  d.innerHTML = html;
  const o = new CSS2DObject(d);
  o.userData.el = d;
  return o;
}
export function setLabel(o, html) {
  if (o.userData.html !== html) { o.userData.el.innerHTML = html; o.userData.html = html; }
}
export function showLabel(o, on, opacity = 1) {
  const v = on && opacity > 0.02;
  o.visible = v;
  o.userData.el.style.opacity = v ? String(Math.min(1, opacity)) : '0';
  o.userData.el.style.display = v ? '' : 'none';
}

export function canvasTex(w, h, draw) {
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  const g = c.getContext('2d');
  draw(g, w, h);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  t.userData = { canvas: c, ctx: g };
  return t;
}

export function radialTex(color = '255,80,60') {
  return canvasTex(256, 256, (g, w, h) => {
    const r = g.createRadialGradient(w / 2, h / 2, 0, w / 2, h / 2, w / 2);
    r.addColorStop(0, `rgba(${color},1)`);
    r.addColorStop(0.4, `rgba(${color},0.45)`);
    r.addColorStop(1, `rgba(${color},0)`);
    g.fillStyle = r; g.fillRect(0, 0, w, h);
  });
}

// glowing tube + moving particles along a curve
export class Flow {
  constructor(curve, { color = COL.cyan, n = 14, radius = 0.01, size = 0.025, tube = true, tubeOpacity = 0.35 } = {}) {
    this.curve = curve;
    this.group = new THREE.Group();
    if (tube) {
      this.tubeMat = new THREE.MeshBasicMaterial({ color: new THREE.Color(color).multiplyScalar(0.9), transparent: true, opacity: tubeOpacity, depthWrite: false });
      this.tube = new THREE.Mesh(new THREE.TubeGeometry(curve, 64, radius, 6, false), this.tubeMat);
      this.group.add(this.tube);
      this.baseTubeOpacity = tubeOpacity;
    }
    this.n = n;
    this.pMat = hdrBasic(color, 4, { transparent: true, opacity: 1, depthWrite: false });
    this.parts = new THREE.InstancedMesh(new THREE.SphereGeometry(size, 10, 8), this.pMat, n);
    this.parts.frustumCulled = false;
    this.group.add(this.parts);
    this.m = new THREE.Matrix4();
    this.update(0, 0);
  }
  update(phase, intensity, dir = 1) {
    const vis = intensity > 0.01;
    this.parts.visible = vis;
    this.pMat.opacity = Math.min(1, intensity);
    if (this.tube) this.tubeMat.opacity = this.baseTubeOpacity * (0.25 + 0.75 * Math.min(1, intensity));
    if (!vis) return;
    for (let k = 0; k < this.n; k++) {
      let u = ((k / this.n) + phase) % 1;
      if (dir < 0) u = 1 - u;
      const p = this.curve.getPointAt(u);
      this.m.makeTranslation(p.x, p.y, p.z);
      this.parts.setMatrixAt(k, this.m);
    }
    this.parts.instanceMatrix.needsUpdate = true;
  }
  setBase(opacity) { if (this.tube) this.baseTubeOpacity = opacity; }
}

export function arc(a, b, h = 0.1) {
  const mid = a.clone().add(b).multiplyScalar(0.5);
  mid.y += h;
  return new THREE.QuadraticBezierCurve3(a, mid, b);
}

// ---------------- keyframe tracks (deterministic, seekable) ----------------
const gs = window.gsap;
const EASE = {
  lin: (t) => t,
  io: gs ? gs.parseEase('power2.inOut') : (t) => t * t * (3 - 2 * t),
  out: gs ? gs.parseEase('power3.out') : (t) => 1 - Math.pow(1 - t, 3),
  in: gs ? gs.parseEase('power2.in') : (t) => t * t,
  sine: gs ? gs.parseEase('sine.inOut') : (t) => 0.5 - 0.5 * Math.cos(Math.PI * t),
  step: (t) => (t < 1 ? 0 : 1),
};
// keys: [[t, value, ease?], ...]; ease applies to the segment that ends at that key
export function track(keys) {
  return (t) => {
    if (t <= keys[0][0]) return keys[0][1];
    for (let i = 1; i < keys.length; i++) {
      const k = keys[i];
      if (t <= k[0]) {
        const p = keys[i - 1];
        const u = (t - p[0]) / Math.max(1e-6, k[0] - p[0]);
        const f = (EASE[k[2]] || EASE.io)(u);
        return p[1] + (k[1] - p[1]) * f;
      }
    }
    return keys[keys.length - 1][1];
  };
}
// pulse: 0 outside [a,b], fades in/out over `r` seconds
export function window01(t, a, b, r = 0.6) {
  if (t < a || t > b) return 0;
  return Math.min(1, (t - a) / r, (b - t) / r);
}
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };
export const lerp = (a, b, t) => a + (b - a) * t;
export const hex2 = (v) => '0x' + v.toString(16).toUpperCase().padStart(2, '0');
export const hex8 = (v) => '0x' + (v >>> 0).toString(16).toUpperCase().padStart(8, '0');
