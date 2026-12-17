// The main chart: 30 years of data. Scrolling shows the whole record; buttons fly into the hours of three storms.
import { COLORS, HOUR, clamp, ease, font, glowLine, lerp, load, part, reduced, rgba, small, time } from "./core.js";

const DAY = 24 * HOUR, DIM = "#8f8d95";
const PANELS = [{ k: "V", name: "Speed", unit: "km/s" }, { k: "Np", name: "Density", unit: "cm⁻³" }, { k: "Tp", name: "Temperature", unit: "K", log: true },
  { k: "B", name: "Field strength and Bz", unit: "nT", also: "Bz" }, { k: "Dst", name: "Dst, storm meter", unit: "nT", color: COLORS.Dst, tall: 1.5 }].filter((p) => !small || p.k !== "Tp" && p.k !== "Np");
const date = (t, o) => new Date(t).toLocaleString("en-GB", { timeZone: "UTC", ...o });

export async function timeline(events, catalogue, m, el) {
  const daily = await load("overview_daily");
  const ds = { t0: time(daily.t0), step: DAY, n: daily.V.length, s: daily }, hs = events.map((e) => ({ t0: time(e.t0), step: HOUR, n: e.V.length, s: e }));
  const col = (k) => catalogue.columns.indexOf(k), bands = catalogue.rows.map((r) => [time(r[col("start")]) - HOUR / 2, time(r[col("end")]) + HOUR / 2, COLORS[r[col("type")]]]);
  const full = [ds.t0, ds.t0 + ds.n * DAY];

  /* ---- the story ---- */
  const steps = [
    { h: `${m.years} years of solar wind`, p: "Every line is one measurement, from 1996 to 2026. The slow waves follow the Sun's 11-year cycle.", v: full, build: true },
    { h: "My detectors at work", p: "The two strips on top show what each detector flagged. The coloured dots mark the same moments on the curves.", v: full, flags: true },
    { h: `${m.intervals.toLocaleString("en-US")} unusual events`, p: "Flagged hours join into events, coloured by what caused them. Red ones come from eruptions on the Sun.", v: full, flags: true, bands: true },
    { h: "Fly into a storm", p: "Pick one to see it hour by hour, or keep scrolling.", v: full, flags: true, bands: true },
  ];
  const PICK = steps.length - 1, home = steps[PICK];
  const storms = events.map((e, n) => {
    const at = Object.fromEntries(Object.entries(e.notes).map(([k, v]) => [k, time(v)])), v = e.values, w = [time(e.start) - 1.6 * DAY, time(e.end) + 1.8 * DAY], base = { flags: true, bands: true, v: w };
    const say = (t) => date(t, { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" }), arrival = at.sheath, hours = Math.round((at.dst_min - arrival) / HOUR);       // arrival: time given in the ICME catalogue
    const inCloud = at.bz_min >= at.cloud, isCloud = e.magnetic_cloud === 2, cloud = { ...base, tag: isCloud ? "Cloud" : "ICME", focus: [at.cloud, Math.min(at.icme_end, w[1])] };
    const south = { ...base, tag: "Bz south", focus: [at.bz_min - 4 * HOUR, at.bz_min + 4 * HOUR], h: "The field points south", p: `${inCloud ? (isCloud ? "Inside the magnetic cloud" : "Inside the ICME") : "Already in the turbulent gas behind the shock"}, Bz drops to ${v.Bz} nT. The door to Earth is open.`, call: ["B", at.bz_min, v.Bz, `Bz ${v.Bz} nT`] };
    const hit = { ...base, tag: "Earth, Dst", focus: [at.dst_min - 8 * HOUR, at.dst_min + 12 * HOUR], h: `Earth reacts: Dst ${v.Dst} nT`, p: `The storm peaks ${hours} hours after the shock. Energy flowed in during ${v.energy_hours} hours of this event.`, call: ["Dst", at.dst_min, v.Dst, `${v.Dst} nT`] };
    const list = [
      { ...base, tag: "Overview", h: e.title, p: (/20\d\d/.test(e.title) ? "" : date(arrival, { month: "long", year: "numeric" }) + ". ") + "Each step on the line is now a single hour." },
      { ...base, tag: "Shock", focus: [arrival - 3 * HOUR, arrival + 3 * HOUR], h: "The shock arrives", p: `${say(arrival)} UTC. Speed and field strength jump. The storm is here.`, call: ["V", arrival, null, "Shock"] },
      south, hit];
    if (!inCloud) list.push({ ...cloud, h: "The ICME itself arrives later", p: `What hit first was the rough gas pushed ahead of it. The erupted gas itself only reaches Earth on ${say(at.cloud)} UTC. By then the storm has already peaked.` });
    else if (n === 0) list.splice(2, 0, { ...cloud, h: "Then the magnetic cloud", p: "Behind the rough gas comes the cloud itself, with a strong field that turns smoothly." });
    return { name: date(arrival, { month: small ? "short" : "long", year: "numeric" }), list };
  });
  el.querySelector(".copy").innerHTML = steps.map((s) => `<article><h3>${s.h}</h3><p>${s.p}</p></article>`).join("");

  /* ---- vertical range of each panel for each view ---- */
  const extent = (src, a, b, p) => {
    let lo = Infinity, hi = -Infinity; const i0 = Math.max(0, Math.floor((a - src.t0) / src.step)), i1 = Math.min(src.n, Math.ceil((b - src.t0) / src.step));
    for (const key of p.also ? [p.k, p.also] : [p.k]) for (let i = i0; i < i1; i++) { let x = src.s[key][i]; if (x == null) continue; if (p.log) x = Math.log10(x); if (x < lo) lo = x; if (x > hi) hi = x; }
    const pad = (hi - lo) * 0.08; return [lo - pad, hi + pad];
  };
  for (const s of [...steps, ...storms.flatMap((x) => x.list)]) { const src = hs.find((h) => s.v[0] >= h.t0 && s.v[1] <= h.t0 + h.n * HOUR) || ds; s.y = PANELS.map((p) => extent(src, s.v[0], s.v[1], p)); }

  function line(c, src, key, p, X, Y, t0, t1, width) {
    const i0 = Math.max(0, Math.floor((t0 - src.t0) / src.step) - 1), i1 = Math.min(src.n, Math.ceil((t1 - src.t0) / src.step) + 2), per = (i1 - i0) / width, a = src.s[key], val = (i) => (a[i] == null ? null : p.log ? Math.log10(a[i]) : a[i]);
    c.beginPath();
    if (per > 2.5) { const s = Math.floor(per); for (let i = i0; i < i1; i += s) { let lo = Infinity, hi = -Infinity; for (let j = i; j < Math.min(i + s, i1); j++) { const v = val(j); if (v == null) continue; if (v < lo) lo = v; if (v > hi) hi = v; } if (lo === Infinity) continue; const x = X(src.t0 + i * src.step); c.lineTo(x, Y(lo)); c.lineTo(x, Y(hi)); } }
    else { let up = true; for (let i = i0; i < i1; i++) { const v = val(i); if (v == null) { up = true; continue; } const x = X(src.t0 + i * src.step); up ? c.moveTo(x, Y(v)) : c.lineTo(x, Y(v)); up = false; } }
  }

  /* ---- the storm picker: buttons move the camera, scrolling does not ---- */
  const [tabs, chips] = el.querySelectorAll(".picker > div"), article = el.querySelectorAll(".copy article")[PICK], now = () => performance.now() / 1000;
  article.setAttribute("aria-live", "polite");
  let shown = home, open = null, flights = [], since = 0, seen = { v: full, y: home.y };     // flights: camera moves still to do; seen: the view on screen
  function go(storm, step = storm ? storm.list[0] : home) {
    const from = { ...shown, focus: null, v: seen.v, y: seen.y }, far = storm !== open;
    flights = reduced || !far && !flights.length ? [] : open && storm && far ? [[from, home, 1.3], [home, step, 2.2]] : [[from, step, 2.2]];
    shown = step; open = storm; since = now();
    article.innerHTML = `<h3>${step.h}</h3><p>${step.p}</p>`;
    if (!reduced) article.animate([{ opacity: 0 }, { opacity: 1 }], 450);
    [...tabs.children].forEach((b, k) => b.setAttribute("aria-pressed", (storms[k - 1] || null) === storm));
    if (far) chips.replaceChildren(...(storm ? storm.list.map((s) => button(s.tag, () => go(storm, s))) : []));
    const at = storm ? storm.list.indexOf(step) : -1;
    [...chips.children].forEach((b, k) => { b.setAttribute("aria-pressed", k === at); b.classList.toggle("next", k === at + 1); });
  }
  const button = (label, click) => { const b = document.createElement("button"); b.type = "button"; b.textContent = label; b.onclick = click; return b; };
  tabs.append(button(small ? "All" : `All ${m.years} years`, () => go(null)), ...storms.map((x) => button(x.name, () => go(x))));
  tabs.firstChild.setAttribute("aria-pressed", true);

  return ({ c, w, h, i, u, t, enter }) => {
    el.classList.toggle("picking", i === PICK);
    if (i !== PICK && open) { go(null); flights = []; }
    let s = steps[i], next = s, q = 0;
    if (i === PICK) {
      if (flights.length && now() - since > flights[0][2]) { flights.shift(); since = now(); }
      if (flights.length) { [s, next] = flights[0]; q = ease(clamp((now() - since) / flights[0][2])); u = 1; }
      else { s = next = shown; u = reduced ? 0.6 : clamp((now() - since) / 4); }
    }
    const moving = s !== next;
    // zoom like a camera: the span shrinks evenly on a log scale while the target stays in place
    const s0 = s.v[1] - s.v[0], s1 = next.v[1] - next.v[0], span = Math.exp(lerp(Math.log(s0), Math.log(s1), q)), c0 = (s.v[0] + s.v[1]) / 2, c1 = (next.v[0] + next.v[1]) / 2, mid = moving && s0 !== s1 ? c1 + ((c0 - c1) * (span - s1)) / (s0 - s1) : c0;
    const a = mid - span / 2, z = mid + span / 2, L = small ? 46 : 78, Rr = w - (small ? 10 : 22), X = (x) => lerp(L, Rr, (x - a) / (z - a)), width = Rr - L;
    seen = { v: [a, z], y: s.y.map((r, n) => r.map((x, k) => lerp(x, next.y[n][k], q))) };
    const hourly = 1 - clamp(Math.log(span / (14 * DAY)) / Math.log(30)), drawn = clamp((enter - 0.2) / 0.7) * 0.75 + part(u, 0, 0.3) * 0.25, build = s.build ? drawn * PANELS.length * 1.4 : 99, flagsOn = s.flags ? (i === 1 ? part(u, 0, 0.35) : 1) : 0, bandsOn = s.bands ? (i === 2 ? part(u, 0, 0.35) : 1) : 0;
    const src = hs.find((e) => mid >= e.t0 && mid <= e.t0 + e.n * HOUR), focus = s.focus && !(moving && q > 0.02) ? part(u, 0, 0.2) : 0;

    const top = 14, strip = small ? 11 : 15, stripsH = 2 * strip + 14, bottom = h - 30, weight = PANELS.reduce((k, p) => k + (p.tall || 1), 0), gap = small ? 18 : 22, unit = (bottom - top - stripsH - gap * PANELS.length) / weight;

    if (bandsOn) { c.save(); c.beginPath(); c.rect(L, top, width, bottom - top); c.clip(); for (const [b0, b1, colr] of bands) { if (b1 < a || b0 > z) continue; const x = X(b0), wd = X(b1) - x; c.fillStyle = rgba(colr, bandsOn * lerp(0.5, 0.17, hourly)); c.fillRect(x, top + stripsH, wd, bottom - top - stripsH); } c.restore(); }

    // strips
    const draws = [[ds, 1 - hourly], ...(src ? [[src, hourly]] : [])];
    [["Stat", COLORS.stat, 1], ["ML", COLORS.ml, 2]].forEach(([name, colr, bit], r) => {
      const y = top + r * (strip + 5); if (!flagsOn) return; c.fillStyle = "rgba(255,255,255,.04)"; c.fillRect(L, y, width, strip); font(c, 12, "Inter", 600); c.fillStyle = colr; c.textAlign = "right"; c.globalAlpha = 0.35 + 0.65 * flagsOn; c.fillText(name, L - 10, y + strip - 3); c.globalAlpha = 1;
      for (const [d, alpha] of draws) { if (alpha <= 0.02) continue; c.fillStyle = colr; c.globalAlpha = alpha * flagsOn * 0.85; const i0 = Math.max(0, Math.floor((a - d.t0) / d.step)), i1 = Math.min(d.n, Math.ceil((z - d.t0) / d.step)), bw = (d.step / (z - a)) * width * 0.86; for (let k = i0; k < i1; k++) if (+d.s.flag[k] & bit) { const x = X(d.t0 + k * d.step); if (x >= L && x <= Rr) c.fillRect(x - bw / 2, y, bw, strip); } c.globalAlpha = 1; }
    });

    // panels
    let y0 = top + stripsH;
    PANELS.forEach((p, n) => {
      const H = unit * (p.tall || 1), yt = y0 + gap, yb = yt + H - 4, show = clamp(build - n); y0 += H + gap; if (!show) return;
      const d0 = lerp(s.y[n][0], next.y[n][0], q), d1 = lerp(s.y[n][1], next.y[n][1], q), Y = (v) => lerp(yb, yt, (v - d0) / (d1 - d0));
      c.globalAlpha = show; font(c, small ? 11 : 13, "Inter", 600); c.textAlign = "left"; c.fillStyle = p.color || "#cfccd2"; c.fillText(p.name, L, yt - 6); const tw = c.measureText(p.name).width; font(c, 11, "Inter", 400); c.fillStyle = DIM; c.fillText(p.unit, L + tw + 8, yt - 6);
      font(c, 11); c.textAlign = "right"; for (const f of [0.08, 0.92]) { const v = lerp(d0, d1, f), shown = p.log ? 10 ** v : v; c.fillStyle = DIM; c.fillText(p.log ? shown.toExponential(0).replace("e+", "e") : Math.abs(shown) >= 10 ? Math.round(shown) : shown.toFixed(1), L - 8, Y(v) + 4); }
      c.fillStyle = "rgba(255,255,255,.07)"; c.fillRect(L, yb, width, 1);
      c.save(); c.beginPath(); c.rect(L, yt - 4, width * (s.build ? part(drawn, n * 0.08, 0.5 + n * 0.08) : 1), H + 8); c.clip();
      if (p.also) { c.fillStyle = "rgba(255,255,255,.2)"; c.fillRect(L, Y(0), width, 1); }
      if (p.k === "Dst") { c.setLineDash([6, 5]); c.strokeStyle = "rgba(226,75,74,.75)"; c.lineWidth = 1; c.beginPath(); c.moveTo(L, Y(-50)); c.lineTo(Rr, Y(-50)); c.stroke(); c.setLineDash([]); }
      const strokes = (dim, glow) => { for (const [d, alpha] of draws) { if (alpha <= 0.02) continue; for (const key of p.also ? [p.k, p.also] : [p.k]) { line(c, d, key, p, X, Y, a, z, width); const colr = key === "Bz" ? "#ff9a6b" : p.color || COLORS.raw; c.globalAlpha = alpha * dim; if (glow) glowLine(c, key === "B" || key === "Bz" || p.color ? colr : "#fff", 2.6, 16); else { c.strokeStyle = colr; c.lineWidth = lerp(0.8, 1.8, hourly); c.lineJoin = "round"; c.stroke(); } } } c.globalAlpha = 1; };
      strokes(lerp(1, 0.26, focus), false);
      if (flagsOn) for (const [d, alpha] of draws) {
        if (alpha <= 0.02) continue; const i0 = Math.max(0, Math.floor((a - d.t0) / d.step)), i1 = Math.min(d.n, Math.ceil((z - d.t0) / d.step)), r = lerp(0.7, 2.6, hourly);
        for (let k = i0; k < i1; k++) { const f = +d.s.flag[k]; if (!f || d.s[p.k][k] == null) continue; const v = p.log ? Math.log10(d.s[p.k][k]) : d.s[p.k][k], x = X(d.t0 + k * d.step); c.globalAlpha = alpha * flagsOn * lerp(lerp(0.5, 0.95, hourly), 0.2, focus); c.fillStyle = f === 1 ? COLORS.stat : f === 2 ? COLORS.ml : "#e9f5ff"; c.fillRect(x - r, Y(v) - r, 2 * r, 2 * r); }
      }
      if (focus) { c.beginPath(); const fx = X(s.focus[0]); c.rect(fx, yt - 10, X(s.focus[1]) - fx, H + 20); c.clip(); strokes(focus, true); }
      c.restore(); c.globalAlpha = 1;
      if (focus && s.call && s.call[0] === p.k) {
        const [, when, v, label] = s.call, x = X(when), y = v == null ? yt + H * 0.45 : Y(v), right = x < w * 0.62; c.globalAlpha = focus;
        if (v == null) { c.beginPath(); c.moveTo(x, top); c.lineTo(x, bottom); glowLine(c, "#fff", 1.6, 18); } else { c.fillStyle = "#fff"; c.shadowColor = "#fff"; c.shadowBlur = 20 + 8 * Math.sin(t * 4); c.beginPath(); c.arc(x, y, 5, 0, 7); c.fill(); c.shadowBlur = 0; }
        font(c, small ? 18 : 28, "Space Grotesk", 700); c.textAlign = right ? "left" : "right"; c.fillStyle = "#fff"; c.shadowColor = "#000"; c.shadowBlur = 12; c.fillText(label, x + (right ? 18 : -18), Math.min(y + 8, yb - 2)); c.shadowBlur = 0; c.globalAlpha = 1;
      }
    });

    // time axis
    const options = [[HOUR * 12, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }], [DAY, { day: "numeric", month: "short" }], [7 * DAY, { day: "numeric", month: "short" }], [30.4 * DAY, { month: "short", year: "numeric" }], [91.3 * DAY, { month: "short", year: "numeric" }], [365.25 * DAY, { year: "numeric" }], [1826.25 * DAY, { year: "numeric" }]];
    const [gapT, style] = options.find(([g], k) => ((g / span) * width) > (k ? 1 : 1.45) * (small ? 70 : 96)) || options.at(-1), origin = Date.UTC(1995, 0, 1);
    font(c, 12); c.textAlign = "center"; c.fillStyle = "#a5a3a9"; for (let k = Math.ceil((a - origin) / gapT); origin + k * gapT <= z; k++) { const tt = origin + k * gapT, x = X(tt); if (x < L + 24 || x > Rr - 24) continue; c.fillText(date(tt + (gapT > 20 * DAY ? 12 * DAY : 0), style), x, h - 9); }
  };
}
