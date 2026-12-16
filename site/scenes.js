// The explanation scenes. Each function returns draw({c, w, h, i, u, t}): i = step, u = progress inside the step, t = seconds.
import { COLORS, HOUR, clamp, ease, fit, font, glowLine, image, lerp, part, rgba, rng, small, time } from "./core.js";

const WHITE = "#f1eee9", DIM = "#8f8d95";
const R = rng(7);
const sprite = (color) => {          // soft round light, much cheaper than shadowBlur for thousands of particles
  const s = document.createElement("canvas"); s.width = s.height = 32;
  const c = s.getContext("2d"), g = c.createRadialGradient(16, 16, 0, 16, 16, 16);
  g.addColorStop(0, "rgba(255,255,255,.95)"); g.addColorStop(0.18, rgba(color, 0.8)); g.addColorStop(1, rgba(color, 0));
  c.fillStyle = g; c.fillRect(0, 0, 32, 32); return s;
};
const dot = (c, s, x, y, r) => c.drawImage(s, x - r, y - r, 2 * r, 2 * r);
const text = (c, s, x, y, color = DIM, size = 13, align = "left", family = "Inter", weight = 500) => { font(c, size, family, weight); c.fillStyle = color; c.textAlign = align; c.lineWidth = 5; c.lineJoin = "round"; c.strokeStyle = "rgba(9,9,15,.85)"; c.strokeText(s, x, y); c.fillText(s, x, y); };

/* ================= journey ================= */
export async function journey() {
  const [sun, globe] = await Promise.all([image("assets/sun-small.webp"), image("assets/earth.webp")]);
  const soft = document.createElement("canvas"); soft.width = soft.height = 1000;      // fade the square picture into space
  const sx = soft.getContext("2d"), fade = sx.createRadialGradient(500, 500, 400, 500, 500, 500); fade.addColorStop(0, "#000"); fade.addColorStop(1, "rgba(0,0,0,0)");
  sx.drawImage(sun, 0, 0, 1000, 1000); sx.globalCompositeOperation = "destination-in"; sx.fillStyle = fade; sx.fillRect(0, 0, 1000, 1000);
  const S = { warm: sprite("#ffb27a"), blue: sprite("#7db4ff"), red: sprite(COLORS.ICME), orange: sprite(COLORS.SIR), green: sprite(COLORS.HSS), white: sprite("#dfe8ff") };
  const P = Array.from({ length: small ? 520 : 1300 }, () => ({ x: R(), y: R(), z: R(), k: R() }));
  return ({ c, w, h, i, u, t }) => {
    const unit = Math.min(w, h), horizon = h * (small ? 0.36 : 0.44);
    c.globalCompositeOperation = "lighter";
    if (i === 0) {                                                  // pan from the Sun to Earth
      const pan = ease(clamp(u / 0.85)) * w * 1.15, sr = unit * 0.62, ex = w * 1.93 - pan, er = unit * 0.17;
      c.drawImage(soft, -sr * 1.28 - pan, horizon - sr * 1.28, sr * 2.56, sr * 2.56);
      for (const p of P) {
        const x = ((p.x * 2.2 + t * (0.035 + p.z * 0.02)) % 2.2) * w - pan, spread = 0.25 + 0.75 * clamp((x + pan) / w);
        if (x < -20 || x > ex - er * 1.6) continue;
        dot(c, x + pan < w * 0.9 ? S.warm : S.blue, x, horizon + (p.y - 0.5) * h * spread, 1.5 + p.z * 2.4);
      }
      const halo = c.createRadialGradient(ex, horizon, er * 0.9, ex, horizon, er * 1.7);
      halo.addColorStop(0, "rgba(90,160,255,.42)"); halo.addColorStop(1, "rgba(90,160,255,0)"); c.fillStyle = halo; c.fillRect(ex - er * 2, horizon - er * 2, er * 4, er * 4);
      c.globalCompositeOperation = "source-over"; c.drawImage(globe, ex - er, horizon - er, 2 * er, 2 * er);
      const sx = ex - er * 2.5, sy = horizon - er * 0.35;            // the spacecraft: a bright glint
      c.globalCompositeOperation = "lighter"; dot(c, S.white, sx, sy, 13 + 4 * Math.sin(t * 2.4));
      c.globalCompositeOperation = "source-over"; text(c, "Spacecraft", sx, sy - 24, WHITE, 14, "center", "Inter", 600);
      return;
    }
    const grow = part(u, 0, 0.35);
    if (i === 1) {                                                  // ICME: cloud with a smooth coiled field
      const cx = lerp(w * 0.28, w * 0.66, u), rx = unit * 0.36 * lerp(0.7, 1, grow), ry = unit * 0.25 * lerp(0.7, 1, grow);
      for (const p of P) { const x = ((p.x + t * 0.02) % 1) * w; dot(c, S.blue, x, p.y * h, 1.2 + p.z); }
      for (const p of P) {
        const a = p.x * 6.283 + t * 0.25 * (0.5 + p.z), q = Math.sqrt(p.y);
        dot(c, S.red, cx + Math.cos(a) * q * rx * 1.25, horizon + Math.sin(a) * q * ry * 1.25, 1.6 + p.k * 2.6);
      }
      for (let n = 0; n < 11; n++) {
        const s = (n + ((t * 0.25) % 1)) / 11 * 2 - 1, r = ry * Math.sqrt(Math.max(0, 1 - s * s));
        c.globalAlpha = 0.75 * grow; c.beginPath(); c.ellipse(cx + s * rx, horizon, r * 0.28, r, 0.35, 0, 6.283); glowLine(c, n % 2 ? "#ff8f7d" : COLORS.ICME, 1.3, 16);
      }
      c.globalAlpha = 1;
    } else if (i === 2) {                                           // SIR: fast wind piles up behind slow wind
      const jam = w * 0.56;
      for (const p of P) {
        const fast = p.k < 0.52;
        let x = fast ? ((p.x + t * 0.16 * (0.8 + p.z * 0.4)) % 1) * jam : jam + ((p.x + t * 0.03) % 1) * (w - jam);
        const d = fast ? (jam - x) / jam : (x - jam) / (w - jam);
        x = fast ? jam - jam * lerp(d, d ** 2.5, grow) : jam + (w - jam) * lerp(d, d ** 2.1, grow);
        const near = Math.exp(-(((x - jam) / (w * 0.09)) ** 2)) * grow, y = p.y * h + Math.sin(t * 2 + p.z * 40) * 5 * near;
        if (fast) { c.globalAlpha = 0.35; c.fillStyle = COLORS.SIR; c.fillRect(x - 26 * d - 4, y - 0.6, 26 * d, 1.2); c.globalAlpha = 1; }
        dot(c, near > 0.4 ? S.white : fast ? S.orange : S.blue, x, y, 1.6 + p.z * 2 + near * 2);
      }
      const g = c.createLinearGradient(jam - w * 0.14, 0, jam + w * 0.14, 0);
      g.addColorStop(0, "rgba(239,159,39,0)"); g.addColorStop(0.5, `rgba(239,159,39,${0.26 * grow})`); g.addColorStop(1, "rgba(239,159,39,0)"); c.fillStyle = g; c.fillRect(0, 0, w, h);
      c.globalCompositeOperation = "source-over";
      if (!small) { text(c, "Fast wind", jam * 0.42, h * 0.1, COLORS.SIR, 16, "center", "Inter", 600); text(c, "Slow wind", (jam + w) / 2 + 20, h * 0.1, "#9cc4ff", 16, "center", "Inter", 600); }
    } else if (i === 3) {                                           // HSS: thin, hot, fast
      for (const p of P.slice(0, P.length * 0.42)) {
        const x = ((p.x + t * (0.26 + p.z * 0.16)) % 1.1) * w, y = p.y * h + Math.sin(t * 9 + p.k * 60) * 2.5, len = 46 + p.z * 70;
        const g = c.createLinearGradient(x - len, 0, x, 0); g.addColorStop(0, "rgba(151,196,89,0)"); g.addColorStop(1, "rgba(190,232,130,.7)");
        c.fillStyle = g; c.fillRect(x - len, y - 0.8, len, 1.6); dot(c, S.green, x, y, 2 + p.z * 2.4);
      }
    } else {                                                        // shock: a sharp front
      const front = lerp(w * 0.12, w * 0.82, u), bend = (y) => front - ((y - h / 2) / h) ** 2 * w * 0.16;
      for (const p of P) {
        const y = p.y * h, b = bend(y), behind = p.k < 0.75, x = behind ? b - (p.x ** 1.4) * b : b + p.x * (w - b) + 4;
        dot(c, behind ? S.warm : S.blue, x + (behind ? Math.sin(t * 8 + p.z * 50) * 4 : 0), y, behind ? 1.8 + p.z * 3 : 1.2 + p.z);
      }
      c.beginPath(); for (let y = 0; y <= h; y += 12) c.lineTo(bend(y), y); glowLine(c, "#fff", 2.4, 34); glowLine(c, "#cfe0ff", 1, 60);
    }
    c.globalCompositeOperation = "source-over";
  };
}

/* ================= Earth, magnetosphere, aurora, Dst ================= */
export async function earth(storm) {
  const globe = await image("assets/earth.webp");
  const wind = sprite("#ffb27a"), green = sprite("#4dffa6"), cyan = sprite("#8fe4ff");
  const P = Array.from({ length: small ? 260 : 620 }, () => ({ x: -11 + R() * 34, y: (R() - 0.5) * 22, k: R() }));
  const A = Array.from({ length: small ? 90 : 200 }, () => ({ L: 6 + R() * 4, s: R(), v: 0.14 + R() * 0.2, n: R() < 0.5 ? 1 : -1, day: R() < 0.3 }));
  // dipole field line, squeezed on the day side (left) and pulled into a tail on the night side
  const point = (L, lat, day, push) => {
    const r = L * Math.cos(lat) ** 2, x = r * Math.cos(lat) * (day ? -1 : 1), y = -r * Math.sin(lat);
    return x < 0 ? [x / (1 + 0.055 * push * -x), y * (1 + 0.02 * push)] : [x * (1 + 0.16 * push * Math.max(0, x - 1.5)), y / (1 + 0.035 * push * x)];
  };
  const t0 = time(storm.t0), from = Math.round((time("2015-03-17T00:00Z") - t0) / HOUR), span = 40;
  let last = 0;
  return ({ c, w, h, i, u, t }) => {
    const zoom = i === 2 ? 1 + 2.1 * part(u, 0.02, 0.5) : i === 3 ? 1 + 2.1 * (1 - part(u, 0, 0.2)) : 1, R0 = Math.min(w, h) * (small ? 0.05 : 0.058) * zoom, cx = w * (small ? 0.4 : 0.47), cy = h * (small ? 0.36 : 0.43), X = (x) => cx + x * R0, Y = (y) => cy + y * R0;
    const push = i === 0 ? part(u, 0.05, 0.6) * 1.2 : 1.2, south = i === 0 ? 0 : i === 1 ? part(u, 0.15, 0.45) : 1, open = i === 0 ? 0 : i === 1 ? part(u, 0.45, 0.75) : 1, aur = i < 2 ? 0 : i === 2 ? part(u, 0.1, 0.6) : 1;
    const dt = Math.min(0.05, Math.max(0, t - last)); last = t;
    c.globalCompositeOperation = "lighter";
    const nose = point(10, 0, true, push)[0] - 1.2;
    for (const p of P) {                                            // wind flows around the shield, like water around a stone
      const m = -nose, q = p.y * 1.35, r2 = Math.max(m * m, p.x * p.x + q * q), vx = p.x < 0 ? 1 - (m * m * (p.x * p.x - q * q)) / r2 ** 2 : 1 + (m * m) / Math.max(m * m, q * q), vy = p.x < 0 ? (-2 * m * m * p.x * q) / r2 ** 2 / 1.35 : 0;
      p.x += vx * dt * 3.6; p.y += vy * dt * 3.6;
      if (p.x > 24 || Math.abs(p.y) > 14) { p.x = -14 - p.k * 5; p.y = (R() - 0.5) * 15; }
      if (p.x * p.x + (p.y * 1.35) ** 2 > m * m * 0.96 && (p.x < 0 || Math.abs(p.y) * 1.35 > m * 0.96)) dot(c, wind, X(p.x), Y(p.y), 2 + p.k * 2.2);
    }
    for (const day of [true, false]) for (let L = 2; L <= 10; L += 1) {
      const end = Math.acos(Math.sqrt(1 / L)); c.beginPath();
      for (let k = -40; k <= 40; k++) { const [x, y] = point(L, (end * k) / 40, day, push); c.lineTo(X(x), Y(y)); }
      const outer = L > 8, col = open > 0 && outer ? "#9dfcff" : "#4d9fe8";
      c.globalAlpha = outer ? 0.55 + 0.3 * open : 0.5; glowLine(c, col, outer ? 1.6 : 1.1, outer ? 18 + 14 * open : 10);
    }
    c.globalAlpha = 1;
    if (open > 0) {                                                 // the door
      const x = X(nose + 0.8), r = R0 * (2.2 + 0.4 * Math.sin(t * 5)) * open, g = c.createRadialGradient(x, cy, 0, x, cy, r);
      g.addColorStop(0, `rgba(255,255,255,${0.95 * open})`); g.addColorStop(0.2, `rgba(255,210,150,${0.6 * open})`); g.addColorStop(1, "rgba(255,120,60,0)"); c.fillStyle = g; c.fillRect(x - r, cy - r, 2 * r, 2 * r);
    }
    if (aur > 0) for (const a of A) {                               // particles follow field lines to the poles
      const q = (a.s + t * a.v) % 1, [x, y] = point(a.L, a.n * Math.acos(Math.sqrt(1 / a.L)) * q ** 0.7, a.day, push);
      c.globalAlpha = aur * (q > 0.9 ? 0.35 : 0.9); dot(c, q > 0.82 ? green : cyan, X(x), Y(y), 2 + 1.4 * q); c.globalAlpha = 1;
    }
    c.globalCompositeOperation = "source-over";
    const halo = c.createRadialGradient(cx, cy, R0 * 0.92, cx, cy, R0 * 1.5); halo.addColorStop(0, "rgba(100,170,255,.55)"); halo.addColorStop(1, "rgba(100,170,255,0)");
    c.fillStyle = halo; c.beginPath(); c.arc(cx, cy, R0 * 1.5, 0, 7); c.fill(); c.drawImage(globe, cx - R0, cy - R0, 2 * R0, 2 * R0);
    if (aur > 0) {
      c.globalCompositeOperation = "lighter";
      const rays = small ? 70 : 150; c.lineCap = "butt";              // curtains of light standing on an oval around each pole
      for (const s of [-1, 1]) for (let k = 0; k < rays; k++) {
        const g = (k / rays) * 6.283, flick = 0.55 + 0.45 * Math.sin(g * 5 + t * 1.3) * Math.sin(g * 11 - t * 2.1), front = 0.45 + 0.55 * Math.max(0, Math.sin(g) * -s);
        const x = cx + Math.cos(g) * R0 * 0.44, y = cy + s * R0 * 0.88 + Math.sin(g) * R0 * 0.1, tall = R0 * (0.16 + 0.34 * flick), lean = Math.cos(g) * tall * 0.35, f = c.createLinearGradient(x, y, x + lean, y + s * tall);
        f.addColorStop(0, "rgba(40,255,150,0)"); f.addColorStop(0.12, "rgba(60,255,150,.8)"); f.addColorStop(0.45, "rgba(40,200,150,.36)"); f.addColorStop(0.75, "rgba(220,50,100,.26)"); f.addColorStop(1, "rgba(150,60,220,0)");
        c.globalAlpha = aur * Math.min(1, flick * front * 1.15); c.strokeStyle = f; c.lineWidth = (R0 * 2.9) / rays; c.beginPath(); c.moveTo(x, y); c.lineTo(x + lean, y + s * tall); c.stroke();
      }
      c.globalAlpha = 1; c.globalCompositeOperation = "source-over";
    }
    if (i < 2) {                                                    // direction of the wind's field
      const x = small ? 46 : X(nose - 4), y = small ? h * 0.13 + R0 * 1.5 : cy, a = lerp(-Math.PI / 2, Math.PI / 2, south), L = R0 * 1.5, col = south > 0.5 ? "#ff9a6b" : "#dfe8ff";
      c.save(); c.translate(x, y); c.rotate(a); c.beginPath(); c.moveTo(-L, 0); c.lineTo(L, 0); c.moveTo(L - 12, -9); c.lineTo(L, 0); c.lineTo(L - 12, 9); glowLine(c, col, 4, 22); c.restore();
      text(c, south > 0.5 ? "Bz negative" : "Bz positive", x, y - L - 18, col, 15, "center", "Inter", 600);
    }
    if (i === 3) {
      const k = from + clamp((u - 0.05) / 0.8) * span, a = Math.floor(k), v = lerp(storm.Dst[a], storm.Dst[a + 1], k - a);
      gauge(c, small ? w * 0.5 : w * 0.8, small ? h * 0.29 : h * 0.6, Math.min(w, h) * (small ? 0.3 : 0.23), v, new Date(t0 + a * HOUR), part(u, 0, 0.1));
    }
  };
}
function gauge(c, x, y, r, v, date, alpha) {
  const A0 = Math.PI * 0.8, A1 = Math.PI * 2.2, at = (d) => lerp(A0, A1, clamp((50 - d) / 300)), col = v < -100 ? COLORS.ICME : v < -50 ? COLORS.SIR : "#6fd3ff";
  c.globalAlpha = alpha; c.fillStyle = "rgba(8,9,15,.86)"; c.beginPath(); c.arc(x, y, r * 1.3, 0, 7); c.fill();
  c.lineCap = "round"; c.lineWidth = r * 0.09; c.strokeStyle = "rgba(255,255,255,.1)"; c.beginPath(); c.arc(x, y, r, A0, A1); c.stroke();
  c.beginPath(); c.arc(x, y, r, A0, at(v)); glowLine(c, col, r * 0.09, 26);
  for (const d of [0, -50, -100, -200]) text(c, d, x + Math.cos(at(d)) * r * 0.8, y + Math.sin(at(d)) * r * 0.8 + 5, DIM, 13, "center", "JetBrains Mono");
  text(c, Math.round(v), x, y + r * 0.14, WHITE, r * 0.42, "center", "Space Grotesk", 700);
  text(c, "Dst, nT", x, y - r * 0.32, DIM, 13, "center");
  text(c, v < -100 ? "Intense storm" : v < -50 ? "Moderate storm" : "Quiet", x, y + r * 0.42, col, Math.max(13, r * 0.11), "center", "Inter", 600);
  text(c, date.toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "UTC" }), x, y + r * 0.8, DIM, 12, "center", "JetBrains Mono");
  c.globalAlpha = 1;
}

/* ================= statistics ================= */
const box = (w, h) => (small ? { l: 44, r: w - 14, t: 28, b: h - 34 } : { l: 70, r: w - 34, t: 54, b: h - 58 });
const path = (c, xs, ys) => { c.beginPath(); let up = true; for (let k = 0; k < xs.length; k++) { if (ys[k] == null || Number.isNaN(ys[k])) { up = true; continue; } up ? c.moveTo(xs[k], ys[k]) : c.lineTo(xs[k], ys[k]); up = false; } };

export function stat({ speed, density, jump, giants }, m, formula) {
  const { V, median, sigma, rolling } = speed, n = V.length, hi = median + m.k * sigma, lo = median - m.k * sigma;
  const worst = V.indexOf(Math.max(...V.map((v) => v ?? 0))), marks = [...formula.querySelectorAll("mark")], notes = [...formula.parentElement.querySelectorAll(".explain li")];
  const sorted = (a) => [...a].sort((p, q) => p - q), middle = (a) => { const s = sorted(a), k = s.length >> 1; return s.length % 2 ? s[k] : (s[k - 1] + s[k]) / 2; }, mean = (a) => a.reduce((s, x) => s + x, 0) / a.length;
  const heights = giants.ordinary, tall = [...heights, giants.storm];      // eight real hours
  return ({ c, w, h, i, u, t }) => {
    const b = box(w, h), x = (k) => lerp(b.l, b.r, k / (n - 1)), y = (v) => lerp(b.b, b.t, (v - 100) / 800);
    if (i === 1) {
      const px = (v) => lerp(b.l, b.r, (v - 440) / 410), base = h * 0.68, come = part(u, 0.25, 0.55), m0 = mean(heights), m1 = mean(tall), avg = lerp(m0, m1, come), med = lerp(middle(heights), middle(tall), come), S = Math.min(1, w / 620);
      const person = (v, col, a = 1) => { const H = (v - 60) * 0.36 * S; c.globalAlpha = a; c.fillStyle = col; c.beginPath(); c.roundRect(px(v) - 4 * S, base - H + 18 * S, 8 * S, H - 18 * S, 4); c.arc(px(v), base - H + 6 * S, 7 * S, 0, 7); c.fill(); c.globalAlpha = 1; };
      heights.forEach((v) => person(v, "#6f6d78")); if (come > 0) person(giants.storm, COLORS.ICME, come);
      c.beginPath(); c.moveTo(b.l, base + 8); c.lineTo(b.r, base + 8); c.strokeStyle = "rgba(255,255,255,.2)"; c.lineWidth = 1; c.stroke();
      c.setLineDash([6, 6]); c.beginPath(); c.moveTo(px(avg), h * 0.16); c.lineTo(px(avg), base + 34); glowLine(c, COLORS.SIR, 2, 8); c.setLineDash([]);
      c.beginPath(); c.moveTo(px(med), h * 0.24); c.lineTo(px(med), base + 62); glowLine(c, COLORS.stat, 3, 20);
      if (come > 0.4) { c.setLineDash([2, 5]); c.strokeStyle = rgba(COLORS.SIR, 0.55); c.lineWidth = 1.5; c.beginPath(); c.moveTo(px(m0), h * 0.16); c.lineTo(px(m0), base); c.stroke(); c.setLineDash([]); c.beginPath(); c.moveTo(px(m0) + 4, h * 0.2); c.lineTo(px(avg) - 4, h * 0.2); glowLine(c, COLORS.SIR, 3, 10); }
      text(c, `Average ${avg.toFixed(0)} km/s`, px(avg) + 10, h * 0.16 + 6, COLORS.SIR, 15, "left", "Inter", 600); text(c, `Median ${med.toFixed(0)} km/s`, px(med) + 10, base + 64, COLORS.stat, 15, "left", "Inter", 600);
      return;
    }
    if (i === 6) return histogram(c, w, h, density, part(u, 0.3, 0.75));
    if (i === 7) return jumps(c, w, h, jump, u);

    for (const v of [200, 400, 600, 800]) { c.fillStyle = "rgba(255,255,255,.06)"; c.fillRect(b.l, y(v), b.r - b.l, 1); text(c, v, b.l - 10, y(v) + 4, DIM, 12, "right", "JetBrains Mono"); }
    text(c, "Solar wind speed, km/s", b.l, b.t - (small ? 10 : 24), DIM, 14);
    for (const d of [1, 10, 20, 30]) text(c, d + " Sep", x((d - 1) * 24), b.b + 24, DIM, 12, "center", "JetBrains Mono");
    const band = i < 3 ? 0 : i === 3 ? part(u, 0.1, 0.6) : 1;
    if (band) { const a = lerp(median, hi, band), z = lerp(median, lo, band); const g = c.createLinearGradient(0, y(a), 0, y(z)); g.addColorStop(0, "rgba(93,202,165,.05)"); g.addColorStop(0.5, "rgba(93,202,165,.2)"); g.addColorStop(1, "rgba(93,202,165,.05)"); c.fillStyle = g; c.fillRect(b.l, y(a), b.r - b.l, y(z) - y(a)); c.strokeStyle = "rgba(93,202,165,.5)"; c.lineWidth = 1; c.strokeRect(b.l, y(a), b.r - b.l, y(z) - y(a)); }
    const xs = V.map((_, k) => x(k)), upto = i === 0 ? Math.floor(part(u, 0, 0.75) * n) + 2 : n;
    path(c, xs.slice(0, upto), V.slice(0, upto).map((v) => (v == null ? null : y(v)))); c.globalAlpha = i === 4 ? 0.45 : 1; c.strokeStyle = COLORS.raw; c.lineWidth = 1.6; c.stroke(); c.globalAlpha = 1;
    if (i >= 2) {
      c.beginPath(); c.moveTo(b.l, y(median)); c.lineTo(b.r, y(median)); glowLine(c, COLORS.stat, 2, 14);
      if (i === 2) {
        const f = part(u, 0.05, 0.7), fw = (b.r - b.l) * 0.32, fx = lerp(b.l, b.r - fw, f);       // a frame that slides along
        c.fillStyle = "rgba(133,183,235,.07)"; c.fillRect(fx, b.t, fw, b.b - b.t); c.beginPath(); c.rect(fx, b.t, fw, b.b - b.t); glowLine(c, COLORS.Dst, 1.2, 14);
        const k = Math.floor(((fx + fw / 2 - b.l) / (b.r - b.l)) * n); path(c, xs.slice(0, k), rolling.slice(0, k).map(y)); c.setLineDash([7, 6]); glowLine(c, COLORS.Dst, 2.4, 10); c.setLineDash([]);
        text(c, "27-day median", b.r, y(rolling.at(-1)) - 12, COLORS.Dst, 14, "right", "Inter", 600);
      }
      text(c, i === 2 ? `${m.years}-year median` : `Median, ${median} km/s`, b.r, y(median) + 22, COLORS.stat, 14, "right", "Inter", 600);
    }
    if (i === 3 && band > 0.9) text(c, `Normal: ${Math.round(lo)} to ${Math.round(hi)} km/s`, b.l + 12, y(hi) + 24, COLORS.stat, 14, "left", "Inter", 600);
    if (i === 4) {
      const s = u < 0.3 ? 0 : u < 0.55 ? 1 : 2; marks.forEach((e, k) => e.classList.toggle("on", k === s)); notes.forEach((e, k) => e.classList.toggle("on", k === s));
      const wx = x(worst), v = V[worst]; c.fillStyle = "#fff"; c.beginPath(); c.arc(wx, y(v), 6, 0, 7); c.fill();
      c.beginPath(); c.moveTo(wx, y(median)); c.lineTo(wx, y(v)); glowLine(c, "#fff", 2, 12);
      if (s > 0) for (let k = 1; median + k * sigma < v + 20; k++) { c.fillStyle = k > m.k ? COLORS.ICME : COLORS.stat; c.fillRect(wx - 12, y(median + k * sigma) - 1, 24, 2); text(c, k, wx + 22, y(median + k * sigma) + 5, k > m.k ? COLORS.ICME : COLORS.stat, 14, "left", "JetBrains Mono"); }
      text(c, s === 0 ? `${v - median} km/s from normal` : `z = ${((v - median) / sigma).toFixed(1)}`, wx - 18, y(v) + 4, WHITE, 16, "right", "Inter", 600);
    }
    if (i === 5) {                                                  // the detector's saved flags for this month
      V.forEach((v, k) => {
        if (v == null || speed.flag[k] !== "1" || k / n > u * 1.7) return; const own = v > hi || v < lo; c.beginPath();
        if (own) { c.fillStyle = COLORS.stat; c.shadowColor = COLORS.stat; c.shadowBlur = 12 + 8 * Math.sin(t * 4); c.arc(x(k), y(v), 4, 0, 7); c.fill(); c.shadowBlur = 0; }
        else { c.arc(x(k), y(v), 3, 0, 7); c.strokeStyle = rgba(COLORS.stat, 0.75); c.lineWidth = 1.2; c.stroke(); }
      });
      text(c, "● flagged for its speed   ○ flagged for another measurement", b.l + 12, b.b - 14, COLORS.stat, small ? 10 : 13);
    }
  };
}
function histogram(c, w, h, d, q) {
  const b = box(w, h), n = d.raw.length, top = Math.max(...d.raw), top2 = Math.max(...d.log), bw = (b.r - b.l) / n;
  for (let k = 0; k < n; k++) {
    const v = lerp(d.raw[k] / top, d.log[k] / top2, q), H = v * (b.b - b.t) * 0.9, g = c.createLinearGradient(0, b.b - H, 0, b.b);
    g.addColorStop(0, COLORS.stat); g.addColorStop(1, "rgba(93,202,165,.14)"); c.fillStyle = g; c.fillRect(b.l + k * bw + 1, b.b - H, bw - 2, H);
  }
  c.fillStyle = "rgba(255,255,255,.25)"; c.fillRect(b.l, b.b, b.r - b.l, 1);
  text(c, q < 0.5 ? "Proton density: most hours low, a few huge" : "Logarithm of density: even on both sides", b.l, b.t - (small ? 8 : 20), WHITE, small ? 13 : 16, "left", "Inter", 600);
  c.globalAlpha = Math.abs(q - 0.5) * 2; (q < 0.5 ? [0, 10, 20, 30, 40] : [0.4, 1, 3, 10, 30, 80]).forEach((v) => { const f = q < 0.5 ? v / 40 : (Math.log10(v) + 0.4) / 2.3; text(c, v, lerp(b.l, b.r, f), b.b + 22, DIM, 12, "center", "JetBrains Mono"); }); c.globalAlpha = 1;
  text(c, "protons per cm³", b.r, b.b + 44, DIM, 12, "right");
}
function jumps(c, w, h, d, u) {
  const b = box(w, h), rows = [["V", "Speed"], ["Np", "Density"], ["B", "Field strength"]], n = d.V.length, hit = d.hit, q = part(u, 0, 0.55) * (n - 1), H = (b.b - b.t) / 3;
  rows.forEach(([k, name], r) => {
    const s = d[k], lo = Math.min(...s), hi = Math.max(...s), t = b.t + r * H + 22, y = (v) => lerp(t + H - 40, t, (v - lo) / (hi - lo)), x = (j) => lerp(b.l, b.r, j / (n - 1)), m = Math.floor(q);
    c.beginPath(); for (let j = 0; j <= m; j++) c.lineTo(x(j), y(s[j])); if (m < n - 1) c.lineTo(x(q), y(lerp(s[m], s[m + 1], q - m))); glowLine(c, COLORS.raw, 2, 4);
    text(c, name, b.l, t - 8, WHITE, 15, "left", "Inter", 600);
    if (q > hit) { c.beginPath(); c.moveTo(x(hit - 1), y(s[hit - 1])); c.lineTo(x(hit), y(s[hit])); glowLine(c, COLORS.stat, 4, 22); if (!small) text(c, `${s[hit - 1]} → ${s[hit]}`, x(hit) + 14, y(s[hit - 1]) + 4, COLORS.stat, 15, "left", "JetBrains Mono"); }
  });
  if (q > hit) { const x = lerp(b.l, b.r, (hit - 0.5) / (n - 1)); c.fillStyle = "rgba(93,202,165,.12)"; c.fillRect(x - 14, b.t - 10, 28, b.b - b.t + 20); text(c, "Same hour", x, b.b + 26, COLORS.stat, 14, "center", "Inter", 600); }
}

/* ================= Isolation Forest ================= */
export function ml({ cloud, forest, labelled_days }, formula) {
  const span = { V: [230, 880], T: [3.5, 6.1] }, nx = (v) => (v - span.V[0]) / (span.V[1] - span.V[0]), ny = (v) => (v - span.T[0]) / (span.T[1] - span.T[0]);
  const pts = cloud.V.map((v, k) => [nx(v), ny(cloud.logT[k])]), odd = [nx(cloud.odd.V), ny(cloud.odd.logT)];
  const G = forest.game, seen = G.V.map((v, k) => [nx(v), ny(G.logT[k])]), normal = [nx(G.ordinary_point[0]), ny(G.ordinary_point[1])];
  const follow = (asked, target) => {                               // the questions a real tree asked about this hour
    const b = [0, 0, 1, 1], cuts = asked.map(([a, v]) => { const at = a ? ny(v) : nx(v), step = { a, cut: at, b: [...b] }; target[a] <= at ? (b[a + 2] = at) : (b[a] = at); return step; });
    return { cuts, b };
  };
  const A = { game: follow(G.odd, odd) }, B = { game: follow(G.ordinary, normal) }, marks = [...formula.querySelectorAll("mark")], notes = [...formula.parentElement.querySelectorAll(".explain li")];
  const trees = forest.trees.map((tree) => {                        // drawn branch by branch from the fitted trees
    const r = [], grow = (node, x, y, a, L, d) => { const x2 = x + Math.sin(a) * L, y2 = y - Math.cos(a) * L; r.push([x, y, x2, y2, d]); if (node) { grow(node[0], x2, y2, a - 0.62 * 0.86 ** d, L * 0.78, d + 1); grow(node[1], x2, y2, a + 0.62 * 0.86 ** d, L * 0.78, d + 1); } };
    grow(tree, 0, 0, 0, 0.24, 0); return r;
  });

  const plot = (c, b, alpha = 1, target = null) => {
    c.globalAlpha = alpha; c.fillStyle = "#8f8d99"; for (const [x, y] of seen) { c.globalAlpha = alpha * 0.55; c.beginPath(); c.arc(lerp(b.l, b.r, x), lerp(b.b, b.t, y), small ? 1.7 : 2.4, 0, 7); c.fill(); }
    c.globalAlpha = alpha; const p = target || odd, col = target ? "#fff" : COLORS.ml; c.fillStyle = col; c.shadowColor = col; c.shadowBlur = 24; c.beginPath(); c.arc(lerp(b.l, b.r, p[0]), lerp(b.b, b.t, p[1]), 7, 0, 7); c.fill(); c.shadowBlur = 0; c.globalAlpha = 1;
  };
  const drawGame = (c, b, { cuts, b: end }, q, color) => {
    const n = Math.min(cuts.length, q), X = (x) => lerp(b.l, b.r, x), Y = (y) => lerp(b.b, b.t, y);
    cuts.slice(0, Math.ceil(n)).forEach(({ a, cut, b: z }, k) => { const g = clamp(n - k); c.globalAlpha = 0.25 + 0.6 * ((k + 1) / cuts.length); c.beginPath(); a === 0 ? (c.moveTo(X(cut), Y(z[1])), c.lineTo(X(cut), lerp(Y(z[1]), Y(z[3]), g))) : (c.moveTo(X(z[0]), Y(cut)), c.lineTo(lerp(X(z[0]), X(z[2]), g), Y(cut))); glowLine(c, color, 1.6, 8); });
    c.globalAlpha = 1; if (n >= cuts.length) { c.fillStyle = rgba(color.length === 7 ? color : "#ffffff", 0.16); c.fillRect(X(end[0]), Y(end[3]), X(end[2]) - X(end[0]), Y(end[1]) - Y(end[3])); }
    return Math.floor(n);
  };
  const draw = ({ c, w, h, i, u, t }) => {
    const b = box(w, h);
    if (i === 0) {
      const q = part(u, 0.4, 0.75), X = (x) => lerp(b.l, b.r, x);
      const rows = [h * 0.34, h * 0.7];                             // two separate lines that open into one chart
      c.globalAlpha = 1 - q; rows.forEach((y, a) => { c.fillStyle = "rgba(255,255,255,.18)"; c.fillRect(b.l, y, b.r - b.l, 1); text(c, a ? "Temperature alone: not unusual" : "Speed alone: not unusual", b.l, y - 46, WHITE, 16, "left", "Inter", 600); }); c.globalAlpha = 1;
      const at = (p, a) => { const start = a ? [X(p[1]), rows[1] + (p[2] || 0)] : [X(p[0]), rows[0] + (p[2] || 0)], end = [X(p[0]), lerp(b.b, b.t, p[1])]; return [lerp(start[0], end[0], q), lerp(start[1], end[1], q)]; };
      pts.forEach((p, k) => { const j = ((k * 7919) % 100) / 100 - 0.5; for (const a of [0, 1]) { const [x, y] = at([p[0], p[1], j * 36], a); c.globalAlpha = a ? 0.5 : 0.5 * (1 - q * 0.6); c.fillStyle = "#8f8d99"; c.beginPath(); c.arc(x, y, 2.2, 0, 7); c.fill(); } });
      c.globalAlpha = 1; for (const a of [0, 1]) { const [x, y] = at(odd, a); c.fillStyle = COLORS.ml; c.shadowColor = COLORS.ml; c.shadowBlur = 26; c.beginPath(); c.arc(x, y, 8, 0, 7); c.fill(); c.shadowBlur = 0; }
      if (q > 0.85) { axes(c, b); text(c, "Fast and cold: alone", lerp(b.l, b.r, odd[0]) + (small ? 0 : 16), lerp(b.b, b.t, odd[1]) + (small ? 28 : 5), COLORS.ml, small ? 14 : 16, small ? "center" : "left", "Inter", 600); }
    } else if (i === 1) { plot(c, b); axes(c, b); const n = drawGame(c, b, A.game, clamp(u / 0.75) * A.game.cuts.length, COLORS.ml); text(c, `Question ${Math.max(1, n)}`, b.r, b.t - 14, WHITE, 18, "right", "JetBrains Mono"); }
    else if (i === 2) {
      const split = small ? [{ ...b, b: h * 0.44, t: 34 }, { ...b, t: h * 0.58, b: h - 14 }] : [{ ...b, r: w * 0.485 }, { ...b, l: w * 0.54 }], most = Math.max(A.game.cuts.length, B.game.cuts.length);
      [[A, odd, COLORS.ml, "Strange hour"], [B, normal, "#ffffff", "Ordinary hour"]].forEach(([g, p, col, name], k) => { const s = split[k]; plot(c, s, 1, k ? p : null); const n = drawGame(c, s, g.game, clamp(u / 0.8) * most, col); text(c, name, s.l, s.t - 14, col, 15, "left", "Inter", 600); text(c, n, s.r, s.t - 12, col, small ? 22 : 34, "right", "Space Grotesk", 700); if (n >= g.game.cuts.length) text(c, k ? `Still ${G.crowd} hours together` : "Alone", s.r, s.b - 12, col, small ? 13 : 16, "right", "Inter", 600); });
    } else if (i === 3) {
      const cols = small ? 8 : 12, rows = 5, cw = (w - 40) / cols, ch = (h - 110) / rows, seen = part(u, 0, 0.6) * 60;
      trees.forEach((tr, k) => { const a = clamp(seen - k); if (!a || k >= cols * rows) return; const x = 20 + (k % cols + 0.5) * cw, y = 18 + (Math.floor(k / cols) + 0.95) * ch; for (const [x1, y1, x2, y2, d] of tr) { c.globalAlpha = a * (0.9 - d * 0.1); c.strokeStyle = d > 2 ? COLORS.ml : "#6c6880"; c.lineWidth = 2 - d * 0.3; c.beginPath(); c.moveTo(x + x1 * ch * 0.9, y + y1 * ch * 0.9); c.lineTo(x + x2 * ch * 0.9, y + y2 * ch * 0.9); c.stroke(); } });
      c.globalAlpha = part(u, 0.45, 0.7); text(c, `Average: ${forest.odd.questions} questions for the strange hour, ${forest.ordinary.questions} for the ordinary one`, w / 2, h - 34, WHITE, small ? 12 : 17, "center", "Inter", 600); c.globalAlpha = 1;
    } else if (i === 4) {
      const k = u < 0.45 ? 0 : 1; marks.forEach((e, j) => e.classList.toggle("on", j === k)); notes.forEach((e, j) => e.classList.toggle("on", j === k));
      const X = (q) => lerp(b.l, b.r, q / 20), Y = (s) => lerp(b.b, b.t, s);
      for (const s of [0, 0.5, 1]) { c.fillStyle = "rgba(255,255,255,.09)"; c.fillRect(b.l, Y(s), b.r - b.l, 1); text(c, s, b.l - 10, Y(s) + 4, DIM, 12, "right", "JetBrains Mono"); }
      const far = 20 * part(u, 0, 0.4); c.beginPath(); for (let e = 0; e <= far; e += 0.25) c.lineTo(X(e), Y(2 ** (-e / forest.expected))); glowLine(c, COLORS.ml, 2.6, 14);
      c.setLineDash([6, 6]); c.strokeStyle = rgba(COLORS.ICME, 0.8); c.lineWidth = 1.4; c.beginPath(); c.moveTo(b.l, Y(forest.limit)); c.lineTo(b.r, Y(forest.limit)); c.stroke(); c.setLineDash([]);
      text(c, `Flagged above ${forest.limit.toFixed(2)}`, b.r, Y(forest.limit) - 10, COLORS.ICME, 14, "right", "Inter", 600);
      [[forest.odd, COLORS.ml, "Strange hour", 0.3, -22], [forest.ordinary, "#ffffff", "Ordinary hour", 0.45, 30]].forEach(([e, col, name, from, dy]) => { const a = part(u, from, from + 0.15); if (!a) return; c.globalAlpha = a; c.fillStyle = col; c.shadowColor = col; c.shadowBlur = 26; c.beginPath(); c.arc(X(e.questions), Y(e.score), 8, 0, 7); c.fill(); c.shadowBlur = 0; text(c, `${name}: ${e.score.toFixed(2)}`, X(e.questions) + (dy < 0 ? -8 : 0), Y(e.score) + dy, WHITE, small ? 14 : 17, dy < 0 ? "right" : "center", "Inter", 600); c.globalAlpha = 1; });
      text(c, "Average number of questions", (b.l + b.r) / 2, b.b + 34, DIM, 13, "center"); text(c, "Score", b.l, b.t - 14, DIM, 13);
      [0, 5, 10, 15, 20].forEach((e) => text(c, e, X(e), b.b + 16, DIM, 12, "center", "JetBrains Mono"));
    } else if (i === 5) {
      const cols = 20, rows = Math.ceil(labelled_days.length / cols), s = Math.min((b.r - b.l) / cols, (b.b - b.t) / rows), q = part(u, 0, 0.6);
      [...labelled_days].forEach((d, k) => { const X = b.l + (k % cols) * s, Y = b.t + Math.floor(k / cols) * s; c.beginPath(); c.roundRect(X + 2, Y + 2, s - 5, s - 5, 4); if (d === "1") { c.fillStyle = rgba(COLORS.ICME, 0.75); c.fill(); } else { c.strokeStyle = `rgba(255,255,255,${0.1 + 0.14 * q})`; c.lineWidth = 1; c.stroke(); if (q > 0.5 && !small) text(c, "?", X + s / 2, Y + s / 2 + 4, "rgba(255,255,255,.3)", s * 0.4, "center", "JetBrains Mono"); } });
      const red = [...labelled_days].filter((d) => d === "1").length;
      text(c, small ? `The 366 days of 2024. Red: ${red} days with a listed ICME` : `The 366 days of 2024. Red: ${red} days with an ICME in the expert list. The rest: no label.`, b.l, b.t - 16, DIM, small ? 11 : 14);
    } else {
      const q = part(u, 0, 0.6), bw = Math.min(150, w * 0.2);
      [[COLORS.stat, "Statistics"], [COLORS.ml, "Isolation Forest"]].forEach(([col, name], k) => { const x = w * (k ? 0.67 : 0.33), H = (b.b - b.t) * 0.74 * q, g = c.createLinearGradient(0, b.b - H, 0, b.b); g.addColorStop(0, col); g.addColorStop(1, rgba(col, 0.15)); c.fillStyle = g; c.shadowColor = col; c.shadowBlur = 30; c.beginPath(); c.roundRect(x - bw / 2, b.b - H, bw, H, [10, 10, 0, 0]); c.fill(); c.shadowBlur = 0; text(c, Math.round(draw.total * q).toLocaleString("en-US"), x, b.b - H - 18, WHITE, small ? 22 : 34, "center", "Space Grotesk", 700); text(c, name, x, b.b + 28, col, 15, "center", "Inter", 600); });
      text(c, "Hours flagged", w / 2, b.t - 10, DIM, 14, "center");
    }
  };
  draw.total = 0;
  return { draw, odd: A.game.cuts.length, crowd: G.crowd };
}
function axes(c, b) { c.fillStyle = "rgba(255,255,255,.2)"; c.fillRect(b.l, b.b, b.r - b.l, 1); c.fillRect(b.l, b.t, 1, b.b - b.t); text(c, "Speed →", b.r, b.b + 24, DIM, 14, "right"); text(c, "Temperature ↑", b.l + 10, b.t + 12, DIM, 14); }

/* ================= dots to events ================= */
export function dots(ev) {
  const t0 = time(ev.t0), n = ev.V.length, D = []; [...ev.flag].forEach((f, k) => { if (+f) D.push({ k, f: +f, j: R() - 0.5, a: R() * 6 }); });
  const first = D[0].k / n;
  return ({ c, w, h, i, u, t, enter }) => {
    const b = box(w, h); b.r = Math.min(b.r, w - 30); const x = (k) => lerp(b.l, b.r, k / (n - 1)), mid = h * 0.47, join = i === 0 ? 0 : i === 1 ? part(u, 0.1, 0.65) : 1, name = i === 2 ? part(u, 0.1, 0.5) : 0;
    for (const iv of ev.intervals) {
      const a = x((time(iv.start) - t0) / HOUR - 0.5), z = x((time(iv.end) - t0) / HOUR + 0.5), H = h * 0.2 * join, col = name > 0.3 ? COLORS[iv.type] : "#c9c6d2"; if (join < 0.35) continue;
      c.globalAlpha = (join - 0.35) / 0.65; c.fillStyle = rgba(col, 0.3); c.shadowColor = col; c.shadowBlur = 30; c.beginPath(); c.roundRect(a, mid - H / 2, z - a, H, 8); c.fill(); c.shadowBlur = 0; c.strokeStyle = col; c.lineWidth = 1.4; c.stroke(); c.globalAlpha = name; if (z - a > 40 || iv.type !== "ICME") text(c, iv.type, Math.min((a + z) / 2, b.r - 44), mid - H / 2 - 14, col, 15, "center", "Inter", 600); c.globalAlpha = 1;
    }
    const shown = i === 0 ? lerp(first, 1, clamp(clamp((enter - 0.25) / 0.6) * 0.6 + part(u, 0, 0.35) * 0.4)) : 1;
    for (const d of D) {
      if (d.k / n > shown) continue; const col = d.f === 1 ? COLORS.stat : d.f === 2 ? COLORS.ml : "#e9f5ff", spread = lerp(h * 0.5, h * 0.12, join);
      c.fillStyle = col; c.shadowColor = col; c.shadowBlur = 12; c.beginPath(); c.arc(x(d.k), mid + d.j * spread + Math.sin(t + d.a) * 4 * (1 - join), small ? 2.6 : 4, 0, 7); c.fill(); c.shadowBlur = 0;
    }
    for (let k = 0; k < n; k += small ? 72 : 24) { const d = new Date(t0 + Math.ceil(k / 24) * 24 * HOUR); if ((d - t0) / HOUR < n) text(c, d.toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" }), x((d - t0) / HOUR), b.b + 24, DIM, 12, "center", "JetBrains Mono"); }
    [["Statistics", COLORS.stat], ["Machine learning", COLORS.ml], ["Both", "#e9f5ff"]].forEach(([s, col], k) => { const X = b.l + (small ? [0, 72, 192] : [0, 110, 250])[k]; c.fillStyle = col; c.beginPath(); c.arc(X, b.t - 12, 4, 0, 7); c.fill(); text(c, s, X + 12, b.t - 8, DIM, small ? 11 : 14); });
  };
}

/* ================= small charts in the results ================= */
export function miniChart(canvas, ev, key, color, label, ref = 0) {
  const [c, w, h] = fit(canvas), s = ev[key], n = s.length, t0 = time(ev.t0), b = { l: 44, r: w - 10, t: 30, b: h - 28 }, v = s.filter((x) => x != null), lo = Math.min(...v, 0), hi = Math.max(...v, ref * 1.3) , x = (k) => lerp(b.l, b.r, k / (n - 1)), y = (q) => lerp(b.b, b.t, (q - lo) / (hi - lo));
  const a = (time(ev.start) - t0) / HOUR - 0.5, z = (time(ev.end) - t0) / HOUR + 0.5; c.fillStyle = rgba(color, 0.16); c.fillRect(x(a), b.t, x(z) - x(a), b.b - b.t);
  c.setLineDash([4, 5]); c.strokeStyle = "rgba(255,255,255,.4)"; c.lineWidth = 1; c.beginPath(); c.moveTo(b.l, y(ref)); c.lineTo(b.r, y(ref)); c.stroke(); c.setLineDash([]);
  path(c, s.map((_, k) => x(k)), s.map((q) => (q == null ? null : y(q)))); c.strokeStyle = COLORS.raw; c.lineWidth = 1.8; c.stroke();
  for (let k = Math.ceil(a); k <= z; k++) if (+ev.flag[k] && s[k] != null) { c.fillStyle = color; c.shadowColor = color; c.shadowBlur = 12; c.beginPath(); c.arc(x(k), y(s[k]), 4, 0, 7); c.fill(); c.shadowBlur = 0; }
  text(c, label, b.l, 16, DIM, 13); for (const q of [lo, ref, hi]) text(c, Math.abs(q) < 10 ? +q.toFixed(1) : Math.round(q), b.l - 8, y(q) + 4, DIM, 11, "right", "JetBrains Mono");
  for (let k = 0; k < n; k += 24) text(c, new Date(t0 + k * HOUR).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", timeZone: "UTC" }) + ":00", x(k), b.b + 20, DIM, 11, k ? "center" : "left", "JetBrains Mono");
}
export function scatter(canvas, { columns, rows }) {
  const [c, w, h] = fit(canvas), B = columns.indexOf("min_Bz"), D = columns.indexOf("min_dst"), T = columns.indexOf("type"), b = { l: 56, r: w - 16, t: 14, b: h - 42 }, x = (v) => lerp(b.l, b.r, (v + 60) / 78), y = (v) => lerp(b.t, b.b, (40 - v) / 480);
  for (const v of [0, -100, -200, -300, -400]) { c.fillStyle = "rgba(255,255,255,.07)"; c.fillRect(b.l, y(v), b.r - b.l, 1); text(c, v, b.l - 8, y(v) + 4, DIM, 12, "right", "JetBrains Mono"); }
  for (const v of [-50, -40, -30, -20, -10, 0, 10]) text(c, v, x(v), b.b + 18, DIM, 12, "center", "JetBrains Mono");
  c.setLineDash([5, 5]); c.strokeStyle = "rgba(226,75,74,.8)"; c.beginPath(); c.moveTo(b.l, y(-50)); c.lineTo(b.r, y(-50)); c.stroke(); c.setLineDash([]);
  for (const r of [...rows].sort((p, q) => (p[T] === "ICME") - (q[T] === "ICME"))) { if (r[B] == null || r[D] == null) continue; c.globalAlpha = 0.62; c.fillStyle = COLORS[r[T]]; c.beginPath(); c.arc(x(r[B]), y(r[D]), small ? 2.2 : 3.2, 0, 7); c.fill(); }
  c.globalAlpha = 1; text(c, "Lowest Bz, nT", b.r, b.b + 38, DIM, 13, "right"); text(c, "Lowest Dst, nT", b.l + 10, b.b - 8, DIM, 13);
  ["ICME", "SIR", "HSS", "Unclassified"].forEach((s, k) => { const X = b.r - 110, Y = y(-210) + k * 22; c.fillStyle = COLORS[s]; c.beginPath(); c.arc(X, Y, 5, 0, 7); c.fill(); text(c, s, X + 14, Y + 4, DIM, 13); });
}
