// Live panel: the statistical detector and the Dst model, unchanged, on NOAA's real-time solar wind.
// Isolation Forest needs Python: GitHub runs step10_live.py every hour, and data/live_ml.json holds its answer.
// The baselines come from 30 years of OMNI (data/live.json). Nothing is fitted to live data.
import { COLORS, HOUR, clamp, fit, font, glowLine, lerp, load, rgba, small, time } from "./core.js";

const NOAA = "https://services.swpc.noaa.gov/", L1_KM = 1.5e6, MINUTES = 15;      // an hour needs at least this many minutes of data
const LOG = ["Np", "Tp", "B"], NAMES = { V: "speed", Np: "density", Tp: "temperature", B: "field strength", Bz: "Bz" };
const CRAFT = { SOLAR1: ["SOLAR-1", "NOAA's space weather satellite, launched in 2025"], ACE: ["ACE", "a NASA solar wind satellite"], IMAP: ["IMAP", "a NASA satellite"], DSCOVR: ["DSCOVR", "a NOAA solar wind satellite"] };
const mean = (a) => (a.length ? a.reduce((s, x) => s + x, 0) / a.length : null), median = (a) => [...a].sort((x, y) => x - y)[a.length >> 1];
const utc = (t, o = { hour: "2-digit", minute: "2-digit" }) => new Date(t).toLocaleString("en-GB", { timeZone: "UTC", ...o });
const nT = (v) => `${v < 0 ? "−" : ""}${Math.abs(Math.round(v))} nT`;

/* minutes at the spacecraft -> hourly means at Earth: every minute is moved by distance / speed */
export function hourly(wind, mag) {
  const at = new Map(), put = (row, pairs) => { const t = time(row.time_tag + "Z"), m = at.get(t) || { t }; for (const [k, v] of pairs) if (v != null) m[k] = v; at.set(t, m); };
  for (const r of wind) if (r.active && !r.overall_quality) put(r, [["V", r.proton_speed], ["Np", r.proton_density], ["Tp", r.proton_temperature]]);
  for (const r of mag) if (r.active && !r.overall_quality) put(r, [["B", r.bt], ["Bz", r.bz_gsm]]);
  const rows = [...at.values()].sort((a, b) => a.t - b.t), speeds = rows.filter((r) => r.V > 0); if (!speeds.length) return [];
  const bins = new Map(); let j = 0;
  for (const r of rows) {
    while (j < speeds.length - 1 && speeds[j + 1].t <= r.t) j++;
    const hour = Math.floor((r.t + (L1_KM / median(speeds.slice(Math.max(0, j - 30), j + 1).map((s) => s.V))) * 1000) / HOUR) * HOUR;
    if (!bins.has(hour)) bins.set(hour, { V: [], Np: [], Tp: [], B: [], Bz: [] });
    for (const [k, list] of Object.entries(bins.get(hour))) if (r[k] != null && (k === "Bz" || r[k] > 0)) list.push(r[k]);
  }
  const first = Math.min(...bins.keys()), last = Math.max(...bins.keys()), out = [];
  for (let t = first; t <= last; t += HOUR) { const b = bins.get(t), h = { t }; for (const k in NAMES) h[k] = b?.[k].length >= MINUTES ? mean(b[k]) : null; out.push(h); }
  const gap = (h) => ["V", "Np", "Bz"].some((k) => h[k] == null);      // the first and the newest hour must be complete
  while (out.length && gap(out[0])) out.shift();
  while (out.length && gap(out.at(-1))) out.pop();
  return out;
}

/* same rule as src/stat_detector.py */
export function detect(hours, base) {
  const val = (h, k) => (h?.[k] == null ? null : LOG.includes(k) ? Math.log10(h[k]) : h[k]);
  return hours.map((h, i) => {
    const why = Object.keys(NAMES).filter((k) => val(h, k) != null && Math.abs((val(h, k) - base.level[k][0]) / base.level[k][1]) > base.k);
    const shock = Object.keys(base.jump).every((k) => val(h, k) != null && val(hours[i - 1], k) != null && (val(h, k) - val(hours[i - 1], k) - base.jump[k][0]) / base.jump[k][1] > base.k);
    return { why, shock, flag: shock || why.length > 0 };
  });
}

/* same equations as src/dst_model.py, O'Brien and McPherron (2000); start: observed Dst of the first hour. Returns one hour more than it gets. */
export function dstModel(hours, start, eMin) {
  const P = hours.map((h) => h.Pdyn ?? (h.Np != null && h.V != null ? 2e-6 * h.Np * h.V ** 2 : null)), E = hours.map((h) => (h.V != null && h.Bz != null ? h.V * Math.max(0, -h.Bz) * 1e-3 : null));
  let ring = start == null ? 0 : start - 7.26 * Math.sqrt(P[0] ?? (11 / 7.26) ** 2) + 11; const out = [start];
  for (let i = 0; i < hours.length; i++) {
    const x = E[i] ?? 0; ring += (x > eMin ? -4.4 * (x - eMin) : 0) - ring / (2.4 * Math.exp(9.74 / (4.69 + x)));
    const p = i + 1 < hours.length ? P[i + 1] : P[i]; out.push(E[i] == null || p == null ? null : ring + 7.26 * Math.sqrt(p) - 11);      // last hour: pressure stays as it is
  }
  return out;
}

const get = (path) => fetch(NOAA + path, { signal: AbortSignal.timeout(25000) }).then((r) => { if (!r.ok) throw new Error(path); return r.json(); });

export async function live(el) {
  const $ = (s) => el.querySelector(s), box = $("#live-box"), note = $("#live-note");
  try {
    const [base, wind, mag, kyoto, ml] = await Promise.all([load("live"), get("json/rtsw/rtsw_wind_1m.json"), get("json/rtsw/rtsw_mag_1m.json"), get("products/kyoto-dst.json").catch(() => []),
      fetch("data/live_ml.json", { cache: "no-store" }).then((r) => (r.ok ? r.json() : null)).catch(() => null)]);
    const seen = new Map(kyoto.map((r) => [time(r.time_tag + "Z"), r.dst])), hours = hourly(wind, mag);
    while (hours.length && seen.size && !seen.has(hours[0].t)) hours.shift();
    const now = Date.now(), last = hours.at(-1);
    if (hours.length < 6 || now - last.t > 3 * HOUR) throw new Error("no recent data");
    const found = detect(hours, base), state = found.at(-1), model = seen.size ? dstModel(hours, seen.get(hours[0].t), base.e_min) : [];
    const dst = hours.map((h) => seen.get(h.t) ?? null), errors = dst.flatMap((v, i) => (i && v != null && model[i] != null ? [Math.abs(model[i] - v)] : []));

    $("#live-state").textContent = state.flag ? "Unusual" : "Normal"; $("#live-state").style.color = state.flag ? COLORS.SIR : COLORS.stat;
    $("#live-why").textContent = (state.shock ? "Speed, density and field strength jumped together, like a shock. " : state.why.length ? `Outside the normal zone: ${state.why.map((k) => NAMES[k]).join(", ")}. ` : "No measurement is outside its normal zone. ") +
      `${found.filter((f) => f.flag).length} of the last ${hours.length} hours were unusual.`;
    const forest = mlPanel($, ml, now), odd = new Set(forest.filter((x) => x.flag).map((x) => time(x.t + "Z")));
    const next = model.at(-1), when = last.t + HOUR;
    $("#live-dst").textContent = next == null ? "Not available" : nT(next); $("#live-dst").style.color = next < -100 ? COLORS.ICME : next < -50 ? COLORS.SIR : COLORS.Dst;
    $("#live-dst-why").textContent = next == null ? "The model needs speed, density, Bz and a first Dst value." : `${next < -100 ? "The model shows an intense storm" : next < -50 ? "The model shows a moderate storm" : "The model shows no storm"} for ${utc(when)} to ${utc(when + HOUR)} UTC. ${next < -50 ? "In big storms the real value can be much lower." : `Typical error on past data: ±${Math.round(base.rmse)} nT.`}`;
    const source = wind.find((r) => r.active)?.source, craft = CRAFT[source] ?? [source, "a satellite"];
    note.textContent = `Measured by ${craft[0]}, ${craft[1]}, 1.5 million km from Earth. Last measurement: ${utc(Math.max(...wind.filter((r) => r.active).map((r) => time(r.time_tag + "Z"))), { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" })} UTC. ` +
      (errors.length ? `Over these hours the Dst model was off by ${mean(errors).toFixed(0)} nT on average.` : "Observed Dst is not available at the moment.");
    const density = {}; for (const r of wind) if (r.proton_density > 0) (density[r.source] ??= []).push(r.proton_density);
    if (Object.keys(density).length > 1) $("#live-spread").textContent = ` They do not even agree with each other: typical density over the last day is ${Object.entries(density).map(([s, v]) => `${median(v).toFixed(1)} (${CRAFT[s]?.[0] ?? s})`).join(", ")} per cm³.`;
    const paint = () => draw($("canvas"), hours, found, odd, dst, model, now);
    box.hidden = false; paint(); addEventListener("resize", paint); document.fonts.ready.then(paint);
  } catch (e) {
    console.warn("live panel:", e.message); box.hidden = true; note.textContent = "Live data is not available right now. NOAA's feed did not answer or has no recent measurements. Everything else on this page works without it.";
  }
}

/* what Isolation Forest said in the last hourly run; an answer older than 3 hours is not shown as "now" */
function mlPanel($, ml, now) {
  const state = $("#live-ml"), why = $("#live-ml-why"), last = ml?.hours.at(-1), run = ml && time(ml.updated + "Z");
  if (!last) { state.textContent = "Not available"; state.style.color = ""; why.textContent = "The hourly run of Isolation Forest has no result at the moment."; return []; }
  const old = now - run > 3 * HOUR || now - time(last.t + "Z") > 4 * HOUR, stamp = `Last updated: ${utc(run, { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" })} UTC.`, count = ml.hours.filter((x) => x.flag).length;
  state.textContent = old ? "Too old" : last.flag ? "Unusual" : "Normal"; state.style.color = old ? "" : last.flag ? COLORS.SIR : COLORS.ml;
  why.textContent = `${old ? "GitHub has not run it recently. " : `Score ${last.score.toFixed(2)} for the hour from ${utc(time(last.t + "Z"))}, unusual from ${ml.limit.toFixed(2)}. ${count} of ${ml.hours.length} hours were unusual. `}${stamp}`;
  return ml.hours;
}

function draw(canvas, hours, found, odd, dst, model, now) {
  const [c, w, h] = fit(canvas), L = small ? 42 : 64, R = w - 16, t0 = hours[0].t, t1 = hours.at(-1).t + 2 * HOUR, X = (t) => lerp(L, R, (t - t0) / (t1 - t0)), mid = (i) => X(t0 + (i + 0.5) * HOUR);
  const panels = [["Speed", "km/s", [[hours.map((x) => x.V), COLORS.raw]]], ["Density", "cm⁻³", [[hours.map((x) => x.Np), COLORS.raw]]], ["Bz", "nT", [[hours.map((x) => x.Bz), "#ff9a6b"]]], ["Dst, storm meter", "nT", [[dst, COLORS.Dst], [model, "#fff", true]]]];
  const H = (h - 34) / panels.length, word = (s, x, y, color, size = 12, align = "left", family = "Inter", weight = 500) => { font(c, size, family, weight); c.fillStyle = color; c.textAlign = align; c.fillText(s, x, y); };
  found.forEach((f, i) => { if (f.flag) { c.fillStyle = rgba(COLORS.stat, 0.13); c.fillRect(X(hours[i].t), 14, X(hours[i].t + HOUR) - X(hours[i].t) + 0.5, h - 48); } });
  hours.forEach((x) => { if (odd.has(x.t)) { c.fillStyle = COLORS.ml; c.fillRect(X(x.t), 14, X(x.t + HOUR) - X(x.t) + 0.5, 3); } });      // Isolation Forest: line on top
  panels.forEach(([name, unit, lines], n) => {
    const top = n * H + 30, bottom = (n + 1) * H, all = lines.flatMap(([v]) => v).filter((v) => v != null); if (!all.length) return;
    const span = Math.max(Math.max(...all) - Math.min(...all), { "km/s": 60, "cm⁻³": 5 }[unit] || 12), centre = (Math.max(...all) + Math.min(...all)) / 2, low = n < 2 ? Math.max(0, centre - span / 2) : centre - span / 2, lo = low - span * 0.05, hi = low + span * 1.05, Y = (v) => lerp(bottom, top, (v - lo) / (hi - lo));
    word(name, L, top - 8, n === 3 ? COLORS.Dst : "#cfccd2", 13, "left", "Inter", 600); const tw = c.measureText(name).width; word(unit, L + tw + 8, top - 8, "#8f8d95", 11);
    for (const v of [low, low + span]) word(Math.abs(v) < 10 ? v.toFixed(1) : Math.round(v), L - 8, Y(v) + 4, "#8f8d95", 11, "right", "JetBrains Mono");
    c.fillStyle = "rgba(255,255,255,.07)"; c.fillRect(L, bottom, R - L, 1);
    for (const level of n === 2 ? [0] : n === 3 ? [-50] : []) if (level > lo && level < hi) { c.setLineDash([5, 5]); c.strokeStyle = n === 3 ? "rgba(226,75,74,.8)" : "rgba(255,255,255,.3)"; c.lineWidth = 1; c.beginPath(); c.moveTo(L, Y(level)); c.lineTo(R, Y(level)); c.stroke(); c.setLineDash([]); }
    for (const [v, color, dashed] of lines) {
      c.beginPath(); let up = true; v.forEach((q, i) => { if (q == null) { up = true; return; } up ? c.moveTo(mid(i), Y(q)) : c.lineTo(mid(i), Y(q)); up = false; });
      if (dashed) { c.setLineDash([4, 4]); c.strokeStyle = color; c.lineWidth = 1.5; c.stroke(); c.setLineDash([]); const i = v.length - 1; if (v[i] != null) { c.fillStyle = color; c.beginPath(); c.arc(mid(i), Y(v[i]), 4, 0, 7); c.fill(); } } else glowLine(c, color, 1.8, 8);
    }
  });
  if (now > t0 && now < t1) { c.strokeStyle = "rgba(255,178,122,.8)"; c.lineWidth = 1; c.beginPath(); c.moveTo(X(now), 14); c.lineTo(X(now), h - 34); c.stroke(); word("now", clamp(X(now), L + 14, R - 14), 10, "#ffb27a", 11, "center", "Inter", 600); }
  for (let t = Math.ceil(t0 / (6 * HOUR)) * 6 * HOUR; t < t1; t += 6 * HOUR) word(utc(t, small ? { hour: "2-digit", minute: "2-digit" } : { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }), clamp(X(t), L + 18, R - (small ? 18 : 44)), h - 8, "#a5a3a9", 11, "center", "JetBrains Mono");
}
