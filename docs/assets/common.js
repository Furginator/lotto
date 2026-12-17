// Lotto Lab - shared code for every page. In loving memory of Patricia Furuglyas
"use strict";

const GAMES = {
  powerball: { label: "Powerball", bonus: "Powerball", channel: "Powerball" },
  mega_millions: { label: "Mega Millions", bonus: "Mega Ball", channel: "Mega Millions" },
  fantasy5: { label: "Fantasy 5", bonus: null, channel: "Florida Lottery" },   // Florida: no bonus ball, midday + evening
};
const PAGES = [
  ["pairs.html", "Combo finder"],
  ["number.html", "Number profile"],
  ["drawing.html", "Replay"],
  ["drop.html", "Drop order"],
  ["jackpots.html", "Jackpots"],
  ["about.html", "About"],
];
const REPO_URL = "https://github.com/Furginator/lotto";

// ---------- which game ----------
function currentGame() {
  const fromUrl = new URLSearchParams(location.search).get("game");
  if (GAMES[fromUrl]) { localStorage.setItem("game", fromUrl); return fromUrl; }
  const saved = localStorage.getItem("game");
  return GAMES[saved] ? saved : "powerball";
}

function setGame(key) {
  localStorage.setItem("game", key);
  const url = new URL(location.href);
  url.searchParams.set("game", key);
  history.replaceState(null, "", url);
  document.querySelectorAll("header.site nav a").forEach(a => {
    a.href = a.dataset.page + "?game=" + key;
  });
}

// ---------- data ----------
const _cache = {};
async function loadGame(key) {
  if (_cache[key]) return _cache[key];
  const res = await fetch(`data/${key}.json`, { cache: "no-cache" });   // always ask for the newest data
  const d = await res.json();
  d.draws = d.draws.map(r => ({
    date: r[0], whites: r.slice(1, 6), bonus: r[6],
    drop: r[7] == null ? null : r.slice(7, 12), from: r[12],
    tx: r[13], mo: r[14], check: r[15], reports: r[16], status: r[17], video: r[18],
    drawing: r[19] || null,   // Fantasy 5: 'midday' or 'evening'; other games have one drawing a day
  }));
  d.jackpots = d.jackpots.map(j => ({ date: j[0], jackpot: j[1], won: j[2], mo: j[3] }));
  d.current = d.rules[d.rules.length - 1];
  d.maxWhite = Math.max(...d.rules.map(r => r.white_max));
  d.maxBonus = Math.max(...d.rules.map(r => r.bonus_max));
  d.hasBonus = d.maxBonus > 0;
  _cache[key] = d;
  return d;
}

function ruleFor(d, date) {
  return d.rules.find(r => r.start <= date && (!r.end || date <= r.end));
}
function inRule(draw, rule) {
  return draw.date >= rule.start && (!rule.end || draw.date <= rule.end);
}
function periodName(r) {
  return `${r.start.slice(0, 4)}–${r.end ? r.end.slice(0, 4) : "now"}`;
}
// a drawing's name and link: Fantasy 5 has two drawings on most days
const drawingName = dr => dr.drawing ? dr.drawing[0].toUpperCase() + dr.drawing.slice(1) : "";
const drawWhen = dr => fmtDate(dr.date) + (dr.drawing ? ` · ${drawingName(dr)}` : "");
function replayHref(game, dr, extra = "") {
  return `drawing.html?game=${game}&date=${dr.date}${dr.drawing ? `&drawing=${dr.drawing}` : ""}${extra}`;
}
// Combo finder link with a drawing's numbers locked in
function comboHref(game, dr) {
  return `pairs.html?game=${game}&lock=${[...dr.whites].sort((a, b) => a - b).join(",")}${dr.bonus != null ? `&lockb=${dr.bonus}` : ""}`;
}
function comb(n, k) {
  let c = 1;
  for (let i = 0; i < k; i++) c = c * (n - i) / (i + 1);
  return Math.round(c);
}

// ---------- formatting ----------
const fmt = n => n.toLocaleString("en-US");
function fmtDate(iso) {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d).toLocaleDateString("en-US", { year: "numeric", month: "short", day: "numeric" });
}
function fmtMoney(millions) {
  if (millions == null) return "–";
  return millions >= 1000 ? `$${(millions / 1000).toFixed(2).replace(/\.?0+$/, "")}B` : `$${fmt(Math.round(millions))}M`;
}
function median(xs) {
  const s = xs.filter(x => x != null).sort((a, b) => a - b);
  if (!s.length) return null;
  const m = Math.floor(s.length / 2);
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
}
function esc(s) {
  return String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
}

// ---------- ball chips ----------
function ballsHtml(draw, opts = {}) {
  const order = opts.sorted || !draw.drop ? draw.whites : draw.drop;
  const hits = opts.hits || new Set();
  const size = opts.small ? " small" : "";
  const whites = order.map(n => `<span class="ball${size}${hits.has(n) ? " hit" : ""}">${n}</span>`).join("");
  const bonusHit = opts.bonusHit ? " hit" : "";
  const game = opts.game || currentGame();
  const tint = game === "mega_millions" ? "mm" : "pb";   // red Powerball, gold Mega Ball
  if (draw.bonus == null) return `<span class="balls">${whites}</span>`;   // Fantasy 5: no bonus ball
  const title = GAMES[game].bonus;
  return `<span class="balls">${whites}<span class="ball bonus ${tint}${size}${bonusHit}" title="${title}">${draw.bonus}</span></span>`;
}
function orderTag(draw) {
  return draw.drop ? `<span class="tag">drop order</span>` : `<span class="tag">sorted</span>`;
}

// ---------- verification status ----------
const STATUS = {
  verified: { label: "Verified", icon: "✓", cls: "st-verified",
    text: "Checked against the official video by the site owner and by independent viewers. All agree." },
  progress: { label: "In progress", icon: "◐", cls: "st-progress",
    text: "Some video checks are in. More are needed before it's verified." },
  disputed: { label: "Disputed", icon: "⚠", cls: "st-disputed",
    text: "The checks don't agree yet. It will be rewatched." },
  source: { label: "Source order, unverified", icon: "○", cls: "st-source",
    text: "A state lottery recorded this drop order, but nobody has checked it against the video yet." },
  unknown: { label: "Order unknown", icon: "?", cls: "st-unknown",
    text: "No drop order on record. The numbers are shown sorted." },
};
function statusBadge(draw) {
  const s = STATUS[draw.status];
  return `<span class="status ${s.cls}" title="${esc(s.text)}">${s.icon} ${s.label}</span>`;
}
function videoLink(game, date, videoId) {
  if (videoId) return `https://www.youtube.com/watch?v=${encodeURIComponent(videoId)}`;
  if (game === "fantasy5") return "https://www.youtube.com/@floridalottery/videos";
  return game === "powerball"
    ? `https://www.powerball.com/draw-result?gc=powerball&date=${date}`
    : "https://www.megamillions.com/Winning-Numbers/Previous-Drawings.aspx";
}

// ---------- viewer reports (Google Form, opened pre-filled) ----------
// Fill these in from the form's "Get pre-filled link". Until then, reporting stays switched off.
const REPORT_FORM = {
  url: "https://docs.google.com/forms/d/e/1FAIpQLSeRefM3tfIf7anEF3FVXlp7CHXqdSzJU_5KGRUil3w9MmEEhQ/viewform",
  fields: {               // the entry.<number> name of each question
    game: "entry.1793786900",
    date: "entry.597097114",
    order: "entry.1522219033",
    reporter: "entry.748220162",
  },
};
function reportingOpen() {
  return !!(REPORT_FORM.url && Object.values(REPORT_FORM.fields).every(Boolean));
}
function reporterId() {
  // an anonymous random ID kept in this browser, so repeat reports count once
  let id = localStorage.getItem("reporter");
  if (!id) {
    id = Array.from(crypto.getRandomValues(new Uint8Array(8)), b => b.toString(16).padStart(2, "0")).join("");
    localStorage.setItem("reporter", id);
  }
  return id;
}
function reportUrl(game, date, order, drawing) {
  const f = REPORT_FORM.fields;
  const params = new URLSearchParams({ usp: "pp_url" });
  params.set(f.game, drawing ? `${game} ${drawing}` : game);   // e.g. "fantasy5 midday"
  params.set(f.date, date);
  params.set(f.order, order.join(" "));
  params.set(f.reporter, reporterId());
  return `${REPORT_FORM.url}?${params}`;
}

// ---------- page frame ----------
function frame(activePage, onGameChange) {
  const game = currentGame();
  const nav = PAGES.map(([file, name]) =>
    `<a data-page="${file}" href="${file}?game=${game}"${file === activePage ? ' aria-current="page"' : ""}>${name}</a>`
  ).join("");
  const header = document.createElement("header");
  header.className = "site";
  header.innerHTML = `<div class="in">
      <a class="brand" href="index.html?game=${game}">Lotto Lab</a>
      <nav>${nav}</nav>
      ${onGameChange ? `<div class="seg" id="gameSeg">${Object.entries(GAMES).map(([k, g]) =>
        `<button data-game="${k}" aria-pressed="${k === game}">${g.label}</button>`).join("")}</div>` : ""}
    </div>`;
  document.body.prepend(header);
  // on phones the menu scrolls sideways: bring the current page's link into view
  const current = header.querySelector('nav a[aria-current="page"]');
  if (current) current.scrollIntoView({ block: "nearest", inline: "center" });
  if (onGameChange) {
    header.querySelectorAll("#gameSeg button").forEach(b => b.addEventListener("click", () => {
      header.querySelectorAll("#gameSeg button").forEach(x => x.setAttribute("aria-pressed", x === b));
      setGame(b.dataset.game);
      onGameChange(b.dataset.game);
    }));
  }
  const footer = document.createElement("footer");
  footer.className = "site";
  footer.innerHTML = `In loving memory of Patricia Furuglyas ·
    Not affiliated with any lottery; numbers compiled from public state lottery results ·
    <a href="${REPO_URL}">Source on GitHub</a>`;
  document.body.append(footer);
  const tip = document.createElement("div");
  tip.className = "tip";
  tip.id = "tip";
  document.body.append(tip);
  countVisit(activePage);
  return game;
}

// ---------- visit counter (a second Google Form; the nightly build adds the rows up) ----------
// Sends the page name, the site the visitor came from, and new or returning. Nothing about the person.
const VISIT_FORM = {
  url: "https://docs.google.com/forms/d/e/1FAIpQLSeo0flyQgdZbHmj_H6yRypxcpL_Y7jimnt5-l1d3mPrSFfLtA/formResponse",
  fields: { page: "entry.1876991084", from: "entry.528652598", kind: "entry.1906165157" },
};
function countVisit(page) {
  if (!location.hostname.endsWith("github.io")) return;   // only the live site counts, not local tests
  try {
    // new or returning is decided once per visit: "new" for this browser's first visit ever
    let kind = sessionStorage.getItem("visitKind");
    if (!kind) {
      kind = localStorage.getItem("seen") ? "returning" : "new";
      localStorage.setItem("seen", "1");
      sessionStorage.setItem("visitKind", kind);
    }
    // where the visitor came from: another site's name, "inside" for a click within Lotto Lab, blank for direct
    let from = "";
    if (document.referrer) {
      const host = new URL(document.referrer).hostname;
      from = host === location.hostname ? "inside" : host;
    }
    const f = VISIT_FORM.fields;
    const body = new URLSearchParams({ [f.page]: page, [f.from]: from, [f.kind]: kind });
    fetch(VISIT_FORM.url, { method: "POST", mode: "no-cors", body, keepalive: true }).catch(() => {});
  } catch (e) { /* counting must never break a page */ }
}

// ---------- tooltip ----------
function showTip(evt, html) {
  const tip = document.getElementById("tip");
  tip.innerHTML = html;
  tip.style.display = "block";
  const pad = 14, w = tip.offsetWidth, h = tip.offsetHeight;
  let x = evt.clientX + pad, y = evt.clientY + pad;
  if (x + w > innerWidth - 8) x = evt.clientX - w - pad;
  if (y + h > innerHeight - 8) y = evt.clientY - h - pad;
  tip.style.left = x + "px";
  tip.style.top = y + "px";
}
function hideTip() { document.getElementById("tip").style.display = "none"; }

// ---------- tiny SVG helper ----------
function svgEl(tag, attrs = {}, text) {
  const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  if (text != null) el.textContent = text;
  return el;
}
function niceMax(v) {
  if (v <= 0) return 1;
  const p = Math.pow(10, Math.floor(Math.log10(v)));
  const n = v / p;
  const step = [1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10].find(s => n <= s);
  return step * p;
}

// Thermal ("ironbow") palette shared by the heat maps: black -> purple -> red -> orange -> yellow -> white.
const IRONBOW = [[0, [8, 2, 28]], [0.2, [45, 12, 125]], [0.4, [135, 20, 145]], [0.58, [215, 50, 60]],
  [0.75, [250, 130, 10]], [0.9, [255, 210, 60]], [1, [255, 250, 215]]];
const mix = (p, q, t) => p.map((v, i) => v + (q[i] - v) * t);
const rgb = c => `rgb(${c.map(Math.round).join(",")})`;
function ironbow(x) {
  x = Math.max(0, Math.min(1, x));
  for (let i = 1; i < IRONBOW.length; i++) if (x <= IRONBOW[i][0]) {
    const [a, ca] = IRONBOW[i - 1], [b, cb] = IRONBOW[i];
    return mix(ca, cb, (x - a) / (b - a));
  }
  return IRONBOW.at(-1)[1];
}
// CSS gradient of the same palette, for legends
const IRONBOW_CSS = `linear-gradient(90deg, ${IRONBOW.map(([t, c]) => `${rgb(c)} ${t * 100}%`).join(", ")})`;
