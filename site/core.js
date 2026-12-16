// Shared helpers: pinned scroll scenes, canvas setup, formats.
export const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
export const small = matchMedia("(max-width: 820px)").matches;
export const COLORS = { stat: "#5DCAA5", ml: "#AFA9EC", ICME: "#E24B4A", "ICME candidate": "#E88A8A", SIR: "#EF9F27", HSS: "#97C459", Unclassified: "#8a8892", Dst: "#85B7EB", raw: "#B3B3B3" };
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const lerp = (a, b, t) => a + (b - a) * t;
export const ease = (t) => (t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2);
export const part = (u, a, b) => ease(clamp((u - a) / (b - a)));      // progress of one part of a step
export const fmt = {
  raw: String, plain: (v) => String(Math.round(v * 10) / 10), int: (v) => Math.round(v).toLocaleString("en-US"),
  pct: (v) => Math.round(v * 100) + "%", pct1: (v) => (v * 100).toFixed(1) + "%", times: (v) => v.toFixed(1) + "×",
};
const cache = {};
export const load = (name) => (cache[name] ??= fetch(`data/${name}.json`).then((r) => { if (!r.ok) throw new Error(name + " did not load"); return r.json(); }));
export const image = (src) => new Promise((ok) => { const i = new Image(); i.onload = i.onerror = () => ok(i); i.src = src; });
export const HOUR = 36e5;
export const time = (s) => Date.parse(s);
export const rgba = (hex, a) => `rgba(${parseInt(hex.slice(1, 3), 16)},${parseInt(hex.slice(3, 5), 16)},${parseInt(hex.slice(5, 7), 16)},${a})`;
export const rng = (seed) => () => { seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };

export function fit(canvas, most = 2) {
  const d = Math.min(devicePixelRatio || 1, small ? 1.5 : most), w = canvas.clientWidth, h = canvas.clientHeight;
  if (canvas.width !== Math.round(w * d) || canvas.height !== Math.round(h * d)) { canvas.width = Math.round(w * d); canvas.height = Math.round(h * d); }
  const c = canvas.getContext("2d");
  c.setTransform(d, 0, 0, d, 0, 0); c.clearRect(0, 0, w, h);
  return [c, w, h];
}
export const font = (c, size, family = "JetBrains Mono", weight = 500) => (c.font = `${weight} ${size}px "${family}", sans-serif`);
export function glowLine(c, color, width, blur = 14) {        // glow from a few wide faint strokes: far faster than canvas shadows
  const a = c.globalAlpha; c.strokeStyle = color; c.lineJoin = c.lineCap = "round";
  for (const [k, f] of [[1, 0.05], [0.55, 0.08], [0.25, 0.14]]) { c.globalAlpha = a * f; c.lineWidth = width + blur * k; c.stroke(); }
  c.globalAlpha = a; c.lineWidth = width; c.stroke();
}

const scenes = [];
// A tall section with a sticky stage. Its articles are the steps; draw() gets the step i and how far into it we are (u).
export class Scene {
  constructor(el, draw, { onVisible } = {}) {
    this.el = el; this.draw = draw; this.onVisible = onVisible; this.canvas = el.querySelector("canvas"); this.joined = el.dataset.join; this.p = 0; this.seen = false;
    this.steps = [...el.querySelectorAll(".copy > article")];
    el.style.height = this.steps.length * 115 + 100 + "vh";
    scenes.push(this);
  }
  frame(t) {
    const r = this.el.getBoundingClientRect(), enter = clamp(1 - r.top / innerHeight), visible = r.top < innerHeight && r.bottom > 0;
    if (visible !== this.seen) { this.seen = visible; this.onVisible?.(visible); this.snap = true; }
    if (this.joined) this.el.classList.toggle("live", this.joined === "next" ? r.bottom >= innerHeight - 1 : r.top <= 1);
    if (!visible) return;
    const n = this.steps.length, goal = clamp(-r.top / (r.height - innerHeight), 0, 0.99999) * n;
    this.p = reduced || this.snap ? goal : lerp(this.p, goal, 0.14); this.snap = false;
    const i = Math.min(n - 1, Math.floor(this.p)), u = reduced ? 0.6 : this.p - i;
    if (i !== this.i) { this.i = i; this.steps.forEach((s, k) => { s.classList.toggle("on", k === i); s.classList.toggle("past", k < i); }); }
    const [c, w, h] = this.canvas ? fit(this.canvas, this.el.classList.contains("full") ? 1.25 : 2) : [];
    this.draw({ c, w, h, i, u, t: reduced ? 3 : t, n, enter });
  }
}
export function startLoop(extra) {
  const tick = (ms) => { for (const s of scenes) s.frame(ms / 1000); extra(); requestAnimationFrame(tick); };
  requestAnimationFrame(tick);
}
