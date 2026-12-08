// Fetch live remote jobs from free public job APIs, through the site's own
// /proxy/ paths (see _redirects): Himalayas does not allow browser requests.
// The APIs ask to be credited, linked and not over-fetched, so results are
// cached in the browser for 6 hours and every job links to its source.

const CACHE_HOURS = 6;
const FILLER = new Set(["junior", "senior", "remote", "and", "the", "for", "with", "entry", "level", "lead", "head",
  "specialist", "associate", "assistant", "officer", "executive", "intern", "trainee", "jr", "sr"]);
const SYNONYMS = { "machine learning": ["ml", "ai"], "artificial intelligence": ["ai"], "business intelligence": ["bi"],
  nlp: ["nlp", "language"], developer: ["engineer", "programmer"], "software engineer": ["developer"],
  designer: ["design"], marketing: ["marketer", "seo", "growth"], "video editor": ["video", "editor"],
  "customer support": ["customer", "support", "service"], accountant: ["accounting", "bookkeeper", "finance"],
  writer: ["writing", "copywriter", "content"] };

const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

export function titleFilter(queries) {
  const words = new Set();
  for (let q of queries) {
    q = q.toLowerCase().trim();
    for (const w of q.match(/[a-z+#]+/g) || []) if (w.length > 1 && !FILLER.has(w)) words.add(w);
    for (const [k, extra] of Object.entries(SYNONYMS)) if (q.includes(k)) extra.forEach((x) => words.add(x));
  }
  if (!words.size) return /./;
  const parts = [...words].sort((a, b) => b.length - a.length).map((w) => esc(w) + (w.length <= 3 ? "\\b" : ""));
  return new RegExp(`\\b(?:${parts.join("|")})`, "i");
}

function cleanHtml(s = "") {
  const d = new DOMParser().parseFromString(
    s.replace(/<(br|p|li|h\d|div)[^>]*>/gi, "\n$&"), "text/html");
  return (d.body.textContent || "").replace(/[ \t ]+/g, " ").replace(/\n\s*\n+/g, "\n").trim();
}

const job = (source, title, company, url, desc, locations, extra = {}) => ({
  source, title: (title || "").trim(), company: (company || "").trim(), url, description: cleanHtml(desc),
  locations, seniority: "", posted: "", deadline: null, salary: "", ...extra });

async function getJSON(path, params = {}) {
  const u = new URL(path, location.origin);
  for (const [k, v] of Object.entries(params)) u.searchParams.set(k, v);
  const r = await fetch(u);
  if (!r.ok) throw new Error(`${r.status}`);
  return r.json();
}

const isoDay = (sec) => (sec ? new Date(sec * 1000).toISOString().slice(0, 10) : "");

async function himalayas(queries, country) {
  const out = [];
  for (const q of queries) {
    for (let page = 1; page <= 2; page++) {
      const d = await getJSON("/proxy/himalayas/jobs/api/search", { q, page, ...(country ? { country } : {}) });
      for (const j of d.jobs || []) {
        const sal = j.minSalary ? `${j.currency || ""} ${j.minSalary.toLocaleString()}–${(j.maxSalary || j.minSalary).toLocaleString()}`.trim() : "";
        out.push(job("Himalayas", j.title, j.companyName, j.applicationLink, j.description || j.excerpt,
          j.locationRestrictions || [], { seniority: (j.seniority || []).join(", "), posted: isoDay(j.pubDate),
            deadline: j.expiryDate ? new Date(j.expiryDate * 1000) : null, salary: sal, logo: j.companyLogo || "" }));
      }
      if ((d.jobs || []).length < 20) break;
    }
  }
  return out;
}

async function jobicy() {
  const d = await getJSON("/proxy/jobicy/api/v2/remote-jobs", { count: 50 });
  return (d.jobs || []).map((j) => {
    const geo = j.jobGeo || "";
    return job("Jobicy", j.jobTitle, j.companyName, j.url, j.jobDescription || j.jobExcerpt,
      /^(anywhere|worldwide|)$/i.test(geo) ? [] : geo.split(",").map((g) => g.trim()),
      { seniority: j.jobLevel || "", posted: (j.pubDate || "").slice(0, 10), logo: j.companyLogo || "" });
  });
}

async function remoteok() {
  const d = await getJSON("/proxy/remoteok/api");
  return d.slice(1).map((j) => {
    const loc = (j.location || "").trim();
    return job("Remote OK", j.position, j.company, j.url, j.description,
      /^(|worldwide|remote|anywhere)$/i.test(loc) ? [] : [loc],
      { posted: (j.date || "").slice(0, 10), salary: j.salary_min ? `USD ${j.salary_min.toLocaleString()}–${j.salary_max.toLocaleString()}` : "",
        logo: j.company_logo || j.logo || "" });
  });
}

async function remotive() {
  const d = await getJSON("/proxy/remotive/api/remote-jobs");
  return (d.jobs || []).map((j) => {
    const loc = (j.candidate_required_location || "").trim();
    return job("Remotive", j.title, j.company_name, j.url, j.description,
      /^(|worldwide|anywhere)$/i.test(loc) ? [] : loc.split(",").map((l) => l.trim()),
      { posted: (j.publication_date || "").slice(0, 10), salary: j.salary || "", logo: j.company_logo || "" });
  });
}

export async function fetchJobs(queries, country, { force = false, onProgress = () => {} } = {}) {
  const key = "jobs:" + [...queries].sort().join("|") + "@" + country;
  if (!force) {
    try {
      const c = JSON.parse(localStorage.getItem(key) || "null");
      if (c && Date.now() - c.ts < CACHE_HOURS * 3600e3) {
        c.jobs.forEach((j) => (j.deadline = j.deadline ? new Date(j.deadline) : null));
        return { jobs: c.jobs, ts: c.ts, errors: c.errors || [] };
      }
    } catch { /* bad cache: fetch again */ }
  }
  const all = [], errors = [];
  const tasks = [["Himalayas", () => himalayas(queries, country)], ["Jobicy", jobicy], ["Remote OK", remoteok], ["Remotive", remotive]];
  await Promise.all(tasks.map(async ([name, fn]) => {
    try { const got = await fn(); all.push(...got); onProgress(name, got.length); }
    catch (e) { errors.push(name); onProgress(name, -1); }
  }));
  const want = titleFilter(queries), seen = new Set(), jobs = [];
  for (const j of all) {
    if (!j.url || !want.test(j.title)) continue;
    const k = (j.title + "|" + j.company).toLowerCase();
    if (seen.has(k)) continue;
    seen.add(k); jobs.push(j);
  }
  const ts = Date.now();
  try { localStorage.setItem(key, JSON.stringify({ ts, jobs, errors })); } catch { /* storage full: skip cache */ }
  return { jobs, ts, errors };
}
