// Interactive part: Plotly chart for any dates, and the searchable event table.
import { COLORS, HOUR, load, small, time } from "./core.js";

const $ = (s) => document.querySelector(s), DAY = 24 * HOUR, iso = (t) => new Date(t).toISOString().slice(0, 10);
const PANELS = [["V", "Speed<br>km/s"], ["Np", "Density<br>cm⁻³"], ["Tp", "Temp.<br>K"], ["B", "|B|<br>nT"], ["Bz", "Bz<br>nT"], ["Dst", "Dst<br>nT"]];

export async function explorer(cat, m) {
  await new Promise((ok, bad) => { const s = document.createElement("script"); s.src = "vendor/plotly-cartesian.min.js"; s.onload = ok; s.onerror = bad; document.head.append(s); });
  const col = Object.fromEntries(cat.columns.map((c, i) => [c, i])), from = $("#x-from"), to = $("#x-to"), det = $("#x-det"), type = $("#x-type"), note = $("#x-note");
  from.value = "2024-04-28"; to.value = "2024-05-28";
  let run = 0;

  async function draw() {
    const me = ++run, a = time(from.value), b = time(to.value) + DAY;
    if (!(b > a)) return void (note.textContent = "The end date must be after the start date.");
    const long = b - a > 400 * DAY, parts = [];                      // long ranges use one value per day
    note.textContent = "Loading…";
    try {
      if (long) parts.push([await load("overview_daily"), DAY]);
      else for (let y = new Date(a).getUTCFullYear(); y <= new Date(b - 1).getUTCFullYear(); y++) parts.push([await load("hourly/" + y), HOUR]);
    } catch (e) { return void (note.textContent = "This data could not be loaded. Check your connection and try again."); }
    if (me !== run) return;
    const x = [], flag = [], s = Object.fromEntries(PANELS.map(([k]) => [k, []]));
    for (const [d, step] of parts) { const t0 = time(d.t0); for (let i = 0; i < d.V.length; i++) { const t = t0 + i * step; if (t < a || t >= b) continue; x.push(new Date(t).toISOString().slice(0, 16)); flag.push(+d.flag[i]); for (const [k] of PANELS) s[k].push(d[k][i]); } }
    const want = +det.value, traces = [], n = PANELS.length, gap = 0.025, H = (1 - gap * (n - 1)) / n;
    const layout = { paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)", font: { family: "Inter, sans-serif", color: "#a5a3a9", size: 12 }, margin: { l: small ? 52 : 76, r: 18, t: 40, b: 40 }, hovermode: "x unified", hoverlabel: { bgcolor: "#15151f", bordercolor: "#333", font: { color: "#f1eee9" } }, legend: { orientation: "h", y: 1.05, x: 0 }, xaxis: { gridcolor: "rgba(255,255,255,.06)", range: [iso(a), iso(b)], anchor: "y" + n }, shapes: [], dragmode: small ? false : "zoom" };
    PANELS.forEach(([k, name], i) => {
      const ax = i ? i + 1 : "", bottom = 1 - (i + 1) * H - i * gap;
      layout["yaxis" + ax] = { domain: [Math.max(0, bottom), bottom + H], title: { text: name, font: { size: 11 } }, gridcolor: "rgba(255,255,255,.05)", zeroline: k === "Bz", zerolinecolor: "rgba(255,255,255,.3)", type: k === "Tp" ? "log" : "linear", nticks: 4 };
      traces.push({ x, y: s[k], name: k, yaxis: "y" + ax, type: "scatter", mode: "lines", line: { color: k === "Dst" ? COLORS.Dst : COLORS.raw, width: 1.4 }, showlegend: false });
      for (const [bit, label, color] of [[1, "Statistics", COLORS.stat], [2, "Machine learning", COLORS.ml]]) {
        if (!(want & bit)) continue;
        const at = flag.flatMap((f, j) => (f & bit ? [j] : []));     // rings for ML, dots for statistics, so both stay visible
        traces.push({ x: at.map((j) => x[j]), y: at.map((j) => s[k][j]), yaxis: "y" + ax, type: "scatter", mode: "markers", name: label, legendgroup: label, showlegend: i === 0, hoverinfo: "skip", marker: bit === 1 ? { color, size: long ? 3 : 5 } : { color: "rgba(0,0,0,0)", size: (long ? 5 : 9) / (small ? 2 : 1), line: { color, width: small ? 1 : 1.4 } } });
      }
    });
    const inside = cat.rows.filter((r) => time(r[col.end]) >= a && time(r[col.start]) <= b && (!type.value || r[col.type] === type.value) && (want === 3 || r[col.detected_by] === "both" || r[col.detected_by] === (want === 1 ? "statistical" : "isolation_forest")));
    for (const r of inside) layout.shapes.push({ type: "rect", xref: "x", yref: "paper", x0: new Date(time(r[col.start]) - HOUR / 2).toISOString(), x1: new Date(time(r[col.end]) + HOUR / 2).toISOString(), y0: 0, y1: 1, fillcolor: COLORS[r[col.type]], opacity: 0.2, line: { width: 0 }, layer: "below" });
    layout.shapes.push({ type: "line", xref: "paper", yref: "y" + n, x0: 0, x1: 1, y0: -50, y1: -50, line: { color: COLORS.ICME, width: 1, dash: "dash" } });
    await Plotly.react("plot", traces, layout, { responsive: true, displaylogo: false, modeBarButtonsToRemove: ["select2d", "lasso2d"] });
    const storms = inside.filter((r) => r[col.storm] !== "none").length;
    note.textContent = `${inside.length} events in this period, ${storms} with a storm. Shaded bands are events, coloured by type.${long ? " Ranges over 400 days show one value per day." : " One value per hour."}`;
  }
  [from, to, det, type].forEach((e) => e.addEventListener("change", draw));

  /* ---- table ---- */
  const heads = [["start", "Start (UTC)"], ["end", "End (UTC)"], ["duration_h", "Hours"], ["type", "Type"], ["detected_by", "Detector"], ["max_V", "Max V"], ["max_Np", "Max Np"], ["max_Tp", "Max Tp"], ["max_B", "Max |B|"], ["min_Bz", "Min Bz"], ["min_dst", "Min Dst"], ["storm", "Storm"]];
  const label = { both: "Both", statistical: "Statistics", isolation_forest: "Machine learning" }, table = $("#t-cat"), q = $("#t-q");
  let key = "min_dst", up = true, count = 60, list = [];
  const gap = (r) => { const what = r[col.max_V] == null ? "plasma" : r[col.max_Tp] == null ? "density or temperature" : "density"; return `<abbr title="No ${what} data: instrument gap during this ${r[col.storm] === "none" ? "event" : "storm"}">–</abbr>`; };
  const show = (k, v, r) => (v == null ? gap(r) : k === "start" || k === "end" ? v.slice(0, 16).replace("T", " ") : k === "type" ? `<span class="ty" style="--c:${COLORS[v]}">${v}</span>` : k === "detected_by" ? label[v] : k === "max_Tp" ? Math.round(v).toLocaleString("en-US") : v);
  function rows() {
    const words = q.value.toLowerCase().split(/[\s,]+/).filter(Boolean), c = col[key];
    list = cat.rows.filter((r) => { const s = (r.join(" ") + " " + label[r[col.detected_by]]).toLowerCase(); return words.every((w) => s.includes(w)); })
      .sort((a, b) => (a[c] == null) - (b[c] == null) || (a[c] < b[c] ? -1 : a[c] > b[c] ? 1 : 0) * (up ? 1 : -1));
    table.innerHTML = `<thead><tr>${heads.map(([k, n]) => `<th aria-sort="${k === key ? (up ? "ascending" : "descending") : "none"}"><button data-k="${k}">${n}${k === key ? (up ? " ↑" : " ↓") : ""}</button></th>`).join("")}</tr></thead><tbody>${list.slice(0, count).map((r, i) => `<tr data-i="${i}" tabindex="0">${heads.map(([k]) => `<td>${show(k, r[col[k]], r)}</td>`).join("")}</tr>`).join("")}</tbody>`;
    $("#t-n").textContent = `${list.length.toLocaleString("en-US")} events. Select a row to see it in the chart above.`; $("#t-more").hidden = count >= list.length;
  }
  q.addEventListener("input", () => { count = 60; rows(); });
  $("#t-more").onclick = () => { count += 200; rows(); };
  const open = (tr) => { const r = list[tr.dataset.i]; from.value = iso(Math.max(time("1996-01-01"), time(r[col.start]) - 3 * DAY)); to.value = iso(Math.min(time("2026-01-10"), time(r[col.end]) + 4 * DAY)); type.value = ""; det.value = "3"; draw(); $("#explore").scrollIntoView({ behavior: "smooth" }); };
  table.addEventListener("click", (e) => { const b = e.target.closest("button"), tr = e.target.closest("tbody tr"); if (b) { up = key === b.dataset.k ? !up : true; key = b.dataset.k; rows(); } else if (tr) open(tr); });
  table.addEventListener("keydown", (e) => { const tr = e.target.closest("tbody tr"); if (tr && e.key === "Enter") open(tr); });
  $("#t-csv").onclick = () => { const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([[cat.columns, ...list].map((r) => r.map((v) => v ?? "").join(",")).join("\n")], { type: "text/csv" })); a.download = "solar_wind_events.csv"; a.click(); URL.revokeObjectURL(a.href); };
  rows(); draw();
}
