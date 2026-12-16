import { Scene, startLoop, load, reduced, small, clamp, COLORS, fmt } from "./core.js";
import { journey, earth, stat, ml, dots, miniChart, scatter } from "./scenes.js";
import { timeline } from "./timeline.js";
import { explorer } from "./explorer.js";
import { live } from "./live.js";

const PROJECT_NAME = "HELIOSTORM";      // the big title; change it here

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
gsap.registerPlugin(ScrollTrigger);

$("#title").textContent = PROJECT_NAME;
document.title = PROJECT_NAME + ": " + $(".sub").textContent.toLowerCase();

const [m, comparison, samples, e15, e17, e24, catalogue] = await Promise.all(
  ["metrics", "comparison", "explainer_samples", "events/2015-03", "events/2017-09", "events/2024-05", "catalogue"].map(load));

/* ---------- numbers from the data ---------- */
for (const el of $$("[data-m]")) {
  const v = m[el.dataset.m], f = fmt[el.dataset.f] || fmt.plain;
  el.textContent = f(v);
  if (el.hasAttribute("data-count") && !reduced) {
    const o = { v: 0 };
    gsap.to(o, { v, duration: 1.6, ease: "power3.out", onUpdate: () => (el.textContent = f(o.v)), scrollTrigger: { trigger: el, start: "top 88%" } });
  }
}
for (const el of $$(".dots")) el.innerHTML = Array.from({ length: 12 }, (_, i) => `<i class="${i < m[el.dataset.n] ? "f" : ""}"></i>`).join("");

const names = { statistical: "Our statistical detector", isolation_forest: "Isolation Forest", mcd: "MCD", lof_20_neighbours: "LOF" };
const algos = comparison.algorithms.filter((a) => names[a.algorithm] || a.algorithm.startsWith("dbscan"));
const dbscan = algos.filter((a) => a.algorithm.startsWith("dbscan"));
const row = (cells, cls = "") => `<tr class="${cls}">${cells.map((c, i) => `<td class="${i ? "r" : ""}">${c}</td>`).join("")}</tr>`;
const head = (cells) => `<tr>${cells.map((c, i) => `<th class="${i ? "r" : ""}">${c}</th>`).join("")}</tr>`;
const heads = ["Hours flagged", "ICMEs caught", "If flags were random", "Storms caught", "Intense storms caught"];
const cells = (a) => [fmt.pct1(a["flagged_%"] / 100), fmt.pct(a.icme_recall), fmt.pct(a.icme_recall_by_chance), fmt.pct(a.storm_recall), fmt.pct(a.intense_storm_recall)];
$("#t-algo").innerHTML = head(["Method", ...heads]) +
  algos.filter((a) => !a.algorithm.startsWith("dbscan") || a === dbscan[0])
    .map((a) => row([names[a.algorithm] || "DBSCAN", ...cells(a)], a.algorithm === "isolation_forest" ? "pick" : "")).join("");
$("#t-k").innerHTML = head(["Cut-off", ...heads]) + comparison.thresholds.map((a) => row(["|z| > " + a.k.toFixed(1) + (a.k === m.k ? ' <span class="choice">our choice</span>' : ""), ...cells(a)], a.k === m.k ? "pick" : "")).join("");
$("#best").textContent = `Best choice: both detectors together. They catch ${fmt.pct(m.icme_recall)} of ICMEs and every one of the ${m.intense_storms} intense storms.`;
const [seen, unseen] = ["2015", "1996"].map((y) => comparison.unseen.find((r) => r.period.startsWith(y) && r.detector === "either"));
$("#unseen").textContent = `Our final detectors use all ${m.years} years. As an extra check, we also built a separate version using only 2015 to 2026 and ran it unchanged on 1996 to 2014. It caught ${fmt.pct(seen.icme_recall)} of ICMEs in the years it was built on, and ${fmt.pct(unseen.icme_recall)} in the years it had never seen. The final detectors, built on all years, catch ${fmt.pct(m.icme_recall)}, so the numbers differ slightly.`;

$("#bars").innerHTML = ["ICME", "SIR", "HSS", "Unclassified"].map((t) => {
  const r = m.types[t];
  return `<div class="bar"><span>${t}</span><div style="--v:${r.storm};--q:${r.chance};--c:${COLORS[t]}"></div><b>${fmt.pct(r.storm)}</b></div>`;
}).join("") + `<p class="small" style="margin-top:14px">Share of events that came with a storm. White line: what chance alone would give.</p>`;

/* ---------- scroll text that lights up ---------- */
for (const el of $$(".lit, .beside")) {
  const walk = (node) => [...node.childNodes].forEach((n) => {
    if (n.nodeType !== 3) return walk(n);
    const f = document.createDocumentFragment();
    n.textContent.split(/(\s+)/).forEach((w) => {
      if (!w.trim()) return f.append(w);
      const s = document.createElement("span"); s.className = "w"; s.textContent = w; f.append(s);
    });
    n.replaceWith(f);
  });
  walk(el);
  if (!reduced && el.matches(".lit")) gsap.to($$(".w", el), { opacity: 1, stagger: 0.1, ease: "none", scrollTrigger: { trigger: el, start: "top 82%", end: "bottom 48%", scrub: 0.4 } });
}
if (!reduced) {
  for (const el of $$(".rise")) gsap.from(el, { y: 36, opacity: 0, duration: 0.8, ease: "power3.out", scrollTrigger: { trigger: el, start: "top 90%" } });
  // the Sun rises behind the title, stays pinned at one side, and the introduction lights up beside it
  const size = () => $("#sun").offsetWidth, phone = () => innerWidth <= 820;
  gsap.set("#sun", { xPercent: -50, x: 0, y: () => innerHeight * 0.58 });
  const story = gsap.timeline({ defaults: { ease: "none" }, scrollTrigger: { trigger: "#hero", start: "top top", end: "bottom bottom", scrub: 0.5, invalidateOnRefresh: true } });
  story.to("#sun", { y: () => innerHeight * -0.42, scale: 1.06, duration: 1 }, 0)
    .to("#title", { scale: 0.8, opacity: 0, duration: 0.42 }, 0)
    .to(".sub", { opacity: 0, y: -40, duration: 0.22 }, 0.02)
    .to(".cue", { opacity: 0, duration: 0.1 }, 0)
    .to("#sun", { x: () => (phone() ? 0 : innerWidth * 0.36), y: () => (phone() ? innerHeight * 0.2 : innerHeight * 0.5) - size() / 2, scale: () => (phone() ? 0.62 : 0.92), duration: 0.8, ease: "power1.inOut" }, 1);
  $$(".beside").forEach((p, k, all) => {
    const at = 1.55 + k * 1.15;
    story.fromTo(p, { autoAlpha: 0, y: 30 }, { autoAlpha: 1, y: 0, duration: 0.2 }, at).to($$(".w", p), { opacity: 1, stagger: { amount: 0.45 }, duration: 0.1 }, at + 0.1);
    if (k < all.length - 1) story.to(p, { autoAlpha: 0, y: -30, duration: 0.2 }, at + 0.95);
  });
  gsap.fromTo(".photo img", { yPercent: -5, scale: 1.12 }, { yPercent: 5, scale: 1.12, ease: "none", scrollTrigger: { trigger: ".photo", scrub: true } });
}
gsap.to("#bar", { scaleX: 1, ease: "none", scrollTrigger: { start: 0, end: "max", scrub: 0.3 } });

/* ---------- pinned scenes ---------- */
const discs = { sun: $("#d-sun"), spots: $("#d-spots"), hole: $("#d-hole") }, ring = $("#ring");
const spots = { spots: [0.705, 0.625], hole: [0.555, 0.725] };        // where the feature sits in each picture
new Scene($("#sc-sun"), ({ i, u }) => {
  const now = ["sun", "spots", "hole"][i];
  for (const k in discs) discs[k].classList.toggle("on", k === now);
  ring.classList.toggle("on", i > 0 && u > 0.2);
  for (const k in spots) {
    const z = k === now ? gsap.parseEase("power2.inOut")(clamp(u / 0.55)) : 0, s = 1 + 1.9 * z, [x, y] = spots[k];
    discs[k].firstElementChild.style.transform = `translate(${(0.5 - x) * 100 * s * z}%,${(0.5 - y) * 100 * s * z}%) scale(${s})`;
  }
});
const films = $(".films"), figs = [$("#f-flare"), $("#f-cme")];
new Scene($("#sc-flare"), ({ i }) => {
  films.classList.toggle("both", i === 2);
  figs.forEach((f, k) => f.classList.toggle("on", i === k || i === 2));
}, { onVisible: (v) => figs.forEach((f) => { const x = $("video", f); v && !reduced ? x.play().catch(() => {}) : x.pause(); }) });

new Scene($("#sc-journey"), await journey());
new Scene($("#sc-earth"), await earth(e15));
new Scene($("#sc-stat"), stat(samples, m, $("#f-stat")));
const game = ml(samples, $("#f-ml"));
$("#n-odd").textContent = game.odd + " questions"; $("#n-norm").textContent = game.crowd;
game.draw.total = m.n_both + m.n_only_ml;
new Scene($("#sc-ml"), game.draw);
new Scene($("#sc-dots"), dots(e24));
const story = await timeline([e15, e17, e24], catalogue, m, $("#sc-time"));
new Scene($("#sc-time"), story);

/* ---------- small charts ---------- */
const mini = () => {
  miniChart($("#c-stat"), samples.only_stat, "Bz", COLORS.stat, "Bz, nT");
  miniChart($("#c-ml"), samples.only_ml, "T_ratio", COLORS.ml, "Temperature ÷ expected temperature", 1);
  scatter($("#c-scatter"), catalogue);
};
mini(); addEventListener("resize", mini); document.fonts.ready.then(mini);

/* ---------- background ---------- */
const glows = $$(".glow i"), zones = $$("[data-glow]");
const sky = $("#stars"), sc = sky.getContext("2d");
const stars = Array.from({ length: small ? 110 : 240 }, () => [Math.random(), Math.random(), Math.random() ** 3 * 1.2 + 0.3, Math.random() * 0.5 + 0.12]);
let lastY = -1;
function background() {
  const mid = innerHeight / 2, z = zones.find((s) => { const r = s.getBoundingClientRect(); return r.top <= mid && r.bottom > mid; });
  if (z) glows.forEach((g) => g.classList.toggle("on", g.dataset.g === z.dataset.glow));
  if (scrollY === lastY) return;
  lastY = scrollY;
  const w = (sky.width = innerWidth), h = (sky.height = innerHeight);
  sc.fillStyle = "#fff";
  for (const [x, y, r, a] of stars) { sc.globalAlpha = a; sc.beginPath(); sc.arc(x * w, (((y * h * 1.2 - scrollY * 0.12 * r) % (h * 1.2)) + h * 1.2) % (h * 1.2), r, 0, 7); sc.fill(); }
}
addEventListener("resize", () => (lastY = -1));
startLoop(background);
ScrollTrigger.refresh();
new IntersectionObserver((e, o) => { if (e.at(-1).isIntersecting) { o.disconnect(); live($("#live")); } }, { rootMargin: "1200px" }).observe($("#live"));
new IntersectionObserver((e, o) => { if (e.at(-1).isIntersecting) { o.disconnect(); explorer(catalogue, m); } }, { rootMargin: "1200px" }).observe($("#explore"));
