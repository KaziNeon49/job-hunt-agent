import { parseCV, suggestRoles, scoreJobs, skillGaps, findDeadline, daysLeft, coverLetter, findSkills } from "./engine.js";
import { fetchJobs } from "./sources.js";

const $ = (id) => document.getElementById(id);
const esc = (s = "") => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const PAGE = 24;

const state = { cvText: "", profile: null, roles: [], scored: [], shown: PAGE, current: null, ts: 0 };

// ------------------------------------------------------------ helpers
function toast(msg) {
  const t = $("toast"); t.textContent = msg; t.classList.remove("hidden");
  clearTimeout(toast.timer); toast.timer = setTimeout(() => t.classList.add("hidden"), 2600);
}
const fmtDate = (d) => d.toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric", timeZone: "UTC" });
function deadlineInfo(d) {
  const n = daysLeft(d);
  if (n === null) return { cls: "none", text: "No deadline in the text" };
  if (n < 0) return { cls: "closed", text: `Closed ${fmtDate(d)}` };
  if (n === 0) return { cls: "urgent", text: "Closes today" };
  const cls = n <= 3 ? "urgent" : n <= 10 ? "soon" : "ok";
  return { cls, text: `Closes ${fmtDate(d)} · ${n} day${n === 1 ? "" : "s"} left` };
}
const ringColor = (s) => (s >= 65 ? "var(--good)" : s >= 45 ? "var(--warn)" : "var(--bad)");
const initials = (s) => (s || "?").split(/\s+/).slice(0, 2).map((w) => w[0]).join("").toUpperCase();

// ------------------------------------------------------------ reading the CV
async function readFile(file) {
  const name = file.name.toLowerCase();
  if (name.endsWith(".pdf")) {
    const pdfjs = await import("https://cdn.jsdelivr.net/npm/pdfjs-dist@6.5.438/build/pdf.min.mjs");
    pdfjs.GlobalWorkerOptions.workerSrc = "https://cdn.jsdelivr.net/npm/pdfjs-dist@6.5.438/build/pdf.worker.min.mjs";
    const pdf = await pdfjs.getDocument({ data: await file.arrayBuffer() }).promise;
    const pages = [];
    for (let i = 1; i <= pdf.numPages; i++) {
      const c = await (await pdf.getPage(i)).getTextContent();
      // rebuild lines from text items using their vertical position
      let line = "", lastY = null; const lines = [];
      for (const it of c.items) {
        const y = Math.round(it.transform[5]);
        if (lastY !== null && Math.abs(y - lastY) > 2) { lines.push(line); line = ""; }
        line += (line && !line.endsWith(" ") && !it.str.startsWith(" ") ? " " : "") + it.str;
        lastY = y;
      }
      lines.push(line);
      pages.push(lines.join("\n"));
    }
    return pages.join("\n");
  }
  if (name.endsWith(".docx")) {
    const r = await window.mammoth.extractRawText({ arrayBuffer: await file.arrayBuffer() });
    return r.value;
  }
  return file.text();
}

async function loadCV(text, label) {
  state.cvText = text;
  state.profile = parseCV(text);
  state.roles = suggestRoles(state.profile);
  $("fileNote").textContent = label;
  renderProfile();
  $("profilePanel").classList.remove("hidden");
  $("results").classList.add("hidden");
  $("profilePanel").scrollIntoView({ behavior: "smooth", block: "start" });
}

function currentProfile() {
  const extra = $("extra").value.trim();
  return extra ? parseCV(state.cvText + "\nPROJECTS\n" + extra) : state.profile;
}

// ------------------------------------------------------------ profile panel
function renderProfile() {
  const p = state.profile;
  $("avatar").textContent = initials(p.name);
  $("pName").textContent = p.name;
  $("pHeadline").textContent = p.headline || `${p.skills.size} skills found in your CV`;
  renderRoles();
  const skills = [...p.skills].sort();
  $("skillChips").innerHTML = skills.length
    ? skills.map((s) => `<span class="chip">${esc(s)}</span>`).join("") +
      [...p.learning].map((s) => `<span class="chip learn">${esc(s)} · learning</span>`).join("")
    : `<span class="muted">We couldn't find known skills. Add a Skills section to your CV.</span>`;
}
function renderRoles() {
  $("roleChips").innerHTML = state.roles.map((r, i) =>
    `<span class="chip role">${esc(r)}<button type="button" data-i="${i}" aria-label="Remove ${esc(r)}">×</button></span>`).join("")
    || `<span class="muted">Add at least one job title.</span>`;
}
$("roleChips").addEventListener("click", (e) => {
  const i = e.target.dataset.i; if (i === undefined) return;
  state.roles.splice(+i, 1); renderRoles();
});
$("addRole").addEventListener("submit", (e) => {
  e.preventDefault();
  const v = $("roleInput").value.trim().toLowerCase();
  if (v && !state.roles.includes(v) && state.roles.length < 10) state.roles.push(v);
  $("roleInput").value = ""; renderRoles();
});

// ------------------------------------------------------------ upload events
const drop = $("drop");
["dragenter", "dragover"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add("over"); }));
["dragleave", "drop"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.remove("over"); }));
drop.addEventListener("drop", (e) => e.dataTransfer.files[0] && handleFile(e.dataTransfer.files[0]));
$("file").addEventListener("change", (e) => e.target.files[0] && handleFile(e.target.files[0]));
async function handleFile(f) {
  $("fileNote").textContent = `Reading ${f.name}…`;
  try {
    const text = await readFile(f);
    if (!text.trim()) throw new Error("empty");
    loadCV(text, `✓ ${f.name}`);
  } catch {
    $("fileNote").textContent = "Couldn't read that file. Try a PDF or DOCX with selectable text.";
  }
}
$("sampleBtn").addEventListener("click", async () => {
  const t = await (await fetch("sample_cv.txt")).text();
  loadCV(t, "✓ Using a made-up sample CV");
});
$("changeCv").addEventListener("click", () => { $("top").scrollIntoView({ behavior: "smooth" }); $("file").click(); });

// ------------------------------------------------------------ fetching + scoring
async function runSearch(force = false) {
  if (!state.roles.length) return toast("Add at least one job title first.");
  $("results").classList.remove("hidden");
  switchTab("remote");
  $("cards").innerHTML = ""; $("stats").innerHTML = ""; $("learn").innerHTML = "";
  $("loading").classList.remove("hidden"); $("loadingText").textContent = "Looking for jobs that fit you…";
  $("results").scrollIntoView({ behavior: "smooth", block: "start" });
  const country = $("country").value.trim() || "Bangladesh";
  const done = [];
  const { jobs, ts, errors } = await fetchJobs(state.roles, country, {
    force, onProgress: (name, n) => { done.push(n < 0 ? `${name} ✗` : `${name} ✓`); $("loadingText").textContent = "Checked " + done.join(" · "); },
  });
  state.ts = ts;
  state.scored = scoreJobs(currentProfile(), jobs, country);
  state.shown = PAGE;
  $("loading").classList.add("hidden");
  $("sourceNote").textContent = `Live jobs fetched ${new Date(ts).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" })}` +
    (errors.length ? ` · ${errors.join(", ")} didn't answer this time` : "") + " · refreshed at most every 6 hours";
  renderBD();
  renderResults();
}
$("checkBtn").addEventListener("click", () => runSearch(false));
$("refresh").addEventListener("click", () => runSearch(true));
["q", "sort", "hideSenior", "onlyOk"].forEach((id) => $(id).addEventListener("input", () => { state.shown = PAGE; renderResults(); }));
$("moreBtn").addEventListener("click", () => { state.shown += PAGE; renderResults(); });

function visibleJobs() {
  const q = $("q").value.trim().toLowerCase();
  let v = state.scored.filter((r) => (r.eligible || !$("onlyOk").checked) && !($("hideSenior").checked && r.levelFit <= 0.25)
    && (!q || (r.title + " " + r.company).toLowerCase().includes(q)));
  const sort = $("sort").value;
  if (sort === "deadline") v = [...v].sort((a, b) => (a.deadline ? +a.deadline : 9e15) - (b.deadline ? +b.deadline : 9e15));
  if (sort === "posted") v = [...v].sort((a, b) => (b.posted || "").localeCompare(a.posted || ""));
  return v.filter((r) => !(r.deadline && daysLeft(r.deadline) < 0));
}

function renderResults() {
  const all = state.scored, v = visibleJobs();
  const country = $("country").value.trim() || "Bangladesh";
  $("countRemote").textContent = v.length;
  $("stats").innerHTML = [
    [all.length, "matching jobs found"], [all.filter((r) => r.eligible).length, `open to ${esc(country)}`],
    [v.length, "you can apply to"], [v.filter((r) => r.score >= 65).length, "strong matches"],
  ].map(([n, l]) => `<div class="stat"><b>${n}</b><span>${l}</span></div>`).join("");
  const gaps = skillGaps(all.filter((r) => r.eligible));
  $("learn").innerHTML = gaps.length ? `<b>Learn next:</b> skills your best-fit jobs ask for that your CV lacks &nbsp;` +
    gaps.map(([s, n]) => `<span class="chip">${esc(s)} · ${n}</span>`).join(" ") : "";
  $("cards").innerHTML = v.length ? v.slice(0, state.shown).map(cardHTML).join("")
    : `<div class="empty">No jobs match these filters. Try adding more job titles or untick “Hide senior”.</div>`;
  $("moreBtn").classList.toggle("hidden", v.length <= state.shown);
}

// bdjobs search isn't in its URL, so search its circular pages via Google (last 30 days).
const bdjobsLink = (q) => `https://www.google.com/search?q=${encodeURIComponent(`site:bdjobs.com "${q}"`)}&tbs=qdr:m`;
const linkedinLink = (q, loc = "") => `https://www.linkedin.com/jobs/search/?keywords=${encodeURIComponent(q)}${loc ? "&location=" + encodeURIComponent(loc) : ""}&sortBy=DD`;

function cardHTML(r, i) {
  const d = r.deadline ? deadlineInfo(r.deadline) : null;
  const logo = r.logo ? `<img src="${esc(r.logo)}" alt="" loading="lazy" onerror="this.remove()">` : "";
  return `<article class="job">
    <div class="job-top">
      <div class="logo">${logo || initials(r.company)}</div>
      <div><h4>${esc(r.title)}</h4><div class="company">${esc(r.company || "Company not named")}</div></div>
      <div class="ring" style="--p:${r.score};--c:${ringColor(r.score)}" title="Match score"><span>${r.score}</span></div>
    </div>
    <div class="meta">
      ${d ? `<span class="pill dl ${d.cls}">${esc(d.text)}</span>` : ""}
      <span class="pill">${esc(r.level)}</span>
      ${r.salary ? `<span class="pill">${esc(r.salary)}</span>` : ""}
      ${r.posted ? `<span class="pill">Posted ${esc(r.posted)}</span>` : ""}
    </div>
    ${r.description ? `<p class="desc" title="Click to read more">${esc(snippet(r.description))}</p>` : ""}
    <div class="chips">
      ${r.matched.slice(0, 4).map((s) => `<span class="chip have">✓ ${esc(s)}</span>`).join("")}
      ${r.missing.slice(0, 3).map((s) => `<span class="chip miss">✗ ${esc(s)}</span>`).join("")}
    </div>
    <div class="job-actions">
      <a class="primary" href="${esc(r.url)}" target="_blank" rel="noopener">Apply ↗</a>
      <button class="ghost" data-letter="${i}" type="button">Cover letter</button>
      ${r.deadline && daysLeft(r.deadline) >= 0 ? `<button class="ghost bell" data-remind="${i}" type="button" title="Remind me before the deadline" aria-label="Remind me before the deadline">${BELL}</button>` : ""}
    </div>
    <div class="src"><span>via ${esc(r.source)}</span>
      <span class="also">Also on
        <a href="${linkedinLink(r.title + (r.company ? " " + r.company : ""))}" target="_blank" rel="noopener" title="This job on LinkedIn">LinkedIn</a> ·
        <a href="${bdjobsLink(r.title)}" target="_blank" rel="noopener" title="Similar circulars on bdjobs">bdjobs</a></span></div>
  </article>`;
}
const BELL = `<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/></svg>`;
const snippet = (s, n = 700) => { const t = String(s).replace(/(^|\s)#{1,6}\s*/g, "$1").replace(/\*\*|__|`/g, "").replace(/\b(Overview|Summary|Description|Responsibilities|Requirements|About Us|About the Role)(?=[A-Z])/g, "$1: ")
    .replace(/([a-z0-9)][:.!?])(?=[A-Z])/g, "$1 ").replace(/\s+/g, " ").trim(); return t.length > n ? t.slice(0, n).replace(/\s\S*$/, "") + "…" : t; };
// shared clicks on any card list: read more, cover letter, reminder
function cardClicks(list) {
  return (e) => {
    const desc = e.target.closest(".desc"); if (desc) return desc.classList.toggle("open");
    const l = e.target.closest("[data-letter]"); if (l) return openDrawer(list()[+l.dataset.letter]);
    const b = e.target.closest("[data-remind]"); if (b) return openRemind(list()[+b.dataset.remind]);
  };
}
$("cards").addEventListener("click", cardClicks(visibleJobs));

// ------------------------------------------------------------ cover letter drawer
function openDrawer(r) {
  if (!currentProfile()) { $("top").scrollIntoView({ behavior: "smooth" }); return toast("Upload your CV first: the letter is written from it."); }
  state.current = r;
  $("dCompany").textContent = r.company || "";
  $("dTitle").textContent = r.title;
  $("dBreak").innerHTML = [[r.score, "match score"], [r.skillPct + "%", "skills covered"], [Math.round(r.levelFit * 100) + "%", "level fit"]]
    .map(([b, s]) => `<div><b>${b}</b><span>${s}</span></div>`).join("") +
    `<div style="grid-column:1/-1"><span>${r.matched.length ? "You have: " + r.matched.map(esc).join(", ") : ""}${r.missing.length ? "<br>Missing: " + r.missing.map(esc).join(", ") : ""}</span></div>`;
  $("dLetter").value = coverLetter(currentProfile(), r);
  $("dApply").href = r.url || "#";
  $("dApply").classList.toggle("hidden", !r.url);
  $("drawer").classList.remove("hidden"); $("drawerBg").classList.remove("hidden");
  document.body.style.overflow = "hidden";
}
function closeDrawer() { $("drawer").classList.add("hidden"); $("drawerBg").classList.add("hidden"); document.body.style.overflow = ""; }
$("dClose").addEventListener("click", closeDrawer);
$("drawerBg").addEventListener("click", closeDrawer);
document.addEventListener("keydown", (e) => e.key === "Escape" && closeDrawer());
const fileName = () => "Cover_Letter_" + (state.current?.company || "company").replace(/[^\w]+/g, "_").slice(0, 30);
function download(blob, name) { const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000); }
$("dCopy").addEventListener("click", async () => { await navigator.clipboard.writeText($("dLetter").value); toast("Cover letter copied"); });
$("dTxt").addEventListener("click", () => download(new Blob([$("dLetter").value], { type: "text/plain" }), fileName() + ".txt"));
$("dDoc").addEventListener("click", () => {
  const body = $("dLetter").value.split("\n\n").map((b) => {
    const lines = b.split("\n");
    if (lines.length > 1 && lines.slice(1).every((l) => l.startsWith("- ")))
      return `<p>${esc(lines[0])}</p><ul>${lines.slice(1).map((l) => `<li>${esc(l.slice(2))}</li>`).join("")}</ul>`;
    return `<p>${lines.map(esc).join("<br>")}</p>`;
  }).join("");
  const html = `<html xmlns:o="urn:schemas-microsoft-com:office:office" xmlns:w="urn:schemas-microsoft-com:office:word"><head><meta charset="utf-8"><style>body{font-family:Calibri,Arial;font-size:11pt;line-height:1.4}</style></head><body>${body}</body></html>`;
  download(new Blob(["﻿" + html], { type: "application/msword" }), fileName() + ".doc");
});

// ------------------------------------------------------------ tabs
function switchTab(name) {
  document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("active", t.dataset.tab === name));
  ["remote", "bd", "saved"].forEach((n) => $("pane-" + n).classList.toggle("hidden", n !== name));
  if (name === "saved") renderSaved();
}
document.querySelectorAll(".tab").forEach((t) => t.addEventListener("click", () => switchTab(t.dataset.tab)));
$("chooseRemote").addEventListener("click", (e) => {
  e.preventDefault();
  if (state.scored.length) { switchTab("remote"); return $("results").scrollIntoView({ behavior: "smooth" }); }
  $("uploadCard").scrollIntoView({ behavior: "smooth", block: "center" });
  $("uploadCard").classList.remove("pulse"); void $("uploadCard").offsetWidth; $("uploadCard").classList.add("pulse");
});
document.querySelectorAll('a[href="#bd"]').forEach((a) => a.addEventListener("click", (e) => {
  e.preventDefault(); $("results").classList.remove("hidden"); switchTab("bd");
  (state.roles.length ? $("results") : $("sectorGrid").previousElementSibling).scrollIntoView({ behavior: "smooth" });
}));

// ------------------------------------------------------------ Bangladesh sectors
// [name, বাংলা, search words used on bdjobs/Google, LinkedIn keyword]
const SECTORS = [
  ["Bank & Finance", "ব্যাংক ও আর্থিক", "bank OR finance OR insurance", "bank"],
  ["NGO & Development", "এনজিও ও উন্নয়ন", "NGO OR development OR humanitarian", "NGO"],
  ["Garments & Textile", "গার্মেন্টস ও টেক্সটাইল", "garments OR textile OR RMG OR merchandiser", "garments"],
  ["Pharmaceutical", "ওষুধ শিল্প", "pharmaceutical OR pharma", "pharmaceutical"],
  ["Telecom", "টেলিকম", "telecom OR telecommunication", "telecom"],
  ["IT & Software", "আইটি ও সফটওয়্যার", "software OR IT OR developer", "software"],
  ["Government", "সরকারি", "government OR ministry OR directorate", "government"],
  ["Education & Teaching", "শিক্ষা ও শিক্ষকতা", "teacher OR lecturer OR school OR university", "teacher"],
  ["Engineering", "ইঞ্জিনিয়ারিং", "engineer OR engineering", "engineer"],
  ["Sales & Marketing", "সেলস ও মার্কেটিং", "sales OR marketing", "marketing"],
  ["Accounts & Audit", "অ্যাকাউন্টস ও অডিট", "accounts OR accountant OR audit", "accountant"],
  ["HR & Admin", "এইচআর ও অ্যাডমিন", "HR OR \"human resources\" OR admin", "human resources"],
  ["Healthcare & Hospital", "স্বাস্থ্য ও হাসপাতাল", "doctor OR nurse OR hospital OR medical", "hospital"],
  ["Supply Chain & Logistics", "সাপ্লাই চেইন ও লজিস্টিকস", "\"supply chain\" OR logistics OR procurement", "supply chain"],
  ["Media & Advertising", "মিডিয়া ও বিজ্ঞাপন", "media OR advertising OR journalist", "media"],
  ["Hotel & Tourism", "হোটেল ও পর্যটন", "hotel OR tourism OR restaurant", "hotel"],
];
function renderSectors() {
  $("sectorGrid").innerHTML = SECTORS.map(([name, bn, words, li]) => {
    const g = encodeURIComponent(`site:bdjobs.com (${words})`);
    const jobs = encodeURIComponent(`${li} job circular Bangladesh`);
    return `<div class="sector"><h4>${esc(name)}</h4><p class="bn">${bn}</p><div class="sector-links">
      <a href="https://www.google.com/search?q=${g}&tbs=qdr:m" target="_blank" rel="noopener" title="bdjobs circulars, last 30 days">bdjobs</a>
      <a href="${linkedinLink(li, "Bangladesh")}" target="_blank" rel="noopener" title="LinkedIn jobs in Bangladesh, newest first">LinkedIn</a>
      <a href="https://www.google.com/search?q=${jobs}&ibp=htl;jobs" target="_blank" rel="noopener" title="Google Jobs">Google</a>
      ${name === "Government" ? `<a href="https://alljobs.teletalk.com.bd" target="_blank" rel="noopener">Teletalk</a>` : ""}
    </div></div>`;
  }).join("");
}
renderSectors();

// ------------------------------------------------------------ Bangladesh circulars
function renderBD() {
  $("bdGrid").innerHTML = state.roles.map((role) => {
    return `<div class="bd-card"><h4>${esc(role)}</h4><div class="bd-links">
      <a class="main" href="${bdjobsLink(role)}" target="_blank" rel="noopener" title="bdjobs circulars for this job, last 30 days">bdjobs ↗</a>
      <a class="main" href="${linkedinLink(role, "Bangladesh")}" target="_blank" rel="noopener" title="LinkedIn jobs in Bangladesh, newest first">LinkedIn ↗</a>
      <a href="https://www.google.com/search?q=${encodeURIComponent(role)}+job+circular+Bangladesh&ibp=htl;jobs" target="_blank" rel="noopener">Google Jobs ↗</a>
      <a href="https://skill.jobs/browse-jobs?search=${encodeURIComponent(role)}" target="_blank" rel="noopener">skill.jobs ↗</a>
    </div></div>`;
  }).join("") + `<div class="bd-card"><h4>Browse everything</h4><div class="bd-links">
      <a href="https://bdjobs.com/h/jobs" target="_blank" rel="noopener">All bdjobs ↗</a>
      <a href="https://www.linkedin.com/jobs/search/?location=Bangladesh&f_TPR=r604800" target="_blank" rel="noopener">LinkedIn · this week ↗</a>
      <a href="https://alljobs.teletalk.com.bd" target="_blank" rel="noopener" style="grid-column:1/-1">Government jobs (Teletalk) ↗</a></div>
      <p class="fine">bdjobs has no search link of its own, so "bdjobs" opens a search of bdjobs circulars from the last 30 days.</p></div>`;
}

const SAVED_KEY = "savedCirculars";
const loadSaved = () => { try { return JSON.parse(localStorage.getItem(SAVED_KEY) || "[]"); } catch { return []; } };
const storeSaved = (list) => localStorage.setItem(SAVED_KEY, JSON.stringify(list));

$("cBtn").addEventListener("click", () => {
  const text = $("cText").value.trim();
  if (!text) return toast("Paste the circular text first.");
  const country = $("country").value.trim() || "Bangladesh";
  const job = { source: "circular", title: $("cTitle").value.trim() || "this role", company: $("cCompany").value.trim(),
    url: $("cLink").value.trim(), description: text, locations: [], seniority: "", posted: "", salary: "", deadline: findDeadline(text) };
  // score inside the pool of fetched jobs so the wording similarity has something to compare with
  const r = scoreJobs(currentProfile(), [job, ...state.scored.slice(0, 150)], country).find((x) => x.source === "circular");
  const d = deadlineInfo(r.deadline);
  saveJob(r);
  $("cResult").innerHTML = `<div class="result-card">
    <div class="banner ${d.cls}">${d.cls === "none" ? "No deadline found in the text: check the circular for the last date." : esc(d.text)}</div>
    ${cardHTML({ ...r, logo: "" }, 0).replace(/<a class="primary"[^>]*>Apply ↗<\/a>/, r.url ? `<a class="primary" href="${esc(r.url)}" target="_blank" rel="noopener">Open circular ↗</a>` : "")}
  </div>`;
  state.lastCircular = r;
  toast(r.deadline ? "Saved to My list · tap the bell for a reminder" : "Saved to My list");
});
$("cResult").addEventListener("click", cardClicks(() => [state.lastCircular]));

const sameJob = (a, b) => a.title === b.title && (a.company || "") === (b.company || "");
function saveJob(r) {
  const list = loadSaved().filter((s) => !sameJob(s, r));
  list.push({ title: r.title, company: r.company || "", url: r.url || "", source: r.source || "circular",
    deadline: r.deadline ? new Date(r.deadline).toISOString() : null, score: r.score,
    description: String(r.description || "").slice(0, 8000), savedAt: Date.now() });
  storeSaved(list); $("countSaved").textContent = list.length;
  checkDue();
}

function renderSaved() {
  const country = $("country").value.trim() || "Bangladesh";
  const list = loadSaved().map((s) => ({ ...s, deadline: s.deadline ? new Date(s.deadline) : null }))
    .sort((a, b) => (a.deadline ? +a.deadline : 9e15) - (b.deadline ? +b.deadline : 9e15));
  $("countSaved").textContent = list.length;
  $("savedActions").classList.toggle("hidden", !list.length);
  updateNotifyBtn();
  if (!list.length) { $("savedCards").innerHTML = `<div class="empty">Nothing yet. Tap the bell on a job, or check a circular in the Bangladesh tab, and it will appear here.</div>`; return; }
  const p = currentProfile() || parseCV("");
  state.savedScored = list.map((s) => scoreJobs(p, [{ source: "circular", locations: [], seniority: "", posted: "", salary: "", ...s }], country)[0]);
  $("savedCards").innerHTML = state.savedScored.map((r, i) =>
    cardHTML({ ...r, logo: "" }, i)
      .replace(/<a class="primary"[^>]*>Apply ↗<\/a>/, r.url ? `<a class="primary" href="${esc(r.url)}" target="_blank" rel="noopener">Open ↗</a>` : "")
      .replace(/<span>via [^<]*<\/span>/, `<button class="link-btn" data-del="${i}" type="button">Remove</button>`)).join("");
}
const savedClicks = cardClicks(() => state.savedScored);
$("savedCards").addEventListener("click", (e) => {
  if (e.target.dataset.del !== undefined) {
    const r = state.savedScored[+e.target.dataset.del];
    storeSaved(loadSaved().filter((s) => !sameJob(s, r))); renderSaved(); checkDue();
    return;
  }
  savedClicks(e);
});
$("exportSaved").addEventListener("click", () => {
  const rows = [["Deadline", "Days left", "Score", "Job title", "Company", "Link"],
    ...state.savedScored.map((r) => [r.deadline ? r.deadline.toISOString().slice(0, 10) : "", daysLeft(r.deadline) ?? "", r.score, r.title, r.company, r.url])];
  const csv = rows.map((r) => r.map((c) => `"${String(c).replace(/"/g, '""')}"`).join(",")).join("\n");
  download(new Blob(["﻿" + csv], { type: "text/csv" }), "my_job_list.csv");
});
$("countSaved").textContent = loadSaved().length;

// ------------------------------------------------------------ deadline reminders
// Calendar files work when the site is closed; browser notifications only when it is open.
const ymd = (d, add = 0) => new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate() + add)).toISOString().slice(0, 10).replace(/-/g, "");
const jobLabel = (r) => r.title + (r.company ? ` – ${r.company}` : "");
const whenText = (n) => (n === 0 ? "today" : n === 1 ? "tomorrow" : `in ${n} days`);
function googleCalLink(r) {
  const d = new Date(r.deadline);
  const details = `Last day to apply for ${r.title}${r.company ? " at " + r.company : ""}.${r.url ? "\n\nApply: " + r.url : ""}\n\nSaved with Job Hunt (kazi-job-hunt-agent.netlify.app)`;
  return `https://calendar.google.com/calendar/render?action=TEMPLATE&text=${encodeURIComponent("Deadline: " + jobLabel(r))}&dates=${ymd(d)}/${ymd(d, 1)}&details=${encodeURIComponent(details)}`;
}
function icsFile(items) {
  const t = (s) => String(s || "").replace(/[\\;,]/g, (m) => "\\" + m).replace(/\r?\n/g, "\\n");
  const fold = (line) => line.match(/.{1,72}/gu).join("\r\n ");
  const stamp = new Date().toISOString().replace(/[-:]/g, "").slice(0, 15) + "Z";
  const uid = (r) => [...(r.title + r.company)].reduce((h, c) => (h * 31 + c.charCodeAt(0)) >>> 0, 7).toString(36);
  const alarm = (trigger, text) => ["BEGIN:VALARM", `TRIGGER:${trigger}`, "ACTION:DISPLAY", `DESCRIPTION:${t(text)}`, "END:VALARM"];
  const events = items.filter((r) => r.deadline).flatMap((r) => {
    const d = new Date(r.deadline);
    return ["BEGIN:VEVENT", `UID:${uid(r)}-${ymd(d)}@kazi-job-hunt-agent`, `DTSTAMP:${stamp}`,
      `DTSTART;VALUE=DATE:${ymd(d)}`, `DTEND;VALUE=DATE:${ymd(d, 1)}`, `SUMMARY:${t("Deadline: " + jobLabel(r))}`,
      `DESCRIPTION:${t(`Last day to apply for ${r.title}${r.company ? " at " + r.company : ""}.${r.url ? "\nApply: " + r.url : ""}`)}`,
      ...(r.url ? [`URL:${r.url}`] : []), "TRANSP:TRANSPARENT",
      // all-day events start at 00:00, so -P2DT15H = 9 am three days before, -PT15H = 9 am the day before
      ...alarm("-P2DT15H", `3 days left: ${jobLabel(r)}`), ...alarm("-PT15H", `Closes tomorrow: ${jobLabel(r)}`), "END:VEVENT"];
  });
  const lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Job Hunt//Deadlines//EN", "CALSCALE:GREGORIAN", "METHOD:PUBLISH", ...events, "END:VCALENDAR"];
  return new Blob([lines.map(fold).join("\r\n") + "\r\n"], { type: "text/calendar" });
}

function openRemind(r) {
  if (!r?.deadline) return toast("This job has no deadline to remind you about.");
  saveJob(r);
  state.remind = r;
  const n = daysLeft(r.deadline);
  $("rTitle").textContent = jobLabel(r);
  $("rWhen").textContent = `Closes ${fmtDate(new Date(r.deadline))} · ${n === 0 ? "today" : n + (n === 1 ? " day" : " days") + " left"}`;
  $("rGoogle").href = googleCalLink(r);
  updateNotifyBtn();
  $("remindDlg").showModal();
}
$("rClose").addEventListener("click", () => $("remindDlg").close());
$("remindDlg").addEventListener("click", (e) => { if (e.target === $("remindDlg")) $("remindDlg").close(); });
$("rIcs").addEventListener("click", () => {
  download(icsFile([state.remind]), `Deadline_${state.remind.title.replace(/[^\w]+/g, "_").slice(0, 30)}.ics`);
  toast("Open the downloaded file to add it to your calendar");
});
$("icsAll").addEventListener("click", () => {
  const items = loadSaved().filter((s) => s.deadline && daysLeft(new Date(s.deadline)) >= 0);
  if (!items.length) return toast("None of your saved jobs has an upcoming deadline.");
  download(icsFile(items), "job_deadlines.ics");
  toast(`${items.length} deadline${items.length > 1 ? "s" : ""} in the file: open it to add them to your calendar`);
});

async function enableNotify() {
  if (!("Notification" in window)) return toast("This browser can't show notifications. Use the calendar option.");
  const p = await Notification.requestPermission();
  updateNotifyBtn();
  if (p === "granted") { localStorage.removeItem("lastNotified"); toast("Done: you'll get a notification when a saved deadline is 3 days away"); checkDue(); }
  else toast("Notifications are blocked for this site. Use the calendar option instead.");
}
function updateNotifyBtn() {
  const on = "Notification" in window && Notification.permission === "granted";
  $("notifyBtn").textContent = on ? "✓ Browser reminders on" : "Turn on browser reminders";
  $("notifyBtn").disabled = on;
  $("rNotify").querySelector("b").textContent = on ? "✓ This browser (on)" : "This browser";
}
$("notifyBtn").addEventListener("click", enableNotify);
$("rNotify").addEventListener("click", enableNotify);

function checkDue() {
  const due = loadSaved().map((s) => ({ ...s, n: s.deadline ? daysLeft(new Date(s.deadline)) : null }))
    .filter((s) => s.n !== null && s.n >= 0 && s.n <= 3).sort((a, b) => a.n - b.n);
  const el = $("dueAlert");
  if (!due.length || sessionStorage.getItem("dueDismissed") === String(due.length)) return el.classList.add("hidden");
  el.innerHTML = `<span class="due-text"><b>⏰ ${due.length === 1 ? "A deadline is" : due.length + " deadlines are"} close:</b> ` +
    due.slice(0, 3).map((s) => `${esc(jobLabel(s))} closes <b>${whenText(s.n)}</b>`).join(" · ") +
    (due.length > 3 ? ` · +${due.length - 3} more` : "") + `</span>
    <button class="ghost small" id="dueOpen" type="button">Open my list</button>
    <button class="icon" id="dueClose" type="button" aria-label="Dismiss">✕</button>`;
  el.classList.remove("hidden");
  $("dueOpen").onclick = () => { $("results").classList.remove("hidden"); switchTab("saved"); $("results").scrollIntoView({ behavior: "smooth" }); };
  $("dueClose").onclick = () => { sessionStorage.setItem("dueDismissed", String(due.length)); el.classList.add("hidden"); };
  // one browser notification per day, only if the visitor turned them on
  const today = new Date().toISOString().slice(0, 10);
  if ("Notification" in window && Notification.permission === "granted" && localStorage.getItem("lastNotified") !== today) {
    localStorage.setItem("lastNotified", today);
    try {
      new Notification(due.length === 1 ? "A job deadline is close" : `${due.length} job deadlines are close`,
        { body: due.slice(0, 3).map((s) => `${jobLabel(s)}: closes ${whenText(s.n)}`).join("\n"), tag: "job-deadlines" });
    } catch { /* some mobile browsers only allow notifications from a service worker */ }
  }
}
checkDue();
setInterval(checkDue, 60 * 60 * 1000);

// ------------------------------------------------------------ nav shadow
addEventListener("scroll", () => document.querySelector(".nav").classList.toggle("scrolled", scrollY > 10));

// ------------------------------------------------------------ demo mode (for screenshots): ?demo=results | bd | letter
const DEMO = new URLSearchParams(location.search).get("demo");
if (DEMO) (async () => {
  const t = await (await fetch("sample_cv.txt")).text();
  await loadCV(t, "✓ Using a made-up sample CV");
  if (DEMO === "profile") return scrollTo(0, $("profilePanel").offsetTop - 70);
  await runSearch(false);
  if (DEMO === "bd") switchTab("bd");
  scrollTo(0, $("results").offsetTop - 70);
  if (DEMO === "letter") openDrawer(visibleJobs()[0]);
  document.documentElement.classList.add("demo-ready");
})();
